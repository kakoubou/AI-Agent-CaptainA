import json
from pathlib import Path

_FILE = Path(__file__).parent.parent / "memory" / "short" / "active_window.txt"


def write_window(title: str) -> None:
    """Update active window: promote recent_window → last_window, set title → recent_window."""
    current = _read_all()
    data = {
        "last_window": current.get("recent_window", ""),
        "recent_window": title,
    }
    _FILE.parent.mkdir(parents=True, exist_ok=True)
    _FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_recent() -> str:
    """Return the most recently active window title, or empty string if none."""
    return _read_all().get("recent_window", "")


def read_last() -> str:
    """Return the previous active window title, or empty string if none."""
    return _read_all().get("last_window", "")


def clear_recent() -> None:
    """Clear recent_window while preserving last_window (call when the window is closed)."""
    current = _read_all()
    data = {
        "last_window": current.get("last_window", ""),
        "recent_window": "",
    }
    _FILE.parent.mkdir(parents=True, exist_ok=True)
    _FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_all() -> dict:
    if not _FILE.exists():
        return {}
    try:
        return json.loads(_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}
