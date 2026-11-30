#!/usr/bin/env python3
"""Verifica links internos e ativos do site gerado em public/.

Uso: python3 scripts/check_links.py public /sites-cursos
"""
from __future__ import annotations

import html.parser
import pathlib
import sys
import urllib.parse


class Parser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = dict(attrs)
        for attr in ("href", "src"):
            value = data.get(attr)
            if value:
                self.urls.append(value)


def resolve(url: str, page: pathlib.Path, root: pathlib.Path, base_path: str) -> pathlib.Path | None:
    if url.startswith(("http://", "https://", "mailto:", "tel:", "data:", "javascript:")):
        return None
    url = url.split("#", 1)[0].split("?", 1)[0]
    if not url:
        return None
    if url.startswith(base_path + "/") or url == base_path:
        candidate = root / url[len(base_path):].lstrip("/")
    elif url.startswith("/"):
        candidate = root / url.lstrip("/")
    else:
        candidate = (page.parent / url).resolve()
    if candidate.is_dir():
        candidate = candidate / "index.html"
    return candidate


def main() -> int:
    if len(sys.argv) < 2:
        print("Uso: check_links.py <public> [base_path]", file=sys.stderr)
        return 2
    root = pathlib.Path(sys.argv[1]).resolve()
    base_path = (sys.argv[2] if len(sys.argv) > 2 else "/sites-cursos").rstrip("/")
    broken: list[tuple[pathlib.Path, str]] = []
    checked = 0

    for page in root.rglob("*.html"):
        parser = Parser()
        parser.feed(page.read_text(encoding="utf-8", errors="ignore"))
        for url in parser.urls:
            candidate = resolve(url, page, root, base_path)
            if candidate is None:
                continue
            checked += 1
            try:
                candidate.relative_to(root)
            except ValueError:
                broken.append((page, url + " (fora da raiz)"))
                continue
            if not candidate.exists():
                broken.append((page, url))

    print(f"Links internos verificados: {checked}")
    if broken:
        print(f"Links quebrados: {len(broken)}", file=sys.stderr)
        for page, url in broken[:80]:
            print(f"  {page.relative_to(root)} -> {url}", file=sys.stderr)
        return 1
    print("Nenhum link interno quebrado encontrado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
