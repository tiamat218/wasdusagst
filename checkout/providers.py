"""Stripe Checkout and PayPal Orders v2 providers."""
from __future__ import annotations

import time
from typing import Any

import httpx
import stripe

from checkout.config import Settings


class ProviderError(RuntimeError):
    pass


class ProviderUnavailable(ProviderError):
    pass


class StripeProvider:
    def __init__(self, settings: Settings) -> None:
        if not settings.stripe_secret_key:
            raise ProviderUnavailable("STRIPE_SECRET_KEY fehlt.")
        stripe.api_key = settings.stripe_secret_key
        self.settings = settings

    def create_session(self, order: dict[str, Any]) -> dict[str, Any]:
        metadata = {"order_id": order["id"]}
        metadata.update(order.get("metadata") or {})
        try:
            email_args = {"customer_email": order["email"]} if order.get("email") else {}
            session = stripe.checkout.Session.create(
                mode="payment",
                **email_args,
                client_reference_id=order["id"],
                metadata=metadata,
                payment_intent_data={"metadata": metadata},
                line_items=[
                    {
                        "price_data": {
                            "currency": self.settings.currency.lower(),
                            "unit_amount": self.settings.price_cents,
                            "product_data": {
                                "name": self.settings.product_name,
                                "description": self.settings.product_description,
                            },
                        },
                        "quantity": 1,
                    }
                ],
                success_url=(
                    f"{self.settings.base_url}/success.html"
                    f"?order_id={order['id']}&session_id={{CHECKOUT_SESSION_ID}}"
                ),
                cancel_url=f"{self.settings.base_url}/cancel.html?order_id={order['id']}",
                locale="de",
                billing_address_collection="auto",
                # Zahlungsmethoden kommen aus den Stripe-Dashboard-Einstellungen
                # (Karte, Apple Pay, Google Pay u. a.); payment_method_types ist
                # in der aktuellen Stripe-API nicht mehr erlaubt.
                allow_promotion_codes=False,
                # Wir sind Verkäufer (AGB/Impressum): Stripe Managed Payments (Stripe als
                # Merchant of Record) ist standardmäßig aktiv und wird hier abgeschaltet.
                managed_payments={"enabled": False},
                custom_text={
                    "submit": {
                        "message": (
                            "Sofortiger Download nach der Zahlung. "
                            f"{self.settings.guarantee_days} Tage Geld-zurück-Garantie."
                        )
                    }
                },
                idempotency_key=f"order-{order['id']}",
            )
        except stripe.StripeError as exc:
            raise ProviderError(str(exc)) from exc
        return {"id": session.id, "url": session.url}

    def retrieve_session(self, session_id: str) -> dict[str, Any]:
        try:
            session = stripe.checkout.Session.retrieve(session_id)
        except stripe.StripeError as exc:
            raise ProviderError(str(exc)) from exc
        # Stripe-Objekte werfen AttributeError bei fehlenden Feldern (vor der Zahlung fehlen
        # customer_details/customer_email). Deshalb in ein normales dict umwandeln.
        try:
            data = session.to_dict()
            details = data.get("customer_details") or {}
            metadata = data.get("metadata") or {}
            return {
                "id": data.get("id") or session_id,
                "payment_status": data.get("payment_status"),
                "status": data.get("status"),
                "order_id": metadata.get("order_id") or data.get("client_reference_id"),
                "email": details.get("email") or data.get("customer_email") or "",
                "amount": f"{(data.get('amount_total') or 0) / 100:.2f}",
                "currency": (data.get("currency") or self.settings.currency).upper(),
                "metadata": metadata,
            }
        except (AttributeError, KeyError, TypeError) as exc:
            raise ProviderError(f"Unerwartete Stripe-Antwort: {exc}") from exc

    def mark_email_sent(self, session_id: str) -> None:
        """Remember that the book mail was sent, so reloads do not send it again."""
        try:
            stripe.checkout.Session.modify(session_id, metadata={"email_sent": "1"})
        except stripe.StripeError as exc:
            raise ProviderError(str(exc)) from exc

    def verify_webhook(self, payload: bytes, signature: str | None) -> dict[str, Any]:
        if not self.settings.stripe_webhook_secret:
            raise ProviderUnavailable("STRIPE_WEBHOOK_SECRET fehlt.")
        if not signature:
            raise ProviderError("Stripe-Signatur fehlt.")
        try:
            event = stripe.Webhook.construct_event(
                payload, signature, self.settings.stripe_webhook_secret
            )
        except (ValueError, stripe.SignatureVerificationError) as exc:
            raise ProviderError("Stripe-Webhook-Signatur ungültig.") from exc
        return event


