#!/usr/bin/env python3
"""Verifica se os arquivos públicos de discentes respeitam o consentimento.

Falha quando:

* ``sites/<curso>/data/discentes.yaml`` contém estudante sem autorização aprovada
  para a versão vigente do termo;
* o arquivo de agregados contém algum campo que não seja contagem;
* existe honraria de estudante não autorizado.

Uso:
    python3 scripts/verificar_privacidade.py
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
# Campos permitidos no arquivo de agregados: somente contagens e rótulos.
AGG_KEYS = {
    "meta",
    "atualizado_em",
    "total",
    "totais",
    "em_curso",
    "egressos",
    "turmas",
    "anos_ingresso",
    "por_ano",
    "por_turma",
    "ano",
    "ano_ingresso",
    "turma",
    "estudantes",
}


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value if value is not None else "")).strip()


def slugify(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value if value is not None else ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", text.lower()))


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def walk_keys(node: Any) -> set[str]:
    keys: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            keys.add(str(key))
            keys |= walk_keys(value)
    elif isinstance(node, list):
        for item in node:
            keys |= walk_keys(item)
    return keys


def main() -> int:
    problems: list[str] = []

    for course, site in SITES.items():
        public = load_yaml(site / "data" / "discentes.yaml")
        consent = load_yaml(site / "data" / "consentimentos.yaml")
        aggregates = load_yaml(site / "data" / "discentes_agregados.yaml")

        version = str((public.get("consentimento") or {}).get("versao") or "")
        allowed = {
            slugify(item.get("nome"))
            for item in (consent.get("discentes") or [])
            if item.get("autorizado") and str(item.get("versao") or "") == version
        }

        for student in public.get("discentes") or []:
            name = clean(student.get("nome"))
            if not name:
                problems.append(f"{course}: registro sem nome em discentes.yaml")
                continue
            if slugify(name) not in allowed:
                problems.append(
                    f"{course}: '{name}' está em discentes.yaml sem autorização vigente"
                )

        for honor in public.get("honrarias") or []:
            name = clean(honor.get("discente"))
            if name and slugify(name) not in allowed:
                problems.append(
                    f"{course}: honraria de '{name}' sem autorização vigente"
                )

        if aggregates:
            unknown = walk_keys(aggregates) - AGG_KEYS
            if unknown:
                problems.append(
                    f"{course}: chaves inesperadas em discentes_agregados.yaml: "
                    + ", ".join(sorted(unknown))
                )
            for group in ("por_ano", "por_turma"):
                for row in aggregates.get(group) or []:
                    if not isinstance(row, dict):
                        problems.append(f"{course}: {group} com item inválido")
                        continue
                    for key, value in row.items():
                        if key in {"turma"}:
                            continue
                        if not isinstance(value, int):
                            problems.append(
                                f"{course}: {group}.{key} deveria ser número, veio {value!r}"
                            )

        total_students = len(public.get("discentes") or [])
        print(
            f"{course}: {total_students} estudante(s) público(s) · "
            f"{len(allowed)} autorização(ões) vigente(s)"
        )

    if problems:
        print("\nFalhas de privacidade:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        print(
            "\nRode scripts/sincronizar_discentes.py para regerar os arquivos públicos.",
            file=sys.stderr,
        )
        return 1

    print("Nenhum dado de estudante sem autorização nos arquivos públicos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
