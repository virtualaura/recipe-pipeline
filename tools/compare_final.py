"""Every English recipe of the v15 database against the same address in v0's final state/phase5.db (read-only).
Covers all 778,429, not only those rebuilt in the rounds of 21 Dec (776,551).
    venv/bin/python tools/compare_final.py V15_PHASE5_DB          writes docs/results/final-vs-v15-english.csv"""
import collections, csv, json, sqlite3, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
ro = lambda p: sqlite3.connect(f"file:{p}?mode=ro", uri=True)
COLS = "url, language, ingredients, is_raw, recipe_name, image_url, updated_at"

def part(job):
    old, lo, hi = job
    o, n, c = ro(old), ro(ROOT / "state/phase5.db"), collections.Counter()
    for r in o.execute(f"SELECT {COLS} FROM recipes WHERE language='en' AND rowid BETWEEN ? AND ?", (lo, hi)):
        v = n.execute(f"SELECT {COLS} FROM recipes WHERE url=?", (r[0],)).fetchone()
        c["English in v15"] += 1
        if v is None:
            c["missing in v0"] += 1; continue
        c["v0 language en" if v[1] == "en" else "v0 language other"] += 1
        c["not changed by v0 (same updated_at)" if v[6] == r[6] else "rewritten by v0"] += 1
        if v[2] == r[2]:
            c["ingredients byte-identical"] += 1
        else:
            a, b = json.loads(r[2] or "[]"), json.loads(v[2] or "[]")
            c["other ingredient lines"] += 1
            c["other printed line list" if [x.get("raw") for x in a] != [x.get("raw") for x in b] else "same printed lines, other keys"] += 1
        c["is_raw differs"] += v[3] != r[3]
        c["name differs"] += v[4] != r[4]
        c["picture link differs"] += v[5] != r[5]
    return c

if __name__ == "__main__":
    old = sys.argv[1]
    top = ro(old).execute("SELECT max(rowid) FROM recipes").fetchone()[0]; step = top // 48 + 1
    tot = collections.Counter()
    with ProcessPoolExecutor(8) as pool:
        for i, c in enumerate(pool.map(part, [(old, x, x + step - 1) for x in range(1, top + 1, step)]), 1):
            tot += c; print(f"{i}/48 parts, {tot['English in v15']:,} recipes", flush=True)
    with open(ROOT / "docs/results/final-vs-v15-english.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("measure", "recipes"), *sorted(tot.items())])
    for k, v in sorted(tot.items()): print(k, v, sep=": ")
