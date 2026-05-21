import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
SHORT_DIR = PROJECT_ROOT / "memory" / "short"
MEMORY_PATH = SHORT_DIR / "session.json"


class Memory:
    def __init__(self):
        self.history: list[dict] = []
        self._load()

    def _load(self):
        if MEMORY_PATH.exists():
            self.history = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))

    def save(self):
        MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        MEMORY_PATH.write_text(
            json.dumps(self.history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add(self, role: str, content: str):
        self.history.append({"role": role, "content": content})
        self.save()

    def clear(self):
        self.history = []
        self.save()

    @staticmethod
    def clear_short():
        for f in SHORT_DIR.iterdir():
            if f.is_file():
                f.unlink()
