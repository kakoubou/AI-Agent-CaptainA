# start_llm.ps1 - Start llama.cpp server with Qwen2.5-14B-Instruct Q4_K_M
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ServerExe = Join-Path $ScriptDir "llama.cpp\llama-server.exe"
$ModelFile = Join-Path $ScriptDir "models\Qwen2.5-14B-Instruct-Q4_K_M.gguf"

if (-not (Test-Path $ServerExe)) {
    Write-Error "llama-server.exe not found. Run setup first."
    exit 1
}
if (-not (Test-Path $ModelFile)) {
    Write-Error "Model file not found: $ModelFile"
    exit 1
}

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
Write-Host "Starting CaptainA LLM server on http://localhost:8080 ..."
& $ServerExe `
    -m $ModelFile `
    --host 0.0.0.0 `
    --port 8080 `
    --ctx-size 16384 `
    --gpu-layers 999 `
    --log-disable
