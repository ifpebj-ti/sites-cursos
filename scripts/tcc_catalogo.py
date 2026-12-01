#!/usr/bin/env python3
"""Leitura e escrita do catálogo de TCCs em YAML ou planilha.

O catálogo pode ser mantido em:

  tccs/catalogo.yaml    (texto)
  tccs/catalogo.xlsx    (planilha, para quem não usa YAML)

Quando os dois existem, a planilha tem prioridade e um aviso é emitido.
Use ``fonte="yaml"`` ou ``fonte="xlsx"`` para forçar uma das opções.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable

import yaml

from catalogo_comum import (  # noqa: F401  (reexportados)
    clean,
    fold,
    normalize_ano,
    normalize_curso,
    normalize_semestre,
    require_openpyxl,
    split_list,
)

ROOT = Path(__file__).resolve().parent.parent
CATALOG_YAML = ROOT / "tccs" / "catalogo.yaml"
CATALOG_XLSX = ROOT / "tccs" / "catalogo.xlsx"
MODELO_XLSX = ROOT / "themes" / "ifpe-curso" / "static" / "tccs" / "modelo-catalogo.xlsx"

FIELDS: list[tuple[str, str, int]] = [
    ("curso", "Curso", 26),
    ("titulo", "Título", 52),
    ("autor", "Autor", 30),
    ("orientador", "Orientador", 30),
    ("coorientador", "Coorientador", 26),
    ("ano", "Ano", 8),
    ("semestre", "Semestre", 11),
    ("resumo", "Resumo", 60),
    ("palavras_chave", "Palavras-chave", 34),
    ("pdf", "PDF", 42),
    ("doi", "DOI", 26),
    ("processo", "Processo", 34),
]

CURSOS = ("ADS", "Engenharia de Software")

INSTRUCOES = [
    ("Como usar esta planilha", ""),
    ("", ""),
    ("1.", "Preencha uma linha por TCC na aba Catálogo. Não altere os títulos das colunas."),
    ("2.", "Salve o arquivo como tccs/catalogo.xlsx no repositório do portal."),
    ("3.", "Coloque o PDF do trabalho em themes/ifpe-curso/static/tccs/acervo/<semestre>/<slug>/tcc.pdf"),
    ("4.", "Preencha a coluna PDF com o caminho relativo, por exemplo: acervo/2026.2/ana-silva/tcc.pdf"),
    ("5.", "Rode: python3 scripts/vincular_tccs.py"),
    ("6.", "Confira o resultado com: python3 scripts/avaliar_tccs.py"),
    ("", ""),
    ("Coluna", "O que preencher"),
    ("Curso", "Escolha ADS ou Engenharia de Software na lista."),
    ("Título", "Título completo do trabalho, igual ao PDF."),
    ("Autor", "Nome completo do estudante. Use ponto e vírgula para duplas: Ana Silva; Bruno Souza"),
    ("Orientador", "Nome completo do docente orientador."),
    ("Coorientador", "Opcional."),
    ("Ano", "Ano da defesa, com quatro dígitos. Ex.: 2026"),
    ("Semestre", "Semestre da defesa. Ex.: 2026.2"),
    ("Resumo", "Resumo do trabalho, em texto corrido."),
    ("Palavras-chave", "Separe por ponto e vírgula. Ex.: TCC; Engenharia de Software; Testes"),
    ("PDF", "Caminho do arquivo dentro de static/tccs, ou uma URL completa."),
    ("DOI", "Somente o DOI, sem https://doi.org/. Opcional."),
    ("Processo", "Opcional. Pasta privada dos documentos assinados, relativa à raiz do repositório."),
    ("", ""),
    ("Exemplo de linha", ""),
    ("Curso", "Engenharia de Software"),
    ("Título", "Um estudo sobre qualidade de software"),
    ("Autor", "Ana Silva"),
    ("Orientador", "Nome do Docente"),
    ("Ano", "2026"),
    ("Semestre", "2026.2"),
    ("Resumo", "Resumo do trabalho em texto corrido."),
    ("Palavras-chave", "Qualidade; Testes"),
    ("PDF", "acervo/2026.2/ana-silva/tcc.pdf"),
]

_HEADER_ALIASES = {
    "curso": "curso",
    "titulo": "titulo",
    "autor": "autor",
    "autores": "autor",
    "orientador": "orientador",
    "coorientador": "coorientador",
    "ano": "ano",
    "semestre": "semestre",
    "resumo": "resumo",
    "palavras chave": "palavras_chave",
    "palavraschave": "palavras_chave",
    "pdf": "pdf",
    "arquivo": "pdf",
    "doi": "doi",
    "processo": "processo",
}


def normalize_entry(raw: dict) -> dict:
    """Padroniza um registro vindo de YAML ou planilha."""
    semestre = normalize_semestre(raw.get("semestre"))
    entry = {
        "curso": normalize_curso(raw.get("curso")),
        "titulo": clean(raw.get("titulo")),
        "autor": clean(raw.get("autor")),
        "orientador": clean(raw.get("orientador")),
        "coorientador": clean(raw.get("coorientador")),
        "ano": normalize_ano(raw.get("ano"), semestre),
        "semestre": semestre,
        "resumo": clean(raw.get("resumo")),
        "palavras_chave": split_list(raw.get("palavras_chave")),
        "pdf": clean(raw.get("pdf")),
        "doi": re.sub(r"^https?://(dx\.)?doi\.org/", "", clean(raw.get("doi")), flags=re.I),
        "processo": clean(raw.get("processo")),
    }
    if not entry["ano"] and entry["semestre"]:
        entry["ano"] = entry["semestre"][:4]
    return entry


def read_yaml(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = data if isinstance(data, list) else (data.get("tccs") or [])
    return [normalize_entry(item) for item in items if isinstance(item, dict)]


def read_xlsx(path: Path) -> list[dict]:
    require_openpyxl()
    from openpyxl import load_workbook

    workbook = load_workbook(path, data_only=True, read_only=True)
    sheet = workbook["Catálogo"] if "Catálogo" in workbook.sheetnames else workbook.worksheets[0]

    header: dict[int, str] | None = None
    entries: list[dict] = []
    for row in sheet.iter_rows(values_only=True):
        if row is None:
            continue
        cells = list(row)
        if header is None:
            mapped = {}
            for index, value in enumerate(cells):
                key = _HEADER_ALIASES.get(fold(value).replace("-", " ").replace("_", " "))
                if key:
                    mapped[index] = key
            if "titulo" in mapped.values():
                header = mapped
            continue
        if not any(clean(cell) for cell in cells):
            continue
        raw = {key: cells[index] if index < len(cells) else None for index, key in header.items()}
        entry = normalize_entry(raw)
        if not entry["titulo"] and not entry["autor"]:
            continue
        entries.append(entry)
    workbook.close()
    return entries


def resolve_source(path: Path | None = None, fonte: str = "auto") -> tuple[Path | None, str]:
    """Escolhe o arquivo de catálogo e informa o formato."""
    if path is not None:
        suffix = path.suffix.lower()
        return (path if path.exists() else None), ("xlsx" if suffix == ".xlsx" else "yaml")

    if fonte == "yaml":
        return (CATALOG_YAML if CATALOG_YAML.exists() else None), "yaml"
    if fonte == "xlsx":
        return (CATALOG_XLSX if CATALOG_XLSX.exists() else None), "xlsx"

    if CATALOG_XLSX.exists():
        if CATALOG_YAML.exists():
            print(
                "Aviso: catálogo em YAML e em planilha encontrados; usando tccs/catalogo.xlsx.",
            )
        return CATALOG_XLSX, "xlsx"
    if CATALOG_YAML.exists():
        return CATALOG_YAML, "yaml"
    return None, "yaml"


def load_entries(
    path: Path | None = None,
    fonte: str = "auto",
) -> tuple[list[dict], Path | None, str]:
    resolved, kind = resolve_source(path, fonte)
    if resolved is None:
        return [], None, kind
    entries = read_xlsx(resolved) if kind == "xlsx" else read_yaml(resolved)
    return entries, resolved, kind


def write_template(path: Path | str = MODELO_XLSX) -> Path:
    """Cria a planilha-modelo com validação e instruções."""
    path = Path(path)
    require_openpyxl()
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Catálogo"

    header_fill = PatternFill("solid", fgColor="1F6F43")
    header_font = Font(bold=True, color="FFFFFF")
    for column, (_, label, width) in enumerate(FIELDS, start=1):
        cell = sheet.cell(row=1, column=column, value=label)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.column_dimensions[cell.column_letter].width = width
    sheet.row_dimensions[1].height = 28
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{sheet.cell(row=1, column=len(FIELDS)).column_letter}1"

    # Semestre e DOI como texto, para preservar "2026.2".
    text_columns = {key for key, _, _ in FIELDS if key in {"semestre", "doi", "processo", "pdf"}}
    for column, (key, _, _) in enumerate(FIELDS, start=1):
        if key in text_columns:
            for row in range(2, 1001):
                sheet.cell(row=row, column=column).number_format = "@"

    curso_column = "A"
    validation = DataValidation(
        type="list",
        formula1='"' + ",".join(CURSOS) + '"',
        allow_blank=True,
        showDropDown=False,
    )
    validation.error = "Escolha ADS ou Engenharia de Software."
    validation.errorTitle = "Curso inválido"
    validation.prompt = "Escolha o curso na lista."
    validation.promptTitle = "Curso"
    sheet.add_data_validation(validation)
    validation.add(f"{curso_column}2:{curso_column}1000")

    instructions = workbook.create_sheet("Instruções")
    instructions.column_dimensions["A"].width = 22
    instructions.column_dimensions["B"].width = 92
    for row, (left, right) in enumerate(INSTRUCOES, start=1):
        instructions.cell(row=row, column=1, value=left)
        cell = instructions.cell(row=row, column=2, value=right)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if right == "" and left and not left[0].isdigit():
            instructions.cell(row=row, column=1).font = Font(bold=True, size=12)

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path
