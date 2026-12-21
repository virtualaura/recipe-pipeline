"""Ship 6b: content floor and drop-tail on the crawl DB. CC-PIPELINE-SHIP6b-PROMPT-09DEC2026.md.
Temp databases, fake phase4.db page rows, no network, no production database."""
from __future__ import annotations

import csv
import fcntl
import sqlite3
from datetime import datetime, timezone

import pytest

from pipeline import content_floor as CF
from pipeline import hygiene as H
from pipeline import refresh as R
from pipeline.__main__ import main

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    """No test reads state/ databases or writes reports/phase4."""
    monkeypatch.setattr(R, "PAGES_NEW", tmp_path / "no-pages-new.db")
    monkeypatch.setattr(R, "DISCOVERY", tmp_path / "no-discovery.db")
    monkeypatch.setattr(R, "LOG", tmp_path / "pipeline-refresh.log")
    monkeypatch.setattr(H, "HYGIENE", tmp_path / "no-hygiene.db")
    monkeypatch.setattr(CF, "DROP_TAIL_CSV", tmp_path / "drop-tail.csv")
    monkeypatch.setattr(CF.S, "PHASE4", tmp_path / "no-phase4.db")


def phase4(tmp_path, pages: dict[str, int]):
    """phase4.db with `n` page rows per host."""
    p = tmp_path / "phase4.db"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE page (url, store, domain, markup, PRIMARY KEY (url, store))")
    c.executemany("INSERT INTO page VALUES (?,?,?,?)",
                  [(f"https://{h}/r{i}", "new", h, "jsonld") for h, n in pages.items() for i in range(n)])
    c.commit()
    c.close()
    return p


@pytest.fixture
def sites(fx, tmp_path):
    """rich.com 120 pages (bare), split.com 40 + 20 on www. = 60, edge.com 50, below.com 49 (rejected),
    none.com 0 (closed). Each site has url rows; the drops carry pending rows."""
    for d, st in (("rich.com", "crawling"), ("split.com", "crawling"), ("edge.com", "crawling"),
                  ("below.com", "rejected"), ("none.com", "closed")):
        fx.domain(d, status=st)
    fx.urls("rich.com", 3).urls("rich.com", 2, status="uploaded", prefix="u")
    fx.urls("split.com", 1).urls("edge.com", 1)
    fx.urls("below.com", 4).urls("below.com", 1, status="uploaded", prefix="u")
    fx.urls("none.com", 2, status="failed")
    p4 = phase4(tmp_path, {"rich.com": 120, "split.com": 40, "www.split.com": 20, "edge.com": 50,
                           "below.com": 49, "other.com": 300})
    return p4


def table(fx, sql):
    fx.conn.commit()
    return fx.conn.execute(sql).fetchall()


# 1 ------------------------------------------------------------------------------------------------------------

def test_page_count_sums_bare_and_www(sites):
    with H.ro(sites) as c:
        assert CF.phase4_page_count(c, "split.com") == 60
        assert CF.phase4_page_count(c, "www.split.com") == 60
        assert CF.phase4_page_count(c, "nowhere.com") == 0
    counts = CF.load_page_counts(sites)
    assert counts.pages("split.com") == counts.pages("www.split.com") == 60
    assert counts.pages("none.com") == 0


# 2 ------------------------------------------------------------------------------------------------------------

def test_floor_50_keeps_49_drops(fx, sites):
    assert CF.keep_domains(fx.conn, sites) == {"rich.com", "split.com", "edge.com"}
    assert CF.keep_domains(fx.conn, sites, min_pages=121) == set()
    with pytest.raises(CF.FloorRefused):
        CF.keep_domains(fx.conn, sites, min_pages=0)


# 3 ------------------------------------------------------------------------------------------------------------

def test_dry_run_writes_csv_richest_first_and_leaves_crawl_db(fx, sites, tmp_path):
    before = (table(fx, "SELECT * FROM domains ORDER BY domain"), table(fx, "SELECT * FROM urls ORDER BY url_hash"))
    out = CF.drop_tail(str(fx.path), apply=False, phase4_path=sites, log=lambda m: None)
    assert (out["keep"], out["drop"], out["urls"], out["pending"]) == (3, 2, 7, 4)
    after = (table(fx, "SELECT * FROM domains ORDER BY domain"), table(fx, "SELECT * FROM urls ORDER BY url_hash"))
    assert after == before
    assert table(fx, f"SELECT COUNT(*) FROM events WHERE kind='{CF.EV_DROP_TAIL}'")[0][0] == 0
    rows = list(csv.DictReader(open(tmp_path / "drop-tail.csv")))
    assert tuple(rows[0]) == CF.CSV_COLUMNS
    assert [(r["domain"], r["phase4_pages"], r["action"]) for r in rows] == [
        ("rich.com", "120", "keep"), ("split.com", "60", "keep"), ("edge.com", "50", "keep"),
        ("below.com", "49", "drop"), ("none.com", "0", "drop")]
    assert (rows[3]["status"], rows[3]["url_rows"], rows[3]["pending_rows"]) == ("rejected", "5", "4")


# 4 ------------------------------------------------------------------------------------------------------------

