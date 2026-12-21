"""Ship 6c: TLD allowlist and name-pattern prune of the crawl DB. CC-PIPELINE-SHIP6c-PROMPT-09DEC2026.md.
Temp databases and CSVs only; no network, no production database."""
from __future__ import annotations

import csv
import fcntl
import sqlite3

import pytest

from pipeline import content_floor as CF
from pipeline import drop_tld as DT
from pipeline.__main__ import main


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(CF, "DROP_TAIL_CSV", tmp_path / "no-drop-tail.csv")
    monkeypatch.setattr(DT, "REPORT_CSV", tmp_path / "drop-tld.csv")
    monkeypatch.setattr(CF.S, "PHASE4", tmp_path / "no-phase4.db")


SITES = {                      # domain -> phase4 pages
    "rich.com": 500, "kochbar.de": 80, "bbc.co.uk": 300, "www.recettes.fr": 20,
    "goodblog.net": 200, "eurecipes.eu": 90, "junk.net": 5, "maple.ca": 10, "food.io": 0,
    "xn--bcher-kva.de": 60, "x-company.cl": 0, "biocoop-lyon.fr": 3, "blog.kitchen.com": 150,
    "oceanspray.aw": 0, "demo.typo3.org": 0, "blog.com": 40,
}
GRAND = ("goodblog.net", "eurecipes.eu", "blog.kitchen.com", "rich.com")


@pytest.fixture
def world(fx, tmp_path):
    for d in SITES:
        fx.domain(d)
    fx.urls("junk.net", 3).urls("maple.ca", 2, status="uploaded").urls("rich.com", 4).urls("blog.kitchen.com", 1)
    p4 = tmp_path / "phase4.db"
    c = sqlite3.connect(p4)
    c.execute("CREATE TABLE page (url, store, domain, markup, PRIMARY KEY (url, store))")
    c.executemany("INSERT INTO page VALUES (?,?,?,?)",
                  [(f"https://{d}/r{i}", "new", d, "jsonld") for d, n in SITES.items() for i in range(n)])
    c.commit()
    c.close()
    keep = tmp_path / "drop-tail.csv"
    with keep.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(CF.CSV_COLUMNS)
        for d in GRAND:
            w.writerow([d, "crawling", "T1", SITES[d], 0, 0, "keep"])
        w.writerow(["junk.net", "crawling", "T1", 5, 3, 3, "drop"])
    return {"phase4": p4, "keep": keep}


EXPECT = {
    "rich.com": ("allowlist", "keep"), "kochbar.de": ("allowlist", "keep"), "bbc.co.uk": ("allowlist", "keep"),
    "www.recettes.fr": ("allowlist", "keep"), "goodblog.net": ("grandfather-keep", "keep"),
    "eurecipes.eu": ("grandfather-keep", "keep"), "junk.net": ("tld", "drop"), "maple.ca": ("tld", "drop"),
    "food.io": ("tld", "drop"), "xn--bcher-kva.de": ("pattern:punycode", "drop"),
    "x-company.cl": ("pattern:x-prefix", "drop"), "biocoop-lyon.fr": ("pattern:biocoop-prefix", "drop"),
    "blog.kitchen.com": ("pattern:blog-subdomain", "drop"), "oceanspray.aw": ("pattern:oceanspray", "drop"),
    "demo.typo3.org": ("pattern:demo.typo3.org", "drop"), "blog.com": ("allowlist", "keep"),
}


def test_allowlist_membership():
    for d in ("a.com", "a.co.uk", "a.de", "a.is", "a.lu", "www.a.fr", "A.NL"):
        assert DT.tld_ok(d), d
    for d in ("a.net", "a.eu", "a.bzh", "a.blog", "a.io", "a.info", "a.co.th", "a.com.au", "a.ca", "a.edu",
              "a.biz", "a.tv", "a.games", "a.shop", "a.coop", "a.bio", "a.aw", "a.pe", "a.id", "a.cl"):
        assert not DT.tld_ok(d), d


def test_decide_every_rule(world):
    grand = DT.grandfathered(world["keep"])
    assert grand == set(GRAND)                          # the drop row is not grandfathered
    assert {d: DT.decide(d, grand) for d in SITES} == EXPECT


