"""Single-active-job registry for Voice Lab training runs.

Only one job may run at a time (the TTS models hold the GPU). Each job runs in a
daemon thread; the runner reports progress through the Job handle, which keeps an
in-memory snapshot for polling and an append-only history.jsonl on disk.
"""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from ..runtime_log import log_event

_lock = threading.RLock()
_jobs: dict[str, "Job"] = {}
_active_id: Optional[str] = None

# Keep finished jobs around briefly so the UI can read the final snapshot.
_MAX_RETAINED = 8
_MAX_HISTORY = 2000


class JobBusyError(Exception):
    """Raised when a new job is requested while another is still running."""


def _now() -> str:
    return datetime.utcnow().isoformat() + "Z"


class Job:
    """Handle shared between the API (read) and the worker thread (write)."""

    def __init__(
        self,
        *,
        mode: str,
        engine: str,
        voice_id: int,
        voice_name: str,
        total: int,
        run_dir: Path,
        config: dict[str, Any] | None = None,
    ) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.mode = mode
        self.engine = engine
        self.voice_id = voice_id
        self.voice_name = voice_name
        # queued | running | stopping | done | stopped | error
        self.state = "queued"
        self.iter = 0
        self.total = total
        self.best_loss: float | None = None
        self.best_params: dict[str, Any] | None = None
        self.current_params: dict[str, Any] | None = None
        self.history: list[dict[str, Any]] = []
        self.message = ""
        self.error: str | None = None
        self.preview_url: str | None = None
        self.config = config or {}
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.started_at = _now()
        self.updated_at = self.started_at
        self.stop_event = threading.Event()
        self._hist_path = self.run_dir / "history.jsonl"
        self._thread: threading.Thread | None = None

    # --- worker-side helpers -------------------------------------------------
    def should_stop(self) -> bool:
        return self.stop_event.is_set()

    def set_running(self, message: str = "") -> None:
        with _lock:
            self.state = "running"
            if message:
                self.message = message
            self.updated_at = _now()

    def set_message(self, message: str) -> None:
        with _lock:
            self.message = message
            self.updated_at = _now()

    def set_total(self, total: int) -> None:
        with _lock:
            self.total = int(total)
            self.updated_at = _now()

    def set_preview(self, url: str | None) -> None:
        with _lock:
            self.preview_url = url
            self.updated_at = _now()

    def record(
        self,
        *,
        iteration: int,
        loss: float | None,
        components: dict[str, float] | None = None,
        params: dict[str, Any] | None = None,
        is_best: bool = False,
    ) -> None:
        """Append one iteration result; update best if flagged."""
        entry = {
            "iter": iteration,
            "loss": None if loss is None else float(loss),
            "components": components or {},
            "params": params or {},
            "best_loss": None,
            "ts": _now(),
        }
        with _lock:
            self.iter = iteration
            self.current_params = params
            if loss is not None and (self.best_loss is None or loss < self.best_loss):
                self.best_loss = float(loss)
                self.best_params = dict(params) if params else self.best_params
            entry["best_loss"] = self.best_loss
            self.history.append(entry)
            if len(self.history) > _MAX_HISTORY:
                self.history = self.history[-_MAX_HISTORY:]
            self.updated_at = _now()
        try:
            with self._hist_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def force_best(self, loss: float | None, params: dict[str, Any] | None) -> None:
        """Used by fine-tune where 'best' = last good checkpoint."""
        with _lock:
            if loss is not None:
                self.best_loss = float(loss)
            if params is not None:
                self.best_params = dict(params)
            self.updated_at = _now()

    # --- snapshot ------------------------------------------------------------
    def snapshot(self) -> dict[str, Any]:
        with _lock:
            return {
                "job_id": self.id,
                "mode": self.mode,
                "engine": self.engine,
                "voice_id": self.voice_id,
                "voice_name": self.voice_name,
                "state": self.state,
                "iter": self.iter,
                "total": self.total,
                "best_loss": self.best_loss,
                "best_params": self.best_params,
                "current_params": self.current_params,
                "history": list(self.history),
                "message": self.message,
                "error": self.error,
                "preview_url": self.preview_url,
                "started_at": self.started_at,
                "updated_at": self.updated_at,
            }


def _prune_retained() -> None:
    finished = [
        j for j in _jobs.values()
        if j.state in ("done", "stopped", "error") and j.id != _active_id
    ]
    if len(finished) <= _MAX_RETAINED:
        return
    finished.sort(key=lambda j: j.updated_at)
    for j in finished[: len(finished) - _MAX_RETAINED]:
        _jobs.pop(j.id, None)


def start_job(job: Job, runner: Callable[[Job], None]) -> Job:
    """Register and start a job. Raises JobBusyError if one is already running."""
    global _active_id
    with _lock:
        if _active_id is not None:
            active = _jobs.get(_active_id)
            if active is not None and active.state in ("queued", "running", "stopping"):
                raise JobBusyError(
                    f"A {active.mode} job for '{active.voice_name}' is already running."
                )
        _jobs[job.id] = job
        _active_id = job.id
        _prune_retained()

    def _wrapped() -> None:
        global _active_id
        try:
            runner(job)
            with _lock:
                if job.state not in ("stopped", "error"):
                    job.state = "stopped" if job.should_stop() else "done"
                    job.updated_at = _now()
            log_event("train.job.done", f"Job {job.id} ({job.mode}) finished: {job.state}")
        except Exception as e:  # noqa: BLE001 - surface any runner failure to the UI
            with _lock:
                job.state = "error"
                job.error = str(e)
                job.updated_at = _now()
            log_event("train.job.error", f"Job {job.id} failed: {e}", level="error")
        finally:
            with _lock:
                if _active_id == job.id:
                    _active_id = None

    t = threading.Thread(target=_wrapped, name=f"train-{job.id}", daemon=True)
    job._thread = t
    log_event("train.job.start", f"Starting {job.mode} job {job.id} for '{job.voice_name}'")
    t.start()
    return job


def stop_job(job_id: str) -> bool:
    with _lock:
        job = _jobs.get(job_id)
        if job is None:
            return False
        if job.state in ("queued", "running"):
            job.state = "stopping"
            job.message = "Stopping after current iteration…"
            job.updated_at = _now()
        job.stop_event.set()
    log_event("train.job.stop", f"Stop requested for job {job_id}")
    return True


def get_job(job_id: str) -> Job | None:
    with _lock:
        return _jobs.get(job_id)


def get_active() -> Job | None:
    with _lock:
        if _active_id is None:
            return None
        return _jobs.get(_active_id)
