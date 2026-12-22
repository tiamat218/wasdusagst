# PROGRESS — Schul-System (N02, Neustart von null)

## 2026-12-21 — Phase 1: Tiefenrecherche (7 parallele Stränge)

- Neues Projekt `Schul-System/` angelegt. Die Altversuche (`Kinder-System/`,
  `unser-neuanfang/`) bleiben unberührt — nur Negativ-Referenz.
- `research/00_BRIEF.md` geschrieben (Mission, 5 Fragen, harte Regeln, Stränge).
- 7 Research-Agenten parallel, alle abgeschlossen:
  | Strang | Ordner | Deliverable |
  |---|---|---|
  | 01 Stimme der Eltern | `research/01_voice-of-parent/` | `VOICE.md` (40 Zitate, 15 Szenen, Sprachbank, Top-10-Ängste/Wünsche/Einwände, 40 Suchphrasen) |
  | 02 Markt & Wettbewerb | `research/02_market/` | `MARKT.md` (332 Amazon-Treffer, 222 ASINs, 55 Produktseiten; Lücken; 12 Muster) |
  | 03 Evidenz & Safety | `research/03_evidence/` | `EVIDENZ.md` (31 Quellen, 15 Versprechens-Regeln, Notrufnummern geprüft) |
  | 04 Psychologie & Sales | `research/04_psych-sales/` | `SALES-PLAYBOOK.md` (20 Prinzipien, Käuferpsychologie, LP-Bogen, Einwände, 25 Hooks) |
  | 05 Positionierung & Segmente | `research/05_positioning/` | `POSITIONIERUNG.md` (10 Segmente, 7 Territorien, T2 gewinnt, 15 Titel, 20 Hooks) |
  | 06 Buch-Handwerk | `research/06_bookcraft/` | `BOOKCRAFT.md` (Vergleichstitel, 3 Gliederungen, Preis/Paket) |
  | 07 Recht & Compliance | `research/07_legal/` | `RECHT.md` (HWG/UWG, DSGVO, AI Act, § 356a, 15 Do/Don'ts, Ampel) |
- `research/08_synthesis/SYNTHESE.md` + `KONZEPT.md`: Entscheidungen (T2, Titel T-05,
  Der Stufenplan, 29 €, 4 Teile/12 Kapitel/15 Vorlagen, Design „Morgenlicht & Stufen“,
  Katrin Kaiser als transparente KI-Figur).

## 2026-12-21 — Phase 2: Buch (von null)

- Manuskript: 22 Dateien, ~24.700 Wörter, 4 Teile, 12 Kapitel, 15 nummerierte Vorlagen,
  Situations-Finder, 7-Tage-Start, Hilfe & Notfall (DE/AT/CH), „Woher das kommt“ (Quellen mit DOI/PMID).
- Build-Pipeline (aus v2 übernommen, umgebaut): Fraunces-Instanzen, neues Theme, Cover-HTML,
  Token `Titel`/Bookmark-Fix, Template-Blockquote-Absätze, Tabellen `auto`.
- Outputs: **PDF 96 S. / 23 Lesezeichen**, Print-PDF, **EPUB 793 KB (epubcheck 0/0)**,
  **Leseprobe 17 S.**, Cover 1600×2560, Linter 0 Sätze ≥ 25 Wörter.
- Bonus-PDFs (`product/extras/build_extras.py`): **15 Vorlagen (16 S.)**, **Notfallkarte (1 S.)**,
  **7-Tage-Start (2 S.)** → `dist/`.

## 2026-12-21 — Phase 3: Website (neu), Checkout, Recht

- Landingpage neu gestaltet (eigenes CSS aus „Morgenlicht & Stufen“): Hero mit Feind-Zitat,
  Spiegel, Entlastung, Umdeutung (Kreislauf + 3 Gesichter), Stufenplan (3 Schritte + Treppe),
  15 Vorlagen (3 Karten + Liste), Was drin ist, Für wen + Safety, Evidenz + Autorin, Angebot,
  6 FAQ, Finale, Footer. Keine Leseprobe auf der Seite. JSON-LD (Product + FAQ).
- OG-Bild, Favicon, Fonts (Fraunces woff2 + Inter).
- Legal: Impressum (KI-Hinweis korrigiert), Datenschutz (Empfänger, Speicherdauer, Widerruf,
  kein Newsletter/Profiling), AGB (Gesamtpreis, 5 Dateien, § 356a-Hinweis), Widerruf mit
  **elektronischer Widerrufsfunktion (§ 356a BGB)** + `widerruf.js`.
- Backend: Preis 2900, 5 Produktdateien, `WDS-`-Präfix, `AGB_VERSION 2026-12-21`,
  `/api/widerruf` (Bestätigung + Support-Kopie per Mail), E-Mail-Texte/Templates neu.
  **48/48 Tests grün.**
- Previews (`tools/make_previews.py`) + REVIEW.html (`tools/build_review_sheet.py`).

## 2026-12-21 — Feinschliff nach Feedback (Devrim)

- Website: Satz „Sie müssen konsequenter sein.“ komplett entfernt (Hero, Spiegel-Zitat, OG-Bild).
  Hero jetzt Titel + Nutzen-Lead; Spiegel-Zitat aus Kind-Perspektive („Ich will in die Schule,
  aber ich kann nicht.“).
- KI-Hinweise nur noch im Impressum: aus Footer (Website + Checkout), Autorenbox und Cover
  entfernt; Impressum (Website + Buch am Buchende) bleibt die einzige Stelle.
- Buch & Leseprobe: Impressum ans Buchende verschoben (`22_impressum.md`), Titelseite sauber;
  „Über dieses Buch“ ohne KI-/Fiktions-Formulierung.
- Layout: einheitlicher Creme-Hintergrund bis in die Ränder (`@page { background }`), keine weißen
  Ränder mehr; dezente Seitenzahlen unten mittig (ab S. 2, ohne Cover); TOC bleibt einseitig.
- Checkout: Hinweiszeile unter „Zahlungsart“ entfernt; Button „Zahlungspflichtig bestellen“ bleibt.
- Neu gebaut: PDF **97 S. / 24 Lesezeichen**, Print 92 S., EPUB (epubcheck 0/0),
  Leseprobe **18 S.**, Website (11 Seiten), OG-Bild, Cover, Previews + REVIEW.html. **48/48 Tests grün.**

## 2026-12-21 — Preis 24 € + Deploy über nichtfrueherinsbett.de

- Preis überall auf **24 €** gesetzt: `site.config.json` (`price_eur: 24`), Website (Header, Hero,
  Angebot, FAQ, AGB, Checkout, JSON-LD), OG-Bild, Checkout (`checkout/config.py`: `price_cents` 2400
  über `WDS_PRICE_CENTS`; das alte `PRICE_CENTS=2800` aus dem Vercel-Projekt wird bewusst ignoriert),
  Smoke-Test, Konzept/Synthese, Docs. Neuer Test: Preis bleibt 24 € trotz altem `PRICE_CENTS` →
  **49/49 Tests grün.**
- Push nach `tiamat218/nichtfrueherinsbett.de` (`main`, auf der alten Historie): Vercel-Projekt,
  Domain und die vorhandenen Stripe-/PayPal-/SMTP-Env-Variablen werden weiterverwendet. Checkout-Code
  ist strukturgleich mit der alten Seite (gleiche Routen, gleiche Env-Namen, gleiches `checkout.js`).

## 2026-12-22 — Checkout: Zahl-Buttons nebeneinander, „Zahlungspflichtig bestellen“ auf dem Karten-Button

- Zwei Buttons in einer Reihe: links der goldene PayPal-Button, „oder“ als senkrechter Trenner,
  rechts der dunkle Karten-Button mit zwei Zeilen: „Karte · Apple Pay · Google Pay“ /
  **„Zahlungspflichtig bestellen“**. Auf schmalen Bildschirmen gestapelt wie vorher.
- Globale Regel `[hidden] { display: none !important; }` (Mock-Modus blendet den Stripe-Button aus).
- Previews rendern den PayPal-Button jetzt mit dem PayPal-Testschlüssel (gleiche Optionen wie
  `checkout.js`); Website, Previews, REVIEW.html neu gebaut; 49/49 Tests grün.

## 2026-12-22 — PayPal: eigener Button mit „Zahlungspflichtig bestellen“ (Redirect-Flow)

- Jetzt tragen **beide** Buttons „Zahlungspflichtig bestellen“: links der goldene PayPal-Button
  (eigenes PayPal-Wordmark auf `#ffc439`, da das PayPal-SDK keine eigene Beschriftung erlaubt),
  rechts der Karten-Button.
- PayPal-Flow umgestellt: Server legt die Order mit `return_url`/`cancel_url` an und liefert die
  `approve_url` aus den PayPal-Links; Klick leitet zu PayPal, Rückkehr auf `success.html?pp=1&token=…`
  → Capture → `success.html?order_id=…` → Downloads. Kein PayPal-SDK mehr auf der Seite.
- `checkout.js` (eigener PayPal-Handler), `success.js` (PayPal-Rückkehr), `app.py` (Capture auch
  ohne `order_id`), `providers.py`. Ablauf im Browser mit Stub-API durchgespielt; **50/50 Tests grün**.

## 2026-12-22 — Checkout zurück auf PayPal-Original-Button + Überschrift

- Auf Wunsch (Devrim): PayPal-Original-Button (PayPal-SDK, Popup) wieder drin; Karten-Button
  „Karte · Apple Pay · Google Play“ einzeilig daneben; darüber die Überschrift
  **„Zahlungsart · Zahlungspflichtig bestellen“**.
- Redirect-Flow (eigener PayPal-Button, `approve_url`, `return_url`) wieder entfernt; 49/49 Tests grün.
- Hinweis dokumentiert (checkout/README.md): Nach EuGH C-249/21 zählt nur die Beschriftung der
  Schaltfläche selbst; die Überschrift reicht rechtlich nicht aus — bewusste Entscheidung.

## 2026-12-22 — Checkout vereinfacht: ein Button „Zahlungspflichtig bestellen“ → Stripe

- Auf Wunsch (Devrim): Überschrift, PayPal-Button und „oder“-Trenner entfernt. Übrig ist ein
  einziger Button **„Zahlungspflichtig bestellen“** (mit Karten-Icon) → Stripe Checkout.
  PayPal & Co. laufen über das Stripe-Dashboard (dort aktiviert).
- `checkout.js` ohne PayPal-SDK/Popup-Code (nur noch Stripe), Mock-Panel nur mit Stripe-Button;
  PayPal-CSS entfernt; `make_previews.py` ohne PayPal-Testrendering. Backend-PayPal-Endpunkte
  bleiben ungenutzt liegen. 49/49 Tests grün; Website, Previews, REVIEW.html neu gebaut.

## 2026-12-22 — Domain wasdusagst.de am Vercel-Projekt

- `wasdusagst.de` und `www.wasdusagst.de` (308 → apex) als Produktions-Domains am bestehenden
  Vercel-Projekt `nichtfrueherinsbett.de` hinzugefügt (dort liegen alle Keys; `nichtfrueherinsbett.de`
  bleibt als Alias verbunden → Stripe-Webhook und alte Links laufen weiter).
- DNS (Namecheap) eingetragen: `A @ → 216.198.79.1`, `CNAME www → 1599e79a87d95e97.vercel-dns-017.com`;
  Vercel meldet `configuredBy: A/CNAME`, `misconfigured: false`.
- `PUBLIC_BASE_URL` in Vercel auf `https://wasdusagst.de` umgestellt + Redeploy
  (`dpl_7GtdAVgPBrob2SaYjkecVx2NSCvX`, READY). Live geprüft: `https://wasdusagst.de` 200,
  `www.wasdusagst.de` 308 → apex, alte Domain weiter 200, `/api/health`: price 24.00, base_url
  `https://wasdusagst.de`, stripe/paypal/downloads/email/files true; `smoke_live.py https://wasdusagst.de`
  → **ALLES OK**.
- `smoke_live.py`, README und checkout/README auf `wasdusagst.de` umgestellt; Code/Doku gepusht.

## 2026-12-22 — ManyChat-Funnel: Vorschlag v6 + Keyword SCHULE

- Vorschlag für die Kommentar-Automation (v6): Desktop/Manychat-Automation-Vorschlag-wasdusagst.md.
  Keyword `SCHULE`, Frage „Was macht dir gerade am meisten zu schaffen?“ (Der Morgen / Schule & Briefe / Die Vorwürfe von außen),
  Verkaufstext mit „Du hast SCHULE kommentiert …“ + Inhalts-Teaser + 24 € + Garantie → Button „Zum Buch“ → wasdusagst.de/checkout.html.
- Website-Keyword auf `SCHULE` umgestellt (`site.config.json`, `site.js`, Doku/Synthese). ManyChat selbst: noch nicht geändert.

## Offen

- [ ] Freigabe, Domain/E-Mail, Keys + Webhooks, anwaltliche Prüfung, Reels.
