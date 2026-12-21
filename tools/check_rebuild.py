"""Checks a rebuilt state/phase5.db against the database it started from (read-only).
    venv/bin/python tools/check_rebuild.py ORIGINAL_PHASE5_DB OUT.csv
Every pushable address must be a recipe, another spelling of one, or a skip row with a reason; ids, first dates and
addresses of the original recipes must be kept; ids must be unique. Exit code 1 when a check fails."""
import collections, csv, sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phase5.loader_v2 import variants
from pipeline.records import DB, PUSHABLE

ro = lambda p: sqlite3.connect(f"file:{p}?mode=ro", uri=True)
new, old = ro(DB), ro(sys.argv[1])
N = {u: (i, d) for i, u, d in new.execute("SELECT id, url, date_added FROM recipes")}
O = {u: (i, d) for i, u, d in old.execute("SELECT id, url, date_added FROM recipes")}
skip = {u: r for u, r in new.execute("SELECT url, reason FROM load_skip")}
keep = {u: k for u, (o, k) in variants().items() if o == "import"}
out = collections.Counter()
with open(PUSHABLE, newline="") as fh:
    for r in csv.DictReader(fh):
        if r["pushable"] != "1":
            continue
        u = r["url"]
        out["pushable: " + ("recipe" if u in N else "other spelling of a recipe" if keep.get(u, u) in N
                            else "skipped, " + skip[u] if u in skip else "NO RECIPE AND NO REASON")] += 1
bad = collections.Counter()
bad["original recipes missing"] = sum(u not in N for u in O)
bad["original recipes with another id or first date"] = sum(u in N and N[u] != O[u] for u in O)
bad["ids used twice"] = len(N) - len({i for i, _ in N.values()})
bad["address stored twice"] = new.execute("SELECT count(*) FROM recipes").fetchone()[0] - len(N)
bad["recipes without processing row"] = new.execute(
    "SELECT abs((SELECT count(*) FROM recipes) - (SELECT count(*) FROM recipe_processing))").fetchone()[0]
bad["pushable without recipe or reason"] = out["pushable: NO RECIPE AND NO REASON"]
rows = [("original recipes", len(O)), ("recipes", len(N)), ("new recipes", sum(u not in O for u in N)), *sorted(out.items()), *bad.items()]
with open(sys.argv[2], "w", newline="") as fh:
    csv.writer(fh).writerows([("measure", "value"), *rows])
for r in rows:
    print(*r, sep=": ")
sys.exit(any(bad.values()))
