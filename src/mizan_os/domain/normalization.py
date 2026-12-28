"""Bilingual normalization that preserves original character offsets.

Normalized text is used for indexing only. Every normalized character keeps a
pointer to the original offset so the UI can display and verify the source
passage exactly as ingested.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

AR_FOLD = {
    "\u0622": "\u0627", "\u0623": "\u0627", "\u0625": "\u0627",
    "\u0649": "\u064a", "\u0624": "\u0648", "\u0626": "\u064a",
    "\u0629": "\u0647", "\u0640": "",
}

FR_STOP = frozenset(
    "le la les un une des de du et ou est sont en dans sur pour par avec sans ce cette ces se son sa ses "
    "mon ma mes votre nos ils elles il elle je tu nous vous que qui quoi dont où au aux ne pas plus moins "
    "très peut doit être avoir fait faire cas donc mais si comme a à l d n s c qu j m t y".split()
)
AR_STOP = frozenset(
    "في من على إلى عن مع هذا هذه ذلك التي الذي الذين اللاتي كان كانت كانوا هو هيهم أن إن أو و ف ب ل ك لا ما كل "
    "بعض كما لكن قد سوف سي ست بين أمام بعد قبل فيه فيها له لها منه منها إليه إليها".split()
)

TOKEN_RE = re.compile(r"\w+", re.UNICODE)


@dataclass(frozen=True)
class Token:
    value: str
    start: int  # offset in original text
    end: int    # exclusive offset in original text


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    norm: list[str] = []
    mapping: list[int] = []
    for index, char in enumerate(text):
        decomposed = unicodedata.normalize("NFKD", char)
        for part in decomposed:
            if unicodedata.combining(part):
                continue
            folded = AR_FOLD.get(part, part)
            for out_char in folded:
                norm.append(out_char.lower())
                mapping.append(index)
    return "".join(norm), mapping


def normalize(text: str) -> str:
    return normalize_with_map(text)[0]


def tokenize_with_offsets(text: str, lang: str = "") -> list[Token]:
    norm, mapping = normalize_with_map(text)
    stop = AR_STOP if lang == "ar" else FR_STOP
    tokens: list[Token] = []
    for match in TOKEN_RE.finditer(norm):
        value = match.group(0)
        if len(value) <= 1 or value in stop:
            continue
        if not mapping or match.end() - 1 >= len(mapping):
            continue
        tokens.append(Token(value=value, start=mapping[match.start()], end=mapping[match.end() - 1] + 1))
    return tokens


def tokenize(text: str, lang: str = "") -> list[str]:
    return [token.value for token in tokenize_with_offsets(text, lang)]


def detect_lang(text: str) -> str:
    arabic = len(re.findall(r"[\u0600-\u06ff]", text))
    latin = len(re.findall(r"[A-Za-z\u00c0-\u017f]", text))
    return "ar" if arabic > latin else "fr"


def fts_query(text: str, lang: str = "") -> str:
    """Build a bounded FTS5 MATCH expression; quoted tokens, no operators from input."""
    terms = tokenize(text, lang)[:8]
    return " AND ".join(f'"{term}"' for term in terms)


def snippet(text: str, query: str, lang: str = "", width: int = 220) -> str:
    """Return a source-text excerpt around the first query token."""
    terms = tokenize(query, lang)
    if not terms:
        return text[:width]
    lowered = text.lower()
    for term in terms:
        found = lowered.find(term)
        if found < 0:
            norm, mapping = normalize_with_map(text)
            found_norm = norm.find(term)
            if found_norm >= 0 and found_norm < len(mapping):
                found = mapping[found_norm]
        if found >= 0:
            start = max(0, found - width // 4)
            return text[start:start + width] + ("…" if start + width < len(text) else "")
    return text[:width]
