#!/usr/bin/env python3
"""Converte o catálogo de TCCs e gera os dados de cada curso.

Entrada (nesta ordem):

  tccs/catalogo.xlsx   planilha local, não versionada
  tccs/catalogo.yaml   YAML versionado

Quando a planilha existe, ela é convertida para ``tccs/catalogo.yaml`` antes de
gerar ``sites/<curso>/data/tccs.yaml``. A conversão preserva campos que a
planilha não cobre e mantém registros ausentes dela.

Os PDFs e documentos ficam em themes/ifpe-curso/static/tccs/.
O script não acessa repositórios externos.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import unicodedata
from pathlib import Path

import yaml

from tcc_catalogo import CATALOG_XLSX, CATALOG_YAML, MODELO_XLSX, load_entries, split_list, write_template

ROOT = Path(__file__).resolve().parent.parent
CATALOG = CATALOG_YAML
STATIC_TCCS = ROOT / "themes" / "ifpe-curso" / "static" / "tccs"
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
TODAY = dt.date.today().isoformat()


def clean(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text.casefold()).strip()


def slugify(value: str) -> str:
    text = unicodedata.normalize("NFKD", value)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", text.lower()))


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def student_links(course: str) -> dict[str, str]:
    site = SITES[course]
    discentes = load_yaml(site / "data" / "discentes.yaml")
    consent = load_yaml(site / "data" / "consentimentos.yaml")
    version = str((discentes.get("consentimento") or {}).get("versao") or "")
    allowed = {
        normalize_name(item.get("nome", ""))
        for item in (consent.get("discentes") or [])
        if item.get("autorizado") and str(item.get("versao") or "") == version
    }
    result: dict[str, str] = {}
    for item in discentes.get("discentes") or []:
        name = clean(item.get("nome"))
        if name and normalize_name(name) in allowed:
            result[normalize_name(name)] = slugify(name)
    return result


def teacher_links(course: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in (load_yaml(ROOT / "dados" / "docentes.yaml").get("docentes") or []):
        if course not in (item.get("cursos") or []):
            continue
        name = clean(item.get("nome"))
        if name:
            result[normalize_name(name)] = clean(item.get("slug")) or slugify(name)
    return result


def normalize_record(item: dict, course: str) -> dict | None:
    title = clean(item.get("titulo"))
    author = clean(item.get("autor"))
    if not title or not author:
        return None
    semester = clean(item.get("semestre"))
    year = clean(item.get("ano"))
    if not year and re.match(r"^\d{4}", semester):
        year = semester[:4]
    pdf = clean(item.get("pdf"))
    if pdf and not pdf.startswith("http"):
        pdf = f"tccs/{pdf.lstrip('/')}"
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", clean(item.get("doi")), flags=re.I)
    return {
        "titulo": title,
        "slug": slugify(clean(item.get("slug")) or title),
        "autor": author,
        "orientador": clean(item.get("orientador")),
        "coorientador": clean(item.get("coorientador")),
        "ano": year,
        "semestre": semester,
        "resumo": clean(item.get("resumo")),
        "palavras_chave": [clean(x) for x in (item.get("palavras_chave") or []) if clean(x)],
        "pdf_url": pdf,
        "doi": doi,
        "curso": course,
    }


ORDER = [
    "curso",
    "titulo",
    "autor",
    "orientador",
    "coorientador",
    "ano",
    "semestre",
    "resumo",
    "palavras_chave",
    "pdf",
    "doi",
    "processo",
]


def ordered(record: dict) -> dict:
    out: dict = {}
    for field in ORDER:
        value = record.get(field)
        if value in (None, "", []):
            continue
        out[field] = value
    for field, value in record.items():
        if field in out or field in ORDER:
            continue
        if value not in (None, "", []):
            out[field] = value
    return out


def merge(existing: dict, incoming: dict) -> tuple[dict, list[tuple[str, object, object]]]:
    result = dict(existing)
    changes: list[tuple[str, object, object]] = []
    for field, value in incoming.items():
        if value in (None, "", []):
            continue
        old = result.get(field)
        if old == value:
            continue
        changes.append((field, old, value))
        result[field] = value
    return result, changes


def convert(incoming: list[dict], current: list[dict], remover_ausentes: bool) -> tuple[list[dict], dict[str, list]]:
    """Aplica a planilha sobre o YAML, sem apagar o que ela não cobre."""
    report: dict[str, list] = {"novos": [], "alterados": [], "mantidos": [], "removidos": []}

    def key(item: dict) -> str:
        return slugify(clean(item.get("titulo")))

    existing = {key(item): item for item in current if item.get("titulo")}
    result: list[dict] = []
    seen: set[str] = set()
    for item in incoming:
        identifier = key(item)
        if not identifier:
            continue
        seen.add(identifier)
        if identifier in existing:
            merged, changes = merge(existing[identifier], item)
            result.append(ordered(merged))
            if changes:
                report["alterados"].append((item.get("titulo"), changes))
        else:
            result.append(ordered(item))
            report["novos"].append(item.get("titulo"))

    for identifier, item in existing.items():
        if identifier in seen:
            continue
        if remover_ausentes:
            report["removidos"].append(item.get("titulo"))
        else:
            result.append(ordered(item))
            report["mantidos"].append(item.get("titulo"))
    return result, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, help="Arquivo de catálogo alternativo (.yaml ou .xlsx).")
    parser.add_argument(
        "--gerar-modelo",
        nargs="?",
        const=MODELO_XLSX,
        type=Path,
        metavar="ARQUIVO",
        help="Gera a planilha-modelo do catálogo e encerra.",
    )
    parser.add_argument(
        "--converter",
        action="store_true",
        help="Converte tccs/catalogo.xlsx para tccs/catalogo.yaml antes de gerar os sites.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Mostra o resultado sem gravar.")
    parser.add_argument(
        "--remover-ausentes",
        action="store_true",
        help="Remove do YAML os TCCs que não estão mais na planilha.",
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
                f"Planilha não encontrada: {planilha}. Gere o modelo com --gerar-modelo."
            )
            return 1
        records, path, kind = load_entries(planilha, "xlsx")
    else:
        records, path, kind = load_entries(args.catalogo, "yaml")
        if CATALOG_XLSX.exists():
            print(
                "Aviso: tccs/catalogo.xlsx existe; use --converter para aplicá-la ao YAML."
            )

    if path is None:
        print(
            "Catálogo não encontrado. Crie tccs/catalogo.yaml, "
            "tccs/catalogo.xlsx ou rode com --gerar-modelo."
        )
        return 1
    try:
        source_label = str(path.relative_to(ROOT))
    except ValueError:
        source_label = str(path)
    print(f"Catálogo: {source_label} ({kind})")

    if kind == "xlsx":
        current = load_yaml(CATALOG) if CATALOG.exists() else {}
        previous = current if isinstance(current, list) else (current.get("tccs") or [])
        records, report = convert(records, previous, args.remover_ausentes)
        if any(report.values()):
            for title in report["novos"]:
                print(f"  + {title}")
            for title, changes in report["alterados"]:
                detail = "; ".join(
                    f"{field}: {old!r} → {new!r}" if old not in (None, "", []) else f"{field}: {new!r}"
                    for field, old, new in changes
                )
                print(f"  ~ {title} — {detail}")
            for title in report["mantidos"]:
                print(f"  = {title} (ausente da planilha; mantido)")
            for title in report["removidos"]:
                print(f"  - {title} (removido)")
        else:
            print("  sem alterações no catálogo")

        if args.dry_run:
            print("\n--- tccs/catalogo.yaml (prévia) ---")
            print(yaml.safe_dump({"tccs": records}, allow_unicode=True, sort_keys=False, width=1000))
            return 0

        header = (
            "# Catálogo de TCCs.\n"
            "# Gerado por scripts/vincular_tccs.py a partir da planilha local\n"
            f"# {source_label}. Atualizado em {TODAY}.\n"
            "# A planilha não é versionada; este YAML é a fonte versionada.\n"
        )
        CATALOG.parent.mkdir(parents=True, exist_ok=True)
        CATALOG.write_text(
            header + yaml.safe_dump({"tccs": records}, allow_unicode=True, sort_keys=False, default_flow_style=False, width=1000),
            encoding="utf-8",
        )
        print(f"YAML atualizado: {CATALOG.relative_to(ROOT)}")
        # Os dados dos sites derivam do YAML versionado, não da planilha privada.
        source_label = str(CATALOG.relative_to(ROOT))

    for name in [
        item.get("titulo") or "(sem título)"
        for item in records
        if isinstance(item, dict) and not item.get("curso")
    ]:
        print(f"Aviso: curso não reconhecido em {name}; TCC ignorado.")

    for course, site in SITES.items():
        students = student_links(course)
        teachers = teacher_links(course)
        entries: list[dict] = []
        for item in records:
            if not isinstance(item, dict):
                continue
            item_course = clean(item.get("curso") or "engenharia-de-software")
            if item_course != course:
                continue
            record = normalize_record(item, course)
            if not record:
                continue
            authors = split_list(record["autor"]) or [record["autor"]]
            record["autores"] = [
                {"nome": name, "slug": students.get(normalize_name(name), "")}
                for name in authors
            ]
            record["discente_slug"] = record["autores"][0]["slug"] if record["autores"] else ""
            record["orientador_slug"] = teachers.get(normalize_name(record["orientador"]), "") if record["orientador"] else ""
            record["coorientador_slug"] = teachers.get(normalize_name(record["coorientador"]), "") if record["coorientador"] else ""
            entries.append(record)
        entries.sort(key=lambda item: (item["ano"], item["semestre"], item["titulo"]), reverse=True)
        document = {
            "meta": {
                "catalogo": source_label,
                "curso": course,
                "atualizado_em": TODAY,
                "total": len(entries),
            },
            "tccs": entries,
        }
        out = site / "data" / "tccs.yaml"
        header = (
            "# Catálogo de TCCs gerado por scripts/vincular_tccs.py.\n"
            f"# Fonte editável: {source_label}. Não editar manualmente.\n"
        )
        out.write_text(
            header + yaml.safe_dump(
                document,
                allow_unicode=True,
                sort_keys=False,
                default_flow_style=False,
                width=1000,
            ),
            encoding="utf-8",
        )
        linked = sum(1 for item in entries if item["discente_slug"])
        print(f"{course}: {len(entries)} TCC(s), {linked} autor(es) vinculado(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
