#!/bin/bash
# Democrazy — run script
# Usage:
#   ./run.sh                         # uses gemma3
#   OLLAMA_MODEL=llama3.2 ./run.sh   # use a different model

set -e

cd "$(dirname "$0")"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Democrazy — Of the agents. By the agents. For the agents."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Install deps if needed
if ! python3 -c "import fastapi" 2>/dev/null; then
  echo "→ Installing dependencies..."
  pip3 install -r requirements.txt -q
fi

MODEL="${OLLAMA_MODEL:-gemma3}"
echo "→ Model: $MODEL"
echo "→ Ollama URL: ${OLLAMA_URL:-http://localhost:11434}"
echo "→ Opening: http://localhost:8000"
echo ""
echo "  Make sure Ollama is running:  ollama serve"
echo "  Pull the model if needed:     ollama pull $MODEL"
echo ""

export OLLAMA_MODEL="$MODEL"
python3 app.py
