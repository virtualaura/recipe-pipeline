"""Stage 7 write tool, v6 (CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 1: no import of a v1 or v2 module).

v5 (every food source of the amount reader set from the masters before the run) with the amount reader on
`phase5/ingredient_lines_v4.py` (loader v3: `rule_score_v4`, `word_sets_v4`, no `rule_score`, `word_classes` or
`food_counts`) and `phase5/item_amounts_v4.py`. The sources are set on the v3 family only: `lines_v3`,
`ingredient_lines_v4`, `phrase_scan_v3`. v5 also set `lines`, `phrase_scan`, `food_counts` and `rule_score`; v6 does not
import them. Test: phase5/test_ingredient_json_write_v6.py (no v1 or v2 module is loaded; same readings as v5).

Dry run, write and rollback are v4's, unchanged. Same arguments as v4. Dry run (~7 GB memory):
  venv/bin/python -I phase5/ingredient_json_write_v6.py ingredient-cleanup/capture-v3/OUT/run-07DEC-v3_8/leftover \\
      ingredient-cleanup/stage7-dry-run-07DEC-v6
"""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import ingredient_json_write_v4 as W4                       # noqa: E402
from phase5.ingredient_json_write_v4 import *                           # noqa: E402,F401,F403
from phase5.ingredient_json_write_v5 import master_index, non_ingredient_words   # noqa: E402,F401


class AmountReader(W4.AmountReader):
    """W4.AmountReader with the loader v4 `extract`; same cache and keys."""

    def __init__(self, known=None):
        from phase5.ingredient_lines_v4 import extract
        from phase5 import line_rules_v3 as line_rules
        self.known = W4.master_foods() if known is None else known
        self.extract, self.rules, self.cache = extract, line_rules, {}


def use_masters(known=None, drop=None):
    """Set the amount reader's food sources to the masters (v5 module docstring), on the v3 family only.
    Returns the master foods."""
    from phase5 import ingredient_lines_v4, item_amounts_v4, lines_v3, phrase_scan_v3
    known = W4.master_foods() if known is None else known
    foods = frozenset(known)
    idx = master_index(foods, non_ingredient_words() if drop is None else drop)
    for m in (lines_v3, ingredient_lines_v4):
        m.app_foods = m.approved_foods = lambda: foods
    phrase_scan_v3.index = lambda compounds=True: idx
    W4.master_foods = lambda: known                                     # AmountReader() reuses the same rows
    W4.AmountReader = AmountReader
    W4.item_amounts = item_amounts_v4.item_amounts
    return known


def main(argv=None):
    use_masters()
    W4.main(argv)


if __name__ == '__main__':
    main()
