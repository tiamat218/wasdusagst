#!/usr/bin/env python3
"""Lint the ebook manuscript: long sentences and approximate German readability.

Usage:
    python lint_manuscript.py                 # all chapters, summary + long sentences
    python lint_manuscript.py --file 05      # one chapter by filename prefix
    python lint_manuscript.py --min-words 30 # only very long sentences
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

MANUSCRIPT_DIR = Path(__file__).resolve().parent.parent / "manuscript"

# Markdown structures that are not prose and would distort the metrics.
SKIP_LINE = re.compile(r"^\s*([-*+]\s+|\||#{1,6}\s|!\[|<!--|<[a-zA-Z/])")
QUOTE_HEADING = re.compile(r"^>\s*\*\*[^*]+\*\*\s*$")
CODE_FENCE = re.compile(r"```.*?```", re.DOTALL)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
WORD = re.compile(r"[A-Za-zÄÖÜäöüß0-9'][A-Za-zÄÖÜäöüß0-9'\-]*")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ„\"'])")
ABBREVIATIONS = {
    "z.B.", "d.h.", "bzw.", "ca.", "Dr.", "Nr.", "St.", "u.a.", "v.a.",
    "ggf.", "inkl.", "max.", "min.", "Abs.", "Art.", "S.", "Nr", "etc.",
}


@dataclass
class Sentence:
    text: str
    line: int
    words: int


def strip_noise(text: str) -> str:
    text = HTML_COMMENT.sub("", text)
    text = CODE_FENCE.sub("", text)
    return text


def count_syllables(word: str) -> int:
    """Approximate German syllables by counting vowel groups."""
    word = word.lower()
    groups = re.findall(r"[aeiouäöüy]+", word)
    return max(1, len(groups))


def split_sentences(prose: str, start_line: int) -> list[Sentence]:
    """Split prose into sentences, preserving approximate source line numbers."""
    sentences: list[Sentence] = []
    for match in re.finditer(r"[^.!?]+[.!?]+|\S+$", prose):
        raw = match.group(0).strip()
        if not raw:
            continue
        words = WORD.findall(raw)
        if not words:
            continue
        if len(words) < 2 and not raw.endswith((".", "!", "?")):
            continue
        line = start_line + prose[: match.start()].count("\n")
        sentences.append(Sentence(raw, line, len(words)))
    return sentences


def analyse_file(path: Path) -> tuple[list[Sentence], int, int, float]:
    """Return (sentences, word_count, sentence_count, flesch_de)."""
    raw = strip_noise(path.read_text(encoding="utf-8"))
    prose_parts: list[tuple[str, int]] = []
    current: list[str] = []
    current_start = 1

    for number, line in enumerate(raw.splitlines(), start=1):
        # Leere Trennzeilen in Blockquotes („>“) trennen Absätze und sind kein Prosa-Text.
        plain_quote_gap = line.strip() == ">"
        if SKIP_LINE.match(line) or QUOTE_HEADING.match(line) or not line.strip() or plain_quote_gap:
            if current:
                prose_parts.append(("\n".join(current), current_start))
                current = []
            continue
        if not current:
            current_start = number
        current.append(line)
    if current:
        prose_parts.append(("\n".join(current), current_start))

    sentences: list[Sentence] = []
    for prose, start in prose_parts:
        for sentence in split_sentences(prose, start):
            # Drop trailing abbreviation false positives.
            if any(sentence.text.endswith(abbr) for abbr in ABBREVIATIONS):
                continue
            sentences.append(sentence)

    words = WORD.findall(" ".join(s.text for s in sentences))
    word_count = len(words)
    sentence_count = len(sentences)
    if not word_count or not sentence_count:
        return sentences, 0, 0, 0.0

    asl = word_count / sentence_count
    syllables = sum(count_syllables(w) for w in words)
    asw = syllables / word_count
    flesch = 180 - asl - 58.5 * asw
    return sentences, word_count, sentence_count, flesch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", help="filename prefix, e.g. 05 or 00_frontmatter")
    parser.add_argument("--min-words", type=int, default=25)
    parser.add_argument("--list", action="store_true", help="print every long sentence")
    args = parser.parse_args()

    files = sorted(MANUSCRIPT_DIR.glob("*.md"))
    if args.file:
        files = [f for f in files if f.name.startswith(args.file)]
        if not files:
            print(f"No manuscript file matches {args.file!r}", file=sys.stderr)
            return 1

    total_long = 0
    for path in files:
        sentences, words, count, flesch = analyse_file(path)
        long_sentences = [s for s in sentences if s.words >= args.min_words]
        total_long += len(long_sentences)
        avg_len = words / count if count else 0
        print(
            f"{path.name:<52} {words:>6} W  {count:>4} S  "
            f"Ø {avg_len:>5.1f} W  Flesch {flesch:>5.1f}  lang: {len(long_sentences)}"
        )
        if args.list or args.file:
            for sentence in long_sentences:
                text = " ".join(sentence.text.split())
                print(f"    L{sentence.line:>4} ({sentence.words:>2} W): {text}")

    print(f"\nSätze über {args.min_words} Wörter gesamt: {total_long}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
