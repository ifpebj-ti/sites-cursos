#!/usr/bin/env bash
# Gera o site e valida os links internos.
# Uso: ./scripts/check.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

./scripts/build.sh
python3 scripts/check_links.py public /sites-cursos
