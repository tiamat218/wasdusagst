"""Checkout service: Stripe Checkout + PayPal Orders v2.

Run (mock mode, no keys):
    MOCK_MODE=1 python -m uvicorn checkout.app:app --port 8900

Run (live/test keys):
    cp checkout/.env.example checkout/.env
    # fill keys, set MOCK_MODE=0
    python -m uvicorn checkout.app:app --port 8900
"""
from __future__ import annotations

import logging
import secrets as _secrets
from datetime import datetime, timezone as _dt_timezone
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr

from checkout.config import Settings, get_settings
from checkout.emailer import send_book_email, send_widerruf_email
from checkout.providers import (
    PayPalProvider,
    ProviderError,
    ProviderUnavailable,
    StripeProvider,
)
from checkout.store import OrderStore

LOGGER = logging.getLogger("checkout")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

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
    email: EmailStr | None = None
    consents: Consents


class CaptureRequest(BaseModel):
    order_id: str
    paypal_order_id: str


class MockPayRequest(BaseModel):
    order_id: str


class WiderrufRequest(BaseModel):
    """Elektronische Widerrufsfunktion (§ 356a BGB)."""

    name: str
    email: EmailStr
    order_id: str | None = None
    message: str | None = None
    confirm: bool = False


def _require_consents(consents: Consents) -> None:
    if not (consents.agb and consents.digital and consents.health):
        raise HTTPException(
            status_code=400,
            detail=(
                "Bitte bestätige AGB/Widerruf, die sofortige Ausführung und die "
                "Einwilligung zur Verarbeitung der Bestelldaten."
            ),
        )


def _downloads(settings: Settings, order: dict[str, Any]) -> list[dict[str, str]]:
    if not order.get("download_token"):
        return []
    base = settings.base_url
    token = order["download_token"]
    items = [
        ("ebook-pdf", "Buch (PDF)"),
        ("ebook-epub", "Buch (EPUB)"),
        ("vorlagen-pdf", "Die 15 Vorlagen zum Ausdrucken (PDF)"),
        ("notfallkarte-pdf", "Notfallkarte (PDF)"),
        ("7-tage-pdf", "Der 7-Tage-Start (PDF)"),
    ]
    return [
        {"label": label, "url": f"{base}/api/download/{token}/{kind}", "kind": kind}
        for kind, label in items
        if kind in PRODUCT_FILES
    ]


def _public_order(settings: Settings, order: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": order["id"],
        "status": order["status"],
        "email": order["email"],
        "amount": f"{order['amount_cents'] / 100:.2f}",
        "currency": order["currency"],
        "paid": order["status"] == "paid",
        "downloads": _downloads(settings, order) if order["status"] == "paid" else [],
    }


def _send_email(settings: Settings, order: dict[str, Any]) -> None:
    send_book_email(
        settings,
        order["email"],
        _downloads(settings, order),
        reference=order["id"],
    )


