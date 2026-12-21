"""Ready-to-push recipes whose web address or picture link the push changes, because it strips non-Latin letters from every value.
A changed web address is also recorded as sent under the wrong name, so the recipe stays waiting. Read-only.
    venv/bin/python tools/stripped_links.py OUT.csv"""
import csv, sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phase5 import push_supabase as p
from phase5.word_decisions import OTHER_SCRIPT

db = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True)
ready = {r[0] if isinstance(r, (tuple, list)) else r for v in p.ready(db, "none")[0].values() for r in v}
rows = [(d, u, "yes" if OTHER_SCRIPT.search(u) else "", i or "", "yes" if i and OTHER_SCRIPT.search(i) else "")
        for k, d, u, i in db.execute("SELECT id, domain, url, image_url FROM recipes") if k in ready and (OTHER_SCRIPT.search(u) or i and OTHER_SCRIPT.search(i))]
with open(sys.argv[1], "w", newline="") as fh:
    csv.writer(fh).writerows([("site", "address", "address changed", "picture link", "picture link changed"), *rows])
print(len(ready), "ready; address changed", sum(r[2] == "yes" for r in rows), "; picture link changed", sum(r[4] == "yes" for r in rows))
for r in rows[:12]: print(r)
