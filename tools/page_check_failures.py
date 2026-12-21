"""Pages the push list leaves out because of the name / ingredients / image checks: which check failed. The method check compares the foods named in
the method with the ingredient lines. Newest run of each site. Read-only. Writes docs/results/page-check-failures.csv"""
import collections, csv, json, sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
con = sqlite3.connect(f"file:{ROOT}/state/cc-templates.db?mode=ro", uri=True)
k, words, n = collections.Counter(), collections.Counter(), 0
for r in csv.DictReader(open(ROOT / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv")):
    n += 1
    if r["pushable"] == "1" or r["cat1"] == "1":
        k["passes these checks"] += 1; continue
    x = con.execute("SELECT checks_json FROM page WHERE run_id=? AND url=?", (r["run_id"], r["url"])).fetchone()
    c = json.loads(x[0] or "{}") if x else {}
    ing, end, m = c.get("ingredients"), c.get("end_check"), c.get("method_check")
    if m == "unlisted_food" and end == "confirmed":
        k["only the method check: a food in the method is not in the ingredient lines"] += 1
        words.update(c.get("method_unlisted_beyond_seasoning") or [])
    else:
        k[f"ingredients {ing}, list end {end}, method {m}, name {c.get('name')}, image {c.get('image')}"] += 1
with open(ROOT / "docs/results/page-check-failures.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["result", "pages"]); w.writerows(k.most_common()); w.writerow([]); w.writerow(["food not found in the lines", "pages"]); w.writerows(words.most_common(40))
print(n, k.most_common(14), words.most_common(15))
