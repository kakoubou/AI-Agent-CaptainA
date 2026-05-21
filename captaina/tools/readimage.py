import base64
import ctypes
import io
import re
import time
from pathlib import Path

from captaina.config import debug_mode
from captaina.tools.base import Tool

_SHORT_DIR = Path(__file__).parent.parent.parent / "memory" / "short"

_BBOX_RE = re.compile(r'\[bbox:(\d+),(\d+),(\d+),(\d+)\]')

_BBOX_INSTRUCTION = (
    "\nFor each important visual element in the description, annotate its approximate position with [bbox:x1,y1,x2,y2] after it. "
    "Coordinates are normalized values within the image (top-left is 0,0; bottom-right is 1000,1000)."
)

try:
    import mss
    from PIL import Image
    _DEPS_OK = True
except ImportError:
    _DEPS_OK = False


def _get_scale_factor() -> float:
    try:
        hdc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        ctypes.windll.user32.ReleaseDC(0, hdc)
        return dpi / 96.0
    except Exception:
        return 1.0


def _capture_image(
    monitor_index: int = 1,
    region: str = "",
) -> tuple["Image.Image", int, int, int, int, int, int]:
    scale = _get_scale_factor()
    rx, ry = 0, 0

    with mss.mss() as sct:
        if region:
            rx, ry, rw, rh = (int(v.strip()) for v in region.split(","))
            grab_area = {
                "left":   int(rx * scale),
                "top":    int(ry * scale),
                "width":  int(rw * scale),
                "height": int(rh * scale),
            }
            raw = sct.grab(grab_area)
        else:
            raw = sct.grab(sct.monitors[monitor_index])

    img = Image.frombytes("RGBA", raw.size, raw.bgra).convert("RGB")

    if abs(scale - 1.0) > 0.05:
        img = img.resize(
            (int(img.width / scale), int(img.height / scale)),
            Image.LANCZOS,
        )

    orig_w, orig_h = img.width, img.height

    if img.width > 1024:
        ratio = 1024 / img.width
        img = img.resize((1024, int(img.height * ratio)), Image.LANCZOS)

    return img, img.width, img.height, orig_w, orig_h, rx, ry


def _convert_bboxes(desc: str, orig_w: int, orig_h: int, rx: int, ry: int) -> str:
    def replace(m):
        x1, y1, x2, y2 = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        sx1 = int(x1 / 1000 * orig_w) + rx
        sy1 = int(y1 / 1000 * orig_h) + ry
        sx2 = int(x2 / 1000 * orig_w) + rx
        sy2 = int(y2 / 1000 * orig_h) + ry
        rw = max(1, sx2 - sx1)
        rh = max(1, sy2 - sy1)
        return f"[region:{sx1},{sy1},{rw},{rh}]"
    return _BBOX_RE.sub(replace, desc)


class ReadImageTool(Tool):
    name = "readimage"
    description = (
        "Analyze an image using the vision model and return a text description. Supports two inputs: "
        "provide path to read a local image file; omit path to capture the screen (full or specified region). "
        "Output includes [region:x,y,w,h] coordinates usable directly as the region parameter in the next readimage call for zooming."
    )

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "prompt": {
                            "type": "string",
                            "description": "Question for the vision model, e.g. 'What does this image show'",
                        },
                        "path": {
                            "type": "string",
                            "description": (
                                "Absolute path to a local image file (PNG/JPG/BMP and other Pillow-supported formats). "
                                "When provided, reads the file directly and ignores region and monitor."
                            ),
                        },
                        "region": {
                            "type": "string",
                            "description": (
                                "Capture region, format 'x,y,width,height' in logical pixels, "
                                "same coordinate system as keyboard_mouse and browser. "
                                "Omit to capture the entire primary monitor. Ignored when path is provided. "
                                "Can pass the [region:x,y,w,h] value from a previous readimage output directly."
                            ),
                        },
                        "monitor": {
                            "type": "integer",
                            "description": "Monitor index starting from 1, default 1 (primary monitor). Ignored when region or path is provided.",
                        },
                    },
                    "required": [],
                },
            },
        }

    def run(
        self,
        prompt: str = "Describe the current screen content in detail",
        path: str = "",
        region: str = "",
        monitor: int = 1,
        **kwargs,
    ) -> str:
        if not _DEPS_OK:
            return "Error: missing dependencies. Run uv add mss"

        try:
            from captaina import vision_server
            vision_server.start()
        except RuntimeError as e:
            return f"Error: {e}"

        from captaina.vision import VisionClient

        if path:
            p = Path(path)
            if not p.exists():
                return f"Error: file not found: {path}"
            try:
                img = Image.open(p).convert("RGB")
            except Exception as e:
                return f"Error: cannot read image file: {e}"
            orig_w, orig_h = img.width, img.height
            if img.width > 1024:
                ratio = 1024 / img.width
                img = img.resize((1024, int(img.height * ratio)), Image.LANCZOS)
            w, h = img.width, img.height
            rx, ry = 0, 0
            label = f"file image {p.name} {w}×{h}"
        else:
            img, w, h, orig_w, orig_h, rx, ry = _capture_image(
                monitor_index=monitor, region=region
            )
            label = f"region screenshot {w}×{h}" if region else f"screenshot {w}×{h}"

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()

        desc = VisionClient().describe(b64, prompt + _BBOX_INSTRUCTION)
        desc = _convert_bboxes(desc, orig_w, orig_h, rx, ry)

        if debug_mode():
            ts = int(time.time())
            _SHORT_DIR.mkdir(parents=True, exist_ok=True)
            img.save(_SHORT_DIR / f"readimage_{ts}.png")
            (_SHORT_DIR / f"readimage_{ts}.txt").write_text(
                f"[{label}]\nprompt: {prompt}\n\n{desc}", encoding="utf-8"
            )

        return f"[{label}]\n{desc}"
