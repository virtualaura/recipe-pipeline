"""Plan v6 step 0: line and recipe values. Python, read-only, no LLM.

For every ingredient line of the newest output/food-cleanup-*.jsonl.gz: its pile (pile_counts.pile_of), its value
(accepted / pending / rejected, plan v6 5.5.4) and who decided (PO / machine). For every recipe: accepted_share
(accepted lines / all lines) and has_rejected.

A line is accepted when it is in the plain pile and its food is accepted in the batch review (KEEP, SHORTEN, a
capitals-only rename, a rename printed on every line, or a PO-decided rename: plain_release_list.released_foods),
A line that prints a PO-approved own food (`all-purpose flour` under `flour`) is accepted with that food; a line
whose own food no ruling approves (`sugar-free whole milk`, `2 cloves of garlic` under `cloves`) is pending
(phase5/plain_rulings.py). Heading and no-food
lines are pending until the heading pile has its reader pass (R92). No line is rejected today.

Run: python3 -m phase5.line_values --dir ingredient-cleanup/plain-check-10NOV2026/top3000 --stamp 10NOV2026
Writes ingredient-cleanup/line-values-<stamp>/summary.md and, outside git,
output/line-values-<stamp>.csv.gz (url, lines, accepted, accepted_share, has_rejected) and
output/food-master-accepted-food-terms-<stamp>.csv (accepted foods only, as each accepted line carries it, step 6;
columns like output/food-master-view-*.csv; for the labelling work, PO 10 Nov).
"""
import argparse
import csv
import gzip
import json
from collections import Counter, defaultdict

from phase5.common import ROOT
from phase5.pile_counts import OUT, foreign_lines, flagged_names, pile_of, plain_counts
from phase5.plain_release_list import measured, released_foods
from phase5.accepted_foods import HEADINGS, brand_not_food, decided_food, final_food, held_line, load_decisions, po_case, validated_food
from phase5.plain_rulings import has_phrase, HEADING_FOODS, named_own_food, own_food_line, own_food_phrases, unresolved_line

PILE = {"P1_heading": "heading", "P2_pointer": "pointer", "P3_and_or": "and_or", "P4_amp_slash": "amp_slash",
        "P5_P6_brand": "brand", "P7_foreign": "foreign", "P8_plain": "plain", "P9_other": "other"}
BANDS = [(1.0, "100%"), (0.9, "90% to 99%"), (0.8, "80% to 89%"), (0.5, "50% to 79%"), (0.0, "below 50%")]


def line_pile(x: dict, plain, flagged, foreign) -> str:
    """The pile name of one line (step 0, used by line_values and the 8a/8c transform)."""
    pile = PILE[pile_of(x, plain, flagged, foreign)[0]]
    raw = (x.get("raw") or "").strip()
    if pile == "plain" and (x.get("food") or "").lower() in HEADING_FOODS and raw.lower().rstrip(":") == x["food"].lower():
        pile = "heading"                                             # R89 bare heading word
    if pile == "brand" and brand_not_food(raw):
        pile = "heading"                                             # 5.9 item 3: a brand product found not a food
    if raw in HEADINGS:
        pile = "heading"                                             # 5.9 item 4: a confirmed no-food line, whatever word extract read
    return pile


def keep_base(f: str) -> str:
    """R108 / R110: the food without the keep-words the PO's rulings keep in front of it (R51 `fresh`, `ground`,
    fat words; R80 colours; R107 `smoked`): `lean ground beef` -> `ground beef` -> ... until no keep-word leads."""
    from phase5.plain_rulings import KEEP_BEFORE
    out = (f or "").strip()
    while True:
        k = next((w for w in sorted(KEEP_BEFORE, key=len, reverse=True) if out.lower().startswith(w + " ")), None)
        if not k:
            return out
        out = out[len(k):].strip()


_R112 = None


def _r112_passed() -> bool:
    """R112 is used only after its PO spot check passes (spot-check-passes.csv, kind `r112`): 11 Nov, 8 of 60 wrong."""
    global _R112
    if _R112 is None:
        from phase5.po_marks import passes, passed
        _R112 = any(r["kind"] == "r112" and passed(r) for r in passes())
    return _R112


def bases(f: str) -> list:
    """The names a food is accepted under: as written, without the PO's keep-words, and without the `cheese` R111
    adds to a cheese name (`part-skim mozzarella cheese` -> `part-skim mozzarella` -> `mozzarella`)."""
    out = [f, keep_base(f)]
    if (f or "").lower().endswith(" cheese"):
        g = f[:-len(" cheese")].strip()
        out += [g, keep_base(g)]
    return [x for i, x in enumerate(out) if x and x not in out[:i]]


def _food_accepted(f: str, raw: str, ok) -> bool:
    """R112: a food counts as accepted when it, or it without the PO's keep-words, is accepted or PO-named."""
    return any(g in ok or g.lower() in ok or named_own_food(g, raw) for g in bases(f))


