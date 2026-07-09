"""Bootstrap the embedded VoiceBox Python backend (third_party/voicebox)."""
from __future__ import annotations

import sys
from pathlib import Path

from ..config import VOICEBOX_DATA_DIR

VOICEBOX_ROOT = Path(__file__).resolve().parent.parent.parent / "third_party" / "voicebox"
if VOICEBOX_ROOT.is_dir() and str(VOICEBOX_ROOT) not in sys.path:
    sys.path.insert(0, str(VOICEBOX_ROOT))

_initialized = False
_init_error: str | None = None


def voicebox_source_present() -> bool:
    return (VOICEBOX_ROOT / "backend" / "main.py").is_file()


def get_init_error() -> str | None:
    return _init_error


def _patch_voicebox_storage_paths(vb_config) -> None:
    """Fix path round-trip when VoiceBox data dir is nested under .../data/voicebox.

    Upstream to_storage_path() strips from any ``data/`` segment in absolute paths, so
    files under ``data/voicebox/profiles/`` are stored as ``voicebox/profiles/...``.
    resolve_storage_path() then joins that onto the configured data dir and looks for
    ``data/voicebox/voicebox/profiles/...``. Patch both helpers to stay relative to
    the configured data dir only.
    """
    if getattr(vb_config, "_debater_storage_patch", False):
        return

    orig_to_storage = vb_config.to_storage_path
    orig_resolve = vb_config.resolve_storage_path

    def to_storage_path(path: str | Path) -> str:
        resolved = Path(path).resolve()
        data_dir = vb_config.get_data_dir().resolve()
        try:
            return str(resolved.relative_to(data_dir))
        except ValueError:
            return orig_to_storage(path)

    def resolve_storage_path(path: str | Path | None) -> Path | None:
        if path is None:
            return None

        stored = Path(path)
        data_dir = vb_config.get_data_dir().resolve()

        if stored.is_absolute():
            return orig_resolve(path)

        parts = list(stored.parts)
        while parts and parts[0] == "data":
            parts = parts[1:]
        while parts and parts[0] == "voicebox" and data_dir.name == "voicebox":
            parts = parts[1:]

        rel = Path(*parts) if parts else Path()
        candidate = (data_dir / rel).resolve()
        if candidate.exists():
            return candidate
        return orig_resolve(path)

    vb_config.to_storage_path = to_storage_path
    vb_config.resolve_storage_path = resolve_storage_path
    vb_config._debater_storage_patch = True


def ensure_initialized() -> bool:
    """Configure VoiceBox data dir and SQLite schema. Idempotent."""
    global _initialized, _init_error
    if _initialized:
        return True
    if not voicebox_source_present():
        _init_error = f"VoiceBox source not found at {VOICEBOX_ROOT}"
        return False
    try:
        from backend import config as vb_config
        from backend.database.session import init_db as vb_init_db

        VOICEBOX_DATA_DIR.mkdir(parents=True, exist_ok=True)
        vb_config.set_data_dir(VOICEBOX_DATA_DIR)
        _patch_voicebox_storage_paths(vb_config)
        vb_init_db()
        _initialized = True
        _init_error = None
        return True
    except Exception as exc:
        _init_error = str(exc)
        return False


def vb_session():
    """Return a sync SQLAlchemy session for VoiceBox (caller must close)."""
    if not ensure_initialized():
        raise RuntimeError(_init_error or "VoiceBox failed to initialize")
    # Import from session module: database/__init__.py re-exports SessionLocal before
    # init_db() runs, so the package-level name stays None after initialization.
    from backend.database.session import SessionLocal

    if SessionLocal is None:
        raise RuntimeError("VoiceBox SessionLocal was not initialized")
    return SessionLocal()
