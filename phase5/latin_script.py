"""Latin-script text for the food step: the food master has no non-Latin entries (PO 8-NOV-2026).

`fold_lookalikes`: a line with a word that mixes Latin letters with Cyrillic or Greek letters ('Prоvоlоnе', 'hеаvу',
'Βouillon') is a Latin line typed with look-alike letters; every look-alike letter in that line becomes its Latin
letter. A line with no mixed word ('200 г Белые грибы') is left as it is.

`latin_text`: the line with every run of non-Latin script removed ('Cream قشطة' -> 'Cream', 'Oil तेल – 3 tbsp' ->
'Oil – 3 tbsp', '40 g 法國老麵 / starter' -> '40 g / starter'). Digits, punctuation and marks (Unicode Common and
Inherited) stay. A line with nothing Latin left names no food.

`is_latin`: a food name with no non-Latin character.
"""
from __future__ import annotations

import re

import regex

NON_LATIN = regex.compile(r"[^\p{Script=Latin}\p{Script=Common}\p{Script=Inherited}]+")
MIXED_WORD = regex.compile(r"(?=\w*\p{Script=Latin})(?=\w*[\p{Script=Cyrillic}\p{Script=Greek}])\w+")
LOOKALIKE = str.maketrans({
    # Cyrillic
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "ѕ": "s", "і": "i", "ј": "j", "һ": "h",
    "ԁ": "d", "ӏ": "l", "ԛ": "q", "ԝ": "w", "ү": "y",
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T", "Х": "X",
    "Ѕ": "S", "І": "I", "Ј": "J", "Ү": "Y",
    # Greek
    "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P",
    "Τ": "T", "Υ": "Y", "Χ": "X", "ο": "o",
})


def fold_lookalikes(text: str) -> str:
    return text.translate(LOOKALIKE) if MIXED_WORD.search(text) else text


def latin_text(text: str) -> str:
    text = fold_lookalikes(text)
    if not NON_LATIN.search(text):
        return text
    return re.sub(r"\s+", " ", NON_LATIN.sub(" ", text)).strip()


def is_latin(food: str) -> bool:
    return not NON_LATIN.search(food or "")
