from pathlib import Path
import yaml

_CONFIG_PATH = Path(__file__).parent.parent / "config" / "settings.yaml"
_cache: dict | None = None


def _load() -> dict:
    global _cache
    if _cache is None:
        _cache = yaml.safe_load(_CONFIG_PATH.read_text(encoding="utf-8")) or {}
    return _cache


def debug_mode() -> bool:
    return bool(_load().get("agent", {}).get("verbose", False))


def max_iterations() -> int:
    return int(_load().get("agent", {}).get("max_iterations", 20))
