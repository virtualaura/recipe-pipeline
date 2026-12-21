"""--new leaves out pages that are a recipe, a skip row, or another spelling of a recipe."""
import sqlite3
from types import SimpleNamespace

from phase5 import loader_v2
from pipeline import records


def test_new_means_not_stored_under_any_spelling(tmp_path, monkeypatch):
    f, db = tmp_path / "list.csv", tmp_path / "phase5.db"
    f.write_text("url,domain,pushable\nhttp://a.com/1,a.com,1\nhttps://b.com/2,b.com,1\nhttps://c.com/3,c.com,1\nhttps://d.com/4,d.com,1\n")
    con = sqlite3.connect(db)
    con.executescript("CREATE TABLE recipes (url); CREATE TABLE load_skip (url); INSERT INTO recipes VALUES ('https://www.a.com/1');"
                      "INSERT INTO load_skip VALUES ('https://b.com/2'); INSERT INTO recipes VALUES ('https://c.com/3');")
    monkeypatch.setattr(records, "PUSHABLE", f)
    monkeypatch.setattr(records, "DB", db)
    monkeypatch.setattr(loader_v2, "variants", lambda: {"http://a.com/1": ("import", "https://www.a.com/1")})
    assert records.select(SimpleNamespace(urls=None, domains=None, new=True, limit=None)) == ["https://d.com/4"]
