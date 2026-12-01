#!/usr/bin/env python3
"""Processa termos de consentimento assinados.

Etapas:
  1. lê PDF/DOCX/TXT da pasta termos/<curso>/
  2. extrai nome, turma, autorização, foto, links, versão, data e protocolo
  3. grava/atualiza a planilha termos/consolidado-consentimentos.xlsx
  4. após revisão humana, gera os arquivos públicos sites/<curso>/data/consentimentos.yaml

A planilha e os termos assinados são dados pessoais e não devem ser versionados.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

import yaml
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parent.parent
TERMS = ROOT / "termos"
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
SPREADSHEET = TERMS / "consolidado-consentimentos.xlsx"
COLUMNS = [
    "Arquivo",
    "Curso",
    "Nome",
    "Turma",
    "Autorizado",
    "Foto",
    "Links",
    "Versão",
    "Data",
    "Protocolo",
    "Status",
    "Observações",
]
STATUSES = ("Revisar", "Aprovado", "Rejeitado", "Arquivo ausente")
FIELDS = {
    "nome": r"^\s*Nome(?:\s+completo)?\s*:\s*(.+?)\s*$",
    "turma": r"^\s*Turma\s*:\s*(.+?)\s*$",
    "autorizado": r"^\s*Autorizo a publicação dos meus dados(?: neste portal)?\s*:\s*(SIM|NÃO|NAO)\s*$",
    "foto": r"^\s*Autorizo a publicação da minha foto\s*:\s*(SIM|NÃO|NAO)\s*$",
    "links": r"^\s*Autorizo a publicação de links(?: acadêmicos/profissionais)?\s*:\s*(SIM|NÃO|NAO)\s*$",
    "versao": r"^\s*Vers[ãa]o do termo\s*:\s*(\d{4}-\d{2}-\d{2})\s*$",
    "data": r"^\s*Data\s*:\s*(\d{2}/\d{2}/\d{4})\s*$",
    "protocolo": r"^\s*Protocolo\s*:\s*(.+?)\s*$",
}


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip(" _\t")


def normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text.casefold()).strip()


def normalize_yes_no(value: str) -> str:
    normalized = normalize_name(value).upper()
    if normalized in {"SIM", "S"}:
        return "SIM"
    if normalized in {"NAO", "NÃO", "N"}:
        return "NÃO"
    return "REVISAR"


def site_data(course: str) -> dict[str, Any]:
    path = SITES[course] / "data" / "discentes.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def current_version(course: str) -> str:
    consent = (site_data(course).get("consentimento") or {})
    return str(consent.get("versao") or "").strip()


def text_from(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8", errors="ignore")
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("Instale pypdf: pip install -r scripts/requirements.txt") from exc
        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("Instale python-docx: pip install -r scripts/requirements.txt") from exc
        document = Document(str(path))
        parts = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.extend(cell.text for cell in row.cells)
        return "\n".join(parts)
    return ""


def extract(path: Path, course: str) -> dict[str, str]:
    text = text_from(path)
    if not text.strip():
        return {
            "Nome": "",
            "Turma": "",
            "Autorizado": "REVISAR",
            "Foto": "NÃO",
            "Links": "NÃO",
            "Versão": current_version(course),
            "Data": "",
            "Protocolo": "",
            "Status": "Revisar",
            "Observações": "Sem texto extraível; revise o documento e preencha a planilha.",
        }

    values: dict[str, str] = {}
    for key, pattern in FIELDS.items():
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        values[key] = clean(match.group(1)) if match else ""

    notes: list[str] = []
    if not values.get("nome"):
        notes.append("Nome não encontrado.")
    if not values.get("autorizado"):
        notes.append("Autorização não encontrada.")
    if not values.get("versao"):
        values["versao"] = current_version(course)
        notes.append("Versão assumida a partir do cadastro do curso.")
    if not values.get("data"):
        notes.append("Data não encontrada.")
    if not values.get("protocolo"):
        values["protocolo"] = ""

    return {
        "Nome": values.get("nome", ""),
        "Turma": values.get("turma", ""),
        "Autorizado": normalize_yes_no(values.get("autorizado", "")),
        "Foto": normalize_yes_no(values.get("foto", "")),
        "Links": normalize_yes_no(values.get("links", "")),
        "Versão": values.get("versao", ""),
        "Data": values.get("data", ""),
        "Protocolo": values.get("protocolo", ""),
        "Status": "Revisar",
        "Observações": " ".join(notes),
    }


def read_existing() -> dict[str, dict[str, str]]:
    if not SPREADSHEET.exists():
        return {}
    workbook = load_workbook(SPREADSHEET, data_only=True)
    sheet = workbook["Consentimentos"] if "Consentimentos" in workbook.sheetnames else workbook.active
    headers = [str(cell.value or "").strip() for cell in sheet[1]]
    existing: dict[str, dict[str, str]] = {}
    for row in sheet.iter_rows(min_row=2, values_only=True):
        data = {headers[index]: "" if value is None else str(value).strip() for index, value in enumerate(row) if index < len(headers)}
        key = data.get("Arquivo", "")
        if key:
            existing[key] = data
    return existing


def write_spreadsheet(rows: list[dict[str, str]]) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Consentimentos"
    sheet.append(COLUMNS)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DDEEDD")
        cell.alignment = Alignment(vertical="center", wrap_text=True)

    for row in rows:
        sheet.append([row.get(column, "") for column in COLUMNS])

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{chr(64 + len(COLUMNS))}{max(1, len(rows) + 1)}"
    widths = {
        "A": 38, "B": 20, "C": 34, "D": 12, "E": 12,
        "F": 10, "G": 10, "H": 14, "I": 14, "J": 18,
        "K": 14, "L": 60,
    }
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width
    for row in range(2, len(rows) + 2):
        for column in range(1, len(COLUMNS) + 1):
            sheet.cell(row, column).alignment = Alignment(vertical="top", wrap_text=True)

    yes_no = DataValidation(type="list", formula1='"SIM,NÃO"', allow_blank=True)
    status = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"', allow_blank=False)
    sheet.add_data_validation(yes_no)
    sheet.add_data_validation(status)
    yes_no.add(f"E2:G{max(2, len(rows) + 1)}")
    status.add(f"K2:K{max(2, len(rows) + 1)}")

    instructions = workbook.create_sheet("Instruções")
    instructions["A1"] = "Revisão dos termos de consentimento"
    instructions["A1"].font = Font(bold=True, size=14)
    lines = [
        "1. Confira cada termo assinado e preencha/corrija Nome, Turma, Autorizado, Foto e Links.",
        "2. Altere Status para Aprovado somente após conferir a assinatura e a versão do termo.",
        "3. Use Rejeitado para recusas e Revisar para pendências.",
        "4. Não inclua CPF, matrícula, endereço ou outros dados sensíveis.",
        "5. Depois rode: python3 scripts/processar_termos.py --publicar",
        "6. Somente linhas Aprovadas, com Autorizado=SIM e versão vigente, serão publicadas.",
        "7. Esta planilha e os termos assinados não devem ser versionados nem publicados.",
    ]
    for index, line in enumerate(lines, start=3):
        instructions.cell(index, 1, line)
    instructions.column_dimensions["A"].width = 100

    SPREADSHEET.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(SPREADSHEET)


def scan() -> list[dict[str, str]]:
    existing = read_existing()
    rows: list[dict[str, str]] = []
    for course in SITES:
        folder = TERMS / course
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".pdf", ".docx", ".txt", ".md"}:
                continue
            relative = path.relative_to(TERMS).as_posix()
            row = {"Arquivo": relative, "Curso": course, **extract(path, course)}
            previous = existing.get(relative, {})
            if previous.get("Status") in STATUSES:
                row["Status"] = previous["Status"]
            if previous.get("Status") in {"Aprovado", "Rejeitado"}:
                # Preserva correções humanas feitas depois da extração.
                for field in ("Nome", "Turma", "Autorizado", "Foto", "Links", "Versão", "Data", "Protocolo"):
                    if previous.get(field):
                        row[field] = previous[field]
            if previous.get("Observações"):
                row["Observações"] = previous["Observações"]
            rows.append(row)
    return rows


def normalize_date(value: str) -> str:
    try:
        parsed = dt.datetime.strptime(value.strip(), "%d/%m/%Y").date()
        return parsed.isoformat()
    except ValueError:
        return value.strip()


def publish() -> int:
    if not SPREADSHEET.exists():
        print(f"Planilha não encontrada: {SPREADSHEET}", file=sys.stderr)
        print("Rode primeiro: python3 scripts/processar_termos.py", file=sys.stderr)
        return 1
    workbook = load_workbook(SPREADSHEET, data_only=True)
    sheet = workbook["Consentimentos"] if "Consentimentos" in workbook.sheetnames else workbook.active
    headers = [str(cell.value or "").strip() for cell in sheet[1]]
    rows = []
    for values in sheet.iter_rows(min_row=2, values_only=True):
        row = {headers[index]: "" if value is None else str(value).strip() for index, value in enumerate(values) if index < len(headers)}
        if row.get("Arquivo"):
            rows.append(row)

    for course, site_dir in SITES.items():
        version = current_version(course)
        students = (site_data(course).get("discentes") or [])
        by_name = {normalize_name(student.get("nome", "")): student for student in students}
        published = []
        for row in rows:
            if row.get("Curso") != course or row.get("Status") != "Aprovado":
                continue
            if row.get("Autorizado") != "SIM":
                continue
            if row.get("Versão") != version:
                print(f"! {row.get('Arquivo')}: versão diferente da vigente ({version})", file=sys.stderr)
                continue
            student = by_name.get(normalize_name(row.get("Nome", "")))
            if student is None:
                print(f"! {row.get('Arquivo')}: discente não encontrado em {course}: {row.get('Nome')}", file=sys.stderr)
                continue
            published.append({
                "nome": student["nome"],
                "autorizado": True,
                "versao": version,
                "data": normalize_date(row.get("Data", "")),
                "protocolo": row.get("Protocolo", ""),
                "foto": row.get("Foto") == "SIM",
                "links": row.get("Links") == "SIM",
            })

        path = site_dir / "data" / "consentimentos.yaml"
        header = (
            "# Gerado por scripts/processar_termos.py a partir da planilha privada de consentimentos.\n"
            "# Contém apenas autorizações aprovadas; não editar manualmente.\n"
        )
        text = header + yaml.safe_dump(
            {"versao": version, "discentes": published},
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=1000,
        )
        path.write_text(text, encoding="utf-8")
        print(f"{course}: {len(published)} consentimento(s) publicado(s)")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publicar", action="store_true", help="Gera os YAMLs públicos a partir da planilha revisada.")
    args = parser.parse_args()

    if args.publicar:
        return publish()

    if not TERMS.exists():
        print(f"Pasta não encontrada: {TERMS}", file=sys.stderr)
        return 1
    rows = scan()
    write_spreadsheet(rows)
    print(f"Planilha consolidada: {SPREADSHEET}")
    print(f"Termos encontrados: {len(rows)}")
    print("Revise a planilha e depois rode: python3 scripts/processar_termos.py --publicar")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
