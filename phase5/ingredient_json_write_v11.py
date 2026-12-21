"""Stage 7 write tool, v11 (CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 5).

v9 (QUALIFIERS.csv stays_in_food) plus: NUMBER-WORDS / OPTIONAL-WORDS / CONNECTORS (example + plus)
and SMALL-WORDS articles on the loader via `helper_lists.apply_word_lists`. Rebuilds WORDNUM/QTY and
the amount-reader LINE. NON-ENGLISH-MARKERS stay capture-only. PLURALS.csv not read (PO 9 Dec).
Production v3 and v9 are untouched.

Dry run (~7 GB memory):
  venv/bin/python -I phase5/ingredient_json_write_v11.py \\
      ingredient-cleanup/capture-v3/run-09DEC-v3_11/leftover \\
      ingredient-cleanup/stage7-dry-run-09DEC-v11
Test: phase5/test_ingredient_json_write_v11.py.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import helper_lists as HL                                   # noqa: E402
from phase5 import ingredient_json_write_v6 as W6                       # noqa: E402
from phase5 import ingredient_json_write_v7 as W7                       # noqa: E402
from phase5 import ingredient_json_write_v9 as W9                       # noqa: E402


def use_word_lists(helper_dir=None):
    """Word-list CSVs + QUALIFIERS stays + UNITS standards / amount reader + masters foods."""
    # Light patches only (WORDS / OPTIONAL / EXAMPLE / ARTICLE_RE) — does not rebuild LINE/QTY.
    info = HL.apply_word_lists(helper_dir)
    HL.apply_amount_reader()   # same as v8/v9 (UNITS.csv → LINE); historic WORDNUM
    W7.use_units()
    HL.apply_keep_in_food()
    return info


def main(argv=None):
    print('v11: loading word lists + UNITS + QUALIFIERS + masters…', flush=True)
    use_word_lists()
    print('v11: masters food sources…', flush=True)
    W6.use_masters()
    print('v11: dry run / write (little output until summary)…', flush=True)
    W9.W8.W7.W4.main(argv)


if __name__ == '__main__':
    main()
