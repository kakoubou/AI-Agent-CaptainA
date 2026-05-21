import socket
import subprocess
import time
from pathlib import Path
from rich.console import Console
from captaina.llm import Settings

console = Console()
PROJECT_ROOT = Path(__file__).parent.parent
_SERVER_EXE = PROJECT_ROOT / "llama.cpp" / "llama-server.exe"

_proc: subprocess.Popen | None = None


def _reachable(port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def start() -> None:
    global _proc
    settings = Settings()

    if not settings.vision_model_path:
        raise RuntimeError(
            "Vision model path not configured. Set VISION_MODEL_PATH and VISION_MMPROJ_PATH in .env"
        )

    model_file = Path(settings.vision_model_path)
    if not model_file.is_absolute():
        model_file = PROJECT_ROOT / model_file
    if not model_file.exists():
        raise RuntimeError(f"Vision model file not found: {model_file}")

    if _reachable(settings.vision_port):
        return  # 已有实例在运行（外部启动的），直接复用

    cmd = [
        str(_SERVER_EXE),
        "-m", str(model_file),
        "--port", str(settings.vision_port),
        "--ctx-size", "4096",
        "--gpu-layers", "999",
        "--log-disable",
    ]
    if settings.vision_mmproj_path:
        mmproj = Path(settings.vision_mmproj_path)
        if not mmproj.is_absolute():
            mmproj = PROJECT_ROOT / mmproj
        if not mmproj.exists():
            raise RuntimeError(f"mmproj file not found: {mmproj}")
        cmd += ["--mmproj", str(mmproj)]

    console.print("[dim]Starting vision model...[/dim]")
    _proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )

    for _ in range(60):
        time.sleep(1)
        if _proc.poll() is not None:
            raise RuntimeError("Vision model service exited immediately after start. Check the model file.")
        if _reachable(settings.vision_port):
            return

    raise RuntimeError("Vision model service startup timed out (60s).")


def stop() -> None:
    global _proc
    if _proc and _proc.poll() is None:
        _proc.terminate()
        try:
            _proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _proc.kill()
    _proc = None
