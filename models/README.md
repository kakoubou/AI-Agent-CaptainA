# Models

Place model files in this directory. The folder is mounted into the llama.cpp container as `/models`.

## Qwen 2.5 14B Instruct — Q4_K_M

**File:** `Qwen2.5-14B-Instruct-Q4_K_M.gguf`
**Size:** ~9 GB
**Source:** `bartowski/Qwen2.5-14B-Instruct-GGUF` on HuggingFace

### Download

Option A — hf CLI (recommended):
```powershell
# 激活 venv 后运行
hf download bartowski/Qwen2.5-14B-Instruct-GGUF `
    Qwen2.5-14B-Instruct-Q4_K_M.gguf `
    --local-dir ./models
```

Option B — direct download:
```powershell
# In the .captaina directory
Invoke-WebRequest `
    -Uri "https://huggingface.co/bartowski/Qwen2.5-14B-Instruct-GGUF/resolve/main/Qwen2.5-14B-Instruct-Q4_K_M.gguf" `
    -OutFile ".\models\Qwen2.5-14B-Instruct-Q4_K_M.gguf"
```

### Start the LLM service

```powershell
docker compose up llm -d
```

Ready when logs show: `llama server listening`

### VRAM requirement

Q4_K_M 14B uses ~9 GB VRAM. `--gpu-layers 999` offloads all layers to GPU.
If VRAM is insufficient, reduce `--gpu-layers` in `docker-compose.yml`.
