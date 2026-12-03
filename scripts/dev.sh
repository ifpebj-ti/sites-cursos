#!/usr/bin/env bash
# Pré-visualização local de um dos sites.
# Uso: ./scripts/dev.sh ads | engenharia-de-software | portal
set -euo pipefail

SITE="${1:-ads}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT="${PORT:-1313}"

case "$SITE" in
  ads) SOURCE="$ROOT/sites/ads" ;;
  engenharia-de-software|eng) SOURCE="$ROOT/sites/engenharia-de-software" ;;
  portal) SOURCE="$ROOT/sites/portal" ;;
  *)
    echo "Site inválido: $SITE" >&2
    echo "Use: ads | engenharia-de-software | portal" >&2
    exit 1
    ;;
esac

if ! command -v hugo >/dev/null 2>&1; then
  echo "Hugo não encontrado. Instale o Hugo Extended 0.154.5 ou superior." >&2
  exit 1
fi

python3 scripts/importar_fotos.py
python3 scripts/sincronizar_docentes.py
python3 scripts/sincronizar_taes.py
python3 scripts/vincular_tccs.py

echo "Servindo $SITE em http://localhost:${PORT}/ (Ctrl+C para parar)"
exec hugo server --source "$SOURCE" --port "$PORT" --baseURL "http://localhost:${PORT}/" --disableFastRender
