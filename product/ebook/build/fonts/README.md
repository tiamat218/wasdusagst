# Fonts — Lizenzen und Erzeugung

**Stand:** 2026-11-20

| Datei | Font | Gewicht | Verwendung |
|---|---|---|---|
| `Inter-Regular.ttf` | Inter | 400 | Fließtext, UI |
| `Inter-Medium.ttf` | Inter | 500 | Hervorhebungen |
| `Inter-SemiBold.ttf` | Inter | 600 | Zwischentitel |
| `Inter-Bold.ttf` | Inter | 700 | fett |
| `SourceSerif4-Regular.ttf` | Source Serif 4 | 400 | Headlines |
| `SourceSerif4-SemiBold.ttf` | Source Serif 4 | 600 | Headlines semibold |
| `SourceSerif4-Bold.ttf` | Source Serif 4 | 700 | Headlines bold |
| `Inter-Variable.ttf` | Inter Variable | 100–900 | Quelle für statische Instanzen |
| `SourceSerif4-Variable.ttf` | Source Serif 4 Variable | 200–900 | Quelle für statische Instanzen |

## Lizenz

- Beide Fonts: **SIL Open Font License 1.1**.
- Lizenztexte: `OFL-Inter.txt`, `OFL-SourceSerif4.txt`.
- Copyright: The Inter Project Authors (2020); The Source Serif 4 Project Authors (2014).
- **Kein Reserved Font Name** in den Copyright-Headern — statische Instanzen dürfen unter demselben Namen weitergegeben werden.
- OFL erlaubt Einbettung in PDF/EPUB und Weitergabe; die Lizenztexte müssen mitgeliefert werden.

## Erzeugung

```bash
python product/ebook/build/make_static_fonts.py
```

Erzeugt aus den Variable Fonts statische TTFs (400/500/600/700). Hintergrund:
Chrome bettet Variable Fonts als **Type3** ein (nicht durchsuchbar, schlecht für
Lesezeichen und Screenreader); statische Instanzen werden als **Type0**
eingebettet.

## Herkunft

Google Fonts Repository (`google/fonts`, `ofl/inter`, `ofl/sourceserif4`),
heruntergeladen am 2026-11-20. Die Dateien sind unverändert bis auf die
Instanziierung durch `fonttools` (siehe oben).
