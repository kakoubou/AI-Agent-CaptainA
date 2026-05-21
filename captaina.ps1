# captaina - Windows CLI entry point
# Usage: .\captaina.ps1 run "your task"
#        .\captaina.ps1 chat
# To use as a global command, add this directory to PATH.
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python -m captaina @args
