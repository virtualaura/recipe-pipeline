"""What the legacy databases change in v0 today. Read-only on every database.

Writes docs/results/legacy-db-use.csv: one row per use, with the program that reads the file and the count.
Run: venv/bin/python tools/legacy_use.py
"""
import csv
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "state"
OUT = ROOT / "docs/results/legacy-db-use.csv"
t0 = time.time()


def ro(name):
    c = sqlite3.connect(f"file:{S / name}?mode=ro", uri=True)
    for db in ("legacy-join", "legacy-verify"):
        c.execute(f"ATTACH 'file:{S / db}.db?mode=ro' AS '{db.replace('-', '_')}'")
    return c


def say(msg):
    print(f"{time.time() - t0:6.1f}s {msg}", flush=True)


rows = []
p5 = ro("phase5.db")

n = p5.execute("SELECT count(*) FROM recipes").fetchone()[0]
rows.append(("phase5.db", "recipes in v0", "", n))
say("recipes")

q = """SELECT count(*),
              sum(r.source_name IS NOT NULL AND r.source_name != r.domain),
              sum(j.date_published IS NOT NULL AND j.date_published != '')
       FROM recipes r JOIN legacy_join.recipe j ON j.url = r.url"""
with_row, named, dated = p5.execute(q).fetchone()
rows.append(("legacy-join.db", "recipes with a row (source name and publication date come from it)",
              "phase5/loader_v2.py", with_row))
rows.append(("legacy-join.db", "of these: source name is not the site name", "phase5/loader_v2.py", named))
rows.append(("legacy-join.db", "of these: the row holds a publication date (the loader uses it when the page gives none; how many recipes took it is not counted)",
              "phase5/loader_v2.py", dated))
say("join")

q = """SELECT count(*) FROM recipes r WHERE r.date_published IS NOT NULL AND r.date_published != ''"""
rows.append(("phase5.db", "recipes with a publication date (from page or legacy-join.db)", "", p5.execute(q).fetchone()[0]))

for reason, prog in (("verify.db status", "phase5/loader_v2.py"),
                     ("redirects to a new address (P5-R40)", "phase5/loader_v2.py")):
    k = p5.execute("SELECT count(*) FROM load_skip WHERE reason = ?", (reason,)).fetchone()[0]
    rows.append(("legacy-verify.db", f"pages not made into a recipe, reason '{reason}'", prog, k))
say("verify skips")
k = p5.execute("SELECT count(*) FROM load_skip WHERE reason = 'merged spelling (P5-R36)'").fetchone()[0]
rows.append(("phase5.db", "pages skipped as another spelling of an address already made into a recipe ('merged spelling (P5-R36)')",
             "phase5/loader_v2.py", k))

k = p5.execute("SELECT count(*) FROM legacy_verify.recipe WHERE redirect_to_url IS NOT NULL").fetchone()[0]
rows.append(("legacy-verify.db", "addresses with a recorded redirect (the template step leaves out those that end at a new address, not only a www. or scheme change; that part is not counted)",
              "phase4/cc-templates/domain_run.py", k))

hy = sqlite3.connect(f"file:{S / 'legacy-hygiene.db'}?mode=ro", uri=True)
for status, k in hy.execute("SELECT status, count(*) FROM do_not_chase_url GROUP BY 1 ORDER BY 2 DESC"):
    rows.append(("legacy-hygiene.db", f"addresses not queued again, status '{status}'", "pipeline/refresh.py", k))
k = hy.execute("SELECT count(*) FROM legacy_domain").fetchone()[0]
rows.append(("legacy-hygiene.db", "dead sites not read for new addresses", "pipeline/refresh.py", k))
say("hygiene")

pg = sqlite3.connect(f"file:{S / 'pages.db'}?mode=ro", uri=True)
k, d = pg.execute("SELECT count(*), count(DISTINCT domain) FROM pages WHERE gcs_html IS NOT NULL AND gcs_html != ''").fetchone()
rows.append(("pages.db", "saved pages with a bucket file name (the reject program deletes these files)",
             "common/reject_domains.py", k))
rows.append(("pages.db", "sites of these pages", "common/reject_domains.py", d))
say("pages")

with OUT.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["database", "use", "program that reads it", "count"])
    w.writerows(rows)
for r in rows:
    print(*r, sep=" | ")
print(f"wrote {OUT} in {time.time() - t0:.0f}s", file=sys.stderr)
