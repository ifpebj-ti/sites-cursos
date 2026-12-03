#!/usr/bin/env python3
"""Importa as planilhas semestrais de horários e distribuição docente.

Uso:
    python3 scripts/importar_planilhas.py --semestre 2026.2
    python3 scripts/importar_planilhas.py --dry-run

Entrada: planilhas/<AAAA.S>/*.xlsx
Saída:   sites/*/data/horarios.yaml e sites/*/data/distribuicao.yaml

O script procura a aba de horário pelo nome do curso e a aba de resumo de cargas
em qualquer uma das planilhas da pasta do semestre.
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
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
TODAY = dt.date.today().isoformat()
DAYS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta"]
SECTION_RE = re.compile(r"TURMA\s+(\d{4}[./]\d)\s+(\d+)\s*°?\s*PER[ÍI]ODO", re.IGNORECASE)
TIME_RE = re.compile(r"(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})")
SIDE_COLUMNS = [
    ("Manhã", 2, list(range(3, 8))),
    ("Tarde", 9, list(range(10, 15))),
]
STOP_PROFESSOR = {"I", "II", "III", "IV", "V", "DE", "DA", "DO", "E", "EM", "A", "O"}
DISCIPLINE_FIXES = {
    "COMUNIÇÃO": "COMUNICAÇÃO",
    "PROGRAÇÃO": "PROGRAMAÇÃO",
}


def fix_discipline(value: str) -> str:
    text = clean(value)
    for wrong, right in DISCIPLINE_FIXES.items():
        text = text.replace(wrong, right)
    return text


class Quoted(str):
    """String que deve ser gravada entre aspas (horários, códigos etc.)."""


class Dumper(yaml.SafeDumper):
    pass


def quoted_presenter(dumper, data):
    return dumper.represent_scalar("tag:yaml.org,2002:str", str(data), style="'")


Dumper.add_representer(Quoted, quoted_presenter)


def normalize(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^A-Za-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().upper()


def slugify(name: str) -> str:
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", text.lower()))


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def round2(value: float) -> float:
    return round(value + 1e-9, 2)


class ProfessorMatcher:
    """Associa o nome abreviado da planilha ao cadastro completo de docentes."""

    def __init__(self, docentes: list[dict[str, Any]]):
        self.docentes = docentes
        self.by_name: dict[str, dict[str, Any]] = {}
        aliases: dict[str, set[str]] = {}
        for doc in docentes:
            name = clean(doc.get("nome"))
            if not name:
                continue
            tokens = normalize(name).split()
            if not tokens:
                continue
            variants = {normalize(name), tokens[0], tokens[-1]}
            if len(tokens) >= 2:
                variants.add(" ".join(tokens[:2]))
                variants.add(f"{tokens[0]} {tokens[-1]}")
            for token in tokens:
                if len(token) >= 4:
                    variants.add(token)
            for variant in variants:
                if len(variant) >= 3:
                    aliases.setdefault(variant, set()).add(name)
            self.by_name[name] = doc
        # Remove aliases ambíguos (ex.: "JOÃO", "SILVA")
        self.aliases = {
            alias: self.by_name[next(iter(names))]
            for alias, names in aliases.items()
            if len(names) == 1
        }

    def identify(self, value: str) -> dict[str, Any] | None:
        normalized = normalize(value)
        for alias in sorted(self.aliases, key=lambda item: (len(item.split()), len(item)), reverse=True):
            if normalized == alias or normalized.endswith(" " + alias):
                return self.aliases[alias]
        return None

    def split(self, value: str) -> tuple[str, str, str]:
        """Retorna (disciplina, professor, slug)."""
        raw = clean(value)
        if not raw:
            return "", "", ""
        normalized = normalize(raw)
        tokens = raw.split()
        # 1) apelidos completos/parciais no final do texto
        for alias in sorted(self.aliases, key=lambda item: (len(item.split()), len(item)), reverse=True):
            if normalized == alias or normalized.endswith(" " + alias):
                count = len(alias.split())
                if count <= len(tokens):
                    doc = self.aliases[alias]
                    disc = fix_discipline(" ".join(tokens[:-count]).strip())
                    return disc, clean(doc.get("nome")), clean(doc.get("slug")) or slugify(doc.get("nome"))
        # 2) sobrenome truncado (ex.: "ROGÉRIO ARA" para ARAÚJO)
        for doc in self.docentes:
            name = clean(doc.get("nome"))
            name_tokens = normalize(name).split()
            if not name_tokens or len(tokens) < 2:
                continue
            if name_tokens[0] not in normalized:
                continue
            last_token = normalize(tokens[-1])
            surname = name_tokens[-1]
            if len(last_token) >= 3 and surname.startswith(last_token) and len(tokens) >= 2:
                disc = fix_discipline(" ".join(tokens[:-2]).strip())
                if disc:
                    return disc, name, clean(doc.get("slug")) or slugify(name)
        # 3) fallback: separa o professor por dois ou mais espaços
        parts = re.split(r"\s{2,}", raw)
        if len(parts) >= 2:
            return fix_discipline(parts[0]), clean(parts[-1]), ""
        # 4) fallback: último token como nome, quando parece nome
        if len(tokens) >= 2:
            last = tokens[-1]
            if (
                len(last) >= 3
                and last.isalpha()
                and normalize(last) not in STOP_PROFESSOR
            ):
                return fix_discipline(" ".join(tokens[:-1])), last, ""
        return fix_discipline(raw), "", ""


class ScheduleParser:
    def __init__(self, worksheet, matcher: ProfessorMatcher):
        self.ws = worksheet
        self.matcher = matcher
        self._merged = [
            (rng.min_row, rng.min_col, rng.max_row, rng.max_col, rng.coord)
            for rng in worksheet.merged_cells.ranges
        ]

    def value(self, row: int, col: int):
        for r1, c1, r2, c2, _ in self._merged:
            if r1 <= row <= r2 and c1 <= col <= c2:
                return self.ws.cell(r1, c1).value
        return self.ws.cell(row, col).value

    def sections(self) -> list[tuple[int, int, int, str]]:
        starts: list[tuple[int, str]] = []
        last = None
        for row in range(1, self.ws.max_row + 1):
            value = clean(self.value(row, 1))
            match = SECTION_RE.search(value) if value else None
            if match:
                if value != last:
                    starts.append((row, value))
                last = value
            else:
                last = None
        result: list[tuple[int, int, int, str]] = []
        for index, (start, text) in enumerate(starts):
            end = starts[index + 1][0] - 1 if index + 1 < len(starts) else self.ws.max_row
            match = SECTION_RE.search(text)
            result.append((start, end, int(match.group(2)), match.group(1)))
        return result

    @staticmethod
    def time_range(value: str) -> tuple[str, str] | None:
        match = TIME_RE.search(value or "")
        if not match:
            return None
        return match.group(1).zfill(5), match.group(2).zfill(5)

    def periodos(self) -> list[dict[str, Any]]:
        grouped: dict[int, dict[str, Any]] = {}
        for start, end, period, turma in self.sections():
            for shift, time_col, day_cols in SIDE_COLUMNS:
                rows: list[tuple[int, str, str]] = []
                for row in range(start, end + 1):
                    value = clean(self.value(row, time_col))
                    times = self.time_range(value)
                    if times:
                        rows.append((row, times[0], times[1]))
                if not rows:
                    continue
                days: list[dict[str, Any]] = []
                has_classes = False
                for day_name, col in zip(DAYS, day_cols):
                    blocks: list[dict[str, Any]] = []
                    for row, start_time, end_time in rows:
                        cell = clean(self.value(row, col))
                        if not cell or "INTERVALO" in normalize(cell):
                            continue
                        discipline, professor, docente_slug = self.matcher.split(cell)
                        if not discipline:
                            continue
                        if (
                            blocks
                            and blocks[-1]["_raw"] == cell
                            and blocks[-1]["fim"] == start_time
                        ):
                            blocks[-1]["fim"] = end_time
                            continue
                        blocks.append(
                            {
                                "inicio": Quoted(start_time),
                                "fim": Quoted(end_time),
                                "disciplina": discipline,
                                "professor": professor,
                                "docente_slug": docente_slug,
                                "_raw": cell,
                            }
                        )
                    for block in blocks:
                        block.pop("_raw", None)
                    if blocks:
                        has_classes = True
                    days.append({"nome": day_name, "aulas": blocks})
                if not has_classes:
                    continue
                period_data = grouped.setdefault(
                    period,
                    {"numero": period, "turma": turma, "turnos": []},
                )
                # se a mesma turma já tem o turno, mescla os dias
                existing = next(
                    (turn for turn in period_data["turnos"] if turn["nome"] == shift),
                    None,
                )
                if existing:
                    for day in days:
                        target = next((item for item in existing["dias"] if item["nome"] == day["nome"]), None)
                        if target:
                            target["aulas"].extend(day["aulas"])
                        else:
                            existing["dias"].append(day)
                else:
                    period_data["turnos"].append({"nome": shift, "dias": days})
        result = []
        for period in sorted(grouped):
            data = grouped[period]
            for turn in data["turnos"]:
                for day in turn["dias"]:
                    day["aulas"].sort(key=lambda item: (item["inicio"], item["disciplina"]))
            result.append(data)
        return result


def find_schedule_sheet(workbook, course_key: str):
    for name in workbook.sheetnames:
        upper = normalize(name)
        if course_key == "engenharia-de-software":
            if "ENG" in upper and "SOFTWARE" in upper:
                return workbook[name]
        elif course_key == "ads":
            if "ADS" in upper or ("ANALISE" in upper and "DESENVOLVIMENTO" in upper):
                return workbook[name]
    return None


def parse_workload(workbook, semester: str, matcher: ProfessorMatcher) -> dict[str, dict[str, float]]:
    if "Resumo-carga-horaria" not in workbook.sheetnames:
        return {}
    ws = workbook["Resumo-carga-horaria"]
    year, sem = semester.split(".")
    target_month = 2 if sem == "2" else 1
    target = dt.date(int(year), target_month, 1)

    header_col = None
    for col in range(1, ws.max_column + 1):
        value = ws.cell(4, col).value
        if isinstance(value, dt.datetime):
            value = value.date()
        if isinstance(value, dt.date) and value.year == target.year and value.month == target.month:
            header_col = col
            break
    if header_col is None:
        # fallback para a coluna de 2026.2 em diante, quando o cabeçalho é texto
        for col in range(1, ws.max_column + 1):
            value = ws.cell(4, col).value
            if isinstance(value, str) and re.search(rf"{target.year}[-/\.]0?{target_month}", value):
                header_col = col
                break
    if header_col is None:
        return {}

    result: dict[str, dict[str, float]] = {}
    for row in range(5, ws.max_row + 1):
        name = clean(ws.cell(row, 4).value)
        if not name:
            continue
        ha = ws.cell(row, header_col).value
        hr = ws.cell(row, header_col + 1).value
        if not isinstance(ha, (int, float)):
            continue
        if not isinstance(hr, (int, float)):
            hr = ha * 0.75
        # localiza o docente pelo nome abreviado da planilha
        doc = matcher.identify(name)
        if not doc:
            continue
        docente_slug = clean(doc.get("slug")) or slugify(doc.get("nome"))
        result[docente_slug] = {"ha": round2(float(ha)), "hr": round2(float(hr))}
    return result


def load_docentes(site_dir: Path) -> list[dict[str, Any]]:
    """Lê o cadastro central e mantém apenas quem atua no curso do site."""
    path = site_dir / "data" / "docentes.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    course_id = site_dir.name
    return [
        doc
        for doc in (data.get("docentes") or [])
        if course_id in (doc.get("cursos") or [])
    ]


def minutes(time: str) -> int:
    hour, minute = time.split(":")
    return int(hour) * 60 + int(minute)


def schedule_classes(periodos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    classes: list[dict[str, Any]] = []
    for period in periodos:
        for turn in period.get("turnos", []):
            for day in turn.get("dias", []):
                for lesson in day.get("aulas", []):
                    classes.append(
                        {
                            **lesson,
                            "dia": day["nome"],
                            "periodo": period["numero"],
                            "turma": period["turma"],
                            "turno": turn["nome"],
                            "duracao_min": minutes(lesson["fim"]) - minutes(lesson["inicio"]),
                        }
                    )
    return classes


def build_distribution(
    docentes: list[dict[str, Any]],
    classes: list[dict[str, Any]],
    workload: dict[str, dict[str, float]],
    semester: str,
) -> list[dict[str, Any]]:
    by_slug: dict[str, list[dict[str, Any]]] = {}
    for item in classes:
        slug = item.get("docente_slug")
        if slug:
            by_slug.setdefault(slug, []).append(item)

    result: list[dict[str, Any]] = []
    for doc in docentes:
        name = clean(doc.get("nome"))
        slug = clean(doc.get("slug")) or slugify(name)
        lessons = by_slug.get(slug, [])
        total_ha = round2(sum(item["duracao_min"] for item in lessons) / 45)
        total_hr = round2(sum(item["duracao_min"] for item in lessons) / 60)
        carga = workload.get(slug) or {"ha": total_ha, "hr": total_hr}
        if not lessons and not carga.get("ha"):
            continue
        disciplines = []
        seen = set()
        for item in lessons:
            key = (item["disciplina"], item["periodo"], item["turma"], item["turno"])
            if key in seen:
                continue
            seen.add(key)
            disciplines.append(
                {
                    "nome": item["disciplina"],
                    "periodo": item["periodo"],
                    "turma": item["turma"],
                    "turno": item["turno"],
                }
            )
        days_map: dict[str, list[dict[str, Any]]] = {}
        for item in sorted(lessons, key=lambda row: (DAYS.index(row["dia"]), row["inicio"], row["periodo"])):
            days_map.setdefault(item["dia"], []).append(
                {
                    "inicio": item["inicio"],
                    "fim": item["fim"],
                    "disciplina": item["disciplina"],
                    "periodo": item["periodo"],
                    "turma": item["turma"],
                    "turno": item["turno"],
                }
            )
        result.append(
            {
                "nome": name,
                "slug": slug,
                "carga_horaria_semestre": carga,
                "carga_aulas": {"ha": total_ha, "hr": total_hr},
                "disciplinas": disciplines,
                "dias": [{"nome": day, "aulas": days_map[day]} for day in DAYS if day in days_map],
                "semestre": semester,
            }
        )
    return result


def build_extra_distribution(classes: list[dict[str, Any]], semester: str) -> list[dict[str, Any]]:
    """Inclui professores do horário que não têm página no site atual."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in classes:
        if item.get("docente_slug"):
            continue
        name = clean(item.get("professor"))
        if name:
            grouped.setdefault(name, []).append(item)
    result: list[dict[str, Any]] = []
    for name, lessons in sorted(grouped.items()):
        total_ha = round2(sum(item["duracao_min"] for item in lessons) / 45)
        total_hr = round2(sum(item["duracao_min"] for item in lessons) / 60)
        disciplines = []
        seen = set()
        for item in lessons:
            key = (item["disciplina"], item["periodo"], item["turma"], item["turno"])
            if key in seen:
                continue
            seen.add(key)
            disciplines.append(
                {
                    "nome": item["disciplina"],
                    "periodo": item["periodo"],
                    "turma": item["turma"],
                    "turno": item["turno"],
                }
            )
        days_map: dict[str, list[dict[str, Any]]] = {}
        for item in sorted(lessons, key=lambda row: (DAYS.index(row["dia"]), row["inicio"], row["periodo"])):
            days_map.setdefault(item["dia"], []).append(
                {
                    "inicio": item["inicio"],
                    "fim": item["fim"],
                    "disciplina": item["disciplina"],
                    "periodo": item["periodo"],
                    "turma": item["turma"],
                    "turno": item["turno"],
                }
            )
        result.append(
            {
                "nome": name,
                "slug": "",
                "carga_horaria_semestre": {"ha": total_ha, "hr": total_hr},
                "carga_aulas": {"ha": total_ha, "hr": total_hr},
                "disciplinas": disciplines,
                "dias": [{"nome": day, "aulas": days_map[day]} for day in DAYS if day in days_map],
                "semestre": semester,
            }
        )
    return result


