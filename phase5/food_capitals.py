"""R93: names inside an ordinary food keep their capitals. Python, read-only, no LLM.

For every accepted food (step 0 / step 6), the capitals are those the recipes print most: over the printed lines of
output/final-food-per-line-09NOV2026.csv.gz that print the food as words, leaving out lines in all capitals and lines
with every word capitalised (they say nothing about names), the most-seen spelling of the food wins. `Dijon mustard`
keeps its capital; `garlic` stays lower case. Brand products keep the capitals of their ruling (R78) and are not
changed here.

Run: python3 -m phase5.food_capitals --terms output/food-master-accepted-food-terms-10NOV2026.csv
Writes ingredient-cleanup/food-capitals-<stamp>.csv (food, capitals as printed most, lines with that spelling, lines
in all), read by phase5/accepted_foods.py.
"""
import argparse
import csv
import gzip
import re
from collections import Counter, defaultdict

from phase5.common import ROOT

OUT = ROOT / "ingredient-cleanup"


def latest() -> dict:
    """food (lower case) -> capitals as printed most, from the newest food-capitals file (empty when none)."""
    files = sorted(OUT.glob("food-capitals-*.csv"))
    if not files:
        return {}
    with open(files[-1], encoding="utf-8", newline="") as fh:
        return {r["food"].lower(): r["printed_as"] for r in csv.DictReader(fh)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--terms", required=True); ap.add_argument("--stamp", default="10NOV2026")
    a = ap.parse_args()
    with open(ROOT / a.terms, encoding="utf-8", newline="") as fh:
        foods = {r["food"] for r in csv.DictReader(fh)}
    plain = {f.lower(): f for f in foods if f == f.lower()}            # foods already given capitals (R78) are left alone
    by_first = defaultdict(list)
    for f in plain:
        by_first[f.split()[0]].append(f)
    seen = defaultdict(Counter)
    word = re.compile(r"[A-Za-zÀ-ÿ][\w'’-]*")
    with gzip.open(ROOT / "output/final-food-per-line-09NOV2026.csv.gz", "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            line = r["printed_line"]
            if line.isupper() or line.istitle():
                continue
            low = line.lower()
            for m in word.finditer(line):
                for f in by_first.get(m.group(0).lower(), ()):
                    if low.startswith(f, m.start()) and not low[m.start() + len(f):m.start() + len(f) + 1].isalnum():
                        if m.start() == 0 or not line[:m.start()].strip():
                            continue                                    # the first word: capital is sentence case
                        seen[f][line[m.start():m.start() + len(f)]] += int(r["times_seen"])
    rows = []
    for f, c in seen.items():
        best, n = c.most_common(1)[0]
        if best != f and best[0:1] != best[0:1].lower() or (best != f and any(ch.isupper() for ch in best)):
            rows.append([f, best, n, sum(c.values())])
    rows.sort(key=lambda r: -r[3])
    path = OUT / f"food-capitals-{a.stamp}.csv"
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["food", "printed_as", "lines_printed_so", "lines_printing_the_food"]); w.writerows(rows)
    print(len(rows), "foods keep capitals ->", path)
    for r in rows[:25]:
        print(r)


if __name__ == "__main__":
    main()
