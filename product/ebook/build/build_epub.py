#!/usr/bin/env python3
"""EPUB-Build für „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“.

Nutzt Python-Markdown + Calibre `ebook-convert`; danach Accessibility-Metadaten
und Normalisierung der Endungen. Validierung mit epubcheck.
"""

from __future__ import annotations

import html
import importlib.util
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pymupdf
import yaml
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[3]
BUILD = Path(__file__).resolve().parent
MANUSCRIPT = ROOT / "product" / "ebook" / "manuscript"
MANIFEST = BUILD / "manifest.yaml"
EPUB_CSS = BUILD / "epub.css"
OUT_HTML = BUILD / "wasdusagst-ebook-draft-epub.html"
OUT_EPUB = BUILD / "wasdusagst-ebook-draft.epub"
COVER_PNG = BUILD / "cover-draft.png"
COVER_FINAL = BUILD / "cover" / "cover-final.png"
DRAFT_PDF = BUILD / "wasdusagst-ebook-draft.pdf"

A11Y_SUMMARY = (
    "Reflowable EPUB 3 mit vollständigem Text, Überschriftenstruktur und "
    "Inhaltsverzeichnis. Keine Audio-, Video- oder Animationsinhalte. "
    "Einfach strukturierte Tabellen. Das Cover ist ein Bild mit alternativem Titel."
)


def enhance_epub(path: Path, title: str) -> None:
    """Add accessibility metadata and German cover language after Calibre."""
    with zipfile.ZipFile(path) as src:
        entries = {name: src.read(name) for name in src.namelist()}

    opf_name = next((name for name in entries if name.endswith("content.opf")), None)
    if not opf_name:
        raise SystemExit("content.opf nicht gefunden.")

    opf = entries[opf_name].decode("utf-8")
    opf = opf.replace(
        'prefix="calibre: https://calibre-ebook.com"',
        'prefix="calibre: https://calibre-ebook.com schema: http://schema.org/"',
    )
    meta = (
        '    <meta property="schema:accessMode">textual</meta>\n'
        '    <meta property="schema:accessMode">visual</meta>\n'
        '    <meta property="schema:accessModeSufficient">textual</meta>\n'
        '    <meta property="schema:accessibilityFeature">structuralNavigation</meta>\n'
        '    <meta property="schema:accessibilityFeature">tableOfContents</meta>\n'
        '    <meta property="schema:accessibilityFeature">alternativeText</meta>\n'
        '    <meta property="schema:accessibilityHazard">none</meta>\n'
        f'    <meta property="schema:accessibilitySummary">{html.escape(A11Y_SUMMARY)}</meta>\n'
    )
    if "schema:accessMode" not in opf:
        opf = opf.replace("  </metadata>", meta + "  </metadata>", 1)
    entries[opf_name] = opf.encode("utf-8")

    cover_title = html.escape(f"Cover: {title}")
    for name in list(entries):
        if name.endswith(("titlepage.xhtml", "cover.xhtml")):
            page = entries[name].decode("utf-8")
            page = page.replace('xml:lang="en"', 'lang="de" xml:lang="de"')
            if "<title>" not in page.split("<svg", 1)[-1]:
                page = re.sub(
                    r"(<svg\b[^>]*>)",
                    rf"\1<title>{cover_title}</title>",
                    page,
                    count=1,
                )
            entries[name] = page.encode("utf-8")

    tmp = path.with_suffix(path.suffix + ".tmp")
    names = list(entries)
    names.remove("mimetype")
    names.insert(0, "mimetype")
    with zipfile.ZipFile(tmp, "w") as dst:
        for name in names:
            info = zipfile.ZipInfo(name)
            info.compress_type = (
                zipfile.ZIP_STORED if name == "mimetype" else zipfile.ZIP_DEFLATED
            )
            dst.writestr(info, entries[name])
    tmp.replace(path)
    print(f"Accessibility-Metadaten ergänzt: {path.name}")


def load_builder():
    path = BUILD / "build.py"
    spec = importlib.util.spec_from_file_location("ebook_build", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def read_sources(files: list[str]) -> str:
    parts = []
    for name in files:
        path = MANUSCRIPT / name
        if not path.exists():
            raise SystemExit(f"Fehlende Manuskriptdatei: {path}")
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"^-\s+\[\s\]\s+", "- <span class=\"checkbox\"></span>", text, flags=re.M)
        text = re.sub(r"^-\s+\[[xX]\]\s+", "- <span class=\"checkbox\">✓</span>", text, flags=re.M)
        parts.append(f"\n\n<!-- FILE: {name} -->\n\n{text}\n")
    return "".join(parts)


