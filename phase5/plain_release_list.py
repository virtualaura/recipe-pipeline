"""Plain pile: which recipes are released by a pile check. Python, read-only, no LLM.

A recipe is released when every line is in the plain pile (P8), headings (P1) aside — a heading line counts only
when it has no measurement (no quantity, no number; PO 10 Nov), and a bare `Salad`/`Chili`/`Biscuits`/`Seasoning`
line is a heading (R89) on the same check — and every one of its plain
foods was checked and stays plain: KEEP, SHORTEN, or a FOOD_ON_LINE rename that changes only capitals (R78) or is
printed on every line (rename-coverage.csv). MIXED, OR, AND, NOT_FOOD, POINTER and renames printed on some lines
only (R82) are not released. Foods not checked are not released.

Run: python3 -m phase5.plain_release_list --dir ingredient-cleanup/plain-check-10NOV2026/top3000
Writes in --dir: release.md (counts, with example recipes), release-holds.csv (every checked food that holds
recipes, with the count) and, outside git, output/released-recipes-<dir name>.csv.gz
(url, foods: one row per released recipe, with the food each line will carry).
"""
import argparse
import csv
import gzip
import json
import re
from collections import Counter

from phase5.common import ROOT
from phase5.pile_counts import OUT, foreign_lines, flagged_names, pile_of, plain_counts


from phase5.plain_rulings import HEADING_FOODS   # R89: a bare line of these words is likely a heading
HEAD_HELD = "held: a heading line with a measurement (to check)"


def measured(x) -> bool:
    """A line has a measurement: a quantity was read, or the printed line holds a number."""
    return bool(x.get("quantity")) or bool(re.search(r"\d|½|¼|¾|⅓|⅔|⅛", x.get("raw") or ""))


def released_foods(d):
    """(ok, checked) of the verdict folder `d`, plus every plain pass whose PO spot check passed (plan v7 5.9 item 8:
    ranks 3,001-6,000 are wired in only after their pass; ingredient-cleanup/spot-check-passes.csv)."""
    from phase5.po_marks import passed_outputs
    ok, checked = _released_dir(d)
    for extra in passed_outputs("plain"):
        if extra.resolve() != d.resolve():
            o, c = _released_dir(extra)
            ok = {**o, **ok}; checked |= c                   # the folder named first wins on a food both hold
    return ok, checked


def _released_dir(d):
    ok = {}
    with open(d / "plain-KEEP.csv", encoding="utf-8", newline="") as fh:
        ok |= {r["food"]: r["food"] for r in csv.DictReader(fh)}
    with open(d / "plain-SHORTEN.csv", encoding="utf-8", newline="") as fh:
        ok |= {r["food"]: r["final_food"] for r in csv.DictReader(fh)}
    with open(d / "plain-to-FOOD_ON_LINE.csv", encoding="utf-8", newline="") as fh:   # renames the PO decided
        ok |= {r["food"]: r["final_food"] for r in csv.DictReader(fh) if r["reason"].startswith("PO decision")}
    if (d / "rename-coverage.csv").exists():
        with open(d / "rename-coverage.csv", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                if r["kind"] == "case only" or r["share"] == "100%":
                    ok[r["food"]] = r["final_food"]
    checked = set()
    for name in d.glob("plain-*.csv"):
        with open(name, encoding="utf-8", newline="") as fh:
            checked |= {r["food"] for r in csv.DictReader(fh)}
    return ok, checked


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--dir", required=True); a = ap.parse_args()
    d = ROOT / a.dir
    ok, checked = released_foods(d)
    plain, flagged, foreign = plain_counts(), flagged_names(), foreign_lines()
    run = max(OUT.glob("food-cleanup-*.jsonl.gz"))
    n_rec = n_plain_only = 0
    why = Counter(); blockers = Counter(); examples = []
    outp = OUT / f"released-recipes-{d.name}.csv.gz"
    with gzip.open(run, "rt", encoding="utf-8") as fh, gzip.open(outp, "wt", encoding="utf-8", newline="") as fo:
        w = csv.writer(fo); w.writerow(["url", "foods"])
        for l in fh:
            dct = json.loads(l); n_rec += 1
            foods, plain_only, head_measured = [], True, False
            for x in dct.get("ingredients") or []:
                pile, _ = pile_of(x, plain, flagged, foreign)
                bare = (pile == "P8_plain" and (x.get("food") or "").lower() in HEADING_FOODS
                        and (x.get("raw") or "").strip().lower().rstrip(":") == x["food"].lower())
                if pile == "P1_heading" or bare:
                    # PO 10 Nov: a heading does not unblock a recipe until the line is checked for a measurement
                    if measured(x):
                        head_measured = True
                    continue
                if pile != "P8_plain":
                    plain_only = False; break
                foods.append(x["food"])
            if not plain_only or not foods:
                continue
            n_plain_only += 1
            bad = [f for f in foods if f not in ok]
            if head_measured and not bad:
                why[HEAD_HELD] += 1
            elif not bad:
                why["released"] += 1
                w.writerow([dct.get("url", ""), " | ".join(ok[f] for f in foods)])
                if len(examples) < 5:
                    examples.append((dct.get("url", ""), [ok[f] for f in foods]))
            else:
                why["held: a food not checked (outside the top 3,000)" if any(f not in checked for f in bad)
                    else "held: a checked food that is not released (MIXED, OR, partial rename …)"] += 1
                for f in set(bad) & checked:
                    blockers[f] += 1
    fmt = lambda n: f"{n:,}"
    s = [f"# Released recipes, {d.name}", "",
         f"Source: `{run.relative_to(ROOT)}`; piles as S1; verdicts from `{a.dir}`. Built by `phase5/plain_release_list.py` (read-only).",
         f"Recipes: {fmt(n_rec)}. Plain-only recipes: {fmt(n_plain_only)}.", "",
         "| Plain-only recipes | Count | Share |", "|---|---|---|"]
    for k in ("released", "held: a checked food that is not released (MIXED, OR, partial rename …)",
              "held: a food not checked (outside the top 3,000)", HEAD_HELD):
        s.append(f"| {k} | {fmt(why[k])} | {why[k] / max(n_plain_only, 1):.1%} |")
    s += ["", f"Released recipes are {why['released'] / n_rec:.1%} of all {fmt(n_rec)} recipes. "
          f"List (outside git): `{outp.relative_to(ROOT)}`.", "",
          "## Checked foods that hold back the most plain-only recipes", "",
          "| Food | Recipes held (where it is one of the blockers) |", "|---|---|"]
    s += [f"| `{f}` | {fmt(n)} |" for f, n in blockers.most_common(30)]
    s += ["", "## Example released recipes", ""]
    s += [f"- {u}: " + ", ".join(f"`{f}`" for f in fs) for u, fs in examples]
    with open(d / "release-holds.csv", "w", encoding="utf-8", newline="") as fh:
        w2 = csv.writer(fh); w2.writerow(["food", "recipes_held"])
        w2.writerows(blockers.most_common())
    (d / "release.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s))


if __name__ == "__main__":
    main()
