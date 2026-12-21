"""Ship 4 (Option C): legacy-hygiene export, harvest-redirects, cc_loop_v2 re-screen, protected files unchanged.
Fixture databases only: no network, no model, no production database."""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys

import pytest

from common.config import ROOT
from pipeline import harvest
from pipeline import hygiene as H

SHIP4_BASE = "4b938040d"   # last commit before the Ship 4 build (spec review 2)
PROTECTED = ["phase4/cc-templates/domain_run.py", "phase4/cc-templates/make_manifest.py",
             "phase4/cc-templates/apply.py", "phase4/cc-templates/checks.py", "phase4/cc-templates/score.py",
             "phase4/cc-headless/remeasure_loop.py", "phase4/cc-headless/cc_loop.py",
             "fetch/queue_s2_batch.py", "phase5/loader_v2.py"]


def mkdb(path, script, rows=()):
    c = sqlite3.connect(path)
    c.executescript(script)
    for sql, vals in rows:
        c.executemany(sql, vals)
    c.commit()
    c.close()
    return path


@pytest.fixture
def legacy(tmp_path, fx):
    """Old stores and held stores, small."""
    join = mkdb(tmp_path / "join.db", """
        CREATE TABLE recipe (url TEXT PRIMARY KEY, srp_url_status TEXT, language TEXT);
        CREATE TABLE domain (domain TEXT PRIMARY KEY, domain_status TEXT);""", [
        ("INSERT INTO recipe VALUES (?,?,?)", [
            ("https://dead.com/a", "nxdomain", "en"), ("https://old.com/gone", "redirect_gone", "en"),
            ("https://old.com/ok", "fetched", "en")]),
        ("INSERT INTO domain VALUES (?,?)", [("dead.com", "nxdomain"), ("old.com", "responding"),
                                            ("nul.com", None)])])
    verify = mkdb(tmp_path / "verify.db", """
        CREATE TABLE recipe (url TEXT PRIMARY KEY, url_status TEXT, redirect_to_url TEXT);
        CREATE TABLE domain (domain TEXT PRIMARY KEY, domain_status TEXT, sample_final_url TEXT);
        CREATE TABLE seed (url TEXT PRIMARY KEY, found_on TEXT, discovered_via TEXT, domain TEXT, in_recipes INT,
                           created_at TEXT);""", [
        ("INSERT INTO recipe VALUES (?,?,?)", [
            ("https://dead.com/a", "nxdomain", None),
            ("https://vonly.com/x", "unreachable", None),                     # verify.db-only dead URL
            ("https://old.com/r1", "fetched", "https://new.com/r1"),         # in phase4 redirect
            ("https://old.com/r9", "fetched", "https://new.com/r9"),         # not in phase4 redirect: unclassified
            ("https://old.com/w", "fetched", "http://www.old.com/w/")]),     # same address: not a redirect
        ("INSERT INTO domain VALUES (?,?,?)", [("dead.com", "nxdomain", None), ("live.com", "live", None),
                                              ("gone.com", "unreachable", "https://x")]),
        ("INSERT INTO seed VALUES (?,?,?,?,?,?)", [
            ("https://s.com/1", "https://s.com/", "listing", "s.com", 0, ""),
            ("https://s.com/held", "https://s.com/", "listing", "s.com", 0, "")])])
    phase5 = mkdb(tmp_path / "phase5.db", "CREATE TABLE recipes (url TEXT);",
                  [("INSERT INTO recipes VALUES (?)", [("https://new.com/in5",)])])
    phase4 = mkdb(tmp_path / "phase4.db", """
        CREATE TABLE page (url TEXT, store TEXT, domain TEXT, missing INT);
        CREATE TABLE redirect (url TEXT, store TEXT, language TEXT, landed_url TEXT, action TEXT);""", [
        ("INSERT INTO page VALUES (?,?,?,?)", [("http://www.s.com/held/", "new", "s.com", 0),
                                              ("https://new.com/in4", "new", "new.com", 0)]),
        ("INSERT INTO redirect VALUES (?,?,?,?,?)", [
            ("https://old.com/r1", "srp", "en", "https://new.com/r1", "re-capture at the landed address"),
            ("https://old.com/r1b", "srp", "en", "http://www.new.com/r1/", "landed page: new recipe candidate"),
            ("https://old.com/r2", "srp", "en", "https://new.com/in5", "re-capture at the landed address"),
            ("https://old.com/r3", "srp", "en", "https://new.com/in4", "re-capture at the landed address"),
            ("https://old.com/r4", "srp", "en", "https://new.com/incn", "re-capture at the landed address"),
            ("https://old.com/r5", "srp", "en", "https://cookbooks.com/z", "re-capture at the landed address"),
            ("https://old.com/r6", "srp", "en", "https://bad.com/z", "re-capture at the landed address"),
            ("https://old.com/r7", "srp", "en", "https://dead.com/a", "re-capture at the landed address"),
            ("https://old.com/r8", "srp", "en", "https://fresh.com/p", "landed page: new recipe candidate"),
            ("https://old.com/g", "srp", "en", "https://food.com/", "none: recipe gone"),
            ("https://old.com/fr", "srp", "fr", "https://new.com/fr", "re-capture at the landed address")])])
    fx.domain("new.com").domain("bad.com", "rejected")
    fx.conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status) VALUES ('h1','new.com',"
                    "'https://new.com/incn','https://new.com/incn','pending')")
    fx.conn.commit()
    return dict(join=join, verify=verify, phase5=phase5, phase4=phase4, crawl=fx.path, out=tmp_path / "hyg.db")


