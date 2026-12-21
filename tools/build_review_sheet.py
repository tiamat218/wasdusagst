#!/usr/bin/env python3
"""Build REVIEW.html — one clickable review sheet for the whole project.

Run:  python tools/build_review_sheet.py
"""
from __future__ import annotations

import html
import re
from pathlib import Path
from urllib.parse import quote

import markdown

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "REVIEW.html"
MANUSCRIPT = ROOT / "product" / "ebook" / "manuscript"
RESEARCH = ROOT / "research"


def md_to_html(text: str) -> str:
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    md = markdown.Markdown(extensions=["tables", "sane_lists", "fenced_code"])
    out = md.convert(text)
    out = out.replace("<h1>", "<h2>").replace("</h1>", "</h2>")
    return out


def link(rel: str) -> str:
    return quote(rel.replace("\\", "/"))


def size(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} B"


def main() -> None:
    readme = md_to_html((ROOT / "README.md").read_text(encoding="utf-8"))
    syn = md_to_html((RESEARCH / "08_synthesis" / "SYNTHESE.md").read_text(encoding="utf-8"))
    konzept = md_to_html((RESEARCH / "08_synthesis" / "KONZEPT.md").read_text(encoding="utf-8"))

    chapters_html = []
    for path in sorted(MANUSCRIPT.glob("*.md")):
        rel = path.relative_to(ROOT).as_posix()
        raw = path.read_text(encoding="utf-8")
        body = md_to_html(raw)
        words = len(re.findall(r"\b\w+\b", re.sub(r"<!--.*?-->", "", raw, flags=re.S)))
        chapters_html.append(
            f'<details class="chapter"><summary><span>{html.escape(path.name)}</span>'
            f'<em>{words} Wörter · Quelldatei öffnen ↗</em></summary>'
            f'<div class="md">{body}</div>'
            f'<p class="filelink"><a href="{link(rel)}" target="_blank">Datei öffnen: {html.escape(rel)}</a></p>'
            f"</details>"
        )

    groups: dict[str, list[Path]] = {}
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        if "__pycache__" in rel or rel == "REVIEW.html" or "/_raw/" in "/" + rel:
            continue
        top = rel.split("/")[0] if "/" in rel else "(Wurzel)"
        groups.setdefault(top, []).append(path)
    order = ["dist", "landingpage", "research", "README.md", "PROGRESS.md", "review", "product", "checkout", "api", "tools", "(Wurzel)"]
    groups_sorted = sorted(groups.items(), key=lambda kv: (order.index(kv[0]) if kv[0] in order else 99, kv[0]))

    files_html = []
    for top, paths in groups_sorted:
        rows = "".join(
            f'<tr><td><a href="{link(p.relative_to(ROOT).as_posix())}" target="_blank">'
            f'{html.escape(p.relative_to(ROOT).as_posix())}</a></td><td class="num">{size(p.stat().st_size)}</td></tr>'
            for p in paths
        )
        files_html.append(
            f'<details class="filegroup" open><summary><span>{html.escape(top)}</span>'
            f'<em>{len(paths)} Datei(en)</em></summary>'
            f'<table class="files"><tbody>{rows}</tbody></table></details>'
        )

    previews = sorted((ROOT / "review" / "preview").glob("*.png"))
    preview_html = "".join(
        f'<a class="thumb" href="{link(p.relative_to(ROOT).as_posix())}" target="_blank">'
        f'<img src="{link(p.relative_to(ROOT).as_posix())}" alt="{html.escape(p.stem)}" loading="lazy">'
        f'<span>{html.escape(p.stem)}</span></a>'
        for p in previews
    )

    page = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Review — Was du sagst, wenn dein Kind nicht mehr zur Schule geht</title>
