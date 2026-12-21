"""Stage 7 write tool, v8 (CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 2 — amount reader from UNITS.csv).

v7 (file `unit_standard`, `lines_v4.split`) plus: the amount-reader `UNITS` / `LINE` pattern is built from
`masters/helper-files/UNITS.csv` via `phase5/helper_lists.apply_amount_reader` (serving/scoop/tub/cl/… added;
quantity words and modifiers out; uncased `el`/`cs`/`p` excluded — see amount-reader-diff-08DEC2026.md).
Printed `unit` still from the line. Production v3 and v7 are untouched.

Dry run (~7 GB memory):
  venv/bin/python -I phase5/ingredient_json_write_v8.py ingredient-cleanup/capture-v3/OUT/run-07DEC-v3_8/leftover \\
      ingredient-cleanup/stage7-dry-run-07DEC-v8
Test: phase5/test_ingredient_json_write_v8.py. Needs masters/helper-files/UNITS.csv.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import helper_lists as HL                                   # noqa: E402
from phase5 import ingredient_json_write_v6 as W6                       # noqa: E402
from phase5 import ingredient_json_write_v7 as W7                       # noqa: E402


def use_amount_reader(path=None):
    """File-built UNITS pattern + v7 standards + masters food sources."""
    HL.apply_amount_reader(path)
    W7.use_units(path)
    return HL.units(path)


def main(argv=None):
    use_amount_reader()
    W6.use_masters()
    W7.W4.main(argv)


if __name__ == '__main__':
    main()
