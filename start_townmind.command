#!/bin/bash
# Double-click this file to launch Democrazy
cd "$(dirname "$0")"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Democrazy — Starting up..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
pip3 install fastapi uvicorn httpx -q 2>/dev/null
echo "→ Open http://localhost:8000 in your browser"
echo ""
OLLAMA_MODEL=gemma3:4b python3 app.py
