"""Foods of the global avoid groups (WHEAT, SUGAR, JUNK, ALCOHOL) that are printed without an amount and therefore stored as heading, in recipes with
no other food of that group: the printed lines themselves, up to 3 per food, and in how many ready recipes exactly these lines are stored as heading.
Foods and lines come from the sample of 21 Dec (GLOBAL_AVOID_CSV = global-avoid-foods-in-heading-lines.csv); the counts from all English recipes.
Read-only. Foods found in one recipe only are left out.   venv/bin/python tools/no_amount_foods_with_lines.py GLOBAL_AVOID_CSV"""
import collections, csv, json, sqlite3, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
def norm(s): return " ".join((s or "").lower().split())
def part(job):
    lo, hi, want, ready = job
    c, n = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True), collections.defaultdict(set)
    for i, ing in c.execute("SELECT id, ingredients FROM recipes WHERE language='en' AND lines_heading > 0 AND rowid BETWEEN ? AND ?", (lo, hi)):
        if i in ready:
            for l in json.loads(ing):
                if l.get("no_food_reason") and norm(l["raw"]) in want:
                    n[norm(l["raw"])].add(i)
    return n
if __name__ == "__main__":
    from phase5 import push_supabase as P
    food, group = collections.defaultdict(collections.Counter), {}
    for r in csv.DictReader(open(sys.argv[1])):
        if r["kind"][0] in "345":
            f = r["food if read"].lower(); food[f][" ".join(r["line"].split())] += 1; group[f] = r["group missing from the recipe"]
    db = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True)
    ready = {i for v in P.ready(db, "none")[0].values() for i in v}
    top = db.execute("SELECT max(rowid) FROM recipes").fetchone()[0]; step = top // 28 + 1
    want = {norm(l) for c in food.values() for l in c}; hit = collections.defaultdict(set)
    with ProcessPoolExecutor(6) as pool:
        for n in pool.map(part, [(x, x + step - 1, want, ready) for x in range(1, top + 1, step)]):
            for l, s in n.items():
                hit[l] |= s
    rows = []
    for f, c in food.items():
        seen, ex = set(), []
        for l in sorted(c, key=lambda l: -len(hit[norm(l)])):
            if norm(l) not in seen:
                seen.add(norm(l)); ex.append(l)
        n = len(set().union(*(hit[norm(l)] for l in c)))
        if n > 1:
            rows.append([f, group[f], n, *[x for l in (ex + ["", "", ""])[:3] for x in (l, len(hit[norm(l)]) if l else "")]])
    rows.sort(key=lambda r: -r[2])
    with open(ROOT / "docs/results/no-amount-foods-with-printed-lines.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["food", "group", "ready recipes with one of the printed lines as heading", "printed line 1", "recipes", "printed line 2", "recipes", "printed line 3", "recipes"]); w.writerows(rows)
    print(len(rows), "foods"); [print(r) for r in rows[:16]]
