"""Tests for the Vercel/serverless checkout in app.py (no database)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

import app as serverless
from checkout.config import Settings
from checkout.providers import PayPalProvider, ProviderError, StripeProvider

ROOT = Path(__file__).resolve().parents[2]
CONSENTS = {"agb": True, "digital": True, "health": True}


class ServerlessCheckoutTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.products = root / "products"
        self.products.mkdir()
        for name, payload in (
            ("was-du-sagst-ebook.pdf", b"%PDF-1.4 ebook"),
            ("was-du-sagst-ebook.epub", b"PK epub"),
            ("was-du-sagst-vorlagen.pdf", b"%PDF-1.4 vorlagen"),
            ("was-du-sagst-notfallkarte.pdf", b"%PDF-1.4 notfall"),
            ("was-du-sagst-7-tage.pdf", b"%PDF-1.4 7tage"),
        ):
            (self.products / name).write_bytes(payload)
        self.settings = Settings(
            base_url="http://testserver",
            mock_mode=False,
            price_cents=2400,
            stripe_secret_key="sk_test_fake",
            stripe_publishable_key="pk_test_fake",
            paypal_client_id="paypal-client",
            paypal_client_secret="paypal-secret",
            paypal_mode="sandbox",
            download_secret="test-download-secret",
            download_token_days=30,
            product_dir=self.products,
            landing_dir=ROOT / "landingpage",
            db_path=root / "unused.db",
        )
        self.client = TestClient(serverless.create_app(self.settings))

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def payload(self, email: str = "test@example.com") -> dict:
        return {"email": email, "consents": CONSENTS}

    def test_config_is_serverless(self) -> None:
        response = self.client.get("/api/config")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["mock_mode"])
        self.assertEqual(data["price"], "24.00")
        self.assertEqual(data["currency"], "EUR")

    def test_checkout_requires_all_consents(self) -> None:
        response = self.client.post(
            "/api/checkout/stripe",
            json={"email": "test@example.com", "consents": {"agb": True, "digital": False, "health": True}},
        )
        self.assertEqual(response.status_code, 400)

    def test_stripe_checkout_creates_session(self) -> None:
        with patch.object(
            StripeProvider,
            "create_session",
            return_value={"id": "cs_test", "url": "https://checkout.stripe.test/1"},
        ) as create:
            response = self.client.post("/api/checkout/stripe", json=self.payload())
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["checkout_url"], "https://checkout.stripe.test/1")
        order = create.call_args.args[0]
        self.assertTrue(order["metadata"]["consents"].startswith("WDS-C111-"))

    def test_health_reports_missing_product_files(self) -> None:
        # Die Testdateien sind winzig: Health muss „files: false“ melden, nicht „ok“ vortäuschen.
        data = self.client.get("/api/health").json()
        self.assertIn("files", data)
        self.assertFalse(data["files"])

    def test_health_files_ok_with_real_products(self) -> None:
        real = TestClient(
            serverless.create_app(
                Settings(
                    base_url="http://testserver",
                    mock_mode=False,
                    download_secret="x",
                    product_dir=ROOT / "checkout" / "products",
                    landing_dir=ROOT / "landingpage",
                )
            )
        )
        self.assertTrue(real.get("/api/health").json()["files"])
        real.close()

    def test_provider_errors_are_not_leaked_to_customers(self) -> None:
        with patch.object(
            StripeProvider, "create_session", side_effect=ProviderError("Request req_secret123: boom")
        ):
            response = self.client.post("/api/checkout/stripe", json={"consents": CONSENTS})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("req_secret123", response.text)
        self.assertIn("schreib mir", response.json()["detail"])

    def test_paypal_capture_is_idempotent_when_already_completed(self) -> None:
        completed = {"id": "PAYPAL-1", "status": "COMPLETED", "custom_id": "WDS-C111-x"}
        with patch.object(
            PayPalProvider, "capture_order", side_effect=ProviderError("ORDER_ALREADY_CAPTURED")
        ), patch.object(PayPalProvider, "retrieve_order", return_value=completed):
            response = self.client.post(
                "/api/checkout/paypal/capture",
                json={"order_id": "PAYPAL-1", "paypal_order_id": "PAYPAL-1"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["redirect"], "/success.html?order_id=PAYPAL-1")

    def test_paypal_capture_failure_when_not_completed(self) -> None:
        open_order = {"id": "PAYPAL-2", "status": "APPROVED", "custom_id": "WDS-C111-x"}
        with patch.object(
            PayPalProvider, "capture_order", side_effect=ProviderError("INSTRUMENT_DECLINED")
        ), patch.object(PayPalProvider, "retrieve_order", return_value=open_order):
            response = self.client.post(
                "/api/checkout/paypal/capture",
                json={"order_id": "PAYPAL-2", "paypal_order_id": "PAYPAL-2"},
            )
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("INSTRUMENT_DECLINED", response.text)
        self.assertIn("Bestellnummer", response.json()["detail"])

    def test_paypal_capture_rejects_foreign_orders(self) -> None:
        foreign = {"id": "PAYPAL-3", "status": "COMPLETED", "custom_id": "fremd"}
        with patch.object(
            PayPalProvider, "capture_order", side_effect=ProviderError("x")
        ), patch.object(PayPalProvider, "retrieve_order", return_value=foreign):
            response = self.client.post(
                "/api/checkout/paypal/capture",
                json={"order_id": "PAYPAL-3", "paypal_order_id": "PAYPAL-3"},
            )
        self.assertEqual(response.status_code, 400)

    def test_stripe_checkout_works_without_email(self) -> None:
        """Customers do not type an e-mail: Stripe asks for it on its own page."""
        with patch.object(
            StripeProvider,
            "create_session",
            return_value={"id": "cs_test", "url": "https://checkout.stripe.test/2"},
        ) as create:
            response = self.client.post("/api/checkout/stripe", json={"consents": CONSENTS})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(create.call_args.args[0]["email"], "")

    def test_paypal_checkout_works_without_email(self) -> None:
        with patch.object(
            PayPalProvider,
            "create_order",
            return_value={
                "id": "PAYPAL-9",
                "status": "CREATED",
                "approve_url": "https://www.sandbox.paypal.com/checkoutnow?token=PAYPAL-9",
            },
        ):
            response = self.client.post("/api/checkout/paypal", json={"consents": CONSENTS})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["paypal_order_id"], "PAYPAL-9")
        self.assertEqual(
            response.json()["approve_url"],
            "https://www.sandbox.paypal.com/checkoutnow?token=PAYPAL-9",
        )

    def test_paypal_capture_works_without_order_id(self) -> None:
        """Redirect-Flow: success.html kennt nur PayPals token, nicht unsere Referenz."""
        capture = {
            "id": "CAP-1",
            "status": "COMPLETED",
            "raw": {
                "payer": {"email_address": "k@example.com"},
                "purchase_units": [{"custom_id": "WDS-C111-x"}],
            },
        }
        with patch.object(PayPalProvider, "capture_order", return_value=capture):
            response = self.client.post(
                "/api/checkout/paypal/capture", json={"paypal_order_id": "PAYPAL-5"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["redirect"], "/success.html?order_id=PAYPAL-5")

    def test_verify_stripe_paid(self) -> None:
        paid = {
            "id": "cs_test",
            "payment_status": "paid",
            "status": "complete",
            "email": "buyer@example.com",
            "amount": "24.00",
            "currency": "EUR",
        }
        with patch.object(StripeProvider, "retrieve_session", return_value=paid):
            response = self.client.get("/api/orders/verify", params={"session_id": "cs_test"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["paid"])
        self.assertEqual(len(data["downloads"]), 5)
        self.assertIn("/api/download/", data["downloads"][0]["url"])

    def test_verify_stripe_pending(self) -> None:
        pending = {
            "id": "cs_test",
            "payment_status": "unpaid",
            "status": "open",
            "email": "buyer@example.com",
            "amount": "24.00",
            "currency": "EUR",
        }
        with patch.object(StripeProvider, "retrieve_session", return_value=pending):
            response = self.client.get("/api/orders/verify", params={"session_id": "cs_test"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["paid"])

    def test_stripe_webhook_sends_book_mail_once(self) -> None:
        settings = Settings(
            base_url="http://testserver",
            mock_mode=False,
            price_cents=2400,
            stripe_secret_key="sk_test_fake",
            stripe_webhook_secret="whsec_test",
            download_secret="test-download-secret",
            product_dir=self.products,
            landing_dir=ROOT / "landingpage",
            smtp_host="smtp.example.com",
            smtp_from="buch@example.com",
        )
        client = TestClient(serverless.create_app(settings))
        paid = {
            "id": "cs_web",
            "payment_status": "paid",
            "status": "complete",
            "email": "buyer@example.com",
            "amount": "24.00",
            "currency": "EUR",
            "metadata": {},
        }
        already_sent = {**paid, "metadata": {"email_sent": "1"}}
        event = {
            "type": "checkout.session.completed",
            "data": {"object": {"id": "cs_web"}},
        }
        with patch.object(
            StripeProvider, "verify_webhook", return_value=event
        ), patch.object(
            StripeProvider, "retrieve_session", side_effect=[paid, already_sent]
        ), patch.object(
            StripeProvider, "mark_email_sent"
        ) as mark, patch.object(
            serverless, "send_book_email", return_value=True
        ) as send:
            first = client.post(
                "/webhooks/stripe", content=b"{}", headers={"stripe-signature": "sig"}
            )
            second = client.post(
                "/webhooks/stripe", content=b"{}", headers={"stripe-signature": "sig"}
            )
        client.close()
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(mark.call_count, 1)

    def test_paypal_verify_paid(self) -> None:
        order = {
            "id": "PAYPAL-1",
            "status": "COMPLETED",
            "custom_id": "WDS-C111-20261202T213800Z-2026-12-21",
            "amount": "24.00",
            "currency": "EUR",
            "email": "buyer@example.com",
        }
        with patch.object(PayPalProvider, "retrieve_order", return_value=order):
            response = self.client.get("/api/orders/verify", params={"order_id": "PAYPAL-1"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["paid"])

    def test_paypal_verify_rejects_foreign_order(self) -> None:
        order = {
            "id": "PAYPAL-1",
            "status": "COMPLETED",
            "custom_id": "OTHER",
            "amount": "24.00",
            "currency": "EUR",
            "email": "buyer@example.com",
        }
        with patch.object(PayPalProvider, "retrieve_order", return_value=order):
            response = self.client.get("/api/orders/verify", params={"order_id": "PAYPAL-1"})
        self.assertEqual(response.status_code, 404)

    def test_paypal_capture_returns_download_redirect(self) -> None:
        with patch.object(
            PayPalProvider,
            "capture_order",
            return_value={
                "id": "CAPTURE-1",
                "status": "COMPLETED",
                "raw": {
                    "purchase_units": [
                        {"custom_id": "WDS-C111-20261202T213800Z-2026-12-21"}
                    ]
                },
            },
        ):
            response = self.client.post(
                "/api/checkout/paypal/capture",
                json={"order_id": "PAYPAL-1", "paypal_order_id": "PAYPAL-1"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn("success.html", response.json()["redirect"])

    def test_download_rejects_bad_token(self) -> None:
        response = self.client.get("/api/download/not-a-token/ebook-pdf")
        self.assertEqual(response.status_code, 403)

    def test_download_with_valid_token(self) -> None:
        token = serverless.make_download_token(
            self.settings, "stripe", "cs_test"
        )
        response = self.client.get(f"/api/download/{token}/ebook-pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"%PDF-1.4 ebook")

    def test_token_tampering_is_rejected(self) -> None:
        token = serverless.make_download_token(
            self.settings, "stripe", "cs_test"
        )
        body, signature = token.split(".", 1)
        with self.assertRaises(HTTPException):
            serverless.read_download_token(self.settings, body + "." + signature[:-1] + "0")
        with self.assertRaises(HTTPException):
            serverless.read_download_token(self.settings, "broken")


if __name__ == "__main__":
    unittest.main()


class WiderrufServerlessTests(unittest.TestCase):
    """Elektronische Widerrufsfunktion (§ 356a BGB) im serverless Checkout."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.settings = Settings(
            base_url="http://testserver",
            mock_mode=False,
            download_secret="test-download-secret",
            product_dir=root,
            landing_dir=ROOT / "landingpage",
        )
        self.client = TestClient(serverless.create_app(self.settings))

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def test_widerruf_requires_confirmation(self) -> None:
        response = self.client.post(
            "/api/widerruf",
            json={"name": "Erika Muster", "email": "erika@example.com", "confirm": False},
        )
        self.assertEqual(response.status_code, 400)

    def test_widerruf_returns_confirmation_payload(self) -> None:
        response = self.client.post(
            "/api/widerruf",
            json={
                "name": "Erika Muster",
                "email": "erika@example.com",
                "order_id": "ORD-123",
                "message": "Ich widerrufe.",
                "confirm": True,
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["reference"].startswith("WDR-"))
        self.assertIn("UTC", data["received_at"])

    def test_widerruf_sends_confirmation_and_support_copy(self) -> None:
        settings = Settings(
            base_url="http://testserver",
            mock_mode=False,
            download_secret="test-download-secret",
            product_dir=self.settings.product_dir,
            landing_dir=ROOT / "landingpage",
            smtp_host="smtp.example.com",
            smtp_from="buch@example.com",
        )
        client = TestClient(serverless.create_app(settings))
        with patch.object(serverless, "send_widerruf_email", return_value=True) as send:
            response = client.post(
                "/api/widerruf",
                json={"name": "Erika Muster", "email": "erika@example.com", "confirm": True},
            )
        client.close()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(send.call_count, 2)
        first = send.call_args_list[0]
        self.assertEqual(first.args[1], "erika@example.com")
        self.assertTrue(first.kwargs["confirmation"])
