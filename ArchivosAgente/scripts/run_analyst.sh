#!/bin/bash
# Wrapper para launchd — ejecuta Analyst Agent usando uv
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"

# Asegurar que el directorio de logs exista
mkdir -p logs

echo "[$(date)] Ejecutando Analyst Agent..."
uv run python -m analyst.main
echo "[$(date)] Analyst Agent finalizado."