<style>
  @font-face {{ font-family: "Inter"; src: url("landingpage/assets/fonts/Inter-Regular.woff2") format("woff2"); font-weight: 400; }}
  @font-face {{ font-family: "Inter"; src: url("landingpage/assets/fonts/Inter-SemiBold.woff2") format("woff2"); font-weight: 600; }}
  @font-face {{ font-family: "Inter"; src: url("landingpage/assets/fonts/Inter-Bold.woff2") format("woff2"); font-weight: 700; }}
  @font-face {{ font-family: "Fraunces"; src: url("landingpage/assets/fonts/Fraunces-Variable-Latin.woff2") format("woff2"); font-weight: 100 900; }}
  :root {{
    --ink: #241a2b; --muted: #6b6070; --paper: #fbf6ee; --white: #fffdf8;
    --plum: #241a2b; --plum-deep: #1b1321; --accent: #e08a4a; --accent-ink: #a8491f; --sand: #f4ebdc;
    --rule: #e2d5c2; --gold: #f0c48f;
    --serif: "Fraunces", Georgia, serif; --sans: "Inter", "Segoe UI", Arial, sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{ margin: 0; background: var(--paper); color: var(--ink); font-family: var(--sans); font-size: 16px; line-height: 1.6; }}
  a {{ color: var(--accent-ink); }}
  img {{ max-width: 100%; display: block; }}
  .wrap {{ max-width: 1180px; margin: 0 auto; padding: 0 28px; }}

  header.top {{ background: radial-gradient(900px 480px at 88% 110%, rgba(240,161,96,.4), transparent 62%), var(--plum); color: #fbf6ee; padding: 46px 0 40px 0; }}
  .kicker {{ font-family: var(--sans); font-size: 12px; font-weight: 700; letter-spacing: .18em; text-transform: uppercase; color: var(--gold); margin: 0 0 12px 0; }}
  header.top h1 {{ font-family: var(--serif); font-weight: 600; font-size: clamp(34px, 5vw, 56px); line-height: 1.05; margin: 0 0 12px 0; color: #fbf6ee; letter-spacing: -.01em; }}
  header.top .lead {{ font-size: 18px; color: #e4d6e0; margin: 0 0 24px 0; max-width: 760px; }}
  .quick {{ display: flex; flex-wrap: wrap; gap: 10px; }}
  .btn {{ display: inline-block; font-family: var(--sans); font-weight: 600; font-size: 14px; text-decoration: none;
          padding: 12px 18px; border-radius: 999px; border: 1.5px solid rgba(251,246,238,.4); color: #fbf6ee; transition: .12s; }}
  .btn:hover {{ background: rgba(251,246,238,.12); }}
  .btn--warm {{ background: var(--accent); border-color: var(--accent); color: var(--ink); }}
  .btn--warm:hover {{ background: #f0a160; }}
  main .btn {{ color: var(--ink); border-color: var(--ink); background: var(--white); }}
  main .btn:hover {{ background: var(--sand); }}
  main .btn--warm {{ color: var(--ink); border-color: var(--accent); background: var(--accent); }}

  nav.subnav {{ position: sticky; top: 0; z-index: 20; background: rgba(251,246,238,.95); border-bottom: 1px solid var(--rule); backdrop-filter: blur(8px); }}
  nav.subnav .wrap {{ display: flex; gap: 22px; min-height: 52px; align-items: center; font-family: var(--sans); font-size: 14px; overflow-x: auto; }}
  nav.subnav a {{ color: var(--ink); text-decoration: none; white-space: nowrap; }}
  nav.subnav a:hover {{ color: var(--accent-ink); }}

  section {{ padding: 54px 0 8px 0; }}
  section + section {{ border-top: 1px solid var(--rule); margin-top: 46px; }}
  .sec-kicker {{ font-family: var(--sans); font-weight: 700; font-size: 12px; letter-spacing: .16em; text-transform: uppercase; color: var(--accent-ink); margin: 0 0 8px 0; }}
  h2.sec {{ font-family: var(--serif); font-weight: 600; font-size: clamp(28px, 3.4vw, 40px); line-height: 1.15; margin: 0 0 10px 0; color: var(--ink); }}
  .sec-lead {{ color: var(--muted); max-width: 760px; margin: 0 0 24px 0; }}

  .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 14px; margin: 26px 0 0 0; }}
  .stat {{ background: rgba(251,246,238,.08); border: 1px solid rgba(251,246,238,.2); border-radius: 12px; padding: 18px 20px; }}
  .stat strong {{ display: block; font-family: var(--serif); font-size: 30px; line-height: 1; color: var(--gold); margin-bottom: 6px; }}
  .stat span {{ font-family: var(--sans); font-size: 13px; color: #d9cad8; }}

  .row {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin: 16px 0 20px 0; }}
  .viewer {{ width: 100%; height: 880px; border: 1px solid var(--rule); border-radius: 12px; background: #fff; }}
  .viewer--web {{ height: 760px; }}
  .hint {{ font-family: var(--sans); font-size: 13.5px; color: var(--muted); margin: 8px 0 0 0; }}

  .thumbs {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 14px; margin-top: 22px; }}
  .thumb {{ text-decoration: none; color: var(--ink); font-family: var(--sans); font-size: 12.5px; background: var(--white);
            border: 1px solid var(--rule); border-radius: 12px; padding: 10px; transition: .12s; }}
  .thumb:hover {{ transform: translateY(-2px); box-shadow: 0 10px 24px rgba(36,26,43,.12); }}
  .thumb img {{ border-radius: 6px; border: 1px solid var(--rule); margin-bottom: 8px; width: 100%; height: auto; }}

  .md {{ background: var(--white); border: 1px solid var(--rule); border-radius: 12px; padding: 10px 34px 26px 34px; font-family: var(--serif); }}
  .md h1, .md h2, .md h3 {{ font-family: var(--serif); color: var(--ink); line-height: 1.2; }}
  .md h2 {{ font-size: 26px; margin: 28px 0 10px 0; }}
  .md h3 {{ font-size: 20px; margin: 22px 0 6px 0; color: var(--accent-ink); }}
  .md h4 {{ font-family: var(--sans); color: var(--accent-ink); font-size: 12px; letter-spacing: .08em; text-transform: uppercase; margin: 18px 0 4px 0; }}
  .md p, .md li {{ font-size: 16.5px; }}
  .md table {{ width: 100%; border-collapse: collapse; font-family: var(--sans); font-size: 13.5px; margin: 14px 0 20px 0; }}
  .md th, .md td {{ border: 1px solid var(--rule); padding: 7px 10px; text-align: left; vertical-align: top; }}
  .md thead {{ background: var(--sand); }}
  .md blockquote {{ margin: 14px 0; padding: 12px 18px; background: var(--sand); border-left: 4px solid var(--accent); border-radius: 0 8px 8px 0; }}
  .md blockquote p {{ margin: 0; }}
  .md code {{ font-family: Consolas, monospace; font-size: 13.5px; background: var(--sand); padding: 1px 5px; border-radius: 4px; }}
  .tabs {{ display: flex; gap: 8px; margin: 0 0 16px 0; flex-wrap: wrap; }}
  .tabs details {{ width: 100%; }}

  details.chapter, details.filegroup {{ background: var(--white); border: 1px solid var(--rule); border-radius: 12px; margin-bottom: 10px; padding: 0 20px; }}
  details.chapter summary, details.filegroup summary {{ display: flex; justify-content: space-between; gap: 16px; cursor: pointer; padding: 15px 0;
      font-family: var(--sans); font-weight: 600; font-size: 15px; color: var(--ink); list-style: none; }}
  details.chapter summary::-webkit-details-marker, details.filegroup summary::-webkit-details-marker {{ display: none; }}
  details.chapter summary em, details.filegroup summary em {{ font-style: normal; font-weight: 400; color: var(--muted); font-size: 13px; white-space: nowrap; }}
  details.chapter[open] {{ padding-bottom: 18px; }}
  .filelink {{ font-family: var(--sans); font-size: 13px; margin: 6px 0 0 0; }}
  table.files {{ width: 100%; border-collapse: collapse; font-family: var(--sans); font-size: 13px; margin: 6px 0 14px 0; }}
  table.files td {{ border-top: 1px solid var(--rule); padding: 6px 4px; }}
  table.files td.num {{ text-align: right; color: var(--muted); white-space: nowrap; width: 90px; }}
  table.files a {{ text-decoration: none; }}

  .todo {{ list-style: none; padding: 0; margin: 18px 0 0 0; display: grid; gap: 10px; }}
  .todo li {{ background: var(--white); border: 1px solid var(--rule); border-radius: 12px; padding: 14px 18px; font-family: var(--sans); font-size: 15px; }}
  .todo li strong {{ color: var(--ink); }}
  .todo li::before {{ content: "☐"; margin-right: 10px; color: var(--accent-ink); font-size: 17px; }}

  footer {{ padding: 40px 0 60px 0; color: var(--muted); font-family: var(--sans); font-size: 13px; }}
  @media (max-width: 640px) {{
    .viewer {{ height: 560px; }}
    .md {{ padding: 6px 18px 18px 18px; }}
  }}
</style>
</head>
<body>

<header class="top">
  <div class="wrap">
    <p class="kicker">Review-Sheet · Stand 2026-12-21</p>
    <h1>Was du sagst, wenn dein Kind nicht mehr zur Schule geht</h1>
    <p class="lead">Neustart von null: 7 Research-Stränge → Synthese → Buch, Bonus-PDFs, Website, Checkout. Alles auf einer Seite; jeder Button öffnet die Datei direkt.</p>
    <div class="quick">
      <a class="btn btn--warm" href="dist/Was-du-sagst-ebook.pdf" target="_blank">Ebook (PDF) öffnen</a>
      <a class="btn" href="landingpage/index.html" target="_blank">Website öffnen</a>
      <a class="btn" href="dist/Was-du-sagst-Leseprobe.pdf" target="_blank">Leseprobe</a>
      <a class="btn" href="dist/Was-du-sagst-15-Vorlagen.pdf" target="_blank">15 Vorlagen</a>
      <a class="btn" href="dist/Was-du-sagst-Notfallkarte.pdf" target="_blank">Notfallkarte</a>
      <a class="btn" href="dist/Was-du-sagst-7-Tage-Start.pdf" target="_blank">7-Tage-Start</a>
      <a class="btn" href="#recherche">Recherche</a>
      <a class="btn" href="#dateien">Alle Dateien</a>
    </div>
    <div class="stats">
      <div class="stat"><strong>96</strong><span>Seiten PDF</span></div>
      <div class="stat"><strong>15</strong><span>Wort-für-Wort-Vorlagen</span></div>
      <div class="stat"><strong>12</strong><span>Kapitel in 4 Teilen</span></div>
      <div class="stat"><strong>24 €</strong><span>Preis · 30 Tage Garantie</span></div>
      <div class="stat"><strong>0</strong><span>epubcheck-Fehler · 48/48 Tests</span></div>
    </div>
  </div>
</header>

<nav class="subnav" aria-label="Abschnitte">
  <div class="wrap">
    <a href="#ebook">1 · Ebook &amp; Bonus</a>
    <a href="#website">2 · Website</a>
    <a href="#recherche">3 · Recherche &amp; Konzept</a>
    <a href="#manuskript">4 · Manuskript</a>
    <a href="#dateien">5 · Alle Dateien</a>
    <a href="#offen">6 · Offen</a>
  </div>
</nav>

<main>
  <section id="ebook" class="wrap">
    <p class="sec-kicker">1 · Ebook &amp; Bonus</p>
    <h2 class="sec">Was du sagst, wenn dein Kind nicht mehr zur Schule geht — PDF</h2>
    <p class="sec-lead">96 Seiten, 23 Lesezeichen. Cover, Frontmatter, 12 Kapitel, 15 Vorlagen, Stufenplan, Hilfe &amp; Notfall, Quellen. Design: Morgenlicht &amp; Stufen (Fraunces, Source Serif 4, Inter).</p>
    <div class="row">
      <a class="btn btn--warm" href="dist/Was-du-sagst-ebook.pdf" target="_blank">In neuem Tab öffnen</a>
      <a class="btn" href="dist/Was-du-sagst-ebook.epub" target="_blank">EPUB herunterladen</a>
      <a class="btn" href="dist/Was-du-sagst-Leseprobe.pdf" target="_blank">Leseprobe (17 S.)</a>
      <a class="btn" href="dist/Was-du-sagst-15-Vorlagen.pdf" target="_blank">15 Vorlagen (16 S.)</a>
      <a class="btn" href="dist/Was-du-sagst-Notfallkarte.pdf" target="_blank">Notfallkarte (1 S.)</a>
      <a class="btn" href="dist/Was-du-sagst-7-Tage-Start.pdf" target="_blank">7-Tage-Start (2 S.)</a>
      <a class="btn" href="dist/Cover.png" target="_blank">Cover ansehen</a>
    </div>
    <iframe class="viewer" src="dist/Was-du-sagst-ebook.pdf#view=FitH" title="Ebook PDF: Was du sagst, wenn dein Kind nicht mehr zur Schule geht"></iframe>
    <p class="hint">Tipp: Mit Pfeiltasten oder Scrollrad blättern. Lesezeichen links im PDF-Viewer springen ins Kapitel.</p>
    <h3>Seiten-Vorschau (Ebook &amp; Bonus-PDFs)</h3>
    <div class="thumbs">{preview_html}</div>
  </section>

  <section id="website" class="wrap">
    <p class="sec-kicker">2 · Website</p>
    <h2 class="sec">Verkaufsseite — neu gestaltet</h2>
    <p class="sec-lead">Eigenes Design („Morgenlicht &amp; Stufen“), Technik und Checkout vom Insomnie-Framework. Keine Leseprobe auf der Landingpage (Nutzerregel). Widerruf mit elektronischer Widerrufsfunktion (§ 356a BGB).</p>
    <div class="row">
      <a class="btn btn--warm" href="landingpage/index.html" target="_blank">Website in neuem Tab öffnen</a>
      <a class="btn" href="landingpage/checkout.html" target="_blank">Checkout-Seite</a>
      <a class="btn" href="landingpage/widerruf.html" target="_blank">Widerruf &amp; Widerrufsfunktion</a>
      <a class="btn" href="landingpage/impressum.html" target="_blank">Impressum</a>
      <a class="btn" href="landingpage/datenschutz.html" target="_blank">Datenschutz</a>
      <a class="btn" href="landingpage/agb.html" target="_blank">AGB</a>
    </div>
    <iframe class="viewer viewer--web" src="landingpage/index.html" title="Landingpage: Was du sagst"></iframe>
    <p class="hint">Domain/E-Mail sind Platzhalter (wasdusagst.de) — in <code>landingpage/site.config.json</code> und <code>checkout/.env</code> eintragen.</p>
  </section>

  <section id="recherche" class="wrap">
    <p class="sec-kicker">3 · Recherche &amp; Konzept</p>
    <h2 class="sec">Synthese &amp; Konzept (aus 7 Research-Strängen)</h2>
    <p class="sec-lead">Die vollständigen Stränge liegen unter <code>research/01_voice-of-parent</code> … <code>research/07_legal</code>. Hier die verdichteten Entscheidungsdokumente.</p>
    <h3>Synthese</h3>
    <div class="md">{syn}</div>
    <h3 style="margin-top:34px">Konzept</h3>
    <div class="md">{konzept}</div>
    <h3 style="margin-top:34px">README</h3>
    <div class="md">{readme}</div>
  </section>

  <section id="manuskript" class="wrap">
    <p class="sec-kicker">4 · Manuskript</p>
    <h2 class="sec">Alle 22 Manuskript-Dateien zum Aufklappen</h2>
    <p class="sec-lead">Klick auf eine Zeile klappt den Text auf. Ganz rechts steht immer der Link zur Quelldatei.</p>
    {''.join(chapters_html)}
  </section>

  <section id="dateien" class="wrap">
    <p class="sec-kicker">5 · Alle Dateien</p>
    <h2 class="sec">Datei-Index (ein Klick = öffnen)</h2>
    <p class="sec-lead">Jede Datei im Projekt, nach Ordnern gruppiert (ohne <code>_raw</code>-Rohdaten und Caches).</p>
    {''.join(files_html)}
  </section>

  <section id="offen" class="wrap">
    <p class="sec-kicker">6 · Offen</p>
    <h2 class="sec">Was ich von dir brauche</h2>
    <ul class="todo">
      <li><strong>Freigabe:</strong> Titel „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“, Positionierung T2, Katrin Kaiser als KI-Figur.</li>
      <li><strong>Domain &amp; E-Mail:</strong> neue Domain eintragen (Platzhalter: https://wasdusagst.de, katrin@wasdusagst.de) → landingpage/site.config.json + checkout/.env.</li>
      <li><strong>Zahlung:</strong> Stripe-/PayPal-Keys + Webhook-URLs auf die neue Domain umstellen (Technik aus Insomnie übernommen; Preis 24 €, 5 Produktdateien).</li>
      <li><strong>Recht:</strong> Entwürfe anwaltlich prüfen lassen (HWG, AI Act/Figur, § 356a, § 312j, AGB/Widerruf/Datenschutz, Umsatzsteuer).</li>
      <li><strong>Leseprobe:</strong> liegt als PDF in dist/ — bewusst nicht auf der Landingpage.</li>
      <li><strong>Danach:</strong> Reels/Hooks + ManyChat-Keyword STUFEN.</li>
    </ul>
  </section>
</main>

<footer class="wrap">
  <p>Review-Sheet · generiert aus dem Projektordner <code>Schul-System</code> · <a href="README.md" target="_blank">README.md</a> · <a href="PROGRESS.md" target="_blank">PROGRESS.md</a></p>
</footer>

</body>
</html>
"""
    OUT.write_text(page, encoding="utf-8")
    print(f"geschrieben: {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
