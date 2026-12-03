#!/usr/bin/env python3
"""Gera um arquivo WXR (WordPress eXtended RSS) a partir do pacote estático.

O WXR é o formato aceito pelo plugin oficial WordPress Importer. Cada página do
pacote vira uma página do WordPress, preservando a hierarquia:

    /                         -> página "cursos"
    /ads/                     -> filha de "cursos"
    /ads/matriz/              -> filha de "ads"

O conteúdo importado é um recorte estático: o HTML de <main> com o CSS do tema
embutido, para manter a aparência sem alterar o tema do WordPress.

Uso:
    python3 scripts/gerar_wxr.py \\
        --base-url https://portal.ifpe.edu.br/belojardim/cursos/

Limitações conhecidas estão no fim deste arquivo e em docs/ifpe-wordpress/README.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import base64
import pathlib
import posixpath
import re
import sys
from urllib.parse import urljoin, urlsplit

ENTRADA_PADRAO = pathlib.Path("dist/ifpe")
CURSOS = {
    "ads": "ADS",
    "engenharia-de-software": "Engenharia de Software",
}
SAIDA_PADRAO = pathlib.Path("dist/portais-cursos.wxr")

ATTR = re.compile(r"""(?P<attr>href|src)=("(?P<q>[^"]*)"|'(?P<q2>[^']*)'|(?P<bare>[^\s>]+))""")
SCRIPT = re.compile(r"<script\b[^>]*\bsrc=(\"[^\"]*\"|'[^']*'|[^\s>]+)[^>]*>\s*</script>", re.I)
AJUSTE_WORDPRESS = """<style id="portais-ajuste-wordpress">
/* O tema do WordPress limita a largura do conteúdo, o que espreme grades de
   duas colunas do portal (hero do curso, ficha rápida). Libera a largura e
   remove o recuo automático apenas dentro do conteúdo importado. */
.wp-block-post-content.is-layout-constrained > *,
.wp-block-post-content .is-layout-constrained > *,
.entry-content > * {
  max-width: none !important;
  margin-left: 0 !important;
  margin-right: 0 !important;
}
.wp-block-post-content { --wp--style--global--content-size: 100%; --wp--style--global--wide-size: 100%; }
.portais-conteudo { width: 100%; }
</style>
"""

DADOS_JSON = re.compile(
    r"<script\b[^>]*type=[\"']?application/json[\"']?[^>]*>.*?</script>", re.I | re.S
)
MAIN = re.compile(r"<main\b[^>]*>(.*?)</main>", re.S | re.I)
TITLE_TAG = re.compile(r"<title>(.*?)</title>", re.S | re.I)
H1 = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.S | re.I)
TAGS = re.compile(r"<[^>]+>")


def texto(html: str) -> str:
    return re.sub(r"\s+", " ", TAGS.sub(" ", html)).strip()