def normalize_epub_extensions(path: Path) -> None:
    """Rename split .html files to .xhtml and update manifest/links."""
    with zipfile.ZipFile(path) as src:
        items = [(info.filename, src.read(info.filename)) for info in src.infolist()]

    tmp = path.with_name(path.stem + "-normalized.epub")
    with zipfile.ZipFile(tmp, "w") as dst:
        mimetype = next((data for name, data in items if name == "mimetype"), None)
        if mimetype is not None:
            dst.writestr("mimetype", mimetype, compress_type=zipfile.ZIP_STORED)
        for name, data in items:
            if name == "mimetype":
                continue
            new_name = name[:-5] + ".xhtml" if name.endswith(".html") else name
            if new_name.endswith((".xhtml", ".opf", ".ncx")):
                try:
                    text = data.decode("utf-8")
                    text = re.sub(r'(href="[^"]*?)\.html', r"\1.xhtml", text)
                    text = re.sub(r'(src="[^"]*?)\.html', r"\1.xhtml", text)
                    data = text.encode("utf-8")
                except UnicodeDecodeError:
                    pass
            dst.writestr(new_name, data, compress_type=zipfile.ZIP_DEFLATED)
    tmp.replace(path)


def main() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    files = list(manifest["files"])
    builder = load_builder()
    source = read_sources(files)
    body, tokens = builder.convert(source)
    toc = builder.build_toc(tokens, manifest.get("toc_parts"))
    css = EPUB_CSS.read_text(encoding="utf-8")
    docs = "\n".join(
        f'<section class="doc" data-file="{name}">{builder.classify_blockquotes(fragment)}</section>'
        for name, fragment in builder.split_documents(body)
    )
    html_text = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>{manifest['title']}</title>
<style>{css}</style>
</head>
<body>
{toc}
{docs}
</body>
</html>
"""
    OUT_HTML.write_text(html_text, encoding="utf-8")
    print(f"HTML: {OUT_HTML}")

    cover = COVER_FINAL if COVER_FINAL.exists() else COVER_PNG
    if not COVER_FINAL.exists() and DRAFT_PDF.exists():
        doc = pymupdf.open(DRAFT_PDF)
        pix = doc[0].get_pixmap(dpi=200)
        pix.save(COVER_PNG)
        cover = COVER_PNG
    print(f"Cover: {cover}")

    converter = shutil.which("ebook-convert") or r"C:\Program Files\Calibre2\ebook-convert.exe"
    cmd = [
        converter,
        str(OUT_HTML),
        str(OUT_EPUB),
        "--title", str(manifest.get("title", "")),
        "--authors", str(manifest.get("author", "")),
        "--language", str(manifest.get("language", "de")),
        "--output-profile", "tablet",
        "--epub-version", "3",
        "--level1-toc", "//*[name()='h1']",
    ]
    if cover.exists():
        cmd += ["--cover", str(cover)]
    print("Calibre:", " ".join(cmd))
    subprocess.run(cmd, check=True, timeout=300)

    if not OUT_EPUB.exists():
        raise SystemExit("EPUB wurde nicht erzeugt.")

    enhance_epub(OUT_EPUB, str(manifest.get("title", "")))
    normalize_epub_extensions(OUT_EPUB)

    print(f"EPUB: {OUT_EPUB} ({OUT_EPUB.stat().st_size / 1024:.0f} KB)")
    with zipfile.ZipFile(OUT_EPUB) as z:
        names = z.namelist()
        print("EPUB-Dateien:", len(names))
        for needle in ["content.opf", "toc.ncx", "nav.xhtml", "cover"]:
            hits = [n for n in names if needle.lower() in n.lower()]
            print(f"  {needle}: {hits[:3] if hits else 'fehlt'}")

    try:
        meta = subprocess.run(["ebook-meta", str(OUT_EPUB)], capture_output=True, text=True, timeout=60)
        print(meta.stdout.strip()[:1200])
    except Exception as exc:  # pragma: no cover
        print(f"Metadaten nicht lesbar: {exc}")


if __name__ == "__main__":
    main()
