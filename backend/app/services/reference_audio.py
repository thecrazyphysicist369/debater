"""Split long reference recordings into XTTS-sized segments (Coqui truncates each file to ~30s)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import soundfile as sf

from .ffmpeg_audio import get_ffmpeg_executable
from .runtime_log import log_event

# XTTS get_conditioning_latents default max_ref_length is 30s per file.
MAX_SINGLE_REF_SEC = 30.0
SEGMENT_SEC = 28.0


def build_reference_wav_list(
    voice_dir: Path,
    normalized_wav: Path,
    *,
    segment_seconds: float | None = None,
    max_single_ref_sec: float | None = None,
) -> list[str]:
    """
    Return absolute paths to WAV(s) for XTTS conditioning.
    Short clips: single file. Long clips: multiple segment files under ref_segments/.
    """
    normalized_wav = normalized_wav.resolve()
    info = sf.info(str(normalized_wav))
    duration = float(info.duration)

    seg_sec = float(segment_seconds or SEGMENT_SEC)
    seg_sec = max(5.0, min(seg_sec, 29.5))
    single_cutoff = float(max_single_ref_sec if max_single_ref_sec is not None else MAX_SINGLE_REF_SEC)
    single_cutoff = max(10.0, min(single_cutoff, 60.0))

    if duration <= single_cutoff:
        return [str(normalized_wav)]

    seg_dir = voice_dir / "ref_segments"
    if seg_dir.exists():
        shutil.rmtree(seg_dir)
    seg_dir.mkdir(parents=True)

    pattern = str(seg_dir / "seg_%03d.wav")
    ffmpeg = get_ffmpeg_executable()
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(normalized_wav),
        "-f",
        "segment",
        "-segment_time",
        str(seg_sec),
        "-reset_timestamps",
        "1",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "24000",
        "-ac",
        "1",
        pattern,
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=3600,
        )
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "").strip()
            raise RuntimeError(err or f"ffmpeg segment exit {result.returncode}")
    except Exception as e:
        log_event(
            "reference.split.failed",
            f"Could not split long reference ({duration:.1f}s): {e}. Using full file.",
            level="warning",
        )
        return [str(normalized_wav)]

    parts = sorted(seg_dir.glob("seg_*.wav"))
    paths = [str(p.resolve()) for p in parts]
    if not paths:
        log_event("reference.split.empty", "Segment split produced no files; using full wav.", level="warning")
        return [str(normalized_wav)]

    log_event(
        "reference.split.done",
        f"Long sample ({duration:.1f}s) split into {len(paths)} segments for XTTS.",
    )
    return paths
