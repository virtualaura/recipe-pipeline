"""Ready, held and skipped recipes of a work folder of `pipeline records --dry --keep`, and the compare of two such lists.

    venv/bin/python tools/ready_counts.py write WORK OUT.csv
    venv/bin/python tools/ready_counts.py compare A.csv B.csv OUT.csv
write: every WORK/p*/load/recipes.db is opened read-only and given to phase5.push_supabase.ready, the test the push itself uses.
One row per address: ready, held (with the reason), or skipped (with the reason the loader stored in load_skip); a recipe that
`ready` returns in neither list is "not listed". The ready rows are the push list. Each recipe row also has a hash of its
recipe_processing row without recipe_id and processed_at, which change with every load.
`ready` reads: recipes (id, domain, url, recipe_name, ingredients, language, lines_total, lines_heading, lines_approved, and every
column for letters of a non-Latin script); recipe_processing (recipe_id, the unread count in template_fields, and every column for
those letters); pushed and push_dead when they exist. tools/compare_records.py does not read recipe_processing, so equal recipes do
not mean equal ready lists. A part with a table pushed or push_dead stops the tool: `ready` would leave addresses out by target.
compare: writes the rows that are not the same and exits 1 when there are any.
"""
import csv
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TARGET = "v0.1-local"                    # a fixed text: no push target is read, and no address was pushed to it
HEAD = ("address", "state", "reason", "detail", "processing hash")
csv.field_size_limit(sys.maxsize)


def part_dbs(work):
    dbs = sorted(Path(work).glob("p*/load/recipes.db"), key=lambda p: int(re.sub(r"\D", "", p.parts[-3]) or 0))
    if not dbs:
        sys.exit(f"no p*/load/recipes.db in {work}")
    return dbs


def of_part(path):
    from phase5.push_supabase import ready
    db = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
    tables = {t for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if found := sorted(tables & {"pushed", "push_dead"}):
        sys.exit(f"{path} holds the table {' and '.join(found)}: the ready list would depend on the push target")
    by, held = ready(db, TARGET)
    ids = {rid for rids in by.values() for rid in rids}
    held = {url: reason for _, url, _, _, reason in held}
    cols = [r[1] for r in db.execute("PRAGMA table_info(recipe_processing)")]
    hashes = {}
    for row in db.execute(f"SELECT {', '.join(cols)} FROM recipe_processing"):
        r = dict(zip(cols, row))
        rid = r.pop("recipe_id")
        r.pop("processed_at", None)
        hashes[rid] = hashlib.sha256(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]
    rows = []
    for rid, url in db.execute("SELECT id, url FROM recipes"):
        state = "ready" if rid in ids else "held" if url in held else "not listed"
        rows.append((url, state, held.get(url, "") if state == "held" else "", "", hashes.get(rid, "no processing row")))
    rows += [(url, "skipped", reason or "", detail or "", "") for url, reason, detail in db.execute("SELECT url, reason, detail FROM load_skip")]
    db.close()
    return rows


def write(work, out):
    rows = sorted(r for p in part_dbs(work) for r in of_part(p))
    with open(out, "w", newline="") as fh:
        csv.writer(fh).writerows([HEAD, *rows])
    return rows


def compare(a, b, out):
    """Rows (address, in, state, reason, detail, processing hash) that only one side has; the same row twice counts twice."""
    def read(p):
        rows = list(csv.reader(open(p, newline="")))
        if not rows or tuple(rows[0]) != HEAD or len(rows) == 1:
            sys.exit(f"{p}: not a list written by ready_counts.py, or empty")
        return Counter(map(tuple, rows[1:]))
    x, y = read(a), read(b)
    diff = sorted([(r[0], "A", *r[1:]) for r in (x - y).elements()] + [(r[0], "B", *r[1:]) for r in (y - x).elements()])
    with open(out, "w", newline="") as fh:
        csv.writer(fh).writerows([("address", "only in", *HEAD[1:]), *diff])
    return diff


if __name__ == "__main__":
    if sys.argv[1:2] == ["write"] and len(sys.argv) == 4:
        n = Counter((r[1], r[2]) for r in write(*sys.argv[2:]))
        for (state, reason), k in sorted(n.items()):
            print(f"{state}{': ' + reason if reason else ''}: {k}")
    elif sys.argv[1:2] == ["compare"] and len(sys.argv) == 5:
        d = compare(*sys.argv[2:])
        print(f"{len(d)} rows differ, {len({r[0] for r in d})} addresses")
        sys.exit(bool(d))
    else:
        sys.exit(__doc__)
