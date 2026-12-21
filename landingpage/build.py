#!/usr/bin/env python3
"""Build the static landing page from src/ and site.config.json.

Usage:
    python landingpage/build.py

The build is deterministic: edit src/ or site.config.json, run again.
Local asset URLs get a content-hash query so immutable browser caches update
with each deployment. It warns about missing checkout/legal values but still
builds the draft.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
CONFIG = json.loads((ROOT / "site.config.json").read_text(encoding="utf-8"))
PROJECT = ROOT.parent
PRICE_EUR = int(CONFIG.get("price_eur", 24))
COVER = PROJECT / "product" / "ebook" / "build" / "cover" / "cover-final.png"


def asset_version() -> str:
    """Short content hash for cache-busting local CSS/JS/font/image URLs."""
    digest = hashlib.sha256()
    for path in sorted((SRC / "assets").rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(SRC / "assets").as_posix().encode("utf-8"))
            digest.update(path.read_bytes())
    if COVER.exists():
        digest.update(b"cover-final")
        digest.update(COVER.read_bytes())
    return digest.hexdigest()[:10]


ASSET_VERSION = asset_version()
ASSET_REF_RE = re.compile(r'((?:src|href)=")(assets/[^"?#]+)(?:\?[^"#]*)?(")')
CSS_ASSET_RE = re.compile(r'url\("(\.\./(?:fonts|img)/[^"?#]+)"\)')


def money(value: int) -> str:
    return f"{value} €"


def replacements() -> dict[str, str]:
    checkout = str(CONFIG.get("checkout_url") or "").strip()
    price = int(CONFIG.get("price_eur", 24))
    guarantee = int(CONFIG.get("guarantee_days", 30))
    company = CONFIG.get("company", {})
    base = str(CONFIG.get("canonical_base") or "").rstrip("/")
    analytics = CONFIG.get("analytics", {})
    analytics_snippet = ""
    if analytics.get("enabled") and analytics.get("domain"):
        provider = analytics.get("provider", "plausible")
        if provider == "plausible":
            analytics_snippet = (
                f'<script defer data-domain="{analytics["domain"]}" '
                'src="https://plausible.io/js/script.js"></script>'
            )
    canonical_tag = f'<link rel="canonical" href="{base}/__FILENAME__">' if base else ""
    og_image = (
        f"{base}/assets/img/og.png?v={ASSET_VERSION}"
        if base
        else f"assets/img/og.png?v={ASSET_VERSION}"
    )
    return {
        "{{SITE_NAME}}": str(CONFIG.get("site_name", "Was du sagst, wenn dein Kind nicht mehr zur Schule geht")),
        "{{TAGLINE}}": str(CONFIG.get("tagline", "")),
        "{{PRICE}}": money(price),
        "{{PRICE_EUR}}": str(price),
        "{{GUARANTEE_DAYS}}": str(guarantee),
        "{{CHECKOUT_URL}}": checkout or "#angebot",
        "{{CHECKOUT_PROVIDER}}": str(CONFIG.get("checkout_provider", "Stripe oder PayPal")),
        "{{MANYCHAT_KEYWORD}}": str(CONFIG.get("manychat_keyword", "STUFEN")),
        "{{COMPANY_NAME}}": str(company.get("name", "")),
        "{{COMPANY_ADDRESS}}": str(company.get("address", "")),
        "{{COMPANY_EMAIL}}": str(company.get("email", "")),
        "{{COMPANY_PHONE}}": str(company.get("phone", "")),
        "{{VAT_ID}}": str(company.get("vat_id", "")),
        "{{RESPONSIBLE}}": str(company.get("responsible", "")),
        "{{LEGAL_UPDATED}}": str(CONFIG.get("legal_updated", "")),
        "{{YEAR}}": "2026",
        "{{CANONICAL_TAG}}": canonical_tag,
        "{{OG_IMAGE}}": og_image,
        "{{ANALYTICS}}": analytics_snippet,
    }


def warn_config() -> list[str]:
    warnings: list[str] = []
    checkout = str(CONFIG.get("checkout_url") or "").strip()
    if not checkout:
        warnings.append("checkout_url ist leer — CTAs zeigen auf #angebot.")
    company = CONFIG.get("company", {})
    for key, label in (
        ("name", "Firmenname"),
        ("address", "Adresse"),
        ("email", "E-Mail"),
        ("responsible", "Verantwortliche Person"),
    ):
        value = str(company.get(key) or "")
        if not value or any(marker in value for marker in ("VOR LAUNCH", "[", "]")):
            warnings.append(f"Impressum: {label} ist noch ein Platzhalter.")
    return warnings


def render(
    page: str,
    title: str,
    description: str,
    base_name: str = "base.html",
    page_script: str = "",
) -> str:
    base = (SRC / base_name).read_text(encoding="utf-8")
    content = (SRC / "pages" / page).read_text(encoding="utf-8")
    html = base.replace("{{CONTENT}}", content)
    html = html.replace("{{TITLE}}", title)
    html = html.replace("{{DESCRIPTION}}", description)
    html = html.replace("{{PAGE_SCRIPT}}", page_script)
    html = html.replace("{{FILENAME}}", page.replace(".html", ""))
    for key, value in replacements().items():
        html = html.replace(key, value)
    html = html.replace("__FILENAME__", page)
    return ASSET_REF_RE.sub(
        lambda match: f'{match.group(1)}{match.group(2)}?v={ASSET_VERSION}{match.group(3)}',
        html,
    )


PAGES = {
    "index.html": (
        f"Was du sagst, wenn dein Kind nicht mehr zur Schule geht — Praxis-Ratgeber für Eltern | {money(PRICE_EUR)}",
        "15 Wort-für-Wort-Vorlagen für dein Kind, die Schule und das Amt und der Stufenplan in 5 Stufen. "
        f"Praxis-Ratgeber für Eltern, ~95 Seiten, PDF + EPUB, {money(PRICE_EUR)}, 30 Tage Geld zurück. "
        "Kein Therapieersatz, keine Diagnose, keine Rechtsberatung.",
        "base.html",
        "",
    ),
    "checkout.html": (
        "Dein Buch — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        f"Checkout für „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“. {money(PRICE_EUR)}, "
        "PDF + EPUB + 15 Vorlagen + Notfallkarte + 7-Tage-Start, 30 Tage Geld zurück.",
        "base_checkout.html",
        '<script src="assets/js/checkout.js" defer></script>',
    ),
    "success.html": (
        "Danke — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Dein Download für „Was du sagst, wenn dein Kind nicht mehr zur Schule geht“.",
        "base_checkout.html",
        '<script src="assets/js/success.js" defer></script>',
    ),
    "cancel.html": (
        "Zahlung abgebrochen — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Die Zahlung wurde nicht abgeschlossen.",
        "base_checkout.html",
        "",
    ),
    "mock-pay.html": (
        "Testzahlung — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Lokaler Testmodus für den Checkout.",
        "base_checkout.html",
        '<script src="assets/js/mock-pay.js" defer></script>',
    ),
    "impressum.html": (
        "Impressum — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Impressum und Anbieterkennzeichnung.",
        "base.html",
        "",
    ),
    "datenschutz.html": (
        "Datenschutz — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Datenschutzerklärung.",
        "base.html",
        "",
    ),
    "agb.html": (
        "AGB — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Allgemeine Geschäftsbedingungen.",
        "base.html",
        "",
    ),
    "widerruf.html": (
        "Widerruf — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Widerrufsbelehrung, elektronische Widerrufsfunktion und 30-Tage-Garantie.",
        "base.html",
        '<script src="assets/js/widerruf.js" defer></script>',
    ),
    "danke.html": (
        "Danke — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Danke für deinen Kauf.",
        "base.html",
        "",
    ),
    "404.html": (
        "Seite nicht gefunden — Was du sagst, wenn dein Kind nicht mehr zur Schule geht",
        "Seite nicht gefunden.",
        "base.html",
        "",
    ),
}


def main() -> int:
    assets = ROOT / "assets"
    if assets.exists():
        shutil.rmtree(assets)
    if (SRC / "assets").exists():
        shutil.copytree(SRC / "assets", assets)
    img = assets / "img"
    img.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(COVER, img / "cover.png")

    for css_file in (assets / "css").glob("*.css"):
        css = css_file.read_text(encoding="utf-8")
        css_file.write_text(
            CSS_ASSET_RE.sub(
                lambda match: f'url("{match.group(1)}?v={ASSET_VERSION}")',
                css,
            ),
            encoding="utf-8",
        )

    for page, (title, description, base_name, page_script) in PAGES.items():
        html = render(page, title, description, base_name, page_script)
        (ROOT / page).write_text(html, encoding="utf-8")
        print(f"  {page}")

    warnings = warn_config()
    print(f"\nGebaut: {len(PAGES)} Seiten → {ROOT}")
    if warnings:
        print("\nWARNUNGEN:")
        for warning in warnings:
            print(f"- {warning}")
        print("\nDie Seite ist ein Draft. Vor Launch: site.config.json ausfüllen.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
