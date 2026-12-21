#!/usr/bin/env python3
"""Builds the printable bonus PDFs:

    dist/Was-du-sagst-15-Vorlagen.pdf     (16 S.: Übersicht + 15 Vorlagen, je 1 Seite)
    dist/Was-du-sagst-Notfallkarte.pdf    (1 S.)
    dist/Was-du-sagst-7-Tage-Start.pdf    (2 S.: 7 Tage + Tracker)
"""
from __future__ import annotations

import html
import re
import subprocess
import sys
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

ROOT = Path(__file__).resolve().parents[2]
BUILD = Path(__file__).resolve().parent / "build"
BUILD.mkdir(parents=True, exist_ok=True)
DIST = ROOT / "dist"
DIST.mkdir(parents=True, exist_ok=True)
MANUSCRIPT = ROOT / "product" / "ebook" / "manuscript"
FONTS = ROOT / "product" / "ebook" / "build" / "fonts"

CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
TITLE = "Was du sagst, wenn dein Kind nicht mehr zur Schule geht"
AUTHOR = "Katrin Kaiser"


def font_faces() -> str:
    return f"""
@font-face {{ font-family: "Inter"; src: url("{(FONTS / 'Inter-Regular.ttf').as_uri()}") format("truetype"); font-weight: 400; }}
@font-face {{ font-family: "Inter"; src: url("{(FONTS / 'Inter-Medium.ttf').as_uri()}") format("truetype"); font-weight: 500; }}
@font-face {{ font-family: "Inter"; src: url("{(FONTS / 'Inter-SemiBold.ttf').as_uri()}") format("truetype"); font-weight: 600; }}
@font-face {{ font-family: "Fraunces"; src: url("{(FONTS / 'Fraunces-Medium.ttf').as_uri()}") format("truetype"); font-weight: 500; }}
@font-face {{ font-family: "Fraunces"; src: url("{(FONTS / 'Fraunces-SemiBold.ttf').as_uri()}") format("truetype"); font-weight: 600; }}
@font-face {{ font-family: "Fraunces"; src: url("{(FONTS / 'Fraunces-Bold.ttf').as_uri()}") format("truetype"); font-weight: 700; }}
@font-face {{ font-family: "Fraunces"; src: url("{(FONTS / 'Fraunces-MediumItalic.ttf').as_uri()}") format("truetype"); font-weight: 500; font-style: italic; }}
"""


BASE_CSS = font_faces() + """
* { box-sizing: border-box; }
@page { size: A4; margin: 16mm 16mm 15mm 16mm; }
html, body { margin: 0; padding: 0; }
body { font-family: "Source Serif 4", Georgia, serif; color: #2a2030; font-size: 11pt; line-height: 1.5; }
h1, h2, h3 { font-family: "Fraunces", Georgia, serif; font-weight: 600; color: #1c1422; margin: 0; line-height: 1.18; }
.kicker { font-family: "Inter", sans-serif; font-weight: 600; font-size: 8.5pt; letter-spacing: .2em; text-transform: uppercase; color: #a8491f; }
.footer { font-family: "Inter", sans-serif; font-size: 7.5pt; color: #6b6070; border-top: .5pt solid #e0d2bd; padding-top: 3mm; margin-top: 6mm; }
.page { break-after: page; }
.page:last-child { break-after: auto; }
"""


def bold_to_strong(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)


def escape_keep_bold(text: str) -> str:
    """Escape HTML, then re-apply **bold** markdown."""
    out = html.escape(text, quote=False)
    return bold_to_strong(out)


