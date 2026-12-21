"""Pages of the push list (pushable = 1) that have no row in phase4.db `page`: is_raw cannot read their method text.
v15 stores them as "not raw" without a message. Read-only.
    venv/bin/python -I tools/no_page_row.py OUT.csv [PHASE4_DB ...]"""
import collections, csv, sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv"
out, dbs = sys.argv[1], sys.argv[2:] or [str(ROOT / "state/phase4.db")]
rows = [r for r in csv.DictReader(open(LIST)) if r["pushable"] == "1"]
found = {}
for db in dbs:
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    have = {u for (u,) in c.execute("SELECT url FROM page INDEXED BY sqlite_autoindex_page_1")}
    found[db] = {r["url"] for r in rows if r["url"] not in have}
    print(db, len(have), "page addresses;", len(rows), "pushable,", len(found[db]), "without a row", flush=True)
bad = found[dbs[0]]
with open(out, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["url", "domain"]); w.writerows((r["url"], r["domain"]) for r in rows if r["url"] in bad)
print(collections.Counter(r["domain"] for r in rows if r["url"] in bad).most_common(15))
print("same in all databases:", all(v == bad for v in found.values()))
