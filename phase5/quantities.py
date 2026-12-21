"""Number reading for a stored `quantity`: `parse_quantity(text)` -> (min, max).

Moved unchanged from phase5/ingredients_reshape.py (25 Nov 2026, PO: "the files need to be clean") so the Stage 7
writer does not load the old food rulings. No file reads. phase5/ingredients_reshape.py imports it from here.
"""
import re
import unicodedata
from functools import lru_cache

from phase5.units import FRAC

WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "half": 0.5, "half a": 0.5, "half an": 0.5}
THOUSANDS = re.compile(r"[1-9]\d{0,2}(?:,\d{3})+")
PLAIN = re.compile(r"\d+(?:\.\d+)?|\.\d+|\d+,\d+")
FRACTION = re.compile(r"(\d+)/(\d+)")
MIXED = re.compile(r"(\d+)(?:\s+|\s*[-–]\s*)(\d+/\d+)")             # `1-1/2` is one and a half: the part after the dash is a fraction
MIXED_GLYPH = re.compile(rf"(\d+)(?:\s*|\s*[-–]\s*)([{FRAC}])")
RANGE = re.compile(r"(.+?)\s*(?:-|–|—|\bto\b)\s*(.+)")


def _fraction(top: int, bottom: int) -> float | None:
    """`11/2` lost its space and is 1 1/2. `3/2` and `5/2` come from a recipe scaling tool and are a plain division."""
    if not bottom:
        return None
    if top >= 10 and bottom in (2, 3, 4, 8) and 0 < top % 10 < bottom and not (top >= 100 and bottom == 8):
        return top // 10 + top % 10 / bottom
    if bottom == 12 and top <= 5:                        # `2/12 to 3` is 2 1/2 to 3
        return top + 0.5
    if bottom == 12 and top < 12:                        # `8/12 chicken wings` is no fraction of a wing
        return None
    if top >= 100 and top >= bottom or (top >= 10 and bottom >= 10 and top + bottom == 100):   # `225/8oz` is two measures; `50/50`, `80/20` are ratios
        return None
    return top / bottom


def _number(text: str) -> float | None:
    text = text.strip()
    if text in WORDS:
        return WORDS[text]
    if THOUSANDS.fullmatch(text):
        return float(text.replace(",", ""))
    if PLAIN.fullmatch(text):
        return float(text.replace(",", "."))
    if len(text) == 1 and text in FRAC:
        return unicodedata.numeric(text)
    m = FRACTION.fullmatch(text)
    if m:
        return _fraction(int(m[1]), int(m[2]))
    m = MIXED.fullmatch(text)
    if m:
        top, bottom = m[2].split("/")
        return int(m[1]) + int(top) / int(bottom) if 0 < int(top) < int(bottom) else None   # `1 141/2` is no mixed number
    m = MIXED_GLYPH.fullmatch(text)
    if m:
        return int(m[1]) + unicodedata.numeric(m[2])
    return None


def _tidy(value: float) -> int | float:
    value = round(value, 3)
    return int(value) if value == int(value) else value


@lru_cache(maxsize=100_000)
def parse_quantity(text: str | None) -> tuple:
    """(min, max) from a stored `quantity`; (None, None) when it is no usable number. The text itself is never changed."""
    if not text or not isinstance(text, str):
        return None, None
    text = " ".join(text.lower().split())
    low = high = _number(text)
    if low is None:
        m = RANGE.fullmatch(text)
        if not m:
            return None, None
        low, high = _number(m[1]), _number(m[2])
        if low is None or high is None:
            return None, None
    if low <= 0 or high <= 0 or low > high:
        return None, None
    return _tidy(low), _tidy(high)
