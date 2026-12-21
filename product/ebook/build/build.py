#!/usr/bin/env python3
"""Build für das Ebook „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“.

Erzeugt aus den Markdown-Kapiteln ein druckbares HTML und (mit Chrome/Edge)
ein A4-PDF. Design: „Morgenlicht & Stufen“ — Fraunces + Source Serif 4 + Inter.

Beispiel:
    python product/ebook/build/build.py
    python product/ebook/build/build.py --print
    python product/ebook/build/build.py --html-only
"""

from __future__ import annotations

import argparse
import html
import os
import re
import subprocess
import sys
from pathlib import Path

import markdown
import pymupdf
import yaml
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

ROOT = Path(__file__).resolve().parents[3]
BUILD = Path(__file__).resolve().parent
MANUSCRIPT = ROOT / "product" / "ebook" / "manuscript"
MANIFEST = BUILD / "manifest.yaml"
STYLE = BUILD / "style.css"
PRINT_STYLE = BUILD / "style-print.css"
OUT_HTML = BUILD / "wasdusagst-ebook-draft.html"
OUT_PDF = BUILD / "wasdusagst-ebook-draft.pdf"
PRINT_HTML = BUILD / "wasdusagst-ebook-print-draft.html"
PRINT_PDF = BUILD / "wasdusagst-ebook-print-draft.pdf"

