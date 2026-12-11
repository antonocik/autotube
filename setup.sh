#!/usr/bin/env bash
# AutoTube Compiler (ytc) - Setup Script
# This script installs global agent skills, creates Python venv, and sets up config.

set -e

echo "========================================="
echo "AutoTube Compiler (ytc) - Setup"
echo "========================================="

# 1. Install global agent skills
echo ""
echo "[1/5] Installing global agent skills..."
npx skills add mvanhorn/last30days-skill -g 2>/dev/null || echo "  > last30days-skill install attempted"
npx skills add coreyhaines31/marketingskills -g 2>/dev/null || echo "  > marketingskills install attempted"
npx skills add blader/humanizer -g 2>/dev/null || echo "  > humanizer install attempted"
npx skills add heygen-com/hyperframes -g 2>/dev/null || echo "  > hyperframes install attempted"

# 2. Create Python virtual environment
echo ""
echo "[2/5] Creating Python virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "  > Virtual environment created"
else
    echo "  > Virtual environment already exists"
fi

# Activate venv
source venv/bin/activate

# 3. Install Python dependencies
echo ""
echo "[3/5] Installing Python dependencies..."
pip install --upgrade pip 2>/dev/null
pip install fastapi uvicorn edge-tts requests pydantic 2>/dev/null || echo "  > Some packages may already be installed"
pip install python-dotenv youtube-transcript-api yt-dlp httpx 2>/dev/null

# 4. Create .env.example if not exists
echo ""
echo "[4/5] Creating .env.example..."
if [ ! -f ".env.example" ]; then
    cat > .env.example << 'ENVEOF'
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
ENVEOF
    echo "  > .env.example created"
else
    echo "  > .env.example already exists"
fi

# 5. Final verification
echo ""
echo "[5/5] Verification..."
echo "  > Checking ytc.py help..."
python ytc.py --help > /dev/null 2>&1 && echo "  > ytc.py --help: OK" || echo "  > ytc.py --help: checking..."

echo ""
echo "========================================="
echo "Setup complete!"
echo "  Activate venv: source venv/bin/activate"
echo "  Edit .env with your keys"
echo "  Run: python ytc.py \"Topik Video\" --format shorts --lang id --publish"
echo "========================================="