"""Why recipes are not ready to push: the push program's own test (phase5.push_supabase.ready), recipes made for the first time in v0 apart.
Read-only. Writes docs/results/push-holds.csv (counts) and reports/push-holds-by-recipe.csv (one row per held recipe, not in git: size).
    venv/bin/python tools/push_holds.py OLD_PHASE5_DB"""
import collections, csv, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phase5 import push_supabase as P
db = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True)
old = {i for i, in sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True).execute("SELECT id FROM recipes")}
ids = dict(db.execute("SELECT url, id FROM recipes"))
by, held = P.ready(db, "none")
k = collections.Counter(("first time" if i not in old else "stored before", "ready") for v in by.values() for i in v)
with open(ROOT / "reports/push-holds-by-recipe.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["site", "address", "group", "reason"])
    for d, u, _, _, why in held:
        g = "stored before" if ids[u] in old else "first time"; k[g, why] += 1; w.writerow([d, u, g, why])
with open(ROOT / "docs/results/push-holds.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["group", "result", "recipes"]); w.writerows([*a, n] for a, n in sorted(k.items(), key=lambda x: (x[0][0], -x[1])))
print(*open(ROOT / "docs/results/push-holds.csv"), sep="")
