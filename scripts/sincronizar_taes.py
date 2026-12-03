#!/usr/bin/env python3
"""Gera o cadastro de TAEs de cada site a partir de dados/taes.yaml.

O arquivo central é a única fonte editável. Cada site recebe apenas os TAEs
cujo campo `cursos` inclui o identificador do curso.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
VALID_COURSES = set(SITES)
ORDER = [
    "nome",
    "cargo",
    "setor",
    "cursos",
    "email",
    "telefone",
    "atendimento",
    "atribuicoes",
    "foto",
    "foto_posicao",
    "lattes",
    "orcid",
]


def clean(value: Any) -> str:
    return " ".join(str(value or "").split())


def ordered(item: dict) -> dict:
    out: dict[str, Any] = {}
    for field in ORDER:
        value = item.get(field)
        if value in (None, "", []):
            continue
        out[field] = value
    for field, value in item.items():
        if field in out or field in ORDER:
            continue
        if value not in (None, "", []):
            out[field] = value
    return out


def main() -> int:
    source = ROOT / "dados" / "taes.yaml"
    if not source.exists():
        print(f"Arquivo central não encontrado: {source}", file=sys.stderr)
        return 1

    data = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    taes = data.get("taes") or []

    seen: set[str] = set()
    for item in taes:
        name = clean(item.get("nome"))
        if not name:
            print("Há um TAE sem nome em dados/taes.yaml.", file=sys.stderr)
            return 1
        if name in seen:
            print(f"TAE duplicado: {name}", file=sys.stderr)
            return 1
        seen.add(name)
        courses = item.get("cursos") or []
        if not courses:
            print(f"TAE sem cursos: {name}", file=sys.stderr)
            return 1
        unknown = set(courses) - VALID_COURSES
        if unknown:
            print(f"Cursos inválidos em {name}: {sorted(unknown)}", file=sys.stderr)
            return 1

    for course, site_dir in SITES.items():
        selected = [ordered(item) for item in taes if course in (item.get("cursos") or [])]
        path = site_dir / "data" / "taes.yaml"
        header = (
            "# ARQUIVO GERADO a partir de dados/taes.yaml.\n"
            "# Não edite manualmente: altere a fonte central e rode scripts/sincronizar_taes.py.\n"
        )
        text = header + yaml.safe_dump(
            {"taes": selected},
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=1000,
        )
        previous = path.read_text(encoding="utf-8") if path.exists() else ""
        if text != previous:
            path.write_text(text, encoding="utf-8")
        print(f"{course}: {len(selected)} TAE(s)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
