"""Plan v6 step 8c: the write. Python, no LLM. Writes the database given with --db; writing state/phase5.db needs the
PO's write go, given as --real.

One procedure for the reshape and the food values (plan v5 6.4, plan v6 step 8):
  1. Refuses to start unless: --backup exists and holds as many recipes as --db; the dry run of --stamp passed every
     fit check (ingredient-cleanup/dry-run-<stamp>/fit-failures.csv has no row); for state/phase5.db, --real is given
     and the capture-loop and remeasure-loop launchd jobs are not loaded (no load runs during the write).
  2. In one transaction, for every recipe the dry run lists as changing: the stored ingredients must still hash to
     the dry run's hash (else the recipe is skipped and listed); the ingredients before are kept in `before_image`
     (url, recipe_id, ingredients, template_fields, stamp); the recipe gets the new ingredients from phase5.cleanup_transform.transform
     (the same transform as the dry run), `accepted_share`, `has_rejected`, `valued_at`; the unread count in
     recipe_processing.template_fields is recounted (phase5/loader.py:468).
  3. If rows written + rows skipped differ from the dry run's changing rows, everything is rolled back.
  4. Writes ingredient-cleanup/write-<stamp>/write.md and write-skipped.csv.
Rollback: --rollback <stamp> restores the recipes of that write from `before_image`, only where `recipes.valued_at`
still equals the write's (plan v7 5.9 item 9); a recipe reloaded after the write is listed in
ingredient-cleanup/write-<stamp>/rollback-skipped.csv, not overwritten.

Run (on a copy):  python3 -m phase5.cleanup_write --db state/phase5-write-test.db --backup state/backup/phase5-<stamp>.db --dir ingredient-cleanup/plain-check-10NOV2026/top3000 --stamp 10NOV2026
Run (live):       python3 -m phase5.cleanup_write --db state/phase5.db --backup state/backup/phase5-<stamp>.db --dir … --stamp 10NOV2026 --real
Rollback:         python3 -m phase5.cleanup_write --db state/phase5.db --rollback 10NOV2026 --real
"""
import argparse
import csv
import gzip
import hashlib
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from datetime import datetime

from phase5.cleanup_dry_run import stored_with_cleanup
from phase5.cleanup_transform import Context, transform, unread
from phase5.common import ROOT
from phase5.pile_counts import OUT

LIVE = (ROOT / "state" / "phase5.db").resolve()
LOOPS = ("com.recipe-global-database.capture-loop", "com.recipe-global-database.remeasure-loop",
         "com.recipe-global-database.catalogue-loop")            # plan v7 5.8.2 row 8: the only scheduled writer


def refuse(msg: str) -> None:
    sys.exit("NOT WRITTEN: " + msg)


def loaded_loops() -> list:
    out = subprocess.run(["launchctl", "list"], capture_output=True, text=True).stdout
    return [l for l in LOOPS if l in out]


def guard(db, real: bool) -> None:
    if db.resolve() == LIVE:
        if not real:
            refuse("state/phase5.db needs --real (the PO's write go)")
        loops = loaded_loops()
        if loops:
            refuse(f"launchd jobs still loaded: {', '.join(loops)} (no load may run during the write)")


def ensure_columns(con) -> None:
    have = {r[1] for r in con.execute("PRAGMA table_info(recipes)")}
    for col, kind in (("accepted_share", "REAL"), ("has_rejected", "INTEGER"), ("valued_at", "TEXT")):
        if col not in have:
            con.execute(f"ALTER TABLE recipes ADD COLUMN {col} {kind}")
    con.execute("CREATE TABLE IF NOT EXISTS before_image (url TEXT, recipe_id TEXT, ingredients TEXT, "
                "template_fields TEXT, stamp TEXT, valued_at TEXT, PRIMARY KEY (url, stamp))")
    if "valued_at" not in {r[1] for r in con.execute("PRAGMA table_info(before_image)")}:   # 5.9 item 9: older copies
        con.execute("ALTER TABLE before_image ADD COLUMN valued_at TEXT")


def write_one(con, url, rid, raw_json, new_lines, share, stamp, valued_at) -> None:
    """One recipe of the write: its before image (with the write's `valued_at`, 5.9 item 9), the new lines and values,
    the unread count recounted."""
    tf = con.execute("SELECT template_fields FROM recipe_processing WHERE recipe_id = ?", (rid,)).fetchone()
    con.execute("INSERT OR REPLACE INTO before_image (url, recipe_id, ingredients, template_fields, stamp, valued_at) "
                "VALUES (?, ?, ?, ?, ?, ?)", (url, rid, raw_json, tf[0] if tf else None, stamp, valued_at))
    con.execute("UPDATE recipes SET ingredients = ?, accepted_share = ?, has_rejected = 0, valued_at = ? WHERE id = ?",
                (json.dumps(new_lines, ensure_ascii=False), share, valued_at, rid))
    con.execute("UPDATE recipe_processing SET template_fields = json_set(template_fields, '$.ingredients.unread', ?) "
                "WHERE recipe_id = ? AND json_extract(template_fields, '$.ingredients') IS NOT NULL",
                (unread(new_lines), rid))


