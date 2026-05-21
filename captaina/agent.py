import json
import re
import threading
from pathlib import Path
from rich.console import Console
from openai import BadRequestError
from captaina.llm import LLMClient
from captaina.memory import Memory
from captaina.tools import TOOLS
from captaina.tools.base import Tool
from captaina.config import debug_mode, max_iterations as cfg_max_iterations
from rag.retriever import retrieve as rag_retrieve
from rag.tool_retriever import retrieve_tools

console = Console()
PROJECT_ROOT = Path(__file__).parent.parent
SYSTEM_PROMPT = (PROJECT_ROOT / "prompts" / "system.md").read_text(encoding="utf-8")


def _extract_json_obj(text: str) -> dict:
    start = text.find('{')
    if start == -1:
        return {}
    depth = 0
    in_str = False
    escape = False
    for i, ch in enumerate(text[start:], start):
        if escape:
            escape = False
            continue
        if ch == '\\' and in_str:
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    return {}
    return {}


def _parse_action(text: str) -> tuple[str | None, dict]:
    action = re.search(r'Action[：:]\s*(\S+)', text)
    if not action:
        return None, {}
    tool_name = action.group(1).strip()
    params_marker = re.search(r'Parameters[：:]\s*', text)
    args = _extract_json_obj(text[params_marker.end():]) if params_marker else {}
    return tool_name, args


_STRIP_PATTERNS = re.compile(r'^\s*(Thought|Action|Parameters)[：:]', re.MULTILINE)

_WINDOW_CLOSE_HOTKEYS = {"alt+f4", "win+w", "ctrl+w", "ctrl+f4"}

_DANGEROUS: dict[str, any] = {
    "file_ops": lambda args: args.get("action") == "delete",
    "shell": lambda args: any(
        kw in args.get("command", "").lower()
        for kw in ("remove-item", "del ", "rd ", "rmdir", "format", "rm ", "clear-content")
    ),
    "keyboard_mouse": lambda args: (
        args.get("action") == "hotkey"
        and args.get("value", "").lower().replace(" ", "") in _WINDOW_CLOSE_HOTKEYS
    ),
}

def _needs_confirm(tool_name: str, args: dict) -> bool:
    check = _DANGEROUS.get(tool_name)
    return bool(check and check(args))

def _describe_action(tool_name: str, args: dict) -> str:
    if tool_name == "file_ops":
        return f"About to delete file: {args.get('path', '(unknown path)')}"
    if tool_name == "shell":
        return f"About to execute command: {args.get('command', '')}"
    if tool_name == "keyboard_mouse":
        return f"About to send window-close hotkey {args.get('value', '')} (may close the wrong window)"
    return f"About to execute: {tool_name}"

def _extract_answer(text: str) -> str:
    lines = text.split('\n')
    filtered = [l for l in lines if not _STRIP_PATTERNS.match(l)]
    return '\n'.join(filtered).strip()


_CHARS_PER_TOKEN = 2


def _trim_history(history: list[dict], ctx_size: int, system_chars: int) -> list[dict]:
    system_tokens = system_chars // _CHARS_PER_TOKEN
    safety_tokens = ctx_size // 4
    budget_chars = max(0, ctx_size - system_tokens - safety_tokens) * _CHARS_PER_TOKEN

    trimmed = list(history)
    while trimmed and sum(len(m["content"]) for m in trimmed) > budget_chars:
        trimmed = trimmed[2:] if len(trimmed) >= 2 else trimmed[1:]
    return trimmed


def _drop_oldest_turn(messages: list[dict]) -> list[dict]:
    if len(messages) <= 3:
        return messages
    return [messages[0]] + messages[3:]