def test_apply_deletes_drops_keeps_rest_and_is_idempotent(fx, sites, tmp_path):
    keep_urls = table(fx, "SELECT * FROM urls WHERE domain IN ('rich.com','split.com','edge.com') ORDER BY url_hash")
    out = CF.drop_tail(str(fx.path), apply=True, phase4_path=sites, log=lambda m: None)
    assert (out["keep"], out["drop"], out["urls"], out["pending"]) == (3, 2, 7, 4)
    assert [d for (d,) in table(fx, "SELECT domain FROM domains ORDER BY domain")] == \
        ["edge.com", "rich.com", "split.com"]
    assert table(fx, "SELECT COUNT(*) FROM urls WHERE domain IN ('below.com','none.com')")[0][0] == 0
    assert table(fx, "SELECT * FROM urls WHERE domain IN ('rich.com','split.com','edge.com') ORDER BY url_hash") \
        == keep_urls
    assert len(table(fx, f"SELECT detail FROM events WHERE kind='{CF.EV_DROP_TAIL}'")) == 1
    again = CF.drop_tail(str(fx.path), apply=True, phase4_path=sites, log=lambda m: None)
    assert (again["keep"], again["drop"], again["urls"]) == (3, 0, 0)
    assert all(r["action"] == "keep" for r in csv.DictReader(open(tmp_path / "drop-tail.csv")))


def test_apply_refused_while_a_writer_holds_its_lock(fx, sites):
    for suffix in ("pipeline.lock", "refresh.lock"):
        with open(f"{fx.path}.{suffix}", "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with pytest.raises(CF.FloorRefused, match=suffix):
                CF.drop_tail(str(fx.path), apply=True, phase4_path=sites, log=lambda m: None)
            fcntl.flock(fh, fcntl.LOCK_UN)
    assert table(fx, "SELECT COUNT(*) FROM domains")[0][0] == 5


def test_cli_dry_run_apply_and_min_pages(fx, sites, capsys):
    assert main(["refresh", "drop-tail", "--dry-run", "--db", str(fx.path), "--phase4", str(sites)]) == 0
    assert "keep 3 · drop 2 · urls would be deleted 7 · pending among drops 4" in capsys.readouterr().out
    assert table(fx, "SELECT COUNT(*) FROM domains")[0][0] == 5
    assert main(["refresh", "drop-tail", "--apply", "--min-pages", "0", "--db", str(fx.path),
                 "--phase4", str(sites)]) == 3
    assert table(fx, "SELECT COUNT(*) FROM domains")[0][0] == 5
    with pytest.raises(SystemExit):
        main(["refresh", "drop-tail", "--dry-run", "--apply", "--db", str(fx.path)])
    assert main(["refresh", "drop-tail", "--apply", "--min-pages", "61", "--db", str(fx.path),
                 "--phase4", str(sites)]) == 0
    assert "keep 1 · drop 4 · urls deleted 9" in capsys.readouterr().out
    assert [d for (d,) in table(fx, "SELECT domain FROM domains")] == ["rich.com"]


# 5 ------------------------------------------------------------------------------------------------------------

def test_due_rows_floor_and_richest_first(fx, sites):
    fx.domain("small.com")
    counts = CF.load_page_counts(sites)
    rows, n = R.due_rows(fx.conn, NOW, counts=counts)
    assert [r["domain"] for r in rows] == ["rich.com", "split.com", "edge.com"]
    assert n["not due: below content floor"] == 1                   # small.com; below/none are counted by status
    assert (n["not due: status rejected"], n["not due: status closed"]) == (1, 1)
    R.ensure_columns(fx.conn)                                       # a richer site checked before still runs first
    fx.conn.execute("UPDATE domains SET last_checked_at='2026-01-01T00:00:00+00:00' WHERE domain='rich.com'")
    rows, _ = R.due_rows(fx.conn, NOW, counts=counts)
    assert [r["domain"] for r in rows][0] == "rich.com"
    assert "below content floor 1" in R.describe_status(R.status_counts(fx.conn, NOW, frozenset(), counts))


def test_refresh_walks_only_keep_set(fx, sites):
    calls = []

    def fetch(url):
        calls.append(url)
        return None, "http_404"
    fx.domain("small.com")
    out = R.run(str(fx.path), hours=1, workers=1, fetch=fetch, rules={}, prefixes_fn=lambda d: [], signals=False,
                log=lambda m: None, dead_hosts=frozenset(), phase4=sites,
                known=R.Known(phase4="/nonexistent", pages_new="/nonexistent", hygiene="/nonexistent"))
    assert out["checked"] == 3
    hosts = {u.split("/")[2].removeprefix("www.") for u in calls}
    assert hosts == {"rich.com", "split.com", "edge.com"}
    assert calls[0].startswith("https://rich.com/")                 # richest first


# 6 ------------------------------------------------------------------------------------------------------------

def test_missing_phase4_refuses_drop_tail_refresh_and_status(fx, tmp_path, capsys):
    fx.domain("a.com")
    fx.urls("a.com", 2)
    with pytest.raises(CF.FloorRefused, match="not found"):
        CF.drop_tail(str(fx.path), apply=True, phase4_path=tmp_path / "missing.db", log=lambda m: None)
    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).execute("CREATE TABLE other (x)").connection.close()
    with pytest.raises(CF.FloorRefused, match="no `page` table"):
        CF.drop_tail(str(fx.path), apply=True, phase4_path=empty, log=lambda m: None)
    with pytest.raises(R.RefreshRefused, match="not found"):
        R.run(str(fx.path), hours=1, fetch=lambda u: (None, "x"), signals=False, log=lambda m: None,
              phase4=tmp_path / "missing.db")
    assert main(["refresh", "drop-tail", "--apply", "--db", str(fx.path)]) == 3        # default phase4 missing
    assert main(["refresh", "status", "--db", str(fx.path)]) == 3
    assert main(["refresh", "--hours", "1", "--db", str(fx.path)]) == 3
    assert "not found" in capsys.readouterr().out
    assert table(fx, "SELECT COUNT(*) FROM domains")[0][0] == 1
    assert table(fx, "SELECT COUNT(*) FROM urls")[0][0] == 2
    assert not R.has_columns(fx.conn)                                # refused before any schema write
