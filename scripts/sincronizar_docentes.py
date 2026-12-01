#!/usr/bin/env python3
"""Converte o catálogo de docentes e gera os cadastros de cada site.

Entrada (nesta ordem de prioridade):

  docentes/catalogo.xlsx   planilha local, não versionada
  dados/docentes.yaml      YAML central, versionado

Quando a planilha existe, ela é convertida para ``dados/docentes.yaml`` antes da
distribuição. A conversão preserva campos que a planilha não cobre (foto,
posição, identificadores) e mantém registros ausentes da planilha.

Em seguida, cada site recebe apenas os docentes cujo campo ``cursos`` inclui o
identificador do curso.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any

import yaml

from catalogo_comum import clean, fold
from docentes_catalogo import (
    CATALOG_XLSX,
    CENTRAL_YAML,
    MODELO_XLSX,
    read_xlsx,
    read_yaml,
    write_template,
)

ROOT = Path(__file__).resolve().parent.parent
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
VALID_COURSES = set(SITES)
TODAY = dt.date.today().isoformat()

ORDER = ["nome", "cursos", "coordenacao", "titulacao", "regime", "tempo", "areas", "foto", "orcid", "lattes", "foto_posicao"]
INTERNAL = {"_linha", "_cursos_raw", "_coord_raw"}

LABELS = {
    "nome": "nome",
    "cursos": "cursos",
    "coordenacao": "coordenação",
    "titulacao": "titulação",
    "regime": "regime",
    "tempo": "tempo",
    "areas": "áreas",
    "lattes": "Lattes",
    "orcid": "ORCID",
    "foto": "foto",
    "foto_posicao": "posição da foto",
}


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def key_of(name: Any) -> str:
    return fold(name)


def strip_internal(record: dict) -> dict:
    return {key: value for key, value in record.items() if key not in INTERNAL}


def ordered(record: dict) -> dict:
    out: dict[str, Any] = {}
    for field in ORDER:
        value = record.get(field)
        if value in (None, "", []):
            continue
        out[field] = value
    for field, value in record.items():
        if field in out or field in ORDER:
            continue
        if field in INTERNAL:
            out[field] = value
            continue
        if value not in (None, "", []):
            out[field] = value
    return out


def merge(existing: dict, incoming: dict) -> tuple[dict, list[tuple[str, Any, Any]]]:
    """Aplica a planilha sobre o registo existente, sem apagar campos vazios."""
    result = dict(existing)
    changes: list[tuple[str, Any, Any]] = []
    for field, value in incoming.items():
        if field in INTERNAL or value in (None, "", []):
            continue
        old = result.get(field)
        if old == value:
            continue
        changes.append((field, old, value))
        result[field] = value
    return result, changes


def describe(changes: list[tuple[str, Any, Any]]) -> str:
    parts = []
    for field, old, new in changes:
        label = LABELS.get(field, field)
        if old in (None, "", []):
            parts.append(f"{label}: {new!r}")
        else:
            parts.append(f"{label}: {old!r} → {new!r}")
    return "; ".join(parts)


def convert(incoming: list[dict], current: list[dict], remover_ausentes: bool) -> tuple[list[dict], dict[str, list]]:
    report: dict[str, list] = {"novos": [], "alterados": [], "mantidos": [], "removidos": []}
    existing = {key_of(item.get("nome")): item for item in current}

    result: list[dict] = []
    seen: set[str] = set()
    for item in incoming:
        key = key_of(item.get("nome"))
        if not key:
            continue
        seen.add(key)
        if key in existing:
            merged, changes = merge(existing[key], item)
            result.append(ordered(merged))
            if changes:
                report["alterados"].append((item.get("nome"), describe(changes)))
        else:
            result.append(ordered(item))
            report["novos"].append(item.get("nome"))

    for key, item in existing.items():
        if key in seen:
            continue
        name = item.get("nome")
        if remover_ausentes:
            report["removidos"].append(name)
        else:
            result.append(ordered(item))
            report["mantidos"].append(name)

    return result, report


def validate(docentes: list[dict]) -> list[str]:
    problems: list[str] = []
    seen: set[str] = set()
    for doc in docentes:
        line = doc.get("_linha")
        where = f"linha {line}: " if line else ""
        name = clean(doc.get("nome"))
        if not name:
            problems.append(f"{where}docente sem nome")
            continue
        key = key_of(name)
        if key in seen:
            problems.append(f"{where}docente duplicado: {name}")
            continue
        seen.add(key)
        courses = doc.get("cursos") or []
        if not courses:
            raw = doc.get("_cursos_raw")
            if raw:
                problems.append(
                    f"{where}curso inválido em {name}: {raw!r} (use ADS ou Engenharia de Software)"
                )
            else:
                problems.append(f"{where}docente sem cursos: {name}")
            continue
        unknown = set(courses) - VALID_COURSES
        if unknown:
            problems.append(
                f"{where}cursos inválidos em {name}: {sorted(unknown)} "
                f"(use ADS ou Engenharia de Software)"
            )
        coord = doc.get("coordenacao") or []
        if doc.get("_coord_raw") and not coord:
            problems.append(
                f"{where}coordenação inválida em {name}: {doc['_coord_raw']!r}"
            )
        elif set(coord) - set(courses):
            problems.append(f"{where}coordenação sem vínculo de curso em {name}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, help="Planilha ou YAML alternativo de docentes.")
    parser.add_argument("--dry-run", action="store_true", help="Mostra o resultado sem gravar.")
    parser.add_argument(
        "--remover-ausentes",
        action="store_true",
        help="Remove do YAML central os docentes que não estão mais na planilha.",
    )
    parser.add_argument(
        "--converter",
        action="store_true",
        help="Converte docentes/catalogo.xlsx para dados/docentes.yaml antes de distribuir.",
    )
    parser.add_argument(
        "--gerar-modelo",
        nargs="?",
        const=MODELO_XLSX,
        type=Path,
        metavar="ARQUIVO",
        help="Gera a planilha-modelo de docentes e encerra.",
    )
    args = parser.parse_args()

    if args.gerar_modelo:
        destino = write_template(args.gerar_modelo)
        print(f"Modelo de planilha: {destino}")
        return 0

    if args.converter or (args.catalogo and args.catalogo.suffix.lower() == ".xlsx"):
        planilha = args.catalogo or CATALOG_XLSX
        if not planilha.exists():
            print(
                f"Planilha não encontrada: {planilha}. "
                "Gere o modelo com --gerar-modelo.",
                file=sys.stderr,
            )
            return 1
        incoming = read_xlsx(planilha)
        source = planilha
        from_spreadsheet = True
    else:
        incoming = read_yaml(CENTRAL_YAML)
        source = CENTRAL_YAML
        from_spreadsheet = False
        if CATALOG_XLSX.exists():
            print(
                "Aviso: docentes/catalogo.xlsx existe; use --converter para aplicá-la ao YAML central."
            )

    try:
        source_label = str(source.relative_to(ROOT))
    except ValueError:
        source_label = str(source)
    print(f"Fonte: {source_label}{' (planilha)' if from_spreadsheet else ' (YAML)'}")

    if from_spreadsheet:
        current = load_yaml(CENTRAL_YAML)
        docentes, report = convert(incoming, current.get("docentes") or [], args.remover_ausentes)
    else:
        docentes, report = incoming, {"novos": [], "alterados": [], "mantidos": [], "removidos": []}

    problems = validate(docentes)
    if problems:
        for problem in problems:
            print(f"! {problem}", file=sys.stderr)
        print("Nada foi gravado.", file=sys.stderr)
        return 1

    if from_spreadsheet:
        if any(report.values()):
            for name in report["novos"]:
                print(f"  + {name}")
            for name, change in report["alterados"]:
                print(f"  ~ {name} — {change}")
            for name in report["mantidos"]:
                print(f"  = {name} (ausente da planilha; mantido)")
            for name in report["removidos"]:
                print(f"  - {name} (removido)")
        else:
            print("  sem alterações no catálogo central")

        header = (
            "# Fonte central do corpo docente.\n"
            "# Gerado por scripts/sincronizar_docentes.py a partir da planilha local\n"
            f"# {source_label}. Atualizado em {TODAY}.\n"
            "# A planilha não é versionada; este YAML é a fonte versionada.\n"
        )
        text = header + yaml.safe_dump(
            {"docentes": [strip_internal(ordered(doc)) for doc in docentes]},
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=1000,
        )
        if args.dry_run:
            print(f"\n--- {CENTRAL_YAML.relative_to(ROOT)} (prévia) ---\n{text}")
            return 0
        CENTRAL_YAML.parent.mkdir(parents=True, exist_ok=True)
        previous = CENTRAL_YAML.read_text(encoding="utf-8") if CENTRAL_YAML.exists() else ""
        if text != previous:
            CENTRAL_YAML.write_text(text, encoding="utf-8")
            print(f"  YAML central atualizado: {CENTRAL_YAML.relative_to(ROOT)}")
        else:
            print("  YAML central sem alterações")

    for course, site_dir in SITES.items():
        selected = [doc for doc in docentes if course in (doc.get("cursos") or [])]
        path = site_dir / "data" / "docentes.yaml"
        header = (
            "# ARQUIVO GERADO a partir de dados/docentes.yaml.\n"
            "# Não edite manualmente: altere a fonte central e rode scripts/sincronizar_docentes.py.\n"
        )
        text = header + yaml.safe_dump(
            {"docentes": [strip_internal(ordered(doc)) for doc in selected]},
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=1000,
        )
        previous = path.read_text(encoding="utf-8") if path.exists() and not path.is_symlink() else ""
        if text != previous:
            if path.is_symlink():
                path.unlink()
            if not args.dry_run:
                path.write_text(text, encoding="utf-8")
        print(f"{course}: {len(selected)} docentes")

    if from_spreadsheet and not args.dry_run:
        print("\nRevise o diff de dados/docentes.yaml e faça o commit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
