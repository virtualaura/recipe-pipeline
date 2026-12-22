"""Per recipe and per push-list page: the stored database (v15) against v0. Read-only on both databases.

    venv/bin/python tools/recipes_old_vs_v0.py ready old|v0 WORK      (the push program's ready test on one database)
    venv/bin/python tools/recipes_old_vs_v0.py write WORK              (after both ready runs)

Stored database: /Users/laura/GitHub-mini2025/recipe-global-database/state/phase5.db. v0: state/phase5.db.
Writes, too large for git (local only):
  reports/review-v3-22DEC2026/recipes-stored-vs-v0.csv     one row per recipe in either database
  reports/review-v3-22DEC2026/push-list-pages-outcome-good-enough.csv and -not-good-enough.csv  one row per page of the push list
Writes, committed:
  docs/results/recipes-stored-vs-v0-by-site.csv            the same, counted per site
  docs/results/ready-changes-recipes.csv                   every recipe whose ready result differs, with both reasons and line counts
  docs/results/rebuild-check-exceptions.csv                every recipe or page that fails a rebuild check (ids, first dates, outcome)
"""
import collections
import csv
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OLD = Path("/Users/laura/GitHub-mini2025/recipe-global-database/state/phase5.db")
DBS = {"old": OLD, "v0": ROOT / "state/phase5.db"}
BIG = ROOT / "reports/review-v3-22DEC2026"
RES = ROOT / "docs/results"
COUNTS = ("lines_total", "lines_approved", "lines_heading", "lines_unknown", "lines_reject", "lines_pending")
t0 = time.time()


def say(m):
    print(f"{time.time() - t0:6.0f}s {m}", flush=True)


def ro(p):
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True)


def ready(side, work):
    from phase5 import push_supabase as p
    db = ro(DBS[side])
    by, held = p.ready(db, "supabase")
    out = {"ready": sorted(i for v in by.values() for i in v), "held": {h[1]: h[4] for h in held}}
    Path(work, f"ready-{side}.json").write_text(json.dumps(out))
    say(f"{side}: {len(out['ready'])} ready, {len(out['held'])} held")


def recipes(side):
    db = ro(DBS[side])
    q = f"SELECT url, id, domain, recipe_name, date_added, language, {', '.join(COUNTS)} FROM recipes"
    return {r[0]: r[1:] for r in db.execute(q)}


