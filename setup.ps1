# setup.ps1 - Install agent dependencies on the host
# Run once before first use: .\setup.ps1

$ErrorActionPreference = "Stop"

Write-Host "Checking Python version..."
$pyVersion = python --version 2>&1
Write-Host $pyVersion

Write-Host "Creating virtual environment..."
python -m venv .venv

Write-Host "Activating virtual environment..."
& .\.venv\Scripts\Activate.ps1

Write-Host "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

Write-Host "Installing Playwright browsers..."
playwright install chromium

Write-Host ""
Write-Host "Setup complete."
Write-Host "To activate the environment: .\.venv\Scripts\Activate.ps1"
Write-Host "To start the LLM service:    docker compose up llm -d"
Write-Host "To run the agent:            python -m captaina chat"
