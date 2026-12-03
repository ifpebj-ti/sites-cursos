#!/usr/bin/env python3
"""Copia fotos de fotos/ para assets/ e atualiza os links no YAML.

Convenção:
  fotos/docentes/<slug-do-docente>.jpg
  fotos/discentes/<curso>/<slug-do-discente>.jpg

O Hugo continua responsável pelo recorte quadrado, WebP e tamanhos de exibição.
"""
from __future__ import annotations

import filecmp
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "fotos"
DOCENTES_SOURCE = PHOTOS / "docentes"
DISCRETES_SOURCE = PHOTOS / "discentes"
DOCENTES_DATA = ROOT / "dados" / "docentes.yaml"
TAES_SOURCE = PHOTOS / "taes"
TAES_DATA = ROOT / "dados" / "taes.yaml"
SITES = {
    "ads": ROOT / "sites" / "ads",
    "engenharia-de-software": ROOT / "sites" / "engenharia-de-software",
}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}



def slugify(value: str) -> str:
    text = unicodedata.normalize("NFKD", value)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"^-+|-+$", "", re.sub(r"[^a-z0-9]+", "-", text.lower()))


def images(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        item
        for item in folder.iterdir()
        if item.is_file() and item.suffix.lower() in IMAGE_EXTS
    )


def yaml_header(path: Path) -> str:
    """Mantém o cabeçalho comentado antes da primeira chave de topo."""
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if re.match(r"^[A-Za-z_][\w-]*:", line):
            return "\n".join(lines[:index]).rstrip() + "\n"
    return ""


def load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def save_yaml(path: Path, data: dict[str, Any]) -> None:
    header = yaml_header(path)
    body = yaml.safe_dump(
        data,
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=1000,
    )
    path.write_text(header + body, encoding="utf-8")


def find_by_slug(items: list[dict[str, Any]], slug: str, key: str = "nome") -> dict[str, Any] | None:
    for item in items:
        if slugify(str(item.get(key) or "")) == slug:
            return item
    return None


def copy_image(source: Path, destination_dir: Path, slug: str) -> Path:
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / f"{slug}{source.suffix.lower()}"
    if destination.exists() and filecmp.cmp(source, destination, shallow=False):
        return destination
    shutil.copy2(source, destination)
    return destination


def remove_old_asset(old_path: str, slug: str, destination_dir: Path) -> None:
    old = destination_dir / Path(old_path).name
    if old.name.startswith(f"{slug}.") and old.exists():
        old.unlink()


def update_photo(
    path: Path,
    collection: str,
    name: str,
    photo: str,
    old_photo: str,
    asset_dir: Path,
) -> bool:
    data = load_yaml(path)
    items = data.get(collection) or []
    item = next((entry for entry in items if entry.get("nome") == name), None)
    if item is None:
        return False
    if item.get("foto") == photo:
        return False
    slug = slugify(name)
    if old_photo and old_photo != photo:
        remove_old_asset(old_photo, slug, asset_dir)
    item["foto"] = photo
    save_yaml(path, data)
    return True


def main() -> int:
    changed = 0

    # Docentes: fonte central e assets compartilhados do tema.
    docentes_data = load_yaml(DOCENTES_DATA)
    docentes = docentes_data.get("docentes") or []
    docentes_assets = ROOT / "themes" / "ifpe-curso" / "assets" / "img" / "docentes"
    for source in images(DOCENTES_SOURCE):
        slug = slugify(source.stem)
        doc = find_by_slug(docentes, slug)
        if doc is None:
            print(f"! Docente não encontrado para {source.name} (slug: {slug})", file=sys.stderr)
            continue
        destination = copy_image(source, docentes_assets, slug)
        photo = f"img/docentes/{destination.name}"
        old_photo = str(doc.get("foto") or "")
        if update_photo(DOCENTES_DATA, "docentes", doc["nome"], photo, old_photo, docentes_assets):
            changed += 1
            print(f"docente: {doc['nome']} -> {photo}")

    # TAEs: fonte central e assets compartilhados do tema.
    if TAES_DATA.exists():
        taes_data = load_yaml(TAES_DATA)
        taes = taes_data.get("taes") or []
        taes_assets = ROOT / "themes" / "ifpe-curso" / "assets" / "img" / "taes"
        for source in images(TAES_SOURCE):
            slug = slugify(source.stem)
            tae = find_by_slug(taes, slug)
            if tae is None:
                print(f"! TAE não encontrado para {source.name} (slug: {slug})", file=sys.stderr)
                continue
            destination = copy_image(source, taes_assets, slug)
            photo = f"img/taes/{destination.name}"
            old_photo = str(tae.get("foto") or "")
            if update_photo(TAES_DATA, "taes", tae["nome"], photo, old_photo, taes_assets):
                changed += 1
                print(f"tae: {tae['nome']} -> {photo}")

    # Discentes: uma pasta de origem e um cadastro por curso.
    for course, site_dir in SITES.items():
        source_dir = DISCRETES_SOURCE / course
        data_path = site_dir / "data" / "discentes.yaml"
        if not data_path.exists():
            continue
        data = load_yaml(data_path)
        students = data.get("discentes") or []
        assets_dir = site_dir / "assets" / "img" / "discentes"
        for source in images(source_dir):
            slug = slugify(source.stem)
            student = find_by_slug(students, slug)
            if student is None:
                print(f"! Discente não encontrado em {course} para {source.name} (slug: {slug})", file=sys.stderr)
                continue
            destination = copy_image(source, assets_dir, slug)
            photo = f"img/discentes/{destination.name}"
            old_photo = str(student.get("foto") or "")
            if update_photo(data_path, "discentes", student["nome"], photo, old_photo, assets_dir):
                changed += 1
                print(f"discente {course}: {student['nome']} -> {photo}")

    if changed and TAES_DATA.exists():
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "sincronizar_taes.py")],
            cwd=ROOT, text=True, capture_output=True,
        )

    # Regenera os cadastros por curso depois de atualizar a fonte central.
    if changed or any(images(DOCENTES_SOURCE)):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "sincronizar_docentes.py")],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        if result.stdout:
            print(result.stdout.strip())
        if result.returncode != 0:
            print(result.stderr, file=sys.stderr)
            return result.returncode

    print(f"Fotos importadas: {changed} link(s) atualizado(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