def quiet(*_):
    pass


# ---------- legacy-hygiene ----------

def test_hygiene_export(legacy):
    p = H.plan(join=legacy["join"], verify=legacy["verify"], phase5=legacy["phase5"], phase4=legacy["phase4"],
               crawl=legacy["crawl"], log=quiet)
    assert not legacy["out"].exists()   # plan writes nothing
    H.write(p, legacy["out"])
    c = sqlite3.connect(legacy["out"])
    dnc = {r[0]: (r[2], r[3]) for r in c.execute("SELECT * FROM do_not_chase_url")}
    assert dnc == {"https://dead.com/a": ("nxdomain", "join"), "https://old.com/gone": ("redirect_gone", "join"),
                   "https://vonly.com/x": ("unreachable", "verify")}
    doms = {r[0]: r[1:] for r in c.execute("SELECT * FROM legacy_domain")}
    assert set(doms) == {"dead.com", "gone.com", "nul.com"}   # responding (join) and live (verify) not exported
    assert doms["dead.com"] == ("nxdomain", "nxdomain", None)
    assert doms["gone.com"] == ("unreachable", None, "https://x")
    assert [r[0] for r in c.execute("SELECT url FROM verify_seed_unharvested")] == ["https://s.com/1"]
    assert p["counts"]["do_not_chase verify.db only"] == 1
    assert H.load_do_not_chase(legacy["out"]) == {"dead.com/a", "old.com/gone", "vonly.com/x"}
    assert H.load_do_not_chase(legacy["out"].with_name("absent.db")) is None


# ---------- harvest-redirects ----------

@pytest.fixture(autouse=True)
def no_reject_list(monkeypatch):
    """The PO's reject list file is not read: bad.com is rejected through crawl-new.db domains.status only."""
    import common.reject_domains as rd
    monkeypatch.setattr(rd, "rejected_domains", lambda *a, **k: set())


def hplan(legacy, hygiene):
    return harvest.plan(phase4=legacy["phase4"], phase5=legacy["phase5"], crawl=legacy["crawl"],
                        verify=legacy["verify"], hygiene=hygiene, log=quiet)


def test_rejected_reads_both_sources(fx, monkeypatch):
    import common.reject_domains as rd
    fx.domain("www.bad.com", "rejected").domain("ok.com")
    monkeypatch.setattr(rd, "rejected_domains", lambda *a, **k: {"listed.com"})
    assert harvest.rejected(fx.conn) == {"bad.com", "listed.com"}


def test_cli_dry_runs_write_nothing(legacy, fx, monkeypatch, capsys):
    from pipeline.__main__ import main
    monkeypatch.setattr(H, "PHASE4", legacy["phase4"])
    monkeypatch.setattr(H, "PHASE5", legacy["phase5"])
    monkeypatch.setattr(H, "HYGIENE", legacy["out"])
    monkeypatch.setattr(H, "join_path", lambda: legacy["join"])
    monkeypatch.setattr(H, "verify_path", lambda: legacy["verify"])
    before = fx.conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0]
    assert main(["legacy-hygiene"]) == 0
    assert not legacy["out"].exists()
    assert main(["harvest-redirects", "--db", str(fx.path)]) == 0
    out = capsys.readouterr().out
    assert "to queue before do_not_chase: 3" in out and "dry-run: nothing written" in out
    assert "unclassified: https://old.com/r9 -> https://new.com/r9" in out
    assert fx.conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0] == before
    assert main(["legacy-hygiene", "--apply"]) == 0
    assert legacy["out"].exists()
    assert main(["harvest-redirects", "--db", str(fx.path), "--apply"]) == 0
    assert fx.conn.execute("SELECT COUNT(*) FROM urls WHERE discovered_via='legacy_redirect'").fetchone()[0] == 2


