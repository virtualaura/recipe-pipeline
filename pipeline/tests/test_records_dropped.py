"""An address the loader leaves out gets a skip row; a recipe, a skip row or another spelling of a recipe does not."""
import sqlite3

from phase5 import loader_v2
from pipeline import records


def test_left_out_address_is_recorded(tmp_path, monkeypatch):
    db = tmp_path / "recipes.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE recipes (url TEXT)")
    con.execute("CREATE TABLE load_skip (domain TEXT, url TEXT, reason TEXT, detail TEXT)")
    con.execute("INSERT INTO recipes VALUES ('https://a.com/1')")
    con.execute("INSERT INTO load_skip VALUES ('b.com', 'https://b.com/2', 'not a recipe', '')")
    con.commit()
    monkeypatch.setattr(loader_v2, "variants", lambda: {"http://a.com/1": ("import", "https://a.com/1")})
    asked = ["https://a.com/1", "http://a.com/1", "https://b.com/2", "https://c.com/3 "]
    assert records.record_dropped(db, asked) == ["https://c.com/3 "]
    assert con.execute("SELECT url, reason, detail FROM load_skip WHERE domain = 'c.com'").fetchall() == [
        ("https://c.com/3 ", "address not read by the loader", "ends or starts with a space")]
