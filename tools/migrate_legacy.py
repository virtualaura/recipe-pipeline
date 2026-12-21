"""One-time copy of the columns the live code reads from the old join.db and verify.db into state/legacy-join.db and
state/legacy-verify.db. The table and column names stay the same, so no query in the copied code changes.

join.db `recipe`: stored language, source and values of old pages (domain_run.py, kit.py, make_manifest.py, loader_v2.py,
recipe_language.py) and `srp_url_status` (do-not-chase statuses, queue_s2_batch.py).
verify.db `recipe`: address status and redirect (domain_run.redirected, loader_v2.py).

    venv/bin/python -I tools/migrate_legacy.py OLD_STATE_DIR
The old files are opened read only. The run stops if a target file exists.
"""
import sqlite3
import sys
import time
from pathlib import Path

STATE = Path(__file__).resolve().parents[1] / "state"
COLS = {
    "join": ("url TEXT PRIMARY KEY, domain TEXT, source_store TEXT, source_name TEXT, date_published TEXT, language TEXT, "
             "language_source TEXT, recipe_name TEXT, author_name TEXT, servings TEXT, image_url TEXT, prep_time TEXT, "
             "cook_time TEXT, total_time TEXT, recipe_category TEXT, recipe_cuisine TEXT, srp_url_status TEXT, "
             "rgd_ingredients TEXT, srp_ingredients_orig TEXT"),
    "verify": ("url TEXT PRIMARY KEY, domain TEXT, url_status TEXT, url_http_code INTEGER, url_validated_at TEXT, "
               "redirect_to_url TEXT"),
}
INDEX = {"join": ["CREATE INDEX recipe_srp_url_status ON recipe(srp_url_status)"],
         "verify": ["CREATE INDEX recipe_domain ON recipe(domain)"]}


def copy(name, old):
    target = STATE / f"legacy-{name}.db"
    if target.exists():
        raise SystemExit(f"{target} exists")
    t0, cols = time.time(), [c.split()[0] for c in COLS[name].split(", ")]
    src = sqlite3.connect(f"file:{old / (name + '.db')}?mode=ro", uri=True)
    out = sqlite3.connect(target)
    out.execute("PRAGMA journal_mode=OFF")
    out.execute(f"CREATE TABLE recipe ({COLS[name]}) WITHOUT ROWID" if name == "verify" else f"CREATE TABLE recipe ({COLS[name]})")
    n, cur = 0, src.execute(f"SELECT {','.join(cols)} FROM recipe")
    while rows := cur.fetchmany(20000):
        out.executemany(f"INSERT INTO recipe VALUES ({','.join('?' * len(cols))})", rows)
        n += len(rows)
        if n % 400000 < 20000:
            print(f"{name} {n} rows {time.time() - t0:.0f}s", flush=True)
    for sql in INDEX[name]:
        out.execute(sql)
    out.commit()
    print(f"{name} done {n} rows {time.time() - t0:.0f}s {target.stat().st_size / 1e9:.2f} GB", flush=True)


if __name__ == "__main__":
    for db in (sys.argv[2:] or COLS):
        copy(db, Path(sys.argv[1]))