def parse_templates() -> list[dict]:
    text = (MANUSCRIPT / "09_kapitel_05_die_15_vorlagen.md").read_text(encoding="utf-8")
    parts = re.split(r"^### (Vorlage \d+ — .+)$", text, flags=re.M)
    templates = []
    for i in range(1, len(parts), 2):
        title = parts[i].strip()
        body = parts[i + 1]
        body = body.split("\n---")[0]
        lines = body.strip("\n").splitlines()

        def para_after(marker: str) -> str:
            """Text after a marker line up to the next blank line."""
            out, active = [], False
            for line in lines:
                if line.strip() == marker:
                    active = True
                    continue
                if active:
                    if not line.strip():
                        break
                    out.append(line.strip())
            return " ".join(out)

        situation = ""
        for line in lines:
            s = line.strip()
            if s.startswith("*") and s.endswith("*") and not s.startswith("**"):
                situation = s.strip("*").strip()
                break

        ziel = para_after("**Ziel:**")
        ziel = ziel.replace("**Ziel:**", "").strip()
        if not ziel:
            # Fallback: inline marker in same line
            for line in lines:
                if line.strip().startswith("**Ziel:**"):
                    ziel = line.replace("**Ziel:**", "").strip()
                    break

        # Wortlaut: blockquote lines between "**Der Wortlaut**" and "**Warum diese Worte wirken**"
        quote_paras: list[str] = []
        in_wortlaut = False
        current: list[str] = []
        for line in lines:
            s = line.strip()
            if s == "**Der Wortlaut**":
                in_wortlaut = True
                continue
            if s == "**Warum diese Worte wirken**":
                if current:
                    quote_paras.append("\n".join(current))
                break
            if not in_wortlaut:
                continue
            if s == ">":
                if current:
                    quote_paras.append("\n".join(current))
                    current = []
            elif s.startswith(">"):
                current.append(s[1:].strip())
        quote_paras = [p for p in quote_paras if p.strip()]
        if quote_paras and quote_paras[0].strip().startswith("**Vorlage"):
            quote_paras = quote_paras[1:]

        # Was du nicht sagst
        nicht: list[str] = []
        in_nicht = False
        for line in lines:
            s = line.strip()
            if s in ("**Was du nicht sagst**", "**Was du nicht schreibst**"):
                in_nicht = True
                continue
            if in_nicht and s.startswith("- "):
                nicht.append(s[2:].strip())

        m = re.match(r"Vorlage (\d+) — (.+)$", title)
        templates.append(
            {
                "num": int(m.group(1)) if m else len(templates) + 1,
                "title": m.group(2) if m else title,
                "situation": situation,
                "ziel": ziel,
                "quote": quote_paras,
                "nicht": nicht,
            }
        )
    return templates


def html_to_pdf(html_path: Path, pdf_path: Path, title: str) -> None:
    tmp = pdf_path.with_name(pdf_path.stem + "-new.pdf")
    if tmp.exists():
        tmp.unlink()
    cmd = [
        str(CHROME),
        "--headless=new",
        "--disable-gpu",
        "--allow-file-access-from-files",
        "--no-pdf-header-footer",
        "--export-tagged-pdf",
        f"--print-to-pdf={tmp}",
        html_path.as_uri(),
    ]
    subprocess.run(cmd, check=True, timeout=240, capture_output=True)
    reader = PdfReader(str(tmp))
    writer = PdfWriter(clone_from=reader)
    writer.add_metadata(
        {"/Title": title, "/Author": AUTHOR, "/Subject": "Was du sagst, wenn dein Kind nicht mehr zur Schule geht", "/Language": "de-DE"}
    )
    writer._root_object[NameObject("/Lang")] = TextStringObject("de-DE")
    with pdf_path.open("wb") as handle:
        writer.write(handle)
    tmp.unlink()
    print(f"{pdf_path.name}: {len(reader.pages)} Seiten")


