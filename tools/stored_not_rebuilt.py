"""Stored recipes that the full check does not rebuild (read-only on state/phase5.db).

    venv/bin/python tools/stored_not_rebuilt.py OUT.csv
tools/full_check.py rebuilds the recipes of pipeline.records.groups on the pushable list, each stored under its kept address
(phase5/loader_v2.py, url=keep). Two counts, never to be mixed:
- "kept address not rebuilt": the stored address is not the kept address of any group. This is the count of recipes outside the check.
- "address in no group": the stored address is not any spelling in the groups. A kept address that is itself not on the pushable list
  is in this count although its recipe is rebuilt from another spelling.
One row per stored recipe that is in either count, with a yes/no column for each; OUT with -counts before .csv holds the totals.
"""
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import records as rec

HEAD = ("address", "site", "language", "kept address not rebuilt", "address in no group", "on the pushable list")


def missing(db=None, spellings=None):
    """(rows, counts) of the stored recipes against the groups of the pushable list."""
    with open(rec.PUSHABLE, newline="") as fh:
        listed = {r["url"]: r["pushable"] for r in csv.DictReader(fh)}
    if spellings is None:
        from phase5.loader_v2 import variants
        spellings = {u: keep for u, (outcome, keep) in variants().items() if outcome == "import"}
    groups = rec.groups({u for u, p in listed.items() if p == "1"}, spellings)
    kept = {spellings.get(g[0], g[0]) for g in groups}
    every = {u for g in groups for u in g}
    rows, stored, seen = [], 0, set()
    con = rec.ro(db or rec.DB)
    for url, site, language in con.execute("SELECT url, domain, language FROM recipes"):
        stored += 1
        seen.add(url)
        a, b = url not in kept, url not in every
        if a or b:
            state = {"1": "yes", None: "not on the list"}.get(listed.get(url), "marked not pushable")
            rows.append((url, site, language, "yes" if a else "no", "yes" if b else "no", state))
    con.close()
    rows.sort(key=lambda r: (r[3] != "yes", r[0]))
    out = [r for r in rows if r[3] == "yes"]
    counts = [("stored recipes", stored), ("recipe addresses the full check rebuilds", len(kept)),
              ("stored recipes whose kept address is not rebuilt", len(out)),
              *((f"of these, language {k}", n) for k, n in sorted(Counter(r[2] for r in out).items(), key=str)),
              *((f"of these, pushable list: {k}", n) for k, n in sorted(Counter(r[5] for r in out).items())),
              ("stored recipes whose address is in no group", sum(r[4] == "yes" for r in rows)),
              ("addresses to rebuild without a stored recipe", len(kept - seen))]
    return rows, counts


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    rows, counts = missing()
    for path, table in ((out, [HEAD, *rows]), (out.with_name(out.stem + "-counts.csv"), [("measure", "value"), *counts])):
        with open(path, "w", newline="") as fh:
            csv.writer(fh).writerows(table)
    for k, n in counts:
        print(f"{k}: {n}")
