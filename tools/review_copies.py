"""Sample copies of the five review lists from a dry `pipeline records` run, and the compare of two copies.

    venv/bin/python tools/review_copies.py write WORK MASTERS OUT [--trace DIR]
    venv/bin/python tools/review_copies.py compare A B OUT.csv
write: `pipeline records --dry` stops before the review lists. This copies MASTERS to OUT (stops when OUT exists), puts url, language
and ingredients of every WORK/p*/load/recipes.db, by address, into WORK/review-recipes.db, and calls the pipeline's own
pipeline.records.review_files on OUT with that database. HEADINGS.csv takes its example addresses and the LAST-ROW mark from that
database, so they come from the recipes of this run and in the same order every time. MASTERS is only read. The scripts carry PO
notes and examples over from the lists in MASTERS, so two copies can be compared only when both started from the same MASTERS.
The lists hold the sample's lines only; they are not the PO's full lists.
compare: TIES, TO-CLASSIFY, LEFTOVERS, UNCLEAR and HEADINGS, row by row and in order. In the column "review", the stamp the two
scripts write for this run (date, run folder, script name) is read as equal; carried stamps and PO text are compared as they are.
Exit 1 when a row differs.
"""
import csv
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import records as rec

LISTS = ("TIES", "TO-CLASSIFY", "LEFTOVERS", "UNCLEAR", "HEADINGS")
RUN = "leftover-all"                                 # the folder review_files joins the parts in: only this run's stamps name it
STAMPS = (re.compile(rf"CC \d{{4}}-\d\d-\d\d: step 6, .*{RUN}, build_to_classify\w*\.py"), re.compile(rf"write_headings\w*\.py .*{RUN}"))
csv.field_size_limit(sys.maxsize)


def write(work, masters, out, trace=None):
    work, masters, out = Path(work).resolve(), Path(masters).resolve(), Path(out).resolve()
    parts = sorted((p for p in work.glob("p*") if (p / "load/recipes.db").exists()), key=lambda p: int(re.sub(r"\D", "", p.name) or 0))
    if not parts:
        sys.exit(f"no p*/load/recipes.db in {work}")
    if out.exists():
        sys.exit(f"{out} exists: give a new folder")
    if out.is_relative_to(masters):
        sys.exit(f"{out} is inside {masters}")
    read = [p for p in parts if (p / "leftover/lines.jsonl").exists()]      # a part without an English recipe has no leftover pass
    for p in parts:
        if p not in read:
            n = rec.ro(p / "load/recipes.db").execute("SELECT count(*) FROM recipes WHERE language = 'en'").fetchone()[0]
            if n:
                sys.exit(f"{p.name} has {n} English recipes and no leftover/lines.jsonl: the run is not complete")
            print(f"{p.name}: no English recipe, no lines")
    subprocess.run(["cp", "-cR" if sys.platform == "darwin" else "-R", str(masters), str(out)], check=True)
    rows = sorted(r for p in parts for r in rec.ro(p / "load/recipes.db").execute("SELECT url, language, ingredients FROM recipes"))
    db = sqlite3.connect(work / "review-recipes.db")
    db.execute("DROP TABLE IF EXISTS recipes")
    db.execute("CREATE TABLE recipes (url TEXT, language TEXT, ingredients TEXT)")
    db.executemany("INSERT INTO recipes VALUES (?,?,?)", rows)
    db.commit()
    db.close()
    rec.TRACE = Path(trace).resolve() if trace else None
    rec.review_files(read, masters=out, db=work / "review-recipes.db")
    return {n: len(table(out, n)) - 1 for n in LISTS}


def table(folder, name):
    with open(Path(folder) / "not-main" / f"{name}.csv", newline="", encoding="utf-8-sig") as fh:
        return list(csv.reader(fh))


def same_stamp(rows):
    """The rows with this run's own review stamps replaced by one text."""
    if "review" not in rows[0]:
        return rows
    i = rows[0].index("review")
    return [rows[0], *([*r[:i], "this run's stamp" if any(s.fullmatch(r[i]) for s in STAMPS) else r[i], *r[i + 1:]] for r in rows[1:])]


def compare(a, b, out):
    diff = []
    for name in LISTS:
        x, y = same_stamp(table(a, name)), same_stamp(table(b, name))
        for i in range(max(len(x), len(y))):
            p, q = x[i] if i < len(x) else None, y[i] if i < len(y) else None
            if p == q:
                continue
            if p is None or q is None or x[0] != y[0]:
                diff.append((name, i + 1, "whole row", " | ".join(p or ["no row"]), " | ".join(q or ["no row"])))
            else:
                diff += [(name, i + 1, c, u, v) for c, u, v in zip(x[0], p, q) if u != v]
    with open(out, "w", newline="") as fh:
        csv.writer(fh).writerows([("list", "row", "column", "A", "B"), *diff])
    return diff


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["write"] and (len(a) == 4 or len(a) == 6 and a[4] == "--trace"):
        for name, n in write(*a[1:4], a[5] if len(a) == 6 else None).items():
            print(f"{name}: {n} rows")
    elif a[:1] == ["compare"] and len(a) == 4:
        d = compare(*a[1:])
        print(f"{len(d)} differences:", {n: sum(r[0] == n for r in d) for n in LISTS})
        sys.exit(bool(d))
    else:
        sys.exit(__doc__)
