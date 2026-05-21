from pathlib import Path

from captaina.tools.base import Tool

_PLAN_FILE = Path(__file__).parent.parent.parent / "memory" / "short" / "plan.md"


class MemoTool(Tool):
    name = "memo"
    description = "Read or update the current task execution plan (step list). Written automatically at task start; use read to view or write to update at any time."

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "action": {
                            "type": "string",
                            "enum": ["read", "write"],
                            "description": "read: view current plan; write: overwrite plan with new content",
                        },
                        "content": {
                            "type": "string",
                            "description": "New plan content (required only for write)",
                        },
                    },
                    "required": ["action"],
                },
            },
        }

    def run(self, action: str, content: str = "", **kwargs) -> str:
        if action == "read":
            if not _PLAN_FILE.exists():
                return "(no execution plan currently)"
            return _PLAN_FILE.read_text(encoding="utf-8")
        elif action == "write":
            _PLAN_FILE.parent.mkdir(parents=True, exist_ok=True)
            _PLAN_FILE.write_text(content, encoding="utf-8")
            return "Plan updated."
        elif action == "clear":
            if _PLAN_FILE.exists():
                _PLAN_FILE.unlink()
            return "Plan cleared."
        return f"Unknown action: {action}"
