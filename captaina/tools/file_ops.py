from pathlib import Path
from captaina.tools.base import Tool


class FileOpsTool(Tool):
    name = "file_ops"
    description = "Read, write, list, or delete files on the filesystem."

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
                            "enum": ["read", "write", "list", "delete"],
                            "description": "Action to perform",
                        },
                        "path": {
                            "type": "string",
                            "description": "File or directory path",
                        },
                        "content": {
                            "type": "string",
                            "description": "Content to write (only for write action)",
                        },
                    },
                    "required": ["action", "path"],
                },
            },
        }

    def run(self, action: str, path: str, content: str = "", **kwargs) -> str:
        p = Path(path)
        if action == "read":
            return p.read_text(encoding="utf-8")
        elif action == "write":
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            return f"Written to {path}"
        elif action == "list":
            if not p.exists():
                return f"Path not found: {path}"
            return "\n".join(str(f) for f in p.iterdir())
        elif action == "delete":
            p.unlink()
            return f"Deleted {path}"
        return f"Unknown action: {action}"