def test_harvest_dry_run_without_hygiene(legacy, fx):
    before = fx.conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0]
    p = hplan(legacy, legacy["out"])   # file absent
    n = p["counts"]
    assert n["source rows"] == 9            # en and the two actions; 'none: recipe gone' and fr left out
    assert n["distinct targets"] == 8        # new.com/r1 twice by url_key
    assert n["skip cookbooks.com"] == 1 and n["skip rejected domain"] == 1
    assert n["held in phase5.db"] == 1 and n["held in phase4.db"] == 1 and n["held in crawl-new.db"] == 1
    assert n["to queue before do_not_chase"] == 3   # new.com/r1, dead.com/a, fresh.com/p
    assert n["do_not_chase rule"].startswith("not applied")
    assert p["unclassified"] == [("https://old.com/r9", "https://new.com/r9")]
    assert fx.conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0] == before
    with pytest.raises(SystemExit):
        harvest.apply(fx.conn, p)


@pytest.mark.parametrize("start,end", [("crawling", "crawling"), ("queued", "crawling"), ("browser", "browser")])
def test_harvest_apply(legacy, fx, start, end):
    fx.conn.execute("UPDATE domains SET status=? WHERE domain='new.com'", (start,))
    fx.conn.commit()
    H.write(H.plan(join=legacy["join"], verify=legacy["verify"], phase5=legacy["phase5"],
                   phase4=legacy["phase4"], crawl=legacy["crawl"], log=quiet), legacy["out"])
    p = hplan(legacy, legacy["out"])
    assert p["counts"]["removed by do_not_chase"] == 1
    assert p["counts"]["to queue"] == 2
    assert p["new_domains"] == ["fresh.com"]
    c = harvest.apply(fx.conn, p)
    assert c["urls inserted"] == 2 and c["domains inserted"] == 1
    rows = {r[0]: (r[1], r[2]) for r in fx.conn.execute("SELECT url, status, discovered_via FROM urls "
                                                        "WHERE discovered_via='legacy_redirect'")}
    assert rows == {"https://new.com/r1": ("pending", "legacy_redirect"),
                    "https://fresh.com/p": ("pending", "legacy_redirect")}
    assert fx.status("fresh.com")[0] == "queued"
    assert fx.status("new.com")[0] == end   # queued -> crawling (#598); any other status is not changed
    assert c["domains queued -> crawling"] == (start == "queued")
    assert fx.events(harvest.EV_HARVEST) == [None]
    assert "https://old.com/r9" not in rows and "https://new.com/r9" not in rows   # unclassified never queued
    assert harvest.apply(fx.conn, p)["urls ignored (url_hash present)"] == 2       # a second apply adds nothing


# ---------- cc_loop_v2 ----------

