"""Does the food list of the line writer differ from one program start to the next? Reads only.

    venv/bin/python tools/food_list_order.py [STARTS]          (12 by default, all at the same time)

phase5/phrase_scan_v15.py `index` keeps one food text per normalised text. Of texts with the same normalised text and the same
length it keeps the one it meets first, and it reads them from a set, whose order is random at every program start.
Writes docs/results/food-list-order.csv: one row per normalised text for which the starts did not all keep the same food text,
with every text kept and the number of starts that kept it.
"""
import csv
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ONE = ("import sys, json; sys.path.insert(0, '.'); from phase5 import phrase_scan_v15 as P; "
       "print(json.dumps({k: t for m in P.index()[0].values() for k, t in m.items()}))")


def main(n):
    runs = [subprocess.Popen([sys.executable, "-c", ONE], cwd=ROOT, stdout=subprocess.PIPE, text=True,
                             env={**os.environ, "PYTHONHASHSEED": str(s)}) for s in range(1, n + 1)]
    lists = [json.loads(p.communicate()[0]) for p in runs]
    rows = []
    for k in sorted(set().union(*lists)):
        kept = Counter(x.get(k, "") for x in lists)
        if len(kept) > 1:
            rows.append([k, " | ".join(f"{t} ({c})" for t, c in kept.most_common())])
    with open(ROOT / "docs/results/food-list-order.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([["normalised text", "food text kept (starts)"], *rows])
    print(f"{n} starts, {len(lists[0])} normalised texts, {len(rows)} not the same in every start")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 12)
