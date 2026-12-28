"""Stage 7 write tool, v7 (CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 2, PO 7 Dec: "we'll be pushing fresh into
supabase with the new json form / structure so best clean up here / now").

v6 (amount reader on the v3 family, food sources from the masters) plus: every `unit_standard` of a line is recomputed
from the printed unit with `phase5/helper_lists.unit_standard` (masters/helper-files/UNITS.csv), whatever source set it.
The rule in `std_unit()` that cut the last `s` of an unknown word (`inches` -> `inche`; 11,788 of 3,070,915 capture
lines, run-07DEC-v3_8) is not used. A unit word not in UNITS.csv gets `unit_standard` null.
Also (`use_split`): the printed unit cut by `lines_v3.split` line 228 (`scoop` -> `sc`, `slices` -> `sli`; at least 5,703
capture lines) is read whole through `phase5/lines_v4.split`.

Where: `unit_standard`, `alt_unit_standard`, `alt2_unit_standard` of the line, `unit_standard` of each item of `foods`
and of each entry of `amounts`. The printed `unit` is never changed. Dry run, write and rollback are v4's. Same arguments.
Dry run (~7 GB memory):
  venv/bin/python -I phase5/ingredient_json_write_v7.py ingredient-cleanup/capture-v3/OUT/run-07DEC-v3_8/leftover \\
      ingredient-cleanup/stage7-dry-run-07DEC-v7
Test: phase5/test_ingredient_json_write_v7.py. Needs masters/helper-files/UNITS.csv.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import ingredient_json_write_v4 as W4                       # noqa: E402
from phase5 import ingredient_json_write_v6 as W6                       # noqa: E402
from phase5 import helper_lists as HL                                   # noqa: E402

_V4_BUILD_LINE = W4.build_line
_TABLE = None
PAIRS = (('unit', 'unit_standard'), ('alt_unit', 'alt_unit_standard'), ('alt2_unit', 'alt2_unit_standard'))


def fix_standards(line, table=None):
    """`line` with every unit_standard recomputed from its printed unit (see the module docstring)."""
    table = table or _TABLE or HL.units()
    for obj in [line] + list(line.get('foods') or []):
        for unit, std in PAIRS:
            if unit in obj:
                obj[std] = table.standard(obj[unit])
    if isinstance(line.get('amounts'), list):                           # the loader cache shares these lists: copy
        line['amounts'] = [{**a, 'unit_standard': table.standard(a.get('unit'))} if isinstance(a, dict) and 'unit' in a
                           else a for a in line['amounts']]
    return line


def build_line(stored, cap, fresh=None):
    """v4's build_line, then fix_standards."""
    return fix_standards(_V4_BUILD_LINE(stored, cap, fresh))


def use_units(path=None):
    """Make v4's dry run and write use the UNITS.csv standards. Returns the UnitTable."""
    global _TABLE
    table = _TABLE = HL.units(path)
    W4.build_line = build_line
    W4.std_unit = lambda u: table.standard(u)                           # unit_from_capture_food
    return table


def use_split():
    """Set `phase5/lines_v4.split` (no cut of the unit when a portion word has no "of": `scoop` was `sc`) where the
    loader v3 family holds `lines_v3.split`: `lines_v3` (its `parse` calls it by module global), `ingredient_lines_v4`
    and `rule_score_v4`."""
    from phase5 import ingredient_lines_v4, lines_v3, lines_v4, rule_score_v4
    lines_v3.split = ingredient_lines_v4.split = rule_score_v4.split_line = lines_v4.split


def main(argv=None):
    use_units()
    use_split()
    W6.use_masters()
    W4.main(argv)


if __name__ == '__main__':
    main()