@pytest.fixture
def loop(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "phase4/cc-headless"))
    import cc_loop as cl
    import cc_loop_v2 as v2
    root = tmp_path / "root"
    (root / "state").mkdir(parents=True)
    (root / "reports/phase4/cc-templates").mkdir(parents=True)
    (root / "input").mkdir()
    (root / "reports/phase4/cc-templates/OVERNIGHT-STATUS.md").write_text("- listed.com (done)\n")
    (root / "input/seed-domains-po-17SEP2026.txt").write_text("")
    counts = {"grew.com": 80, "same.com": 70, "old103.com": 90, "small.com": 20, "bot.com": 400,
              "fresh.com": 60, "tpl.com": 500, "cookbooks.com": 900, "listed.com": 300}
    mkdb(root / "state/phase4.db", "CREATE TABLE page (url TEXT, domain TEXT, missing INT);",
         [("INSERT INTO page VALUES (?,?,0)", [(f"https://{d}/{i}", d) for d, n in counts.items() for i in range(n)])])
    mkdb(root / "state/cc-templates.db", "CREATE TABLE template_version (domain TEXT);",
         [("INSERT INTO template_version VALUES (?)", [("tpl.com",)])])
    english = {"grew.com": 55, "same.com": 30, "old103.com": 60, "fresh.com": 60}
    screened = []

    def screen(d, floor=50):
        screened.append(d)
        n = english.get(d, 0)
        return (n >= floor, '' if n >= floor else f'{n} English pages (< {floor})', n)

    saved = []
    monkeypatch.setattr(cl, "ROOT", root)
    monkeypatch.setattr(cl, "screen", screen)
    monkeypatch.setattr(cl, "save_state", lambda st: saved.append(json.loads(json.dumps(st))))
    monkeypatch.setattr(cl, "log", quiet)
    st = {
        "grew.com": {"status": "skipped_screen", "reason": "40 English pages (< 50)", "pages": 40, "p4_count": 60},
        "same.com": {"status": "skipped_screen", "reason": "30 English pages (< 50)", "pages": 30, "p4_count": 70},
        "old103.com": {"status": "skipped_screen", "reason": "60 English pages (< 103)", "pages": 60},
        "small.com": {"status": "skipped_screen", "reason": "10 English pages (< 103)", "pages": 10},
        "bot.com": {"status": "skipped_screen", "reason": "bot-check titles on 390 of 400 pages", "pages": 400},
    }
    return v2, st, screened, saved


def test_v2_rescreen_and_candidates(loop):
    v2, st, screened, saved = loop
    cands = v2.candidates(st)
    # grew.com: count grew past p4_count, now 55 English -> offered; old103.com: old floor, 60 English -> offered
    assert set(cands) == {"grew.com", "old103.com", "fresh.com"}
    assert cands[0] == "old103.com"   # largest phase4.db count first (cc_loop order)
    # same.com: p4_count 70 = count 70 -> not screened; small.com: 20 < floor -> not screened, stamped
    assert sorted(screened) == ["grew.com", "old103.com"]
    assert st["small.com"]["p4_count"] == 20 and st["small.com"]["status"] == "skipped_screen"
    assert "bot.com" in st and "p4_count" not in st["bot.com"]   # bot-check skip never re-screened
    assert "tpl.com" not in cands and "cookbooks.com" not in cands and "listed.com" not in cands
    assert saved   # state written once the re-screen changed it


def test_v2_no_rescreen_loop(loop):
    v2, st, screened, _ = loop
    st["same.com"].pop("p4_count")   # an entry without p4_count is re-screened once
    v2.candidates(st)
    assert screened.count("same.com") == 1 and st["same.com"]["p4_count"] == 70
    screened.clear()
    v2.candidates(st)
    v2.candidates(st)
    assert screened == []   # no new pages: no further re-screen


def test_v2_seed_domain_floor_1(loop):
    v2, st, screened, _ = loop
    (v2.cl.ROOT / "input/seed-domains-po-17SEP2026.txt").write_text("https://www.small.com/\n")
    v2.candidates(st)
    assert "small.com" in screened                       # 20 pages >= seed floor 1: screened, not just stamped
    assert st["small.com"]["reason"] == "0 English pages (< 1)" and st["small.com"]["p4_count"] == 20


def test_v2_dry_run_writes_nothing(loop, tmp_path, monkeypatch, capsys):
    v2, st, screened, saved = loop
    state = tmp_path / "state.json"
    state.write_text(json.dumps(st))
    monkeypatch.setattr(v2.cl, "STATE", state)
    monkeypatch.setattr(sys, "argv", ["cc_loop_v2.py", "--dry-run"])
    v2.main()
    out = capsys.readouterr().out
    assert "due for re-screen: 3" in out and "re-screen: passed 2, still failing 1" in out
    assert json.loads(state.read_text()) == st and saved == []


def test_v2_main_installs_candidates(loop, monkeypatch):
    v2, *_ = loop
    seen = {}
    monkeypatch.setattr(v2.cl, "candidates", v2._candidates_v1)
    monkeypatch.setattr(v2.cl, "main", lambda: seen.update(fn=v2.cl.candidates, argv=list(sys.argv)))
    monkeypatch.setattr(sys, "argv", ["cc_loop_v2.py", "--templates-only", "--limit", "1"])
    v2.main()
    assert seen["fn"] is v2.candidates                  # Slots.claim now calls the re-screening candidates()
    assert seen["argv"] == ["cc_loop_v2.py", "--templates-only", "--limit", "1"]   # cc_loop options pass through


# ---------- Option C: protected files unchanged ----------
