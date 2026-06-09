"""Voice Lab training endpoints: optimize, fine-tune, status, stop, active."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import VOICES_DIR
from ..database import get_db
from ..models import VoiceProfile
from ..schemas import FinetuneRequest, OptimizeRequest
from ..services.runtime_log import log_event
from ..services.voice_optimize.job_manager import (
    Job,
    JobBusyError,
    get_active,
    get_job,
    start_job,
    stop_job,
)

router = APIRouter()


async def _get_profile(voice_id: int, db: AsyncSession) -> VoiceProfile:
    result = await db.execute(select(VoiceProfile).where(VoiceProfile.id == voice_id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Voice profile not found")
    return profile


def _run_dir(profile: VoiceProfile, mode: str) -> Path:
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    return VOICES_DIR / profile.name / "training_runs" / f"{mode}_{stamp}"


def _persist_run_config(run_dir: Path, config: dict) -> None:
    try:
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "config.json").write_text(
            json.dumps(config, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


@router.post("/optimize")
async def start_optimize(body: OptimizeRequest, db: AsyncSession = Depends(get_db)):
    profile = await _get_profile(body.voice_id, db)
    voice_dir = VOICES_DIR / profile.name
    run_dir = _run_dir(profile, "optimize")
    config = body.model_dump()
    _persist_run_config(run_dir, config)
    ctx = {
        "engine": profile.engine,
        "sample_path": profile.sample_path,
        "voice_dir": str(voice_dir),
        "run_dir": str(run_dir),
        "config": config,
    }
    job = Job(
        mode="optimize",
        engine=profile.engine,
        voice_id=profile.id,
        voice_name=profile.name,
        total=int(body.iterations),
        run_dir=run_dir,
        config=config,
    )

    from ..services.voice_optimize.search import build_runner

    try:
        start_job(job, build_runner(ctx))
    except JobBusyError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    log_event("train.api.optimize", f"Optimize started for '{profile.name}' (job {job.id})")
    return job.snapshot()


@router.post("/finetune")
async def start_finetune(body: FinetuneRequest, db: AsyncSession = Depends(get_db)):
    profile = await _get_profile(body.voice_id, db)
    if profile.engine != "xtts":
        raise HTTPException(status_code=400, detail="Fine-tuning is only supported for XTTS profiles.")
    voice_dir = VOICES_DIR / profile.name
    run_dir = _run_dir(profile, "finetune")
    config = body.model_dump()
    _persist_run_config(run_dir, config)
    ctx = {
        "engine": "xtts",
        "sample_path": profile.sample_path,
        "voice_dir": str(voice_dir),
        "run_dir": str(run_dir),
        "config": config,
    }
    job = Job(
        mode="finetune",
        engine="xtts",
        voice_id=profile.id,
        voice_name=profile.name,
        total=int(body.epochs),
        run_dir=run_dir,
        config=config,
    )

    from ..services.voice_optimize.finetune_xtts import build_runner

    try:
        start_job(job, build_runner(ctx))
    except JobBusyError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    log_event("train.api.finetune", f"Fine-tune started for '{profile.name}' (job {job.id})")
    return job.snapshot()


@router.get("/active")
async def active_job():
    job = get_active()
    if job is None:
        return {"active": False}
    return {"active": True, **job.snapshot()}


@router.get("/{job_id}/status")
async def job_status(job_id: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Training job not found")
    return job.snapshot()


@router.post("/{job_id}/stop")
async def job_stop(job_id: str):
    ok = stop_job(job_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Training job not found")
    job = get_job(job_id)
    return job.snapshot() if job else {"status": "stopping"}