def cdata(valor: str) -> str:
    return "<![CDATA[" + valor.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def esc(valor: str) -> str:
    return (
        str(valor)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def coletar(entrada: pathlib.Path) -> list[dict]:
    """Lista as páginas garantindo que o pai venha antes dos filhos.

    O importador do WordPress resolve ``post_parent`` pelo que já processou;
    se um filho vier antes do pai, ele é criado na raiz e o slug ganha sufixo.
    """
    paginas = []
    for arquivo in entrada.rglob("index.html"):
        rel = arquivo.parent.relative_to(entrada).as_posix()
        rel = "" if rel == "." else rel
        paginas.append({"rel": rel, "arquivo": arquivo})
    paginas.sort(key=lambda item: (item["rel"].count("/") if item["rel"] else -1, item["rel"]))
    return paginas


def extrair(html: str) -> dict:
    principal = MAIN.search(html)
    conteudo = principal.group(1) if principal else html

    titulo = ""
    h1 = H1.search(conteudo)
    if h1:
        titulo = texto(h1.group(1))
    if not titulo:
        achado = TITLE_TAG.search(html)
        if achado:
            titulo = texto(achado.group(1)).split(" · ")[0].strip()

    # O tema carrega o JS fora de <main>: coleta da página inteira.
    scripts = [m.group(1).strip("'\"") for m in SCRIPT.finditer(html)]
    conteudo = SCRIPT.sub("", conteudo)

    # Componentes interativos (matriz, horários) recebem os dados em um bloco
    # <script type="application/json"> fora de <main>. Sem ele o JS não monta nada.
    dados = DADOS_JSON.findall(html)

    # href pode vir antes ou depois de rel, então analisamos cada <link>.
    css: list[str] = []
    for tag in re.findall(r"<link\b[^>]*>", html, re.I):
        if not re.search(r"rel=\"?stylesheet", tag, re.I):
            continue
        achado = re.search(r"href=(\"([^\"]*)\"|'([^']*)'|([^\s>]+))", tag, re.I)
        if achado:
            css.append(achado.group(2) or achado.group(3) or achado.group(4))
    return {"titulo": titulo, "conteudo": conteudo, "scripts": scripts, "css": css, "dados": dados}


def resolver(conteudo: str, canonica: str, imagens: str, pagina_rel: str) -> str:
    """Reescreve URLs relativas para absolutas.

    Links usam o endereço final da página. Imagens preservam o caminho dentro do
    pacote (cada curso tem a sua pasta img/) e só trocam o host.
    """

    def troca(m: re.Match) -> str:
        valor = m.group("q") or m.group("q2") or m.group("bare") or ""
        if not valor or valor.startswith(("#", "mailto:", "tel:", "data:", "javascript:")):
            return m.group(0)
        if m.group("attr") == "src":
            if valor.startswith(("http://", "https://", "//")):
                absoluto = valor
            else:
                relativo = posixpath.normpath(posixpath.join(pagina_rel or ".", valor))
                absoluto = imagens.rstrip("/") + "/" + relativo.lstrip("./")
        else:
            absoluto = urljoin(canonica, valor)
        return f'{m.group("attr")}="{absoluto}"'

    return ATTR.sub(troca, conteudo)


def links_externos(refs: list[str]) -> str:
    """Mantém folhas de estilo remotas (ex.: Google Fonts) como <link>."""
    externos = [r for r in refs if r.startswith(("http://", "https://", "//"))]
    if not externos:
        return ""
    return "".join(f'<link rel="stylesheet" href="{esc(r)}">' for r in externos) + "\n"


def inline_css(entrada: pathlib.Path, pagina_dir: pathlib.Path, refs: list[str]) -> str:
    partes = []
    for ref in refs:
        if ref.startswith(("http://", "https://", "//")):
            continue
        arquivo = (pagina_dir / urljoin("", ref)).resolve()
        try:
            arquivo.relative_to(entrada.resolve())
        except ValueError:
            continue
        if arquivo.suffix == ".css" and arquivo.exists():
            partes.append(arquivo.read_text(encoding="utf-8", errors="ignore"))
    if not partes:
        return ""
    return "<style>\n" + "\n".join(partes) + "\n</style>\n"


def carregador_base64(dados_json: list[str], js: str) -> str:
    """Embute JSON e JS em base64.

    O WordPress aplica ``wptexturize``/``convert_chars`` no conteúdo e transforma
    ``&`` em ``&#038;``, o que quebra qualquer JavaScript embutido. Base64 usa
    apenas letras, dígitos, ``+``, ``/`` e ``=``, então passa intacto.
    """

    def u(texto: str) -> str:
        return base64.b64encode(texto.encode("utf-8")).decode("ascii")

    partes = [
        "(function(){",
        'function d(b){var s=atob(b),a=new Uint8Array(s.length);'
        'for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);'
        'return new TextDecoder().decode(a)}',
        "var c=document.currentScript,p=c.parentNode;",
    ]
    for bloco in dados_json:
        identificador = re.search(r"\bid=\"?([^\s\">]+)", bloco, re.I)
        alvo = identificador.group(1) if identificador else "dados"
        interno = re.sub(r"^\s*<script[^>]*>|</script>\s*$", "", bloco.strip(), flags=re.I)
        partes.append(
            f'var m=document.createElement("script");m.type="application/json";'
            f'm.id="{alvo}";m.textContent=d("{u(interno)}");'
            "p.insertBefore(m,c);"
        )
    if js.strip():
        partes.append(
            f'var s=document.createElement("script");s.textContent=d("{u(js)}");'
            "p.appendChild(s);"
        )
    partes.append("})()")
    return "<script>" + "".join(partes) + "</script>\n"


def inline_js(entrada: pathlib.Path, pagina_dir: pathlib.Path, refs: list[str]) -> str:
    partes = []
    for ref in refs:
        arquivo = (pagina_dir / urljoin("", ref)).resolve()
        try:
            arquivo.relative_to(entrada.resolve())
        except ValueError:
            continue
        if arquivo.suffix == ".js" and arquivo.exists():
            partes.append(arquivo.read_text(encoding="utf-8", errors="ignore"))
    if not partes:
        return ""
    # ';' evita que IIFEs de arquivos diferentes se colem (ASI).
    return "\n<script>\n" + ";\n".join(partes) + "\n</script>\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=pathlib.Path, default=ENTRADA_PADRAO)
    parser.add_argument("--saida", type=pathlib.Path, default=SAIDA_PADRAO)
    parser.add_argument(
        "--base-url",
        required=True,
        help="Endereço final do portal, com barra final. Ex.: https://portal.ifpe.edu.br/belojardim/cursos/",
    )
    parser.add_argument(
        "--imagens-base",
        help="Base para resolver imagens. Útil para apontar ao GitHub Pages durante a importação.",
    )
    parser.add_argument(
        "--css",
        choices=("inline", "link"),
        default="inline",
        help="Embutir o CSS em cada página (inline) ou referenciar o pacote publicado (link).",
    )
    parser.add_argument(
        "--js",
        choices=("base64", "inline", "nenhum"),
        default="base64",
        help=(
            "Como embutir o JavaScript. 'base64' (padrão) sobrevive ao wptexturize do "
            "WordPress; 'inline' insere o código direto, mas o WordPress corrompe '&'."
        ),
    )
    parser.add_argument(
        "--rascunho",
        action="store_true",
        help="Importar as páginas como rascunho, para revisão antes de publicar.",
    )
    parser.add_argument(
        "--sem-anexos",
        action="store_true",
        help="Não declarar imagens como anexos (elas permanecem apontando para a origem).",
    )
    parser.add_argument(
        "--sem-ajuste",
        action="store_true",
        help="Não incluir o CSS que libera a largura do conteúdo no tema do WordPress.",
    )
    parser.add_argument(
        "--titulos-repetidos",
        choices=("qualificar", "manter"),
        default="qualificar",
        help=(
            "O importador do WordPress descarta página com título já existente. "
            "'qualificar' acrescenta o curso ao título repetido (recomendado)."
        ),
    )
    parser.add_argument(
        "--prefixo",
        default="",
        help="Prefixo nos slugs (ex.: cursos-) para evitar conflito com páginas existentes.",
    )
    args = parser.parse_args()

    entrada = args.entrada.resolve()
    if not entrada.exists():
        print(f"Pacote não encontrado: {entrada}. Rode ./scripts/build_ifpe.sh.", file=sys.stderr)
        return 1

    base = args.base_url if args.base_url.endswith("/") else args.base_url + "/"
    imagens = args.imagens_base or base
    if not imagens.endswith("/"):
        imagens += "/"

    paginas = coletar(entrada)
    if not paginas:
        print("Nenhuma página encontrada.", file=sys.stderr)
        return 1

    ids: dict[str, int] = {}
    for indice, pagina in enumerate(paginas, start=1):
        ids[pagina["rel"]] = 1000 + indice

    partes = urlsplit(base)
    site = f"{partes.scheme}://{partes.netloc}"
    agora = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
    status = "draft" if args.rascunho else "publish"

    # O WordPress Importer ignora páginas com título + data já existentes.
    # Títulos iguais entre cursos (ex.: "Matriz curricular") recebem o curso.
    brutos = []
    for pagina in paginas:
        html = pagina["arquivo"].read_text(encoding="utf-8", errors="ignore")
        dados = extrair(html)
        brutos.append((pagina, dados, dados["titulo"]))

    contagem: dict[str, int] = {}
    for _, _, titulo in brutos:
        contagem[titulo] = contagem.get(titulo, 0) + 1

    qualificados: dict[str, str] = {}
    for pagina, dados, titulo in brutos:
        final = titulo
        if args.titulos_repetidos == "qualificar" and contagem.get(titulo, 0) > 1:
            raiz = pagina["rel"].split("/")[0] if pagina["rel"] else ""
            rotulo = CURSOS.get(raiz, "Portal")
            final = f"{titulo} — {rotulo}"
        qualificados[pagina["rel"]] = final

    itens: list[str] = []
    total_css = 0
    anexos: dict[str, dict] = {}

    for pagina in paginas:
        rel = pagina["rel"]
        html = pagina["arquivo"].read_text(encoding="utf-8", errors="ignore")
        dados = extrair(html)
        dados["titulo"] = qualificados.get(rel, dados["titulo"])

        canonica = urljoin(base, rel + "/" if rel else "")
        conteudo = resolver(dados["conteudo"], canonica, imagens, rel)

        pagina_dir = (entrada / rel) if rel else entrada
        fontes = links_externos(dados["css"])
        if not args.sem_ajuste:
            fontes = AJUSTE_WORDPRESS + fontes
        if args.css == "inline":
            estilo = inline_css(entrada, pagina_dir, dados["css"])
            total_css += len(estilo)
            conteudo = fontes + estilo + conteudo
        else:
            conteudo = fontes + conteudo

        if args.js == "base64":
            codigo = inline_js(entrada, pagina_dir, dados["scripts"])
            codigo = codigo.replace("<script>", "").replace("</script>", "")
            if dados["dados"] or codigo.strip():
                conteudo += carregador_base64(dados["dados"], codigo)
        elif args.js == "inline":
            conteudo = "\n".join(dados["dados"]) + conteudo
            conteudo += inline_js(entrada, pagina_dir, dados["scripts"])

        for src in re.findall(r"<img\b[^>]*\bsrc=(\"([^\"]*)\"|'([^']*)'|([^\s>]+))", conteudo, re.I):
            url_imagem = src[1] or src[2] or src[3]
            if not url_imagem.startswith(("http://", "https://")):
                continue
            if not re.search(r"\.(png|jpe?g|webp|gif|svg)(\?|$)", url_imagem, re.I):
                continue
            anexos.setdefault(url_imagem, {"pagina": rel, "ids": ids[rel]})

        if rel == "":
            slug = "cursos"
            pai = 0
        else:
            partes_rel = rel.split("/")
            slug = partes_rel[-1]
            pai_rel = "/".join(partes_rel[:-1])
            pai = ids.get(pai_rel, ids.get("", 0))
        slug = f"{args.prefixo}{slug}"

        itens.append(
            f"""  <item>
    <title>{esc(dados['titulo'] or slug)}</title>
    <link>{esc(canonica)}</link>
    <pubDate>{agora}</pubDate>
    <dc:creator>{cdata('admin')}</dc:creator>
    <guid isPermaLink="false">{esc(site)}/?page_id={ids[rel]}</guid>
    <description></description>
    <content:encoded>{cdata(conteudo)}</content:encoded>
    <excerpt:encoded>{cdata('')}</excerpt:encoded>
    <wp:post_id>{ids[rel]}</wp:post_id>
    <wp:post_date>{cdata(dt.date.today().isoformat() + ' 00:00:00')}</wp:post_date>
    <wp:post_date_gmt>{cdata(dt.date.today().isoformat() + ' 00:00:00')}</wp:post_date_gmt>
    <wp:comment_status>{cdata('closed')}</wp:comment_status>
    <wp:ping_status>{cdata('closed')}</wp:ping_status>
    <wp:post_name>{cdata(slug)}</wp:post_name>
    <wp:status>{cdata(status)}</wp:status>
    <wp:post_parent>{pai}</wp:post_parent>
    <wp:menu_order>0</wp:menu_order>
    <wp:post_type>{cdata('page')}</wp:post_type>
    <wp:post_password>{cdata('')}</wp:post_password>
    <wp:is_sticky>0</wp:is_sticky>
  </item>"""
        )

    if not args.sem_anexos:
        base_id = 5000
        for indice, (url_imagem, info) in enumerate(sorted(anexos.items()), start=1):
            nome = url_imagem.rsplit("/", 1)[-1].split("?")[0] or "arquivo"
            extensao = nome.rsplit(".", 1)[-1].lower() if "." in nome else ""
            mime = {
                "png": "image/png",
                "jpg": "image/jpeg",
                "jpeg": "image/jpeg",
                "webp": "image/webp",
                "gif": "image/gif",
                "svg": "image/svg+xml",
            }.get(extensao, "application/octet-stream")
            slug_anexo = re.sub(r"[^a-z0-9]+", "-", nome.rsplit(".", 1)[0].lower()).strip("-")
            itens.append(
                f"""  <item>
    <title>{esc(nome)}</title>
    <link>{esc(url_imagem)}</link>
    <pubDate>{agora}</pubDate>
    <dc:creator>{cdata('admin')}</dc:creator>
    <guid isPermaLink="false">{esc(url_imagem)}</guid>
    <description></description>
    <content:encoded>{cdata('')}</content:encoded>
    <excerpt:encoded>{cdata('')}</excerpt:encoded>
    <wp:post_id>{base_id + indice}</wp:post_id>
    <wp:post_date>{cdata(dt.date.today().isoformat() + ' 00:00:00')}</wp:post_date>
    <wp:post_date_gmt>{cdata(dt.date.today().isoformat() + ' 00:00:00')}</wp:post_date_gmt>
    <wp:comment_status>{cdata('closed')}</wp:comment_status>
    <wp:ping_status>{cdata('closed')}</wp:ping_status>
    <wp:post_name>{cdata(slug_anexo)}</wp:post_name>
    <wp:status>{cdata('inherit')}</wp:status>
    <wp:post_parent>{info['ids']}</wp:post_parent>
    <wp:menu_order>0</wp:menu_order>
    <wp:post_type>{cdata('attachment')}</wp:post_type>
    <wp:post_password>{cdata('')}</wp:post_password>
    <wp:is_sticky>0</wp:is_sticky>
    <wp:attachment_url>{esc(url_imagem)}</wp:attachment_url>
    <wp:post_mime_type>{cdata(mime)}</wp:post_mime_type>
  </item>"""
            )

    documento = f"""<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0"
  xmlns:excerpt="http://wordpress.org/export/1.2/excerpt/"
  xmlns:content="http://purl.org/rss/1.0/modules/content/"
  xmlns:wfw="http://wellformedweb.org/CommentAPI/"
  xmlns:dc="http://purl.org/dc/elements/1.1/"
  xmlns:wp="http://wordpress.org/export/1.2/">
<channel>
  <title>Portais dos cursos — IFPE Campus Belo Jardim</title>
  <link>{esc(base)}</link>
  <description>Páginas dos portais de ADS e Engenharia de Software.</description>
  <pubDate>{agora}</pubDate>
  <language>pt-BR</language>
  <wp:wxr_version>1.2</wp:wxr_version>
  <wp:base_site_url>{esc(site)}</wp:base_site_url>
  <wp:base_blog_url>{esc(base)}</wp:base_blog_url>
  <wp:author>
    <wp:author_id>1</wp:author_id>
    <wp:author_login>{cdata('admin')}</wp:author_login>
    <wp:author_email>{cdata('')}</wp:author_email>
    <wp:author_display_name>{cdata('Coordenação')}</wp:author_display_name>
    <wp:author_first_name>{cdata('')}</wp:author_first_name>
    <wp:author_last_name>{cdata('')}</wp:author_last_name>
  </wp:author>
  <generator>scripts/gerar_wxr.py</generator>
{chr(10).join(itens)}
</channel>
</rss>
"""

    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(documento, encoding="utf-8")

    tamanho = args.saida.stat().st_size / 1048576
    print(f"Páginas: {len(paginas)}")
    print(f"Anexos: {0 if args.sem_anexos else len(anexos)}")
    print(f"Modo CSS: {args.css}" + (f" (~{total_css // 1024} KB no total)" if args.css == "inline" else ""))
    print(f"JavaScript: {args.js}")
    print(f"Status: {status}")
    print(f"Saída: {args.saida} ({tamanho:.1f} MB)")
    print()
    print("Importe em WordPress → Ferramentas → Importar → WordPress.")
    print("Marque 'Baixar e importar anexos' para trazer as imagens.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
