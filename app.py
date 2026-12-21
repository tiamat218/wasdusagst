"""Vercel entrypoint: statische Landingpage + schlanker Checkout.

Bewusst serverless-freundlich:
- keine Datenbank, kein persistenter Speicher
- Stripe/PayPal bestätigen die Zahlung; danach wird ein signierter,
  ablaufender Download-Token erzeugt (HMAC, keine DB nötig)
- die Landingpage wird über FastAPI `app.frontend()` vom CDN ausgeliefert

Lokal:
    MOCK_MODE=0 PUBLIC_BASE_URL=http://127.0.0.1:8900 \\
        uvicorn app:app --host 127.0.0.1 --port 8900

Der Mock-Modus mit SQLite bleibt in `checkout/app.py` für lokale Tests.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, EmailStr

from checkout.config import Settings, get_settings
from checkout.emailer import send_book_email, send_widerruf_email
from checkout.providers import (
    PayPalProvider,
    ProviderError,
    ProviderUnavailable,
    StripeProvider,
)

logger = logging.getLogger("checkout")

AGB_VERSION = "2026-12-21"
CONSENT_PREFIX = "WDS-"

PRODUCT_FILES = {
    "ebook-pdf": ("was-du-sagst-ebook.pdf", "application/pdf"),
    "ebook-epub": ("was-du-sagst-ebook.epub", "application/epub+zip"),
    "vorlagen-pdf": ("was-du-sagst-vorlagen.pdf", "application/pdf"),
    "notfallkarte-pdf": ("was-du-sagst-notfallkarte.pdf", "application/pdf"),
    "7-tage-pdf": ("was-du-sagst-7-tage.pdf", "application/pdf"),
}


class Consents(BaseModel):
    agb: bool = False
    digital: bool = False
    health: bool = False


class CheckoutRequest(BaseModel):
    # Stripe fragt die E-Mail selbst ab, PayPal liefert sie mit der Zahlung.
    email: EmailStr | None = None
    consents: Consents


class CaptureRequest(BaseModel):
    # Beim Redirect-Flow kommt der Käufer nur mit PayPals token zurück (kein order_id).
    order_id: str | None = None
    paypal_order_id: str


class WiderrufRequest(BaseModel):
    """Elektronische Widerrufsfunktion (§ 356a BGB)."""

    name: str
    email: EmailStr
    order_id: str | None = None
    message: str | None = None
    confirm: bool = False


def _provider_failure(exc: Exception, public_message: str) -> HTTPException:
    """Echte Fehlerdetails ins Log, Kunden bekommen nur einen verständlichen deutschen Satz."""
    logger.error("Provider-Fehler: %s", exc)
    return HTTPException(status_code=502, detail=public_message)


def _require_consents(consents: Consents) -> None:
    if not (consents.agb and consents.digital and consents.health):
        raise HTTPException(
            status_code=400,
            detail=(
                "Bitte bestätige AGB/Widerruf, die sofortige Ausführung und die "
                "Einwilligung zur Verarbeitung der Bestelldaten."
            ),
        )


def _consent_record(consents: Consents) -> str:
    """Kompakter Nachweis für Stripe-Metadaten und PayPal custom_id."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    flags = f"{int(consents.agb)}{int(consents.digital)}{int(consents.health)}"
    return f"{CONSENT_PREFIX}C{flags}-{stamp}-{AGB_VERSION}"


def _token_secret(settings: Settings) -> str:
    if not settings.download_secret:
        raise HTTPException(
            status_code=503,
            detail="DOWNLOAD_SECRET fehlt. Download-Links sind nicht verfügbar.",
        )
    return settings.download_secret


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _sign(secret: str, body: str) -> str:
    return hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).hexdigest()


def make_download_token(settings: Settings, provider: str, reference: str) -> str:
    expires = int(time.time()) + max(1, settings.download_token_days) * 86400
    payload = {
        "v": 1,
        "p": provider,
        "r": reference,
        "x": expires,
    }
    body = _b64encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    return f"{body}.{_sign(_token_secret(settings), body)}"


def read_download_token(settings: Settings, token: str) -> dict[str, Any]:
    secret = _token_secret(settings)
    try:
        body, signature = token.split(".", 1)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Download-Link ist ungültig.") from exc
    if not hmac.compare_digest(signature, _sign(secret, body)):
        raise HTTPException(status_code=403, detail="Download-Link ist ungültig.")
    try:
        payload = json.loads(_b64decode(body).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=403, detail="Download-Link ist ungültig.") from exc
    if int(payload.get("x", 0)) < int(time.time()):
        raise HTTPException(status_code=403, detail="Download-Link ist abgelaufen.")
    return payload


