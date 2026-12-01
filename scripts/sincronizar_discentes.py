#!/usr/bin/env python3
"""Converte o catálogo privado de discentes nos arquivos públicos de cada curso.

A planilha (ou o YAML de trabalho) fica em ``discentes/``, pasta local e ignorada
pelo Git. Ela pode conter todos os estudantes, inclusive os que ainda não
consentiram.

O que é versionado:

  sites/<curso>/data/discentes.yaml            apenas estudantes autorizados
  sites/<curso>/data/discentes_agregados.yaml  apenas contagens, sem nomes

A conversão não sobrescreve cegamente:

* campos preenchidos na planilha atualizam o registro existente;
* células vazias preservam o valor já gravado no YAML (foto, posição, links);
* estudantes ausentes da planilha são mantidos, salvo ``--remover-ausentes``;
* cada execução mostra o que entrou, saiu, mudou ou permaneceu.
"""
from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
from typing import Any

import yaml

from catalogo_comum import clean, slugify
from discentes_catalogo import (
    CATALOG_XLSX,
    CATALOG_YAML,
    MODELO_XLSX,
    load_entries,
    write_template,
)

ROOT = Path(__file__).resolve().parent.parent
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
TODAY = dt.date.today().isoformat()
DEFAULT_CONSENT = {
    "termo": "termo-de-consentimento-discentes",
    "versao": "2026-11-30",
    "vigente": True,
    "agregados": True,
}

ORDER = [
    "nome",
    "turma",
    "ano_ingresso",
    "situacao",
    "ano_conclusao",
    "foto",
    "foto_posicao",
    "linkedin",
    "orcid",
    "lattes",
]
ORDER_HONOR = ["titulo", "discente", "turma", "ano", "descricao"]
INTERNAL = {"curso", "chave"}
NUMERIC_FIELDS = {"ano_ingresso", "ano_conclusao", "ano"}

LABELS = {
    "nome": "nome",
    "turma": "turma",
    "ano_ingresso": "ano de ingresso",
    "situacao": "situação",
    "ano_conclusao": "ano de conclusão",
    "foto": "foto",
    "foto_posicao": "posição da foto",
    "linkedin": "LinkedIn",
    "orcid": "ORCID",
    "lattes": "Lattes",
}


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def as_int(value: Any) -> int:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return 0


def key_of(name: Any) -> str:
    return slugify(clean(name))


def coerce_types(record: dict) -> dict:
    out = dict(record)
    for field in NUMERIC_FIELDS:
        value = out.get(field)
        if value in (None, ""):
            continue
        number = as_int(value)
        if number:
            out[field] = number
    return out


def ordered(record: dict, fields: list[str] | None = None) -> dict:
    fields = fields or ORDER
    out: dict[str, Any] = {}
    for field in fields:
        value = record.get(field)
        if value not in (None, "", []):
            out[field] = value
    for field, value in record.items():
        if field in out or field in fields or field in INTERNAL:
            continue
        if value not in (None, "", []):
            out[field] = value
    return out


def merge(existing: dict, incoming: dict) -> tuple[dict, list[tuple[str, Any, Any]]]:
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
    if result.get("situacao") == "cursando":
        result.pop("ano_conclusao", None)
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


def merge_collection(
    existing: list[dict],
    incoming: list[dict],
    key_fn,
    remover_ausentes: bool,
    fields: list[str] | None = None,
) -> tuple[list[dict], dict[str, list]]:
    report: dict[str, list] = {"novos": [], "alterados": [], "mantidos": [], "removidos": []}
    existing_by_key = {}
    for item in existing:
        existing_by_key.setdefault(key_fn(item), item)

    result: list[dict] = []
    seen: set[str] = set()
    for item in incoming:
        key = key_fn(item)
        if not key:
            continue
        item = coerce_types(item)
        seen.add(key)
        if key in existing_by_key:
            merged, changes = merge(coerce_types(existing_by_key[key]), item)
            result.append(ordered(merged, fields))
            if changes:
                report["alterados"].append((merged.get("nome") or merged.get("titulo"), describe(changes)))
        else:
            result.append(ordered(item, fields))
            report["novos"].append(item.get("nome") or item.get("titulo"))

    for key, item in existing_by_key.items():
        if key in seen:
            continue
        label = item.get("nome") or item.get("titulo")
        if remover_ausentes:
            report["removidos"].append(label)
        else:
            result.append(ordered(coerce_types(item), fields))
            report["mantidos"].append(label)
    return result, report


