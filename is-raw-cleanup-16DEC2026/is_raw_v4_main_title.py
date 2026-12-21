"""is_raw v4, step 14: raw produce must be the main of the dish, not a side (PO 16 Dec: "is it a chicken caesar salad where
the lettuce is the main ingredient? yes. is the lettuce a side salad? no.").

Rule: tiers C (raw-by-nature produce) and S (salad-type title) count only when the title head names the raw part as the
dish. Title head = the title before the first " with " (case ignored). The raw part = a SALAD_TITLE word, a RAW_NATURE
word, or MAIN_EXTRA (bowl, wrap, cups, sushi). Title codes include review-v4/cc-title-overrides.csv (PO 17 Dec:
ceviche and sushi are raw). Title R (raw dish) and tier B (method heats nothing) are unchanged.
is_raw true = title R, or (B + C/S when main) cups >= 1 and >= 25% of the recipe's cups.

Check: the 200 test recipes of tiers C and S, marked main or side by CC from title and ingredients (SIDE below), against
the rule; reader verdicts on the recipes kept. Then the count over the 550,498 in-scope recipes.
Writes review-v4/main-side-check.csv (per test recipe) and review-v4/main-title-counts.csv.
    venv/bin/python -I is-raw-cleanup-16DEC2026/is_raw_v4_main_title.py
"""
import collections, csv, re, sys
from pathlib import Path
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from is_raw_v4_words import alt  # masters/helper-files/IS-RAW-WORDS.csv

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import is_raw_v4_score as S

csv.field_size_limit(10 ** 9)
MAIN_EXTRA = re.compile(r"(?i)\b(" + alt("MAIN_EXTRA") + r")\b")
# CC reading of the 200 C / S test recipes (title + ingredient lines): raw produce is a side, garnish or sauce.
SIDE = set("X103 X197 X242 X261 X287 X317 X338 X363 X375 X455 X468 X472 X474 X512 X514 X521 X539 X143 X161 X211 X253 "
           "X256 X271 X674 X738 X746 X205 X517 X524 X440".split())


def title_main(name):
    head = re.split(r"(?i)\s+with\s+", name, maxsplit=1)[0]
    return bool(S.SALAD_TITLE.search(head) or S.RAW_NATURE.search(head) or MAIN_EXTRA.search(head))


def is_true(x):
    if x["title_code"] == "R":
        return True
    keys = ["B"] + (["C", "S"] if title_main(x["recipe_name"]) else [])
    v = sum(x[f"cups_{k}"] for k in keys)
    return v >= 1 and v / (x["cups_total"] or 1e9) >= 0.25


def main():
    rows = {}
    for x in csv.DictReader(open(S.BIG / "v4-score.csv")):
        for k in list(x):
            if k.startswith("cups_"):
                x[k] = float(x[k] or 0)
        rows[x["id"]] = x
    ov = {" ".join(r["recipe_name"].split()).lower()[:90]: r["code"]
          for r in csv.DictReader(open(S.OUT / "cc-title-overrides.csv"))}
    n_ov = 0
    for x in rows.values():
        k = " ".join(x["recipe_name"].split()).lower()[:90]
        if k in ov and S.RAW_TITLE.search(x["recipe_name"]):
            n_ov += x["title_code"] != ov[k]
            x["title_code"] = ov[k]
    print(f"title overrides applied to {n_ov} recipes", flush=True)
    truth = {r["uid"]: r["reader_truth"] for r in csv.DictReader(open(S.OUT / "test-results.csv"))}
    chk = collections.Counter(); prec = collections.Counter(); out = []
    for u in csv.DictReader(open(S.OUT / "test-units.csv")):
        x = rows[u["id"]]; t = truth.get(u["uid"], "")
        q = is_true(x)
        prec[(u["tier"], "true" if q else "false", t)] += 1
        if u["tier"] in ("C", "S"):
            cc = "side" if u["uid"] in SIDE else "main"
            chk[(cc, "rule main" if title_main(u["recipe_name"]) else "rule side")] += 1
            out.append([u["uid"], u["tier"], u["recipe_name"], cc, "main" if title_main(u["recipe_name"]) else "side",
                        "true" if q else "false", t])
    with open(S.OUT / "main-side-check.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["uid", "tier", "recipe_name", "cc_mark", "rule", "is_raw", "reader_truth"])
        w.writerows(out)
    old = sum(S.qualifies(x, "A+B+C+S") for x in rows.values())
    new = collections.Counter("A" if x["title_code"] == "R" else x["tier"] for x in rows.values() if is_true(x))
    with open(S.OUT / "main-title-counts.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["measure", "value"])
        w.writerow(["in scope", len(rows)])
        w.writerow(["is_raw true, title R or B+C+S >= 1 cup and 25% (previous rule)", old])
        w.writerow(["is_raw true, C and S only when the title head names the raw part (this rule)", sum(new.values())])
        for k in sorted(new):
            w.writerow([f"  of which deciding tier {k}", new[k]])
        for k in sorted(chk):
            w.writerow([f"check 200 C/S test recipes: CC {k[0]}, {k[1]}", chk[k]])
        for tr in ("B", "C", "S"):
            r_, n_ = prec[(tr, "true", "raw")], prec[(tr, "true", "not raw")]
            w.writerow([f"test tier {tr}: rule true, reader raw / not raw", f"{r_} / {n_}"])
    print(open(S.OUT / "main-title-counts.csv").read())


if __name__ == "__main__":
    sys.exit(main())
