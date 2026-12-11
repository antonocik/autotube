#!/usr/bin/env pwsh
# AutoTube Compiler (ytc) - PowerShell Setup Script
# This script installs global agent skills, creates Python venv, and sets up config.

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "AutoTube Compiler (ytc) - Setup" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan

# 1. Install global agent skills
Write-Host "[1/5] Installing global agent skills..." -ForegroundColor White
npx skills add mvanhorn/last30days-skill -g 2>$null || Write-Host "  > last30days-skill install attempted"
npx skills add coreyhaines31/marketingskills -g 2>$null || Write-Host "  > marketingskills install attempted"
npx skills add blader/humanizer -g 2>$null || Write-Host "  > humanizer install attempted"
npx skills add heygen-com/hyperframes -g 2>$null || Write-Host "  > hyperframes install attempted"

# 2. Create Python virtual environment
Write-Host "[2/5] Creating Python virtual environment..." -ForegroundColor White
if (-not (Test-Path "venv")) {
    python3 -m venv venv
    Write-Host "  > Virtual environment created" -ForegroundColor Green
} else {
    Write-Host "  > Virtual environment already exists" -ForegroundColor Yellow
}

# Activate venv
& .\venv\Scripts\Activate.ps1

# 3. Install Python dependencies
Write-Host "[3/5] Installing Python dependencies..." -ForegroundColor White
$env:PIP_UPDATE_UPGRADE = "1"
pip install --upgrade pip 2>$null | Out-Null
pip install fastapi uvicorn edge-tts requests pydantic 2>$null | Out-Null || Write-Host "  > Some packages may already be installed"
pip install python-dotenv youtube-transcript-api yt-dlp httpx 2>$null | Out-Null

# 4. Create .env.example if not exists
Write-Host "[4/5] Creating .env.example..." -ForegroundColor White
if (-not (Test-Path ".env.example")) {
    $envContent = @"
# AutoTube Compiler (ytc) Environment Configuration
# Copy this file to .env and fill in your values.

# OpenAI / OpenRouter / Ollama Compatible
OPENAI_API_KEY=sk-your-key-here
# Alternative: OLLAMA_BASE_URL=http://localhost:11434
# LLM base URL (OpenAI API default: https://api.openai.com/v1)
LLM_BASE_URL=https://api.openai.com/v1
# LLM model to use (e.g., gpt-4o-mini, gpt-4o, claude-3-haiku, llama3)
LLM_MODEL=gpt-4o-mini

# Postiz Public API
POSTIZ_API_URL=https://api.postiz.com/api/public/v1
POSTIZ_API_KEY=your-postiz-api-key-here

# Optional: Database config (for ERP integration)
DB_HOST=localhost
DB_PORT=3306
DB_NAME=db_erp_sap
DB_USER=erp
DB_PASS=erp123

# Application settings
APP_NAME=AutoTube Compiler
APP_VERSION=1.0.0
DEFAULT_LANG=id
DEFAULT_FORMAT=shorts
"@
    $envContent | Out-File -Encoding utf8 .env.example
    Write-Host "  > .env.example created" -ForegroundColor Green
} else {
    Write-Host "  > .env.example already exists" -ForegroundColor Yellow
}

# 5. Final verification
Write-Host "[5/5] Verification..." -ForegroundColor White
$helpResult = & python ytc.py --help 2>&1
if $LASTEXITCODE -eq 0 {
    Write-Host "  > ytc.py --help: OK" -ForegroundColor Green
} else {
    Write-Host "  > ytc.py --help: see above" -ForegroundColor Yellow
}

Write-Host "" -ForegroundColor Cyan
Write-Host "Setup complete!" -ForegroundColor Cyan
Write-Host "  Activate venv: .\venv\Scripts\Activate.ps1" -ForegroundColor White
Write-Host "  Edit .env with your keys" -ForegroundColor White
Write-Host "  Run: python ytc.py ""Topik Video"" --format shorts --lang id --publish" -ForegroundColor White
Write-Host "=========================================" -ForegroundColor Cyan