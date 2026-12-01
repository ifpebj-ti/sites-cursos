#!/usr/bin/env python3
"""Leitura e escrita do catálogo de discentes em YAML ou planilha.

O catálogo pode ser mantido em:

  discentes/catalogo.yaml    (texto)
  discentes/catalogo.xlsx    (planilha, para quem não usa YAML)

Quando os dois existem, a planilha tem prioridade e um aviso é emitido.
Use ``fonte="yaml"`` ou ``fonte="xlsx"`` para forçar uma das opções.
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
    normalize_ano,
    normalize_curso,
    normalize_semestre,
    require_openpyxl,
    slugify,
    split_list,
    style_header,
    write_instructions,
)

ROOT = Path(__file__).resolve().parent.parent
CATALOG_YAML = ROOT / "discentes" / "catalogo.yaml"
CATALOG_XLSX = ROOT / "discentes" / "catalogo.xlsx"
MODELO_XLSX = ROOT / "discentes" / "modelo-catalogo.xlsx"

CURSOS = ("ADS", "Engenharia de Software")
SITUACOES = ("Cursando", "Egresso")
POSICOES = ("Center", "Top", "Bottom", "Left", "Right", "Smart")

FIELDS_DISCENTES: list[tuple[str, str, int]] = [
    ("curso", "Curso", 24),
    ("nome", "Nome", 36),
    ("turma", "Turma", 11),
    ("ano_ingresso", "Ano de ingresso", 15),
    ("situacao", "Situação", 13),
    ("ano_conclusao", "Ano de conclusão", 16),
    ("foto", "Foto", 34),
    ("foto_posicao", "Posição da foto", 16),
    ("linkedin", "LinkedIn", 38),
    ("orcid", "ORCID", 22),
    ("lattes", "Lattes", 22),
]

FIELDS_HONRARIAS: list[tuple[str, str, int]] = [
    ("curso", "Curso", 24),
    ("titulo", "Título", 44),
    ("discente", "Discente", 36),
    ("turma", "Turma", 11),
    ("ano", "Ano", 8),
    ("descricao", "Descrição", 60),
]

INSTRUCOES = [
    ("Como usar esta planilha", ""),
    ("", ""),
    ("1.", "Preencha uma linha por estudante na aba Discentes."),
    ("2.", "Preencha uma linha por premiação na aba Honrarias (opcional)."),
    ("3.", "Salve o arquivo como discentes/catalogo.xlsx no repositório do portal."),
    ("4.", "Rode: python3 scripts/sincronizar_discentes.py"),
    ("5.", "Confira o resultado em sites/<curso>/data/discentes.yaml"),
    ("", ""),
    ("Importante", ""),
    ("", "O nome precisa ser igual ao do termo assinado. É por ele que o sistema encontra a autorização."),
    ("", "Sem consentimento aprovado, o estudante não aparece na relação nominal, apenas nos totais."),
    ("", "A coluna Foto é preenchida automaticamente pelo importador de fotos; pode deixar em branco."),
    ("", "Nunca inclua CPF, matrícula, telefone, e-mail pessoal, notas ou situação de evasão."),
    ("", ""),
    ("Coluna (Discentes)", "O que preencher"),
    ("Curso", "Escolha ADS ou Engenharia de Software na lista."),
    ("Nome", "Nome completo do estudante, igual ao termo assinado."),
    ("Turma", "Turma de ingresso no formato AAAA.S. Ex.: 2026.1"),
    ("Ano de ingresso", "Ano de entrada. Ex.: 2026"),
    ("Situação", "Cursando ou Egresso."),
    ("Ano de conclusão", "Somente para egressos."),
    ("Foto", "Deixe em branco: o importador de fotos preenche o caminho."),
    ("Posição da foto", "Center (padrão), Top, Bottom, Left, Right ou Smart."),
    ("LinkedIn", "URL completa do perfil, se o estudante autorizou links."),
    ("ORCID", "Identificador ORCID, se autorizado."),
    ("Lattes", "Identificador do Currículo Lattes, se autorizado."),
    ("", ""),
    ("Coluna (Honrarias)", "O que preencher"),
    ("Título", "Nome da premiação ou reconhecimento."),
    ("Discente", "Nome do estudante, igual ao da aba Discentes."),
    ("Turma", "Turma do estudante."),
    ("Ano", "Ano da honraria."),
    ("Descrição", "Texto breve sobre a honraria."),
]

_ALIASES_DISCENTES = {
    "curso": "curso",
    "nome": "nome",
    "nome completo": "nome",
    "estudante": "nome",
    "turma": "turma",
    "ano de ingresso": "ano_ingresso",
    "ano ingresso": "ano_ingresso",
    "ingresso": "ano_ingresso",
    "situacao": "situacao",
    "ano de conclusao": "ano_conclusao",
    "ano conclusao": "ano_conclusao",
    "conclusao": "ano_conclusao",
    "foto": "foto",
    "posicao da foto": "foto_posicao",
    "posicao": "foto_posicao",
    "linkedin": "linkedin",
    "orcid": "orcid",
    "lattes": "lattes",
    "curriculo lattes": "lattes",
}

_ALIASES_HONRARIAS = {
    "curso": "curso",
    "titulo": "titulo",
    "discente": "discente",
    "estudante": "discente",
    "turma": "turma",
    "ano": "ano",
    "descricao": "descricao",
}


def _header_map(cells: list[Any], aliases: dict[str, str], required: str) -> dict[int, str] | None:
    mapped: dict[int, str] = {}
    for index, value in enumerate(cells):
        key = aliases.get(fold(value).replace("-", " ").replace("_", " "))
        if key:
            mapped[index] = key
    return mapped if required in mapped.values() else None


def _normalize_situacao(value: Any) -> str:
    text = fold(value)
    if text.startswith("egress") or text in {"concluido", "concluida", "formado", "formada"}:
        return "egresso"
    return "cursando"


def _normalize_posicao(value: Any) -> str:
    """Devolve a posição canônica ou vazio quando não informada."""
    text = clean(value)
    if not text:
        return ""
    for option in POSICOES:
        if fold(option) == fold(text):
            return option
    return text


def normalize_discente(raw: dict) -> dict:
    turma = clean(raw.get("turma"))
    semestre = normalize_semestre(turma)
    if semestre:
        turma = semestre
    situacao = _normalize_situacao(raw.get("situacao"))
    entry: dict[str, Any] = {
        "curso": normalize_curso(raw.get("curso")),
        "nome": clean(raw.get("nome")),
        "turma": turma,
        "ano_ingresso": normalize_ano(raw.get("ano_ingresso"), turma),
        "situacao": situacao,
        "foto": clean(raw.get("foto")),
        "foto_posicao": _normalize_posicao(raw.get("foto_posicao")),
        "linkedin": clean(raw.get("linkedin")),
        "orcid": clean(raw.get("orcid")),
        "lattes": clean(raw.get("lattes")),
    }
    ano_conclusao = normalize_ano(raw.get("ano_conclusao"))
    if situacao == "egresso" and ano_conclusao:
        entry["ano_conclusao"] = ano_conclusao
    entry["chave"] = slugify(entry["nome"])
    return entry


def normalize_honraria(raw: dict) -> dict:
    turma = clean(raw.get("turma"))
    return {
        "curso": normalize_curso(raw.get("curso")),
        "titulo": clean(raw.get("titulo")),
        "discente": clean(raw.get("discente")),
        "turma": turma,
        "ano": normalize_ano(raw.get("ano")),
        "descricao": clean(raw.get("descricao")),
    }


def read_yaml(path: Path) -> tuple[list[dict], list[dict]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    discentes = data if isinstance(data, list) else (data.get("discentes") or [])
    honrarias = [] if isinstance(data, list) else (data.get("honrarias") or [])
    return (
        [normalize_discente(item) for item in discentes if isinstance(item, dict)],
        [normalize_honraria(item) for item in honrarias if isinstance(item, dict)],
    )


def read_xlsx(path: Path) -> tuple[list[dict], list[dict]]:
    require_openpyxl()
    from openpyxl import load_workbook

    workbook = load_workbook(path, data_only=True, read_only=True)

    def read_sheet(name: str, aliases: dict[str, str], required: str, normalize) -> list[dict]:
        if name not in workbook.sheetnames:
            return []
        sheet = workbook[name]
        header: dict[int, str] | None = None
        rows: list[dict] = []
        for row in sheet.iter_rows(values_only=True):
            if row is None:
                continue
            cells = list(row)
            if header is None:
                header = _header_map(cells, aliases, required)
                continue
            if not any(clean(cell) for cell in cells):
                continue
            raw = {key: cells[index] if index < len(cells) else None for index, key in header.items()}
            entry = normalize(raw)
            if not clean(entry.get(required)):
                continue
            rows.append(entry)
        return rows

    discentes = read_sheet("Discentes", _ALIASES_DISCENTES, "nome", normalize_discente)
    honrarias = read_sheet("Honrarias", _ALIASES_HONRARIAS, "titulo", normalize_honraria)
    workbook.close()
    return discentes, honrarias


def resolve_source(path: Path | None = None, fonte: str = "auto") -> tuple[Path | None, str]:
    if path is not None:
        suffix = path.suffix.lower()
        return (path if path.exists() else None), ("xlsx" if suffix == ".xlsx" else "yaml")
    if fonte == "yaml":
        return (CATALOG_YAML if CATALOG_YAML.exists() else None), "yaml"
    if fonte == "xlsx":
        return (CATALOG_XLSX if CATALOG_XLSX.exists() else None), "xlsx"
    if CATALOG_XLSX.exists():
        if CATALOG_YAML.exists():
            print("Aviso: catálogo de discentes em YAML e planilha; usando discentes/catalogo.xlsx.")
        return CATALOG_XLSX, "xlsx"
    if CATALOG_YAML.exists():
        return CATALOG_YAML, "yaml"
    return None, "yaml"


def load_entries(
    path: Path | None = None,
    fonte: str = "auto",
) -> tuple[list[dict], list[dict], Path | None, str]:
    resolved, kind = resolve_source(path, fonte)
    if resolved is None:
        return [], [], None, kind
    discentes, honrarias = read_xlsx(resolved) if kind == "xlsx" else read_yaml(resolved)
    return discentes, honrarias, resolved, kind


def write_template(path: Path | str = MODELO_XLSX) -> Path:
    """Cria a planilha-modelo com validações e instruções."""
    require_openpyxl()
    from openpyxl import Workbook

    path = coerce_path(path)
    workbook = Workbook()

    sheet = workbook.active
    sheet.title = "Discentes"
    style_header(sheet, [label for _, label, _ in FIELDS_DISCENTES], [width for _, _, width in FIELDS_DISCENTES])
    mark_text_columns(
        sheet,
        {"turma", "ano_ingresso", "ano_conclusao", "foto", "orcid", "lattes"},
        [key for key, _, _ in FIELDS_DISCENTES],
    )
    add_list_validation(sheet, "A", CURSOS, title="Curso", message="Escolha o curso na lista.")
    add_list_validation(sheet, "E", SITUACOES, title="Situação", message="Escolha Cursando ou Egresso.")
    add_list_validation(sheet, "H", POSICOES, title="Posição da foto", message="Escolha o enquadramento.")

    honors = workbook.create_sheet("Honrarias")
    style_header(honors, [label for _, label, _ in FIELDS_HONRARIAS], [width for _, _, width in FIELDS_HONRARIAS])
    mark_text_columns(honors, {"turma", "ano"}, [key for key, _, _ in FIELDS_HONRARIAS])
    add_list_validation(honors, "A", CURSOS, title="Curso", message="Escolha o curso na lista.")

    write_instructions(workbook.create_sheet("Instruções"), INSTRUCOES)

    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path
