import socket
import subprocess
import time
from pathlib import Path
import psutil
from rich.console import Console
from captaina.llm import Settings

console = Console()
PROJECT_ROOT = Path(__file__).parent.parent
_SERVER_EXE = PROJECT_ROOT / "llama.cpp" / "llama-server.exe"
_MODEL_FILE = PROJECT_ROOT / "models" / "Qwen2.5-14B-Instruct-Q4_K_M.gguf"

_pid: int | None = None


def _reachable(timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", 8080), timeout=timeout):
            return True
    except OSError:
        return False


def _find_server_pid() -> int | None:
    for proc in psutil.process_iter(['name', 'pid']):
        try:
            if proc.info['name'] == 'llama-server.exe':
                return proc.info['pid']
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return None


def start() -> None:
    global _pid
    if _reachable():
        _pid = _find_server_pid()
        return

    if not _SERVER_EXE.exists():
        raise SystemExit(f"[Error] llama-server.exe not found: {_SERVER_EXE}")
    if not _MODEL_FILE.exists():
        raise SystemExit(f"[Error] Model file not found: {_MODEL_FILE}")

    ctx_size = str(Settings().llm_ctx_size)
    proc = subprocess.Popen(
        [
            str(_SERVER_EXE),
            "-m", str(_MODEL_FILE),
            "--host", "0.0.0.0",
            "--port", "8080",
            "--ctx-size", ctx_size,
            "--gpu-layers", "999",
            "--log-disable",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    _pid = proc.pid

    for _ in range(90):
        time.sleep(1)
        if proc.poll() is not None:
            raise SystemExit("[Error] llama-server exited immediately after start. Check the model file or GPU driver.")
        if _reachable():
            return

    raise SystemExit("[Error] LLM service startup timed out (90s). Check llama-server.exe.")


def stop() -> None:
    global _pid
    if _pid is None:
        return
    try:
        proc = psutil.Process(_pid)
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except psutil.TimeoutExpired:
            proc.kill()
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
    _pid = None
