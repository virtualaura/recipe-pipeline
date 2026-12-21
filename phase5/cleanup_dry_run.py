"""Plan v6 step 8a: the dry run. Python, read-only on state/phase5.db, writes reports only. No LLM.

Every recipe stored in state/phase5.db (every language) goes through phase5.cleanup_transform.transform, the same
transform the step 8c write uses, in memory. The fit checks of plan v6 8a run on every line; every failure is listed
with its printed line and URL.

Run: python3 -m phase5.cleanup_dry_run --dir ingredient-cleanup/plain-check-10NOV2026/top3000 --stamp 10NOV2026
Writes ingredient-cleanup/dry-run-<stamp>/: summary.md, fit-failures.csv. Outside git: output/dry-run-food-pairs-<stamp>.csv
(old food, new food, why, lines, 3 printed lines) and output/dry-run-changed-urls-<stamp>.csv.gz (id, url, hash of the
stored ingredients, changes yes/no, accepted share) for the step 8c write.
"""
import argparse
import csv
import gzip
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict

from phase5.cleanup_transform import Context, transform
from phase5.common import ROOT
from phase5.pile_counts import OUT

DB = ROOT / "state" / "phase5.db"


def cleanup_lines(path):
    """Yield (url, lines) of the cleanup run, in its order."""
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for l in fh:
            d = json.loads(l)
            yield d.get("url"), d.get("ingredients") or []


