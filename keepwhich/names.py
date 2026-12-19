"""Read revision signals from file names.

Only explicit markers are used: version tokens (v2, v1.2, rev B, _r3), dates
written in the name, copy markers ("(1)", "copy", "copia"), and final/draft
words. Bare numbers are never treated as versions, because "Sheet 01" and
"Sheet 02" are usually different documents, not revisions of one.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Copy markers only count where file managers and browsers put them: at the start
# ("Copy of x", "Copia di x") or at the end ("x - Copy", "x copia 2", "x (1)").
COPY_PATTERNS = [
    r"^copy of\b", r"^copia di\b",
    r"\b(?:copy|copia|kopie|copie)(?: \d{1,3})?$",
    r"\(\d{1,3}\)$", r"\[\d{1,3}\]$",
]
FINAL_WORDS = {"final", "finale", "def", "definitivo", "definitiva", "approved", "approvato", "approvata"}
DRAFT_WORDS = {"draft", "bozza", "wip"}
OLD_WORDS = {"old", "vecchio", "vecchia", "obsolete", "superseded"}  # only at the end of a name

# Versions keep their dots ("v1.2"); a space ends them, so "Plan v1 01" is version 1 of sheet 01.
_VERSION = re.compile(r"\b(?:v|ver|version|versione) ?(\d{1,4}(?:\.\d{1,4}){0,3})(?![\d.]*[a-z0-9])")
_REV = re.compile(r"\b(?:rev|revision|revisione)(?: ([a-z])| ?(\d{1,4}))\b")
_R = re.compile(r"[_-]r(\d{1,2})(?![0-9a-z])")  # "Plan_r3", not "Room R101"
_DATE_YMD = re.compile(r"\b(20\d{2})[ .]?(0[1-9]|1[0-2])[ .]?(0[1-9]|[12]\d|3[01])\b")
_DATE_DMY = re.compile(r"\b(0[1-9]|[12]\d|3[01])[ .](0[1-9]|1[0-2])[ .](20\d{2})\b")


@dataclass
class NameSignals:
    stem_key: str  # normalised stem with revision markers removed (grouping key)
    version: tuple[int, ...] | None = None
    version_text: str | None = None
    date: str | None = None  # YYYY-MM-DD
    final: bool = False
    draft: bool = False
    copy_marker: bool = False
    tokens: list[str] = field(default_factory=list)  # human-readable list of what was found


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower()


def split_name(name: str) -> tuple[str, str]:
    """Return (stem, extension) with the extension lower-cased, '' if none."""
    if "." in name.strip(".") and not name.startswith("."):
        stem, _, ext = name.rpartition(".")
        if 0 < len(ext) <= 8 and " " not in ext:
            return stem, ext.lower()
    return name, ""


def _version_tuple(text: str) -> tuple[int, ...]:
    parts = [int(p) for p in text.split(".")]
    while len(parts) > 1 and parts[-1] == 0:  # v2.0 == v2
        parts.pop()
    return tuple(parts)


def read_signals(name: str) -> NameSignals:
    stem, _ = split_name(name)
    folded = _fold(stem)
    signals = NameSignals(stem_key="")

    r_match = _R.search(folded)  # needs the original separator, so look before normalising
    text = re.sub(r"[\s_\-+]+", " ", folded).strip()

    for pat in COPY_PATTERNS:
        m = re.search(pat, text)
        if m:
            if not signals.copy_marker:
                signals.tokens.append("copy marker")
            signals.copy_marker = True
            text = (text[:m.start()] + " " + text[m.end():]).strip()
            text = re.sub(r" +", " ", text)

    m = _DATE_YMD.search(text) or None
    if m:
        signals.date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    else:
        m = _DATE_DMY.search(text)
        if m:
            signals.date = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    if m:
        text = text[:m.start()] + " " + text[m.end():]
        signals.tokens.append(f"date {signals.date}")

    m = _VERSION.search(text)
    if m:
        signals.version = _version_tuple(m.group(1))
        signals.version_text = "v" + m.group(1)
        text = text[:m.start()] + " " + text[m.end():]
    else:
        m = _REV.search(text)
        if m:
            raw = m.group(1) or m.group(2)
            signals.version = (ord(raw) - ord("a") + 1,) if raw.isalpha() else (int(raw),)
            signals.version_text = f"rev {raw.upper()}"
            text = text[:m.start()] + " " + text[m.end():]
        elif r_match:
            signals.version = (int(r_match.group(1)),)
            signals.version_text = f"r{r_match.group(1)}"
            text = re.sub(rf"\br{r_match.group(1)}\b", " ", text, count=1)
    if signals.version_text:
        signals.tokens.append(signals.version_text)

    words = text.replace(".", " ").split()
    # final/draft words count at either end of the name, "old"-type words only at the end
    while words and (words[-1] in FINAL_WORDS | DRAFT_WORDS | OLD_WORDS):
        _mark(signals, words.pop())
    while words and (words[0] in FINAL_WORDS | DRAFT_WORDS):
        _mark(signals, words.pop(0))
    signals.stem_key = " ".join(words)
    return signals


def _mark(signals: NameSignals, word: str) -> None:
    if word in FINAL_WORDS:
        signals.final = True
    else:
        signals.draft = True
    signals.tokens.append(f"'{word}'")
