# Checkout — Stripe + PayPal (Vercel, ohne Datenbank)

Verkauf des 29-€-Ratgebers „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“ (Buch PDF/EPUB + 15 Vorlagen + Notfallkarte + 7-Tage-Start).
Es gibt **kein Abo** und keinen Order Bump; nur eine Einmalzahlung.

Es gibt zwei Betriebsarten:

| Modus | Datei | Zweck |
|---|---|---|
| **Produktion** | `app.py` im Repo-Root | Vercel-Serverless, keine DB, signierte Download-Tokens |
| **Lokal/Mock** | `checkout/app.py` + `checkout/store.py` | End-to-End-Test mit SQLite und Mock-Zahlung |

Die Produktion braucht **keine Datenbank** und keinen Dauerprozess. Stripe bzw.
PayPal sind die Quelle der Wahrheit; nach bestätigter Zahlung wird ein
HMAC-signierter Download-Link mit Ablaufzeit erzeugt.

---

## 1. Produktion (Vercel)

Entrypoint: `app.py`. Vercel erkennt die FastAPI-App automatisch und liefert die
Landingpage über `app.frontend()` vom CDN aus.

### Environment-Variablen (Vercel → Project → Settings → Environment Variables)

| Variable | Wert / Zweck |
|---|---|
| `PUBLIC_BASE_URL` | `https://wasdusagst.de` (Produktionsdomain; `nichtfrueherinsbett.de` bleibt als Alias verbunden) |
| `WDS_PRICE_CENTS` | `2400` (24 €; Preis serverseitig, nie vom Browser. Das alte `PRICE_CENTS` aus dem Vorgängerprojekt wird bewusst ignoriert.) |
| `CURRENCY` | `EUR` |
| `GUARANTEE_DAYS` | `30` |
| `STRIPE_SECRET_KEY` | `sk_test_…` / `sk_live_…` |
| `STRIPE_PUBLISHABLE_KEY` | `pk_test_…` / `pk_live_…` (nur Anzeige/Konfiguration) |
| `PAYPAL_CLIENT_ID` | PayPal-App |
| `PAYPAL_CLIENT_SECRET` | PayPal-App |
| `PAYPAL_MODE` | `sandbox` oder `live` |
| `DOWNLOAD_SECRET` | langer Zufallswert; signiert die Download-Links |
| `DOWNLOAD_TOKEN_DAYS` | `30` |
| `SMTP_HOST` | Mailserver für den Buchversand |
| `SMTP_PORT` | `587` (STARTTLS) oder `465` (SSL) |
| `SMTP_USER` | Postfach-Benutzer |
| `SMTP_PASSWORD` | Postfach-Passwort |
| `SMTP_FROM` | Absender, z. B. `Was du sagst <katrin@wasdusagst.de>` |
| `SUPPORT_EMAIL` | Antwortadresse in der Buchmail |

`DOWNLOAD_SECRET` erzeugen:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Der Wert darf **nicht** ins Repo. Bei Wechsel werden alle alten Download-Links
ungültig.

### Produktdateien

`app.py` liefert die fünf Dateien aus `checkout/products/`:

- `was-du-sagst-ebook.pdf`
- `was-du-sagst-ebook.epub`
- `was-du-sagst-vorlagen.pdf`
- `was-du-sagst-notfallkarte.pdf`
- `was-du-sagst-7-tage.pdf`

Sie müssen im Deployment enthalten sein (sind im privaten Repo committed).
Neu erzeugen:

```bash
python checkout/prepare_products.py
```

### Ablauf

1. Checkout-Seite validiert die drei Pflicht-Einwilligungen.
2. Der einzige Button der Seite heißt „Zahlungspflichtig bestellen“; der Server
   erstellt die Stripe Checkout Session. Preis und Metadaten kommen **serverseitig**.
3. Stripe Checkout zeigt die im Stripe-Dashboard aktivierten Zahlarten (Karte, Apple Pay,
   Google Pay, PayPal u. a.; der letzte Button dort heißt auf Deutsch ebenfalls
   „Zahlungspflichtig bestellen“) und leitet auf `success.html?session_id=…` zurück.
   Die frühere PayPal-Orders-API (`/api/checkout/paypal*`) bleibt ungenutzt im Code.
4. `GET /api/orders/verify` prüft die Zahlung beim Anbieter, liefert fünf
   signierte Download-Links und verschickt die Buchmail mit allen Links.
5. `GET /api/download/{token}/{kind}` prüft Signatur und Ablauf und liefert die
   Datei.

**Buchversand per E-Mail:** Nach bestätigter Zahlung geht eine Transaktionsmail
mit signierten Download-Links für **Buch (PDF)**, **Buch (EPUB)**, **15 Vorlagen**, **Notfallkarte** und **7-Tage-Start** raus. Es werden keine Dateien angehängt. Die Mail wird über
SMTP versendet; dafür müssen die `SMTP_*`-Variablen in Vercel gesetzt sein.
Fehlt SMTP, bleibt der Checkout funktionsfähig und die Download-Seite zeigt die
Links weiterhin an.

**Stripe-Webhook (empfohlen):** Die Success-Seite stößt die Mail normalerweise
an. Schließt der Kunde das Fenster direkt nach der Zahlung, sendet der Webhook
die Mail als Fallback. In Stripe anlegen:

