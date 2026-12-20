"""Turn raw selected text into speakable segments with natural pauses.

Copied text is often messy: PDF lines broken mid-sentence, bullets, headings with no full stop,
abbreviations that look like sentence ends. This module fixes the layout with plain rules
(no AI) and splits the text into sentences, each with the pause that should follow it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Pauses (seconds) added after each kind of segment.
PAUSE_CLAUSE = 0.18      # long sentence split at ; or :
PAUSE_SENTENCE = 0.30
PAUSE_QUESTION = 0.38    # after ? and !
PAUSE_BULLET = 0.45
PAUSE_PARAGRAPH = 0.75
PAUSE_HEADING = 0.90

# Abbreviations expanded before speaking (unambiguous ones only).
EXPANSIONS = {
    "e.g.": "for example",
    "i.e.": "that is",
    "etc.": "et cetera",
    "vs.": "versus",
    "approx.": "approximately",
    "Dr.": "Doctor",
    "Mr.": "Mister",
    "Mrs.": "Missus",
    "Prof.": "Professor",
    "Fig.": "Figure",
    "fig.": "figure",
}

# Abbreviations that end with a dot but do not end a sentence.
NO_SPLIT_AFTER = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc", "eg", "ie", "no",
    "fig", "vol", "inc", "ltd", "co", "corp", "dept", "est", "approx", "jan", "feb",
    "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "u.s", "e.g", "i.e",
}

BULLET_RE = re.compile(r"^\s*(?:[•●○◦▪▫■□‣⁃∙·\-\*–—]|\(?\d{1,3}[.)]|\(?[a-zA-Z][.)])\s+")
URL_RE = re.compile(r"\bhttps?://(?:www\.)?([^\s/]+)[^\s]*", re.IGNORECASE)
TERMINAL = ".!?…"
CLOSERS = "\"'”’)]»"
LONG_SENTENCE = 300


@dataclass(frozen=True)
class Segment:
    text: str
    pause: float          # seconds of silence after this segment
    kind: str             # "sentence", "clause", "bullet", "heading"
    paragraph: int


def normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00ad", "")                       # soft hyphen
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)   # zero-width characters
    text = text.replace("\u00a0", " ").replace("\t", " ")
    text = re.sub(r"[ \f\v]+", " ", text)
    return "\n".join(line.strip() for line in text.split("\n"))


def _ends_sentence(line: str) -> bool:
    return line.rstrip(CLOSERS)[-1:] in TERMINAL + ":;"


def _is_heading(line: str, next_line: str | None) -> bool:
    """A short line with no closing punctuation, followed by text that starts a new sentence."""
    words = line.split()
    return (
        next_line is not None
        and 0 < len(words) <= 8
        and not _ends_sentence(line)
        and not line.endswith((",", "-"))
        and next_line[:1].isupper()
    )


def _units(block: list[str]) -> list[tuple[str, str]]:
    """Merge the lines of one paragraph block into (kind, text) units."""
    units: list[tuple[str, str]] = []
    current = ""
    kind = "sentence"

    def flush() -> None:
        nonlocal current
        if current:
            units.append((kind, current))
        current = ""

    for i, line in enumerate(block):
        next_line = block[i + 1] if i + 1 < len(block) else None
        bullet = BULLET_RE.match(line)
        if bullet:
            flush()
            kind, current = "bullet", line[bullet.end():].strip()
            continue
        if not current:
            if _is_heading(line, next_line) and len(block) > 1:
                units.append(("heading", line))
                continue
            kind, current = "sentence", line
            continue
        if re.search(r"[A-Za-z]-$", current) and line[:1].islower():
            current = current[:-1] + line          # re-\nquest  ->  request
        else:
            current = f"{current} {line}"
    flush()
    return units


def speakable(text: str) -> str:
    """Rewrite symbols and abbreviations the voice would read badly."""
    text = URL_RE.sub(lambda m: m.group(1), text)
    for short, long in EXPANSIONS.items():
        text = re.sub(rf"(?<![\w.]){re.escape(short)}", long, text)
    text = text.replace("&", " and ").replace("→", " to ").replace("←", " from ")
    text = re.sub(r"\s*[|•]\s*", ", ", text)
    text = re.sub(r"\.{3,}", "…", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def _split_sentences(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    for m in re.finditer(r"[.!?…]+[\"'”’)\]»]*\s+(?=[\"'“‘(\[]?[A-Z0-9])", text):
        before = text[start:m.start()].split()
        last = before[-1].lower().rstrip(".") if before else ""
        if m.group().startswith(".") and (last in NO_SPLIT_AFTER or re.fullmatch(r"[a-z]", last)):
            continue                                 # "Dr. Smith", "J. K. Rowling"
        parts.append(text[start:m.end()].strip())
        start = m.end()
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _split_long(sentence: str) -> list[str]:
    if len(sentence) <= LONG_SENTENCE:
        return [sentence]
    pieces = [p.strip() for p in re.split(r"(?<=[;:])\s+", sentence) if p.strip()]
    return pieces if len(pieces) > 1 else [sentence]


def _close(text: str) -> str:
    return text if _ends_sentence(text) else text.rstrip(",") + "."


def prepare(raw: str) -> list[Segment]:
    """Clean raw text and split it into segments ready to be spoken."""
    text = normalize(raw)
    blocks = [b.split("\n") for b in re.split(r"\n\s*\n+", text) if b.strip()]
    segments: list[Segment] = []
    for p_index, block in enumerate(blocks):
        block = [line for line in block if line]
        for kind, unit in _units(block):
            unit = speakable(unit)
            if not re.search(r"\w", unit):
                continue
            if kind == "heading":
                segments.append(Segment(_close(unit), PAUSE_HEADING, "heading", p_index))
                continue
            for sentence in _split_sentences(_close(unit)):
                pieces = _split_long(sentence)
                for j, piece in enumerate(pieces):
                    last = j == len(pieces) - 1
                    if not last:
                        pause, seg_kind = PAUSE_CLAUSE, "clause"
                    elif piece.rstrip(CLOSERS)[-1:] in "?!":
                        pause, seg_kind = PAUSE_QUESTION, "sentence"
                    else:
                        pause, seg_kind = PAUSE_SENTENCE, "sentence"
                    segments.append(Segment(piece, pause, seg_kind, p_index))
            if kind == "bullet" and segments:
                last_seg = segments[-1]
                segments[-1] = Segment(last_seg.text, max(last_seg.pause, PAUSE_BULLET), last_seg.kind, p_index)
        if segments and segments[-1].paragraph == p_index:
            last_seg = segments[-1]
            segments[-1] = Segment(last_seg.text, max(last_seg.pause, PAUSE_PARAGRAPH), last_seg.kind, p_index)
    return segments
