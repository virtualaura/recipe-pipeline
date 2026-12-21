"""quantities_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of quantities_v14.py; imports point at the v15 copies.
v14 copy of phase5/quantities.py (fix round 12 Dec; CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.2, 4.2, 4.3). WORDS from NUMBER-WORDS.csv; FRAC in code.
Nothing assigns into this module: values it held from writer v13 setup patches are read here from the helper files
and the masters. Changes are marked `v14`.

Number reading for a stored `quantity`: `parse_quantity(text)` -> (min, max).

Moved unchanged from phase5/ingredients_reshape.py (25 Nov 2026, PO: "the files need to be clean") so the Stage 7
writer does not load the old food rulings. No file reads. phase5/ingredients_reshape.py imports it from here.
"""
import re
import unicodedata
from functools import lru_cache

FRAC = "½⅓⅔¼¾⅛⅜⅝⅞"                                   # v14: phase5/units.py:28, kept in code (spec 4.2)
from phase5 import helper_lists as HL                # noqa: E402

def _number_words():
    """v14: NUMBER-WORDS.csv valued words (en, ALL), as helper_lists.apply_word_lists set quantities.WORDS (writer v11)."""
    values, _ = HL.number_word_map(HL.NUMBER_WORDS_CSV, ('en', 'ALL'))
    if not values:
        raise ValueError('NUMBER-WORDS.csv: no valued words')
    return {w: (int(v) if float(v) == int(v) else v) for w, v in values.items()}


WORDS = _number_words()                                                # v14: from NUMBER-WORDS.csv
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
