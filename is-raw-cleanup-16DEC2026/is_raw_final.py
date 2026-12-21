"""is_raw final candidate: the best combination of review-v4/grid-results.csv (best mean weighted F1 over the tune
and holdout splits of the answer key v2). Read-only. Lists: masters/helper-files (IS-RAW-WORDS.csv,
IS-RAW-FOOD-CODES.csv, IS-RAW-TITLE-CODES.csv, IS-RAW-CUP-WEIGHTS.csv).

  1 false  ALCOHOL or JUNK food (outside the 550,498 in-scope recipes; SKIP_CLASS)
  2 true   raw-dish title (title code R, or the title head ends in salsa) or smoothie title
  3 null   dressing, dip, sauce ... (title head ends in NOT_DISH_TITLE; PO 18 Dec: ignored save exceptions like
           salsa) unless its raw produce >= 1.5 cups and >= 50% of its cups (mostly raw vegetables: tzatziki, pico)
  4 false  cooked main: COOKED_MAIN_CLASS lines (pasta, grains, rice, beans, lentils, potatoes, meat, eggs, cheese,
           preserved fish) weigh >= 1 cup and >= the raw produce cups counted in step 5 (PO 17 Dec remove-the-greens)
  5 true   raw produce >= 1.5 cups and >= 25% of the recipe's cups, counting produce coded R or D in
           IS-RAW-FOOD-CODES.csv on a fresh line that is: B raw in a recipe with no heating step, C raw by nature
           (RAW_NATURE) in a heated recipe, or S in a heated recipe with a salad title (v4-score.csv cups_B/C/S)
  6 false  everything else
Writes review-v4/final-counts.csv, final-vs-key2.csv and reports/is-raw-review-16DEC2026/final-all-recipes.csv.
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_final.py
"""
import collections, csv, json, sys
from pathlib import Path

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import is_raw_v4_score as S
import is_raw_v5_cascade as C

TIERS, MIN_CUPS, MIN_SHARE, NOT_DISH_SHARE = "B+C+S", 1.5, 0.25, 0.50


def step(r, x):
    name = " ".join(r["name"].split())
    if x["title_code"] == "R" or C.RAW_END.search(C.title_head(name)) or C.SMOOTHIE.search(name):
        return "2 true: raw-dish or smoothie title"
    raw = sum(x[f"cups_{t}"] for t in TIERS.split("+"))
    share = raw / (x["cups_total"] or 1e9)
    if C.NOT_DISH.search(C.title_head(name)) and not (raw >= MIN_CUPS and share >= NOT_DISH_SHARE):
        return "3 null: dressing, dip, sauce ..."
    mc = C.main_cups(r)
    if mc >= 1 and mc >= raw:
        return "4 false: cooked main"
    if raw >= MIN_CUPS and share >= MIN_SHARE:
        return "5 true: raw produce bulk"
    return "6 false: no raw produce bulk"

def main():
    sc = C.load_score()
    key = {k["id"]: k for k in csv.DictReader(open(S.OUT / "llm/key2.csv"))}
    c = collections.Counter(); kc = collections.Counter()
    with open(S.BIG / "final-all-recipes.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["id", "title", "url", "step", "is_raw"])
        for s in open(S.BIG / "v4-scope.jsonl"):
            r = json.loads(s); x = sc[r["id"]]
            st = step(r, x); c[st] += 1
            w.writerow([r["id"], " ".join(r["name"].split()), r["url"], st, st.split(" ")[1].rstrip(":")])
            if r["id"] in key:
                kc[(key[r["id"]]["split"], st, key[r["id"]]["key"])] += 1
    with open(S.OUT / "final-counts.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["step", "recipes"])
        w.writerow(["1 false: ALCOHOL / JUNK (outside scope)", 227918])
        for k in sorted(c):
            w.writerow([k, c[k]])
    with open(S.OUT / "final-vs-key2.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["split", "step", "key2", "recipes"])
        for k in sorted(kc):
            w.writerow([*k, kc[k]])
    print(open(S.OUT / "final-counts.csv").read())


if __name__ == "__main__":
    sys.exit(main())
