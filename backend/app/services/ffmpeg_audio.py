"""Decode and normalize audio using ffmpeg (system PATH or imageio-ffmpeg bundle).

pydub's AudioSegment.from_file() requires ffprobe; many Windows setups only have our
bundled ffmpeg. Calling ffmpeg directly avoids ffprobe entirely.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def get_ffmpeg_executable() -> str:
    system = shutil.which("ffmpeg")
    if system:
        return system
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def convert_audio_to_wav(
    input_path: str | Path,
    output_path: str | Path,
    *,
    sample_rate: int = 24000,
    timeout_sec: int = 600,
) -> None:
    """Decode any ffmpeg-supported format to mono 16-bit PCM WAV."""
    ffmpeg = get_ffmpeg_executable()
    input_path = str(input_path)
    output_path = str(output_path)
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        input_path,
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        str(sample_rate),
        "-ac",
        "1",
        output_path,
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout_sec,
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(err or f"ffmpeg failed with exit code {result.returncode}")
