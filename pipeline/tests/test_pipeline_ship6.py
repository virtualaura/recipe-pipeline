"""Ship 6: URL supply / site freshness (`pipeline refresh`), `done` retired. CC-PIPELINE-SHIP6-PROMPT-09DEC2026.md.
Fixture databases and a fake sitemap fetch only: no network, no production database."""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from common import db
from common.config import ROOT
from crawl.a6_fetch import PLAIN_PASS_SQL
from crawl.canonicalize import url_hash
from pipeline import content_floor as CF
from pipeline import hygiene as H
from pipeline import refresh as R
from pipeline import register as preg
from pipeline.__main__ import main

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


def ago(days: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")


def mkdb(path, script, rows=()):
    c = sqlite3.connect(path)
    c.executescript(script)
    for sql, vals in rows:
        c.executemany(sql, vals)
    c.commit()
    c.close()
    return path


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    """No test reads state/pages-new.db, state/legacy-hygiene.db or state/discovery.db, or writes the refresh log."""
    monkeypatch.setattr(R, "PAGES_NEW", tmp_path / "no-pages-new.db")
    monkeypatch.setattr(R, "DISCOVERY", tmp_path / "no-discovery.db")
    monkeypatch.setattr(R, "LOG", tmp_path / "pipeline-refresh.log")
    monkeypatch.setattr(H, "HYGIENE", tmp_path / "no-hygiene.db")
    monkeypatch.setattr(CF, "load_page_counts", lambda *a, **k: RichSites())   # Ship 6b floor: every site kept


class RichSites(CF.PageCounts):
    """Ship 6b content floor off for the Ship 6 cases: every site has more pages than the floor."""

    def pages(self, domain):
        return 10 ** 6


@pytest.fixture
def held(tmp_path):
    """phase4.db page, pages-new.db pages and legacy-hygiene.db, small."""
    p4 = mkdb(tmp_path / "phase4.db", "CREATE TABLE page (url, store, domain, markup);", [
        ("INSERT INTO page VALUES (?,?,?,?)", [("https://www.site.com/in-phase4", "new", "site.com", "jsonld")])])
    pn = mkdb(tmp_path / "pages-new.db", "CREATE TABLE pages (url TEXT PRIMARY KEY, domain TEXT);", [
        ("INSERT INTO pages VALUES (?,?)", [("https://site.com/in-pages-new/", "site.com")])])
    hy = mkdb(tmp_path / "legacy-hygiene.db", """
        CREATE TABLE do_not_chase_url (url TEXT PRIMARY KEY, url_key TEXT, status TEXT, source TEXT);
        CREATE TABLE legacy_domain (domain TEXT PRIMARY KEY, verify_status TEXT, join_status TEXT,
                                    sample_final_url TEXT);""", [
        ("INSERT INTO do_not_chase_url VALUES (?,?,?,?)", [("https://site.com/dead", "site.com/dead", "nxdomain",
                                                            "join")]),
        ("INSERT INTO legacy_domain VALUES (?,?,?,?)", [("www.deadhost.com", "nxdomain", "nxdomain", None)])])
    return {"phase4": p4, "pages_new": pn, "hygiene": hy}


def known(held):
    return R.Known(phase4=held["phase4"], pages_new=held["pages_new"], hygiene=held["hygiene"])


class Sitemaps:
    """Fake fetch: robots.txt points at /sitemap.xml (an index) -> /sm-1.xml (a urlset of `locs`)."""

    def __init__(self, sites: dict[str, list[str]]):
        self.sites, self.calls = sites, []

    def __call__(self, url):
        self.calls.append(url)
        host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
        locs = self.sites.get(host)
        if locs is None:
            return None, "http_404"
        if url.endswith("/robots.txt"):
            return (f"User-agent: *\nSitemap: https://{host}/sitemap.xml\n", None) if "www." not in url else \
                (None, "http_404")
        if url.endswith("/sitemap.xml"):
            return (f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap>'
                    f'<loc>https://{host}/sm-1.xml</loc></sitemap></sitemapindex>', None)
        if url.endswith("/sm-1.xml"):
            body = "".join(f"<url><loc>{u}</loc></url>" for u in locs)
            return f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>', None
        return None, "http_404"


def refresh(fx, fetch, held=None, **kw):
    kw.setdefault("hours", 1)
    kw.setdefault("workers", 1)
    k = known(held) if held else R.Known(phase4="/nonexistent", pages_new="/nonexistent", hygiene="/nonexistent")
    return R.run(str(fx.path), fetch=fetch, known=k, rules={}, prefixes_fn=lambda d: [], signals=False,
                 log=lambda m: None, **kw)


def dom(fx, d):
    fx.conn.commit()
    return dict(fx.conn.execute("SELECT * FROM domains WHERE domain=?", (d,)).fetchone())


def url_row(fx, url):
    return fx.conn.execute("SELECT * FROM urls WHERE url_hash=?", (url_hash(url),)).fetchone()


# 1 ------------------------------------------------------------------------------------------------------------

def test_migrate_adds_columns_with_defaults_idempotent(fx):
    fx.domain("a.com")
    assert not R.has_columns(fx.conn)
    assert R.ensure_columns(fx.conn) == ["last_checked_at", "last_new_recipe_at", "check_every_days", "activity"]
    assert R.ensure_columns(fx.conn) == []
    d = dom(fx, "a.com")
    assert (d["activity"], d["check_every_days"], d["last_checked_at"], d["last_new_recipe_at"]) == \
        ("active", 7, None, None)
    fx.domain("b.com")                                  # a row added later gets the column defaults
    assert (dom(fx, "b.com")["activity"], dom(fx, "b.com")["check_every_days"]) == ("active", 7)


# 2 ------------------------------------------------------------------------------------------------------------

def test_remap_done_to_crawling_keeps_tier(fx):
    fx.domain("southernliving.com", "done", "safari").urls("southernliving.com", 3)
    fx.domain("idle.com", "done", "T1")
    fx.domain("rej.com", "rejected").domain("br.com", "browser", "safari").domain("np.com", "needs_po")
    moved = R.migrate_done(fx.conn)
    assert sorted(r["domain"] for r in moved) == ["idle.com", "southernliving.com"]
    assert fx.status("southernliving.com") == ("crawling", "safari")     # pending: plain pass takes them
    assert fx.status("idle.com") == ("crawling", "T1")                    # idle: refresh visits it when due
    for d in ("southernliving.com", "idle.com"):
        assert (dom(fx, d)["activity"], dom(fx, d)["check_every_days"]) == ("active", 7)
    assert [fx.status(d)[0] for d in ("rej.com", "br.com", "np.com")] == ["rejected", "browser", "needs_po"]
    assert sorted(fx.events(R.EV_MIGRATE_DONE)) == ["idle.com", "southernliving.com"]
    assert R.done_rows(fx.conn) == [] and R.migrate_done(fx.conn) == []
    n = fx.conn.execute(f"SELECT COUNT(*) FROM urls u JOIN domains d ON d.domain=u.domain "
                        f"WHERE u.status='pending' AND {PLAIN_PASS_SQL}").fetchone()[0]
    assert n == 3


# 3 ------------------------------------------------------------------------------------------------------------

DONE_WRITE = re.compile(r"""SET\s+status\s*=\s*'done'|set_domain_status\([^)]*["']done["']|"""
                        r"""VALUES\s*\(\?,\s*'done'|to\s*=\s*["']done["']""", re.I)
WRITERS = ["crawl/engine.py", "crawl/run_batch.py", "fetch/import_collection.py", "common/db.py",
           *sorted(str(p.relative_to(ROOT)) for p in (ROOT / "pipeline").glob("*.py"))]






# 4 ------------------------------------------------------------------------------------------------------------

def test_due_selection(fx):
    R.ensure_columns(fx.conn)
    for d, st in (("new.com", "crawling"), ("fresh.com", "crawling"), ("stale.com", "crawling"),
                  ("closed.com", "closed"), ("rej.com", "rejected"), ("dorm-recent.com", "crawling"),
                  ("dorm-old.com", "crawling"), ("queued.com", "queued"), ("old.com", "done"),
                  ("deadhost.com", "crawling"), ("br.com", "browser"), ("np.com", "needs_po")):
        fx.domain(d, st)
    upd = "UPDATE domains SET last_checked_at=?, activity=?, check_every_days=? WHERE domain=?"
    fx.conn.executemany(upd, [(ago(3), "active", 7, "fresh.com"), (ago(8), "active", 7, "stale.com"),
                              (ago(30), "dormant", 14, "dorm-recent.com"), (ago(91), "dormant", 14, "dorm-old.com"),
                              (ago(200), "active", 7, "closed.com"), (ago(200), "active", 7, "rej.com")])
    rows, n = R.due_rows(fx.conn, datetime.now(timezone.utc), dead_hosts={"deadhost.com"})
    assert [r["domain"] for r in rows] == ["br.com", "new.com", "np.com", "dorm-old.com", "stale.com"]
    assert n["not due: status closed"] == 1 and n["not due: status rejected"] == 1
    assert n["not due: status done"] == 1 and n["not due: status queued"] == 1
    assert n["not due: legacy dead host"] == 1
    assert n["not due yet: active"] == 1 and n["not due yet: dormant"] == 1


# 5 ------------------------------------------------------------------------------------------------------------

def test_refresh_queues_unknown_locs_only(fx, held):
    fx.domain("site.com").urls("site.com", 1, status="uploaded", prefix="old")
    locs = ["https://site.com/new-recipe", "https://site.com/old0", "https://www.site.com/in-phase4",
            "https://site.com/in-pages-new", "https://site.com/dead", "https://site.com/photo.jpg",
            "https://other.com/recipe", "https://site.com/", "https://site.com/tag/soup/",
            "https://site.com/new-recipe/"]
    out = refresh(fx, Sitemaps({"site.com": locs}), held)
    assert out["checked"] == 1 and out["queued"] == 1
    r = url_row(fx, "https://site.com/new-recipe")
    assert (r["status"], r["discovered_via"]) == ("pending", R.TAG_FIRST)
    assert fx.url_counts("site.com") == {"pending": 1, "uploaded": 1}
    d = dom(fx, "site.com")
    assert d["last_checked_at"] is not None and d["status"] == "crawling"
    # a later check: the same locs are all known now; one new address gets the later-check tag
    fx.conn.execute("UPDATE domains SET last_checked_at=? WHERE domain='site.com'", (ago(30),))
    fx.conn.commit()
    out = refresh(fx, Sitemaps({"site.com": locs + ["https://site.com/brand-new"]}), held)
    assert out["queued"] == 1
    assert url_row(fx, "https://site.com/brand-new")["discovered_via"] == R.TAG
    assert fx.url_counts("site.com") == {"pending": 2, "uploaded": 1}
    assert fx.events(R.EV_CHECK) == ["site.com", "site.com"]


def test_no_sitemap_is_a_finished_empty_check(fx):
    fx.domain("nositemap.com")
    out = refresh(fx, Sitemaps({}))
    assert out["checked"] == 1 and out["no_sitemap"] == 1 and out["queued"] == 0
    d = dom(fx, "nositemap.com")
    assert d["last_checked_at"] is not None and d["check_every_days"] == 10


# 6 ------------------------------------------------------------------------------------------------------------

def test_ladder_steps():
    assert [R.step_up(d) for d in R.LADDER] == [2, 5, 7, 10, 14, 14]
    assert [R.step_down(d) for d in R.LADDER] == [1, 1, 2, 5, 7, 10]


def test_empty_check_lengthens_then_dormant(fx):
    fx.domain("quiet.com")
    fetch = Sitemaps({"quiet.com": ["https://quiet.com/old0"]})
    fx.urls("quiet.com", 1, status="uploaded", prefix="old")
    seen = []
    for _ in range(4):
        refresh(fx, fetch)
        d = dom(fx, "quiet.com")
        seen.append((d["check_every_days"], d["activity"]))
        fx.conn.execute("UPDATE domains SET last_checked_at=? WHERE domain='quiet.com'", (ago(200),))
        fx.conn.commit()
    assert seen == [(10, "active"), (14, "active"), (14, "dormant"), (14, "dormant")]


def test_flood_of_new_locs_does_not_shorten_or_set_new_recipe(fx):
    fx.domain("southernliving.com", "done", "safari")
    R.migrate_done(fx.conn)
    locs = [f"https://southernliving.com/recipes/dish-{i}" for i in range(500)]
    out = refresh(fx, Sitemaps({"southernliving.com": locs}))
    assert out["queued"] == 500
    d = dom(fx, "southernliving.com")
    assert d["check_every_days"] >= 7 and d["last_new_recipe_at"] is None
    assert (d["status"], d["fetch_tier"]) == ("crawling", "safari")
    assert {r[0] for r in fx.conn.execute("SELECT discovered_via FROM urls")} == {R.TAG_FIRST}


def _scanned(tmp_path, fx, rows):
    """Mark urls uploaded (fetched now) and give them phase4.db page rows with the given markup."""
    p4 = tmp_path / "phase4-scan.db"
    c = sqlite3.connect(p4)
    c.execute("CREATE TABLE IF NOT EXISTS page (url, store, domain, markup)")
    for url, markup in rows:
        fx.conn.execute("UPDATE urls SET status='uploaded', fetched_at=? WHERE url_hash=?", (db.utcnow(),
                                                                                          url_hash(url)))
        c.execute("INSERT INTO page VALUES (?,?,?,?)", (url, "new", "x", markup))
    c.commit()
    c.close()
    fx.conn.commit()
    return p4


def test_confirm_hook_shortens_only_for_later_check_recipes(tmp_path, fx):
    fx.domain("a.com").domain("b.com").domain("c.com")
    refresh(fx, Sitemaps({"a.com": ["https://a.com/first"], "b.com": ["https://b.com/first"],
                          "c.com": ["https://c.com/r"]}))
    # a.com, b.com: first check (backlog tag); later check finds one new address each
    fx.conn.execute("UPDATE domains SET last_checked_at=? WHERE domain IN ('a.com','b.com')", (ago(30),))
    fx.conn.commit()
    refresh(fx, Sitemaps({"a.com": ["https://a.com/first", "https://a.com/later"],
                          "b.com": ["https://b.com/first", "https://b.com/shop"]}))
    before = {d: dom(fx, d)["check_every_days"] for d in ("a.com", "b.com", "c.com")}
    p4 = _scanned(tmp_path, fx, [("https://a.com/first", "jsonld"), ("https://a.com/later", "jsonld"),
                                 ("https://b.com/first", "jsonld"), ("https://b.com/shop", "none"),
                                 ("https://c.com/r", "jsonld")])
    assert R.confirm_new_recipes(fx.conn, p4) == ["a.com"]
    a = dom(fx, "a.com")
    assert a["last_new_recipe_at"] is not None and a["check_every_days"] == R.step_down(before["a.com"])
    assert dom(fx, "b.com")["last_new_recipe_at"] is None          # decor/shop page: no recipe markup
    assert dom(fx, "b.com")["check_every_days"] == before["b.com"]
    assert dom(fx, "c.com")["last_new_recipe_at"] is None          # first-check backlog never confirms
    assert R.confirm_new_recipes(fx.conn, p4) == []                 # once per landed recipe
    assert fx.events(R.EV_CONFIRM) == ["a.com"]


def test_confirm_reactivates_dormant_one_step_down(tmp_path, fx):
    fx.domain("d.com")
    R.ensure_columns(fx.conn)
    fx.conn.execute("UPDATE domains SET last_checked_at=?, check_every_days=14, activity='dormant'", (ago(100),))
    fx.conn.commit()
    refresh(fx, Sitemaps({"d.com": ["https://d.com/new"]}))
    assert url_row(fx, "https://d.com/new")["discovered_via"] == R.TAG
    p4 = _scanned(tmp_path, fx, [("https://d.com/new", "microdata")])
    preg_out = preg.confirm_refresh(fx.conn, p4, log=lambda m: None)
    assert preg_out == ["d.com"]
    d = dom(fx, "d.com")
    assert (d["activity"], d["check_every_days"]) == ("active", 10)
    # the next empty check does not lengthen: a confirmed recipe landed since the previous check
    fx.conn.execute("UPDATE domains SET last_checked_at=? WHERE domain='d.com'", (ago(100),))
    fx.conn.execute("UPDATE domains SET last_new_recipe_at=? WHERE domain='d.com'", (ago(1),))
    fx.conn.commit()
    refresh(fx, Sitemaps({"d.com": ["https://d.com/new"]}))
    assert dom(fx, "d.com")["check_every_days"] == 10


def test_register_run_calls_the_confirm_hook(tmp_path, fx):
    fx.domain("a.com")
    R.ensure_columns(fx.conn)
    fx.conn.execute("UPDATE domains SET last_checked_at=?", (ago(30),))
    fx.conn.commit()
    refresh(fx, Sitemaps({"a.com": ["https://a.com/later"]}))
    fx.conn.execute("UPDATE urls SET gcs_html='new/x'")
    fx.conn.commit()
    p4 = _scanned(tmp_path, fx, [])

    class Done:
        returncode = 0

    def runner(cmd, cwd):
        c = sqlite3.connect(p4)
        c.execute("INSERT INTO page VALUES (?,?,?,?)", ("https://a.com/later", "new", "a.com", "jsonld"))
        c.commit()
        c.close()
        return Done()
    fx.conn.execute("UPDATE urls SET status='uploaded', fetched_at=?", (db.utcnow(),))
    fx.conn.commit()
    out = preg.run(fx.conn, fx.path, phase4_path=p4, runner=runner, log=lambda m: None)
    assert out["ran"] and out["refresh_confirmed"] == ["a.com"]


def test_confirm_hook_is_a_noop_without_columns(tmp_path, fx):
    fx.domain("a.com")
    assert R.confirm_new_recipes(fx.conn, _scanned(tmp_path, fx, [])) == []


# 7 ------------------------------------------------------------------------------------------------------------

class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_hours_stop_abandons_inflight_and_starts_no_new_site(fx):
    for d in ("a.com", "b.com", "c.com"):
        fx.domain(d)
    clock = Clock()
    inner = Sitemaps({d: [f"https://{d}/r"] for d in ("a.com", "b.com", "c.com")})

    def fetch(url):
        if "a.com/sitemap.xml" in url:
            clock.t = 2 * 3600                      # the wall clock passes mid-walk of a.com
        return inner(url)
    out = refresh(fx, fetch, clock=clock, grace=0)
    assert out["stop"] == "--hours 1 reached"
    assert out["checked"] == 0 and out["abandoned"] == 1 and out["not started"] == 2
    assert all(dom(fx, d)["last_checked_at"] is None for d in ("a.com", "b.com", "c.com"))
    assert fx.url_counts("a.com") == {}
    assert not any("b.com" in u or "c.com" in u for u in inner.calls)


def test_hours_stop_after_a_finished_site(fx):
    for d in ("a.com", "b.com"):
        fx.domain(d)
    clock = Clock()
    inner = Sitemaps({d: [f"https://{d}/r"] for d in ("a.com", "b.com")})

    def fetch(url):
        out = inner(url)
        if "a.com/sm-1.xml" in url:
            clock.t = 2 * 3600                      # passes on a.com's last request: a.com finishes
        return out
    out = refresh(fx, fetch, clock=clock, grace=0)
    assert out["checked"] == 1 and out["not started"] == 1
    assert dom(fx, "a.com")["last_checked_at"] is not None and dom(fx, "b.com")["last_checked_at"] is None


# 8 ------------------------------------------------------------------------------------------------------------

def test_cli_status_migrate_and_dry_run_write_nothing(fx, monkeypatch, capsys):
    fx.domain("southernliving.com", "done", "safari").domain("live.com").domain("gone.com", "closed")
    before = fx.conn.execute("SELECT * FROM domains ORDER BY domain").fetchall()
    assert main(["refresh", "--db", str(fx.path), "status"]) == 0
    assert "still done 1" in capsys.readouterr().out
    assert main(["refresh", "--db", str(fx.path), "migrate-done", "--dry-run"]) == 0
    assert main(["refresh", "--db", str(fx.path)]) == 2                       # --hours required
    monkeypatch.setattr(R, "live_fetch_factory",
                        lambda: Sitemaps({"live.com": ["https://live.com/r"]}))
    assert main(["refresh", "--db", str(fx.path), "--hours", "1", "--dry-run", "--workers", "1"]) == 0
    out = capsys.readouterr().out
    assert "dry-run" in out and "queued 1" in out
    assert fx.conn.execute("SELECT * FROM domains ORDER BY domain").fetchall() == before
    assert not R.has_columns(fx.conn) and fx.url_counts("live.com") == {}
    assert main(["refresh", "migrate-done", "--apply", "--db", str(fx.path)]) == 0
    assert fx.status("southernliving.com") == ("crawling", "safari")
    assert main(["refresh", "--db", str(fx.path), "status"]) == 0
    assert "still done 0" in capsys.readouterr().out


def test_cli_refresh_writes_and_refuses_second_lane(fx, monkeypatch):
    fx.domain("live.com")
    monkeypatch.setattr(R, "live_fetch_factory", lambda: Sitemaps({"live.com": ["https://live.com/r"]}))
    with R.refresh_lock(str(fx.path)):
        assert main(["refresh", "--db", str(fx.path), "--hours", "1"]) == 3
    assert main(["refresh", "--db", str(fx.path), "--hours", "1", "--domain", "live.com"]) == 0
    assert fx.url_counts("live.com") == {"pending": 1}


# Safari / browser sites (G): eligible, status kept, pending queued for the normal path -----------------------

def test_safari_and_browser_sites_get_pending_without_status_change(fx):
    fx.domain("southernliving.com", "done", "safari").domain("tastesoflizzyt.com", "browser", "safari")
    fx.domain("cooking.nytimes.com").domain("seriouseats.com")
    R.migrate_done(fx.conn)
    sites = {d: [f"https://{d}/recipes/new-dish"] for d in
             ("southernliving.com", "tastesoflizzyt.com", "cooking.nytimes.com", "seriouseats.com")}
    out = refresh(fx, Sitemaps(sites))
    assert out["checked"] == 4 and out["queued"] == 4
    assert fx.status("southernliving.com") == ("crawling", "safari")
    assert fx.status("tastesoflizzyt.com") == ("browser", "safari")
    plain = {r[0] for r in fx.conn.execute(f"SELECT DISTINCT u.domain FROM urls u JOIN domains d "
                                          f"ON d.domain=u.domain WHERE u.status='pending' AND {PLAIN_PASS_SQL}")}
    assert plain == {"southernliving.com", "cooking.nytimes.com", "seriouseats.com"}


def test_scope_uses_recipe_prefixes_unless_they_drop_hyphenated_posts():
    assert R.scope(["https://s.com/recipes/a", "https://s.com/news/b"], ["/recipes/"]) == \
        (["https://s.com/recipes/a"], 1)
    posts = ["https://t.com/lemon-bars/", "https://t.com/recipes/x"]
    assert R.scope(posts, ["/category/", "/recipes/"]) == (posts, 0)
