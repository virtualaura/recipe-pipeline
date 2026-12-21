"""Archive and empty the local push ledger before the Supabase wipe and reload (CURSOR-SUPABASE-PUSH-v2-18DEC2026.md
Step 3, P13). Local `state/phase5.db` only; Supabase is not contacted. Run by the PO after the deletion go.

Copies `pushed` and `push_dead` to `pushed_archive_<stamp>` and `push_dead_archive_<stamp>`, compares the copies with the
originals, then deletes the rows of the originals. One transaction: on any error nothing changes. Without `--real` it only
prints the counts. Stops when an archive table of that stamp exists, so a second run cannot mix two ledgers.

    venv/bin/python -m phase5.archive_push_ledger            # counts only, read-only
    venv/bin/python -m phase5.archive_push_ledger --real     # archive, then delete
"""
import argparse
import datetime
import re
import sqlite3
import sys

from phase5.loader import OUT

TABLES = ("pushed", "push_dead")


def archive(path, stamp, real=False):
    """{table: rows}. Raises SystemExit, with nothing changed, when the archive cannot be made."""
    if not re.fullmatch(r"\w+", stamp):
        sys.exit("STOP: the stamp may hold letters, digits and _ only")
    db = sqlite3.connect(f"file:{path}?mode={'rw' if real else 'ro'}", uri=True, timeout=60, isolation_level=None)
    try:
        if real:
            db.execute("BEGIN IMMEDIATE")          # no push can add a row between the copy and the delete
        have = {t for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for t in TABLES:
            if t not in have:
                sys.exit(f"STOP: no table {t}")
            if f"{t}_archive_{stamp}" in have:
                sys.exit(f"STOP: {t}_archive_{stamp} exists already")
        counts = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in TABLES}
        if not real:
            return counts
        for t in TABLES:
            a = f"{t}_archive_{stamp}"
            db.execute(f"CREATE TABLE {a} AS SELECT * FROM {t}")
            same = db.execute(f"SELECT count(*) FROM {a}").fetchone()[0] == counts[t] and not db.execute(
                f"SELECT EXISTS (SELECT * FROM {t} EXCEPT SELECT * FROM {a})").fetchone()[0]
            if not same:
                sys.exit(f"STOP: {a} differs from {t}")
            db.execute(f"DELETE FROM {t}")
        db.execute("COMMIT")
        return counts
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")
        db.close()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--real", action="store_true", help="archive, then delete the ledger rows")
    a.add_argument("--stamp", default=datetime.date.today().strftime("%Y%m%d"))
    x = a.parse_args()
    for t, n in archive(OUT, x.stamp, x.real).items():
        print(f"{t}: {n} rows " + (f"moved to {t}_archive_{x.stamp}" if x.real else "(dry run, nothing changed)"))
