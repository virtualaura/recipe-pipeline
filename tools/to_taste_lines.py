"""Lines that print `to taste`: how each is stored now (heading, optional, required; with or without amount). English recipes. Read-only.
    venv/bin/python tools/to_taste_lines.py [--parts 7]"""
import argparse, collections, csv, json, re, sqlite3
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
T = re.compile(r"\bto taste\b", re.I)

def part(job):
    c = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True)
    k, rec, ex = collections.Counter(), collections.Counter(), {}
    for (ing,) in c.execute("SELECT ingredients FROM recipes WHERE language='en' AND rowid BETWEEN ? AND ? AND ingredients LIKE '%to taste%'", job):
        seen = set()
        for l in json.loads(ing):
            if not T.search(l.get("raw") or ""):
                continue
            food = l.get("food") or l.get("foods")
            s = ("optional" if l.get("optional") else "required") if food else "no food (heading or set aside)"
            amount = "with amount" if l.get("quantity") not in (None, "") or any(f.get("quantity") for f in l.get("foods") or []) else "without amount"
            k[s, amount] += 1; seen.add((s, amount)); ex.setdefault((s, amount), l["raw"])
        rec.update(seen)
    return k, rec, ex

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--parts", type=int, default=7); a = a.parse_args()
    top = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True).execute("SELECT max(rowid) FROM recipes").fetchone()[0]
    step = top // (a.parts * 4) + 1; K, R, E = collections.Counter(), collections.Counter(), {}
    with ProcessPoolExecutor(a.parts) as pool:
        for i, (k, r, e) in enumerate(pool.map(part, [(x, x + step - 1) for x in range(1, top + 1, step)]), 1):
            K += k; R += r; E = {**e, **E}; print(i, "of", a.parts * 4, flush=True)
    with open(ROOT / "docs/results/to-taste-lines.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["stored now", "amount", "lines", "recipes", "example"])
        w.writerows([s, m, n, R[s, m], E[s, m]] for (s, m), n in K.most_common())
    print(K)
