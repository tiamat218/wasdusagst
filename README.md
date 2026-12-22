# Schul-System — „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“ (N02, Neustart)

Von null neu konzipiert nach **7 parallelen Research-Strängen** (Stimme der Eltern, Markt,
Evidenz, Psychologie & Sales, Positionierung, Buch-Handwerk, Recht) und einer Synthese.
Ein **Praxis-Ratgeber für Eltern** — kein Programm, kein Kurs, kein Workbook-Framing.

**Titel:** Was du sagst, wenn dein Kind nicht mehr zur Schule geht
**Untertitel:** 15 Wort-für-Wort-Vorlagen für dein Kind, die Schule und das Amt – und der Stufenplan, der euch Schritt für Schritt zurück in den Schulalltag begleitet
**Autorin:** Katrin Kaiser (KI-generierte Figur; Hinweis nur im Impressum — Buch, Leseprobe, Website)
**Position:** „Nicht allein mit der Schule.“ · Feind: „Sie müssen konsequenter sein.“ · Mechanismus: **Der Stufenplan** (Druck raus · Worte finden · Stufen gehen)
**Preis:** 24 € einmalig · 30 Tage Geld-zurück · PDF + EPUB + 15 Vorlagen zum Ausdrucken + Notfallkarte + 7-Tage-Start
**Domain/E-Mail:** `https://wasdusagst.de` / `katrin@wasdusagst.de` · ManyChat-Keyword: `SCHULE`

---

## Was hier liegt

| Pfad | Inhalt |
|---|---|
| `research/` | Phase 1: `00_BRIEF.md`, 7 Stränge (`01_voice-of-parent` … `07_legal`), `08_synthesis/SYNTHESE.md` + `KONZEPT.md` |
| `product/ebook/manuscript/` | Manuskript: 23 Dateien (inkl. Impressum am Buchende), 12 Kapitel in 4 Teilen, 15 Vorlagen, ~24.700 Wörter |
| `product/ebook/build/` | Build-Pipeline (PDF, Print, EPUB, Leseprobe, Cover, Linter) — Design „Morgenlicht & Stufen“ |
| `product/extras/` | Build der Bonus-PDFs: 15 Vorlagen zum Ausdrucken, Notfallkarte, 7-Tage-Start |
| `landingpage/` | Verkaufsseite (neu gestaltet, Technik/Build vom Insomnie-Framework): `src/pages/*`, `site.config.json`, `build.py` |
| `app.py`, `api/`, `checkout/`, `vercel.json` | Checkout-Service (Stripe/PayPal, Webhooks) — aus Insomnie/unser-neuanfang übernommen, auf das neue Produkt umgestellt, **+ § 356a-Widerrufsfunktion** |
| `dist/` | **Fertige Dateien:** `Was-du-sagst-ebook.pdf` / `.epub`, `Was-du-sagst-Leseprobe.pdf`, `Was-du-sagst-15-Vorlagen.pdf`, `Was-du-sagst-Notfallkarte.pdf`, `Was-du-sagst-7-Tage-Start.pdf`, `Cover.png` |
| `review/preview/` | Kuratierte Screenshots (Ebook, Bonus-PDFs, Website Desktop/Mobil, Checkout, Widerruf) |
| `REVIEW.html` | Review-Sheet: alles auf einer Seite anklickbar (`python tools/build_review_sheet.py`) |
| `tools/` | `make_previews.py`, `build_review_sheet.py` |

## Zahlen