def build_vorlagen(templates: list[dict]) -> None:
    rows = "".join(
        f"<tr><td class='n'>{t['num']}</td><td><strong>{html.escape(t['title'])}</strong></td></tr>"
        for t in templates
    )
    pages = [
        f"""
<section class="page cover-intro">
  <div class="kicker">Die 15 Vorlagen zum Ausdrucken</div>
  <h1>Was du sagst,<br>wenn dein Kind<br>nicht mehr zur Schule geht</h1>
  <p class="lead">Fünfzehn Wort-für-Wort-Vorlagen für dein Kind, die Schule und das Amt — zum Ausdrucken, Mitnehmen und Nachschlagen.</p>
  <table class="overview">
    <thead><tr><th>Nr.</th><th>Vorlage</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <p class="hint"><strong>So benutzt du die Karten:</strong> Setz deine Worte in die eckigen Klammern ein. Ändere den Ton, bis er sich nach dir anhört. Und: Du musst nicht jede Vorlage benutzen. Eine, die zu dir passt, ist mehr wert als fünf, die du nur halb meinst.</p>
  <div class="footer">{html.escape(TITLE)} · Katrin Kaiser · Die 15 Vorlagen zum Ausdrucken · Kein Therapieersatz. Keine Diagnose. Keine Rechtsberatung.</div>
</section>"""
    ]
    for t in templates:
        quote_html = "".join(
            f"<p>{escape_keep_bold(p).replace(chr(10), '<br>')}</p>" for p in t["quote"]
        )
        nicht_html = "".join(f"<li>{escape_keep_bold(x)}</li>" for x in t["nicht"])
        pages.append(
            f"""
<section class="page sheet">
  <div class="kicker">Vorlage {t['num']} von 15</div>
  <h1>{html.escape(t['title'])}</h1>
  <p class="sit">{html.escape(t['situation'])}</p>
  <p class="ziel"><span>Ziel</span> {escape_keep_bold(t['ziel'])}</p>
  <div class="wortlaut">{quote_html}</div>
  <div class="nicht"><h3>Was du nicht sagst</h3><ul>{nicht_html}</ul></div>
  <div class="notes"><span>Notizen</span></div>
  <div class="footer">{html.escape(TITLE)} · Katrin Kaiser · Vorlage {t['num']} von 15 · Die 15 Vorlagen zum Ausdrucken</div>
</section>"""
        )
    css = BASE_CSS + """
.cover-intro h1 { font-size: 30pt; margin: 7mm 0 5mm 0; }
.cover-intro .lead { font-family: "Fraunces", Georgia, serif; font-style: italic; font-size: 14pt; color: #3a2c40; margin: 0 0 7mm 0; }
table.overview { width: 100%; border-collapse: collapse; font-family: "Inter", sans-serif; font-size: 9.5pt; }
table.overview th { text-align: left; border-bottom: 1.2pt solid #a8491f; padding: 1.6mm 2mm; color: #1c1422; }
table.overview td { border-bottom: .4pt solid #e0d2bd; padding: 1.5mm 2mm; vertical-align: top; }
table.overview td.n { width: 10mm; font-weight: 700; color: #a8491f; }
.sit { color: #6b6070; font-style: italic; }
.overview .sit { font-size: 8.5pt; }
.hint { font-size: 9.5pt; margin-top: 5mm; color: #3a2c40; }
.sheet h1 { font-size: 25pt; margin: 2mm 0 1mm 0; }
.sheet .sit { font-family: "Fraunces", Georgia, serif; font-style: italic; font-size: 12pt; margin: 0 0 5mm 0; color: #a8491f; }
.sheet .ziel { font-size: 10.5pt; margin: 0 0 5mm 0; }
.sheet .ziel span { font-family: "Inter", sans-serif; font-size: 8pt; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #a8491f; margin-right: 1.5mm; }
.wortlaut { background: #fdf8ef; border: .6pt solid #e2c9a5; border-left: 2.4mm solid #e08a4a; border-radius: 2mm; padding: 5mm 6mm; font-size: 13pt; line-height: 1.52; }
.wortlaut p { margin: 0 0 2.5mm 0; }
.wortlaut p:last-child { margin-bottom: 0; }
.nicht { margin-top: 6mm; }
.nicht h3 { font-size: 12pt; margin-bottom: 1.5mm; }
.nicht ul { margin: 0; padding-left: 5.5mm; }
.nicht li { margin-bottom: 1.2mm; }
.notes { margin-top: 5mm; height: 30mm; background-image: repeating-linear-gradient(to bottom, transparent 0, transparent 7.2mm, #e0d2bd 7.2mm, #e0d2bd 7.5mm); }
.notes span { font-family: "Inter", sans-serif; font-size: 7.5pt; letter-spacing: .12em; text-transform: uppercase; color: #6b6070; }
"""
    html_path = BUILD / "vorlagen-print.html"
    html_path.write_text(
        f"<!doctype html><html lang='de'><head><meta charset='utf-8'><title>Die 15 Vorlagen zum Ausdrucken</title>"
        f"<style>{css}</style></head><body>{''.join(pages)}</body></html>",
        encoding="utf-8",
    )
    html_to_pdf(html_path, DIST / "Was-du-sagst-15-Vorlagen.pdf", "Die 15 Vorlagen zum Ausdrucken — Was du sagst, wenn dein Kind nicht mehr zur Schule geht")


