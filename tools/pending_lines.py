"""Every v0 ingredient line with line_state 'pending', and whether its printed line has an answer in
input/masters/helper-files/AND-OR-PHRASES.csv. The capture (CC__capture_body_v3_15.py, the CONN branch) returns
'pending' with no food when a line has an and/or connector and no answer in that file. Read-only.

    venv/bin/python tools/pending_lines.py PARTS          (runs the parts in parallel)
Writes docs/results/pending-lines.csv (every pending line of an English recipe) and pending-lines-counts.csv.
"""
import collections
import csv
import json
import re
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "state/phase5.db"
ANDOR = ROOT / "input/masters/helper-files/AND-OR-PHRASES.csv"
ws = lambda s: " ".join((s or "").split())


def part(args):
    i, n = args
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = []
    for url, dom, name, ing, total, appr in con.execute(
            "SELECT url, domain, recipe_name, ingredients, lines_total, lines_approved FROM recipes "
            "WHERE language = 'en' AND rowid % ? = ?", (n, i)):
        for pos, ln in enumerate(json.loads(ing or "[]")):
            if ln.get("line_state") == "pending":
                out.append((url, dom, name, pos, ln.get("raw"), total, appr))
    return out


if __name__ == "__main__":
    n = int(sys.argv[1])
    andor = {ws(r["printed_line"]) for r in csv.DictReader(open(ANDOR, encoding="utf-8", newline=""))}
    with ProcessPoolExecutor(n) as pool:
        rows = [r for p in pool.map(part, [(i, n) for i in range(n)]) for r in p]
    c, recs = collections.Counter(), collections.defaultdict(set)
    with open(ROOT / "docs/results/pending-lines.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("address", "site", "recipe name", "line position", "printed line", "answer in AND-OR-PHRASES.csv",
                    "recipe lines_total", "recipe lines_approved"))
        for r in sorted(rows):
            has = ws(r[4]) in andor
            w.writerow((*r[:5], "yes" if has else "no", *r[5:]))
            c["pending lines, answer in AND-OR-PHRASES.csv" if has else "pending lines, no answer in AND-OR-PHRASES.csv"] += 1
            recs[has].add(r[0])
    with open(ROOT / "docs/results/pending-lines-counts.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("measure", "count"))
        w.writerow(("pending lines (English recipes)", len(rows)))
        w.writerows(sorted(c.items()))
        w.writerow(("recipes with a pending line", len(recs[True] | recs[False])))
        w.writerow(("distinct printed lines pending", len({ws(r[4]) for r in rows})))
    print(len(rows), dict(c), len(recs[True] | recs[False]))
