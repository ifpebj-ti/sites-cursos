#!/usr/bin/env bash
# Gera os três sites em public/, na mesma estrutura usada pelo GitHub Actions.
# Uso: ./scripts/build.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PORTAL_BASE="${PORTAL_BASE:-https://ifpebj-ti.github.io/sites-cursos/}"
ADS_BASE="${ADS_BASE:-${PORTAL_BASE%/}/ads/}"
ENG_BASE="${ENG_BASE:-${PORTAL_BASE%/}/engenharia-de-software/}"

if ! command -v hugo >/dev/null 2>&1; then
  echo "Hugo não encontrado. Instale o Hugo Extended 0.154.5 ou superior." >&2
  exit 1
fi

python3 scripts/importar_fotos.py
python3 scripts/sincronizar_docentes.py
python3 scripts/sincronizar_taes.py
python3 scripts/vincular_tccs.py

rm -rf public
mkdir -p public

hugo --source sites/portal --destination "$PWD/public" --baseURL "$PORTAL_BASE" --gc --minify
hugo --source sites/ads --destination "$PWD/public/ads" --baseURL "$ADS_BASE" --gc --minify
hugo --source sites/engenharia-de-software --destination "$PWD/public/engenharia-de-software" --baseURL "$ENG_BASE" --gc --minify

touch public/.nojekyll
echo "Pronto: public/"
echo "Para visualizar: crie um link .serve/sites-cursos -> ../public e sirva .serve na porta 8080."