CHROME_CANDIDATES = [
    os.environ.get("CHROME_PATH", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def load_manifest() -> dict:
    data = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    if not data or "files" not in data:
        raise SystemExit("manifest.yaml enthält keine Dateiliste.")
    return data


def read_sources(files: list[str]) -> str:
    parts: list[str] = []
    for name in files:
        path = MANUSCRIPT / name
        if not path.exists():
            raise SystemExit(f"Fehlende Manuskriptdatei: {path}")
        text = path.read_text(encoding="utf-8")
        # Task-Listen in druckbare Kästchen umwandeln.
        text = re.sub(r"^-\s+\[\s\]\s+", "- <span class=\"checkbox\"></span>", text, flags=re.M)
        text = re.sub(r"^-\s+\[[xX]\]\s+", "- <span class=\"checkbox\">✓</span>", text, flags=re.M)
        parts.append(f"\n\n<!-- FILE: {name} -->\n\n{text}\n")
    return "".join(parts)


def convert(markdown_text: str) -> tuple[str, list[dict]]:
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists", "attr_list"],
        extension_configs={"toc": {"toc_depth": "1-2", "permalink": False}},
        output_format="html5",
    )
    body = md.convert(markdown_text)
    return body, getattr(md, "toc_tokens", [])


def classify_blockquotes(fragment: str) -> str:
    def replace(match: re.Match[str]) -> str:
        inner = match.group(1)
        stripped = inner.lstrip()
        if "Was die Forschung sagt" in inner:
            cls = "evidence"
        elif "Safety" in inner:
            cls = "safety"
        elif "Lernziel" in inner:
            cls = "goal"
        elif stripped.startswith("<p><strong>Vorlage") or stripped.startswith("<p><em>Vorlage"):
            cls = "template"
        else:
            cls = "note"
        return f'<blockquote class="{cls}">{inner}</blockquote>'

    return re.sub(r"<blockquote>(.*?)</blockquote>", replace, fragment, flags=re.S)


def split_documents(body: str) -> list[tuple[str, str]]:
    parts = re.split(r"<!--\s*FILE:\s*([^\s]+)\s*-->", body)
    # parts = [vorlauf, name1, html1, name2, html2, ...]
    docs: list[tuple[str, str]] = []
    for i in range(1, len(parts), 2):
        name = parts[i]
        fragment = parts[i + 1] if i + 1 < len(parts) else ""
        # Interne Manuskript-Metadaten (Status, Claims, Notizen) gehören nicht
        # in das ausgelieferte HTML/EPUB.
        fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
        fragment = classify_blockquotes(fragment)
        docs.append((name, fragment))
    return docs


def build_toc(tokens: list[dict], parts: list[dict] | None = None) -> str:
    entries: list[tuple[str, str]] = []
    first = True
    for token in tokens:
        if token.get("level") != 1:
            continue
        if first:
            entries.append(("Titel", token["id"]))
            first = False
            continue
        entries.append((html.unescape(token["name"]), token["id"]))
    if not entries:
        return ""
    anchors = {name: anchor for name, anchor in entries}
    if parts:
        blocks: list[str] = []
        used: set[str] = set()
        for part in parts:
            items_html: list[str] = []
            for name in part.get("entries", []):
                anchor = anchors.get(name)
                if not anchor:
                    continue
                used.add(name)
                items_html.append(
                    f'<li><a href="#{html.escape(anchor)}">{html.escape(name)}</a></li>'
                )
            if items_html:
                blocks.append(
                    f'<p class="toc-part">{html.escape(str(part.get("title", "")))}</p>'
                    f'<ol>{"".join(items_html)}</ol>'
                )
        rest = [name for name, _ in entries if name not in used and name != "Titel"]
        if rest:
            items_html = [
                f'<li><a href="#{html.escape(anchors[name])}">{html.escape(name)}</a></li>'
                for name in rest
            ]
            blocks.append(f'<ol>{"".join(items_html)}</ol>')
        if blocks:
            return f'<section class="toc"><h2>Inhaltsverzeichnis</h2>{"".join(blocks)}</section>'
    items = chr(10).join(
        f'<li><a href="#{html.escape(anchor)}">{html.escape(name)}</a></li>'
        for name, anchor in entries
    )
    return f'<section class="toc"><h2>Inhalt</h2><ol>{items}</ol></section>'


def cover_html(manifest: dict) -> str:
    title = html.escape(str(manifest.get("title", "Was du sagst, wenn dein Kind nicht mehr zur Schule geht")))
    subtitle = html.escape(str(manifest.get("subtitle", "")))
    author = html.escape(str(manifest.get("author", "")))
    edition = html.escape(str(manifest.get("edition", "")))
    return f"""
<section class="cover">
  <div class="cover-top">
    <div class="kicker">Ein Praxis-Ratgeber für Eltern</div>
    <div class="rule"></div>
    <h1>Was du sagst,<br>wenn dein Kind<br>nicht mehr zur<br>Schule geht</h1>
    <div class="subtitle">{subtitle}</div>
    <div class="author">Von {author}</div>
  </div>
  <div class="steps" aria-hidden="true"><span></span><span></span><span></span><span></span><span></span></div>
  <div class="footer">
    {edition + '<br>' if edition else ''}Kein Therapieersatz. Keine Diagnose. Keine Rechtsberatung.
  </div>
</section>
"""


def build_html(manifest: dict, body: str, toc: str, css: str) -> str:
    title = html.escape(str(manifest.get("title", "")))
    lang = html.escape(str(manifest.get("language", "de")))
    docs = "\n".join(
        f'<section class="doc{" landscape" if name == "15_anhang_a_schlafprotokoll.md" else ""}" '
        f'data-file="{html.escape(name)}">{fragment}</section>'
        for name, fragment in split_documents(body)
    )
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
{cover_html(manifest)}
{toc}
{docs}
</body>
</html>
"""


def find_browser() -> Path | None:
    for candidate in CHROME_CANDIDATES:
        if candidate and Path(candidate).exists():
            return Path(candidate)
    return None


def print_pdf(browser: Path, html_path: Path, pdf_path: Path) -> Path:
    # In eine temporäre Datei rendern; danach versuchen, das Ziel zu ersetzen.
    # Ist das Ziel z. B. in einem PDF-Viewer geöffnet, bleibt der neue Build
    # als "-new.pdf" liegen, statt den Build abzubrechen.
    tmp_path = pdf_path.with_name(pdf_path.stem + "-new" + pdf_path.suffix)
    if tmp_path.exists():
        tmp_path.unlink()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--allow-file-access-from-files",
        "--no-pdf-header-footer",
        "--export-tagged-pdf",
        f"--print-to-pdf={tmp_path}",
        html_path.as_uri(),
    ]
    try:
        subprocess.run(cmd, check=True, timeout=240)
    except subprocess.CalledProcessError:
        # Ältere Chrome-Versionen kennen --no-pdf-header-footer nicht.
        cmd = [c for c in cmd if c != "--no-pdf-header-footer"]
        subprocess.run(cmd, check=True, timeout=240)
    if not tmp_path.exists():
        raise SystemExit(f"PDF wurde nicht erzeugt: {tmp_path}")
    try:
        if pdf_path.exists():
            pdf_path.unlink()
        tmp_path.replace(pdf_path)
        return pdf_path
    except PermissionError:
        print(
            f"Warnung: {pdf_path} ist gesperrt (vermutlich im PDF-Viewer geöffnet). "
            f"Der neue Build liegt unter {tmp_path}.",
            file=sys.stderr,
        )
        return tmp_path


def word_count(files: list[str]) -> int:
    total = 0
    for name in files:
        text = (MANUSCRIPT / name).read_text(encoding="utf-8")
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        total += len(re.findall(r"\b\w+\b", text, flags=re.UNICODE))
    return total


def enhance_pdf(path: Path, manifest: dict, tokens: list[dict]) -> None:
    """Set PDF metadata, document language and chapter bookmarks."""
    # PyMuPDF reads headings more reliably than pypdf; pypdf keeps the tag tree.
    with pymupdf.open(str(path)) as doc:
        page_texts = [" ".join(page.get_text().split()) for page in doc]
    reader = PdfReader(str(path))

    bookmarks: list[tuple[str, int]] = [("Cover", 0)]
    names = [html.unescape(" ".join(str(t.get("name", "")).split())) for t in tokens if t.get("name")]

    def _norm(s: str) -> str:
        return "".join(s.split()).replace("-", "").replace("­", "").lower()

    def is_index_page(page_number: int) -> bool:
        """TOC/anleitung pages list several headings; chapter pages list one."""
        return sum(1 for name in names if name in page_texts[page_number]) >= 3

    def find_page(needle: str, start: int) -> int | None:
        """Kapitelüberschriften stehen am Seitenanfang. Erst dort suchen (sonst
        trifft ein Kapitelname, der im Fließtext erwähnt wird, die falsche Seite),
        erst danach als Rückfall im ganzen Seitentext suchen."""
        normalized = _norm(needle)
        for page_number in range(start, len(page_texts)):
            if is_index_page(page_number):
                continue
            if _norm(page_texts[page_number]).startswith(normalized):
                return page_number
        for page_number in range(start, len(page_texts)):
            if is_index_page(page_number):
                continue
            if needle in page_texts[page_number] or normalized in _norm(page_texts[page_number]):
                return page_number
        return None

    start = 0
    for index, token in enumerate(tokens):
        needle = html.unescape(" ".join(str(token.get("name", "")).split()))
        if not needle:
            continue
        page_number = find_page(needle, start)
        if page_number is not None:
            label = "Titel" if index == 0 else needle
            bookmarks.append((label, page_number))
            start = page_number

    writer = PdfWriter(clone_from=reader)
    writer.add_metadata(
        {
            "/Title": str(manifest.get("title", "")),
            "/Author": str(manifest.get("author", "")),
            "/Subject": str(
                manifest.get("subtitle", "Ein Ratgeber für Eltern")
            ),
            "/Keywords": "Schulverweigerung, Schulangst, Schulabsentismus, Eltern, Ratgeber, Vorlagen, Stufenplan",
            "/Creator": "Schul-System Build Pipeline",
            "/Producer": "Chrome Headless + pypdf",
            "/Language": "de-DE",
        }
    )
    writer._root_object[NameObject("/Lang")] = TextStringObject("de-DE")
    for label, page_number in bookmarks:
        writer.add_outline_item(label, page_number)

    tmp = path.with_name(path.stem + "-a11y" + path.suffix)
    with tmp.open("wb") as handle:
        writer.write(handle)
    tmp.replace(path)
    print(f"PDF-Accessibility: {len(bookmarks) - 1} Lesezeichen, Sprache de-DE")


def add_page_numbers(path: Path) -> None:
    """Dezente Seitenzahl unten mittig (ab Seite 2, ohne Cover)."""
    doc = pymupdf.open(str(path))
    for index, page in enumerate(doc):
        if index == 0:
            continue
        label = str(index + 1)
        width = pymupdf.get_text_length(label, fontname="helv", fontsize=8.5)
        rect = page.rect
        page.insert_text(
            (rect.width / 2 - width / 2, rect.height - 24),
            label,
            fontname="helv",
            fontsize=8.5,
            color=(0.42, 0.38, 0.44),
        )
    tmp = path.with_name(path.stem + "-num" + path.suffix)
    doc.save(str(tmp), garbage=3, deflate=True)
    doc.close()
    tmp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build für das Ebook „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“")
    parser.add_argument("--html-only", action="store_true", help="nur HTML erzeugen")
    parser.add_argument("--print", action="store_true", help="Print-Draft mit größeren Rändern")
    parser.add_argument("--out", type=Path, default=OUT_PDF, help="Zielpfad für PDF")
    args = parser.parse_args()

    manifest = load_manifest()
    files = list(manifest["files"])
    source = read_sources(files)
    body, tokens = convert(source)
    toc = build_toc(tokens, manifest.get("toc_parts"))
    css = STYLE.read_text(encoding="utf-8")
    out_html = OUT_HTML
    out_pdf = args.out
    if args.print:
        css += "\n" + PRINT_STYLE.read_text(encoding="utf-8")
        out_html = PRINT_HTML
        if out_pdf == OUT_PDF:
            out_pdf = PRINT_PDF
    html_text = build_html(manifest, body, toc, css)
    out_html.write_text(html_text, encoding="utf-8")

    print(f"HTML: {out_html}")
    print(f"Wörter: {word_count(files):,}".replace(",", "."))
    print(f"Dateien: {len(files)}")

    if args.html_only:
        return

    browser = find_browser()
    if not browser:
        print("Kein Chrome/Edge gefunden. HTML wurde erzeugt; PDF nicht gebaut.", file=sys.stderr)
        print("Setze CHROME_PATH oder installiere Chrome/Edge.", file=sys.stderr)
        return

    print(f"Browser: {browser}")
    out_pdf = print_pdf(browser, out_html, out_pdf)
    try:
        pages = len(PdfReader(str(out_pdf)).pages)
        print(f"PDF: {out_pdf} ({pages} Seiten)")
    except Exception as exc:  # pragma: no cover - nur Diagnose
        print(f"PDF: {out_pdf} (Seitenzahl nicht lesbar: {exc})")
    enhance_pdf(out_pdf, manifest, tokens)
    add_page_numbers(out_pdf)


if __name__ == "__main__":
    main()
