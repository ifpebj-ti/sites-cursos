#!/usr/bin/env python3
"""Audita a completude do fluxo de TCCs.

Verifica catálogo, PDF final, seções do trabalho, vínculos com discentes e
docentes e documentos assinados do processo (termos, ficha e ata).

Os documentos assinados são procurados em tccs/processos/, pasta privada e
ignorada pelo Git. O relatório não publica conteúdo de termos.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from tcc_catalogo import load_entries, split_list

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "tccs" / "catalogo.yaml"
CHECKLIST = ROOT / "tccs" / "checklist.yaml"
STATIC = ROOT / "themes" / "ifpe-curso" / "static" / "tccs"
PROCESSOS = ROOT / "tccs" / "processos"
DOCENTES = ROOT / "dados" / "docentes.yaml"
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
TODAY = dt.date.today().isoformat()
COURSES = set(SITES)
EXTENSOES = {".pdf", ".docx", ".jpg", ".jpeg", ".png"}

DEFAULT_TERMS = [
    {
        "chave": "termo_deposito",
        "rotulo": "Termo de Depósito",
        "obrigatorio": True,
        "nomes": ["termo-deposito", "termo-de-deposito", "termo-deposito-tcc"],
    },
    {
        "chave": "termo_compromisso",
        "rotulo": "Termo de Compromisso de Orientação",
        "obrigatorio": True,
        "nomes": ["termo-compromisso", "termo-de-compromisso", "termo-compromisso-orientacao"],
    },
    {
        "chave": "termo_responsabilidade",
        "rotulo": "Termo de Compromisso e Responsabilidade do Orientando",
        "obrigatorio": True,
        "nomes": ["termo-responsabilidade", "termo-responsabilidade-orientando", "termo-compromisso-responsabilidade"],
    },
    {
        "chave": "ficha_avaliacao",
        "rotulo": "Ficha Avaliativa",
        "obrigatorio": True,
        "nomes": ["ficha-avaliacao", "ficha-avaliativa", "ficha-avaliativa-tcc"],
    },
    {
        "chave": "ata_defesa",
        "rotulo": "Ata de Defesa",
        "obrigatorio": True,
        "nomes": ["ata-defesa", "ata"],
    },
    {
        "chave": "autorizacao_publicacao",
        "rotulo": "Autorização de Publicação no RI",
        "obrigatorio": False,
        "nomes": ["autorizacao-publicacao", "autorizacao-ri", "termo-autorizacao"],
    },
]


@dataclass
class Issue:
    level: str
    code: str
    message: str


@dataclass
class TccReport:
    titulo: str
    curso: str
    autor: str
    semestre: str
    issues: list[Issue] = field(default_factory=list)
    pdf_pages: int = 0
    pdf_chars: int = 0
    termos: dict[str, str] = field(default_factory=dict)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "erro"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "alerta"]

    @property
    def status(self) -> str:
        if self.errors:
            return "incompleto"
        if self.warnings:
            return "com_ressalvas"
        return "completo"


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def fold(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text.casefold()).strip()


def slugify(value: str) -> str:
    text = unicodedata.normalize("NFKD", value)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", text.lower()))


def load_yaml(path: Path) -> Any:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def add(report: TccReport, level: str, code: str, message: str) -> None:
    report.issues.append(Issue(level, code, message))


def load_terms() -> list[dict]:
    data = load_yaml(CHECKLIST)
    terms = data.get("termos") if isinstance(data, dict) else None
    return terms or DEFAULT_TERMS


def student_index(course: str) -> dict[str, dict]:
    site = SITES[course]
    discentes = load_yaml(site / "data" / "discentes.yaml")
    consent = load_yaml(site / "data" / "consentimentos.yaml")
    version = str((discentes.get("consentimento") or {}).get("versao") or "")
    allowed = {
        fold(item.get("nome", "")): item
        for item in (consent.get("discentes") or [])
        if item.get("autorizado") and str(item.get("versao") or "") == version
    }
    result: dict[str, dict] = {}
    for item in discentes.get("discentes") or []:
        name = clean(item.get("nome"))
        if not name:
            continue
        result[fold(name)] = {"discente": item, "consentimento": allowed.get(fold(name))}
    return result


def teacher_index(course: str) -> set[str]:
    result: set[str] = set()
    for item in (load_yaml(DOCENTES).get("docentes") or []):
        if course in (item.get("cursos") or []):
            name = clean(item.get("nome"))
            if name:
                result.add(fold(name))
    return result


def find_process_file(folder: Path, aliases: list[str]) -> Path | None:
    if not folder.exists():
        return None
    normalized_aliases = [fold(x) for x in aliases]
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.suffix.lower() not in EXTENSOES:
            continue
        stem = fold(path.stem)
        for alias in normalized_aliases:
            if stem == alias:
                return path
            # Aceita variantes como "termo-deposito-assinado", mas evita que
            # "termo-compromisso" capture "termo-compromisso-responsabilidade".
            if len(alias) >= 18 and stem.startswith(alias + "-"):
                return path
    return None


def check_terms(report: TccReport, folder: Path, terms: list[dict]) -> None:
    if not folder.exists():
        add(report, "erro", "processo-ausente", f"Pasta privada do processo não encontrada: {folder.relative_to(ROOT)}")
        for item in terms:
            if item.get("obrigatorio", True):
                report.termos[item["chave"]] = "ausente"
                add(report, "erro", "termo-ausente", f"{item['rotulo']}: arquivo ausente")
        return

    for item in terms:
        found = find_process_file(folder, item.get("nomes") or [item["chave"]])
        required = bool(item.get("obrigatorio", True))
        if not found:
            report.termos[item["chave"]] = "ausente"
            if required:
                add(report, "erro", "termo-ausente", f"{item['rotulo']}: arquivo ausente")
            else:
                add(report, "alerta", "termo-opcional", f"{item['rotulo']}: não localizado")
            continue
        report.termos[item["chave"]] = found.name
        if found.stat().st_size < 1024:
            add(report, "erro", "termo-vazio", f"{item['rotulo']}: arquivo muito pequeno ({found.name})")
        if found.suffix.lower() == ".pdf":
            try:
                from pypdf import PdfReader

                reader = PdfReader(str(found))
                if reader.is_encrypted:
                    add(report, "erro", "termo-pdf-cifrado", f"{item['rotulo']}: PDF protegido ({found.name})")
                elif len(reader.pages) == 0:
                    add(report, "erro", "termo-pdf-vazio", f"{item['rotulo']}: PDF sem páginas ({found.name})")
            except Exception as exc:  # noqa: BLE001
                add(report, "erro", "termo-pdf-invalido", f"{item['rotulo']}: PDF inválido ({found.name}): {exc}")


def check_pdf(report: TccReport, raw_pdf: str, autor: str, orientador: str, titulo: str, static_base: Path) -> None:
    if not raw_pdf:
        add(report, "erro", "pdf-ausente", "Campo pdf não preenchido")
        return
    relative = raw_pdf.lstrip("/")
    if relative.startswith("tccs/"):
        relative = relative[5:]
    path = static_base / relative
    if not path.exists():
        add(report, "erro", "pdf-nao-encontrado", f"PDF não encontrado: {path}")
        return
    if path.suffix.lower() != ".pdf":
        add(report, "erro", "pdf-formato", f"O texto final deve ser PDF: {path.name}")
        return
    if path.stat().st_size < 50_000:
        add(report, "alerta", "pdf-pequeno", f"PDF com {path.stat().st_size // 1024} KB; confira se é a versão final")
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        if reader.is_encrypted:
            add(report, "erro", "pdf-cifrado", "PDF protegido por senha")
            return
        pages = len(reader.pages)
        report.pdf_pages = pages
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
        report.pdf_chars = len(text)
        normalized = fold(text)
        if pages < 8:
            add(report, "alerta", "pdf-curto", f"PDF com {pages} páginas; confira se é a versão final")
        if not text.strip():
            add(report, "alerta", "pdf-sem-texto", "PDF sem camada de texto; pode ser digitalizado e exigir revisão manual")
            return
        if len(text) < 3000:
            add(report, "alerta", "pdf-texto-curto", f"Apenas {len(text)} caracteres extraídos; confira o arquivo")
        sections = {
            "resumo": r"\bresumo\b",
            "abstract": r"\babstract\b",
            "introducao": r"\bintroducao\b",
            "conclusao": r"\bconclusao\b|\bconsideracoes finais\b",
            "referencias": r"\breferencias\b",
        }
        for label, pattern in sections.items():
            if not re.search(pattern, normalized):
                add(report, "alerta", f"secao-{label}", f"Seção não localizada no PDF: {label}")
        if titulo and fold(titulo)[:60] not in normalized:
            add(report, "alerta", "titulo-nao-localizado", "Título do catálogo não localizado no texto do PDF")
        if autor and fold(autor) not in normalized:
            add(report, "alerta", "autor-nao-localizado", "Nome do autor não localizado no texto do PDF")
        if orientador and fold(orientador) not in normalized:
            add(report, "alerta", "orientador-nao-localizado", "Nome do orientador não localizado no texto do PDF")
        metadata = reader.metadata or {}
        if not clean(metadata.get("/Title")):
            add(report, "alerta", "pdf-metadata-titulo", "PDF sem título nos metadados")
        if not clean(metadata.get("/Author")):
            add(report, "alerta", "pdf-metadata-autor", "PDF sem autor nos metadados")
    except Exception as exc:  # noqa: BLE001
        add(report, "erro", "pdf-invalido", f"Não foi possível ler o PDF: {exc}")


def evaluate(item: dict, terms: list[dict], check_terms_flag: bool, process_base: Path, static_base: Path) -> TccReport:
    curso = clean(item.get("curso") or "engenharia-de-software")
    titulo = clean(item.get("titulo"))
    autor = clean(item.get("autor"))
    orientador = clean(item.get("orientador"))
    semestre = clean(item.get("semestre"))
    report = TccReport(titulo=titulo or "(sem título)", curso=curso, autor=autor or "(sem autor)", semestre=semestre)

    if curso not in COURSES:
        add(report, "erro", "curso-invalido", f"Curso inválido: {curso}")
    for field_name, value in (("titulo", titulo), ("autor", autor), ("semestre", semestre), ("resumo", clean(item.get("resumo"))), ("pdf", clean(item.get("pdf")))):
        if not value:
            add(report, "erro", "campo-obrigatorio", f"Campo obrigatório vazio: {field_name}")
    if semestre and not re.match(r"^\d{4}\.[12]$", semestre):
        add(report, "erro", "semestre-invalido", f"Semestre fora do padrão AAAA.S: {semestre}")
    if len(clean(item.get("resumo"))) < 100:
        add(report, "alerta", "resumo-curto", "Resumo com menos de 100 caracteres")
    palavras = item.get("palavras_chave") or []
    if len(palavras) < 3:
        add(report, "alerta", "palavras-chave", "Menos de três palavras-chave")
    if item.get("doi") and not re.match(r"^10\.\d{4,9}/", clean(item.get("doi"))):
        add(report, "alerta", "doi-invalido", "DOI fora do formato esperado")

    if curso in COURSES:
        students = student_index(curso)
        authors = item.get("autores") or [
            {"nome": name, "slug": ""} for name in (split_list(autor) or [autor])
        ]
        for author in authors:
            name = clean(author.get("nome"))
            if not name:
                continue
            student = students.get(fold(name))
            if not student:
                add(report, "alerta", "discente-nao-cadastrado", f"Autor não cadastrado em discentes.yaml: {name}")
            elif not student.get("consentimento"):
                add(report, "alerta", "consentimento-ausente", f"Autor sem consentimento aprovado: {name}")
        if orientador and fold(orientador) not in teacher_index(curso):
            add(report, "alerta", "orientador-nao-cadastrado", "Orientador não cadastrado no corpo docente do curso")

    check_pdf(report, clean(item.get("pdf")), autor, orientador, titulo, static_base)

    proc = clean(item.get("processo"))
    if proc:
        folder = (ROOT / proc).resolve()
        try:
            folder.relative_to(ROOT)
        except ValueError:
            add(report, "erro", "processo-fora-repo", "Pasta do processo fora do repositório")
            folder = process_base / curso / (semestre or "sem-semestre") / slugify(titulo)
    else:
        folder = process_base / curso / (semestre or "sem-semestre") / slugify(titulo)
    if check_terms_flag:
        check_terms(report, folder, terms)
    return report


def duplicate_checks(reports: list[TccReport], items: list[dict]) -> None:
    seen_titles: dict[str, int] = {}
    seen_pdfs: dict[str, int] = {}
    for index, item in enumerate(items):
        title = fold(clean(item.get("titulo")))
        pdf = fold(clean(item.get("pdf")))
        if title:
            if title in seen_titles:
                add(reports[index], "erro", "titulo-duplicado", "Título duplicado no catálogo")
            seen_titles[title] = index
        if pdf:
            if pdf in seen_pdfs:
                add(reports[index], "erro", "pdf-duplicado", "PDF usado por mais de um TCC")
            seen_pdfs[pdf] = index


def summary(reports: list[TccReport]) -> dict:
    return {
        "total": len(reports),
        "completos": sum(1 for r in reports if r.status == "completo"),
        "com_ressalvas": sum(1 for r in reports if r.status == "com_ressalvas"),
        "incompletos": sum(1 for r in reports if r.status == "incompleto"),
        "erros": sum(len(r.errors) for r in reports),
        "alertas": sum(len(r.warnings) for r in reports),
    }


def render_console(reports: list[TccReport], result: dict, catalog_label: str) -> None:
    print(f"AUDITORIA DE TCCs — {TODAY}")
    print(f"Catálogo: {catalog_label}")
    print()
    for report in reports:
        print(f"[{report.status.upper()}] {report.semestre or '—'} · {report.curso} · {report.titulo}")
        print(f"  Autor: {report.autor} · PDF: {report.pdf_pages} pág. · {report.pdf_chars} caracteres")
        if report.termos:
            print("  Documentos: " + ", ".join(f"{k}={v}" for k, v in report.termos.items()))
        for issue in report.errors:
            print(f"  ERRO [{issue.code}] {issue.message}")
        for issue in report.warnings:
            print(f"  ALERTA [{issue.code}] {issue.message}")
        print()
    print("RESUMO: {total} TCC(s) · {completos} completo(s) · {com_ressalvas} com ressalva(s) · {incompletos} incompleto(s)".format(**result))
    print("        {erros} erro(s) · {alertas} alerta(s)".format(**result))


def render_markdown(reports: list[TccReport], result: dict, catalog_label: str) -> str:
    lines = [f"# Auditoria de TCCs — {TODAY}", "", f"Catálogo: `{catalog_label}`", "", "## Resumo", ""]
    lines.append("| Métrica | Valor |")
    lines.append("| --- | ---: |")
    for key, label in (("total", "TCCs"), ("completos", "Completos"), ("com_ressalvas", "Com ressalvas"), ("incompletos", "Incompletos"), ("erros", "Erros"), ("alertas", "Alertas")):
        lines.append(f"| {label} | {result[key]} |")
    lines.append("")
    for report in reports:
        lines += [f"## {report.titulo}", "", f"- Curso: `{report.curso}`", f"- Autor: {report.autor}", f"- Semestre: {report.semestre or '—'}", f"- Status: **{report.status}**", f"- PDF: {report.pdf_pages} páginas, {report.pdf_chars} caracteres"]
        if report.termos:
            lines.append("- Documentos: " + ", ".join(f"`{k}`={v}" for k, v in report.termos.items()))
        if report.errors:
            lines += ["", "### Erros", ""] + [f"- `{i.code}` — {i.message}" for i in report.errors]
        if report.warnings:
            lines += ["", "### Alertas", ""] + [f"- `{i.code}` — {i.message}" for i in report.warnings]
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, help="Catálogo alternativo (.yaml ou .xlsx).")
    parser.add_argument(
        "--fonte",
        choices=("auto", "yaml", "xlsx"),
        default="auto",
        help="Fonte do catálogo padrão: auto (planilha se existir), yaml ou xlsx.",
    )
    parser.add_argument("--processos-base", type=Path, default=PROCESSOS)
    parser.add_argument("--static-base", type=Path, default=STATIC)
    parser.add_argument("--sem-termos", action="store_true", help="Não audita documentos privados.")
    parser.add_argument("--strict", action="store_true", help="Retorna erro se houver qualquer inconsistência.")
    parser.add_argument("--require-tccs", action="store_true", help="Falha se o catálogo estiver vazio.")
    parser.add_argument("--only-curso", choices=sorted(COURSES))
    parser.add_argument("--json", type=Path, help="Grava o relatório JSON.")
    parser.add_argument("--markdown", type=Path, help="Grava o relatório Markdown.")
    args = parser.parse_args()

    items, source_path, kind = load_entries(args.catalogo, args.fonte)
    if source_path is None:
        print(
            "Catálogo não encontrado. Crie tccs/catalogo.yaml ou tccs/catalogo.xlsx.",
            file=sys.stderr,
        )
        return 1
    catalog_label = f"{source_path} ({kind})"
    if args.only_curso:
        items = [item for item in items if clean(item.get("curso") or "engenharia-de-software") == args.only_curso]

    terms = load_terms()
    reports = [evaluate(item, terms, not args.sem_termos, args.processos_base, args.static_base) for item in items]
    duplicate_checks(reports, items)
    result = summary(reports)
    result["sem_termos"] = bool(args.sem_termos)
    result["catalogo"] = str(source_path)
    result["fonte"] = kind

    render_console(reports, result, catalog_label)
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(render_markdown(reports, result, catalog_label), encoding="utf-8")
        print(f"Relatório Markdown: {args.markdown}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "gerado_em": TODAY,
            "catalogo": str(source_path),
            "fonte": kind,
            "sem_termos": bool(args.sem_termos),
            "resumo": result,
            "tccs": [
                {
                    "titulo": r.titulo,
                    "curso": r.curso,
                    "autor": r.autor,
                    "semestre": r.semestre,
                    "status": r.status,
                    "pdf_paginas": r.pdf_pages,
                    "pdf_caracteres": r.pdf_chars,
                    "termos": r.termos,
                    "issues": [i.__dict__ for i in r.issues],
                }
                for r in reports
            ],
        }
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Relatório JSON: {args.json}")

    if args.require_tccs and not reports:
        print("Nenhum TCC cadastrado e --require-tccs foi usado.", file=sys.stderr)
        return 1
    if args.strict and (result["erros"] or (args.require_tccs and not reports)):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
