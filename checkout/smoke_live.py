"""Live-Smoke-Test ohne Zahlung: python checkout/smoke_live.py [https://nichtfrueherinsbett.de]

Prüft, dass Stripe und PayPal Bestellungen anlegen UND wieder abrufen können (genau das
braucht der Server nach jeder echten Zahlung), dass die Produktdateien im Deployment
liegen und dass ohne Zahlung nie ein Download herausgegeben wird.
Es entstehen nur unbezahlte Sitzungen/Orders; es wird kein Geld bewegt.
"""
from __future__ import annotations

import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import re
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://nichtfrueherinsbett.de").rstrip("/")
CONSENTS = {"consents": {"agb": True, "digital": True, "health": True}}
failures: list[str] = []


def call(path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        BASE + path, data=data, headers={"Content-Type": "application/json"} if data else {}
    )
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except ValueError:
            return exc.code, {}


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("OK   " if ok else "FAIL ") + name + (f" — {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


status, health = call("/api/health")
check("Health erreichbar", status == 200)
check("Stripe-Key gesetzt", health.get("stripe") is True)
check("PayPal-Keys gesetzt", health.get("paypal") is True)
check("Download-Secret gesetzt", health.get("downloads") is True)
check("Produktdateien im Deployment", health.get("files") is True)
check("Preis 24 EUR", health.get("price") == "24.00" and health.get("currency") == "EUR", str(health))
check("Öffentliche Domain gesetzt", str(health.get("base_url", "")).startswith("https://"), str(health.get("base_url")))

status, stripe_order = call("/api/checkout/stripe", CONSENTS)
match = re.search(r"cs_(live|test)_[A-Za-z0-9]+", stripe_order.get("checkout_url", ""))
check("Stripe-Sitzung anlegen", status == 200 and bool(match), json.dumps(stripe_order)[:160])
if match:
    status, verified = call(f"/api/orders/verify?session_id={match.group(0)}")
    check("Stripe-Sitzung wieder abrufen", status == 200 and verified.get("paid") is False, f"HTTP {status}")
    check("Unbezahlt => keine Downloads", verified.get("downloads") == [])

status, paypal_order = call("/api/checkout/paypal", CONSENTS)
order_id = paypal_order.get("paypal_order_id")
check("PayPal-Order anlegen", status == 200 and bool(order_id), json.dumps(paypal_order)[:160])
if order_id:
    status, verified = call(f"/api/orders/verify?order_id={order_id}")
    check("PayPal-Order wieder abrufen", status == 200 and verified.get("paid") is False, f"HTTP {status}")
    check("Unbezahlt => keine Downloads", verified.get("downloads") == [])

status, _ = call("/api/checkout/stripe", {"consents": {"agb": True, "digital": False, "health": True}})
check("Ohne Einwilligung keine Zahlung", status == 400)
try:
    urllib.request.urlopen(BASE + "/api/download/abc.def/ebook-pdf", timeout=20)
    check("Download ohne gültigen Token gesperrt", False)
except urllib.error.HTTPError as exc:
    check("Download ohne gültigen Token gesperrt", exc.code == 403, f"HTTP {exc.code}")

print("\nALLES OK" if not failures else f"\n{len(failures)} FEHLER: {', '.join(failures)}")
sys.exit(1 if failures else 0)