def stored_with_cleanup(con, run, limit=0):
    """Yield (id, url, raw_json, old_lines or None, cleanup lines or None, note) in stored order (rowid).

    Plan v7 5.8.2 row 5 (step 9a): the cleanup lines are looked up by URL, not paired in step, so a reload or a removal
    no longer shifts every later recipe. An English recipe missing from the cleanup run, or whose line count differs,
    gets the naming step on its stored lines (phase5.loader.naming / line_food_keys, as the loader does); not-recipe and
    foreign-food recipes are left out, as phase5/food_cleanup.py leaves them out."""
    from phase5.food_po_rulings import FOREIGN_RECIPE_URLS, NOT_RECIPE_URLS
    from phase5.loader import line_food_keys, naming
    by_url = {}
    with gzip.open(run, "rt", encoding="utf-8") as fh:              # url -> the run's JSON text, parsed when used
        for l in fh:
            k = l.find('"url": ')
            u = json.loads(l[k + 7:l.index('",', k) + 1]) if k >= 0 else json.loads(l).get("url")
            by_url[u] = l

    def stored():                                  # in batches by rowid, so a caller may update between batches
        last, done = -1, 0
        while True:
            batch = con.execute("SELECT rowid, id, url, ingredients, domain, language FROM recipes WHERE rowid > ? "
                                "ORDER BY rowid LIMIT 5000", (last,)).fetchall()
            if not batch:
                return
            for row in batch:
                if limit and done >= limit:
                    return
                done += 1
                yield row[1:]
            last = batch[-1][0]

    for rid, url, raw_json, domain, language in stored():
        try:
            old = json.loads(raw_json) if raw_json else []
        except ValueError:
            yield rid, url, raw_json, None, None, "ingredients not valid JSON"; continue
        if not isinstance(old, list):
            yield rid, url, raw_json, None, None, "ingredients not a list"; continue
        cl, note = None, "not in the cleanup run (non-English, not-recipe, foreign)"
        line = by_url.get(url)
        if line is not None:
            cl = json.loads(line).get("ingredients") or []
            note = "naming step applied"
            if len(cl) != len(old):
                cl, note = None, "lines changed since the cleanup run"
        if cl is None and language == "en" and url not in NOT_RECIPE_URLS and url not in FOREIGN_RECIPE_URLS \
                and all(isinstance(x, dict) for x in old):
            vocab, rulings, cache = naming()
            cl = [line_food_keys(dict(x), domain, vocab, rulings, cache) for x in old]
            note = "naming step applied (run now: missing from the cleanup run or lines changed)"
        yield rid, url, raw_json, old, cl, note


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True); ap.add_argument("--stamp", default="10NOV2026")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    from phase5.po_marks import require_answered; require_answered()     # plan v7 5.9 item 1: no open PO mark unanswered
    ctx = Context(a.dir)
    run = max(OUT.glob("food-cleanup-*.jsonl.gz"))
    dest = ROOT / "ingredient-cleanup" / f"dry-run-{a.stamp}"
    dest.mkdir(exist_ok=True)
    n = Counter(); fails = Counter(); fail_rows = []; pairs = defaultdict(lambda: [0, Counter()]); band = Counter()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    changed_p = OUT / f"dry-run-changed-urls-{a.stamp}.csv.gz"
    with gzip.open(changed_p, "wt", encoding="utf-8", newline="") as fo:
        cw = csv.writer(fo); cw.writerow(["id", "url", "ingredients_sha1", "changes", "accepted_share"])
        for rid, url, raw_json, old, cl, note in stored_with_cleanup(con, run, a.limit):
            n["recipes"] += 1; n[f"recipes: {note}"] += 1
            if old is None:
                fails[note] += 1; fail_rows.append([note, url, "", str(raw_json)[:100]]); continue
            new_lines, acc, valued, problems, changes = transform(old, cl, ctx)
            n["lines"] += len(old)
            for name, raw, detail in problems:
                fails[name] += 1; fail_rows.append([name, url, raw, detail[:300]])
            for of, nf, why, raw in changes:
                p = pairs[(of, nf, why)]; p[0] += 1; p[1][raw] += 1
            share = acc / valued if valued else None
            if share is not None:
                band["100%" if share == 1 else "90% to 99%" if share >= .9 else "80% to 89%" if share >= .8
                     else "50% to 79%" if share >= .5 else "below 50%"] += 1
            ch = new_lines != old
            n["recipes that change"] += ch
            cw.writerow([rid, url, hashlib.sha1((raw_json or "").encode("utf-8")).hexdigest(), "yes" if ch else "no",
                         "" if share is None else f"{share:.3f}"])
    with open(dest / "fit-failures.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["check", "url", "printed_line", "detail"]); w.writerows(fail_rows)
    pairs_p = OUT / f"dry-run-food-pairs-{a.stamp}.csv"
    with open(pairs_p, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["old_food", "new_food", "why", "lines", "example_line_1", "example_line_2", "example_line_3"])
        for (of, nf, why), (cnt, raws) in sorted(pairs.items(), key=lambda kv: -kv[1][0]):
            ex = [r for r, _ in raws.most_common(3)] + ["", "", ""]
            w.writerow([of or "", nf or "", why, cnt, *ex[:3]])
    fmt = lambda x: f"{x:,}"
    cellq = lambda t: "`" + (t or "").replace("`", "'").replace("|", "\\|").strip()[:120] + "`"
    s = [f"# Dry run, {a.stamp} (plan v6 step 8a)", "",
         f"Read-only on `state/phase5.db`. Naming step from `{run.relative_to(ROOT)}`; values, decisions (R94) and "
         f"step 6 foods (R93 capitals) from `{a.dir}`, `ingredient-cleanup/decisions-10NOV2026/accepted-decisions.csv` "
         "and `phase5/plain_rulings.py`; shape from `phase5/ingredients_reshape.py` (amounts kept). Transform: "
         "`phase5/cleanup_transform.py` (the same as the step 8c write). Built by `phase5/cleanup_dry_run.py`.", "",
         "## Counts", "", "| Item | Count |", "|---|---|"]
    s += [f"| {k} | {fmt(v)} |" for k, v in n.items()]
    s += ["", "## Fit checks", "",
          "ALL FIT CHECKS PASSED: every stored recipe fits the new JSON shape." if not fails else
          f"FIT CHECKS FAILED on {fmt(sum(fails.values()))} items; step 8c cannot start. Every failure: `fit-failures.csv`.", "",
          "| Check failed | Count | First printed line |", "|---|---|---|"]
    first = {}
    for name, url, raw, _ in fail_rows:
        first.setdefault(name, raw)
    s += [f"| {k} | {fmt(v)} | {cellq(first[k])} |" for k, v in fails.most_common()]
    s += ["", "## English recipes by accepted share", "", "| Accepted share | Recipes |", "|---|---|"]
    s += [f"| {k} | {fmt(band[k])} |" for k in ("100%", "90% to 99%", "80% to 89%", "50% to 79%", "below 50%")]
    by_why = Counter()
    for (of, nf, why), (cnt, _) in pairs.items():
        by_why[why] += cnt
    s += ["", "## Food changes against what is stored", "", "| Why | Lines |", "|---|---|"]
    s += [f"| {k} | {fmt(v)} |" for k, v in by_why.most_common()]
    s += ["", f"All changes (outside git): `{pairs_p.relative_to(ROOT)}`. For the step 8c write (outside git): "
          f"`{changed_p.relative_to(ROOT)}`."]
    (dest / "summary.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s[:40]))


if __name__ == "__main__":
    main()