- URL: `https://wasdusagst.de/webhooks/stripe` (die alte URL `https://nichtfrueherinsbett.de/webhooks/stripe` bleibt gültig, solange die alte Domain verbunden bleibt)
- Events: `checkout.session.completed`, `checkout.session.async_payment_succeeded`
- Das Signing Secret als `STRIPE_WEBHOOK_SECRET` in Vercel eintragen.

Für PayPal übernimmt der Capture-Aufruf den Versand; ein zusätzlicher
PayPal-Webhook ist nicht nötig.

### API

| Methode | Pfad | Zweck |
|---|---|---|
| GET | `/api/health` | Status, konfigurierte Anbieter |
| GET | `/api/config` | Preis, Währung, öffentliche Keys |
| POST | `/api/checkout/stripe` | Stripe-Checkout-Session |
| POST | `/api/checkout/paypal` | (ungenutzt) frühere PayPal-Orders-API |
| POST | `/api/checkout/paypal/capture` | (ungenutzt) Capture der früheren PayPal-Integration |
| GET | `/api/orders/verify?session_id=` | Stripe-Zahlung prüfen + Downloads |
| GET | `/api/orders/verify?order_id=` | PayPal-Zahlung prüfen + Downloads |
| GET | `/api/download/{token}/{kind}` | Datei, nur mit gültigem Token |
| POST | `/api/widerruf` | Elektronische Widerrufsfunktion (§ 356a BGB): Bestätigung + E-Mail |

`kind`: `ebook-pdf`, `ebook-epub`, `vorlagen-pdf`, `notfallkarte-pdf`, `7-tage-pdf`.

**Widerruf:** `POST /api/widerruf` mit `{name, email, order_id?, message?, confirm: true}`. Antwort: `{ok, reference (WDR-…), received_at, email_sent}`. Bei konfiguriertem SMTP geht eine Bestätigung (Inhalt, Datum, Uhrzeit) an die Käuferin/d den Käufer und eine Kopie an `SUPPORT_EMAIL`.

### Bestellnachweis

Es gibt keine lokale `orders`-Tabelle. Die Einwilligungen werden als kompakter
String in den Stripe-Metadaten (`consents`, `agb_version`) bzw. in der
PayPal-`custom_id` (Präfix `WDS-`) gespeichert. Für Refunds und Support sind die
Stripe-/PayPal-Dashboards maßgeblich.

---

## 2. Lokal (Mock mit SQLite)

Für die Entwicklung und den End-to-End-Test ohne echte Anbieter:

```bash
python -m pip install -r requirements.txt
cp checkout/.env.example checkout/.env
# MOCK_MODE=1 lassen
python checkout/prepare_products.py
python -m uvicorn checkout.app:app --host 127.0.0.1 --port 8900
```

Die Mock-Seite `mock-pay.html` simuliert die Zahlung; danach sind die Downloads
freigeschaltet. `checkout/data/orders.db` ist gitignored.

Tests:

```bash
python -m unittest checkout.tests.test_checkout checkout.tests.test_serverless_app
```

49 Tests (Stand 2026-12-22): Config/Preis, Einwilligungen, Stripe-/PayPal-Flows,
Token-Signatur, Tampering, Download-Gating, PayPal-Fremdorder, Mock-Modus,
Buchmail ohne Anhänge und Stripe-Webhook-Idempotenz.

---

## 3. Stripe einrichten

1. Stripe-Konto erstellen, Geschäftsdaten und Bankkonto hinterlegen.
2. Dashboard → Developers → API keys: Secret + Publishable Key in Vercel eintragen.
3. Testkarte `4242 4242 4242 4242` (Testmodus) bzw. echter Testkauf.
4. Kein Webhook nötig. Optional später für E-Mail-Versand.
5. Steuer: Stripe Tax oder eigene USt-Logik; Preis ist brutto in EUR.

## 4. PayPal einrichten

1. PayPal Business-Konto, Developer Dashboard → Apps & Credentials → App anlegen.
2. Client ID + Secret in Vercel eintragen; `PAYPAL_MODE=sandbox` für Tests.
3. Kein Webhook nötig (Capture im Backend).
4. Sandbox-Konto zum Testen anlegen.

---

## 5. Rechtliche Pflichten vor Livegang

- Impressum, Datenschutz, AGB und Widerruf anwaltlich prüfen.
- **§ 356 Abs. 6 BGB:** Checkbox „sofortige Ausführung + Kenntnis vom
  Widerrufsverlust“ ist Pflicht für digitale Inhalte.
- **DSGVO Art. 9:** separate Einwilligung, weil der Kauf auf die
  familiäre Situation schließen lässt; im Checkout vorhanden.
- **PAngV:** 24 € als Gesamtpreis ausweisen; USt-Wortlaut (Regelbesteuerung vs. § 19 UStG) mit Steuerberatung klären.
- **§ 356a BGB:** elektronische Widerrufsfunktion auf `widerruf.html` (vorhanden, testen).
- **§ 312j BGB:** Ein einziger Button „Zahlungspflichtig bestellen“ führt zum Stripe Checkout (dort auch PayPal; der Stripe-Bestellbutton heißt auf Deutsch ebenfalls „Zahlungspflichtig bestellen“). Kein separater PayPal-Button, keine Überschrift mehr.
- **HWG:** keine Heilversprechen, keine Wirkgarantien.
- **Steuer:** USt-IdNr., Rechnungsstellung, OSS/AT/CH klären.
- **Refund:** 30-Tage-Garantie manuell über das Anbieter-Dashboard; Prozess
  dokumentieren.

Keine Rechtsberatung — vollständige Vorprüfung, offene Punkte für Anwält:in.