| | |
|---|---|
| Manuskript | 24.700 Wörter · 4 Teile · 12 Kapitel · 15 nummerierte Vorlagen · 7-Tage-Start |
| PDF | **97 Seiten** · 24 Lesezeichen (inkl. Cover) · Seitenzahlen · Sprache de-DE |
| Print-PDF | 92 Seiten über `build.py --print` |
| EPUB | epubcheck 4.2.6: **0 Fehler / 0 Warnungen** |
| Leseprobe | 18 Seiten, endet mit dem Impressum (bewusst **nicht** auf der Landingpage verlinkt) |
| Die 15 Vorlagen zum Ausdrucken | 16 Seiten (Übersicht + je 1 Seite pro Vorlage, mit Notizzeilen) |
| Notfallkarte | 1 Seite (Nummern DE/AT/CH, Red Flags, 4 Schritte bei Suizidalität) |
| 7-Tage-Start | 2 Seiten (7 Tage + Tracker) |
| Linter | **0 Sätze über 25 Wörter** |
| Checkout-Tests | **49/49 grün** (Preis 24 €, 5 Produktdateien, Widerruf, Art.-9-Einwilligung) |

## Buchstruktur

- **Vor dem ersten Kapitel:** Bevor du anfängst · Für wen · Was dieses Buch ist – und was nicht · Sicherheit zuerst · Notfallressourcen · Über die Evidenz · Eine Bitte · So liest du dieses Buch (inkl. „Welche Tür passt zu dir?“) · Die 15 Vorlagen auf einen Blick · Wenn du heute nur einen Satz brauchst · Warum ich dieses Buch geschrieben habe
- **Teil I — Verstehen:** 1 Der falsche Kampf · 2 Drei Gesichter · 3 Die No-Go-Liste
- **Teil II — Worte finden:** 4 Das sichere Gegenüber · 5 Die 15 Vorlagen · 6 Die Schule ins Boot holen
- **Teil III — Stufen gehen:** 7 Wenn das Amt schreibt · 8 Der Stufenplan · 9 Die unsichtbare Last · 10 Dein Anker
- **Teil IV — Dein Weg:** 11 Die schwierigen Fragen (15 Q&A) · 12 Die nächsten 7 Tage
- **Am Ende:** Hilfe & Notfall · Schlusswort · Über dieses Buch · Woher das kommt · Danke · Impressum

## Befehle

```bash
python product/ebook/build/build.py            # PDF (digital) + HTML
python product/ebook/build/build.py --print    # Print-PDF
python product/ebook/build/build_epub.py       # EPUB  (danach epubcheck, s. u.)
python product/ebook/build/build_leseprobe.py  # Leseprobe
python product/ebook/build/lint_manuscript.py  # Lesbarkeit (Ziel: 0 Sätze ≥ 25 Wörter)
python product/extras/build_extras.py          # Vorlagen / Notfallkarte / 7-Tage-Start → dist/
python checkout/prepare_products.py            # Produktdateien für den Checkout
python landingpage/tools/make_og.py            # OG-Bild (1200×630)
python landingpage/build.py                    # statische Website → landingpage/*.html
python tools/make_previews.py                  # kuratierte Screenshots
python tools/build_review_sheet.py             # REVIEW.html
python -m unittest discover -s checkout/tests  # 48 Tests
```

EPUB-Validierung:
`java -jar ../Insomnie-System/tools/epubcheck/epubcheck-4.2.6/epubcheck.jar product/ebook/build/wasdusagst-ebook-draft.epub`

Cover neu rendern:
`chrome --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1600,2560 --screenshot=product/ebook/build/cover/cover-final.png product/ebook/build/cover/cover.html`

## Design

Eigene visuelle Identität **„Morgenlicht & Stufen“** — tiefes Pflaumen `#241a2b`, Apricot `#e08a4a`,
warmes Papier `#fbf6ee`, Salbei `#6f7f6b`; **Fraunces** (Display) + **Inter** (UI), im Buch
**Source Serif 4** (Fließtext). Motiv: fünf aufsteigende Stufen + Morgenlicht. Bewusst **nicht**
das Insomnie-Design (Grün/Gold), nicht das v2-Design (Navy/Terrakotta), nicht der Freundes-Look.