def consent_state(course: str) -> tuple[dict[str, dict], dict]:
    """Autorizações válidas para a versão vigente do termo."""
    site = SITES[course]
    data = load_yaml(site / "data" / "consentimentos.yaml")
    config = load_yaml(site / "data" / "discentes.yaml").get("consentimento") or DEFAULT_CONSENT
    current = str(config.get("versao") or data.get("versao") or "")
    allowed: dict[str, dict] = {}
    for item in data.get("discentes") or []:
        if not item.get("autorizado"):
            continue
        if str(item.get("versao") or "") != current:
            continue
        key = key_of(item.get("nome"))
        if key:
            allowed[key] = item
    return allowed, config


def aggregates(students: list[dict]) -> dict:
    """Somente contagens; nenhum nome."""
    em_curso = [item for item in students if item.get("situacao") != "egresso"]
    egressos = [item for item in students if item.get("situacao") == "egresso"]

    years: dict[int, dict[str, int]] = {}
    turmas: dict[str, dict[str, Any]] = {}
    for item in students:
        year = as_int(item.get("ano_ingresso"))
        entry = years.setdefault(year, {"ano": year, "em_curso": 0, "egressos": 0, "total": 0})
        if item.get("situacao") == "egresso":
            entry["egressos"] += 1
        else:
            entry["em_curso"] += 1
        entry["total"] += 1

        turma = clean(item.get("turma"))
        if turma:
            row = turmas.setdefault(turma, {"turma": turma, "ano_ingresso": year, "estudantes": 0})
            row["estudantes"] += 1
            if not row.get("ano_ingresso"):
                row["ano_ingresso"] = year

    return {
        "meta": {
            "atualizado_em": TODAY,
            "total": len(students),
        },
        "totais": {
            "em_curso": len(em_curso),
            "egressos": len(egressos),
            "turmas": len(turmas),
            "anos_ingresso": len(years),
        },
        "por_ano": sorted(years.values(), key=lambda item: item["ano"], reverse=True),
        "por_turma": sorted(turmas.values(), key=lambda item: (item["ano_ingresso"], item["turma"]), reverse=True),
    }


