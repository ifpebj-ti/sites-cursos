#!/usr/bin/env bash
# Gera um pacote estático dos portais para incorporar no site do IFPE (WordPress).
#
# Uso:
#   ./scripts/build_ifpe.sh                                  # modo portátil (links relativos)
#   BASE_URL=https://portal.ifpe.edu.br/belojardim/cursos/ ./scripts/build_ifpe.sh
#
# Sem BASE_URL, os links ficam relativos e o pacote funciona em qualquer pasta.
# Com BASE_URL, os links e as URLs canônicas apontam para o destino final.
#
# Saída:
#   dist/ifpe/            conteúdo pronto para upload
#   dist/ifpe-portais.zip pacote para enviar ao setor responsável
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

OUT="${OUT:-$ROOT/dist/ifpe}"
ZIP="${ZIP:-$ROOT/dist/ifpe-portais.zip}"
BASE_URL="${BASE_URL:-}"

if ! command -v hugo >/dev/null 2>&1; then
  echo "Hugo não encontrado. Instale o Hugo Extended 0.154.5 ou superior." >&2
  exit 1
fi

if [ -n "$BASE_URL" ] && [ "${BASE_URL: -1}" != "/" ]; then
  BASE_URL="${BASE_URL}/"
fi

# Mesmas etapas do build normal, exceto a conversão de discentes,
# que é uma ação local e explícita.
python3 scripts/importar_fotos.py
python3 scripts/sincronizar_docentes.py
python3 scripts/vincular_tccs.py

rm -rf "$OUT"
mkdir -p "$OUT"

if [ -n "$BASE_URL" ]; then
  echo "Modo: URLs absolutas para $BASE_URL"
  hugo --source sites/portal --destination "$OUT" \
    --baseURL "$BASE_URL" --gc --minify
  hugo --source sites/ads --destination "$OUT/ads" \
    --baseURL "${BASE_URL}ads/" --gc --minify
  hugo --source sites/engenharia-de-software --destination "$OUT/engenharia-de-software" \
    --baseURL "${BASE_URL}engenharia-de-software/" --gc --minify
else
  echo "Modo: portátil (links relativos, funciona em qualquer pasta)"
  export HUGO_RELATIVEURLS=true
  export HUGO_PARAMS_PORTATIL=true
  hugo --source sites/portal --destination "$OUT" \
    --baseURL "/" --gc --minify
  hugo --source sites/ads --destination "$OUT/ads" \
    --baseURL "/" --gc --minify
  hugo --source sites/engenharia-de-software --destination "$OUT/engenharia-de-software" \
    --baseURL "/" --gc --minify
fi

if [ "${EXCLUIR_GRANDES:-0}" = "1" ]; then
  echo "Removendo arquivos acima de 10 MB (EXCLUIR_GRANDES=1):"
  find "$OUT" -type f -size +10M -printf '  - %s %p\n' | awk '{printf "  - %.1f MB  %s\n", $2/1048576, $3}'
  find "$OUT" -type f -size +10M -delete
fi

# O WordPress já publica robots.txt e sitemap.xml na raiz: evita duplicidade.
rm -f "$OUT/robots.txt" "$OUT/sitemap.xml" "$OUT/sitemap.xml.gz"
rm -f "$OUT/ads/robots.txt" "$OUT/ads/sitemap.xml" "$OUT/ads/sitemap.xml.gz"
rm -f "$OUT/engenharia-de-software/robots.txt" \
      "$OUT/engenharia-de-software/sitemap.xml" \
      "$OUT/engenharia-de-software/sitemap.xml.gz"

cat > "$OUT/LEIA-ME.txt" <<'TXT'
PORTAIS DOS CURSOS — PACOTE PARA O SITE DO IFPE
================================================

Conteúdo
--------
index.html                  portal dos cursos
ads/                        Curso Superior de Tecnologia em ADS
engenharia-de-software/     Bacharelado em Engenharia de Software

É um site estático: não precisa de PHP, banco de dados ou WordPress para
funcionar. Basta servir os arquivos por HTTP.

Opção 1 — subdiretório (recomendada)
------------------------------------
1. Envie todo o conteúdo desta pasta para um subdiretório do site, por exemplo
   /belojardim/cursos/ via FTP ou pelo gerenciador de arquivos do WordPress.
   Uma pasta dentro de /wp-content/uploads/ também funciona.
2. Acesse https://portal.ifpe.edu.br/belojardim/cursos/.
3. Se o pacote foi gerado com BASE_URL, os links já apontam para esse endereço.
   Caso contrário, rode novamente informando o caminho final:

     BASE_URL=https://portal.ifpe.edu.br/belojardim/cursos/ ./scripts/build_ifpe.sh

Opção 2 — iframe em uma página do WordPress
-------------------------------------------
1. Envie a pasta como na opção 1.
2. Crie a página no WordPress e insira um bloco "HTML personalizado":

     <iframe src="/belojardim/cursos/" title="Portais dos cursos"
             style="width:100%;height:85vh;border:0" loading="lazy"></iframe>

   Para uma página por curso, aponte para /belojardim/cursos/ads/ ou
   /belojardim/cursos/engenharia-de-software/.

Opção 3 — importar apenas o conteúdo
------------------------------------
Importar as páginas como conteúdo do WordPress (via WXR) perde os componentes
interativos: a matriz curricular com filtros, a busca do inspetor e as tabelas
de horários. Para preservar essas funções, use a opção 1 ou 2.

Observações
-----------
- robots.txt e sitemap.xml foram removidos de propósito: o WordPress já publica
  os seus na raiz. Se o pacote ficar em subdiretório, o ideal é o WordPress
  incluir o caminho no sitemap dele.
- O site não envia dados pessoais a terceiros nem usa cookies próprios.
- Conteúdo de discentes depende de consentimento aprovado (LGPD).
TXT

if command -v zip >/dev/null 2>&1; then
  rm -f "$ZIP"
  (cd "$OUT" && zip -qr "$ZIP" .)
else
  rm -f "$ZIP"
  python3 - "$OUT" "$ZIP" <<'PY'
import sys, pathlib, shutil
src, dst = sys.argv[1], sys.argv[2]
pathlib.Path(dst).parent.mkdir(parents=True, exist_ok=True)
shutil.make_archive(str(pathlib.Path(dst).with_suffix("")), "zip", src)
PY
fi

echo
echo "Pacote: $OUT"
echo "Arquivo: $ZIP ($(du -h "$ZIP" | cut -f1))"
echo "Páginas: $(find "$OUT" -name '*.html' | wc -l)"
echo "Tamanho: $(du -sh "$OUT" | cut -f1)"
echo
echo "Maiores arquivos:"
find "$OUT" -type f -size +1M -printf '%s %p\n' | sort -rn | head -4 \
  | awk '{printf "  %.1f MB  %s\n", $1/1048576, $2}' | sed "s|$OUT/||"
echo
echo "Para conferir localmente em um subdiretório:"
echo "  mkdir -p .serve/belojardim && ln -sfn ../../dist/ifpe .serve/belojardim/cursos"
echo "  python3 -m http.server 8080 --directory .serve"
echo "  abra http://localhost:8080/belojardim/cursos/"