def value_of_line(pile: str, x: dict, ok: dict, po: set, own: dict, dec: dict | None = None):
    """(value, decided_by, reason) for one line, given its pile name (plan v6 5.5.4). `dec`: the accepted decisions
    of R94 (phase5.accepted_foods.load_decisions), which accept lines in any pile but headings."""
    raw, food = x.get("raw") or "", x.get("food") or ""
    if dec is not None and po_case(raw, x):                              # plan v7 5.9 item 2: a PO case wins (R102)
        return "accepted", "PO", "PO case for this printed line"
    if dec is not None and held_line(raw):                            # R108: readings disagree, not settled
        return "pending", "machine", "held: the two readings differ (R108)"
    if dec is not None and validated_food(raw):                       # R108: validated, spot check passed
        return "accepted", "machine", "validated by two readings (R108)"
    if pile == "heading":
        if dec is not None and brand_not_food(raw):                   # 5.9 item 3: NOT_FOOD brand product, no food
            return "accepted", brand_not_food(raw), "brand product not a food (heading path, R92)"
        if dec is not None and raw.strip() in HEADINGS:              # R96: confirmed is accepted, measurement or not
            by = HEADINGS[raw.strip()]
            return "accepted", by, "heading confirmed by the PO (R92, R96)" if by == "PO" else "no-food line by the reader pass (R92)"
        if measured(x):
            return "pending", "machine", "heading with a measurement"
        return "pending", "machine", "heading, waiting for its reader pass (R92)"
    if dec:
        d = decided_food(pile, x, dec)
        if d is None and (x.get("food") or x.get("foods")):          # the same decision, keep-words aside (R108)
            for k in (1, 2, 3):                                        # each base (bases(): keep-words, R111 cheese)
                pick = lambda f: (bases(f) + [f] * 3)[k] if f else f
                xb = dict(x, food=pick(x.get("food") or "") or None,
                          foods=[dict(f, food=pick(f.get("food") or "")) for f in x.get("foods") or []] or None)
                if xb != x:
                    d = decided_food(pile, xb, dec)
                if d is not None:
                    break
        if d is not None:
            return "accepted", d[1], "accepted by a decision (R94)"
    if pile in ("plain", "other") and named_own_food(food, raw):   # 5.9 item 10: a PO-named own food, before the list
        return "accepted", "PO", "own food named by a PO ruling (NAMED_OWN, R102)"
    if pile == "and_or" and _r112_passed():                          # R112 (PO 11-NOV), after its spot check passes
        fs = [f.get("food") or "" for f in x.get("foods") or []] or ([food] if food else [])
        if fs and all(_food_accepted(f, raw, ok) for f in fs):
            return "accepted", "PO", "AND/OR line whose every food is accepted (R112)"
    if pile != "plain":
        return "pending", "machine", f"{pile} pile not reviewed yet"
    if food not in ok and any(g in ok or named_own_food(g, raw) for g in bases(food)[1:]):
        return "accepted", "PO", "accepted food with a keep-word the PO's rulings keep (R51 / R80 / R107)"
    if food not in ok and food and has_phrase(raw, food):            # R114 (PO 11-NOV): a food printed as itself
        return "accepted", "PO", "food printed on the line as itself (R114)"
    if food not in ok:
        return "pending", "machine", "plain food not accepted (not checked, or MIXED / OR / partial rename)"
    u = unresolved_line(food, raw, x.get("word") or "")
    if u:
        return "pending", "machine", f"line under an accepted food whose own food no ruling approves ({u})"
    p = own_food_line(food, raw, x.get("word") or "", own)
    if p:
        return "accepted", "PO", f"accepted as its own food ({p})"
    return "accepted", ("PO" if food in po else "machine"), "accepted"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True); ap.add_argument("--stamp", default="10NOV2026"); ap.add_argument("--run", default=None)
    a = ap.parse_args()
    from phase5.po_marks import require_answered; require_answered()     # plan v7 5.9 item 1: no open PO mark unanswered
    d = ROOT / a.dir
    ok, _checked = released_foods(d)
    with open(ROOT / "ingredient-cleanup/plain-check-10NOV2026/pilot/PO-REFERENCE.csv", encoding="utf-8", newline="") as fh:
        po = {r["food"] for r in csv.DictReader(fh) if r["po_verdict"]}
    own = own_food_phrases()
    dec = load_decisions()
    plain, flagged, foreign = plain_counts(), flagged_names(), foreign_lines()
    from pathlib import Path
    run = Path(a.run) if a.run else max(OUT.glob("food-cleanup-*.jsonl.gz"))
    dest = ROOT / "ingredient-cleanup" / f"line-values-{a.stamp}"
    dest.mkdir(exist_ok=True)

    cell = Counter(); ex = defaultdict(Counter); why = Counter(); why_ex = defaultdict(Counter); by = Counter()
    band = Counter(); n_rec = n_lines = 0; plain_only_full = 0
    terms = defaultdict(lambda: {"lines": 0, "raws": Counter(), "urls": {}, "recs": set(), "by": Counter()})
    outp = OUT / f"line-values-{a.stamp}.csv.gz"
    with gzip.open(run, "rt", encoding="utf-8") as fh, gzip.open(outp, "wt", encoding="utf-8", newline="") as fo:
        w = csv.writer(fo); w.writerow(["url", "lines", "accepted", "accepted_share", "has_rejected"])
        for l in fh:
            dct = json.loads(l); n_rec += 1
            lines = dct.get("ingredients") or []
            acc = 0; piles = set()
            for x in lines:
                n_lines += 1
                pile = line_pile(x, plain, flagged, foreign)
                v, dby, reason = value_of_line(pile, x, ok, po, own, dec)
                cell[(pile, v)] += 1; ex[(pile, v)][x.get("raw") or ""] += 1
                key = reason.split(" (")[0]
                why[key] += 1; why_ex[key][x.get("raw") or ""] += 1
                by[dby] += 1; piles.add(pile)
                acc += v == "accepted"
                fd = decided_food(pile, x, dec) if v == "accepted" else None
                if v == "accepted" and (pile == "plain" or fd and fd[0]) and (x.get("food") or fd):   # step 6 food
                    t = terms[fd[0] if fd and fd[0] else final_food(x, ok, own)]
                    t["lines"] += 1; t["raws"][x.get("raw") or ""] += 1; t["recs"].add(n_rec); t["by"][dby] += 1
                    t["urls"].setdefault(x.get("raw") or "", dct.get("url", ""))
            share = acc / len(lines) if lines else 0.0
            band[next(lbl for t, lbl in BANDS if share >= t)] += 1
            plain_only_full += share == 1.0 and piles <= {"plain", "heading"}
            w.writerow([dct.get("url", ""), len(lines), acc, f"{share:.3f}", "false"])

    assert sum(cell.values()) == n_lines, "a line was not valued once"
    tp = OUT / f"food-master-accepted-food-terms-{a.stamp}.csv"                  # PO 10 Nov (D1), for labelling
    with open(tp, "w", encoding="utf-8", newline="") as fh:
        tw = csv.writer(fh)
        tw.writerow(["food", "state", "decided_by", "recipes", "lines", "different_lines",
                     "example_line_1", "url_1", "example_line_2", "url_2", "example_line_3", "url_3"])
        for f, t in sorted(terms.items(), key=lambda kv: -kv[1]["lines"]):
            cells = []
            for raw, _ in t["raws"].most_common(3):
                cells += [raw, t["urls"][raw]]
            tw.writerow([f, "accepted", "PO" if t["by"]["PO"] else "machine", len(t["recs"]), t["lines"],
                         len(t["raws"]), *(cells + [""] * (6 - len(cells)))])
    fmt = lambda n: f"{n:,}"
    cellq = lambda t: "`" + t.replace("`", "'").replace("|", "\\|").strip() + "`"
    ex3 = lambda c: " · ".join(f"{cellq(r)} ({n})" for r, n in c.most_common(3))
    s = [f"# Line and recipe values, {a.stamp} (plan v6 step 0)", "",
         f"Source: `{run.relative_to(ROOT) if run.is_relative_to(ROOT) else run.name}`; piles as S1; accepted foods from `{a.dir}`; rulings from "
         "`phase5/plain_rulings.py`. Built by `phase5/line_values.py` (read-only).",
         f"Recipes: {fmt(n_rec)}. Lines: {fmt(n_lines)}, each valued once. No line is rejected today.", "",
         "## Recipes by accepted share", "", "| Accepted share | Recipes | Share of recipes |", "|---|---|---|"]
    for _, lbl in BANDS:
        s.append(f"| {lbl} | {fmt(band[lbl])} | {band[lbl] / n_rec:.1%} |")
    s += ["", f"Recipes at 100% (every line accepted): {fmt(band['100%'])}. Headings are pending until their "
          "reader pass (R92), so a recipe with a heading line is below 100% today.", "",
          "## Lines by pile and value", "", "| Pile | Value | Lines | Most-seen printed lines (times) |", "|---|---|---|---|"]
    for (p, v), n in sorted(cell.items(), key=lambda t: -t[1]):
        s.append(f"| {p} | {v} | {fmt(n)} | {ex3(ex[(p, v)])} |")
    s += ["", "## Why lines are pending", "", "| Reason | Lines | Most-seen printed lines (times) |", "|---|---|---|"]
    for r, n in why.most_common():
        if not r.startswith("accepted"):
            s.append(f"| {r} | {fmt(n)} | {ex3(why_ex[r])} |")
    s += ["", "## Who decided", "", "| Decided by | Lines |", "|---|---|"]
    s += [f"| {k} | {fmt(n)} |" for k, n in by.most_common()]
    s += ["", f"Per-recipe file (outside git): `{outp.relative_to(ROOT)}`.",
          f"Accepted foods, one row per food the accepted lines carry (step 6, for the labelling work; outside git): "
          f"`{tp.relative_to(ROOT)}`, {fmt(len(terms))} foods."]
    (dest / "summary.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s[:20]))


if __name__ == "__main__":
    main()
