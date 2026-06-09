"""Option A: black-box hyperparameter optimization for voice cloning.

Each trial samples synthesis/creation knobs, synthesizes the eval text (averaged
over N samples to tame XTTS stochasticity), scores it against the held-out target
with a composite perceptual loss, and lets the chosen Optuna sampler propose the
next point. The best parameters are written back into the profile metadata and a
fresh preview.wav is rendered.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np

from ..runtime_log import log_event
from ..voice_metadata import (
    DEFAULT_STYLETTS_SYNTHESIS,
    DEFAULT_XTTS_CREATION,
    DEFAULT_XTTS_SYNTHESIS,
)
from . import losses as L
from .apply import apply_best_params, preview_url_for, render_preview
from .job_manager import Job
from .target import prepare_target

_PENALTY = 5.0


@dataclass
class ParamSpec:
    name: str
    kind: str  # "float" | "int"
    low: float
    high: float
    bucket: str = "synthesis"  # "synthesis" | "creation"


# Default search ranges per engine. Bounds can be overridden per-run via config["space"].
_XTTS_SPECS = [
    ParamSpec("temperature", "float", 0.3, 0.85),
    ParamSpec("top_p", "float", 0.5, 0.95),
    ParamSpec("top_k", "int", 10, 80),
    ParamSpec("repetition_penalty", "float", 1.0, 15.0),
    ParamSpec("length_penalty", "float", 0.5, 2.0),
    ParamSpec("speed", "float", 0.9, 1.1),
    ParamSpec("gpt_cond_len", "int", 3, 30, bucket="creation"),
    ParamSpec("max_ref_len", "int", 10, 45, bucket="creation"),
]

_STYLETTS_SPECS = [
    ParamSpec("alpha", "float", 0.0, 1.0),
    ParamSpec("beta", "float", 0.0, 1.0),
    ParamSpec("diffusion_steps", "int", 3, 20),
    ParamSpec("embedding_scale", "float", 0.5, 2.0),
]


def _base_specs(engine: str) -> list[ParamSpec]:
    return list(_STYLETTS_SPECS if engine == "styletts2" else _XTTS_SPECS)


def build_specs(engine: str, space_cfg: dict[str, Any] | None) -> list[ParamSpec]:
    """Filter/override default specs using a per-run space config.

    space_cfg: {param: {"enabled": bool, "min": float, "max": float}}
    """
    space_cfg = space_cfg or {}
    specs: list[ParamSpec] = []
    for s in _base_specs(engine):
        cfg = space_cfg.get(s.name, {})
        if cfg.get("enabled") is False:
            continue
        low = float(cfg.get("min", s.low))
        high = float(cfg.get("max", s.high))
        if high <= low:
            high = low + (1.0 if s.kind == "int" else 1e-3)
        specs.append(ParamSpec(s.name, s.kind, low, high, s.bucket))
    if not specs:  # never leave the optimizer with nothing to tune
        specs = _base_specs(engine)
    return specs


def _suggest(trial, specs: list[ParamSpec]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for s in specs:
        if s.kind == "int":
            out[s.name] = trial.suggest_int(s.name, int(s.low), int(s.high))
        else:
            out[s.name] = trial.suggest_float(s.name, s.low, s.high)
    return out


def _grid(specs: list[ParamSpec], points: int = 4) -> dict[str, list]:
    space: dict[str, list] = {}
    for s in specs:
        if s.kind == "int":
            vals = sorted({int(round(v)) for v in np.linspace(s.low, s.high, points)})
        else:
            vals = [round(float(v), 4) for v in np.linspace(s.low, s.high, points)]
        space[s.name] = vals
    return space


def _make_sampler(strategy: str, seed: int, specs: list[ParamSpec]):
    import optuna

    strategy = (strategy or "tpe").lower()
    if strategy == "random":
        return optuna.samplers.RandomSampler(seed=seed), None
    if strategy in ("cmaes", "cma-es", "cma"):
        return optuna.samplers.CmaEsSampler(seed=seed), None
    if strategy == "grid":
        grid = _grid(specs)
        return optuna.samplers.GridSampler(grid), grid
    return optuna.samplers.TPESampler(seed=seed), None


def _seed_everything(seed: int) -> None:
    import random

    import torch

    random.seed(seed)
    np.random.seed(seed % (2**32 - 1))
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        try:
            torch.cuda.manual_seed_all(seed)
        except Exception:  # noqa: BLE001
            pass


def _build_kwargs(engine: str, params: dict[str, Any], language: str) -> dict[str, Any]:
    if engine == "styletts2":
        kw = dict(DEFAULT_STYLETTS_SYNTHESIS)
        kw.update(params)
        return kw
    kw = dict(DEFAULT_XTTS_SYNTHESIS)
    for k in ("gpt_cond_len", "gpt_cond_chunk_len", "max_ref_len", "sound_norm_refs"):
        if k in DEFAULT_XTTS_CREATION:
            kw[k] = DEFAULT_XTTS_CREATION[k]
    kw.update(params)
    kw["language"] = language
    return kw


def _synthesize(engine: str, text: str, ref_path: str, out_path: str, kwargs: dict[str, Any]) -> None:
    if engine == "styletts2":
        from ..tts_styletts import synthesize

        synthesize(text, ref_path, out_path, **kwargs)
    else:
        from ..tts_xtts import synthesize

        synthesize(text, ref_path, out_path, **{k: v for k, v in kwargs.items() if k != "language"},
                   language=kwargs.get("language", "en"))


def run_optimization(job: Job, ctx: dict[str, Any]) -> None:
    import optuna

    optuna.logging.set_verbosity(optuna.logging.WARNING)

    engine: str = ctx["engine"]
    sample_path: str = ctx["sample_path"]
    run_dir: Path = Path(ctx["run_dir"])
    voice_dir: Path = Path(ctx["voice_dir"])
    cfg: dict[str, Any] = ctx.get("config", {})

    strategy = cfg.get("strategy", "tpe")
    iterations = int(cfg.get("iterations", 60))
    patience = int(cfg.get("patience", 0) or 0)
    time_budget = cfg.get("time_budget")
    samples_per_trial = max(1, int(cfg.get("samples_per_trial", 2)))
    seed = int(cfg.get("seed", 1234))
    weights = {**L.DEFAULT_WEIGHTS, **(cfg.get("weights") or {})}
    enabled = {t: bool((cfg.get("enabled") or {}).get(t, weights.get(t, 0) > 0)) for t in L.TERMS}
    eval_text = cfg.get("eval_text") or DEFAULT_EVAL_TEXT
    asr_size = cfg.get("asr_size", "small")
    language = cfg.get("language", "en")
    holdout_frac = float(cfg.get("holdout_frac", 0.3))
    # "match_target" (default) auto-transcribes the held-out slice so the synthesized
    # audio speaks the same words as the target, making MCD/ASR/speaker comparable.
    eval_mode = (cfg.get("eval_mode") or "match_target").lower()

    job.set_running("Preparing target audio…")
    bundle = prepare_target(sample_path, run_dir, enabled, holdout_frac=holdout_frac)
    if bundle.overlap:
        job.set_message("Clip too short to hold out; scoring against full clip.")

    if eval_mode == "match_target":
        job.set_message("Transcribing target slice to match eval text…")
        try:
            matched = L.transcribe(bundle.target_path, size=asr_size)
            matched = (matched or "").strip()
            if len(matched) >= 3:
                eval_text = matched
                log_event("train.optimize.eval_text", f"Matched eval text from target: {eval_text!r}")
                job.set_message(f'Eval text matched to your clip: "{eval_text[:90]}"')
            else:
                job.set_message("Target transcript too short; using provided eval text.")
        except Exception as e:  # noqa: BLE001
            log_event("train.optimize.eval_text_failed", f"Target transcription failed: {e}", level="warning")
            job.set_message("Could not transcribe target; using provided eval text.")

    specs = build_specs(engine, cfg.get("space"))
    sampler, grid = _make_sampler(strategy, seed, specs)
    if grid is not None:
        total_combos = int(np.prod([len(v) for v in grid.values()]))
        iterations = min(iterations, total_combos)
    job.set_total(iterations)
    log_event(
        "train.optimize.config",
        f"engine={engine} strategy={strategy} trials={iterations} "
        f"samples/trial={samples_per_trial} terms={[t for t in L.TERMS if enabled[t]]}",
    )

    study = optuna.create_study(direction="minimize", sampler=sampler)
    trial_wav = run_dir / "trial.wav"
    state = {"best": float("inf"), "since_improved": 0}

    def objective(trial) -> float:
        if job.should_stop():
            trial.study.stop()
            raise optuna.TrialPruned()
        params = _suggest(trial, specs)
        n = trial.number + 1
        kwargs = _build_kwargs(engine, params, language)
        best_so_far = state["best"]
        if best_so_far == float("inf"):
            job.set_message(f"Iteration {n}/{iterations}…")
        else:
            job.set_message(f"Iteration {n}/{iterations} · best {best_so_far:.4f}")

        sample_losses: list[float] = []
        sample_comps: list[dict[str, float]] = []
        for s in range(samples_per_trial):
            if job.should_stop():
                break
            # Common random numbers: same seed set every trial so loss differences
            # reflect the parameters, not sampling luck.
            _seed_everything(seed + s)
            try:
                _synthesize(engine, eval_text, bundle.reference_path, str(trial_wav), kwargs)
                loss, comps = L.composite_loss(
                    gen_path=str(trial_wav),
                    target=bundle.features,
                    enabled=enabled,
                    weights=weights,
                    eval_text=eval_text,
                    asr_size=asr_size,
                )
            except Exception as e:  # noqa: BLE001
                log_event("train.optimize.trial_error", f"Trial {n} sample {s} failed: {e}", level="warning")
                loss, comps = _PENALTY, {}
            sample_losses.append(loss)
            sample_comps.append(comps)

        if not sample_losses:
            return _PENALTY
        avg_loss = float(np.mean(sample_losses))
        avg_comps: dict[str, float] = {}
        for key in {k for c in sample_comps for k in c}:
            vals = [c[key] for c in sample_comps if key in c]
            if vals:
                avg_comps[key] = float(np.mean(vals))

        job.record(iteration=n, loss=avg_loss, components=avg_comps, params=params)

        if avg_loss + 1e-6 < state["best"]:
            state["best"] = avg_loss
            state["since_improved"] = 0
        else:
            state["since_improved"] += 1
        if patience > 0 and state["since_improved"] >= patience:
            job.set_message(f"Early stop: no improvement for {patience} trials.")
            trial.study.stop()
        return avg_loss

    def _stop_cb(study_, trial_) -> None:
        if job.should_stop():
            study_.stop()

    try:
        study.optimize(
            objective,
            n_trials=iterations,
            timeout=time_budget if time_budget else None,
            callbacks=[_stop_cb],
            gc_after_trial=True,
        )
    except Exception as e:  # noqa: BLE001
        log_event("train.optimize.error", f"Optuna optimize failed: {e}", level="error")

    try:
        if trial_wav.exists():
            trial_wav.unlink()
    except OSError:
        pass

    best_params = job.best_params
    if best_params is None:
        try:
            best_params = study.best_params
        except Exception:  # noqa: BLE001
            best_params = None

    if best_params:
        job.set_message("Applying best parameters and rendering preview…")
        try:
            meta = apply_best_params(
                voice_dir,
                engine,
                best_params,
                preview_language=cfg.get("preview_language"),
                provenance_method="optimize",
                optimizer=strategy,
            )
            render_preview(voice_dir, engine, sample_path, meta)
            job.set_preview(preview_url_for(voice_dir.name))
            job.force_best(job.best_loss, best_params)
            log_event("train.optimize.applied", f"Best params applied for '{voice_dir.name}': {best_params}")
        except Exception as e:  # noqa: BLE001
            log_event("train.optimize.apply_failed", f"Apply/preview failed: {e}", level="error")
            job.set_message(f"Optimization done but applying best params failed: {e}")
    else:
        job.set_message("No successful trials produced a score.")


# A code-switching sentence stresses the Hindi+English weak spot by default.
DEFAULT_EVAL_TEXT = (
    "Honestly, the policy ka intention sahi tha, but execution mein problem hai. "
    "We need accountability, warna ground reality kabhi nahi badlegi."
)


def build_runner(ctx: dict[str, Any]) -> Callable[[Job], None]:
    def _runner(job: Job) -> None:
        run_optimization(job, ctx)

    return _runner