def _downloads(settings: Settings, provider: str, reference: str) -> list[dict[str, str]]:
    token = make_download_token(settings, provider, reference)
    base = settings.base_url
    labels = {
        "ebook-pdf": "Buch (PDF)",
        "ebook-epub": "Buch (EPUB)",
        "vorlagen-pdf": "Die 15 Vorlagen zum Ausdrucken (PDF)",
        "notfallkarte-pdf": "Notfallkarte (PDF)",
        "7-tage-pdf": "Der 7-Tage-Start (PDF)",
    }
    return [
        {
            "label": labels[kind],
            "url": f"{base}/api/download/{token}/{kind}",
            "kind": kind,
        }
        for kind in labels
    ]


def _paid_order(
    settings: Settings,
    provider: str,
    reference: str,
    email: str,
    amount: str,
    currency: str,
) -> dict[str, Any]:
    downloads = _downloads(settings, provider, reference)
    return {
        "id": reference,
        "status": "paid",
        "email": email,
        "amount": amount,
        "currency": currency,
        "paid": True,
        "downloads": downloads,
    }


def _send_purchase_email(
    settings: Settings,
    *,
    provider: str,
    reference: str,
    email: str,
    downloads: list[dict[str, str]] | None = None,
) -> bool:
    if not settings.email_configured:
        logger.warning("SMTP nicht konfiguriert; Buchmail für %s übersprungen.", reference)
        return False
    if not email:
        logger.warning("Keine E-Mail-Adresse für %s; Buchmail übersprungen.", reference)
        return False
    links = downloads if downloads is not None else _downloads(settings, provider, reference)
    return send_book_email(settings, email, links, reference=reference)


def _send_email_once_for_stripe(settings: Settings, session: dict[str, Any]) -> bool:
    """Send the book mail once per Stripe session, marked in session metadata."""
    metadata = session.get("metadata") or {}
    if str(metadata.get("email_sent") or "") == "1":
        return True
    reference = str(session.get("id") or "")
    email = str(session.get("email") or "")
    if not reference or not email:
        logger.warning("Stripe-Session ohne Referenz oder E-Mail; Buchmail übersprungen.")
        return False
    sent = _send_purchase_email(
        settings,
        provider="stripe",
        reference=reference,
        email=email,
    )
    if sent:
        try:
            _stripe_provider(settings).mark_email_sent(reference)
        except (ProviderError, HTTPException) as exc:
            logger.warning("Stripe: E-Mail-Marker konnte nicht gesetzt werden: %s", exc)
    return sent


def _stripe_provider(settings: Settings) -> StripeProvider:
    try:
        return StripeProvider(settings)
    except ProviderUnavailable as exc:
        logger.error("Stripe nicht konfiguriert: %s", exc)
        raise HTTPException(status_code=503, detail="Kartenzahlung ist gerade nicht verfügbar.") from exc


