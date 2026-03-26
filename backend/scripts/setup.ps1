$ErrorActionPreference = "Stop"

Write-Host "Creating venv (.venv)..." -ForegroundColor Cyan
python -m venv .venv

Write-Host "Activating venv..." -ForegroundColor Cyan
& .\.venv\Scripts\Activate.ps1

Write-Host "Upgrading pip..." -ForegroundColor Cyan
python -m pip install --upgrade pip

Write-Host "Installing requirements..." -ForegroundColor Cyan
python -m pip install -r requirements.txt

Write-Host "Installing Playwright browsers..." -ForegroundColor Cyan
python -m playwright install

Write-Host "Done. Next: copy ..\.env.example .env and set keys." -ForegroundColor Green

