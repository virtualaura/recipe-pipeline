"""Stage 7 write tool, v9 (CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 3 — QUALIFIERS.csv).

v8 (amount reader + unit standards from UNITS.csv) plus: `KEEP_IN_FOOD` comes from
`masters/helper-files/QUALIFIERS.csv` `stays_in_food=yes` via `phase5/helper_lists.apply_keep_in_food`
(single tokens and multi-word rows such as PO `extra virgin`). Production v3 and v8 are untouched.

Dry run (~7 GB memory):
  venv/bin/python -I phase5/ingredient_json_write_v9.py \\
      ingredient-cleanup/capture-v3/run-08DEC-v3_9d/leftover \\
      ingredient-cleanup/stage7-dry-run-08DEC-v9
Test: phase5/test_ingredient_json_write_v9.py. Needs QUALIFIERS.csv and UNITS.csv.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import helper_lists as HL                                   # noqa: E402
from phase5 import ingredient_json_write_v6 as W6                       # noqa: E402
from phase5 import ingredient_json_write_v8 as W8                       # noqa: E402


def use_qualifiers(path=None):
    """File-built stays_in_food + v8 amount reader / standards + masters food sources."""
    table = HL.apply_keep_in_food(path)
    W8.use_amount_reader()
    return table


def main(argv=None):
    use_qualifiers()
    W6.use_masters()
    W8.W7.W4.main(argv)


if __name__ == '__main__':
    main()
