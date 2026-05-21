import ctypes
import msvcrt
import sys
import threading
import time
from pathlib import Path
from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.history import FileHistory
from prompt_toolkit.styles import Style
from rich.console import Console
from captaina.agent import Agent
from captaina import server, vision_server
from captaina.summarizer import save_summary

console = Console()

PROJECT_ROOT = Path(__file__).parent.parent
HISTORY_FILE = PROJECT_ROOT / "memory" / "short" / ".input_history"

SLASH_COMMANDS = {
    "/exit":  "Exit CaptainA",
    "/new":   "Archive current session and start a new conversation",
    "/clear": "Clear conversation history and memory/short/ temp files",
    "/stop":  "Abort the currently running task",
    "/help":  "Show available commands",
}

COMPLETION_STYLE = Style.from_dict({
    "completion-menu":                      "bg:#3a3a3a #d0d0d0",
    "completion-menu.completion":           "bg:#3a3a3a #d0d0d0",
    "completion-menu.completion.current":   "bg:#5a5a5a #ffffff",
    "completion-menu.meta.completion":      "bg:#3a3a3a #909090",
    "completion-menu.meta.completion.current": "bg:#5a5a5a #cccccc",
    "scrollbar.background":                 "bg:#3a3a3a",
    "scrollbar.button":                     "bg:#888888",
})


class SlashCompleter(Completer):
    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        if not text.startswith("/"):
            return
        for cmd, meta in SLASH_COMMANDS.items():
            if cmd.startswith(text):
                yield Completion(
                    cmd[len(text):],
                    start_position=0,
                    display=cmd,
                    display_meta=meta,
                )


def _stop_watcher(agent: Agent, done: threading.Event) -> None:
    buf = ""
    while not done.is_set():
        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            if ch in ('\r', '\n'):
                sys.stdout.write('\n')
                sys.stdout.flush()
                if buf.strip() == "/stop":
                    agent.stop()
                    break
                buf = ""
            elif ch == '\x08':  # Backspace
                if buf:
                    buf = buf[:-1]
                    sys.stdout.write('\b \b')
                    sys.stdout.flush()
            elif ord(ch) >= 32:
                buf += ch
                sys.stdout.write(ch)
                sys.stdout.flush()
        else:
            time.sleep(0.05)


def _show_console() -> None:
    hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd:
        ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_NOACTIVATE = 0x0010
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)


def run_chat():
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    server.start()
    agent = Agent()
    session = PromptSession(
        completer=SlashCompleter(),
        history=FileHistory(str(HISTORY_FILE)),
        complete_while_typing=True,
        style=COMPLETION_STYLE,
    )

    console.print("\n[bold cyan]CaptainA[/bold cyan] ready. Type [white]/help[/white] for commands, [white]/exit[/white] to quit.\n")

    try:
        while True:
            try:
                user_input = session.prompt("You: ").strip()
            except (KeyboardInterrupt, EOFError):
                console.print("\n[dim]Exited.[/dim]")
                break

            if not user_input:
                continue

            if user_input == "/exit":
                console.print("[dim]Goodbye.[/dim]")
                save_summary(agent.memory.history)
                break
            elif user_input == "/new":
                if agent.memory.history:
                    console.print("[dim]Archiving current session...[/dim]")
                    save_summary(agent.memory.history)
                agent.memory.clear_short()
                agent.memory.history = []
                console.print("[dim]Session archived, new conversation started.[/dim]")
            elif user_input == "/clear":
                agent.memory.clear_short()
                agent.memory.history = []
                console.print("[dim]Conversation history and temp files cleared.[/dim]")
            elif user_input == "/help":
                for cmd, desc in SLASH_COMMANDS.items():
                    console.print(f"  [white]{cmd}[/white]  [dim]{desc}[/dim]")
            elif user_input.startswith("/"):
                console.print(f"[yellow]Unknown command: {user_input}. Type /help for available commands.[/yellow]")
            else:
                done_event = threading.Event()
                error_holder: list[Exception | None] = [None]

                def _run_agent():
                    try:
                        agent.run(user_input)
                    except Exception as e:
                        error_holder[0] = e
                    finally:
                        done_event.set()

                console.print("[dim](Running, type /stop + Enter to abort)[/dim]")
                agent_thread = threading.Thread(target=_run_agent, daemon=True)
                watcher_thread = threading.Thread(
                    target=_stop_watcher, args=(agent, done_event), daemon=True
                )
                agent_thread.start()
                watcher_thread.start()
                agent_thread.join()
                done_event.set()

                if error_holder[0] is not None:
                    console.print(f"\n[bold red]Error: {error_holder[0]}[/bold red]\n")
                vision_server.stop()
                _show_console()
    finally:
        agent.tools["browser"].close()
        server.stop()
        agent.memory.clear_short()