def find_ads_planning_sheet(workbook):
    for name in workbook.sheetnames:
        if name.upper().startswith("ADS-T1-"):
            return workbook[name]
    for name in workbook.sheetnames:
        if name.upper().startswith("ADS-T"):
            return workbook[name]
    return None


def resolve_planning_professor(raw: str, matcher: ProfessorMatcher, site_slugs: set[str]) -> tuple[str, str]:
    normalized = normalize(raw)
    if normalized in {"MATEMATICA", "MATEMATICA APLICADA"}:
        return "A definir", ""
    if normalized == "JOAO":
        # Na planilha de ADS "JOÃO" aparece ao lado de "SAMARONE"; trata-se de João Almeida.
        for doc in matcher.docentes:
            name = clean(doc.get("nome"))
            if name.startswith("João Almeida"):
                slug = clean(doc.get("slug")) or slugify(name)
                return name, slug if slug in site_slugs else ""
    doc = matcher.identify(raw)
    if doc:
        name = clean(doc.get("nome"))
        slug = clean(doc.get("slug")) or slugify(name)
        return name, slug if slug in site_slugs else ""
    return clean(raw), ""


def parse_ads_planning(
    worksheet,
    matcher: ProfessorMatcher,
    site_slugs: set[str],
    source_name: str,
    published_semesters: set[str],
) -> dict[str, Any] | None:
    if worksheet is None:
        return None
    semesters: dict[int, str] = {}
    for col in range(6, worksheet.max_column + 1):
        value = worksheet.cell(4, col).value
        match = re.search(r"(\d{4}\.\d)", str(value or ""))
        if match:
            semesters[col] = match.group(1)
    if not semesters:
        return None

    entry_semester = ""
    match = re.search(r"(\d{4}\.\d)", worksheet.title)
    if match:
        entry_semester = match.group(1)

    assignments: list[dict[str, Any]] = []
    period = None
    for row in range(5, worksheet.max_row + 1):
        period_cell = clean(worksheet.cell(row, 1).value)
        period_match = re.match(r"(\d+)\s*P", period_cell, re.IGNORECASE)
        if period_match:
            period = int(period_match.group(1))
        discipline = clean(worksheet.cell(row, 3).value)
        if not period or not discipline:
            continue
        found = False
        for col, semester in semesters.items():
            raw = clean(worksheet.cell(row, col).value)
            if not raw or raw == "-":
                continue
            professor, slug = resolve_planning_professor(raw, matcher, site_slugs)
            assignments.append(
                {
                    "periodo": period,
                    "semestre": semester,
                    "disciplina": discipline,
                    "professor": professor,
                    "docente_slug": slug,
                }
            )
            found = True
        if not found:
            assignments.append(
                {
                    "periodo": period,
                    "semestre": "",
                    "disciplina": discipline,
                    "professor": "A definir",
                    "docente_slug": "",
                }
            )

    # Mostra apenas os períodos cujo semestre já tem planilha na pasta correspondente.
    # O semestre de entrada é mantido porque sua distribuição está na planilha atual.
    assignments = [
        item
        for item in assignments
        if item["semestre"] == entry_semester or item["semestre"] in published_semesters
    ]
    if not assignments:
        return None

    periods: dict[int, dict[str, Any]] = {}
    for item in assignments:
        data = periods.setdefault(
            item["periodo"],
            {"numero": item["periodo"], "semestre": item["semestre"], "disciplinas": []},
        )
        if not data["semestre"] and item["semestre"]:
            data["semestre"] = item["semestre"]
        data["disciplinas"].append(
            {
                "nome": item["disciplina"],
                "professor": item["professor"],
                "docente_slug": item["docente_slug"],
            }
        )
    period_list = [periods[key] for key in sorted(periods)]

    docentes_map: dict[str, dict[str, Any]] = {}
    for item in assignments:
        if not item["docente_slug"]:
            continue
        entry = docentes_map.setdefault(
            item["docente_slug"],
            {
                "nome": item["professor"],
                "slug": item["docente_slug"],
                "disciplinas": [],
            },
        )
        key = (item["disciplina"], item["periodo"], item["semestre"])
        if all((d["nome"], d["periodo"], d["semestre"]) != key for d in entry["disciplinas"]):
            entry["disciplinas"].append(
                {"nome": item["disciplina"], "periodo": item["periodo"], "semestre": item["semestre"]}
            )

    # Professores sem página no site de ADS também aparecem na distribuição geral.
    extras: dict[str, dict[str, Any]] = {}
    for item in assignments:
        if item["docente_slug"] or item["professor"] == "A definir":
            continue
        entry = extras.setdefault(
            item["professor"],
            {"nome": item["professor"], "slug": "", "disciplinas": []},
        )
        key = (item["disciplina"], item["periodo"], item["semestre"])
        if all((d["nome"], d["periodo"], d["semestre"]) != key for d in entry["disciplinas"]):
            entry["disciplinas"].append(
                {"nome": item["disciplina"], "periodo": item["periodo"], "semestre": item["semestre"]}
            )

    for entry in docentes_map.values():
        entry["disciplinas"].sort(key=lambda d: (d["periodo"], d["semestre"], d["nome"]))
    for entry in extras.values():
        entry["disciplinas"].sort(key=lambda d: (d["periodo"], d["semestre"], d["nome"]))

    return {
        "meta": {
            "curso": "",
            "semestre_entrada": entry_semester,
            "fonte": source_name,
            "gerado_em": TODAY,
            "semestres_publicados": sorted(
                {entry_semester} | {item["semestre"] for item in assignments if item["semestre"]}
            ),
            "observacao": (
                "Distribuição planejada para a turma que ingressa em "
                f"{entry_semester}. São exibidos apenas os períodos com planilha publicada; "
                "os semestres seguintes aparecerão após o envio das respectivas planilhas."
            ),
        },
        "periodos": period_list,
        "docentes": sorted(docentes_map.values(), key=lambda d: d["nome"])
        + sorted(extras.values(), key=lambda d: d["nome"]),
    }