def test_dry_run_report_and_crawl_db_unchanged(fx, world, tmp_path, capsys):
    before = (fx.conn.execute("SELECT * FROM domains ORDER BY domain").fetchall(),
              fx.conn.execute("SELECT * FROM urls ORDER BY url_hash").fetchall())
    out = DT.drop_tld(str(fx.path), apply=False, keep_csv=world["keep"], phase4_path=world["phase4"])
    assert (out["keep"], out["drop"]) == (7, 9)
    assert out["reasons"]["grandfather-keep"] == 2 and out["reasons"]["tld"] == 3
    assert (fx.conn.execute("SELECT * FROM domains ORDER BY domain").fetchall(),
            fx.conn.execute("SELECT * FROM urls ORDER BY url_hash").fetchall()) == before
    rows = list(csv.DictReader(open(tmp_path / "drop-tld.csv")))
    assert tuple(rows[0]) == DT.REPORT_COLUMNS
    assert [r["domain"] for r in rows[:3]] == ["rich.com", "bbc.co.uk", "goodblog.net"]      # richest first
    assert {r["domain"]: (r["reason"], r["action"]) for r in rows} == EXPECT
    assert "tld 3" in capsys.readouterr().out


def test_apply_soft_flags_drops_only_and_is_idempotent(fx, world):
    keep_urls = fx.conn.execute("SELECT * FROM urls WHERE domain='rich.com' ORDER BY url_hash").fetchall()
    drop_urls = fx.conn.execute(
        "SELECT COUNT(*) FROM urls WHERE domain IN ('junk.net','maple.ca','blog.kitchen.com')"
    ).fetchone()[0]
    out = DT.drop_tld(str(fx.path), apply=True, keep_csv=world["keep"], phase4_path=world["phase4"],
                      log=lambda m: None)
    assert out["flagged"] == 9 and out["deleted"] == {"urls": 0, "domains": 0}
    # All domains remain; drops are soft-flagged.
    assert fx.conn.execute("SELECT COUNT(*) FROM domains").fetchone()[0] == len(SITES)
    flagged = {d for (d,) in fx.conn.execute(
        "SELECT domain FROM domains WHERE status=?", (DT.STATUS_DROPPED,))}
    assert flagged == {d for d, (_, a) in EXPECT.items() if a == "drop"}
    assert fx.conn.execute(
        "SELECT COUNT(*) FROM urls WHERE domain IN ('junk.net','maple.ca','blog.kitchen.com')"
    ).fetchone()[0] == drop_urls
    assert fx.conn.execute("SELECT * FROM urls WHERE domain='rich.com' ORDER BY url_hash").fetchall() == keep_urls
    assert fx.conn.execute(f"SELECT COUNT(*) FROM events WHERE kind='{DT.EV_DROP_TLD}'").fetchone()[0] == 1
    again = DT.drop_tld(str(fx.path), apply=True, keep_csv=world["keep"], phase4_path=world["phase4"],
                        log=lambda m: None)
    assert again["flagged"] == 0  # already dropped_tld; nothing deleted either
    assert again["deleted"] == {"urls": 0, "domains": 0}


def test_refusals_delete_nothing(fx, world, tmp_path, capsys):
    with pytest.raises(CF.FloorRefused, match="not found"):           # default grandfather CSV missing
        DT.drop_tld(str(fx.path), apply=True, phase4_path=world["phase4"])
    empty = tmp_path / "empty.csv"
    empty.write_text(",".join(CF.CSV_COLUMNS) + "\nx.net,crawling,T1,0,0,0,drop\n")
    with pytest.raises(CF.FloorRefused, match="no action=keep"):
        DT.drop_tld(str(fx.path), apply=True, keep_csv=empty, phase4_path=world["phase4"])
    with pytest.raises(CF.FloorRefused, match="not found"):           # phase4.db missing
        DT.drop_tld(str(fx.path), apply=True, keep_csv=world["keep"])
    with open(f"{fx.path}.refresh.lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert main(["refresh", "drop-tld", "--apply", "--db", str(fx.path), "--keep-csv", str(world["keep"]),
                     "--phase4", str(world["phase4"])]) == 3
    assert "refresh.lock is held" in capsys.readouterr().out
    assert fx.conn.execute("SELECT COUNT(*) FROM domains").fetchone()[0] == len(SITES)


def test_cli_dry_run(fx, world, capsys):
    assert main(["refresh", "drop-tld", "--dry-run", "--db", str(fx.path), "--keep-csv", str(world["keep"]),
                 "--phase4", str(world["phase4"])]) == 0
    out = capsys.readouterr().out
    assert "drop-tld dry-run: keep 7 · drop 9" in out and "pattern:punycode 1" in out
    assert fx.conn.execute("SELECT COUNT(*) FROM domains").fetchone()[0] == len(SITES)
    with pytest.raises(SystemExit):
        main(["refresh", "drop-tld", "--dry-run", "--apply", "--db", str(fx.path)])