def write(work):
    from phase5.loader_v2 import variants
    from pipeline.records import PUSHABLE
    BIG.mkdir(parents=True, exist_ok=True)
    O, N = recipes("old"), recipes("v0")
    say(f"recipes: stored {len(O)}, v0 {len(N)}")
    R = {s: json.loads(Path(work, f"ready-{s}.json").read_text()) for s in ("old", "v0")}
    ready_id = {s: set(R[s]["ready"]) for s in R}
    skip = dict(ro(DBS["v0"]).execute("SELECT url, reason FROM load_skip"))
    keep = {u: k for u, (o, k) in variants().items() if o == "import"}

    def status(side, url, rec):
        if not rec:
            return "", "no recipe"
        if rec[0] in ready_id[side]:
            return "yes", ""
        return "no", R[side]["held"].get(url, "already pushed or not tested")

    site = collections.defaultdict(collections.Counter)
    changes, exc = [], []
    head = ["address", "site", "recipe name", "in stored", "in v0", "stored id", "v0 id", "same id",
            "stored first date", "v0 first date", "same first date", "stored language", "v0 language",
            "stored ready", "stored reason not ready", "v0 ready", "v0 reason not ready",
            *(f"stored {c}" for c in COUNTS), *(f"v0 {c}" for c in COUNTS)]
    with open(BIG / "recipes-stored-vs-v0.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        for u in sorted(O.keys() | N.keys()):
            o, n = O.get(u), N.get(u)
            dom = (n or o)[1]
            ro_, rn = status("old", u, o), status("v0", u, n)
            same_id = "" if not (o and n) else "yes" if o[0] == n[0] else "NO"
            same_d = "" if not (o and n) else "yes" if o[3] == n[3] else "NO"
            row = [u, dom, (n or o)[2], "yes" if o else "no", "yes" if n else "no", o[0] if o else "", n[0] if n else "",
                   same_id, o[3] if o else "", n[3] if n else "", same_d, o[4] if o else "", n[4] if n else "",
                   ro_[0], ro_[1], rn[0], rn[1], *(o[5:] if o else [""] * 6), *(n[5:] if n else [""] * 6)]
            w.writerow(row)
            c = site[dom]
            c["recipes stored"] += bool(o)
            c["recipes v0"] += bool(n)
            c["stored recipes kept, same id and first date"] += bool(o and n and same_id == "yes" and same_d == "yes")
            c["stored recipes missing in v0"] += bool(o and not n)
            c["stored recipes with another id or first date"] += bool(o and n and "NO" in (same_id, same_d))
            c["new recipes in v0"] += bool(n and not o)
            c["ready stored"] += ro_[0] == "yes"
            c["ready v0"] += rn[0] == "yes"
            c["ready in both"] += ro_[0] == rn[0] == "yes"
            kind = ("no longer ready" if ro_[0] == "yes" and rn[0] != "yes" else
                    "newly ready, stored before" if o and rn[0] == "yes" and ro_[0] != "yes" else
                    "newly ready, new recipe" if not o and rn[0] == "yes" else "")
            if kind:
                c[kind] += 1
                changes.append([kind, *row])
            if (o and not n) or "NO" in (same_id, same_d):
                exc.append(["stored recipe missing in v0" if not n else "another id or first date", *row[:11]])
    say("recipes written")

    ids = collections.Counter(n[0] for n in N.values())
    exc += [["id used twice", u, n[1], n[2], "", "yes", "", n[0]] for u, n in N.items() if ids[n[0]] > 1]
    with open(PUSHABLE, newline="") as fh, open(BIG / "push-list-pages-outcome.csv", "w", newline="") as out:
        w = csv.writer(out)
        w.writerow(["address", "site", "good enough (pushable)", "reason not good enough", "outcome in v0", "recipe address", "recipe id"])
        for r in csv.DictReader(fh):
            u, dom = r["url"], r["domain"]
            if r["pushable"] != "1":
                w.writerow([u, dom, "no", r["fail_reason"], "not made into a recipe: not good enough", "", ""])
                site[dom]["push list: not good enough"] += 1
                continue
            k = keep.get(u, u)
            if u in N:
                o, ru, rid = "recipe", u, N[u][0]
            elif k in N:
                o, ru, rid = "other spelling of a recipe", k, N[k][0]
            elif u in skip:
                o, ru, rid = "skipped: " + skip[u], "", ""
            else:
                o, ru, rid = "NO RECIPE AND NO REASON", "", ""
                exc.append(["push-list page without recipe or reason", u, dom])
            w.writerow([u, dom, "yes", "", o, ru, rid])
            site[dom]["push list good enough: " + (o if not o.startswith("skipped") else "skipped")] += 1
    say("push list written")

    cols = sorted({k for c in site.values() for k in c})
    with open(RES / "recipes-stored-vs-v0-by-site.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["site", *cols])
        tot = collections.Counter()
        for d in sorted(site):
            w.writerow([d, *(site[d][k] for k in cols)])
            tot.update(site[d])
        w.writerow(["ALL SITES", *(tot[k] for k in cols)])
    with open(RES / "ready-changes-recipes.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["change", *head])
        w.writerows(sorted(changes, key=lambda r: (r[0], r[2], r[1])))
    with open(RES / "rebuild-check-exceptions.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["failed check", *head[:11]])
        w.writerows(exc)
    for k in cols:
        print(k, tot[k])
    say(f"{len(changes)} ready changes, {len(exc)} exceptions")


def split():
    """push-list-pages-outcome.csv in two files a spreadsheet can open (at most 1,048,576 rows each)."""
    src = BIG / "push-list-pages-outcome.csv"
    with open(src, newline="") as fh:
        r = csv.reader(fh)
        head = next(r)
        outs = {v: open(BIG / f"push-list-pages-outcome-{n}.csv", "w", newline="") for v, n in (("yes", "good-enough"), ("no", "not-good-enough"))}
        ws = {v: csv.writer(f) for v, f in outs.items()}
        for w in ws.values():
            w.writerow(head)
        for row in r:
            ws[row[2]].writerow(row)
    for f in outs.values():
        f.close()
    src.unlink()


if __name__ == "__main__":
    if sys.argv[1] == "split":
        split()
    elif sys.argv[1] == "ready":
        ready(sys.argv[2], sys.argv[3])
    else:
        write(sys.argv[2])
        split()
