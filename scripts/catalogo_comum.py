#!/usr/bin/env python3
"""Utilitários compartilhados para catálogos em YAML e planilha."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value if value is not None else "")).strip()


def fold(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value if value is not None else ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text.casefold()).strip()


def slugify(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value if value is not None else ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", text.lower()))


def normalize_curso(value: Any) -> str:
    """Converte rótulos humanos em identificadores de curso.

    Devolve string vazia quando o rótulo não é reconhecido, para que a validação
    possa apontar o erro em vez de adivinhar o curso.
    """
    text = fold(value)
    if not text:
        return ""
    if text in {"engenharia-de-software", "eng software", "eng", "es"}:
        return "engenharia-de-software"
    if "engenharia de software" in text:
        return "engenharia-de-software"
    if text == "ads" or "analise e desenvolvimento" in text:
        return "ads"
    if "engenharia" in text:
        return "engenharia-de-software"
    return ""


def normalize_semestre(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = clean(value).replace(",", ".")
    if not text:
        return ""
    match = re.match(r"^(\d{4})[.\-/ ]?(\d)$", text)
    if match:
        return f"{match.group(1)}.{match.group(2)}"
    return text if not re.match(r"^\d{4}$", text) else ""


def normalize_ano(value: Any, fallback: str = "") -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = clean(value)
    match = re.match(r"^(\d{4})", text)
    if match:
        return match.group(1)
    return fallback[:4] if re.match(r"^\d{4}", fallback) else ""


def split_list(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [clean(item) for item in value if clean(item)]
    text = clean(value)
    if not text:
        return []
    return [part.strip() for part in re.split(r"[;|\n]", text) if part.strip()]


def require_openpyxl() -> None:
    try:
        import openpyxl  # noqa: F401
    except ModuleNotFoundError as exc:  # pragma: no cover
        raise SystemExit(
            "A planilha exige openpyxl. Instale com:\n"
            "  pip install -r scripts/requirements.txt"
        ) from exc


def style_header(sheet, labels: list[str], widths: list[int]) -> None:
    """Cabeçalho destacado, congelado e com filtro automático."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    fill = PatternFill("solid", fgColor="1F6F43")
    font = Font(bold=True, color="FFFFFF")
    for index, label in enumerate(labels, start=1):
        cell = sheet.cell(row=1, column=index, value=label)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.column_dimensions[get_column_letter(index)].width = widths[index - 1]
    sheet.row_dimensions[1].height = 30
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(labels))}1"


def mark_text_columns(sheet, keys: list[str], all_keys: list[str], last_row: int = 1000) -> None:
    """Impede que valores como 2026.2 sejam convertidos em número."""
    from openpyxl.utils import get_column_letter

    for index, key in enumerate(all_keys, start=1):
        if key in keys:
            column = get_column_letter(index)
            for row in range(2, last_row + 1):
                sheet[f"{column}{row}"].number_format = "@"


def add_list_validation(
    sheet,
    column: str,
    values: list[str],
    first_row: int = 2,
    last_row: int = 1000,
    title: str = "",
    message: str = "",
) -> None:
    from openpyxl.worksheet.datavalidation import DataValidation

    validation = DataValidation(
        type="list",
        formula1='"' + ",".join(values) + '"',
        allow_blank=True,
        showDropDown=False,
    )
    validation.error = message or "Escolha um valor da lista."
    validation.errorTitle = title or "Valor inválido"
    if message:
        validation.prompt = message
        validation.promptTitle = title or "Valor"
    sheet.add_data_validation(validation)
    validation.add(f"{column}{first_row}:{column}{last_row}")


def write_instructions(sheet, rows: list[tuple[str, str]]) -> None:
    from openpyxl.styles import Alignment, Font

    sheet.column_dimensions["A"].width = 22
    sheet.column_dimensions["B"].width = 96
    for index, (left, right) in enumerate(rows, start=1):
        sheet.cell(row=index, column=1, value=left)
        cell = sheet.cell(row=index, column=2, value=right)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        if right == "" and left and not left[0].isdigit():
            sheet.cell(row=index, column=1).font = Font(bold=True, size=12)


def coerce_path(path: Path | str) -> Path:
    return path if isinstance(path, Path) else Path(path)
