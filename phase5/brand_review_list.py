"""R95 brand review for the PO, one row per printed product. Python, read-only, no LLM.

Every pending brand line of the latest cleanup run (step 0 values with the R94 decisions and the PO's brand marks,
brand-decisions.csv) is split at its ® or ™ marks:
  - after_mark: everything printed just after the last mark, up to a comma or bracket (`Success® Basmati Rice` -> `Basmati Rice`);
  - whole: the word just before the first mark, the capitalised words before it, and the rest up to a comma or bracket (`Knorr® Granulated Bouillon Chicken Flavor`).
Lines are grouped by whole (case and marks ignored). A recipe whose only pending item is one product is released by it.

Run: python3 -m phase5.brand_review_list --dir ingredient-cleanup/plain-check-10NOV2026/top3000 --stamp 10NOV2026
Writes ingredient-cleanup/decisions-<stamp>/review-brand-R95.csv: whole, after_mark, choice (empty: the PO writes CUT
for after_mark or WHOLE), recipes released, recipes with it, lines, 3 printed lines with URLs; sorted by recipes released.
"""
import argparse
import csv
import gzip
import json
import re
from collections import Counter, defaultdict

from phase5.accepted_foods import item_of
from phase5.cleanup_transform import Context
from phase5.common import ROOT
from phase5.line_values import PILE, value_of_line
from phase5.pile_counts import OUT, pile_of
from phase5.plain_rulings import HEADING_FOODS

from phase5.brand_split import MARK, product_key, split_brand


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True); ap.add_argument("--stamp", default="10NOV2026")
    a = ap.parse_args()
    ctx = Context(a.dir)
    run = max(OUT.glob("food-cleanup-*.jsonl.gz"))
    dest = ROOT / "ingredient-cleanup" / f"decisions-{a.stamp}" / "review-brand-R95.csv"
    alone, anywhere, lines = Counter(), Counter(), Counter()
    ex = defaultdict(Counter); url = {}; shown = {}; n = Counter()
    with gzip.open(run, "rt", encoding="utf-8") as fh:
        for l in fh:
            dct = json.loads(l)
            items = set(); prods = set()
            for x in dct.get("ingredients") or []:
                pile = PILE[pile_of(x, ctx.plain, ctx.flagged, ctx.foreign)[0]]
                if pile == "plain" and (x.get("food") or "").lower() in HEADING_FOODS and \
                        (x.get("raw") or "").strip().lower().rstrip(":") == x["food"].lower():
                    pile = "heading"
                v, _, _ = value_of_line(pile, x, ctx.ok, ctx.po, ctx.own, ctx.dec)
                if v == "accepted":
                    continue
                raw = x.get("raw") or ""
                if pile != "brand":
                    items.add((pile, raw if pile == "heading" else item_of(pile, x)[1])); continue
                sp = split_brand(raw, keep_marks=True)           # whole shown with its ® / ™ (PO 11-NOV); key without
                if sp is None:
                    n["brand lines with no ® or ™ (not listed)"] += 1
                    items.add(("brand-no-mark", raw)); continue
                key = product_key(sp[0])
                shown.setdefault(key, Counter())[(sp[0], sp[1])] += 1
                items.add(("product", key)); prods.add(key); lines[key] += 1; n["brand lines listed"] += 1
                ex[key][raw] += 1; url.setdefault(raw, dct.get("url", ""))
            for k in prods:
                anywhere[k] += 1
            if len(items) == 1 and prods:
                alone[next(iter(prods))] += 1
    keys = sorted((k for k in anywhere if anywhere[k] > 1), key=lambda k: (-alone[k], -anywhere[k], k))   # never 1 / 1 rows (PO 10-NOV)
    with open(dest, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["whole", "after_mark", "choice", "recipes_released_by_this_decision", "recipes_with_it", "lines",
                    "example_line_1", "url_1", "example_line_2", "url_2", "example_line_3", "url_3"])
        for k in keys:
            whole, after = shown[k].most_common(1)[0][0]
            cells = []
            for raw, _ in ex[k].most_common(3):
                cells += [raw, url[raw]]
            w.writerow([whole, after, "", alone[k], anywhere[k], lines[k], *(cells + [""] * (6 - len(cells)))])
    print(f"{len(keys):,} products; they release {sum(alone.values()):,} recipes alone -> {dest.relative_to(ROOT)}")
    for k, v in n.items():
        print(f"{k}: {v:,}")


if __name__ == "__main__":
    main()
