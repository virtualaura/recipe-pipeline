"""One-time: state/discovery.db with the tables the refresh step reads (evidence: recipe paths per site) and candidates. slim_discovery_db.py OLD_STATE"""
import sqlite3, sys
from pathlib import Path
con = sqlite3.connect(f"file:{Path(__file__).resolve().parents[1] / 'state/discovery.db'}", uri=True)
con.execute("ATTACH ? AS o", (f"file:{Path(sys.argv[1]) / 'discovery.db'}?mode=ro",))
for t in ("candidates", "evidence"):
    con.execute(con.execute("SELECT sql FROM o.sqlite_master WHERE name = ?", (t,)).fetchone()[0])
    print(t, con.execute(f"INSERT INTO main.{t} SELECT * FROM o.{t}").rowcount)
con.commit()