def build_notfallkarte() -> None:
    css = BASE_CSS + """
body { font-size: 10.1pt; line-height: 1.44; }
h1 { font-size: 27pt; margin: 0 0 1mm 0; }
.sub { font-family: "Fraunces", Georgia, serif; font-style: italic; font-size: 11.5pt; color: #3a2c40; margin: 0 0 4mm 0; }
.row { display: flex; gap: 5mm; }
.col { flex: 1; }
.box { background: #fdf8ef; border: .6pt solid #e2c9a5; border-radius: 2mm; padding: 3.4mm 4.2mm; margin-bottom: 3.2mm; }
.box h2 { font-size: 12pt; margin-bottom: 1.4mm; color: #a8491f; }
.big { font-family: "Fraunces", Georgia, serif; font-size: 19pt; font-weight: 600; color: #1c1422; }
.numline { display: flex; justify-content: space-between; align-items: baseline; border-bottom: .4pt solid #e0d2bd; padding: 1.15mm 0; }
.numline .label { font-family: "Inter", sans-serif; font-size: 8.4pt; }
.numline .who { font-family: "Inter", sans-serif; font-size: 7.4pt; color: #6b6070; }
ul { margin: 0; padding-left: 4.5mm; }
li { margin-bottom: 0.6mm; }
.flag { color: #8a2f2f; font-weight: 700; }
.small { font-size: 7.8pt; color: #6b6070; }
.emergency { background: #241a2b; color: #fbf6ee; border-radius: 2mm; padding: 3.2mm 4.5mm; margin-bottom: 3mm; }
.emergency h2 { color: #f0c48f; font-size: 11.5pt; margin-bottom: 1mm; }
.emergency .big { color: #fbf6ee; }
.emergency .numline { border-color: rgba(251,246,238,.25); }
.emergency .who, .emergency .label { color: #e6d7e2; }
"""
    body = """
<section>
  <div class="kicker">Notfallkarte · Zum Aufhängen oder in die Schublade</div>
  <h1>Wenn es ernst wird</h1>
  <p class="sub">Diese Karte ist für den Moment, in dem du sie brauchst. Du musst sie nicht auswendig können.</p>

  <div class="emergency">
    <h2>Sofort anrufen</h2>
    <div class="numline"><span class="label">Lebensgefahr · akute Krise · Gewalt</span><span class="big">112</span></div>
    <div class="numline"><span class="label">Telefonseelsorge Deutschland · rund um die Uhr</span><span class="big" style="font-size:13.5pt;">0800 111 0 111 · 116 123</span></div>
    <div class="numline"><span class="label">Nummer gegen Kummer · Kinder- und Jugendtelefon (Mo–Sa 14–20)</span><span class="big" style="font-size:13.5pt;">116 111</span></div>
    <div class="numline"><span class="label">Elterntelefon · Nummer gegen Kummer</span><span class="big" style="font-size:13.5pt;">0800 111 0 550</span></div>
    <div class="numline"><span class="label">Ärztlicher Bereitschaftsdienst Deutschland</span><span class="big" style="font-size:13.5pt;">116117</span></div>
    <div class="numline"><span class="label">Österreich: Rat auf Draht · Telefonseelsorge</span><span class="big" style="font-size:13.5pt;">147 · 142</span></div>
    <div class="numline"><span class="label">Schweiz: Pro Juventute · Dargebotene Hand · Elternberatung</span><span class="big" style="font-size:13.5pt;">147 · 143 · 058 261 61 61</span></div>
    <div class="numline"><span class="label">Hilfetelefon Gewalt gegen Frauen · rund um die Uhr</span><span class="big" style="font-size:13.5pt;">116 016</span></div>
  </div>

  <div class="row">
    <div class="col">
      <div class="box">
        <h2>Nicht abwarten — sofort Hilfe holen</h2>
        <ul>
          <li><span class="flag">Suizidgedanken, Suizidplan, Selbstverletzung</span> — nicht allein lassen, 112, Telefonseelsorge, Rat auf Draht / Pro Juventute 147.</li>
          <li><span class="flag">Gewalt, Bedrohung, Waffen</span> — 110 / 112, Jugendamt, 116 016.</li>
          <li><span class="flag">Essstörung, Psychose, Drogen, starker Rückzug</span> — ärztliche Abklärung, 116117.</li>
          <li><span class="flag">Akute körperliche Gefahr</span> — Notarzt 112.</li>
          <li><span class="flag">Du selbst bist völlig erschöpft</span> — Elterntelefon 0800 111 0 550, Telefonseelsorge.</li>
        </ul>
      </div>
    </div>
    <div class="col">
      <div class="box">
        <h2>Wann die Selbsthilfe endet</h2>
        <p style="margin:0 0 1.5mm 0;"><strong>Sofort</strong> bei akuten Warnzeichen.</p>
        <p style="margin:0 0 1.5mm 0;"><strong>Zeitnah eine Fachperson hinzuziehen</strong>, wenn:</p>
        <ul>
          <li>mehr als 40 Fehltage im Schulhalbjahr,</li>
          <li>mehr als 10 % der Schulzeit,</li>
          <li>Verdacht auf eine psychische Erkrankung,</li>
          <li>Mobbing oder Gewalt nicht aufhört,</li>
          <li>nach 2–4 Wochen keine Entlastung,</li>
          <li>du selbst nicht mehr kannst.</li>
        </ul>
        <p class="small" style="margin-top:2mm;">Erziehungsberatung (bke.de) · Schulpsychologie (schulpsychologie.de) · Jugendamt</p>
      </div>
    </div>
  </div>

  <div class="box">
    <h2>Wenn du Angst hast, dass dein Kind sich etwas antut: vier Schritte</h2>
    <ol style="margin:0;padding-left:5mm;">
      <li><strong>Frag direkt:</strong> „Hast du Gedanken, dir das Leben zu nehmen?“ Die Frage bringt niemanden auf die Idee.</li>
      <li><strong>Lass dein Kind nicht allein.</strong></li>
      <li><strong>Ruf an:</strong> 112 · Telefonseelsorge 0800 111 0 111 · Nummer gegen Kummer 116 111.</li>
      <li><strong>Sichere gefährliche Dinge</strong> (Medikamente, scharfe Gegenstände, Waffen) und bleib mit Kinderarzt oder Klinik in Kontakt.</li>
    </ol>
  </div>

  <p class="small"><strong>Wichtig:</strong> Die 147 bedeutet in Österreich <em>Rat auf Draht</em>, in der Schweiz <em>Pro Juventute</em> — immer mit Land nennen. Stand: Dezember 2026. · Aus: „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“ · Kein Therapieersatz. Keine Diagnose. Keine Rechtsberatung.</p>
</section>"""
    html_path = BUILD / "notfallkarte.html"
    html_path.write_text(
        f"<!doctype html><html lang='de'><head><meta charset='utf-8'><title>Notfallkarte</title><style>{css}</style></head><body>{body}</body></html>",
        encoding="utf-8",
    )
    html_to_pdf(html_path, DIST / "Was-du-sagst-Notfallkarte.pdf", "Notfallkarte — Was du sagst, wenn dein Kind nicht mehr zur Schule geht")


