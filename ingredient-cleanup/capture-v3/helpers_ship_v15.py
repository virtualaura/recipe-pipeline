"""helpers_ship_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of helpers_ship.py; imports point at the v15 copies.
Load closed lists from masters/helper-files/ (PO 4 Dec SSOT).

Ship capture loads QUALIFIERS.csv via phase5.helper_lists (same file as writer v9).
Equipment / vague / CAPTURE pretag lists are not used — those strings live on masters
(NON-INGREDIENT:NOT-FOOD / SUB-HEADER).
"""
from __future__ import annotations

import os
import sys

_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if _REPO not in sys.path:
    sys.path.insert(0, _REPO)

from phase5.helper_lists import QUALIFIERS_CSV, capture_qualifier_words  # noqa: E402

HELPER = str(__import__('pathlib').Path(__file__).resolve().parents[2]) + '/input/masters/helper-files/'

# Built-in yield map (not a free-text list — maps stem → part name)
YIELD = {
    'juiced': 'juice', 'juice': 'juice', 'juice only': 'juice', 'zested': 'zest', 'zest': 'zest',
    'zest only': 'zest', 'rind': 'rind', 'peel': 'peel',
}

# Fat/sugar forms kept if an older CSV omits them (CSV is SSOT when present)
QUAL_37_EXTRA = {
    'fat free', 'non-fat', 'low-fat', 'low fat', 'lowfat', 'reduced-fat',
    'sugar-free', 'sugarfree', 'skim', 'semi-skimmed', 'lite',
}


def load_qualifiers(helper: str = HELPER) -> tuple[set[str], set[str], int]:
    """-> (QUALIFIERS, QUAL_37, QUAL_37_MAX) from QUALIFIERS.csv (+ YIELD stems)."""
    path = os.path.join(helper, 'QUALIFIERS.csv') if helper else QUALIFIERS_CSV
    if not os.path.isfile(path):
        raise FileNotFoundError('QUALIFIERS.csv not found: %s' % path)
    words = set(capture_qualifier_words(path))
    words |= set(YIELD)
    if 'juiced' not in words:
        words.add('juiced')
    qual_37 = (words - {'juiced'}) | QUAL_37_EXTRA
    qmax = max((len(w.split()) for w in qual_37), default=1)
    return words, qual_37, qmax
