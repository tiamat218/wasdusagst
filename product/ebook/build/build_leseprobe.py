#!/usr/bin/env python3
"""Baut die kostenlose Leseprobe (Verkaufs-Muster) aus dem Manuskript.

Aufbau: Cover · Inhalt · Bevor du anfängst + Sicherheit zuerst · Notfallsatz ·
Geschichte · Kapitel 1 · 15 Vorlagen auf einen Blick · drei Vorlagen ungekürzt ·
„Das ganze Buch“ mit Link zur Landingpage · leere Seite · Impressum (KI-Hinweis).

Preis, Garantie und URL kommen aus landingpage/site.config.json.
"""
from __future__ import annotations

import html
import importlib.util
import json
import re
from pathlib import Path

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parents[2]
OUT_HTML = BUILD / "leseprobe.html"
OUT_PDF = BUILD / "leseprobe.pdf"
SITE_CONFIG = ROOT / "landingpage" / "site.config.json"

# Zwei Vorlagen, passend zu den Funnel-Kategorien: Morgen · Schule.
SAMPLE_TEMPLATES = (2, 11)

# (Teil, Kapitel, Worum es geht, in der Leseprobe?)
BOOK_OVERVIEW = [
    ("I — Verstehen", "1  Der falsche Kampf", "Warum „Sie müssen konsequenter sein“ dein Kind nicht zurückbringt", True),
    ("", "2  Drei Gesichter", "Was hinter „Ich gehe nicht“ steckt — und der 7-Tage-Beobachtungsbogen", False),
    ("", "3  Die No-Go-Liste", "Zehn Sätze, die fast alle Eltern sagen, und was dein Kind darin hört", False),
    ("II — Worte finden", "4  Das sichere Gegenüber", "Gespräche, die nicht eskalieren", False),
    ("", "5  Die 15 Vorlagen", "Wort für Wort für dein Kind, die Schule und das Amt", False),
    ("", "6  Die Schule ins Boot holen", "Vorbereitung, Gespräch und Protokoll", False),
    ("III — Stufen gehen", "7  Wenn das Amt schreibt", "Schulbriefe, Bußgeld, Jugendamt — ohne Panik", False),
    ("", "8  Der Stufenplan", "Fünf Stufen zurück in den Schulalltag, mit Rückfallplan", False),
    ("", "9  Die unsichtbare Last", "Scham, Wut, Trauer und die Blicke der anderen", False),
    ("", "10  Dein Anker", "Wenn du selbst nicht mehr kannst", False),
    ("IV — Dein Weg", "11  Die schwierigen Fragen", "Fünfzehn ehrliche Antworten für die Nächte", False),
    ("", "12  Die nächsten 7 Tage", "Ein kleiner Schritt pro Tag, mit Tracker", False),
]

LESEPROBE_CSS = """
.cover .kicker { color: #f6d3a4; }
.inline-cta { margin: 7mm 0 0 0; padding: 4mm 5mm; background: var(--accent-soft); border-radius: 1.5mm;
  font-family: "Inter", "Segoe UI", Arial, sans-serif; font-size: 9.5pt; line-height: 1.5; color: var(--ink); }
.inline-cta a { font-weight: 700; }
.book-overview td:first-child { white-space: nowrap; font-weight: 600; color: var(--accent); width: 24%; }
.cta { margin: 9mm 0 0 0; padding: 9mm 9mm 8mm 9mm; background: #241a2b; color: #fbf6ee; border-radius: 3mm;
  break-inside: avoid; }
.cta p { margin: 0 0 3mm 0; color: #ecdccb; font-family: "Inter", "Segoe UI", Arial, sans-serif; font-size: 10pt; }
.cta .cta-kicker { font-size: 8.5pt; font-weight: 700; letter-spacing: 0.2em; text-transform: uppercase; color: #f0c48f; }
.cta .cta-title { font-family: "Fraunces", Georgia, serif; font-weight: 600; font-size: 19pt; line-height: 1.15;
  color: #fbf6ee; margin: 1mm 0 4mm 0; }
.cta .cta-link { margin: 5mm 0 0 0; }
.cta .cta-link a { color: #f6d3a4; font-size: 17pt; font-weight: 700; letter-spacing: 0.01em; }
.blank-page { min-height: 240mm; }
section[data-file="lp_05_weiterlesen.md"] { padding-top: 38mm; }
section[data-file="lp_05_weiterlesen.md"] blockquote { margin-top: 12mm; font-size: 12pt; text-align: center; }
"""


