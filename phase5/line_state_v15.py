"""line_state_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of line_state_v14.py; imports point at the v15 copies.
v14 state functions (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md section 3.1), moved unchanged, not merged:
they differ, and each stage keeps its own rule.

- `food_state(row)`: capture, from the master row (CC__capture_body_v3_12.py:1330).
- `item_state(it)`: leftover, from the item's master food (leftover_pass_v10.py:197).
- `writer_food_state(item)`: writer, from the item's own keys (ingredient_json_write_v4.py:107); `unknown` when
  `master_food` is empty.
- `RANK` (approved 2, unknown 1, reject 0) and `combine` (CC__capture_body_v3_12.py:1333-1355).
- 15 Dec (PO, CURSOR-STEP7-PLAN-v3-15DEC2026.md 8c.3): `heading_lines(lines)` counts the Stage 7 lines with
  `no_food_reason == 'heading'` (writer column `lines_heading`); `heading_overload(heading, total)` is true when
  heading / total > HEADING_SHARE_MAX (0.30, strictly greater); push holds those recipes.
"""
import re
from fractions import Fraction

RANK = {'approved': 2, 'unknown': 1, 'reject': 0}
HEADING_SHARE_MAX = Fraction(30, 100)                        # exact: 3/10 is not held, 4/10 is


def heading_lines(lines):
    return sum(1 for l in lines if isinstance(l, dict) and l.get('no_food_reason') == 'heading')


def heading_overload(heading, total):
    return bool(total) and heading is not None and Fraction(int(heading), int(total)) > HEADING_SHARE_MAX


def food_state(row):
    if row is None: return 'unknown'
    if row['classification'].upper().startswith(('NOT FOOD', 'NON-FOOD')): return 'reject'
    return 'approved'


def item_state(it):
    if not it.get('master_food'): return 'unknown'
    return 'reject' if (it.get('classification') or '').upper().startswith(('NOT FOOD', 'NON-FOOD')) else 'approved'


def writer_food_state(item):
    """No master row -> unknown; a NOT FOOD row -> reject; any other master row -> approved."""
    if not item.get('master_food'):
        return 'unknown'
    if (item.get('classification') or '').upper().startswith(('NOT FOOD', 'NON-FOOD')):
        return 'reject'
    return 'approved'


def combine(states, relation, structure):
    """Unchanged from capture_v2.py combine()."""
    if len(states) == 1: return states[0]
    if relation == 'OR': return max(states, key=RANK.get)
    if relation == 'AND': return min(states, key=RANK.get)
    toks = re.findall(r'\d+|\(|\)|AND|OR', structure or '')
    pos = [0]
    def expr():
        v = term()
        while pos[0] < len(toks) and toks[pos[0]] in ('AND', 'OR'):
            op = toks[pos[0]]; pos[0] += 1; w = term()
            v = min(v, w, key=RANK.get) if op == 'AND' else max(v, w, key=RANK.get)
        return v
    def term():
        t = toks[pos[0]]; pos[0] += 1
        if t == '(':
            v = expr(); pos[0] += 1; return v
        return states[int(t) - 1]
    try: return expr()
    except Exception: return min(states, key=RANK.get)
