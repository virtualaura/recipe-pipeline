"""A small copy of state/crawl-new.db for a live run on named sites, and its merge back.

    venv/bin/python -I tools/slice.py make SLICE.db DOMAIN [DOMAIN ...]
    venv/bin/python -I tools/slice.py merge SLICE.db
"""
import sqlite3
import sys
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "state/crawl-new.db"
mode, path, *domains = sys.argv[1:]
if mode == "make":
    if Path(path).exists():
        sys.exit(f"{path} exists")
    con = sqlite3.connect(f"file:{path}", uri=True)
    con.execute("ATTACH ? AS m", (f"file:{MAIN}?mode=ro",))
    for (sql,) in con.execute("SELECT sql FROM m.sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type DESC").fetchall():
        con.execute(sql)
    q = ",".join("?" * len(domains))
    for t in ("domains", "urls"):
        print(t, con.execute(f"INSERT INTO main.{t} SELECT * FROM m.{t} WHERE domain IN ({q})", domains).rowcount)
    con.commit()
else:
    con = sqlite3.connect(MAIN)
    con.execute("ATTACH ? AS s", (path,))
    for t in ("domains", "urls"):
        print(t, con.execute(f"INSERT OR REPLACE INTO main.{t} SELECT * FROM s.{t}").rowcount)
    cols = [r[1] for r in con.execute("PRAGMA s.table_info(events)") if r[1] != "id"]
    print("events", con.execute(f"INSERT INTO main.events ({','.join(cols)}) SELECT {','.join(cols)} FROM s.events").rowcount)
    con.commit()
    print(con.execute("SELECT status, count(*) FROM urls WHERE domain IN (SELECT domain FROM s.domains) GROUP BY 1").fetchall())
