"""Option C: real XTTS GPT fine-tune on the uploaded clip.

This is the heavy, experimental path. The uploaded sample is transcribed with
Whisper to build an (audio, text) dataset, then Coqui's GPTTrainer fine-tunes the
XTTS GPT. Loss is streamed per step and the Stop button raises KeyboardInterrupt
(Coqui saves a checkpoint and exits cleanly). The best checkpoint is assembled
with the base config/vocab so it can be used for inference.

All heavy imports are lazy so the rest of the app loads even if the training
stack/API differs at runtime; failures are surfaced to the UI as job errors.
"""
from __future__ import annotations

import shutil
import urllib.request
from pathlib import Path
from typing import Any, Callable

import soundfile as sf

from ..runtime_log import log_event
from ..torch_device import resolve_torch_device
from .apply import preview_url_for
from .job_manager import Job

DVAE_URL = "https://huggingface.co/coqui/XTTS-v2/resolve/main/dvae.pth"
MEL_URL = "https://huggingface.co/coqui/XTTS-v2/resolve/main/mel_stats.pth"

DEFAULTS = {
    "epochs": 6,
    "batch_size": 3,
    "grad_accum": 8,
    "learning_rate": 5e-6,
}


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    log_event("train.finetune.download", f"Downloading {url} -> {dest.name}")
    urllib.request.urlretrieve(url, str(dest))


