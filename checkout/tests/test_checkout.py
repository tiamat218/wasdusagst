"""Tests for the checkout service in mock mode."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlparse

from fastapi.testclient import TestClient

from checkout.app import create_app
from checkout.config import Settings
from checkout.providers import PayPalProvider, ProviderUnavailable, StripeProvider
from checkout.store import OrderStore

ROOT = Path(__file__).resolve().parents[2]
CONSENTS = {"agb": True, "digital": True, "health": True}


class CheckoutFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        products = root / "products"
        products.mkdir()
        for name, payload in (
            ("was-du-sagst-ebook.pdf", b"%PDF-1.4 ebook"),
            ("was-du-sagst-ebook.epub", b"PK epub"),
            ("was-du-sagst-vorlagen.pdf", b"%PDF-1.4 vorlagen"),
            ("was-du-sagst-notfallkarte.pdf", b"%PDF-1.4 notfall"),
            ("was-du-sagst-7-tage.pdf", b"%PDF-1.4 7tage"),
        ):
            (products / name).write_bytes(payload)
        self.settings = Settings(
            base_url="http://testserver",
            mock_mode=True,
            db_path=root / "orders.db",
            product_dir=products,
            landing_dir=ROOT / "landingpage",
        )
        self.app = create_app(self.settings, OrderStore(self.settings.db_path))
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def payload(self, email: str = "test@example.com") -> dict:
        return {"email": email, "consents": CONSENTS}

    def test_config(self) -> None:
        response = self.client.get("/api/config")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["mock_mode"])
        self.assertEqual(data["price"], "24.00")
        self.assertEqual(data["currency"], "EUR")

    def test_price_is_fixed_24_even_with_legacy_env(self) -> None:
        import os
        from unittest.mock import patch

        env = {k: v for k, v in os.environ.items() if k not in ("PRICE_CENTS", "WDS_PRICE_CENTS")}
        env["PRICE_CENTS"] = "2800"
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(Settings().price_cents, 2400)

    def test_missing_consent_is_rejected(self) -> None:
        response = self.client.post(
            "/api/checkout/stripe",
            json={"email": "test@example.com", "consents": {"agb": True, "digital": False, "health": True}},
        )
        self.assertEqual(response.status_code, 400)

    def test_stripe_mock_flow(self) -> None:
        created = self.client.post("/api/checkout/stripe", json=self.payload()).json()
        self.assertTrue(created["mock"])
        self.assertTrue(created["checkout_url"].startswith("/mock-pay.html"))
        order_id = created["order_id"]

        paid = self.client.post("/api/mock/pay", json={"order_id": order_id})
        self.assertEqual(paid.status_code, 200)
        self.assertEqual(paid.json()["status"], "paid")

        verified = self.client.get(f"/api/orders/verify?order_id={order_id}")
        self.assertEqual(verified.status_code, 200)
        data = verified.json()
        self.assertTrue(data["paid"])
        self.assertEqual(len(data["downloads"]), 5)

        path = urlparse(data["downloads"][0]["url"]).path
        download = self.client.get(path)
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.content, b"%PDF-1.4 ebook")

    def test_paypal_mock_flow(self) -> None:
        created = self.client.post("/api/checkout/paypal", json=self.payload("paypal@example.com")).json()
        self.assertIn("paypal_order_id", created)
        self.client.post("/api/mock/pay", json={"order_id": created["order_id"]})
        verified = self.client.get(f"/api/orders/verify?order_id={created['order_id']}").json()
        self.assertTrue(verified["paid"])

    def test_download_requires_payment(self) -> None:
        created = self.client.post("/api/checkout/stripe", json=self.payload()).json()
        # A created order has no token yet; a random token must not work.
        response = self.client.get("/api/download/not-a-token/ebook-pdf")
        self.assertEqual(response.status_code, 403)
        self.assertIn("nicht freigeschaltet", response.json()["detail"])
        self.assertTrue(created["order_id"])

    def test_mock_pay_hidden_when_disabled(self) -> None:
        settings = Settings(
            base_url="http://testserver",
            mock_mode=False,
            db_path=self.settings.db_path,
            product_dir=self.settings.product_dir,
            landing_dir=self.settings.landing_dir,
        )
        app = create_app(settings, OrderStore(settings.db_path))
        with TestClient(app) as client:
            response = client.post("/api/mock/pay", json={"order_id": "x"})
            self.assertEqual(response.status_code, 404)

    def test_providers_require_keys(self) -> None:
        empty = Settings(
            base_url="http://testserver",
            mock_mode=False,
            db_path=self.settings.db_path,
            product_dir=self.settings.product_dir,
            landing_dir=self.settings.landing_dir,
        )
        with self.assertRaises(ProviderUnavailable):
            StripeProvider(empty)
        with self.assertRaises(ProviderUnavailable):
            PayPalProvider(empty)

    def test_order_store_is_idempotent(self) -> None:
        store = OrderStore(self.settings.db_path)
        order = store.create_order("stripe", "a@b.de", 1900, "EUR", CONSENTS)
        first = store.mark_paid(order["id"])
        second = store.mark_paid(order["id"])
        self.assertEqual(first["download_token"], second["download_token"])
        self.assertEqual(second["status"], "paid")


class NoMockWebhookTests(unittest.TestCase):
    def test_stripe_webhook_rejects_missing_signature(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings = Settings(
                base_url="http://testserver",
                mock_mode=False,
                stripe_secret_key="sk_test_fake",
                stripe_webhook_secret="whsec_fake",
                db_path=root / "orders.db",
                product_dir=root,
                landing_dir=ROOT / "landingpage",
            )
            app = create_app(settings, OrderStore(settings.db_path))
            with TestClient(app) as client:
                response = client.post("/webhooks/stripe", content=b"{}")
                self.assertEqual(response.status_code, 400)
                self.assertIn("Signatur", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()


class WebhookTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        products = root / "products"
        products.mkdir()
        for name in ("was-du-sagst-ebook.pdf", "was-du-sagst-ebook.epub", "was-du-sagst-vorlagen.pdf", "was-du-sagst-notfallkarte.pdf", "was-du-sagst-7-tage.pdf"):
            (products / name).write_bytes(b"test")
        self.settings = Settings(
            base_url="http://testserver",
            mock_mode=False,
            stripe_secret_key="sk_test_fake",
            stripe_webhook_secret="whsec_fake",
            paypal_client_id="paypal-client",
            paypal_client_secret="paypal-secret",
            paypal_webhook_id="WH-FAKE",
            db_path=root / "orders.db",
            product_dir=products,
            landing_dir=ROOT / "landingpage",
        )
        self.app = create_app(self.settings, OrderStore(self.settings.db_path))
        self.client = TestClient(self.app)
        self.store = self.app.state.store

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def test_stripe_webhook_marks_order_paid(self) -> None:
        from unittest.mock import patch

        order = self.store.create_order("stripe", "a@b.de", 1900, "EUR", CONSENTS)
        event = {
            "type": "checkout.session.completed",
            "data": {"object": {"id": "cs_test", "metadata": {"order_id": order["id"]}}},
        }
        with patch("checkout.app.StripeProvider.verify_webhook", return_value=event):
            response = self.client.post("/webhooks/stripe", content=b"{}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.store.get(order["id"])["status"], "paid")

    def test_paypal_webhook_marks_order_paid(self) -> None:
        from unittest.mock import patch

        order = self.store.create_order("paypal", "a@b.de", 1900, "EUR", CONSENTS)
        event = {
            "event_type": "PAYMENT.CAPTURE.COMPLETED",
            "resource": {"id": "CAP-1", "custom_id": order["id"]},
        }
        with patch("checkout.app.PayPalProvider.verify_webhook", return_value=True):
            response = self.client.post("/webhooks/paypal", json=event)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.store.get(order["id"])["status"], "paid")

    def test_paypal_webhook_falls_back_to_provider_id(self) -> None:
        from unittest.mock import patch

        order = self.store.create_order("paypal", "a@b.de", 1900, "EUR", CONSENTS)
        self.store.set_provider_id(order["id"], "PAYPAL-ORDER-1")
        event = {
            "event_type": "PAYMENT.CAPTURE.COMPLETED",
            "resource": {
                "id": "CAP-2",
                "supplementary_data": {"related_ids": {"order_id": "PAYPAL-ORDER-1"}},
            },
        }
        with patch("checkout.app.PayPalProvider.verify_webhook", return_value=True):
            response = self.client.post("/webhooks/paypal", json=event)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.store.get(order["id"])["status"], "paid")


class ProviderPayloadTests(unittest.TestCase):
    def settings(self) -> Settings:
        return Settings(
            base_url="https://example.test",
            mock_mode=False,
            stripe_secret_key="sk_test_fake",
            stripe_publishable_key="pk_test_fake",
            paypal_client_id="paypal-client",
            paypal_client_secret="paypal-secret",
            paypal_mode="sandbox",
            db_path=Path("unused.db"),
            product_dir=Path("unused"),
            landing_dir=ROOT / "landingpage",
        )

    def test_stripe_session_payload(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch

        provider = StripeProvider(self.settings())
        order = {"id": "ORD-1", "email": "a@b.de"}
        with patch("stripe.checkout.Session.create") as create:
            create.return_value = SimpleNamespace(id="cs_test", url="https://checkout.stripe.test/1")
            result = provider.create_session(order)
        self.assertEqual(result["id"], "cs_test")
        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["client_reference_id"], "ORD-1")
        self.assertEqual(kwargs["metadata"]["order_id"], "ORD-1")
        self.assertEqual(kwargs["line_items"][0]["price_data"]["unit_amount"], 2400)
        self.assertIn("success.html", kwargs["success_url"])
        self.assertIn("cancel.html", kwargs["cancel_url"])

    def test_paypal_order_payload_and_capture(self) -> None:
        from unittest.mock import patch

        class Response:
            def __init__(self, payload):
                self.payload = payload
                self.status_code = 200

            def raise_for_status(self):
                return None

            def json(self):
                return self.payload

        provider = PayPalProvider(self.settings())
        order = {"id": "ORD-2", "email": "a@b.de"}
        token = Response({"access_token": "tok", "expires_in": 3000})
        created = Response(
            {
                "id": "PAY-2",
                "status": "CREATED",
                "links": [
                    {"rel": "self", "href": "https://api-m.sandbox.paypal.com/v2/checkout/orders/PAY-2"},
                    {"rel": "approve", "href": "https://www.sandbox.paypal.com/checkoutnow?token=PAY-2"},
                ],
            }
        )
        captured = Response(
            {
                "id": "PAY-2",
                "status": "COMPLETED",
                "purchase_units": [
                    {"payments": {"captures": [{"id": "CAP-2", "status": "COMPLETED"}]}}
                ],
            }
        )
        with patch("checkout.providers.httpx.post", side_effect=[token, created]) as post:
            result = provider.create_order(order)
        self.assertEqual(result["id"], "PAY-2")
        self.assertEqual(result["approve_url"], "https://www.sandbox.paypal.com/checkoutnow?token=PAY-2")
        payload = post.call_args_list[1].kwargs["json"]
        context = payload["application_context"]
        self.assertEqual(context["return_url"], "https://example.test/success.html?pp=1")
        self.assertEqual(context["cancel_url"], "https://example.test/checkout.html?canceled=1")
        self.assertEqual(payload["purchase_units"][0]["custom_id"], "ORD-2")
        self.assertEqual(payload["purchase_units"][0]["amount"]["value"], "24.00")
        with patch("checkout.providers.httpx.post", side_effect=[captured]):
            capture = provider.capture_order("PAY-2")
        self.assertEqual(capture["status"], "COMPLETED")
        self.assertEqual(capture["id"], "CAP-2")


class StripeSessionShapeTests(unittest.TestCase):
    """Echte Stripe-Objekte statt Mocks: fehlende Felder dürfen nicht zu einem 500 führen."""

    def _provider(self):
        from checkout.config import Settings
        from checkout.providers import StripeProvider

        return StripeProvider(Settings(stripe_secret_key="sk_test_fake", currency="EUR"))

    def _retrieve(self, payload: dict) -> dict:
        import stripe
        from unittest.mock import patch

        session = stripe.checkout.Session.construct_from(payload, "sk_test_fake")
        with patch.object(stripe.checkout.Session, "retrieve", return_value=session):
            return self._provider().retrieve_session("cs_test")

    def test_unpaid_session_without_customer_fields(self) -> None:
        # So liefert Stripe eine frisch angelegte, noch unbezahlte Session (Live-Fehler 500).
        result = self._retrieve(
            {
                "id": "cs_test",
                "object": "checkout.session",
                "payment_status": "unpaid",
                "status": "open",
                "amount_total": 2400,
                "currency": "eur",
                "metadata": {"order_id": "ORD-1"},
            }
        )
        self.assertEqual(result["payment_status"], "unpaid")
        self.assertEqual(result["email"], "")
        self.assertEqual(result["amount"], "24.00")
        self.assertEqual(result["order_id"], "ORD-1")

    def test_paid_session_takes_email_from_customer_details(self) -> None:
        result = self._retrieve(
            {
                "id": "cs_test",
                "object": "checkout.session",
                "payment_status": "paid",
                "status": "complete",
                "amount_total": 2400,
                "currency": "eur",
                "customer_details": {"email": "kunde@example.com"},
                "metadata": {},
                "client_reference_id": "ORD-2",
            }
        )
        self.assertEqual(result["payment_status"], "paid")
        self.assertEqual(result["email"], "kunde@example.com")
        self.assertEqual(result["order_id"], "ORD-2")

    def test_minimal_session_does_not_crash(self) -> None:
        result = self._retrieve({"id": "cs_test", "object": "checkout.session"})
        self.assertEqual(result["amount"], "0.00")
        self.assertEqual(result["currency"], "EUR")


class WiderrufTests(unittest.TestCase):
    """Elektronische Widerrufsfunktion (§ 356a BGB) im Mock-Modus."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.settings = Settings(
            base_url="http://testserver",
            mock_mode=True,
            db_path=root / "orders.db",
            product_dir=root,
            landing_dir=ROOT / "landingpage",
        )
        self.app = create_app(self.settings, OrderStore(self.settings.db_path))
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def test_widerruf_requires_confirmation(self) -> None:
        response = self.client.post(
            "/api/widerruf",
            json={"name": "Erika Muster", "email": "erika@example.com", "confirm": False},
        )
        self.assertEqual(response.status_code, 400)

    def test_widerruf_returns_reference_and_timestamp(self) -> None:
        response = self.client.post(
            "/api/widerruf",
            json={
                "name": "Erika Muster",
                "email": "erika@example.com",
                "order_id": "ORD-123",
                "message": "Ich widerrufe den Kauf.",
                "confirm": True,
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["reference"].startswith("WDR-"))
        self.assertIn("UTC", data["received_at"])