def write_yaml(path: Path, data: dict[str, Any], header: str, dry_run: bool) -> bool:
    text = header + yaml.dump(
        data,
        Dumper=Dumper,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=1000,
    )
    previous = path.read_text(encoding="utf-8") if path.exists() else ""
    changed = previous != text
    if changed and not dry_run:
        path.write_text(text, encoding="utf-8")
    return changed


def available_semesters() -> set[str]:
    """Semestres que já possuem uma pasta/planilha publicada."""
    return {
        item.name
        for item in (ROOT / "planilhas").iterdir()
        if item.is_dir() and re.fullmatch(r"\d{4}\.[12]", item.name)
    }


def latest_semester() -> str:
    pastas = available_semesters()
    if not pastas:
        raise SystemExit("Nenhuma pasta de semestre em planilhas/")
    return sorted(pastas, key=lambda v: (int(v[:4]), int(v[-1])))[-1]


def shift_semester(semester: str, delta: int) -> str:
    """Semestre anterior (-1) ou seguinte (+1)."""
    ano, periodo = int(semester[:4]), int(semester[-1])
    periodo += delta
    if periodo < 1:
        ano, periodo = ano - 1, 2
    elif periodo > 2:
        ano, periodo = ano + 1, 1
    return f"{ano}.{periodo}"


