"""compare_raw.py WORK LIVE_DB : raw flag of the run against the stored flag, by whether the ingredient lines are the same."""
import collections, glob, sqlite3, sys
n, rows = collections.Counter(), []
live = sqlite3.connect(f"file:{sys.argv[2]}?mode=ro", uri=True)
Q = "select url,is_raw,ingredients from recipes where language='en' and lines_total is not null"
for f in sorted(glob.glob(sys.argv[1] + "/p*/load/recipes.db")):
    for u, v, ing in sqlite3.connect(f"file:{f}?mode=ro", uri=True).execute(Q):
        o = live.execute(Q + " and url=?", (u,)).fetchone()
        k = "no stored English row" if not o else "same" if o[1] == v else "differs, " + ("same lines" if o[2] == ing else "other lines")
        n[k] += 1
        if k.startswith("differs"): rows.append((k, u, v, o[1]))
print(dict(n))
for r in rows[:25]: print(*r)
