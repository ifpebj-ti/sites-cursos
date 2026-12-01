#!/usr/bin/env python3
"""Gera os cadastros de docentes de cada site a partir de dados/docentes.yaml.

O arquivo central é a única fonte editável. Cada site recebe apenas os docentes
cujo campo `cursos` inclui o identificador do curso.
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
VALID_COURSES = set(SITES)


def main() -> int:
    source = ROOT / "dados" / "docentes.yaml"
    if not source.exists():
        print(f"Arquivo central não encontrado: {source}", file=sys.stderr)
        return 1

    data = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    docentes = data.get("docentes") or []
    seen: set[str] = set()
    for doc in docentes:
        name = (doc.get("nome") or "").strip()
        if not name:
            print("Há um docente sem nome em dados/docentes.yaml.", file=sys.stderr)
            return 1
        if name in seen:
            print(f"Docente duplicado: {name}", file=sys.stderr)
            return 1
        seen.add(name)
        courses = doc.get("cursos") or []
        if not courses:
            print(f"Docente sem cursos: {name}", file=sys.stderr)
            return 1
        unknown = set(courses) - VALID_COURSES
        if unknown:
            print(f"Cursos inválidos em {name}: {sorted(unknown)}", file=sys.stderr)
            return 1
        coord = doc.get("coordenacao") or []
        if set(coord) - set(courses):
            print(f"Coordenação sem vínculo de curso em {name}.", file=sys.stderr)
            return 1

    for course, site_dir in SITES.items():
        selected = [doc for doc in docentes if course in (doc.get("cursos") or [])]
        path = site_dir / "data" / "docentes.yaml"
        header = (
            "# ARQUIVO GERADO a partir de dados/docentes.yaml.\n"
            "# Não edite manualmente: altere a fonte central e rode scripts/sincronizar_docentes.py.\n"
        )
        text = header + yaml.safe_dump(
            {"docentes": selected},
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=1000,
        )
        previous = path.read_text(encoding="utf-8") if path.exists() and not path.is_symlink() else ""
        if text != previous:
            if path.is_symlink():
                path.unlink()
            path.write_text(text, encoding="utf-8")
        print(f"{course}: {len(selected)} docentes")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
