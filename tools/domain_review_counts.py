"""domain_review_counts.py OLD_REPO : the reviewed site set in state/crawl-new.db against the first web search (old state/, read only)."""
import csv, sqlite3, sys
from pathlib import Path
R, O = Path(__file__).resolve().parents[1], Path(sys.argv[1])
ro = lambda p: sqlite3.connect(f"file:{p}?mode=ro", uri=True)
bare = lambda d: (d or "").lower().removeprefix("www.")
c = ro(R / "state/crawl-new.db"); rows = []
add = lambda k, v: rows.append((k, v))
kept = {bare(d) for (d,) in c.execute("SELECT domain FROM domains")}
add("crawl-new.db: sites", c.execute("SELECT count(*) FROM domains").fetchone()[0])
for col in ("status", "fetch_tier"):
    for k, n in c.execute(f"SELECT {col}, count(*) FROM domains GROUP BY 1 ORDER BY 2 DESC"): add(f"crawl-new.db: sites, {col} {k}", n)
add("crawl-new.db: sites checked for new pages at least once", c.execute("SELECT count(*) FROM domains WHERE last_checked_at IS NOT NULL").fetchone()[0])
for k, n in c.execute("SELECT status, count(*) FROM urls GROUP BY 1 ORDER BY 2 DESC"): add(f"crawl-new.db: addresses {k}", n)
for f in ("discovery.db", "crawl.db"):
    d = ro(O / "state" / f); 
    s = {bare(x) for (x,) in d.execute("SELECT domain FROM domains" if f == "crawl.db" else "SELECT domain FROM evidence WHERE is_recipe_site = 'yes'")}
    add(f"{f}: " + ("sites" if f == 'crawl.db' else 'sites judged a recipe site'), len(s)); add(f"{f}: sites also in crawl-new.db", len(s & kept))
p = ro(R / "state/pages-new.db")
for k, n in p.execute("SELECT state, count(*) FROM pages GROUP BY 1 ORDER BY 2 DESC"): add(f"pages-new.db: addresses {k}", n)
t = {r[0] for r in ro(R / "state/cc-templates.db").execute("SELECT DISTINCT domain FROM template_version")}
add("sites with a template", len(t)); add("reviewed sites with a template", len(t & kept))
csv.writer(open(R / "docs/results/domain-review-counts.csv", "w", newline="")).writerows([("measure", "count"), *rows])
[print(*r, sep=": ") for r in rows]
