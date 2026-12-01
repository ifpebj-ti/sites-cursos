#!/usr/bin/env python3
"""Leitura e escrita do catálogo de docentes em YAML ou planilha.

A planilha é uma entrada opcional, mantida localmente:

  docentes/catalogo.xlsx    (planilha, para quem não usa YAML)
  dados/docentes.yaml       (YAML central, versionado)

Quando a planilha existe, ela é convertida para o YAML central.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from catalogo_comum import (
    add_list_validation,
    clean,
    coerce_path,
    fold,
    mark_text_columns,
    normalize_curso,
    require_openpyxl,
    split_list,
    style_header,
    write_instructions,
)

ROOT = Path(__file__).resolve().parent.parent
CATALOG_XLSX = ROOT / "docentes" / "catalogo.xlsx"
CENTRAL_YAML = ROOT / "dados" / "docentes.yaml"
MODELO_XLSX = ROOT / "docentes" / "modelo-catalogo.xlsx"

POSICOES = ("Center", "Top", "Bottom", "Left", "Right", "Smart")

FIELDS: list[tuple[str, str, int]] = [
    ("nome", "Nome", 34),
    ("cursos", "Cursos", 34),
    ("coordenacao", "Coordenação", 20),
    ("titulacao", "Titulação", 18),
    ("regime", "Regime", 24),
    ("tempo", "Tempo (anos)", 12),
    ("areas", "Áreas", 58),
    ("foto", "Foto", 34),
    ("orcid", "ORCID", 20),
    ("lattes", "Lattes", 20),
    ("foto_posicao", "Posição da foto", 16),
]

INSTRUCOES = [
    ("Como usar esta planilha", ""),
    ("", ""),
    ("1.", "Preencha uma linha por docente na aba Docentes."),
    ("2.", "Salve o arquivo como docentes/catalogo.xlsx na raiz do repositório."),
    ("3.", "Rode: python3 scripts/sincronizar_docentes.py"),
    ("4.", "O YAML central (dados/docentes.yaml) é atualizado e distribuído por curso."),
    ("", ""),
    ("Importante", ""),
    ("", "A planilha fica fora do Git: apenas o YAML central é versionado."),
    ("", "A coluna Foto é preenchida pelo importador de fotos; pode deixar em branco."),
    ("", "Campos ausentes na planilha preservam o que já existe no YAML."),
    ("", ""),
    ("Coluna", "O que preencher"),
    ("Nome", "Nome completo do docente."),
    ("Cursos", "Cursos em que atua, separados por ponto e vírgula."),
    ("", "Valores aceitos: ADS; Engenharia de Software"),
    ("Coordenação", "Cursos que coordena, separados por ponto e vírgula. Opcional."),
    ("Titulação", "Ex.: Mestrado, Doutorado, Especialização."),
    ("Regime", "Ex.: Dedicação Exclusiva, 40 horas."),
    ("Tempo (anos)", "Tempo de atuação no IFPE, em anos."),
    ("Áreas", "Áreas de atuação, em texto corrido."),
    ("Lattes", "Identificador do Currículo Lattes. Opcional."),
    ("ORCID", "Identificador ORCID. Opcional."),
    ("Foto", "Deixe em branco: o importador de fotos preenche."),
    ("Posição da foto", "Center, Top, Bottom, Left, Right ou Smart."),
]

_ALIASES = {
    "nome": "nome",
    "nome completo": "nome",
    "docente": "nome",
    "cursos": "cursos",
    "curso": "cursos",
    "coordenacao": "coordenacao",
    "coordenador": "coordenacao",
    "titulacao": "titulacao",
    "regime": "regime",
    "tempo": "tempo",
    "tempo anos": "tempo",
    "tempo de atuacao": "tempo",
    "areas": "areas",
    "areas de atuacao": "areas",
    "lattes": "lattes",
    "curriculo lattes": "lattes",
    "orcid": "orcid",
    "foto": "foto",
    "posicao da foto": "foto_posicao",
    "posicao": "foto_posicao",
}


def _normalize_posicao(value: Any) -> str:
    text = clean(value)
    if not text:
        return ""
    for option in POSICOES:
        if fold(option) == fold(text):
            return option
    return text


def _normalize_cursos(value: Any) -> list[str]:
    items = split_list(value)
    result: list[str] = []
    for item in items:
        course = normalize_curso(item)
        if course and course not in result:
            result.append(course)
    return result


def normalize_docente(raw: dict) -> dict:
    tempo = clean(raw.get("tempo"))
    digits = "".join(ch for ch in tempo if ch.isdigit())
    entry: dict[str, Any] = {
        "nome": clean(raw.get("nome")),
        "cursos": _normalize_cursos(raw.get("cursos")),
        "titulacao": clean(raw.get("titulacao")),
        "regime": clean(raw.get("regime")),
        "tempo": int(digits) if digits else None,
        "areas": clean(raw.get("areas")),
        "lattes": clean(raw.get("lattes")),
        "orcid": clean(raw.get("orcid")),
        "foto": clean(raw.get("foto")),
        "foto_posicao": _normalize_posicao(raw.get("foto_posicao")),
    }
    coordenacao = _normalize_cursos(raw.get("coordenacao"))
    if coordenacao:
        entry["coordenacao"] = coordenacao

    line = raw.get("_linha")
    if line:
        entry["_linha"] = line
    cursos_raw = clean(raw.get("cursos"))
    if cursos_raw and not entry["cursos"]:
        entry["_cursos_raw"] = cursos_raw
    coord_raw = clean(raw.get("coordenacao"))
    if coord_raw and not coordenacao:
        entry["_coord_raw"] = coord_raw
    return entry


def read_yaml(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = data if isinstance(data, list) else (data.get("docentes") or [])
    return [normalize_docente(item) for item in items if isinstance(item, dict)]


def read_xlsx(path: Path) -> list[dict]:
    require_openpyxl()
    from openpyxl import load_workbook

    workbook = load_workbook(path, data_only=True, read_only=True)
    sheet = workbook["Docentes"] if "Docentes" in workbook.sheetnames else workbook.worksheets[0]

    header: dict[int, str] | None = None
    rows: list[dict] = []
    for index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
        if row is None:
            continue
        cells = list(row)
        if header is None:
            mapped: dict[int, str] = {}
            for position, value in enumerate(cells):
                key = _ALIASES.get(fold(value).replace("-", " ").replace("_", " "))
                if key:
                    mapped[position] = key
            if "nome" in mapped.values():
                header = mapped
            continue
        if not any(clean(cell) for cell in cells):
            continue
        raw = {key: cells[position] if position < len(cells) else None for position, key in header.items()}
        raw["_linha"] = index
        entry = normalize_docente(raw)
        if not entry.get("nome"):
            continue
        rows.append(entry)
    workbook.close()
    return rows


def load_entries(path: Path | None = None) -> tuple[list[dict], Path]:
    """Lê a planilha quando existir; caso contrário, o YAML central."""
    if path is not None:
        resolved = coerce_path(path)
        return (read_xlsx(resolved) if resolved.suffix.lower() == ".xlsx" else read_yaml(resolved)), resolved
    if CATALOG_XLSX.exists():
        return read_xlsx(CATALOG_XLSX), CATALOG_XLSX
    return read_yaml(CENTRAL_YAML), CENTRAL_YAML


def write_template(path: Path | str = MODELO_XLSX) -> Path:
    require_openpyxl()
    from openpyxl import Workbook

    path = coerce_path(path)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Docentes"
    style_header(sheet, [label for _, label, _ in FIELDS], [width for _, _, width in FIELDS])
    mark_text_columns(
        sheet,
        {"tempo", "lattes", "orcid", "foto"},
        [key for key, _, _ in FIELDS],
    )
    add_list_validation(sheet, "K", POSICOES, title="Posição da foto", message="Escolha o enquadramento.")
    write_instructions(workbook.create_sheet("Instruções"), INSTRUCOES)

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path
