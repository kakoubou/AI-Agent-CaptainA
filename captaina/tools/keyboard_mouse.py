import base64
import ctypes
import re
import subprocess
import time

import pyautogui
from rich.console import Console

from captaina import active_window as _aw
from captaina.tools.base import Tool

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05

console = Console()

_COORD_RE = re.compile(r'@\((\d+),\s*(\d+)\)')

_WINDOW_ACTIONS = {"hotkey", "press", "type", "scroll", "click"}


def _paste_text(text: str) -> None:
    # base64-encode to avoid PowerShell command-line escaping issues
    b64 = base64.b64encode(text.encode("utf-16-le")).decode("ascii")
    ps_cmd = (
        f'Set-Clipboard -Value '
        f'([System.Text.Encoding]::Unicode.GetString([System.Convert]::FromBase64String("{b64}")))'
    )
    subprocess.run(
        ["powershell", "-NonInteractive", "-Command", ps_cmd],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    time.sleep(0.05)
    pyautogui.hotkey("ctrl", "v")


def _parse_coords(value: str) -> tuple[int, int]:
    m = _COORD_RE.search(value)
    if m:
        return int(m.group(1)), int(m.group(2))
    parts = value.split(",")
    return int(parts[0].strip()), int(parts[1].strip())


def _activate_window(window: str) -> tuple[str | None, str]:
    wins = pyautogui.getWindowsWithTitle(window)
    if not wins:
        return f"Window not found: {window}", ""
    wins[0].activate()
    ctypes.windll.user32.SetForegroundWindow(wins[0]._hWnd)
    time.sleep(0.15)  # wait for WM_ACTIVATE to complete focus transfer
    return None, wins[0].title




class KeyboardMouseTool(Tool):
    name = "keyboard_mouse"
    description = "Move the mouse, click, type text, scroll, or press keyboard shortcuts."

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
                            "enum": ["click", "type", "hotkey", "press", "move", "scroll", "focus"],
                            "description": "Action to perform",
                        },
                        "value": {
                            "type": "string",
                            "description": (
                                "click/move: coordinates 'x,y' or browser output line (containing @(x,y)); "
                                "type: text to input (\\n triggers Enter); "
                                "hotkey: key combination like 'ctrl+c' or single key like 'enter'; "
                                "press: single key like 'enter'/'tab'/'escape', also accepts key parameter; "
                                "scroll: 'up' or 'down', optionally with count like 'down 3'; "
                                "focus: window title keyword like 'Chrome', brings the window to foreground"
                            ),
                        },
                    },
                    "required": ["action", "value"],
                },
            },
        }

    def run(self, action: str, value: str = "", **kwargs) -> str:
        # 参数名容错
        if not value:
            value = (
                kwargs.get("key")
                or kwargs.get("keys")
                or kwargs.get("text")
                or kwargs.get("target")
                or ""
            )
        # click/move 坐标容错：{"x": 100, "y": 200} → "100,200"
        if action in ("click", "move") and not value:
            x_kw = kwargs.get("x") or kwargs.get("cx")
            y_kw = kwargs.get("y") or kwargs.get("cy")
            if x_kw is not None and y_kw is not None:
                value = f"{x_kw},{y_kw}"
        # scroll 容错：{"direction": "down", "value": 3} → "down 3"
        if action == "scroll":
            direction = kwargs.get("direction", "")
            if isinstance(value, int):
                value = f"{direction or 'down'} {value}"
            elif value and value.isdigit():
                value = f"{direction or 'down'} {value}"
            elif not value and direction:
                value = direction
        try:
            # 向窗口发送输入前，从 recent_window 读取并激活目标窗口
            if action in _WINDOW_ACTIONS:
                recent = _aw.read_recent()
                if not recent:
                    return "No active window recorded; cannot determine target. Use the shell tool instead."
                err, actual_title = _activate_window(recent)
                if err:
                    _aw.clear_recent()
                    return f"Active window '{recent}' is closed; record cleared. Use the shell tool instead."

            if action == "click":
                x, y = _parse_coords(value)
                pyautogui.click(x, y)
                return f"Clicked at ({x}, {y})"
            elif action == "move":
                x, y = _parse_coords(value)
                pyautogui.moveTo(x, y)
                return f"Moved to ({x}, {y})"
            elif action == "type":
                parts = value.split("\n")
                for i, part in enumerate(parts):
                    if part:
                        _paste_text(part)
                    if i < len(parts) - 1:
                        pyautogui.press("enter")
                return f"Typed: {value}"
            elif action == "hotkey":
                keys = [k.strip() for k in value.split("+")]
                pyautogui.hotkey(*keys)
                return f"Pressed: {value}"
            elif action == "press":
                pyautogui.press(value)
                return f"Pressed: {value}"
            elif action == "scroll":
                if not value:
                    return "Error: scroll requires a value parameter, e.g. 'up' or 'down', optionally with count like 'down 3'"
                parts = value.lower().split()
                direction = parts[0]
                clicks = int(parts[1]) if len(parts) > 1 else 3
                wins = pyautogui.getWindowsWithTitle(recent)
                if wins:
                    win = wins[0]
                    pyautogui.moveTo(win.left + win.width // 2, win.top + win.height // 2)
                pyautogui.scroll(clicks if direction == "up" else -clicks)
                time.sleep(0.3)
                return f"Scrolled {'up' if direction == 'up' else 'down'} {clicks} clicks. To read the current page content, call browser {{\"action\":\"read\"}} — do not re-send url."
            elif action == "focus":
                err, actual_title = _activate_window(value)
                if err:
                    return err
                _aw.write_window(actual_title)
                return f"Focused window: {actual_title}"
            return f"Unknown action: {action}"
        except Exception as e:
            return f"Error: {e}"