def load_builder():
    spec = importlib.util.spec_from_file_location("ebook_build", BUILD / "build.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S).strip() + "\n"


def section(text: str, start: str, end: str | None) -> str:
    """Abschnitt von der Überschrift `start` bis (ohne) `end` aus einem Manuskript."""
    i = text.index(start)
    j = text.index(end, i) if end else len(text)
    return text[i:j].rstrip() + "\n"


def template_block(text: str, number: int) -> str:
    m = re.search(
        rf"(### Vorlage {number} — .*?)(?=\n---\n|\n### Vorlage \d+ —|\n## )", text, flags=re.S
    )
    if not m:
        raise SystemExit(f"Vorlage {number} nicht im Manuskript gefunden.")
    return m.group(1).replace("### Vorlage", "## Vorlage", 1).rstrip() + "\n"


def site_facts() -> tuple[str, str, str]:
    cfg = json.loads(SITE_CONFIG.read_text(encoding="utf-8"))
    price = cfg["price_eur"]
    base = str(cfg["canonical_base"]).rstrip("/")
    return f"{price} €", str(cfg["guarantee_days"]), base


def build_sources(b) -> str:
    ms = b.MANUSCRIPT
    read = lambda name: strip_comments((ms / name).read_text(encoding="utf-8"))
    price, guarantee, base = site_facts()
    host = base.replace("https://", "").replace("http://", "")

    titel = read("00_titel.md")
    front = section(titel, "## Bevor du anfängst", "## Was dieses Buch ist")
    front = front.replace("## Bevor du anfängst", "# Bevor du anfängst", 1)
    safety = section(titel, "## Sicherheit zuerst", "## Über die Evidenz")
    front_doc = front.rstrip() + "\n\n---\n\n" + safety

    vorlagen_text = read("09_kapitel_05_die_15_vorlagen.md")
    samples = "\n".join(template_block(vorlagen_text, n) + "\n---\n" for n in SAMPLE_TEMPLATES)
    samples_doc = (
        "# Zwei Vorlagen zum Ausprobieren\n\n"
        "*Aus Kapitel 5: Die 15 Vorlagen*\n\n"
        "Kapitel 5 ist das Herzstück dieses Buches. Jede der fünfzehn Vorlagen hat denselben Aufbau: "
        "wann du sie brauchst, was du damit erreichen willst, der Wortlaut, warum diese Worte wirken "
        "und was du besser nicht sagst. Hier stehen zwei davon ungekürzt: eine für den Morgen "
        "und eine für das Gespräch mit der Schule. "
        "Du kannst sie heute noch ausprobieren.\n\n"
        + samples
        + '\n<p class="inline-cta">Die übrigen dreizehn Vorlagen stehen im Buch — für die Wut, das Schweigen, '
        "die E-Mail an die Schule, den Brief vom Amt, das Gespräch mit dem Partner oder der Partnerin "
        "und die Fragen der Verwandten. "
        f'<br><a href="{base}/">{html.escape(host)}</a></p>\n'
    )

    rows = []
    for part, chapter, about, in_sample in BOOK_OVERVIEW:
        tag = " *(in dieser Leseprobe)*" if in_sample else ""
        rows.append(f"| {part} | {chapter}{tag} | {about} |")
    overview_doc = (
        "# Das ganze Buch\n\n"
        "Du hast jetzt die Geschichte hinter diesem Buch, das erste Kapitel und zwei von fünfzehn "
        "Vorlagen gelesen. So geht es weiter:\n\n"
        "| Teil | Kapitel | Worum es geht |\n|---|---|---|\n" + "\n".join(rows) + "\n\n"
        "Dazu kommen **Hilfe & Notfall** mit den Nummern für Deutschland, Österreich und die Schweiz, "
        "**Woher das kommt** (was die Forschung weiß und was nicht, mit Quellen) und der Situations-Finder, "
        "der dich an einem schlechten Tag gleich zur richtigen Seite bringt. Verweise auf Kapitel oder "
        "Abschnitte, die du hier nicht findest, beziehen sich auf das ganze Buch.\n"
    )
    closing_doc = (
        "# Wenn du weiterlesen möchtest\n\n"
        "Du hast gesehen, wie dieses Buch spricht: ruhig, ohne Vorwurf, Wort für Wort. "
        "Alles andere — die dreizehn weiteren Vorlagen, der Stufenplan, die Hilfe für die Briefe von Schule "
        "und Amt und die Seiten für dich selbst — findest du im ganzen Buch.\n\n"
        '<div class="cta">\n'
        '<p class="cta-kicker">Das ganze Buch</p>\n'
        '<p class="cta-title">Was du sagst, wenn dein Kind nicht mehr zur Schule geht</p>\n'
        "<p>PDF und EPUB, dazu die 15 Vorlagen zum Ausdrucken, die Notfallkarte und der 7-Tage-Start. "
        f"Sofort per E-Mail · {price} · {guarantee} Tage Geld-zurück.</p>\n"
        f'<p class="cta-link"><a href="{base}/">{html.escape(host)}</a></p>\n'
        "</div>\n\n"
        "> **Sag nicht alles. Sag einen Satz — und bleib.**\n"
    )

    docs = [
        ("lp_01_bevor_du_anfaengst.md", front_doc),
        ("03_wenn_du_heute_nur_einen_satz_brauchst.md", read("03_wenn_du_heute_nur_einen_satz_brauchst.md")),
        (
            "04_warum_ich_dieses_buch_geschrieben_habe.md",
            # In der Leseprobe ohne den Kurzhinweis unter der Überschrift; der Hinweis steht im Impressum.
            read("04_warum_ich_dieses_buch_geschrieben_habe.md").replace(
                "*Diese Geschichte ist verdichtet und typisiert.*\n\n", "", 1
            ),
        ),
        ("05_kapitel_01_der_falsche_kampf.md", read("05_kapitel_01_der_falsche_kampf.md")),
        ("02_die_15_vorlagen_auf_einen_blick.md", read("02_die_15_vorlagen_auf_einen_blick.md")),
        ("lp_02_drei_vorlagen.md", samples_doc),
        ("lp_03_das_ganze_buch.md", overview_doc),
        ("lp_05_weiterlesen.md", closing_doc),
        ("lp_04_leere_seite.md", '<div class="blank-page">&nbsp;</div>\n'),
        ("22_impressum.md", read("22_impressum.md")),
    ]
    return "".join(f"\n\n<!-- FILE: {name} -->\n\n{text}\n" for name, text in docs)


def build_toc(tokens: list[dict]) -> str:
    items = "".join(
        f'<li><a href="#{html.escape(t["id"])}">{html.escape(html.unescape(t["name"]))}</a></li>'
        for t in tokens
        if t.get("level") == 1
    )
    return f'<section class="toc"><h2>Inhalt</h2><ol>{items}</ol></section>'


def add_page_numbers(b, path: Path) -> None:
    """Seitenzahl unten mittig ab Seite 2; die leere Seite bleibt ohne Zahl."""
    doc = b.pymupdf.open(str(path))
    for index, page in enumerate(doc):
        if index == 0 or not page.get_text().strip():
            continue
        label = str(index + 1)
        width = b.pymupdf.get_text_length(label, fontname="helv", fontsize=8.5)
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
    b = load_builder()
    manifest = b.load_manifest()

    original_cover = b.cover_html
    b.cover_html = lambda m: original_cover(m).replace(
        "Ein Praxis-Ratgeber für Eltern", "Leseprobe · Ein Praxis-Ratgeber für Eltern", 1
    )

    source = build_sources(b)
    body, tokens = b.convert(source)
    toc = build_toc(tokens)
    css = b.STYLE.read_text(encoding="utf-8") + "\n" + LESEPROBE_CSS
    OUT_HTML.write_text(b.build_html(manifest, body, toc, css), encoding="utf-8")
    print(f"HTML: {OUT_HTML}")

    browser = b.find_browser()
    if not browser:
        print("Kein Chrome/Edge gefunden.")
        return
    b.print_pdf(browser, OUT_HTML, OUT_PDF)
    from pypdf import PdfReader

    print(f"PDF: {OUT_PDF} ({len(PdfReader(str(OUT_PDF)).pages)} Seiten)")
    b.enhance_pdf(OUT_PDF, manifest, tokens)
    add_page_numbers(b, OUT_PDF)


if __name__ == "__main__":
    main()
