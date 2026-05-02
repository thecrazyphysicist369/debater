"""
Windows: TorchCodec loads libtorchcodec_core*.dll, which depends on FFmpeg DLLs
(avcodec, avformat, ...). Those must be on the DLL search path before importing Coqui/TTS.

Install a *shared* FFmpeg build (e.g. gyan.dev "ffmpeg-release-full-shared"), add its `bin`
folder to PATH, or set DEBATER_FFMPEG_BIN to that folder.

See README — FFmpeg (TorchCodec) section.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from .runtime_log import log_event


def _has_ffmpeg_shared_dlls(directory: Path) -> bool:
    if not directory.is_dir():
        return False
    try:
        return any(directory.glob("avcodec-*.dll"))
    except OSError:
        return False


def _candidate_dirs() -> list[Path]:
    out: list[Path] = []
    seen: set[str] = set()

    def add(p: Path) -> None:
        try:
            r = str(p.resolve())
        except OSError:
            return
        if r not in seen:
            seen.add(r)
            out.append(p)

    # Explicit override (folder containing ffmpeg.exe and *.dll)
    for key in ("DEBATER_FFMPEG_BIN", "FFMPEG_BIN"):
        raw = os.environ.get(key, "").strip().strip('"')
        if raw:
            add(Path(raw))

    # Typical manual installs
    for p in (
        Path(r"C:\ffmpeg\bin"),
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "ffmpeg" / "bin",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "ffmpeg" / "bin",
    ):
        add(p)

    # WinGet: winget install Gyan.FFmpeg.Shared → portable zip under WinGet\Packages
    pkg_root = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if pkg_root.is_dir():
        try:
            for shared in pkg_root.glob("Gyan.FFmpeg.Shared_*"):
                for bin_dir in shared.rglob("bin"):
                    if _has_ffmpeg_shared_dlls(bin_dir):
                        add(bin_dir)
        except OSError:
            pass

    # Scan PATH for a bin directory that ships FFmpeg shared libs
    for part in os.environ.get("PATH", "").split(os.pathsep):
        part = part.strip().strip('"')
        if not part:
            continue
        d = Path(part)
        if _has_ffmpeg_shared_dlls(d):
            add(d)

    return out


def prepare_windows_ffmpeg_dlls() -> None:
    if sys.platform != "win32":
        return

    prepared = False
    for d in _candidate_dirs():
        if not _has_ffmpeg_shared_dlls(d):
            continue
        try:
            os.add_dll_directory(str(d))
        except (OSError, AttributeError):
            continue
        # Subprocesses / some loaders consult PATH
        os.environ["PATH"] = str(d) + os.pathsep + os.environ.get("PATH", "")
        log_event(
            "ffmpeg.dll.path",
            f"Added FFmpeg shared DLL directory for TorchCodec: {d}",
        )
        prepared = True

    if not prepared:
        log_event(
            "ffmpeg.dll.missing",
            "No FFmpeg *shared* DLL folder found. TorchCodec may fail until you install "
            "ffmpeg-release-full-shared (see README), add its bin folder to PATH, "
            "or set DEBATER_FFMPEG_BIN to that bin folder.",
            level="warning",
        )
