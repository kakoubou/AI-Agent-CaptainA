from captaina.tools.base import Tool
from captaina.tools.shell import ShellTool
from captaina.tools.file_ops import FileOpsTool
from captaina.tools.readimage import ReadImageTool
from captaina.tools.keyboard_mouse import KeyboardMouseTool
from captaina.tools.browser import BrowserTool
from captaina.tools.memo import MemoTool

TOOLS: list[Tool] = [
    ShellTool(),
    FileOpsTool(),
    ReadImageTool(),
    KeyboardMouseTool(),
    BrowserTool(),
    MemoTool(),
]