def write(a) -> None:
    db, backup = ROOT / a.db, ROOT / a.backup
    guard(db, a.real)
    if not backup.exists():
        refuse(f"no backup at {a.backup}")
    count = lambda p: sqlite3.connect(f"file:{p}?mode=ro", uri=True).execute("SELECT count(*) FROM recipes").fetchone()[0]
    if count(backup) != count(db):
        refuse(f"backup holds {count(backup)} recipes, {a.db} holds {count(db)}")
    fails = ROOT / "ingredient-cleanup" / f"dry-run-{a.stamp}" / "fit-failures.csv"
    if not fails.exists() or len(fails.read_text(encoding="utf-8").strip().splitlines()) > 1:
        refuse(f"the dry run {a.stamp} is missing or has fit failures ({fails.relative_to(ROOT)})")
    with gzip.open(OUT / f"dry-run-changed-urls-{a.stamp}.csv.gz", "rt", encoding="utf-8", newline="") as fh:
        planned = {r["url"]: (r["id"], r["ingredients_sha1"]) for r in csv.DictReader(fh) if r["changes"] == "yes"}
    ctx = Context(a.dir)
    run = max(OUT.glob("food-cleanup-*.jsonl.gz"))
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = ROOT / "ingredient-cleanup" / f"write-{a.stamp}"
    dest.mkdir(exist_ok=True)
    n, skipped = Counter(), []
    con = sqlite3.connect(db, isolation_level=None)
    con.execute("BEGIN IMMEDIATE")
    try:
        ensure_columns(con)
        for rid, url, raw_json, old, cl, note in stored_with_cleanup(con, run):   # batches of 5,000 by rowid
            if url not in planned:
                continue
            if hashlib.sha1((raw_json or "").encode("utf-8")).hexdigest() != planned[url][1]:
                skipped.append([url, rid, "ingredients changed since the dry run"]); continue
            if old is None:
                skipped.append([url, rid, note]); continue
            new_lines, acc, valued, problems, _ = transform(old, cl, ctx)
            if problems:
                skipped.append([url, rid, "fit check failed: " + problems[0][0]]); continue
            write_one(con, url, rid, raw_json, new_lines, acc / valued if valued else None, a.stamp, stamp)
            n["written"] += 1
        if n["written"] + len(skipped) != len(planned):
            con.execute("ROLLBACK")
            refuse(f"written {n['written']} + skipped {len(skipped)} != planned {len(planned)}; rolled back")
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    with open(dest / "write-skipped.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["url", "recipe_id", "why"]); w.writerows(skipped)
    s = [f"# Write, {a.stamp} (plan v6 step 8c)", "",
         f"Database: `{a.db}`. Backup: `{a.backup}`. Dry run: `ingredient-cleanup/dry-run-{a.stamp}/`. Written at {stamp}.", "",
         "| Item | Count |", "|---|---|",
         f"| recipes the dry run lists as changing | {len(planned):,} |", f"| written | {n['written']:,} |",
         f"| skipped (`write-skipped.csv`) | {len(skipped):,} |", "",
         f"Rollback: `python3 -m phase5.cleanup_write --db {a.db} --rollback {a.stamp}" + (" --real" if a.real else "") + "`"]
    (dest / "write.md").write_text("\n".join(s) + "\n", encoding="utf-8")
    print("\n".join(s))


def rollback(a) -> None:
    """Restore the recipes of a write from `before_image`, only where `recipes.valued_at` still equals the write's
    (5.9 item 9): a recipe reloaded or rewritten after the write is not overwritten; it is listed in
    rollback-skipped.csv instead."""
    db = ROOT / a.db
    guard(db, a.real)
    out = ROOT / (getattr(a, "out", None) or f"ingredient-cleanup/write-{a.rollback}")
    con = sqlite3.connect(db, isolation_level=None)
    con.execute("BEGIN IMMEDIATE")
    n, skipped = 0, []
    try:
        for url, rid, ing, tf, at in con.execute("SELECT url, recipe_id, ingredients, template_fields, valued_at FROM before_image "
                                                 "WHERE stamp = ?", (a.rollback,)).fetchall():
            now = con.execute("SELECT valued_at FROM recipes WHERE id = ?", (rid,)).fetchone()
            if now is None or at is None or now[0] != at:
                skipped.append([url, rid, at, now[0] if now else "recipe no longer under this id"]); continue
            con.execute("UPDATE recipes SET ingredients = ?, accepted_share = NULL, has_rejected = NULL, valued_at = NULL "
                        "WHERE id = ?", (ing, rid))
            if tf is not None:                               # template_fields exactly as before the write
                con.execute("UPDATE recipe_processing SET template_fields = ? WHERE recipe_id = ?", (tf, rid))
            n += 1
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "rollback-skipped.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["url", "recipe_id", "valued_at_of_the_write", "valued_at_now"]); w.writerows(skipped)
    print(f"rolled back {n:,} recipes from before_image stamp {a.rollback}; {len(skipped):,} not restored "
          f"(changed since the write) -> {(out / 'rollback-skipped.csv').relative_to(ROOT) if out.is_relative_to(ROOT) else out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", required=True); ap.add_argument("--backup"); ap.add_argument("--dir")
    ap.add_argument("--stamp"); ap.add_argument("--real", action="store_true"); ap.add_argument("--rollback")
    ap.add_argument("--out", help="folder for rollback-skipped.csv (default ingredient-cleanup/write-<stamp>)")
    a = ap.parse_args()
    if not a.rollback:                                     # a rollback is never blocked
        from phase5.po_marks import require_answered; require_answered()     # plan v7 5.9 item 1
    if a.rollback:
        rollback(a)
    else:
        if not (a.backup and a.dir and a.stamp):
            refuse("--backup, --dir and --stamp are needed")
        write(a)


if __name__ == "__main__":
    main()
