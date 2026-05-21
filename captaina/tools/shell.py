import subprocess
from captaina.tools.base import Tool


class ShellTool(Tool):
    name = "shell"
    description = "Execute a shell command and return stdout + stderr."

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": (
                    "Run a PowerShell command on the Windows host and get the text output. "
                    "Use this to query system info, manipulate files via command line, or run any program. "
                    "Examples: 'Get-Date' to get current time, 'ls C:\\Users' to list files, "
                    "'Start-Process notepad' to open an application."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {
                            "type": "string",
                            "description": "A PowerShell command string to execute, e.g. 'Get-Date -Format HH:mm:ss'",
                        }
                    },
                    "required": ["command"],
                },
            },
        }

    def run(self, command: str, **kwargs) -> str:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, timeout=30,
        )
        output = result.stdout + result.stderr
        return output.strip() or "(no output)"
