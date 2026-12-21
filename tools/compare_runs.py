"""compare_runs.py DOMAIN ... : the two newest template runs of a site in state/cc-templates.db, page by page and field by field."""
import collections, sqlite3, sys
from pathlib import Path
c = sqlite3.connect(f"file:{Path(__file__).resolve().parents[1] / 'state/cc-templates.db'}?mode=ro", uri=True)
bad = 0
for d in sys.argv[1:]:
    new, old = [r[0] for r in c.execute("SELECT run_id FROM run WHERE domain=? AND page_limit IS NULL ORDER BY run_id DESC LIMIT 2", (d,))]
    P = lambda r: {x[0]: x[1:] for x in c.execute("SELECT url, level, checks_json, error FROM page WHERE run_id=?", (r,))}
    F = lambda r: {x[:2]: x[2:] for x in c.execute("SELECT url, field, * FROM field WHERE run_id=?", (r,))}
    a, b = P(new), P(old)
    n = collections.Counter({"pages": len(a), "same page row": sum(a[u] == b.get(u) for u in a), "pages only in one run": len(a.keys() ^ b.keys())})
    x, y = F(new), F(old)
    drop = 2 + [r[1] for r in c.execute("PRAGMA table_info(field)")].index("run_id") - 2
    cut = lambda t: t[:drop] + t[drop + 1:]
    n["fields"], n["same field row"] = len(x), sum(k in y and cut(x[k]) == cut(y[k]) for k in x)
    bad += n["pages"] != n["same page row"] or n["fields"] != n["same field row"]
    print(d, "runs", new, old, dict(n))
sys.exit(bool(bad))
