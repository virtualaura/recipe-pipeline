"""compare_runs.py DOMAIN[:OLD_RUN] ... : the two newest template runs of a site in state/cc-templates.db, page by page and field by field."""
import collections, sqlite3, sys
from pathlib import Path
c = sqlite3.connect(f"file:{Path(__file__).resolve().parents[1] / 'state/cc-templates.db'}?mode=ro", uri=True)
bad = 0
for arg in sys.argv[1:]:
    d, _, given = arg.partition(":")
    new, old = [r[0] for r in c.execute("SELECT run_id FROM run WHERE domain=? AND page_limit IS NULL ORDER BY run_id DESC LIMIT 2", (d,))]
    old = int(given or old)
    P = lambda r: {x[0]: x[1:] for x in c.execute("SELECT url, level, checks_json, error FROM page WHERE run_id=?", (r,))}
    F = lambda r: {x[:2]: x[2:] for x in c.execute("SELECT url, field, * FROM field WHERE run_id=?", (r,))}
    a, b = P(new), P(old)
    n = collections.Counter({"pages": len(a), "same page row": sum(a[u] == b.get(u) for u in a), "pages only in one run": len(a.keys() ^ b.keys())})
    x, y = F(new), F(old)
    drop = 2 + [r[1] for r in c.execute("PRAGMA table_info(field)")].index("run_id") - 2
    cut = lambda t: t[:drop] + t[drop + 1:]
    n["fields"], n["same field row"] = len(x), sum(k in y and cut(x[k]) == cut(y[k]) for k in x)
    n["pages in both"] = len(a.keys() & b.keys())
    n["fields of pages in both"] = sum(k[0] in b for k in x)
    diff = [k for k in x if k in y and cut(x[k]) != cut(y[k])]
    bad += n["pages in both"] != n["same page row"] or n["fields of pages in both"] != n["same field row"]
    for k in diff[:5]: print("  ", k, cut(x[k])[3:6], "|", cut(y[k])[3:6])
    print(d, "runs", new, old, dict(n))
sys.exit(bool(bad))
