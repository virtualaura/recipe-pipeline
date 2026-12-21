"""Recipes whose title has a raw-dish word (RAW_TITLE) and no decision in IS-RAW-TITLE-CODES.csv, as is_raw_v4_score.py looks it up.
English recipes with an ALCOHOL or JUNK food are "not raw" by rule and need no decision; they are left out. Read-only.
    venv/bin/python tools/raw_titles_undecided.py"""
import collections, csv, json, sqlite3, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "is-raw-cleanup-16DEC2026")]
from is_raw_v4_title_units import RAW_TITLE
from is_raw_v4_extract import SKIP_CLASS, classes
from phase5 import push_supabase as P
db = sqlite3.connect(f"file:{ROOT}/state/phase5.db?mode=ro", uri=True)
code = {r["recipe_name"].lower() for r in csv.DictReader(open(ROOT / "input/masters/helper-files/IS-RAW-TITLE-CODES.csv")) if r["code"]}
ready = {r[0] if isinstance(r, (tuple, list)) else r for v in P.ready(db, "none")[0].values() for r in v}
k, out, sites = collections.Counter(), [], set()
for i, n, d, u, raw, ing in db.execute("SELECT id, recipe_name, domain, url, is_raw, ingredients FROM recipes WHERE language = 'en' AND lines_total IS NOT NULL"):
    if i in ready:
        sites.add(d)
    n = " ".join((n or "").split())
    if RAW_TITLE.search(n):
        k["titles with a raw-dish word"] += 1
        if n.lower() not in code:
            foods = [f for l in json.loads(ing or "[]") for f in (l.get("foods") or [l])]
            if {c.split(":")[0] for f in foods for c in classes(f)} & SKIP_CLASS:
                k["without a decision, alcohol or junk: not needed"] += 1
                continue
            k["without a decision"] += 1; k["without a decision, ready"] += i in ready
            k[f"without a decision, flag now {raw}"] += 1
            out.append([n, {"1": "raw", "0": "not raw"}.get(raw, "empty"), "yes" if i in ready else "no", u])
with open(ROOT / "docs/results/raw-titles-undecided.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["title", "raw flag now", "ready to push", "address"]); w.writerows(sorted(out))
print(k, len({o[0].lower() for o in out}), "different titles;", len(sites), "sites with a ready recipe")
