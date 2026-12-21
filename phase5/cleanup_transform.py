"""Plan v6 steps 8a and 8c: one transform of a stored recipe into the new JSON shape. Python, no LLM.

The dry run (phase5/cleanup_dry_run.py) and the write (phase5/cleanup_write.py) both call `transform`, so the write
gives exactly what the dry run reported (plan v5 6.4: "the same run as the write").

Per line, as the step 8c write sets it:
  - English recipes the latest cleanup run covered (matched by url and line, `raw` equal): the naming step's `food`,
    `foods`, `food_relation`, `no_food_reason`; the step 0 values (`pile`, `value`, `decided_by`); on an accepted line
    the step 6 food (a decision's food, R94, else the accepted plain food with R93 capitals);
  - every recipe: `reshape_line(…, amounts=False)` (step 7; stored amounts kept).
"""
import csv
from collections import Counter

from phase5.accepted_foods import decided_food, final_food, foods_keys, held_line, load_decisions, po_case, validated_food
from phase5.common import ROOT
from phase5.ingredients_reshape import KEYS, UnknownKey, reshape_line
from phase5.line_values import PILE, line_pile, value_of_line
from phase5.loader import is_heading
from phase5.pile_counts import foreign_lines, flagged_names, pile_of
from phase5.plain_release_list import released_foods
from phase5.plain_rulings import HEADING_FOODS, own_food_phrases

AMOUNTS = ("quantity", "unit", "alt_quantity", "alt_unit", "alt2_quantity", "alt2_unit")
KEPT = ("prep", "group", "optional")
NAMING = ("food", "foods", "food_relation", "no_food_reason")


class Context:
    """Everything the transform reads, loaded once."""

    def __init__(self, verdict_dir: str):
        d = ROOT / verdict_dir
        self.ok, _ = released_foods(d)
        with open(ROOT / "ingredient-cleanup/plain-check-10NOV2026/pilot/PO-REFERENCE.csv", encoding="utf-8", newline="") as fh:
            self.po = {r["food"] for r in csv.DictReader(fh) if r["po_verdict"]}
        self.own = own_food_phrases()
        self.dec = load_decisions()
        # plan v7 5.8.2 row 7 (a): pile_of uses the corpus counts only for its `detail`; every caller takes the pile name
        self.plain, self.flagged, self.foreign = Counter(), flagged_names(), foreign_lines()


def transform(old_lines: list, cl: list | None, ctx: Context):
    """(new_lines, accepted, valued, problems, food_changes) for one recipe.
    problems: (check, printed line, detail); food_changes: (old food, new food, why, printed line)."""
    new_lines, problems, changes = [], [], []
    acc = valued_n = 0
    for i, old in enumerate(old_lines):
        if not isinstance(old, dict):
            problems.append(("line not an object", str(old)[:100], "")); new_lines.append(old); continue
        raw = old.get("raw") or ""
        base, valued = dict(old), None
        c = cl[i] if cl is not None else None
        if c is not None and (c.get("raw") or "") == raw:
            for k in NAMING:
                base[k] = c.get(k)
            pile = line_pile(c, ctx.plain, ctx.flagged, ctx.foreign)
            v, dby, _ = value_of_line(pile, c, ctx.ok, ctx.po, ctx.own, ctx.dec)
            valued = {"pile": pile, "value": v, "decided_by": dby}
            if pile == "heading" and v == "accepted":
                base["food"] = None                                      # a confirmed heading names no food (R92)
            fd = decided_food(pile, c, ctx.dec) if v == "accepted" else None
            pc = po_case(raw, c)
            if pc:                                                       # 5.9 item 2: the PO's food(s), whatever naming left
                valued.update(foods_keys(raw, pc, c.get("food_relation")))
            elif validated_food(raw) and not held_line(raw):              # R108: validated foods (after their spot check)
                valued.update(foods_keys(raw, validated_food(raw), c.get("food_relation")))
            elif fd and fd[0]:                                           # step 6: a decision's food (R94), whatever naming left
                valued.update(foods_keys(raw, [f for f in fd[0].split(" | ") if f], c.get("food_relation")))
            elif v == "accepted" and pile == "plain":
                valued["food"] = final_food(c, ctx.ok, ctx.own)          # step 6: the accepted plain food
            valued_n += 1; acc += v == "accepted"
        elif c is not None:
            problems.append(("line text differs from the cleanup run", raw, (c.get("raw") or "")[:100]))
        if is_heading(raw):                                    # 5.9 item 6: a heading names no food, in any language
            base.update(food=None, foods=None, food_relation=None, no_food_reason="not_a_food")
            if valued:
                for k in ("food", "foods", "food_relation"):
                    valued.pop(k, None)
        try:
            new = reshape_line(base, valued=valued, amounts=False)
        except UnknownKey as e:
            problems.append(("unknown key", raw, str(e))); new_lines.append(old); continue
        if tuple(new) != KEYS:
            problems.append((f"keys differ from the {len(KEYS)}", raw, str(list(new))))
        if new["raw"] != old.get("raw"):
            problems.append(("raw differs", raw, ""))
        for k in KEPT:
            if new[k] != old.get(k):
                problems.append((f"{k} differs", raw, ""))
        if (new["word"] or None) != (old.get("word") or None):
            problems.append(("word differs", raw, ""))
        for k in AMOUNTS:
            if new[k] != old.get(k):
                problems.append((f"{k} differs (amounts must be kept)", raw, ""))
        if reshape_line(new, amounts=False) != new:
            problems.append(("not stable when reshaped again", raw, ""))
        if valued and (valued.get("food") or valued.get("foods")) and new["value"] != "accepted":
            problems.append(("step 6 food on a line that is not accepted", raw, ""))
        of, nf = food_text(old), food_text(new)              # 5.9 item 5: `food`, else the joined `foods`, both sides
        if of != nf:
            why = "step 6 (accepted food)" if valued and food_text(valued) == nf and food_text(base) != nf \
                else "naming step"
            changes.append((of, nf, why, raw))
        new_lines.append(new)
    if len(new_lines) != len(old_lines):
        problems.append(("line count differs", "", ""))
    return new_lines, acc, valued_n, problems, changes


def food_text(x: dict):
    """A line's food(s) as one text for the change report: `food`, else `" | ".join(foods[].food)`, else None."""
    if x.get("food"):
        return x["food"]
    fs = [f.get("food") or "" for f in x.get("foods") or [] if isinstance(f, dict)]
    return " | ".join(fs) if fs else None


def unread(lines: list) -> int:
    """Plan v7 5.8.4 note 4 (5.9 item 4): lines with no `food` and no `foods`, except an accepted heading line.
    `word` is not read: a stray word extract left on a heading line (`ice`) cannot hide an unconfirmed heading."""
    return sum(1 for e in lines if isinstance(e, dict) and not e.get("food") and not e.get("foods")
               and not (e.get("pile") == "heading" and e.get("value") == "accepted"))
