"""Tests for the transactional book e-mail (links only, no attachments)."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from checkout import emailer
from checkout.config import Settings


class FakeSMTP:
    messages: list = []
    starttls_calls = 0
    login_calls = 0

    def __init__(self, host: str, port: int, timeout: int | None = None, context=None) -> None:
        self.host = host
        self.port = port

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def starttls(self, context=None) -> None:
        FakeSMTP.starttls_calls += 1

    def login(self, user: str, password: str) -> None:
        FakeSMTP.login_calls += 1

    def send_message(self, message) -> None:
        FakeSMTP.messages.append(message)


DOWNLOADS = [
    {
        "label": "Buch (PDF)",
        "url": "https://wasdusagst.de/api/download/token/ebook-pdf",
        "kind": "ebook-pdf",
    },
    {
        "label": "Buch (EPUB)",
        "url": "https://wasdusagst.de/api/download/token/ebook-epub",
        "kind": "ebook-epub",
    },
]


class EmailerTests(unittest.TestCase):
    def setUp(self) -> None:
        FakeSMTP.messages = []
        FakeSMTP.starttls_calls = 0
        FakeSMTP.login_calls = 0

    def settings(self) -> Settings:
        return Settings(
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_user="mailer",
            smtp_password="secret",
            smtp_from="Was du sagst <buch@example.com>",
            support_email="hilfe@example.com",
            download_token_days=30,
            guarantee_days=30,
            product_dir="unused",
        )

    def test_sends_download_links_without_attachments(self) -> None:
        with patch.object(emailer.smtplib, "SMTP", FakeSMTP):
            sent = emailer.send_book_email(
                self.settings(),
                "kunde@example.com",
                DOWNLOADS,
                reference="ORD-123",
            )

        self.assertTrue(sent)
        self.assertEqual(FakeSMTP.starttls_calls, 1)
        self.assertEqual(FakeSMTP.login_calls, 1)
        self.assertEqual(len(FakeSMTP.messages), 1)

        message = FakeSMTP.messages[0]
        self.assertEqual(message["Subject"], "Dein Buch ist da — Was du sagst, wenn dein Kind nicht mehr zur Schule geht")
        self.assertEqual(message["To"], "kunde@example.com")
        self.assertEqual(message["Reply-To"], "hilfe@example.com")
        self.assertEqual(message.get_content_type(), "multipart/alternative")

        parts = list(message.iter_parts())
        self.assertTrue(parts)
        self.assertTrue(
            all(part.get_content_disposition() != "attachment" for part in parts)
        )
        plain = message.get_body(preferencelist=("plain",)).get_content()
        self.assertIn(DOWNLOADS[0]["url"], plain)
        self.assertIn(DOWNLOADS[1]["url"], plain)
        self.assertIn("30 Tage gültig", plain)

    def test_skips_when_smtp_is_not_configured(self) -> None:
        settings = Settings(smtp_host="", smtp_from="")
        sent = emailer.send_book_email(settings, "kunde@example.com", DOWNLOADS)
        self.assertFalse(sent)

    def test_skips_without_customer_address(self) -> None:
        sent = emailer.send_book_email(self.settings(), "", DOWNLOADS)
        self.assertFalse(sent)

    def test_skips_without_download_links(self) -> None:
        sent = emailer.send_book_email(self.settings(), "kunde@example.com", [])
        self.assertFalse(sent)


if __name__ == "__main__":
    unittest.main()


class WiderrufEmailTests(unittest.TestCase):
    def setUp(self) -> None:
        FakeSMTP.messages = []
        FakeSMTP.starttls_calls = 0
        FakeSMTP.login_calls = 0

    def settings(self) -> Settings:
        return Settings(
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_user="mailer",
            smtp_password="secret",
            smtp_from="Was du sagst <buch@example.com>",
            support_email="hilfe@example.com",
            product_dir="unused",
        )

    def test_widerruf_confirmation_contains_content_date_reference(self) -> None:
        with patch.object(emailer.smtplib, "SMTP", FakeSMTP):
            sent = emailer.send_widerruf_email(
                self.settings(),
                "kunde@example.com",
                name="Erika Muster",
                order_id="ORD-123",
                note="Ich widerrufe den Kauf.",
                reference="WDR-ABC123",
                received_at="2026-12-21 10:00 UTC",
                confirmation=True,
            )
        self.assertTrue(sent)
        self.assertEqual(len(FakeSMTP.messages), 1)
        message = FakeSMTP.messages[0]
        self.assertIn("Bestätigung deines Widerrufs", message["Subject"])
        self.assertEqual(message["To"], "kunde@example.com")
        plain = message.get_body(preferencelist=("plain",)).get_content()
        self.assertIn("2026-12-21 10:00 UTC", plain)
        self.assertIn("WDR-ABC123", plain)
        self.assertIn("Erika Muster", plain)
        self.assertIn("Ich widerrufe den Kauf.", plain)

    def test_widerruf_skips_without_smtp(self) -> None:
        sent = emailer.send_widerruf_email(
            Settings(smtp_host="", smtp_from=""),
            "kunde@example.com",
            name="Erika Muster",
            reference="WDR-1",
            received_at="2026-12-21 10:00 UTC",
        )
        self.assertFalse(sent)
