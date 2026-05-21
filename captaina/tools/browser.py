import queue as _queue
import threading

from captaina import active_window as _aw
from captaina.tools.base import Tool

try:
    from playwright.sync_api import sync_playwright
    _DEPS_OK = True
except ImportError:
    _DEPS_OK = False

_STOP = object()


class _BrowserWorker(threading.Thread):
    """在独立线程中持有 playwright 实例，避免与 prompt_toolkit 的 asyncio 事件循环冲突。"""

    def __init__(self):
        super().__init__(daemon=True, name="browser-worker")
        self._cmd: _queue.Queue = _queue.Queue()
        self._res: _queue.Queue = _queue.Queue()
        self.start()

    def run(self):
        pw = sync_playwright().start()
        browser = None
        page = None
        try:
            while True:
                cmd = self._cmd.get()
                if cmd is _STOP:
                    break
                try:
                    if cmd.get("read"):
                        if page is None:
                            self._res.put(("err", "No page is open. Provide a URL to navigate first."))
                        else:
                            self._res.put(("ok", _extract(page, page.url)))
                        continue
                    if cmd.get("key"):
                        if page is None:
                            self._res.put(("err", "No page is open."))
                        else:
                            page.keyboard.press(cmd["key"])
                            self._res.put(("ok", _extract(page, page.url)))
                        continue
                    url = cmd["url"]
                    if browser is None:
                        browser = pw.chromium.launch(
                            channel="chrome",
                            headless=False,
                            args=["--disable-blink-features=AutomationControlled"],
                            ignore_default_args=["--enable-automation"],
                        )
                        ctx = browser.new_context(
                            viewport={"width": 1280, "height": 800},
                            user_agent=(
                                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                "AppleWebKit/537.36 (KHTML, like Gecko) "
                                "Chrome/136.0.0.0 Safari/537.36"
                            ),
                        )
                        ctx.add_init_script(
                            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
                        )
                        page = ctx.new_page()
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    try:
                        page.wait_for_load_state("networkidle", timeout=5000)
                    except Exception:
                        pass
                    self._res.put(("ok", _extract(page, url)))
                except Exception as e:
                    self._res.put(("err", str(e)))
                    browser = None
                    page = None
        finally:
            if browser:
                try:
                    browser.close()
                except Exception:
                    pass
            try:
                pw.stop()
            except Exception:
                pass

    def navigate(self, url: str) -> str:
        self._cmd.put({"url": url})
        status, result = self._res.get(timeout=60)
        return result if status == "ok" else f"Error: {result}"

    def read_current(self) -> str:
        self._cmd.put({"read": True})
        status, result = self._res.get(timeout=60)
        return result if status == "ok" else f"Error: {result}"

    def press_key(self, key: str) -> str:
        self._cmd.put({"key": key})
        status, result = self._res.get(timeout=60)
        return result if status == "ok" else f"Error: {result}"

    def stop(self):
        self._cmd.put(_STOP)