def janela_semestres(vigente: str) -> list[str]:
    """Semestre vigente e os vizinhos imediatos que já têm planilha publicada."""
    pastas = available_semesters()
    candidatos = [shift_semester(vigente, -1), vigente, shift_semester(vigente, 1)]
    return [sem for sem in candidatos if sem in pastas]


def load_books(semester: str) -> dict[str, Any]:
    """Abre as planilhas de horário e de planejamento de um semestre."""
    folder = ROOT / "planilhas" / semester
    files = sorted(folder.glob("*.xlsx"))
    if not files:
        return {"timetable": None, "timetable_file": None, "planning": None, "planning_file": None}

    timetable_book = None
    timetable_file = None
    planning_book = None
    planning_file = None
    for path in files:
        workbook = load_workbook(path, data_only=True)
        names = [normalize(name) for name in workbook.sheetnames]
        is_planning = any(
            "RESUMO CARGA HORARIA" in name or "DISCIPLINASXPROFXPERIODO" in name
            for name in names
        )
        is_timetable = any(
            ("ENG" in name and "SOFTWARE" in name)
            or "SUBSEQUENTE" in name
            or name.startswith("INTEGRADO ")
            or name.startswith("HORARIO")
            or ("ADS" in name and "SEMESTRE" in name)
            or ("ANALISE" in name and "DESENVOLVIMENTO" in name and "SEMESTRE" in name)
            for name in names
        )
        if is_planning:
            planning_book, planning_file = workbook, path
        if is_timetable:
            timetable_book, timetable_file = workbook, path
    return {
        "timetable": timetable_book,
        "timetable_file": timetable_file,
        "planning": planning_book,
        "planning_file": planning_file,
    }


