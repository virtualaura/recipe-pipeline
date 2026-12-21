"""One ingredient row split over several page lines is read as one line (T-0.7, Controller `next:` 8-OCT).

birdseye.co.uk prints each ingredient as `<div class="ingredient"><span>1</span><div>clove</div><div>Garlic
(chopped)</div></div>`. `Page.lines_of` shows the three parts as three lines; qwen picks them, joined with `+` or not,
and the gold line is `1 clove Garlic (chopped)` (gold_result 4 and 5: 6 of 13 lines read as `1 clove` + `Garlic
(chopped)`; gold_result 3: right).

`join_rows` joins picked items, in page order, when all of them:
  - sit directly in one parent element (no `e<N>.<k>` parts of a line broken by `<br>`),
  - together are every child of that parent with text,
  - start with an amount-only text: a number, or a number or `a`/`an` with one unit (`1`, `1 clove`, `a pinch`).
It reads only the page structure and the picked lines; it adds no line qwen did not pick.

`rows_by_shape` (T-1.3, run 75 bonappetit.com) groups a template's lines into rows by the row shapes qwen answered: the
key of each part of each row (`sites_run.part_keys`; `sites_run` stores the shapes as the template's `row_sig`). bonappetit.com prints
each ingredient as `p.Amount` + `div.Description`, all children of one List; qwen answers one `eA+eD` row per
ingredient, a Description alone where no amount is printed. `join_rows` joins the whole List into one line there,
because every text child of the List is picked. `rows_by_shape` keeps qwen's pairing instead, and refuses (None) when
the lines split into the shapes in no way or in more than one way.
"""
from __future__ import annotations

import re

from phase4.page_lines import FRAC, UNITS
from phase4.qwen_tools import Page, _t

AMOUNT_ONLY = re.compile(rf"^(?:[\d{FRAC}][\d{FRAC}\s/.,\-–]*(?:(?:{UNITS})\.?)?|an?\s+(?:{UNITS})\.?)$", re.I)


def _parts(item: str) -> list[str]:
    return [p.strip() for p in item.split("+")]


def _parent(page: Page, item: str):
    """The element all parts of a picked item sit in directly, or None."""
    pars = set()
    for p in _parts(item):
        if "." in p:
            return None
        i = page._el(p)
        if i is None or page.els[i].getparent() is None:
            return None
        pars.add(id(page.els[i].getparent()))
    if len(pars) != 1:
        return None
    return page.els[page._el(_parts(item)[0])].getparent()


def join_rows(page: Page, picked: list[str]) -> list[str]:
    """`picked`: line ids or `e<N>+e<M>` joins, in page order, every part in `page.line_text`."""
    out, i = [], 0
    while i < len(picked):
        par = _parent(page, picked[i])
        first = " ".join(page.line_text[p] for p in _parts(picked[i]))
        if par is not None and AMOUNT_ONLY.match(first.strip()):
            want = {page.idx[id(c)] for c in par if isinstance(c.tag, str) and id(c) in page.idx and _t(c)}
            got = {page._el(p) for p in _parts(picked[i])}
            j = i + 1
            while got != want and j < len(picked) and _parent(page, picked[j]) is par:
                got |= {page._el(p) for p in _parts(picked[j])}
                j += 1
            if got == want and j > i + 1:
                out.append("+".join(p for x in picked[i:j] for p in _parts(x)))
                i = j
                continue
        out.append(picked[i])
        i += 1
    return out


def one_parent(page: Page, parts: list[str]) -> bool:
    """The parts' elements (`e12` and `e12.2` are both element e12) sit directly in one parent element."""
    pars = set()
    for p in parts:
        i = page._el(p.split(".")[0])
        if i is None or page.els[i].getparent() is None:
            return False
        pars.add(id(page.els[i].getparent()))
    return len(pars) == 1


def rows_by_shape(page: Page, picked: list[str], keys: list[str], shapes: list[list[str]]) -> list[str] | None:
    """`picked`: line ids in page order; `keys[i]`: the key of `picked[i]` (`sites_run.part_keys`: its element signature,
    or `=` for another line of the element before it); `shapes`: the key sequence of each row qwen answered. The rows (`e<N>+e<M>` joins) when the picked lines split into consecutive rows
    of these shapes, the parts of each row in one parent element, in exactly one way; None when in no way or several
    (the applier does not choose, plan §4.1)."""
    shapes = {tuple(s) for s in shapes}
    n = len(picked)
    ways, step = [0] * n + [1], [0] * (n + 1)      # ways[i]: splits of picked[i:] (capped at 2)
    for i in range(n - 1, -1, -1):
        for s in shapes:
            k = len(s)
            if i + k <= n and ways[i + k] and tuple(keys[i:i + k]) == s and one_parent(page, picked[i:i + k]):
                ways[i] = min(2, ways[i] + ways[i + k])
                step[i] = k
    if n == 0 or ways[0] != 1:
        return None
    out, i = [], 0
    while i < n:
        out.append("+".join(picked[i:i + step[i]]))
        i += step[i]
    return out