def _resolve_base_files() -> dict[str, Path]:
    from TTS.utils.generic_utils import get_user_data_dir

    base = Path(get_user_data_dir("tts")) / "tts_models--multilingual--multi-dataset--xtts_v2"
    if not (base / "model.pth").is_file():
        from TTS.api import TTS  # triggers download

        TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    files = {
        "model": base / "model.pth",
        "config": base / "config.json",
        "vocab": base / "vocab.json",
        "dvae": base / "dvae.pth",
        "mel": base / "mel_stats.pth",
    }
    if not files["dvae"].is_file():
        _download(DVAE_URL, files["dvae"])
    if not files["mel"].is_file():
        _download(MEL_URL, files["mel"])
    missing = [k for k, p in files.items() if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing XTTS base files for fine-tune: {missing}")
    return files


def _build_dataset(sample_path: str, run_dir: Path, language: str) -> list[dict[str, Any]]:
    from . import losses as L

    result = L.transcribe(sample_path, size="small", with_timestamps=True)
    chunks = result.get("chunks") or []

    data, sr = sf.read(sample_path, dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)

    wav_dir = run_dir / "wavs"
    wav_dir.mkdir(parents=True, exist_ok=True)

    samples: list[dict[str, Any]] = []
    for i, ch in enumerate(chunks):
        ts = ch.get("timestamp") or (None, None)
        if ts[0] is None or ts[1] is None:
            continue
        start = max(0, int(float(ts[0]) * sr))
        end = min(len(data), int(float(ts[1]) * sr))
        if end - start < int(0.5 * sr):
            continue
        text = (ch.get("text") or "").strip()
        if not text:
            continue
        out = wav_dir / f"seg_{i:04d}.wav"
        sf.write(str(out), data[start:end], sr)
        samples.append(
            {
                "text": text,
                "audio_file": str(out.resolve()),
                "speaker_name": "ft_speaker",
                "language": language or "en",
                "root_path": str(wav_dir.resolve()),
            }
        )
    log_event("train.finetune.dataset", f"Built {len(samples)} training segments from clip.")
    return samples


def _assemble_checkpoint(train_root: Path, base: dict[str, Path], dest: Path) -> Path:
    cands = list(train_root.rglob("best_model.pth")) or list(train_root.rglob("checkpoint_*.pth"))
    if not cands:
        raise FileNotFoundError("No fine-tuned checkpoint produced.")
    best = max(cands, key=lambda p: p.stat().st_mtime)
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(best, dest / "model.pth")
    shutil.copy2(base["config"], dest / "config.json")
    shutil.copy2(base["vocab"], dest / "vocab.json")
    log_event("train.finetune.checkpoint", f"Assembled fine-tuned model at {dest}")
    return dest


def run_finetune(job: Job, ctx: dict[str, Any]) -> None:
    cfg = ctx.get("config", {})
    sample_path = ctx["sample_path"]
    run_dir = Path(ctx["run_dir"])
    voice_dir = Path(ctx["voice_dir"])
    language = cfg.get("language", "en")

    if resolve_torch_device() != "cuda":
        raise RuntimeError("XTTS fine-tuning requires a CUDA GPU. Use Optimize mode on CPU.")

    epochs = int(cfg.get("epochs", DEFAULTS["epochs"]))
    batch_size = int(cfg.get("batch_size", DEFAULTS["batch_size"]))
    grad_accum = int(cfg.get("grad_accum", DEFAULTS["grad_accum"]))
    lr = float(cfg.get("learning_rate", DEFAULTS["learning_rate"]))

    job.set_running("Transcribing sample and building dataset…")
    samples = _build_dataset(sample_path, run_dir, language)
    if len(samples) < 2:
        raise RuntimeError(
            "Not enough transcribable speech in this clip to fine-tune. "
            "Provide a longer clip or use Optimize mode."
        )

    job.set_message("Resolving XTTS base model files…")
    base = _resolve_base_files()

    from trainer import Trainer, TrainerArgs
    from TTS.tts.layers.xtts.trainer.gpt_trainer import (
        GPTArgs,
        GPTTrainer,
        GPTTrainerConfig,
        XttsAudioConfig,
    )

    if len(samples) >= 4:
        n_eval = max(1, len(samples) // 10)
        eval_samples = samples[:n_eval]
        train_samples = samples[n_eval:]
    else:
        train_samples = samples
        eval_samples = samples[:1]

    train_out = run_dir / "train"
    train_out.mkdir(parents=True, exist_ok=True)

    model_args = GPTArgs(
        max_conditioning_length=132300,
        min_conditioning_length=66150,
        debug_loading_failures=False,
        max_wav_length=255995,
        max_text_length=200,
        mel_norm_file=str(base["mel"]),
        dvae_checkpoint=str(base["dvae"]),
        xtts_checkpoint=str(base["model"]),
        tokenizer_file=str(base["vocab"]),
        gpt_num_audio_tokens=1026,
        gpt_start_audio_token=1024,
        gpt_stop_audio_token=1025,
        gpt_use_masking_gt_prompt_approach=True,
        gpt_use_perceiver_resampler=True,
    )
    audio_config = XttsAudioConfig(sample_rate=22050, dvae_sample_rate=22050, output_sample_rate=24000)
    config = GPTTrainerConfig(
        output_path=str(train_out),
        model_args=model_args,
        run_name="xtts_ft",
        audio=audio_config,
        epochs=epochs,
        batch_size=batch_size,
        eval_batch_size=batch_size,
        num_loader_workers=0,
        print_step=1,
        save_step=10_000,
        save_n_checkpoints=1,
        save_checkpoints=True,
        optimizer="AdamW",
        optimizer_params={"betas": [0.9, 0.96], "eps": 1e-8, "weight_decay": 1e-2},
        lr=lr,
        lr_scheduler="MultiStepLR",
        lr_scheduler_params={"milestones": [9_000_000], "gamma": 0.5, "last_epoch": -1},
        test_sentences=[],
    )

    model = GPTTrainer.init_from_config(config)

    steps_per_epoch = max(1, len(train_samples) // max(1, batch_size))
    job.set_total(epochs * steps_per_epoch)

    def _read_loss(trainer_) -> float | None:
        keep = getattr(trainer_, "keep_avg_train", None)
        if keep is None:
            return None
        values = getattr(keep, "avg_values", {}) or {}
        for k in ("avg_loss", "avg_loss_mel_ce", "avg_loss_text_ce"):
            if k in values:
                return float(values[k])
        return None

    def _on_step_end(trainer_) -> None:
        if job.should_stop():
            raise KeyboardInterrupt()
        loss = _read_loss(trainer_)
        step = int(getattr(trainer_, "total_steps_done", job.iter + 1))
        comps = {}
        keep = getattr(trainer_, "keep_avg_train", None)
        if keep is not None:
            for k in ("avg_loss_text_ce", "avg_loss_mel_ce"):
                v = getattr(keep, "avg_values", {}).get(k)
                if v is not None:
                    comps[k.replace("avg_loss_", "")] = float(v)
        job.record(
            iteration=step,
            loss=loss,
            components=comps,
            params={"epoch": int(getattr(trainer_, "epochs_done", 0)), "lr": lr},
        )

    def _on_epoch_end(trainer_) -> None:
        job.set_message(f"Epoch {int(getattr(trainer_, 'epochs_done', 0))}/{epochs} complete.")

    callbacks = {"on_train_step_end": _on_step_end, "on_epoch_end": _on_epoch_end}

    job.set_message("Fine-tuning XTTS (this is GPU- and time-intensive)…")
    trainer = Trainer(
        TrainerArgs(
            restore_path=None,
            skip_train_epoch=False,
            start_with_eval=False,
            grad_accum_steps=grad_accum,
        ),
        config,
        output_path=str(train_out),
        model=model,
        train_samples=train_samples,
        eval_samples=eval_samples,
        callbacks=callbacks,
    )

    try:
        trainer.fit()
    except KeyboardInterrupt:
        job.set_message("Stopped — assembling last checkpoint…")

    dest = voice_dir / "finetuned"
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    _assemble_checkpoint(train_out, base, dest)

    # Register checkpoint in metadata and render a preview with the fine-tuned model.
    from ..voice_metadata import ensure_metadata_defaults, load_metadata, save_metadata, set_provenance
    from ...config import (
        normalize_preview_language,
        preview_text_for_language,
        xtts_language_for_preview,
    )
    from ..tts_xtts import synthesize_finetuned

    meta = load_metadata(voice_dir)
    ensure_metadata_defaults(meta, "xtts")
    meta["finetune"] = {"engine": "xtts", "checkpoint_dir": str(dest.resolve())}
    set_provenance(meta, "finetune")
    save_metadata(voice_dir, meta)

    preview_lang = normalize_preview_language(meta.get("preview_language"))
    try:
        synthesize_finetuned(
            preview_text_for_language(preview_lang),
            sample_path,
            str(voice_dir / "preview.wav"),
            str(dest.resolve()),
            language=xtts_language_for_preview(preview_lang),
        )
        job.set_preview(preview_url_for(voice_dir.name))
    except Exception as e:  # noqa: BLE001
        log_event("train.finetune.preview_failed", f"Fine-tuned preview failed: {e}", level="warning")
        job.set_message(f"Fine-tune finished; preview render failed: {e}")

    job.force_best(job.best_loss, {"checkpoint_dir": str(dest.resolve()), "epochs": epochs, "lr": lr})


def build_runner(ctx: dict[str, Any]) -> Callable[[Job], None]:
    def _runner(job: Job) -> None:
        run_finetune(job, ctx)

    return _runner