def build_semester(semester: str, books: dict[str, Any], all_matcher: ProfessorMatcher) -> dict[str, Any]:
    """Extrai períodos e distribuição de um semestre, por curso."""
    timetable_book = books["timetable"]
    planning_book = books["planning"]
    resultado: dict[str, Any] = {}
    for site, site_dir in SITES.items():
        docentes = load_docentes(site_dir)
        slugs_do_site = {
            clean(doc.get("slug")) or slugify(clean(doc.get("nome")))
            for doc in docentes
            if clean(doc.get("nome"))
        }
        worksheet = find_schedule_sheet(timetable_book, site) if timetable_book else None
        periods = ScheduleParser(worksheet, all_matcher).periodos() if worksheet else []
        for period in periods:
            for turn in period.get("turnos", []):
                for day in turn.get("dias", []):
                    for lesson in day.get("aulas", []):
                        if lesson.get("docente_slug") and lesson["docente_slug"] not in slugs_do_site:
                            lesson["docente_slug"] = ""
        classes = schedule_classes(periods)
        workload = (
            parse_workload(planning_book, semester, ProfessorMatcher(docentes))
            if planning_book
            else {}
        )
        distribution = build_distribution(
            docentes, classes, workload if periods else {}, semester
        )
        distribution += build_extra_distribution(classes, semester)
        # Só entram docentes com disciplina atribuída neste semestre.
        distribution = [item for item in distribution if item.get("disciplinas")]
        resultado[site] = {
            "periodos": periods,
            "docentes": distribution,
            "fonte": books["timetable_file"].name if books["timetable_file"] else "",
        }
    return resultado


