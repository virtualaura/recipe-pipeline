"""H-28 (SSOT Part H, 20-OCT): a6 drain stalled 2 hours on a swallowed worker exception; a5 held the
crawl-DB write lock across sitemap fetches; the upload loop exited on "database is locked"."""
import asyncio
import sqlite3

from common import db
from crawl import a5_enumerate as a5
from crawl import a6_fetch as a6
from crawl.a7_upload import _tick
from crawl.canonicalize import url_hash
from crawl.fetch import FetchResult


def _crawl_db(tmp_path, domain="example.com", n=3):
    path = tmp_path / "c.db"
    conn = db.init_crawl(path)
    conn.execute("INSERT INTO domains(domain, status, fetch_tier) VALUES (?, 'crawling', 'T1')", (domain,))
    for i in range(n):
        u = f"https://{domain}/recipes/r{i}"
        db.insert_url_if_new(conn, url_hash(u), domain, u, u, "sitemap")
    conn.commit()
    conn.close()
    return str(path)


def _fast(monkeypatch):
    monkeypatch.setattr(a6, "REFILL_INTERVAL_S", 0.05)
    monkeypatch.setattr(a6, "WORKER_ERROR_SNOOZE_S", 0.0)


def _events(path, kind):
    with sqlite3.connect(path) as c:
        return c.execute("SELECT count(*) FROM events WHERE kind=?", (kind,)).fetchone()[0]


def test_worker_exception_is_logged_and_domain_retried(tmp_path, monkeypatch, capsys):
    path = _crawl_db(tmp_path)
    _fast(monkeypatch)
    calls = []

    async def flaky(self, domain, limit):
        calls.append(domain)
        if len(calls) == 1:
            raise sqlite3.OperationalError("database is locked")
        self.conn.execute("UPDATE urls SET status='fetched' WHERE domain=?", (domain,))
        self.conn.commit()
        self.last_response = __import__("time").monotonic()
        return 3

    monkeypatch.setattr(a6.FetchWorker, "run_domain_pass", flaky)
    stats = asyncio.run(asyncio.wait_for(a6.run_pass(path, 100, domains=["example.com"]), 30))
    assert stats.get("example.com") == 3
    assert len(calls) == 2
    assert "[worker] example.com: OperationalError: database is locked" in capsys.readouterr().out
    assert _events(path, "a6_worker_error") == 1


def test_domain_leaves_run_after_error_limit_and_run_ends(tmp_path, monkeypatch, capsys):
    path = _crawl_db(tmp_path)
    _fast(monkeypatch)
    calls = []

    async def broken(self, domain, limit):
        calls.append(domain)
        raise RuntimeError("boom")

    monkeypatch.setattr(a6.FetchWorker, "run_domain_pass", broken)
    asyncio.run(asyncio.wait_for(a6.run_pass(path, 100, domains=["example.com"]), 30))
    assert len(calls) == a6.WORKER_ERROR_LIMIT
    assert "left this run after" in capsys.readouterr().out
    assert _events(path, "a6_worker_error") == a6.WORKER_ERROR_LIMIT


def test_no_response_with_work_pending_ends_the_run(tmp_path, monkeypatch, capsys):
    path = _crawl_db(tmp_path)
    _fast(monkeypatch)
    monkeypatch.setattr(a6, "STALL_END_S", 1.0)

    async def silent(self, domain, limit):
        await asyncio.sleep(0.01)
        return 0

    monkeypatch.setattr(a6.FetchWorker, "run_domain_pass", silent)
    asyncio.run(asyncio.wait_for(a6.run_pass(path, 100, domains=["example.com"]), 30))
    assert "run ends (H-28)" in capsys.readouterr().out
    assert _events(path, "a6_stall_end") == 1


def test_enumerator_commits_before_each_fetch(tmp_path):
    conn = db.init_crawl(tmp_path / "c.db")
    conn.execute("INSERT INTO domains(domain) VALUES ('example.com')")
    conn.commit()
    e = a5.Enumerator("example.com", ["/recipes/"], 100, conn, {"example.com"})
    e.add_url("https://example.com/recipes/pie", "sitemap")
    assert conn.in_transaction
    seen = []

    async def fake_t1(url, client):
        seen.append(conn.in_transaction)
        return FetchResult(url=url, outcome="ok", http_status=200, html="", tier="T1")

    a5.fetch_t1, orig = fake_t1, a5.fetch_t1
    try:
        asyncio.run(e._polite(None, "https://example.com/sitemap.xml"))
    finally:
        a5.fetch_t1 = orig
    assert seen == [False]
    other = sqlite3.connect(tmp_path / "c.db", timeout=0)
    other.execute("BEGIN IMMEDIATE")          # the write lock is free during the fetch
    other.rollback()


def test_upload_tick_survives_a_locked_db(tmp_path):
    class Up:
        conn = db.init_crawl(tmp_path / "c.db")

        def drain(self):
            raise sqlite3.OperationalError("database is locked")

    s = _tick(Up())
    assert s["locked"] and s["uploaded"] == 0
