"""Stage 7 write tool, v5 (CURSOR-STRING-CONSOLIDATION-06DEC2026.md §4.3 step 6, PO decision 4: the writer reads the
masters, not the Phase 3 dictionary).

v4 (`known` = master foods, unit_from_capture_food) plus every other food source the amount reader
(phase5/ingredient_lines_v3.py `extract`) reads at run time, set from the masters before the run:
  - lines_v3 / ingredient_lines_v3 / lines `app_foods`, `approved_foods` (recipes.db ingredients, recipe_ingredients)
    -> the master foods;
  - phrase_scan_v3.index and phrase_scan.index (recipes.db approved terms and `line_drops`, phase5/foods/compounds-added.txt)
    -> an index of the master foods; the non-food words are the one-word NON-INGREDIENT.csv rows;
  - food_counts.counts and rule_score.food_counts (state/phase5.db `food_count`) -> empty.
Not in this version (§4.3 step 1): ingredient_lines_v3 still imports rule_score (`foods_on_line`, `TRADEMARK`,
`brand_whole_food`) and word_classes (`distance`), which import v1 modules; with the sources above they read no
recipes.db or phase4.db table.

Dry run, write and rollback are v4's, unchanged; only the sources differ. Same arguments as v4.
Dry run (~7 GB memory):
  venv/bin/python -I phase5/ingredient_json_write_v5.py ingredient-cleanup/capture-v3/OUT/run-07DEC-v3_8/leftover \\
      ingredient-cleanup/stage7-dry-run-07DEC-v5
"""
import collections, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import ingredient_json_write_v4 as W4                       # noqa: E402
from phase5.ingredient_json_write_v4 import *                           # noqa: E402,F401,F403


def non_ingredient_words():
    """One-word foods of NON-INGREDIENT.csv, lower case: the non-food words of the phrase scan (was recipes.db
    `line_drops`). phrase_scan_v3.NOT_DROPPED stays a food."""
    if W4.CAPTURE not in sys.path:
        sys.path.insert(0, W4.CAPTURE)
    from CC__capture_body_v3_8 import load_masters
    from phase5.phrase_scan_v3 import NOT_DROPPED, fold
    words = set()
    for r in load_masters().values():
        w = W4.ws(r.get('food')).lower()
        if r.get('file') == 'NON-INGREDIENT.csv' and w and ' ' not in w:
            words |= {w, fold(w)}
    return frozenset(words - NOT_DROPPED)


def master_index(foods, drop):
    """phrase_scan_v3.index's shape ({word count: {norm key: food}}, longest, drop words) built from `foods`."""
    from phase5 import phrase_scan_v3 as PS
    terms = {t for t in foods if any(lab == 'res' for lab in PS.labels(PS.tokenise(t), drop))}
    by_len = collections.defaultdict(dict)
    for t in sorted(terms, key=lambda t: (len(t.split()), len(t)), reverse=True):
        key = PS.norm(t)
        n = len(key.split())
        if n and (key not in by_len[n] or t == key):
            by_len[n][key] = t
    return dict(by_len), max(by_len, default=1), frozenset(drop)


def use_masters(known=None, drop=None):
    """Set the amount reader's food sources to the masters (module docstring). Returns the master foods."""
    from phase5 import (food_counts, ingredient_lines_v3, lines, lines_v3, phrase_scan, phrase_scan_v3,
                        rule_score)
    known = W4.master_foods() if known is None else known
    foods = frozenset(known)
    idx = master_index(foods, non_ingredient_words() if drop is None else drop)
    for m in (lines, lines_v3, ingredient_lines_v3):
        m.app_foods = m.approved_foods = lambda: foods
    phrase_scan.index = phrase_scan_v3.index = lambda compounds=True: idx
    food_counts.counts = rule_score.food_counts = lambda: {}
    W4.master_foods = lambda: known                                     # AmountReader() reuses the same rows
    return known


def main(argv=None):
    use_masters()
    W4.main(argv)


if __name__ == '__main__':
    main()