def _paypal_provider(settings: Settings) -> PayPalProvider:
    try:
        return PayPalProvider(settings)
    except ProviderUnavailable as exc:
        logger.error("PayPal nicht konfiguriert: %s", exc)
        raise HTTPException(status_code=503, detail="PayPal ist gerade nicht verfügbar.") from exc


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Was du sagst, wenn dein Kind nicht mehr zur Schule geht — Checkout", docs_url=None, redoc_url=None)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "price": settings.price,
            "currency": settings.currency,
            "stripe": bool(settings.stripe_secret_key),
            "paypal": bool(settings.paypal_client_id and settings.paypal_client_secret),
            "downloads": bool(settings.download_secret),
            "email": settings.email_configured,
            # Öffentliche Domain: daran hängen Stripe-Rücksprung und Download-Links.
            "base_url": settings.base_url,
            # Fehlen Produktdateien im Deployment, merkt es sonst erst der Käufer nach der Zahlung.
            "files": all(
                (Path(settings.product_dir) / name).is_file()
                and (Path(settings.product_dir) / name).stat().st_size > 10_000
                for name, _ in PRODUCT_FILES.values()
            ),
        }

    @app.get("/api/config")
    def config() -> dict[str, Any]:
        return {
            "mock_mode": False,
            "stripe_publishable_key": settings.stripe_publishable_key,
            "paypal_client_id": settings.paypal_client_id,
            "price": settings.price,
            "currency": settings.currency,
            "guarantee_days": settings.guarantee_days,
            "provider": "stripe+paypal",
            "email": settings.email_configured,
        }

    @app.post("/api/checkout/stripe")
    def checkout_stripe(payload: CheckoutRequest) -> dict[str, Any]:
        _require_consents(payload.consents)
        email = str(payload.email) if payload.email else ""
        reference = "ORD-" + secrets.token_hex(8).upper()
        provider = _stripe_provider(settings)
        try:
            session = provider.create_session(
                {
                    "id": reference,
                    "email": email,
                    "metadata": {
                        "consents": _consent_record(payload.consents),
                        "agb_version": AGB_VERSION,
                        "price_cents": str(settings.price_cents),
                    },
                }
            )
        except ProviderError as exc:
            raise _provider_failure(
                exc, "Die Zahlung konnte nicht gestartet werden. Bitte versuche es erneut oder schreib mir."
            ) from exc
        return {"order_id": reference, "checkout_url": session["url"], "mock": False}

    @app.post("/api/checkout/paypal")
    def checkout_paypal(payload: CheckoutRequest) -> dict[str, Any]:
        _require_consents(payload.consents)
        reference = "ORD-" + secrets.token_hex(8).upper()
        provider = _paypal_provider(settings)
        try:
            order = provider.create_order(
                {"id": reference, "custom_id": _consent_record(payload.consents)}
            )
        except ProviderError as exc:
            raise _provider_failure(
                exc, "PayPal konnte nicht gestartet werden. Bitte versuche es erneut oder zahle mit Karte."
            ) from exc
        return {
            "order_id": order["id"],
            "paypal_order_id": order["id"],
            "approve_url": order.get("approve_url") or "",
            "mock": False,
        }

    @app.post("/api/checkout/paypal/capture")
    def capture_paypal(payload: CaptureRequest) -> dict[str, Any]:
        provider = _paypal_provider(settings)
        captured = False
        raw: dict[str, Any] = {}
        try:
            capture = provider.capture_order(payload.paypal_order_id)
            captured = True
            raw = capture.get("raw") or {}
            units = raw.get("purchase_units") or []
            custom_id = (units[0].get("custom_id") if units else "") or ""
        except ProviderError as exc:
            # Doppelklick, Verbindungsabbruch oder Wiederholung: War die Bestellung schon
            # abgeschlossen, ist sie bezahlt und der Kunde bekommt seine Downloads.
            try:
                existing = provider.retrieve_order(payload.paypal_order_id)
            except ProviderError:
                existing = {}
            if existing.get("status") != "COMPLETED":
                raise _provider_failure(
                    exc,
                    "Die PayPal-Zahlung konnte nicht abgeschlossen werden. Wurde dein PayPal-Konto belastet, "
                    "schreib mir mit der Bestellnummer, dann klären wir das sofort.",
                ) from exc
            custom_id = existing.get("custom_id") or ""
        if not custom_id.startswith(CONSENT_PREFIX):
            raise HTTPException(status_code=400, detail="Bestellung gehört nicht zu diesem Checkout.")
        if captured and settings.email_configured:
            payer_email = ((raw.get("payer") or {}).get("email_address") or "")
            if not payer_email:
                try:
                    payer_email = provider.retrieve_order(payload.paypal_order_id).get("email") or ""
                except ProviderError as exc:
                    logger.warning("PayPal: E-Mail-Adresse konnte nicht geladen werden: %s", exc)
            _send_purchase_email(
                settings,
                provider="paypal",
                reference=payload.paypal_order_id,
                email=payer_email,
            )
        return {
            "order_id": payload.paypal_order_id,
            "status": "paid",
            "redirect": f"/success.html?order_id={payload.paypal_order_id}",
        }

    @app.get("/api/orders/verify")
    def verify_order(order_id: str | None = None, session_id: str | None = None) -> dict[str, Any]:
        if session_id:
            provider = _stripe_provider(settings)
            try:
                session = provider.retrieve_session(session_id)
            except ProviderError as exc:
                raise _provider_failure(
                    exc, "Die Zahlung konnte nicht geprüft werden. Bitte lade die Seite neu oder schreib mir."
                ) from exc
            if session.get("payment_status") == "paid":
                paid = _paid_order(
                    settings,
                    "stripe",
                    session_id,
                    session.get("email") or "",
                    session.get("amount") or settings.price,
                    session.get("currency") or settings.currency,
                )
                _send_email_once_for_stripe(settings, session)
                return paid
            return {
                "id": session_id,
                "status": "failed" if session.get("status") == "expired" else "pending",
                "email": session.get("email") or "",
                "amount": session.get("amount") or settings.price,
                "currency": session.get("currency") or settings.currency,
                "paid": False,
                "downloads": [],
            }
        if order_id:
            provider = _paypal_provider(settings)
            try:
                order = provider.retrieve_order(order_id)
            except ProviderError as exc:
                raise _provider_failure(
                    exc, "Die Zahlung konnte nicht geprüft werden. Bitte lade die Seite neu oder schreib mir."
                ) from exc
            if not (order.get("custom_id") or "").startswith(CONSENT_PREFIX):
                raise HTTPException(status_code=404, detail="Bestellung nicht gefunden.")
            amount = order.get("amount") or settings.price
            currency = order.get("currency") or settings.currency
            if order.get("status") == "COMPLETED":
                return _paid_order(
                    settings,
                    "paypal",
                    order_id,
                    order.get("email") or "",
                    amount,
                    currency,
                )
            return {
                "id": order_id,
                "status": "pending",
                "email": order.get("email") or "",
                "amount": amount,
                "currency": currency,
                "paid": False,
                "downloads": [],
            }
        raise HTTPException(status_code=400, detail="Bestellung fehlt.")

    @app.post("/webhooks/stripe")
    async def stripe_webhook(request: Request) -> JSONResponse:
        """Fallback for customers who close the success page before it verifies."""
        payload = await request.body()
        signature = request.headers.get("stripe-signature")
        try:
            event = _stripe_provider(settings).verify_webhook(payload, signature)
        except ProviderUnavailable as exc:
            logger.error("Stripe-Webhook ist nicht konfiguriert: %s", exc)
            raise HTTPException(status_code=503, detail="Stripe-Webhook ist nicht konfiguriert.") from exc
        except ProviderError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if event.get("type") in {
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
        }:
            session = (event.get("data") or {}).get("object") or {}
            session_id = session.get("id")
            if session_id:
                try:
                    full = _stripe_provider(settings).retrieve_session(session_id)
                except (ProviderError, HTTPException) as exc:
                    logger.error("Stripe-Webhook: Session %s nicht ladbar: %s", session_id, exc)
                    raise HTTPException(
                        status_code=502,
                        detail="Stripe-Session konnte nicht geladen werden.",
                    ) from exc
                if full.get("payment_status") == "paid":
                    sent = _send_email_once_for_stripe(settings, full)
                    if settings.email_configured and full.get("email") and not sent:
                        # Stripe soll erneut zustellen, damit die Buchmail nicht verloren geht.
                        raise HTTPException(
                            status_code=500,
                            detail="Buchmail konnte nicht gesendet werden.",
                        )
        return JSONResponse({"received": True})

    @app.get("/api/download/{token}/{kind}")
    def download(token: str, kind: str) -> FileResponse:
        read_download_token(settings, token)
        if kind not in PRODUCT_FILES:
            raise HTTPException(status_code=404, detail="Unbekannte Datei.")
        filename, media_type = PRODUCT_FILES[kind]
        path = Path(settings.product_dir) / filename
        if not path.exists():
            raise HTTPException(status_code=503, detail="Produktdatei fehlt.")
        return FileResponse(path, media_type=media_type, filename=filename)

    @app.post("/api/widerruf")
    def widerruf(payload: WiderrufRequest) -> dict[str, Any]:
        """Elektronische Widerrufsfunktion (§ 356a BGB).

        Bestätigt den Eingang sofort auf dem Bildschirm und — wenn SMTP
        konfiguriert ist — per E-Mail an die Verbraucherin (Inhalt, Datum,
        Uhrzeit) sowie als Kopie an den Support.
        """
        name = (payload.name or "").strip()
        if not name or not payload.confirm:
            raise HTTPException(
                status_code=400,
                detail="Bitte gib deinen Namen ein und bestätige den Widerruf.",
            )
        reference = "WDR-" + secrets.token_hex(6).upper()
        received_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        order_id = (payload.order_id or "").strip()
        note = (payload.message or "").strip()[:2000]
        email_sent = False
        if settings.email_configured:
            email_sent = send_widerruf_email(
                settings,
                str(payload.email),
                name=name,
                order_id=order_id,
                note=note,
                reference=reference,
                received_at=received_at,
                confirmation=True,
            )
            if settings.support_email:
                send_widerruf_email(
                    settings,
                    settings.support_email,
                    name=name,
                    order_id=order_id,
                    note=note,
                    reference=reference,
                    received_at=received_at,
                    confirmation=False,
                )
        logger.info("Widerruf eingegangen: %s", reference)
        return {
            "ok": True,
            "reference": reference,
            "received_at": received_at,
            "email_sent": email_sent,
        }

    # Statische Seite zuletzt: API-Routen haben Vorrang, Vercel promotet die
    # Dateien in den CDN.
    app.frontend("/", directory=str(settings.landing_dir), fallback="auto")
    return app


app = create_app()