def observacao(site: str, semester: str, tem_periodos: bool) -> str:
    if tem_periodos:
        return (
            "Horário do semestre letivo em andamento. Consulte a coordenação antes de "
            "tomar decisões com base nestes dados; alterações podem ocorrer durante o semestre."
        )
    if site == "ads":
        return (
            "O curso inicia em 2027.1; não há turmas em andamento em 2026.2. "
            "O horário será publicado quando a primeira turma começar."
        )
    return "Não há horário de turmas publicado para este curso neste semestre."


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semestre", help="Semestre no formato AAAA.S (padrão: o mais recente).")
    parser.add_argument(
        "--vigente",
        help="Semestre em andamento. A página mostra este e os vizinhos que tiverem planilha.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Não grava os arquivos.")
    args = parser.parse_args()

    vigente = args.vigente or args.semestre or latest_semester()
    janela = janela_semestres(vigente)
    if not janela:
        print(f"Nenhuma planilha publicada em torno de {vigente}.", file=sys.stderr)
        return 1
    print(f"Semestre vigente: {vigente} · janela: {', '.join(janela)}")

    # O horário pode citar docentes que lecionam em outro curso do campus.
    all_docentes: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for site_dir in SITES.values():
        for doc in load_docentes(site_dir):
            name = clean(doc.get("nome"))
            if name and name not in seen_names:
                seen_names.add(name)
                all_docentes.append(doc)
    all_matcher = ProfessorMatcher(all_docentes)

    dados: dict[str, list[dict[str, Any]]] = {site: [] for site in SITES}
    livros: dict[str, dict[str, Any]] = {}
    for semester in janela:
        books = load_books(semester)
        livros[semester] = books
        for site, bloco in build_semester(semester, books, all_matcher).items():
            dados[site].append({"semestre": semester, **bloco})

    for site, site_dir in SITES.items():
        course = (yaml.safe_load((site_dir / "data" / "curso.yaml").read_text()) or {}).get("curso", {}) or {}
        course_name = clean(course.get("nome"))
        blocos = dados[site]
        vigente_bloco = next((b for b in blocos if b["semestre"] == vigente), None)
        horarios = {
            "meta": {
                "semestre": vigente,
                "janela": janela,
                "curso": course_name,
                "gerado_em": TODAY,
            },
            "semestres": [
                {
                    "semestre": bloco["semestre"],
                    "vigente": bloco["semestre"] == vigente,
                    "fonte": bloco["fonte"],
                    "observacao": observacao(site, bloco["semestre"], bool(bloco["periodos"])),
                    "periodos": bloco["periodos"],
                }
                for bloco in blocos
            ],
        }
        distribution_doc = {
            "meta": {
                "semestre": vigente,
                "janela": janela,
                "curso": course_name,
                "fonte_horario": (vigente_bloco or {}).get("fonte", ""),
                "fonte_planejamento": (
                    livros.get(vigente, {}).get("planning_file").name
                    if livros.get(vigente, {}).get("planning_file")
                    else ""
                ),
                "gerado_em": TODAY,
            },
            "semestres": [
                {
                    "semestre": bloco["semestre"],
                    "vigente": bloco["semestre"] == vigente,
                    "docentes": bloco["docentes"],
                }
                for bloco in blocos
            ],
        }
        changed_h = write_yaml(
            site_dir / "data" / "horarios.yaml",
            horarios,
            "# Horários gerados por scripts/importar_planilhas.py. Não editar manualmente.\n",
            args.dry_run,
        )
        total_docentes = sum(len(b["docentes"]) for b in blocos)
        changed_d = write_yaml(
            site_dir / "data" / "distribuicao.yaml",
            distribution_doc,
            "# Distribuição docente gerada por scripts/importar_planilhas.py. Não editar manualmente.\n",
            args.dry_run,
        )
        resumo = ", ".join(f"{b['semestre']}: {len(b['periodos'])} período(s)" for b in blocos)
        print(
            f"{site}: {resumo} · {total_docentes} docente(s) · "
            f"{'alterado' if changed_h or changed_d else 'sem alterações'}"
            + (" (dry-run)" if args.dry_run else "")
        )

    # Planejamento da primeira turma de ADS (aba ADS-T1-2027.1).
    vigente_books = livros.get(vigente, {})
    planning_book = vigente_books.get("planning")
    planning_file = vigente_books.get("planning_file")
    if planning_book is not None:
        ads_docentes = load_docentes(SITES["ads"])
        ads_slugs = {
            clean(doc.get("slug")) or slugify(clean(doc.get("nome")))
            for doc in ads_docentes
            if clean(doc.get("nome"))
        }
        ads_planning = parse_ads_planning(
            find_ads_planning_sheet(planning_book),
            all_matcher,
            ads_slugs,
            planning_file.name if planning_file else "",
            available_semesters(),
        )
        if ads_planning:
            ads_course = (yaml.safe_load((SITES["ads"] / "data" / "curso.yaml").read_text()) or {}).get("curso", {}) or {}
            ads_planning["meta"]["curso"] = clean(ads_course.get("nome"))
            changed_p = write_yaml(
                SITES["ads"] / "data" / "planejamento.yaml",
                ads_planning,
                "# Planejamento de disciplinas por docente gerado por scripts/importar_planilhas.py. Não editar manualmente.\n",
                args.dry_run,
            )
            print(
                f"ads: planejamento {ads_planning['meta']['semestre_entrada']} · "
                f"{len(ads_planning['docentes'])} docente(s) · "
                f"{'alterado' if changed_p else 'sem alterações'}"
                + (" (dry-run)" if args.dry_run else "")
            )

    for books in livros.values():
        for key in ("timetable", "planning"):
            if books.get(key):
                books[key].close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
