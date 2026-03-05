#!/bin/bash
# Instala el plist de launchd para Analyst Agent
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PLIST_SRC="$PROJECT_DIR/schedules/com.analyst.agent.plist"
PLIST_DST="$HOME/Library/LaunchAgents/com.analyst.agent.plist"
LABEL="com.analyst.agent"

# Descargar si ya existe
if launchctl list 2>/dev/null | grep -q "$LABEL"; then
    echo "Descargando agente previo..."
    launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
fi

# Generar plist con rutas absolutas
echo "Generando plist con PROJECT_DIR=$PROJECT_DIR"
sed "s|__PROJECT_DIR__|$PROJECT_DIR|g" "$PLIST_SRC" > "$PLIST_DST"

# Cargar
launchctl bootstrap "gui/$(id -u)" "$PLIST_DST"

echo "Agente instalado. Verificando..."
launchctl list | grep "$LABEL" && echo "OK: Agente cargado." || echo "ERROR: No se encontró el agente."
echo ""
echo "Para verificar logs: tail -f $PROJECT_DIR/logs/launchd_stdout.log"
echo "Para desinstalar:    launchctl bootout gui/$(id -u)/$LABEL"
