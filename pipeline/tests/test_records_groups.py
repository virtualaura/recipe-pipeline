"""Two spellings of one recipe stay together, in load-list order, also when only one of them is asked for."""
from pipeline import records


def test_spellings_stay_together(tmp_path, monkeypatch):
    f = tmp_path / "list.csv"
    f.write_text("url,domain,pushable\nhttp://a.com/1,a.com,1\nhttps://b.com/2,b.com,1\nhttps://www.a.com/1,a.com,1\n"
                 "https://a.com/1,a.com,0\n")
    monkeypatch.setattr(records, "PUSHABLE", f)
    same = {u: "https://www.a.com/1" for u in ("http://a.com/1", "https://a.com/1", "https://www.a.com/1")}
    assert records.groups({"https://www.a.com/1"}, same) == [["http://a.com/1", "https://www.a.com/1"]]
    assert records.groups({"https://b.com/2", "http://a.com/1"}, same) == [
        ["https://b.com/2"], ["http://a.com/1", "https://www.a.com/1"]]
