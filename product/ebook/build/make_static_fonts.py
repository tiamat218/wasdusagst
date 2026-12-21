#!/usr/bin/env python3
"""Erzeugt statische TTF-Instanzen aus den OFL-Variable-Fonts.

Chrome bettet Variable Fonts als Type3 ein; statische Instanzen werden als
TrueType/Type0 eingebettet und bleiben durchsuchbar. Die Fonts stehen unter
SIL OFL 1.1 (kein Reserved Font Name), siehe OFL-*.txt.
"""

from __future__ import annotations

from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONTS = Path(__file__).resolve().parent / "fonts"

INSTANCES = [
    ("Inter-Variable.ttf", "Inter-Regular.ttf", {"wght": 400, "opsz": 14}),
    ("Inter-Variable.ttf", "Inter-Medium.ttf", {"wght": 500, "opsz": 14}),
    ("Inter-Variable.ttf", "Inter-SemiBold.ttf", {"wght": 600, "opsz": 14}),
    ("Inter-Variable.ttf", "Inter-Bold.ttf", {"wght": 700, "opsz": 14}),
    ("SourceSerif4-Variable.ttf", "SourceSerif4-Regular.ttf", {"wght": 400, "opsz": 20}),
    ("SourceSerif4-Variable.ttf", "SourceSerif4-SemiBold.ttf", {"wght": 600, "opsz": 20}),
    ("SourceSerif4-Variable.ttf", "SourceSerif4-Bold.ttf", {"wght": 700, "opsz": 20}),
]


def main() -> None:
    for source_name, output_name, axes in INSTANCES:
        source = FONTS / source_name
        if not source.exists():
            raise SystemExit(f"Variable Font fehlt: {source}")
        font = TTFont(source)
        instance = instantiateVariableFont(font, axes)
        instance.save(FONTS / output_name)
        print(f"{output_name}: {axes}")


if __name__ == "__main__":
    main()
