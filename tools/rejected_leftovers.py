"""Rows that are still in the databases of v0 for the sites on the reject list, per table, as the reject page would list them
(common.reject_domains.preview). Read-only. Writes docs/results/rejected-leftovers.csv.   venv/bin/python tools/rejected_leftovers.py"""
import collections, csv, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common import reject_domains as rd
paths = rd._paths()
rows = rd.read_list()
cons = rd._open(paths, write=False)
out, files = collections.Counter(), collections.Counter()
dom = {}
for t in rd.TARGETS:                       # the distinct domains of a table are read once, not once per site
    con = cons.get(t.db)
    if con is None or t.table not in rd._tables(con) or t.by != "domain" or t.action != "delete":
        continue
    vals = {v for (v,) in con.execute(f"SELECT DISTINCT domain FROM {t.table}")}
    for r in rows:
        hit = [v for v in vals if rd.matches(v, r["domain"])]
        if hit:
            q = ",".join("?" * len(hit))
            out[r["domain"], r["status"], f"{t.db}.{t.table}"] += con.execute(f"SELECT count(*) FROM {t.table} WHERE domain IN ({q})", hit).fetchone()[0]
with open(ROOT / "docs/results/rejected-leftovers.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["site", "status on the reject list", "table", "rows"]); w.writerows([*k, n] for k, n in out.most_common())
t = collections.Counter(); s = collections.defaultdict(set)
for (d, _, tab), n in out.items():
    t[tab] += n; s[tab].add(d)
print({k: (n, len(s[k])) for k, n in t.most_common()})
