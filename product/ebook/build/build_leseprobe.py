#!/usr/bin/env python3
"""Build the free reading sample (Leseprobe) from the first manuscript files."""
from __future__ import annotations

import importlib.util
from pathlib import Path

BUILD = Path(__file__).resolve().parent
OUT_HTML = BUILD / "leseprobe.html"
OUT_PDF = BUILD / "leseprobe.pdf"

SAMPLE_FILES = [
    "00_titel.md",
    "04_warum_ich_dieses_buch_geschrieben_habe.md",
    "02_die_15_vorlagen_auf_einen_blick.md",
    "05_kapitel_01_der_falsche_kampf.md",
    "22_impressum.md",
]


def load_builder():
    spec = importlib.util.spec_from_file_location("ebook_build", BUILD / "build.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def main() -> None:
    b = load_builder()
    manifest = b.load_manifest()
    missing = [name for name in SAMPLE_FILES if not (b.MANUSCRIPT / name).exists()]
    if missing:
        raise SystemExit(f"Fehlende Dateien: {missing}")
    source = b.read_sources(SAMPLE_FILES)
    body, tokens = b.convert(source)
    toc = b.build_toc(tokens, manifest.get("toc_parts"))
    css = b.STYLE.read_text(encoding="utf-8")
    html_text = b.build_html(manifest, body, toc, css)
    OUT_HTML.write_text(html_text, encoding="utf-8")
    print(f"HTML: {OUT_HTML}")
    browser = b.find_browser()
    if not browser:
        print("Kein Chrome/Edge gefunden.")
        return
    b.print_pdf(browser, OUT_HTML, OUT_PDF)
    from pypdf import PdfReader

    print(f"PDF: {OUT_PDF} ({len(PdfReader(str(OUT_PDF)).pages)} Seiten)")
    b.enhance_pdf(OUT_PDF, manifest, tokens)
    b.add_page_numbers(OUT_PDF)


if __name__ == "__main__":
    main()