class PayPalProvider:
    def __init__(self, settings: Settings) -> None:
        if not settings.paypal_client_id or not settings.paypal_client_secret:
            raise ProviderUnavailable("PAYPAL_CLIENT_ID/PAYPAL_CLIENT_SECRET fehlen.")
        self.settings = settings
        self.base = settings.paypal_base
        self._token: str | None = None
        self._token_expires = 0.0

    def _access_token(self) -> str:
        if self._token and time.time() < self._token_expires - 30:
            return self._token
        try:
            response = httpx.post(
                f"{self.base}/v1/oauth2/token",
                auth=(self.settings.paypal_client_id, self.settings.paypal_client_secret),
                data={"grant_type": "client_credentials"},
                timeout=20,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderError(f"PayPal-Authentifizierung fehlgeschlagen: {exc}") from exc
        payload = response.json()
        self._token = payload["access_token"]
        self._token_expires = time.time() + int(payload.get("expires_in", 3000))
        return self._token

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._access_token()}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def create_order(self, order: dict[str, Any]) -> dict[str, Any]:
        body = {
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "reference_id": order["id"],
                    "custom_id": order.get("custom_id") or order["id"],
                    "description": self.settings.product_description,
                    "amount": {
                        "currency_code": self.settings.currency,
                        "value": self.settings.price,
                    },
                }
            ],
            "application_context": {
                "brand_name": "Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
                "locale": "de-DE",
                "shipping_preference": "NO_SHIPPING",
                "user_action": "PAY_NOW",
                # Eigener Button (Redirect-Flow): nach der Freigabe schickt PayPal den
                # Käufer mit ?token=…&PayerID=… auf success.html zurück.
                "return_url": f"{self.settings.base_url}/success.html?pp=1",
                "cancel_url": f"{self.settings.base_url}/checkout.html?canceled=1",
            },
        }
        try:
            response = httpx.post(
                f"{self.base}/v2/checkout/orders",
                headers=self._headers(),
                json=body,
                timeout=30,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderError(f"PayPal-Order fehlgeschlagen: {exc}") from exc
        payload = response.json()
        approve_url = ""
        for link in payload.get("links") or []:
            if link.get("rel") == "approve":
                approve_url = link.get("href") or ""
                break
        return {"id": payload["id"], "status": payload.get("status"), "approve_url": approve_url}

    def capture_order(self, paypal_order_id: str) -> dict[str, Any]:
        try:
            response = httpx.post(
                f"{self.base}/v2/checkout/orders/{paypal_order_id}/capture",
                headers=self._headers(),
                timeout=30,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderError(f"PayPal-Capture fehlgeschlagen: {exc}") from exc
        payload = response.json()
        status = payload.get("status")
        if status != "COMPLETED":
            raise ProviderError(f"PayPal-Zahlung nicht abgeschlossen (Status: {status}).")
        capture_id = None
        for unit in payload.get("purchase_units", []):
            for capture in (unit.get("payments") or {}).get("captures", []):
                if capture.get("status") == "COMPLETED":
                    capture_id = capture.get("id")
        return {"id": capture_id or paypal_order_id, "status": status, "raw": payload}

    def retrieve_order(self, paypal_order_id: str) -> dict[str, Any]:
        try:
            response = httpx.get(
                f"{self.base}/v2/checkout/orders/{paypal_order_id}",
                headers=self._headers(),
                timeout=20,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderError(f"PayPal-Order konnte nicht geladen werden: {exc}") from exc
        payload = response.json()
        units = payload.get("purchase_units") or []
        unit = units[0] if units else {}
        amount = unit.get("amount") or {}
        captures = []
        for payment in (unit.get("payments") or {}).get("captures", []):
            captures.append(payment)
        return {
            "id": payload.get("id"),
            "status": payload.get("status"),
            "custom_id": unit.get("custom_id"),
            "amount": amount.get("value"),
            "currency": amount.get("currency_code"),
            "email": (payload.get("payer") or {}).get("email_address"),
            "captures": captures,
        }

    def verify_webhook(self, headers: dict[str, str], event: dict[str, Any]) -> bool:
        if not self.settings.paypal_webhook_id:
            raise ProviderUnavailable("PAYPAL_WEBHOOK_ID fehlt.")
        required = {
            "paypal-transmission-id": headers.get("paypal-transmission-id"),
            "paypal-transmission-time": headers.get("paypal-transmission-time"),
            "paypal-transmission-sig": headers.get("paypal-transmission-sig"),
            "paypal-cert-url": headers.get("paypal-cert-url"),
            "paypal-auth-algo": headers.get("paypal-auth-algo"),
        }
        if not all(required.values()):
            raise ProviderError("PayPal-Webhook-Header unvollständig.")
        body = {
            "auth_algo": required["paypal-auth-algo"],
            "cert_url": required["paypal-cert-url"],
            "transmission_id": required["paypal-transmission-id"],
            "transmission_sig": required["paypal-transmission-sig"],
            "transmission_time": required["paypal-transmission-time"],
            "webhook_id": self.settings.paypal_webhook_id,
            "webhook_event": event,
        }
        try:
            response = httpx.post(
                f"{self.base}/v1/notifications/verify-webhook-signature",
                headers=self._headers(),
                json=body,
                timeout=30,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ProviderError(f"PayPal-Webhook-Prüfung fehlgeschlagen: {exc}") from exc
        return response.json().get("verification_status") == "SUCCESS"
