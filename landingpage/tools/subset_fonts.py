#!/usr/bin/env python3
"""Create subset WOFF2 web fonts for the landing page.

Requires: fonttools, brotli.
Source fonts: product/ebook/build/fonts/*.ttf (SIL OFL).
Output: landingpage/src/assets/fonts/*.woff2

Run:
    python landingpage/tools/subset_fonts.py
"""
from __future__ import annotations

from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "product" / "ebook" / "build" / "fonts"
OUT = ROOT / "landingpage" / "src" / "assets" / "fonts"

FONTS = [
    "Inter-Regular.ttf",
    "Inter-Medium.ttf",
    "Inter-SemiBold.ttf",
    "Inter-Bold.ttf",
    "SourceSerif4-Regular.ttf",
    "SourceSerif4-SemiBold.ttf",
    "SourceSerif4-Bold.ttf",
]

# Latin-1 + German punctuation/quotes + arrows/checks/euro.
UNICODES = (
    "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,"
    "U+2000-206F,U+20AC,U+2122,U+2190-2193,U+2212,U+2713-2714"
)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name in FONTS:
        source = SRC / name
        if not source.exists():
            print(f"SKIP {name}: not found")
            continue
        target = OUT / name.replace(".ttf", ".woff2")
        font = TTFont(source)
        options = Options()
        options.flavor = "woff2"
        options.layout_features = ["*"]
        options.hinting = False
        options.desubroutinize = False
        from fontTools import subset as subset_module

        subsetter = Subsetter(options=options)
        subsetter.populate(unicodes=subset_module.parse_unicodes(UNICODES))
        subsetter.subset(font)
        font.flavor = "woff2"
        font.save(target)
        print(f"{target.name}: {target.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
