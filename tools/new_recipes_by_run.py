"""new_recipes_by_run.py V15_PHASE5_DB : recipes in v0 without a recipe at the same address in v15, by the run that added them
(time of date_added, ten-minute steps). 21 Dec: rebuild rounds 11:40-13:39, two new sites 13:40, `records --new` 14:10.
Read-only. Writes docs/results/new-recipes-by-run.csv and docs/results/new-recipes-records-new.csv (the recipes of `records --new`)."""
import collections, csv, sqlite3, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
c = sqlite3.connect(f"file:{R}/state/phase5.db?mode=ro", uri=True)
c.execute("ATTACH ? AS o", (f"file:{sys.argv[1]}?mode=ro",))
rows = c.execute("SELECT url, domain, language, lines_total, lines_approved, lines_heading, date_added FROM recipes r "
                 "WHERE NOT EXISTS (SELECT 1 FROM o.recipes x WHERE x.url = r.url)").fetchall()
def run(d, dom):
    if dom in ("laurafuentes.com", "thenovicechefblog.com") and d.startswith("2026-12-21T13:4"): return "two sites learned on 21 Dec"
    if d.startswith("2026-12-21T14:1"): return "records --new, 21 Dec 14:10"
    if "2026-12-21T11:40" <= d < "2026-12-21T13:40": return "rebuild rounds, 21 Dec 11:40-13:39"
    return "other: " + d[:13]
n, later = collections.Counter(), []
for u, dom, lang, t, a, h, d in rows:
    k = run(d, dom); n[k] += 1
    if k.startswith("records --new"): later.append((u, dom, lang, t, a, h, d))
with open(R / "docs/results/new-recipes-by-run.csv", "w", newline="") as fh:
    csv.writer(fh).writerows([("run", "recipes"), *n.most_common(), ("all new recipes", len(rows))])
with open(R / "docs/results/new-recipes-records-new.csv", "w", newline="") as fh:
    csv.writer(fh).writerows([("url", "site", "language", "lines", "lines approved", "headings", "date_added"), *sorted(later)])
for k, v in n.most_common(): print(k, v, sep=": ")
print("all", len(rows))
