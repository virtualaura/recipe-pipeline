"""How much of the three word lists outside the masters is also a food in the masters. Read-only. Writes docs/results/word-lists-in-masters.csv"""
import csv, glob
from pathlib import Path
R = Path(__file__).resolve().parents[1]
foods = set()
COMPOUNDS = R / "phase5/foods/compounds-added.txt"          # removed from v0 on 21 Dec; counted before that
for p in glob.glob(str(R / "input/masters/*.csv")):
    with open(p, encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            for c in ("ingredient", "food", "name", "ingredient_name"):
                if r.get(c):
                    foods.add(r[c].strip().lower()); break
words = list(csv.DictReader(open(R / "all-recipe-words.csv")))
L = {"phase5/foods/compounds-added.txt": [l.strip() for l in (open(COMPOUNDS) if COMPOUNDS.exists() else []) if l.strip() and l[0] != "#"],
     "input/b4-snapshot/ingredients.csv": [r["ingredient"] for r in csv.DictReader(open(R / "input/b4-snapshot/ingredients.csv"))],
     "all-recipe-words.csv": [r["word"] for r in words],
     "all-recipe-words.csv, English only": [r["word"] for r in words if r["langs"] == "en"]}
with open(R / "docs/results/word-lists-in-masters.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["list", "words", "of these a food in the masters"])
    for n, v in L.items():
        row = [n, len(v), sum(x.strip().lower() in foods for x in v)]; w.writerow(row); print(row, len(foods))
