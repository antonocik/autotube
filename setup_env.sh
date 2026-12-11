#!/usr/bin/env bash
# AutoTube Compiler (ytc) - Python environment setup only
# Use this if you only need to (re)install Python dependencies.

set -e

echo "Setting up Python environment for ytc..."

if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "  > Virtual environment created"
else
    echo "  > Virtual environment already exists"
fi

source venv/bin/activate
pip install --upgrade pip > /dev/null 2>&1
pip install fastapi uvicorn edge-tts requests pydantic python-dotenv httpx youtube-transcript-api yt-dlp

echo "Environment ready. Activate with: source venv/bin/activate"
echo "Verify with: python ytc.py --help"