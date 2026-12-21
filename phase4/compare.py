"""Comparison of lines: two lines are the same when their folded forms are equal. Stored values keep the page's text.

Copied unchanged in task 0.4 (plan v5 §8) from retired modules, so the production path imports none of them:
  flow             _ws, fold_cite (HEAD `flow.py`, identical to `tasks/T-0.0-d10-working-tree.patch`)
  field_gold       cmp_fold
  field_rules      on_page
  pattern_library  norm, same
Equal output against the originals: `phase4/tests/test_t04_copies.py`.
"""
from __future__ import annotations

import re

# ---------- flow ----------


def _ws(s: str) -> str:
    """Visible text only: tags can insert extra spaces (`<span>1</span> cup`)."""
    return " ".join(s.split())


def fold_cite(s: str) -> str:
    """Same citation for comparison. Spacing around commas, (62g), and 12–14 does not differ."""
    t = _ws(s).casefold()
    t = re.sub(r"\s+,", ",", t)
    t = re.sub(r"\(\s+", "(", t)
    t = re.sub(r"\s+\)", ")", t)
    t = re.sub(r"(\d)\s*([–-])\s*", r"\1\2", t)
    t = re.sub(r",\s*,+", ",", t)
    t = re.sub(r",\s*\(", " (", t)
    t = re.sub(r"(\d)-{2,}", r"\1 ", t)
    return " ".join(t.split())


# ---------- field_gold ----------


def cmp_fold(x: str) -> str:
    """Comparison only: the fraction slash `⁄` and `/` are the same (qwen writes `1/2` for a page's
    `1⁄2`, site check 2-OCT). Stored values keep the page's characters."""
    return fold_cite(str(x).replace("⁄", "/"))


# ---------- field_rules ----------


def on_page(s: str, html: str, visible: str, folded: str | None = None, html_ok: bool = False) -> bool:
    """Verbatim (plan §3.2) in the visible text (plan §3.1: the visible page is the source).
    `html_ok` only for values that live in attributes (image alt)."""
    if not s:
        return False
    if s in visible or " ".join(s.split()) in visible:
        return True
    if fold_cite(s) in (folded if folded is not None else fold_cite(visible)):
        return True
    return html_ok and s in html


# ---------- pattern_library ----------


def norm(x: str) -> str:
    return re.sub(r"\s+", " ", cmp_fold(x)).strip().lower()


def same(a: list[str], b: list[str]) -> bool:
    return bool(a) and [norm(x) for x in a] == [norm(x) for x in b]
