"""tools/stored_not_rebuilt.py on a small list and database: the two counts are kept apart."""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import stored_not_rebuilt as snr


def test_two_counts(tmp_path, monkeypatch):
    listed = tmp_path / "pushable.csv"
    listed.write_text("url,pushable\nhttps://a.com/1,1\nhttps://www.a.com/2,1\nhttps://a.com/3,0\n")
    db = tmp_path / "stored.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE recipes (url, domain, language)")
    con.executemany("INSERT INTO recipes VALUES (?, 'a.com', 'en')",
                    [("https://a.com/1",), ("https://a.com/2",), ("https://a.com/3",), ("https://a.com/4",)])
    con.commit()
    con.close()
    monkeypatch.setattr(snr.rec, "PUSHABLE", listed)
    # recipe 2 is stored under a kept address that is not on the list itself: rebuilt from its other spelling
    rows, counts = snr.missing(db, {"https://www.a.com/2": "https://a.com/2"})
    assert [(r[0], *r[3:]) for r in rows] == [("https://a.com/3", "yes", "yes", "marked not pushable"), ("https://a.com/4", "yes", "yes", "not on the list"),
                                              ("https://a.com/2", "no", "yes", "not on the list")]
    n = dict(counts)
    assert n["stored recipes"] == 4 and n["recipe addresses the full check rebuilds"] == 2
    assert n["stored recipes whose kept address is not rebuilt"] == 2 and n["stored recipes whose address is in no group"] == 3
    assert n["addresses to rebuild without a stored recipe"] == 0
