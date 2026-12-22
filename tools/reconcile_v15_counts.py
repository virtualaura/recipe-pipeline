"""Two gaps named by the Cursor review of 22 Dec, settled on the databases themselves (read-only):
  1. 697,446 (simple count of 21 Dec: English, every line approved, headings <= 30%) against 697,365 (the push program's own test).
  2. 778,429 English recipes in the v15 database against 776,551 English recipes compared after the rebuild.
    venv/bin/python tools/reconcile_v15_counts.py V15_PHASE5_DB          writes docs/results/reconcile-v15-counts.csv"""
import collections, csv, sqlite3, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ro = lambda p: sqlite3.connect(f"file:{p}?mode=ro", uri=True)
SIMPLE = "language='en' AND lines_total=lines_approved AND lines_total>0 AND 1.0*lines_heading/lines_total<=0.3"

def gap1(old):
    from phase5 import push_supabase as p
    c = ro(old)
    simple = {u for (u,) in c.execute(f"SELECT url FROM recipes WHERE {SIMPLE}")}
    ready, held = p.ready(c, "none")
    why = {h[1]: h[4] for h in held}
    return collections.Counter(why.get(u, "ready") for u in simple)

def part(job):
    old, lo, hi = job
    o, n = ro(old), ro(ROOT / "state/phase5.db")
    out = collections.Counter()
    for u, in o.execute("SELECT url FROM recipes WHERE language='en' AND rowid BETWEEN ? AND ?", (lo, hi)):
        r = n.execute("SELECT language FROM recipes WHERE url=?", (u,)).fetchone()
        out["missing in v0" if r is None else "English in v0" if r[0] == "en" else f"v0 language {r[0]}"] += 1
    return out

if __name__ == "__main__":
    old = sys.argv[1]
    top = ro(old).execute("SELECT max(rowid) FROM recipes").fetchone()[0]; step = top // 10 + 1
    with ProcessPoolExecutor(6) as pool:
        f1 = pool.submit(gap1, old)
        g2 = sum(pool.map(part, [(old, x, x + step - 1) for x in range(1, top + 1, step)]), collections.Counter())
        g1 = f1.result()
    pushable = {r["url"] for r in csv.DictReader(open(ROOT / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv")) if r["pushable"] == "1"}
    o, n = ro(old), ro(ROOT / "state/phase5.db")
    # English in both, but not part of the rebuild: the address is not on the push list, so v0 kept the stored recipe as it was
    eng = {u for (u,) in o.execute("SELECT url FROM recipes WHERE language='en'")}
    v0en = {u for (u,) in n.execute("SELECT url FROM recipes WHERE language='en'")}
    kept = len((eng & v0en) - pushable)
    rows = [("1. simple count of 21 Dec", sum(g1.values()))] + [(f"1. of these, push test: {k}", v) for k, v in g1.most_common()]
    rows += [("2. English in v15", len(eng))] + [(f"2. {k}", v) for k, v in g2.most_common()]
    rows += [("2. English in both, address not on the push list (kept, not rebuilt)", kept)]
    with open(ROOT / "docs/results/reconcile-v15-counts.csv", "w", newline="") as fh:
        csv.writer(fh).writerows([("measure", "recipes"), *rows])
    for r in rows: print(*r, sep=": ", flush=True)
