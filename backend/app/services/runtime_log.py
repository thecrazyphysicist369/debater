from collections import deque
from datetime import datetime
from threading import Lock

_events = deque(maxlen=400)
_lock = Lock()


def log_event(step: str, message: str, level: str = "info") -> None:
    event = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "level": level,
        "step": step,
        "message": message,
    }
    with _lock:
        _events.append(event)


def get_events(limit: int = 200) -> list[dict]:
    with _lock:
        return list(_events)[-limit:]


def clear_events() -> None:
    with _lock:
        _events.clear()

