"""Stage 7 write tool, v12 — kill Phase 3 dictionary (handover step 6).

v11 (word lists + QUALIFIERS / UNITS) plus v6 `use_masters`, then disable
`load_phrases` and empty `food_counts` so a missed patch cannot reopen
`recipes.db` / `phrase_memory` / `food_count` for known foods. AmountReader
`known` and phrase-scan index stay the master foods only.

`state/phase5.db` is still opened for the Stage 7 recipes read/write path, not
for food lists.

Dry run:
  venv/bin/python -I phase5/ingredient_json_write_v12.py \\
      ingredient-cleanup/capture-v3/run-09DEC-v3_11-junkbrands/leftover \\
      ingredient-cleanup/stage7-dry-run-09DEC-v12
Test: phase5/test_ingredient_json_write_v12.py.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import helper_lists as HL                                   # noqa: E402
from phase5 import ingredient_json_write_v6 as W6                       # noqa: E402
from phase5 import ingredient_json_write_v11 as W11                      # noqa: E402


def _gone(name):
    def boom(*_a, **_k):
        raise RuntimeError('v12: %s removed; writer uses masters only' % name)
    return boom


def kill_phase3_dictionary():
    """After use_masters: no load_phrases; food_counts stay empty; clear any cached Phase 3 index."""
    from phase5 import food_counts, lines, lines_v3, phrase_scan_v3, rule_score
    idx = getattr(phrase_scan_v3, 'index', None)
    if callable(idx) and hasattr(idx, 'cache_clear'):
        idx.cache_clear()
    lines_v3.load_phrases = _gone('lines_v3.load_phrases')
    if hasattr(lines, 'load_phrases'):
        lines.load_phrases = _gone('lines.load_phrases')
    food_counts.counts = lambda: {}
    if hasattr(rule_score, 'food_counts'):
        rule_score.food_counts = lambda: {}


def use_masters_only(known=None, drop=None):
    """Masters food sources (v6) then Phase 3 dictionary entry points disabled."""
    out = W6.use_masters(known=known, drop=drop)
    kill_phase3_dictionary()
    return out


def main(argv=None):
    print('v12: loading word lists + UNITS + QUALIFIERS + masters…', flush=True)
    W11.use_word_lists()
    print('v12: masters-only food sources; Phase 3 dictionary killed…', flush=True)
    use_masters_only()
    print('v12: dry run / write (little output until summary)…', flush=True)
    W11.W9.W8.W7.W4.main(argv)


if __name__ == '__main__':
    main()