**Buch-Layout:** einheitlicher Creme-Hintergrund (`#fbf6ee`) bis in die Ränder (`@page { background }`),
keine weißen Ränder; dezente Seitenzahlen unten mittig (ab Seite 2, ohne Cover); Impressum am Buchende.
**KI-Hinweis:** nur im Impressum (Buch, Leseprobe, Website-Impressum) — sonst nirgends auf der Website.

## Domain, E-Mail, Zahlung

- **Deploy:** wird nach **`tiamat218/nichtfrueherinsbett.de`** (`main`) gepusht und läuft im
  bestehenden Vercel-Projekt `nichtfrueherinsbett.de` (`prj_A6QmGeVrx5tpbeWEXTRwSUuUkJXi`) — dort
  liegen alle Env-Variablen (`STRIPE_*`, `PAYPAL_*`, `DOWNLOAD_SECRET`, `SMTP_*`, `PUBLIC_BASE_URL`).
  Zweites Repo: `tiamat218/wasdusagst` (das dortige Vercel-Projekt `wasdusagst` ist ungenutzt).
- **Domain:** `wasdusagst.de` (apex) und `www.wasdusagst.de` (308 → apex) hängen als
  Produktions-Domains am Projekt. DNS (Namecheap): `A @ → 216.198.79.1`,
  `CNAME www → 1599e79a87d95e97.vercel-dns-017.com`. `nichtfrueherinsbett.de` bleibt als Alias
  verbunden, damit alte Links und der Stripe-Webhook weiterlaufen.
- **PUBLIC_BASE_URL** in Vercel: `https://wasdusagst.de` (steuert Stripe-Erfolgs-/Abbruch-URLs und
  Download-Links). Die Website nennt bereits überall `wasdusagst.de` (`site.config.json`, Canonical,
  E-Mail `katrin@wasdusagst.de`); `checkout/smoke_live.py` prüft standardmäßig `https://wasdusagst.de`.
- **Preis:** **24 €** = 2400 Cent. `checkout/config.py` liest `WDS_PRICE_CENTS` (Standard 2400) — das
  alte `PRICE_CENTS` (2800) aus dem Vorgängerprojekt in Vercel wird bewusst ignoriert.
- **§ 356a BGB** — elektronische Widerrufsfunktion: `landingpage/widerruf.html#widerruf-form`
  → `POST /api/widerruf` → Bestätigung auf dem Bildschirm + E-Mail an Käufer:in (Inhalt, Datum,
  Uhrzeit) + Kopie an Support. (SMTP muss konfiguriert sein für die E-Mail-Bestätigung.)
- Neue Produktdateien im Checkout: `was-du-sagst-ebook.pdf/.epub`, `was-du-sagst-vorlagen.pdf`,
  `was-du-sagst-notfallkarte.pdf`, `was-du-sagst-7-tage.pdf` (`checkout/prepare_products.py`).
- `CONSENT_PREFIX = "WDS-"`, `AGB_VERSION = "2026-12-21"`.

## Offen (vor Livegang)

- [ ] Freigabe Titel/Positionierung/Persona (Katrin Kaiser als KI-Figur) — `research/08_synthesis/KONZEPT.md`
- [ ] Postfach/Weiterleitung für `katrin@wasdusagst.de` einrichten; `SMTP_FROM`/`SUPPORT_EMAIL` in
      Vercel ggf. auf die neue Adresse umstellen (alte Werte funktionieren weiter)
- [ ] Anwaltliche Prüfung: HWG-Anwendbarkeit aufs E-Book, AI-Act-/Deepfake-Einordnung der Figur,
      § 356a-Umsetzung, § 312j-Buttonbeschriftung, AGB/Widerruf/Datenschutz,
      Umsatzsteuer-Wortlaut (§ 19 UStG?), DSFA, Drittland/DPF
- [ ] Steuerstatus klären („inkl. MwSt.“ wurde bewusst nicht verwendet)
- [ ] Reels/Hooks (CTA: Kommentar `SCHULE`) + ManyChat-Funnel (später)