class Agent:
    def __init__(self, max_iterations: int | None = None):
        self.llm = LLMClient()
        self.memory = Memory()
        self.tools: dict[str, Tool] = {t.name: t for t in TOOLS}
        self.max_iterations = max_iterations if max_iterations is not None else cfg_max_iterations()
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def _plan(self, task: str) -> str:
        try:
            plan = self.llm.chat([
                {
                    "role": "system",
                    "content": (
                        "You are a task planning assistant. Break the task into 3 to 7 execution steps, "
                        "one step per line, format: 'Step N: action'. Output only the step list, no explanations."
                    ),
                },
                {"role": "user", "content": task},
            ])
            plan = plan.strip()
            self.tools["memo"].run(action="write", content=plan)
            return plan
        except Exception:
            return ""

    def run(self, task: str) -> str:
        self._stop_event.clear()
        self.memory.add("user", task)

        tool_context = retrieve_tools(task)
        rag_context = rag_retrieve(task)

        system = SYSTEM_PROMPT
        if tool_context:
            system += f"\n\n## Available Tools\n{tool_context}"
        if rag_context:
            system += f"\n\n## Relevant Background\n{rag_context}"

        ctx_size = self.llm.settings.llm_ctx_size
        trimmed_history = _trim_history(self.memory.history, ctx_size, len(system))

        messages = [
            {"role": "system", "content": system},
            *trimmed_history,
        ]

        debug = debug_mode()
        planned = False

        try:
            for _ in range(self.max_iterations):
                if self._stop_event.is_set():
                    console.print("\n[dim]Task aborted.[/dim]")
                    return "[Aborted]"
                try:
                    response = self.llm.chat(messages)
                except BadRequestError as e:
                    if "exceed_context_size_error" not in str(e):
                        raise
                    # 持续删除最旧一轮，直到请求成功或无法再压缩
                    prev_len = len(messages) + 1
                    response = None
                    while len(messages) < prev_len:
                        prev_len = len(messages)
                        messages = _drop_oldest_turn(messages)
                        try:
                            response = self.llm.chat(messages)
                            break
                        except BadRequestError as e2:
                            if "exceed_context_size_error" not in str(e2):
                                raise
                    if response is None:
                        raise RuntimeError("Context too long and cannot be compressed further. Use /clear or /new to start a new conversation.")
                messages.append({"role": "assistant", "content": response})

                if debug:
                    console.rule("[dim]LLM raw output[/dim]")
                    console.print(response, soft_wrap=True)
                    console.rule()

                tool_name, args = _parse_action(response)

                if debug:
                    console.print(f"[dim]→ parsed tool: {tool_name}  args: {args}[/dim]")

                if not tool_name:
                    answer = _extract_answer(response)
                    console.print(f"\n[bold cyan]CaptainA:[/bold cyan]\n{answer}\n", soft_wrap=True)
                    self.memory.add("assistant", response)
                    return response

                if not planned:
                    planned = True
                    plan = self._plan(task)
                    if plan:
                        messages.append({
                            "role": "user",
                            "content": f"[System] Task planning complete. Execution plan:\n{plan}\n\nPlease follow the plan step by step. Use memo read to review the plan at any time.",
                        })
                        messages.append({
                            "role": "assistant",
                            "content": "Thought: Received task plan, beginning step-by-step execution.",
                        })

                if _needs_confirm(tool_name, args):
                    console.print(f"\n[bold red]⚠ {_describe_action(tool_name, args)}[/bold red]")
                    answer = console.input("[bold]Confirm? (y/N): [/bold]").strip().lower()
                    if answer != "y":
                        result = "User cancelled this operation."
                        messages.append({"role": "user", "content": f"Observation: {result}"})
                        continue

                if tool_name in self.tools:
                    try:
                        result = self.tools[tool_name].run(**args)
                    except Exception as e:
                        result = f"Error: {e}"
                else:
                    result = f"Unknown tool: {tool_name}"

                if debug:
                    console.print(f"[dim]→ tool result: {result[:500]}{'...' if len(result) > 500 else ''}[/dim]")

                messages.append({"role": "user", "content": f"Observation: {result}"})

                _trimmed = _trim_history(messages[1:], ctx_size, len(messages[0]["content"]))
                if len(_trimmed) < len(messages) - 1:
                    messages = [messages[0]] + _trimmed

            return "Maximum iterations reached."
        finally:
            self.tools["memo"].run(action="clear")
