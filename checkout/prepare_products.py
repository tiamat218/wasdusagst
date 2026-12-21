#!/usr/bin/env python3
"""Copy the built product files from dist/ into the checkout product directory.

Run after the ebook/extras build:
    python checkout/prepare_products.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
PRODUCTS = ROOT / "checkout" / "products"

FILES = {
    DIST / "Was-du-sagst-ebook.pdf": PRODUCTS / "was-du-sagst-ebook.pdf",
    DIST / "Was-du-sagst-ebook.epub": PRODUCTS / "was-du-sagst-ebook.epub",
    DIST / "Was-du-sagst-15-Vorlagen.pdf": PRODUCTS / "was-du-sagst-vorlagen.pdf",
    DIST / "Was-du-sagst-Notfallkarte.pdf": PRODUCTS / "was-du-sagst-notfallkarte.pdf",
    DIST / "Was-du-sagst-7-Tage-Start.pdf": PRODUCTS / "was-du-sagst-7-tage.pdf",
}


def main() -> int:
    PRODUCTS.mkdir(parents=True, exist_ok=True)
    missing = []
    for source, target in FILES.items():
        if not source.exists():
            missing.append(source)
            continue
        shutil.copyfile(source, target)
        print(f"{target.name}: {target.stat().st_size // 1024} KB")
    if missing:
        print("Fehlende Builds:")
        for path in missing:
            print(f"- {path}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
