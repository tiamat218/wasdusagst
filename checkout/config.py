"""Checkout configuration loaded from environment.

Never put secret keys in the repository. Use checkout/.env (gitignored).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "checkout" / ".env")


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    base_url: str = field(default_factory=lambda: os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8900").rstrip("/"))
    mock_mode: bool = field(default_factory=lambda: _bool("MOCK_MODE", True))
    # Fester Produktpreis: 24 €. Das alte PRICE_CENTS (2800) aus dem Vorgängerprojekt in
    # Vercel wird bewusst nicht gelesen, damit der Checkout sicher 24 € berechnet.
    price_cents: int = field(default_factory=lambda: int(os.getenv("WDS_PRICE_CENTS", "2400")))
    currency: str = field(default_factory=lambda: os.getenv("CURRENCY", "EUR").upper())
    # 30 Tage sind das Kundenversprechen; ein altes Env mit weniger darf es nicht verkürzen.
    guarantee_days: int = field(
        default_factory=lambda: max(30, int(os.getenv("GUARANTEE_DAYS", "30")))
    )
    product_name: str = "Was du sagst, wenn dein Kind nicht mehr zur Schule geht — Praxis-Ratgeber für Eltern"
    product_description: str = "Buch (PDF + EPUB) + 15 Vorlagen zum Ausdrucken + Notfallkarte + 7-Tage-Start"
    download_secret: str = field(default_factory=lambda: os.getenv("DOWNLOAD_SECRET", ""))
    download_token_days: int = field(default_factory=lambda: int(os.getenv("DOWNLOAD_TOKEN_DAYS", "30")))
    stripe_secret_key: str = field(default_factory=lambda: os.getenv("STRIPE_SECRET_KEY", ""))
    stripe_publishable_key: str = field(default_factory=lambda: os.getenv("STRIPE_PUBLISHABLE_KEY", ""))
    stripe_webhook_secret: str = field(default_factory=lambda: os.getenv("STRIPE_WEBHOOK_SECRET", ""))
    paypal_client_id: str = field(default_factory=lambda: os.getenv("PAYPAL_CLIENT_ID", ""))
    paypal_client_secret: str = field(default_factory=lambda: os.getenv("PAYPAL_CLIENT_SECRET", ""))
    paypal_mode: str = field(default_factory=lambda: os.getenv("PAYPAL_MODE", "sandbox").lower())
    paypal_webhook_id: str = field(default_factory=lambda: os.getenv("PAYPAL_WEBHOOK_ID", ""))
    db_path: Path = field(default_factory=lambda: Path(os.getenv("CHECKOUT_DB", str(ROOT / "checkout" / "data" / "orders.db"))))
    product_dir: Path = field(default_factory=lambda: Path(os.getenv("PRODUCT_DIR", str(ROOT / "checkout" / "products"))))
    landing_dir: Path = field(default_factory=lambda: ROOT / "landingpage")
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", ""))
    smtp_from: str = field(default_factory=lambda: os.getenv("SMTP_FROM", ""))
    support_email: str = field(
        default_factory=lambda: os.getenv("SUPPORT_EMAIL", "katrin@wasdusagst.de")
    )

    @property
    def price(self) -> str:
        return f"{self.price_cents / 100:.2f}"

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def paypal_base(self) -> str:
        return "https://api-m.paypal.com" if self.paypal_mode == "live" else "https://api-m.sandbox.paypal.com"


def get_settings() -> Settings:
    return Settings()
