#!/usr/bin/env python3
"""Atualiza os resumos acadêmicos dos docentes a partir de ORCID e Lattes.

- ORCID: API pública v3.0 (https://pub.orcid.org/).
- Lattes: espelho público do DGP/CNPq (https://dgp.cnpq.br/dgp/espelhorh/<id>),
  que expõe titulação, áreas, grupos de pesquisa e a data de atualização do CV.

O script é idempotente: grava apenas quando o conteúdo muda. Em caso de falha de
uma fonte, preserva o resumo anterior daquela pessoa.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import requests
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
USER_AGENT = (
    "IFPE-Portais-Cursos/1.0 "
    "(+https://github.com/ifpebj-ti/sites-cursos; contato: ccads@belojardim.ifpe.edu.br)"
)
TIMEOUT = 30
TODAY = dt.date.today().isoformat()
SLEEP_BETWEEN_PEOPLE = 0.8
LATTES_API = "https://busca-cv-lattes-api.cnpq.br/busca-textual-api/v1/busca-curriculo/cv"


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def clean_text(value: Any) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\s+", " ", text).strip()


def truncate_text(text: str, limit: int = 1400) -> str:
    text = clean_text(text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if ". " in cut:
        cut = cut.rsplit(". ", 1)[0] + "."
    else:
        cut = cut.rstrip() + "…"
    return cut


def normalize_orcid(value: Any) -> str | None:
    match = re.search(r"(\d{4}-\d{4}-\d{4}-[\dXx]{4})", str(value or ""))
    return match.group(1).upper() if match else None


def normalize_lattes(value: Any) -> str | None:
    match = re.search(r"(\d{10,})", str(value or ""))
    return match.group(1) if match else None


def slugify(name: str) -> str:
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def dedupe(items: list[str], limit: int | None = None) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        value = clean_text(item)
        key = unicodedata.normalize("NFKD", value).casefold()
        key = re.sub(r"\s+", " ", key).strip()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(value)
    return result[:limit] if limit else result


def request(session: requests.Session, url: str, **kwargs: Any) -> requests.Response:
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"}
    headers.update(kwargs.pop("headers", {}))
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = session.get(url, headers=headers, timeout=TIMEOUT, **kwargs)
            if response.status_code in {429, 500, 502, 503, 504}:
                raise requests.HTTPError(f"HTTP {response.status_code}", response=response)
            response.raise_for_status()
            return response
        except Exception as exc:  # noqa: BLE001 - tentamos novamente e reportamos no fim
            last_error = exc
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Falha ao acessar {url}: {last_error}") from last_error


# ---------------------------------------------------------------------------
# ORCID
# ---------------------------------------------------------------------------
def orcid_year_range(start: dict, end: dict) -> str:
    start_year = ((start or {}).get("year") or {}).get("value")
    end_year = ((end or {}).get("year") or {}).get("value")
    if start_year and end_year and start_year != end_year:
        return f"{start_year}–{end_year}"
    if start_year and end_year:
        return str(start_year)
    if start_year:
        return f"{start_year}–atual"
    return ""


def orcid_affiliations(groups: list[dict], kind: str) -> list[str]:
    result: list[str] = []
    for group in groups or []:
        for summary in group.get("summaries", []):
            item = summary.get(f"{kind}-summary")
            if not item:
                continue
            role = clean_text(item.get("role-title"))
            organization = clean_text((item.get("organization") or {}).get("name"))
            period = orcid_year_range(item.get("start-date") or {}, item.get("end-date") or {})
            if role and organization:
                line = f"{role} — {organization}"
            elif role:
                line = role
            elif organization:
                line = organization
            else:
                line = ""
            if period:
                line = f"{line} ({period})" if line else period
            if line:
                result.append(line)
    return dedupe(result, 12)


def orcid_works(groups: list[dict]) -> list[dict]:
    works: list[dict] = []
    for group in groups or []:
        summaries = group.get("work-summary") or []
        if not summaries:
            continue
        item = summaries[0]
        title = clean_text((((item.get("title") or {}).get("title")) or {}).get("value"))
        if not title:
            continue
        year = (((item.get("publication-date") or {}).get("year")) or {}).get("value")
        url = clean_text((item.get("url") or {}).get("value"))
        if not url:
            for ext in ((item.get("external-ids") or {}).get("external-id") or []):
                if ext.get("external-id-type") == "doi" and ext.get("external-id-value"):
                    url = "https://doi.org/" + clean_text(ext["external-id-value"])
                    break
        works.append({"titulo": title, "ano": str(year) if year else "", "url": url})
    works.sort(key=lambda w: (w["ano"] or "0"), reverse=True)
    # remove títulos repetidos mantendo o mais recente
    unique: list[dict] = []
    seen: set[str] = set()
    for work in works:
        key = unicodedata.normalize("NFKD", work["titulo"]).casefold()
        if key in seen:
            continue
        seen.add(key)
        unique.append(work)
    return unique[:5]


def fetch_orcid(session: requests.Session, orcid: str) -> dict[str, Any] | None:
    response = request(
        session,
        f"https://pub.orcid.org/v3.0/{orcid}/record",
        headers={"Accept": "application/json"},
    )
    record = response.json()
    person = record.get("person") or {}
    activities = record.get("activities-summary") or {}

    biography = clean_text((person.get("biography") or {}).get("content"))
    keywords = [
        clean_text((item or {}).get("content"))
        for item in ((person.get("keywords") or {}).get("keyword") or [])
    ]
    educations = orcid_affiliations(
        ((activities.get("educations") or {}).get("affiliation-group") or []), "education"
    )
    employments = orcid_affiliations(
        ((activities.get("employments") or {}).get("affiliation-group") or []), "employment"
    )
    works = orcid_works((activities.get("works") or {}).get("group") or [])

    return {
        "orcid": orcid,
        "bio": truncate_text(biography),
        "keywords": dedupe(keywords, 12),
        "formacao": educations,
        "atuacao": employments,
        "producao": works,
        "consultado_em": TODAY,
    }


# ---------------------------------------------------------------------------
# Lattes (espelho DGP/CNPq)
# ---------------------------------------------------------------------------
def name_tokens(name: str) -> set[str]:
    normalized = unicodedata.normalize("NFKD", name or "")
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch)).casefold()
    return {token for token in re.findall(r"[a-z]{3,}", normalized) if token not in {
        "dos", "das", "de", "da", "do", "e", "del", "van", "von"
    }}


def names_compatible(expected: str, found: str) -> bool:
    expected_tokens = name_tokens(expected)
    found_tokens = name_tokens(found)
    if not expected_tokens or not found_tokens:
        return True
    return len(expected_tokens & found_tokens) >= min(2, len(expected_tokens))


def publication_url(value: Any) -> str:
    url = clean_text(value)
    if not url:
        return ""
    if url.startswith("http"):
        return url
    if url.startswith("10."):
        return "https://doi.org/" + url
    return url


def publication_type(item: dict[str, Any]) -> str:
    subtype = clean_text(item.get("subTipoproducao"))
    mapping = {
        "Artigos Completos publicados em periódicos": "Artigo em periódico",
        "Artigos Aceitos para publicação": "Artigo aceito",
        "Livros e Capítulos": "Livro ou capítulo",
        "Trabalhos publicados em anais de congressos": "Trabalho em anais",
        "Resumos publicados em anais de congressos": "Resumo em anais",
        "Resumos expandidos publicados em anais de congressos": "Resumo expandido",
        "Apresentações de Trabalho": "Apresentação de trabalho",
    }
    return mapping.get(subtype, subtype)


def publication_venue(item: dict[str, Any]) -> str:
    return clean_text(
        item.get("tituloPeriodicoPublic")
        or item.get("nmePeriodico")
        or item.get("nomeEvento")
        or item.get("tituloDosAnaisOuProcedings")
        or item.get("nomeEditora")
    )


def publication_citations(item: dict[str, Any]) -> int:
    total = 0
    for citation in item.get("citacoes") or []:
        value = citation.get("nroCitacoes")
        if isinstance(value, int):
            total += value
    return total


def fetch_lattes_producao(session: requests.Session, lattes_id: str) -> list[dict[str, Any]]:
    try:
        response = request(
            session,
            f"{LATTES_API}/{lattes_id}/producao",
            headers={"Accept": "application/json"},
        )
        items = response.json()
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Lattes {lattes_id}: produção indisponível ({exc})", file=sys.stderr)
        return []
    if not isinstance(items, list):
        return []

    priority = {
        "Artigo em periódico": 0,
        "Artigo aceito": 0,
        "Livro ou capítulo": 1,
        "Trabalho em anais": 2,
        "Resumo expandido": 3,
        "Resumo em anais": 4,
        "Apresentação de trabalho": 5,
    }
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        if clean_text(item.get("tipoProducao")) != "Produção Bibliográfica":
            continue
        title = clean_text(item.get("tituloProducao"))
        if not title:
            continue
        key = unicodedata.normalize("NFKD", title).casefold()
        if key in seen:
            continue
        seen.add(key)
        selected.append(item)

    def sort_key(item: dict[str, Any]) -> tuple:
        year = str(item.get("anoProducao") or "0")
        year_number = int(year) if year.isdigit() else 0
        relevant = 1 if clean_text(item.get("staRelevancia")).upper() == "SIM" else 0
        kind = publication_type(item)
        return (
            -relevant,
            -year_number,
            -publication_citations(item),
            priority.get(kind, 9),
            title_key(item),
        )

    def title_key(item: dict[str, Any]) -> str:
        return unicodedata.normalize("NFKD", clean_text(item.get("tituloProducao"))).casefold()

    selected.sort(key=sort_key)
    result: list[dict[str, Any]] = []
    for item in selected[:5]:
        result.append(
            {
                "titulo": clean_text(item.get("tituloProducao")),
                "ano": clean_text(item.get("anoProducao")),
                "url": publication_url(item.get("urlProducao")),
                "tipo": publication_type(item),
                "veiculo": publication_venue(item),
            }
        )
    return result


def fetch_lattes_biografia(session: requests.Session, lattes_id: str) -> str:
    try:
        response = request(
            session,
            f"{LATTES_API}/{lattes_id}/estrutura",
            headers={"Accept": "application/json"},
        )
        payload = response.json()
        cvdoc = payload.get("cvdoc")
        if isinstance(cvdoc, str):
            cvdoc = json.loads(cvdoc)
        dados = (cvdoc or {}).get("DADOS-GERAIS") or {}
        resumo = dados.get("RESUMO-CV") or {}
        if isinstance(resumo, str):
            text = resumo
        else:
            text = (
                resumo.get("TEXTO-RESUMO-CV-RH")
                or resumo.get("TEXTO-RESUMO-CV-RH-EN")
                or ""
            )
        return truncate_text(clean_text(text))
    except Exception as exc:  # noqa: BLE001
        print(f"  ! Lattes {lattes_id}: biografia indisponível ({exc})", file=sys.stderr)
        return ""


def fetch_lattes(session: requests.Session, lattes_id: str, expected_name: str) -> dict[str, Any] | None:
    producao = fetch_lattes_producao(session, lattes_id)
    biografia = fetch_lattes_biografia(session, lattes_id)
    try:
        response = request(session, f"https://dgp.cnpq.br/dgp/espelhorh/{lattes_id}")
    except Exception as exc:  # noqa: BLE001
        if producao or biografia:
            print(
                f"  ! Lattes {lattes_id}: metadados do DGP indisponíveis; usando biografia/produção do Lattes.",
                file=sys.stderr,
            )
            return {
                "lattes": lattes_id,
                "nome": expected_name,
                "titulacao": "",
                "areas": [],
                "grupos": [],
                "atualizado_lattes": "",
                "biografia": biografia,
                "producao": producao,
                "consultado_em": TODAY,
            }
        raise RuntimeError(f"Lattes indisponível: {exc}") from exc
    soup = BeautifulSoup(response.content, "html.parser")

    headings = [clean_text(item.get_text(" ")) for item in soup.find_all("h1")]
    found_name = headings[1] if len(headings) > 1 else ""
    if found_name and not names_compatible(expected_name, found_name):
        print(
            f"  ! Lattes {lattes_id}: nome divergente ({found_name!r}); registro ignorado.",
            file=sys.stderr,
        )
        return None

    fields: dict[str, str] = {}
    areas: list[str] = []
    for group in soup.select(".control-group"):
        label = group.find("label")
        controls = group.select_one(".controls")
        if not label or not controls:
            continue
        key = clean_text(label.get_text(" ")).rstrip(":")
        if key == "Áreas de atuação":
            areas = dedupe([item.get_text(" ") for item in controls.select("li")], 15)
        elif key:
            fields[key] = clean_text(controls.get_text(" "))

    groups: list[str] = []
    table = soup.select_one("#gruposPesquisa table")
    if table:
        for row in table.select("tbody tr"):
            cells = [clean_text(cell.get_text(" ")) for cell in row.find_all("td")]
            if len(cells) >= 2 and cells[0]:
                groups.append(f"{cells[0]} ({cells[1]})" if cells[1] else cells[0])

    if not fields and not areas and not groups:
        if producao or biografia:
            print(
                f"  ! Lattes {lattes_id}: DGP sem metadados; usando biografia/produção do Lattes.",
                file=sys.stderr,
            )
            return {
                "lattes": lattes_id,
                "nome": expected_name,
                "titulacao": "",
                "areas": [],
                "grupos": [],
                "atualizado_lattes": "",
                "biografia": biografia,
                "producao": producao,
                "consultado_em": TODAY,
            }
        print(f"  ! Lattes {lattes_id}: página sem dados reconhecíveis.", file=sys.stderr)
        return None

    return {
        "lattes": lattes_id,
        "nome": found_name,
        "titulacao": fields.get("Titulação", ""),
        "areas": areas,
        "grupos": dedupe(groups, 8),
        "atualizado_lattes": fields.get("Última atualização do Currículo Lattes", ""),
        "biografia": biografia,
        "producao": producao,
        "consultado_em": TODAY,
    }


# ---------------------------------------------------------------------------
# Montagem do resumo
# ---------------------------------------------------------------------------
def lattes_paragraph(lattes: dict[str, Any] | None) -> str:
    if not lattes:
        return ""
    parts: list[str] = []
    if lattes.get("titulacao"):
        parts.append(f"Possui titulação de {lattes['titulacao']}.")
    if lattes.get("areas"):
        parts.append("Atua nas áreas de " + ", ".join(lattes["areas"]) + ".")
    if lattes.get("grupos"):
        parts.append(
            "Participa do(s) grupo(s) de pesquisa " + "; ".join(lattes["grupos"]) + "."
        )
    if lattes.get("atualizado_lattes"):
        parts.append(f"Currículo Lattes atualizado em {lattes['atualizado_lattes']}.")
    return " ".join(parts)


def orcid_paragraph(orcid: dict[str, Any] | None) -> str:
    if not orcid:
        return ""
    if orcid.get("bio"):
        return orcid["bio"]
    parts: list[str] = []
    if orcid.get("formacao"):
        parts.append("Formação registrada no ORCID: " + "; ".join(orcid["formacao"]) + ".")
    if orcid.get("keywords"):
        parts.append("Interesses de pesquisa: " + ", ".join(orcid["keywords"]) + ".")
    if parts:
        return " ".join(parts)
    return ""


def build_summary(
    name: str,
    orcid: dict[str, Any] | None,
    lattes: dict[str, Any] | None,
) -> dict[str, Any] | None:
    orcid_text = orcid_paragraph(orcid)
    lattes_text = lattes_paragraph(lattes)
    if not orcid_text and not lattes_text:
        if lattes and lattes.get("producao"):
            orcid_text = "Publicações recuperadas do Currículo Lattes."
        elif orcid and orcid.get("producao"):
            orcid_text = "Produção recuperada do ORCID."
        else:
            return None

    lattes_bio = clean_text((lattes or {}).get("biografia", ""))
    resumo = lattes_bio or orcid_text or lattes_text
    lattes_resumo = ""
    if lattes_text and lattes_text.strip() != resumo.strip():
        lattes_resumo = lattes_text
    elif orcid_text and orcid_text.strip() != resumo.strip():
        lattes_resumo = ""

    formacao = list(orcid.get("formacao", [])) if orcid else []
    if lattes and lattes.get("titulacao"):
        formacao.append(f"Titulação em {lattes['titulacao']} (Lattes)")
    formacao = dedupe(formacao, 10)

    areas = dedupe(
        (lattes.get("areas", []) if lattes else []) + (orcid.get("keywords", []) if orcid else []),
        12,
    )
    grupos = dedupe(lattes.get("grupos", []) if lattes else [], 8)
    producao: list[dict[str, Any]] = []
    seen_publications: set[str] = set()
    for item in (lattes.get("producao", []) if lattes else []) + (orcid.get("producao", []) if orcid else []):
        title = clean_text(item.get("titulo"))
        if not title:
            continue
        key = unicodedata.normalize("NFKD", title).casefold()
        if key in seen_publications:
            continue
        seen_publications.add(key)
        producao.append(item)
        if len(producao) >= 5:
            break

    fontes: list[str] = []
    if orcid:
        fontes.append("ORCID")
    if lattes:
        fontes.append("Lattes")

    return {
        "nome": name,
        "resumo": resumo,
        "lattes_resumo": lattes_resumo,
        "formacao": formacao,
        "areas": areas,
        "atuacao": orcid.get("atuacao", []) if orcid else [],
        "grupos": grupos,
        "producao": producao,
        "fontes": fontes,
        "orcid": orcid["orcid"] if orcid else "",
        "lattes": lattes["lattes"] if lattes else "",
        "orcid_atualizado_em": TODAY if orcid else "",
        "lattes_atualizado_em": lattes.get("atualizado_lattes", "") if lattes else "",
        "atualizado_em": TODAY,
    }


# ---------------------------------------------------------------------------
# Dados do site
# ---------------------------------------------------------------------------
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


def load_previous(site_dir: Path) -> dict[str, dict[str, Any]]:
    path = site_dir / "data" / "resumos.yaml"
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    result: dict[str, dict[str, Any]] = {}
    for item in data.get("docentes") or []:
        if item.get("nome"):
            result[item["nome"]] = item
    return result


def collect_people(sites: list[str]) -> dict[str, dict[str, Any]]:
    people: dict[str, dict[str, Any]] = {}
    for site in sites:
        for item in load_docentes(SITES[site]):
            name = item.get("nome")
            if not name:
                continue
            person = people.setdefault(name, {"nome": name, "orcid": "", "lattes": ""})
            person["orcid"] = person["orcid"] or normalize_orcid(item.get("orcid")) or ""
            person["lattes"] = person["lattes"] or normalize_lattes(item.get("lattes")) or ""
    return people


def write_resumos(site_dir: Path, entries: list[dict[str, Any]], dry_run: bool) -> bool:
    path = site_dir / "data" / "resumos.yaml"
    previous_text = path.read_text(encoding="utf-8") if path.exists() else ""
    header = (
        "# Resumos acadêmicos gerados a partir de ORCID e Lattes.\n"
        "# Atualizado por scripts/atualizar_resumos.py (workflow \"Atualizar resumos dos docentes\").\n"
    )
    document = {
        "atualizado_em": TODAY if entries else "",
        "docentes": entries,
    }
    body = yaml.safe_dump(
        document,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=1000,
    )
    content = header + body
    changed = content != previous_text
    if changed and not dry_run:
        path.write_text(content, encoding="utf-8")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Não grava os arquivos.")
    parser.add_argument("--only-name", help="Processa apenas o docente com este nome (teste).")
    parser.add_argument(
        "--site",
        choices=sorted(SITES),
        action="append",
        help="Processa apenas um site (pode repetir). Padrão: todos.",
    )
    args = parser.parse_args()

    sites = args.site or list(SITES)
    people = collect_people(sites)
    if args.only_name:
        people = {name: data for name, data in people.items() if name == args.only_name}
        if not people:
            print(f"Docente não encontrado: {args.only_name}", file=sys.stderr)
            return 1

    session = requests.Session()
    summaries: dict[str, dict[str, Any]] = {}
    previous_by_site = {site: load_previous(SITES[site]) for site in sites}

    for index, (name, person) in enumerate(sorted(people.items()), start=1):
        orcid_id = person.get("orcid")
        lattes_id = person.get("lattes")
        if not orcid_id and not lattes_id:
            continue
        print(f"[{index}/{len(people)}] {name} ({orcid_id or 'sem ORCID'} · {lattes_id or 'sem Lattes'})")

        orcid_data = None
        lattes_data = None
        if orcid_id:
            try:
                orcid_data = fetch_orcid(session, orcid_id)
                print(f"  ORCID ok: {len(orcid_data.get('producao', []))} produções")
            except Exception as exc:  # noqa: BLE001
                print(f"  ! ORCID {orcid_id}: {exc}", file=sys.stderr)
        if lattes_id:
            try:
                lattes_data = fetch_lattes(session, lattes_id, name)
                print(f"  Lattes ok: {lattes_data.get('titulacao') or 'sem titulação'}")
            except Exception as exc:  # noqa: BLE001
                print(f"  ! Lattes {lattes_id}: {exc}", file=sys.stderr)

        previous = None
        for site in sites:
            if name in previous_by_site[site]:
                previous = previous_by_site[site][name]
                break

        failed_sources = []
        if orcid_id and orcid_data is None:
            failed_sources.append("ORCID")
        if lattes_id and lattes_data is None:
            failed_sources.append("Lattes")
        if failed_sources and previous:
            summaries[name] = previous
            print("  ! " + "/".join(failed_sources) + " indisponível: mantido resumo anterior.")
            time.sleep(SLEEP_BETWEEN_PEOPLE)
            continue

        summary = build_summary(name, orcid_data, lattes_data)
        if summary:
            summaries[name] = summary
        elif previous:
            summaries[name] = previous
            print("  Mantido resumo anterior (fontes sem conteúdo).")

        time.sleep(SLEEP_BETWEEN_PEOPLE)

    if args.only_name and not summaries:
        print("Nenhum resumo gerado para o docente informado; arquivos preservados.")
        return 0

    for site in sites:
        entries: list[dict[str, Any]] = []
        for docent in load_docentes(SITES[site]):
            name = docent.get("nome")
            if name in summaries:
                entry = dict(summaries[name])
            elif args.only_name and name in previous_by_site[site]:
                # Em execução parcial, preserva os resumos dos demais docentes.
                entry = dict(previous_by_site[site][name])
            else:
                continue
            entry["slug"] = docent.get("slug") or slugify(name)
            entries.append(entry)
        changed = write_resumos(SITES[site], entries, args.dry_run)
        print(
            f"{site}: {len(entries)} resumo(s) · {'alterado' if changed else 'sem alterações'}"
            + (" (dry-run)" if args.dry_run else "")
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