def _extract(page, url: str) -> str:
    win = page.evaluate("""() => ({
        ox: window.screenX,
        oy: window.screenY + (window.outerHeight - window.innerHeight),
        vw: window.innerWidth,
        vh: window.innerHeight,
    })""")
    ox, oy, vw, vh = win["ox"], win["oy"], win["vw"], win["vh"]

    elements = page.evaluate(
        """([ox, oy, vw, vh]) => {
        const results = [];
        const nodes = document.querySelectorAll(
            'h1,h2,h3,h4,h5,h6,p,li,a,button,' +
            'input:not([type=hidden]),textarea,select,img'
        );
        for (const el of nodes) {
            const r = el.getBoundingClientRect();
            if (r.width === 0 || r.height === 0) continue;
            if (r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) continue;
            const cx = Math.round(r.left + r.width  / 2) + ox;
            const cy = Math.round(r.top  + r.height / 2) + oy;
            const tag = el.tagName.toLowerCase();
            if (/^h[1-6]$/.test(tag)) {
                results.push({type:'heading', level:parseInt(tag[1]),
                    text:el.innerText.trim().slice(0,120), cx, cy});
            } else if (tag === 'a') {
                const text = el.innerText.trim().slice(0,80);
                if (text) results.push({type:'link', text, href:el.href, cx, cy});
            } else if (tag === 'button') {
                results.push({type:'button',
                    text:(el.innerText||'').trim().slice(0,60), cx, cy});
            } else if (tag === 'input') {
                results.push({type:'input', inputType:el.type,
                    placeholder:el.placeholder, value:el.value, cx, cy});
            } else if (tag === 'textarea') {
                results.push({type:'textarea',
                    placeholder:el.placeholder,
                    value:el.value.slice(0,60), cx, cy});
            } else if (tag === 'select') {
                const opts = Array.from(el.options).map(o=>o.text).slice(0,4).join(' / ');
                results.push({type:'select', options:opts, cx, cy});
            } else if (tag === 'img') {
                const alt = (el.alt||'').trim();
                if (alt) results.push({type:'img', alt, cx, cy});
            } else if (tag === 'p' || tag === 'li') {
                const text = el.innerText.trim().slice(0,200);
                if (text.length >= 5) results.push({type:'text', text, cx, cy});
            }
        }
        return results;
    }""",
        [ox, oy, vw, vh],
    )

    _MAX_CHARS = 3000  # 约 1500 tokens，给 system prompt 和对话历史留出空间

    title = page.title()
    chrome_window = f"{title} - Google Chrome"
    _aw.write_window(chrome_window)
    lines = [
        f"# {title}",
        f"URL: {url}",
        f"Window title: {chrome_window} (use as keyboard_mouse window parameter to target this Chrome window)",
        f"Viewport: {vw}×{vh}    coordinates are screen logical pixels, pass directly to keyboard_mouse",
        "",
    ]
    budget = _MAX_CHARS
    skipped = 0
    for el in elements:
        cx, cy = el["cx"], el["cy"]
        t = el["type"]
        if t == "heading":
            line = f"{'#' * el['level']} {el['text']}  @({cx},{cy})"
        elif t == "link":
            href = el["href"][:80] + ("…" if len(el["href"]) > 80 else "")
            line = f"[{el['text']}]({href})  @({cx},{cy})"
        elif t == "button":
            line = f"<button: {el['text']}>  @({cx},{cy})"
        elif t == "input":
            desc = el["placeholder"] or el["value"] or el["inputType"]
            line = f"<input[{el['inputType']}]: {desc}>  @({cx},{cy})"
        elif t == "textarea":
            desc = el["placeholder"] or el["value"] or "textarea"
            line = f"<textarea: {desc}>  @({cx},{cy})"
        elif t == "select":
            line = f"<select: {el['options']}>  @({cx},{cy})"
        elif t == "img":
            line = f"![{el['alt']}]  @({cx},{cy})"
        elif t == "text":
            line = el["text"]
        else:
            continue

        if budget - len(line) < 0:
            skipped += 1
            continue
        lines.append(line)
        budget -= len(line) + 1

    if skipped:
        lines.append(f"\n...({skipped} more elements exceed budget; scroll and call again to retrieve)")

    return "\n".join(lines)


class BrowserTool(Tool):
    name = "browser"
    description = "Open a webpage in Chrome, return Markdown content of the current viewport (with screen coordinates for each element, usable directly with keyboard_mouse)."

    def __init__(self):
        self._worker: _BrowserWorker | None = None

    def _ensure_worker(self) -> _BrowserWorker:
        if self._worker is None or not self._worker.is_alive():
            self._worker = _BrowserWorker()
        return self._worker

    def close(self):
        if self._worker and self._worker.is_alive():
            self._worker.stop()
            self._worker = None
        _aw.clear_recent()

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "url": {
                            "type": "string",
                            "description": "URL of the webpage to open",
                        },
                        "action": {
                            "type": "string",
                            "enum": ["scroll_down", "scroll_up", "scroll_top", "scroll_bottom", "read", "close"],
                            "description": "scroll_down: PageDown one screen; scroll_up: PageUp one screen; scroll_top: Home to top; scroll_bottom: End to bottom; read: read current viewport without scrolling; close: close the browser",
                        },
                    },
                    "required": [],
                },
            },
        }

    def run(self, url: str | None = None, action: str | None = None, **kwargs) -> str:
        if not _DEPS_OK:
            return "Error: missing dependencies. Run playwright install chrome"
        if action == "close":
            self.close()
            return "Browser closed."
        if action == "read":
            return self._ensure_worker().read_current()
        if action == "scroll_down":
            return self._ensure_worker().press_key("PageDown")
        if action == "scroll_up":
            return self._ensure_worker().press_key("PageUp")
        if action == "scroll_top":
            return self._ensure_worker().press_key("Home")
        if action == "scroll_bottom":
            return self._ensure_worker().press_key("End")
        if not url:
            return "Error: provide a url parameter"
        return self._ensure_worker().navigate(url)