def create_app(settings: Settings | None = None, store: OrderStore | None = None) -> FastAPI:
    settings = settings or get_settings()
    store = store or OrderStore(settings.db_path)
    app = FastAPI(title="Was du sagst, wenn dein Kind nicht mehr zur Schule geht — Checkout", docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.store = store

    def stripe_provider() -> StripeProvider:
        try:
            return StripeProvider(settings)
        except ProviderUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    def paypal_provider() -> PayPalProvider:
        try:
            return PayPalProvider(settings)
        except ProviderUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "mock_mode": settings.mock_mode, "provider": "stripe+paypal"}

    @app.get("/api/config")
    def config() -> dict[str, Any]:
        return {
            "mock_mode": settings.mock_mode,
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
        order = store.create_order(
            provider="stripe",
            email=str(payload.email or "kunde@example.invalid"),
            amount_cents=settings.price_cents,
            currency=settings.currency,
            consents=payload.consents.model_dump(),
        )
        if settings.mock_mode:
            return {
                "order_id": order["id"],
                "checkout_url": f"/mock-pay.html?order_id={order['id']}&provider=stripe",
                "mock": True,
            }
        session = stripe_provider().create_session(order)
        store.set_provider_id(order["id"], session["id"])
        return {"order_id": order["id"], "checkout_url": session["url"], "mock": False}

    @app.post("/api/checkout/paypal")
    def checkout_paypal(payload: CheckoutRequest) -> dict[str, Any]:
        _require_consents(payload.consents)
        order = store.create_order(
            provider="paypal",
            email=str(payload.email or "kunde@example.invalid"),
            amount_cents=settings.price_cents,
            currency=settings.currency,
            consents=payload.consents.model_dump(),
        )
        if settings.mock_mode:
            return {
                "order_id": order["id"],
                "paypal_order_id": f"MOCK-PAYPAL-{order['id']}",
                "mock": True,
            }
        paypal_order = paypal_provider().create_order(order)
        store.set_provider_id(order["id"], paypal_order["id"])
        return {
            "order_id": order["id"],
            "paypal_order_id": paypal_order["id"],
            "mock": False,
        }

    @app.post("/api/checkout/paypal/capture")
    def capture_paypal(payload: CaptureRequest, background: BackgroundTasks) -> dict[str, Any]:
        order = store.get(payload.order_id)
        if not order or order["provider"] != "paypal":
            raise HTTPException(status_code=404, detail="Bestellung nicht gefunden.")
        if order["status"] == "paid":
            return {"order_id": order["id"], "status": "paid", "redirect": f"/success.html?order_id={order['id']}"}
        if settings.mock_mode:
            raise HTTPException(status_code=400, detail="Im Mock-Modus /api/mock/pay verwenden.")
        if order.get("provider_id") and order["provider_id"] != payload.paypal_order_id:
            raise HTTPException(status_code=400, detail="PayPal-Order passt nicht zur Bestellung.")
        try:
            capture = paypal_provider().capture_order(payload.paypal_order_id)
        except ProviderError as exc:
            store.mark_failed(order["id"])
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        paid = store.mark_paid(order["id"], provider_id=payload.paypal_order_id, raw=str(capture.get("raw")))
        background.add_task(_send_email, settings, paid)
        return {
            "order_id": paid["id"],
            "status": "paid",
            "redirect": f"/success.html?order_id={paid['id']}",
        }

    @app.get("/api/orders/verify")
    def verify_order(order_id: str | None = None, session_id: str | None = None) -> dict[str, Any]:
        order = store.get(order_id) if order_id else None
        if not order and session_id:
            try:
                session = stripe_provider().retrieve_session(session_id)
            except ProviderError as exc:
                raise HTTPException(status_code=502, detail=str(exc)) from exc
            if session.get("order_id"):
                order = store.get(session["order_id"])
        if not order:
            raise HTTPException(status_code=404, detail="Bestellung nicht gefunden.")
        if order["status"] != "paid" and session_id and order["provider"] == "stripe":
            try:
                session = stripe_provider().retrieve_session(session_id)
            except ProviderError as exc:
                raise HTTPException(status_code=502, detail=str(exc)) from exc
            if session.get("order_id") != order["id"]:
                raise HTTPException(status_code=400, detail="Session passt nicht zur Bestellung.")
            if session.get("payment_status") == "paid":
                order = store.mark_paid(order["id"], provider_id=session["id"])
                _send_email(settings, order)
        return _public_order(settings, order)

    @app.get("/api/download/{token}/{kind}")
    def download(token: str, kind: str) -> FileResponse:
        order = store.get_by_token(token)
        if not order or order["status"] != "paid":
            raise HTTPException(status_code=403, detail="Download nicht freigeschaltet.")
        if kind not in PRODUCT_FILES:
            raise HTTPException(status_code=404, detail="Unbekannte Datei.")
        filename, media_type = PRODUCT_FILES[kind]
        path = Path(settings.product_dir) / filename
        if not path.exists():
            raise HTTPException(status_code=503, detail="Produktdatei fehlt. Bitte Build ausführen.")
        return FileResponse(path, media_type=media_type, filename=filename)

    @app.post("/api/mock/pay")
    def mock_pay(payload: MockPayRequest, background: BackgroundTasks) -> dict[str, Any]:
        if not settings.mock_mode:
            raise HTTPException(status_code=404, detail="Nicht verfügbar.")
        order = store.get(payload.order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Bestellung nicht gefunden.")
        paid = store.mark_paid(order["id"], provider_id=order.get("provider_id") or "MOCK")
        background.add_task(_send_email, settings, paid)
        return {"order_id": paid["id"], "status": "paid", "redirect": f"/success.html?order_id={paid['id']}"}

    @app.post("/webhooks/stripe")
    async def stripe_webhook(request: Request, background: BackgroundTasks) -> JSONResponse:
        payload = await request.body()
        signature = request.headers.get("stripe-signature")
        try:
            event = stripe_provider().verify_webhook(payload, signature)
        except ProviderError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        event_type = event.get("type")
        if event_type in {"checkout.session.completed", "checkout.session.async_payment_succeeded"}:
            session = event["data"]["object"]
            order_id = (session.get("metadata") or {}).get("order_id") or session.get("client_reference_id")
            if order_id:
                try:
                    paid = store.mark_paid(order_id, provider_id=session.get("id"), raw=str(event))
                    background.add_task(_send_email, settings, paid)
                except KeyError:
                    LOGGER.warning("Stripe-Webhook: Bestellung %s unbekannt", order_id)
        return JSONResponse({"received": True})

    @app.post("/webhooks/paypal")
    async def paypal_webhook(request: Request, background: BackgroundTasks) -> JSONResponse:
        event = await request.json()
        headers = {key.lower(): value for key, value in request.headers.items()}
        try:
            valid = paypal_provider().verify_webhook(headers, event)
        except ProviderError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not valid:
            raise HTTPException(status_code=400, detail="PayPal-Webhook ungültig.")
        if event.get("event_type") == "PAYMENT.CAPTURE.COMPLETED":
            resource = event.get("resource", {})
            related = (resource.get("supplementary_data") or {}).get("related_ids") or {}
            order_id = resource.get("custom_id")
            order = store.get(order_id) if order_id else None
            if not order and related.get("order_id"):
                # Fallback: PayPal order id was stored as provider_id at creation.
                order = store.get_by_provider_id("paypal", related["order_id"])
            if order:
                paid = store.mark_paid(order["id"], provider_id=resource.get("id"), raw=str(event))
                background.add_task(_send_email, settings, paid)
            else:
                LOGGER.warning("PayPal-Webhook: Bestellung unbekannt (%s)", order_id or related)
        return JSONResponse({"received": True})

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
        reference = "WDR-" + _secrets.token_hex(6).upper()
        received_at = datetime.now(_dt_timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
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
        LOGGER.info("Widerruf eingegangen: %s", reference)
        return {
            "ok": True,
            "reference": reference,
            "received_at": received_at,
            "email_sent": email_sent,
        }

    # Static site last: API and webhook routes take precedence.
    app.mount("/", StaticFiles(directory=str(settings.landing_dir), html=True), name="landingpage")
    return app


app = create_app()
