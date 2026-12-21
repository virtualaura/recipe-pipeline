"""Amounts per food on a line with several foods (#541; PO 25 Nov, JSON SSOT §8.6: "try to run this where the phrases
are known").

Copy of phase5/item_amounts_v3.py for the writer v6 chain (§4.3 step 1): the two lazy imports read
`phase5/ingredient_lines_v4.py` instead of `ingredient_lines_v3.py`. Nothing else differs.

`item_amounts(raw, phrases)` cuts the printed line at its foods (the phrases the capture read, found in the line in
order) and reads the amount printed before each food with loader `line_amount`. It returns one (quantity, unit,
unit_standard) per food when EVERY food has its own amount, else None (the line keeps its one amount, as before).

    `1 tablespoon minced fresh basil or 1 teaspoon dried basil`, [fresh basil, dried basil]
        -> [('1', 'tablespoon', 'tbsp'), ('1', 'teaspoon', 'tsp')]
    `2 cups chicken or vegetable stock` -> None (one amount for the whole line)

`half and half` in every form is one food, never an amount (`HALF_AND_HALF`); a bare `a` / `an` with no measurement is no
amount. Trial on the and/or file: `backlog-issues/541-amounts-per-food/` (16,391 recipe lines).
"""
import re

from phase5.units import std_unit

LEAD = re.compile(r"^[\s,;]*(?:(?:and/or|or|and|&|\+|/)\s+|[&+/]\s*)*", re.I)


def _parts(line, phrases):
    from phase5.ingredient_lines_v4 import HALF_AND_HALF
    line = HALF_AND_HALF.sub("half-and-half", line)
    low, pos, out = line.lower(), 0, []
    for ph in phrases:
        ph = HALF_AND_HALF.sub("half-and-half", ph or "")
        if not ph:
            return None
        i = low.find(ph.lower(), pos)
        if i < 0:
            return None
        out.append(LEAD.sub("", line[pos:i]).strip())
        pos = i + len(ph)
    return out


def _amount(text):
    from phase5.ingredient_lines_v4 import line_amount
    a = line_amount(text + " x")
    q, u = (a.get("q") or "").strip(), (a.get("u") or "").strip()
    if not q or (q.lower() in ("a", "an") and not u):
        return None
    return q, u or None, std_unit(u) if u else None


def item_amounts(raw, phrases):
    if not raw or len(phrases) < 2:
        return None
    parts = _parts(raw, phrases)
    if parts is None:
        return None
    amts = [_amount(p) for p in parts]
    return amts if all(amts) else None