def public_diff(previous: list[dict], current: list[dict]) -> tuple[list[str], list[str]]:
    previous_keys = {key_of(item.get("nome")): item for item in previous}
    current_keys = {key_of(item.get("nome")): item for item in current}
    entraram = [current_keys[k]["nome"] for k in current_keys if k not in previous_keys]
    sairam = [previous_keys[k]["nome"] for k in previous_keys if k not in current_keys]
    return entraram, sairam


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, help="Catálogo alternativo (.yaml ou .xlsx).")
    parser.add_argument(
        "--fonte",
        choices=("auto", "yaml", "xlsx"),
        default="auto",
        help="Fonte do catálogo: auto (planilha se existir), yaml ou xlsx.",
    )
    parser.add_argument(
        "--gerar-modelo",
        nargs="?",
        const=MODELO_XLSX,
        type=Path,
        metavar="ARQUIVO",
        help="Gera a planilha-modelo e encerra.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Mostra o resultado sem gravar.")
    parser.add_argument(
        "--remover-ausentes",
        action="store_true",
        help="Remove do catálogo os registros que não estão mais na planilha.",
    )
    args = parser.parse_args()

    if args.gerar_modelo:
        destino = write_template(args.gerar_modelo)
        print(f"Modelo de planilha: {destino}")
        return 0

    if args.catalogo is None and not CATALOG_XLSX.exists() and not CATALOG_YAML.exists():
        print(
            "Nenhum catálogo encontrado. Crie "
            f"{CATALOG_XLSX.relative_to(ROOT)} ou {CATALOG_YAML.relative_to(ROOT)}, "
            "ou rode com --gerar-modelo. Os arquivos atuais foram mantidos."
        )
        return 0

    discentes, honrarias, source, kind = load_entries(args.catalogo, args.fonte)
    if source is None:
        print("Catálogo não encontrado; nada foi alterado.")
        return 1

    try:
        source_label = str(source.relative_to(ROOT))
    except ValueError:
        source_label = str(source)
    print(f"Catálogo privado: {source_label} ({kind})")
    print(f"Modo: {'simulação' if args.dry_run else 'gravação'}\n")

    unknown_course = [
        item.get("nome") or "(sem nome)"
        for item in discentes
        if not item.get("curso")
    ]
    for name in unknown_course:
        print(f"Aviso: curso não reconhecido em {name}; registro ignorado.")

    names = {key_of(item.get("nome")) for item in discentes if item.get("nome")}
    unknown = sorted(
        {
            item["discente"]
            for item in honrarias
            if item.get("discente") and key_of(item["discente"]) not in names
        }
    )

    for course, site in SITES.items():
        public_path = site / "data" / "discentes.yaml"
        aggregate_path = site / "data" / "discentes_agregados.yaml"
        current = load_yaml(public_path)
        allowed, consent = consent_state(course)

        incoming_students = [item for item in discentes if item.get("curso") == course]
        incoming_honors = [item for item in honrarias if item.get("curso") == course]

        catalog, student_report = merge_collection(
            current.get("discentes") or [],
            incoming_students,
            lambda item: key_of(item.get("nome")),
            args.remover_ausentes,
        )
        honors_catalog, honor_report = merge_collection(
            current.get("honrarias") or [],
            incoming_honors,
            lambda item: f"{key_of(item.get('discente'))}::{key_of(item.get('titulo'))}",
            args.remover_ausentes,
            ORDER_HONOR,
        )

        students = [item for item in catalog if key_of(item.get("nome")) in allowed]
        honors = [item for item in honors_catalog if key_of(item.get("discente")) in allowed]

        students.sort(key=lambda item: (as_int(item.get("ano_ingresso")), item.get("nome") or ""), reverse=True)
        honors.sort(key=lambda item: as_int(item.get("ano")), reverse=True)

        entraram, sairam = public_diff(current.get("discentes") or [], students)
        totals = aggregates(catalog)

        print(f"{course}:")
        for name in entraram:
            print(f"  + publicado: {name}")
        for name in sairam:
            print(f"  - retirado: {name} (sem autorização vigente)")
        for name, change in student_report["alterados"]:
            print(f"  ~ catálogo: {name} — {change}")
        for name in student_report["mantidos"]:
            print(f"  = catálogo: {name} (ausente da planilha; mantido)")
        for name in student_report["removidos"]:
            print(f"  - catálogo: {name} (removido)")
        for name in honor_report["novos"]:
            print(f"  + honraria no catálogo: {name}")
        print(
            f"  catálogo: {len(catalog)} estudante(s) · publicado: {len(students)}"
            f" · honrarias publicadas: {len(honors)}"
        )

        header = (
            "# Discentes e egressos do curso.\n"
            "# Gerado por scripts/sincronizar_discentes.py a partir do catálogo privado\n"
            f"# {source_label}. Atualizado em {TODAY}. Não editar manualmente.\n"
            "# Contém apenas estudantes com consentimento aprovado e vigente.\n"
        )
        public_doc = {"consentimento": consent, "discentes": students, "honrarias": honors}
        public_text = header + yaml.safe_dump(
            public_doc, allow_unicode=True, sort_keys=False, default_flow_style=False, width=1000
        )

        agg_header = (
            "# Contagens de discentes do curso. Gerado por scripts/sincronizar_discentes.py.\n"
            "# Somente números: nenhum nome, link ou dado individual.\n"
        )
        aggregate_text = agg_header + yaml.safe_dump(
            totals, allow_unicode=True, sort_keys=False, default_flow_style=False, width=1000
        )

        if args.dry_run:
            print(f"\n--- {public_path.relative_to(ROOT)} (prévia) ---\n{public_text}")
            print(f"--- {aggregate_path.relative_to(ROOT)} (prévia) ---\n{aggregate_text}")
        else:
            public_path.write_text(public_text, encoding="utf-8")
            aggregate_path.write_text(aggregate_text, encoding="utf-8")
        print()

    for name in unknown:
        print(f"Aviso: honraria para discente não cadastrado: {name}")
    if not args.dry_run:
        print("Revise o diff e faça o commit de sites/*/data/discentes*.yaml.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
