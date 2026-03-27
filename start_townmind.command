#!/bin/bash
# Double-click this file to launch TownMind
cd "$(dirname "$0")"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  TownMind — Starting up..."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
pip3 install fastapi uvicorn httpx -q 2>/dev/null
echo "→ Open http://localhost:8000 in your browser"
echo ""
OLLAMA_MODEL=gemma3:4b python3 app.py