def build_7_tage() -> None:
    css = BASE_CSS + """
h1 { font-size: 24pt; margin: 0 0 1mm 0; }
.sub { font-family: "Fraunces", Georgia, serif; font-style: italic; font-size: 11.5pt; color: #3a2c40; margin: 0 0 3.5mm 0; }
.day { display: flex; gap: 4.5mm; border-bottom: .5pt solid #e0d2bd; padding: 2.2mm 0; }
.day .num { font-family: "Fraunces", Georgia, serif; font-size: 19pt; font-weight: 600; color: #a8491f; width: 12mm; flex: none; line-height: 1; }
.day .body h2 { font-size: 12pt; margin: 0 0 0.5mm 0; }
.day .body p { margin: 0; font-size: 9.7pt; line-height: 1.42; }
.day .body .tool { font-family: "Inter", sans-serif; font-size: 7.8pt; color: #6b6070; margin-top: 0.7mm; }
.check { width: 5mm; height: 5mm; border: .7pt solid #a8491f; border-radius: 1mm; flex: none; margin-top: 1mm; }
table.tracker { width: 100%; border-collapse: collapse; margin-top: 5mm; font-size: 10pt; }
table.tracker th { font-family: "Inter", sans-serif; font-size: 8.3pt; text-align: left; background: #f1e3d3; padding: 2mm; border-bottom: .8pt solid #c9a988; }
table.tracker td { border-bottom: .5pt solid #e0d2bd; padding: 4.2mm 2mm; vertical-align: top; }
table.tracker td.day-col { width: 18mm; font-weight: 700; color: #a8491f; }
table.tracker td.done { width: 14mm; }
table.tracker td.notes { color: #b9adbb; font-size: 8pt; }
.satz { margin-top: 6mm; font-family: "Fraunces", Georgia, serif; font-size: 16pt; font-style: italic; color: #1c1422; }
"""
    days = [
        ("1", "Innehalten", "Heute tust du nichts. Wirklich nichts. Du beobachtest nur. Schreib am Abend drei Zeilen auf: Was war heute Morgen? Was habe ich gesagt? Was hat mein Kind gesagt?", "Werkzeug: drei Zeilen auf Papier"),
        ("2", "Ein Satz", "Lies Vorlage 1 (Der Morgen ohne Ultimatum). Such dir einen Satz heraus — nur einen. Sag ihn morgen früh. Ruhig, einmal.", "Werkzeug: Vorlage 1, Kapitel 5"),
        ("3", "Eine No-Go streichen", "Such dir aus der No-Go-Liste einen Satz heraus, den du oft sagst. Schreib ihn auf einen Zettel und daneben, was du stattdessen sagen willst. Morgen früh: Wenn der Satz hochkommt, halte an und sag den anderen.", "Werkzeug: Kapitel 3, No-Go-Tabelle"),
        ("4", "Die Tür öffnen", "Such einen Moment, in dem ihr nebeneinander seid — im Auto, in der Küche, beim Abwasch. Sag den Satz aus Vorlage 6 und höre zu. Fünf Minuten reichen.", "Werkzeug: Vorlage 6, Kapitel 5"),
        ("5", "Die Schule", "Schreib die E-Mail an die Klassenleitung (Vorlage 10) — oder ruf an. Drei Fragen, ein Termin, 20 Minuten. Mehr nicht.", "Werkzeug: Vorlage 10, Kapitel 5 · Kapitel 6"),
        ("6", "Dein Anker", "Fünf Minuten nur für dich. Atme fünfmal: vier Sekunden ein, sechs Sekunden aus. Schreib deine zwei Wahrheiten auf. Und wenn du willst: Ruf eine Person an, die dir guttut.", "Werkzeug: Kapitel 10, Kapitel 9"),
        ("7", "Die erste Stufe", "Setz dich mit deinem Kind — oder mit der Schule — zusammen und plant die erste Stufe. Welche ist die kleinste Sprosse, die funktionieren könnte? Schreib sie auf: Was, wer, wann, wo.", "Werkzeug: Kapitel 8, Stufenplan"),
    ]
    day_html = "".join(
        f'<div class="day"><div class="check"></div><div class="num">{n}</div><div class="body">'
        f'<h2>Tag {n} — {html.escape(title)}</h2><p>{html.escape(text)}</p>'
        f'<p class="tool">{html.escape(tool)}</p></div></div>'
        for n, title, text, tool in days
    )
    rows = "".join(
        f'<tr><td class="day-col">Tag {n}</td><td>{html.escape(title)}</td><td class="done"></td><td class="notes">Was ich bemerkt habe …</td></tr>'
        for n, title, _t, _o in days
    )
    body = f"""
<section class="page">
  <div class="kicker">Der 7-Tage-Start</div>
  <h1>Sieben kleine Schritte</h1>
  <p class="sub">Ein Schritt pro Tag. Kein Programm. Wenn ein Tag ausfällt: Morgen weitermachen, nicht von vorn.</p>
  {day_html}
  <div class="footer">{html.escape(TITLE)} · Katrin Kaiser · Der 7-Tage-Start · Seite 1 von 2</div>
</section>
<section class="page">
  <div class="kicker">Der 7-Tage-Start</div>
  <h1>Dein Tracker</h1>
  <p class="sub">Kreuze an, was du geschafft hast. Und schreib auf, was du bemerkt hast.</p>
  <table class="tracker">
    <thead><tr><th>Tag</th><th>Schritt</th><th>✓</th><th>Notizen</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <p class="satz">„Heute reicht ein Schritt. Morgen auch.“</p>
  <p style="font-size:10pt;margin-top:3mm;">Ein Tag ausgelassen? Morgen weiter. Nach den sieben Tagen: weiter mit dem Stufenplan (Kapitel 8). Und wenn du nach sieben Tagen keinen Schritt geschafft hast: Das ist kein Versagen. Dann ist der nächste Schritt ein Mensch — Erziehungsberatung, Schulpsychologie, dein Arzt.</p>
  <div class="footer">{html.escape(TITLE)} · Katrin Kaiser · Der 7-Tage-Start · Seite 2 von 2 · Kein Therapieersatz. Keine Diagnose. Keine Rechtsberatung.</div>
</section>"""
    html_path = BUILD / "7-tage-start.html"
    html_path.write_text(
        f"<!doctype html><html lang='de'><head><meta charset='utf-8'><title>Der 7-Tage-Start</title><style>{css}</style></head><body>{body}</body></html>",
        encoding="utf-8",
    )
    html_to_pdf(html_path, DIST / "Was-du-sagst-7-Tage-Start.pdf", "Der 7-Tage-Start — Was du sagst, wenn dein Kind nicht mehr zur Schule geht")


def main() -> int:
    templates = parse_templates()
    print("Vorlagen geparst:", len(templates))
    if len(templates) != 15:
        print("WARNUNG: Es wurden nicht 15 Vorlagen geparst!", file=sys.stderr)
    for t in templates:
        print(f"  {t['num']:>2}: {t['title']} | quote paras: {len(t['quote'])} | nicht: {len(t['nicht'])}")
    build_vorlagen(templates)
    build_notfallkarte()
    build_7_tage()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
