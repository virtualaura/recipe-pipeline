"""Every push-list page held back by the name / ingredients / image checks (cat1 not passed), with the check values
stored by phase4/cc-templates/checks.py at template apply (cc-templates.db page.checks_json, newest run of the site).
Read-only. Same selection as tools/page_check_failures.py.

    venv/bin/python tools/page_check_detail.py
Writes docs/results/page-check-method-pages.csv: pages held by the method check alone, with the method source,
       the foods named in the method and not in the ingredient lines, and the page's ingredient lines;
       docs/results/page-check-other-pages.csv: the other held pages, with each check value.
"""
import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
con = sqlite3.connect(f"file:{ROOT}/state/cc-templates.db?mode=ro", uri=True)
RES = ROOT / "docs/results"
j = lambda x: " | ".join(x or [])
m_rows, o_rows = [], []
for r in csv.DictReader(open(ROOT / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv")):
    if r["pushable"] == "1" or r["cat1"] == "1":
        continue
    x = con.execute("SELECT checks_json FROM page WHERE run_id=? AND url=?", (r["run_id"], r["url"])).fetchone()
    c = json.loads(x[0] or "{}") if x else {}
    if c.get("method_check") == "unlisted_food" and c.get("end_check") == "confirmed":
        f = con.execute("SELECT value_json FROM field WHERE run_id=? AND url=? AND field='ingredients'",
                        (r["run_id"], r["url"])).fetchone()
        rows = [y.get("text") for y in json.loads(f[0] or "[]")] if f and f[0] else []
        m_rows.append((r["url"], r["domain"], r["run_id"], c.get("method_source"), j(c.get("method_unlisted_beyond_seasoning")),
                       j(c.get("method_unlisted_on_page")), j(c.get("method_unlisted")), j(c.get("rows_without_food")),
                       len(rows), " | ".join(t or "" for t in rows)))
    else:
        o_rows.append((r["url"], r["domain"], r["run_id"], r["fail_reason"], c.get("ingredients"), c.get("end_check"),
                       c.get("end_detail"), c.get("method_check"), j(c.get("method_unlisted_beyond_seasoning")),
                       c.get("name"), c.get("image"), "no checks stored" if not x else ""))
with open(RES / "page-check-method-pages.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("address", "site", "run", "method taken from", "foods that hold the page (in an unmatched amount line on the page, or a row lost its food)",
                "foods also in an amount line on the page that no row matches", "all foods in the method not in the rows",
                "rows with an amount and no food", "ingredient rows", "ingredient rows read by the template"))
    w.writerows(m_rows)
with open(RES / "page-check-other-pages.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("address", "site", "run", "push-list reason", "ingredients check", "list end check", "list end detail",
                "method check", "foods that hold the page", "name check", "image check", "note"))
    w.writerows(o_rows)
print(len(m_rows), "method-only pages;", len(o_rows), "other held pages")
