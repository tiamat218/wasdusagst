#!/usr/bin/env python3
"""Create the 1200x630 Open Graph image for the landing page."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "product" / "ebook" / "build" / "fonts"
COVER = ROOT / "product" / "ebook" / "build" / "cover" / "cover-final.png"
OUT = ROOT / "landingpage" / "src" / "assets" / "img" / "og.png"

W, H = 1200, 630
PLUM = (36, 26, 43)
CREAM = (251, 246, 238)
GOLD = (240, 196, 143)
APRICOT = (224, 138, 74)
SOFT = (228, 214, 224)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size=size)


def main() -> int:
    image = Image.new("RGB", (W, H), PLUM)
    draw = ImageDraw.Draw(image)

    # Warm morning glow bottom-right.
    glow = Image.new("L", (W, H), 0)
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse((560, 300, 1500, 1000), fill=120)
    image = Image.composite(Image.new("RGB", (W, H), (150, 78, 62)), image, glow)
    draw = ImageDraw.Draw(image)

    # Cover on the right.
    cover = Image.open(COVER).convert("RGB")
    cover.thumbnail((292, 466))
    cx = W - cover.width - 64
    cy = (H - cover.height) // 2
    shadow = Image.new("RGBA", (cover.width + 40, cover.height + 40), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle((12, 12, cover.width + 28, cover.height + 28), radius=12, fill=(0, 0, 0, 110))
    image.paste(shadow, (cx - 14, cy - 10), shadow)
    image.paste(cover, (cx, cy))
    draw = ImageDraw.Draw(image)

    x = 72
    draw.line((x, 96, x + 46, 96), fill=APRICOT, width=4)
    draw.text((x + 60, 82), "EIN PRAXIS-RATGEBER FÜR ELTERN", font=font("Inter-SemiBold.ttf", 17), fill=GOLD)

    draw.text((x, 122), "Was du sagst,", font=font("Fraunces-SemiBold.ttf", 58), fill=CREAM)
    draw.text((x, 186), "wenn dein Kind", font=font("Fraunces-SemiBold.ttf", 58), fill=CREAM)
    draw.text((x, 250), "nicht mehr zur", font=font("Fraunces-SemiBold.ttf", 58), fill=CREAM)
    draw.text((x, 314), "Schule geht", font=font("Fraunces-SemiBold.ttf", 58), fill=CREAM)

    draw.text((x, 400), "Der Stufenplan für euren Weg zurück in den Schulalltag.", font=font("Fraunces-MediumItalic.ttf", 27), fill=GOLD)

    draw.text(
        (x, 452),
        "15 Wort-für-Wort-Vorlagen · Der Stufenplan in 5 Stufen\nPDF + EPUB + Vorlagen zum Ausdrucken",
        font=font("Inter-Regular.ttf", 19),
        fill=SOFT,
        spacing=8,
    )

    pill = (x, 530, x + 342, 582)
    draw.rounded_rectangle(pill, radius=26, fill=APRICOT)
    draw.text((x + 24, 543), "29 € · Sofort per E-Mail", font=font("Inter-SemiBold.ttf", 21), fill=PLUM)

    image.save(OUT, optimize=True)
    print(f"{OUT} ({OUT.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
