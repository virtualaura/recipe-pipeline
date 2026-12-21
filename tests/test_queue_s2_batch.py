"""Unit tests for fetch.queue_s2_batch (I-5 S2 → crawl-new)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from common.db import init_crawl
from fetch import queue_s2_batch as q


PAGES_SCHEMA = """
CREATE TABLE pages (
  url TEXT PRIMARY KEY,
  domain TEXT NOT NULL,
  gcs_html TEXT,
  route TEXT,
  discovered_via TEXT,
  source TEXT,
  source_page TEXT,
  state TEXT,
  route_reason TEXT
);
"""


def _pages(tmp: Path) -> Path:
    p = tmp / "pages-new.db"
    conn = sqlite3.connect(p)
    conn.executescript(PAGES_SCHEMA)
    conn.executemany(
        "INSERT INTO pages (url, domain, gcs_html, route, discovered_via, source, source_page, state)"
        " VALUES (?,?,?,?,?,?,?,?)",
        [
            ("https://a.com/r1", "a.com", "", "RECIPE", "listing", "pages.db", "listing", "queued"),
            ("https://a.com/r2", "a.com", "", "RECIPE", "listing", "pages.db", "listing", "queued"),
            ("https://a.com/from-recipe", "a.com", "", "RECIPE", "recipe", "pages.db", "recipe", "queued"),
            ("https://a.com/listing-page", "a.com", "", "LISTING", "listing", "pages.db", "listing", "queued"),
            ("https://b.com/saved", "b.com", "raw/x.html.gz", "RECIPE", "listing", "pages.db", "listing", "queued"),
            ("https://b.com/closed", "b.com", "", "RECIPE", "listing", "pages.db", "listing", "closed"),
            ("https://cookbooks.com/x", "cookbooks.com", "", "RECIPE", "listing", "pages.db", "listing", "queued"),
            ("https://c.com/join-src", "c.com", "", "RECIPE", "listing", "verify.db", None, "queued"),
        ],
    )
    conn.commit()
    conn.close()
    return p


def test_select_s2_only_and_skips(tmp_path):
    pages_path = _pages(tmp_path)
    pages = sqlite3.connect(pages_path)
    rows, c = q.select_candidates(
        pages, limit=10, domain=None,
        already={"https://a.com/r2"},
        do_not_chase=set(),
    )
    urls = {r[0] for r in rows}
    assert "https://a.com/r1" in urls
    assert "https://a.com/r2" not in urls          # already in crawl-new
    assert "https://a.com/from-recipe" not in urls  # S3, not S2
    assert "https://a.com/listing-page" not in urls
    assert "https://b.com/saved" not in urls
    assert "https://cookbooks.com/x" not in urls
    assert "https://c.com/join-src" not in urls     # source != pages.db
    assert c["already_in_crawl_new"] >= 1
    assert c["skip_domain"] >= 1


def test_load_do_not_chase_reuses_set_until_join_changes(tmp_path, monkeypatch):
    join = tmp_path / "join.db"
    conn = sqlite3.connect(join)
    conn.execute("CREATE TABLE recipe (url TEXT, srp_url_status TEXT)")
    conn.execute(
        "INSERT INTO recipe VALUES (?, ?)",
        ("https://a.com/r1", "nxdomain"),
    )
    conn.commit()
    conn.close()

    calls = {"n": 0}
    real = q._read_do_not_chase

    def counting(path: Path) -> set[str]:
        calls["n"] += 1
        return real(path)

    monkeypatch.setattr(q, "_read_do_not_chase", counting)
    q._DO_NOT_CHASE_CACHE.clear()
    try:
        first, hit1 = q.load_do_not_chase_cached(join)
        second, hit2 = q.load_do_not_chase_cached(join)
        assert first == {"https://a.com/r1"}
        assert second is first
        assert hit1 is False and hit2 is True
        assert calls["n"] == 1
        assert q.load_do_not_chase(None) == set()

        conn = sqlite3.connect(join)
        conn.execute(
            "INSERT INTO recipe VALUES (?, ?)",
            ("https://b.com/r2", "fetch_error"),
        )
        conn.commit()
        conn.close()
        third, hit3 = q.load_do_not_chase_cached(join)
        assert hit3 is False
        assert calls["n"] == 2
        assert third == {"https://a.com/r1", "https://b.com/r2"}
    finally:
        q._DO_NOT_CHASE_CACHE.clear()


def test_do_not_chase_filter(tmp_path):
    pages_path = _pages(tmp_path)
    pages = sqlite3.connect(pages_path)
    rows, c = q.select_candidates(
        pages, limit=10, domain=None,
        already=set(),
        do_not_chase={"https://a.com/r1"},
    )
    assert "https://a.com/r1" not in {r[0] for r in rows}
    assert c["do_not_chase"] >= 1


def test_apply_inserts_pending_and_marks_pages(tmp_path):
    pages_path = _pages(tmp_path)
    crawl_path = tmp_path / "crawl-new.db"
    pages = sqlite3.connect(pages_path)
    rows, _ = q.select_candidates(
        pages, limit=2, domain="a.com", already=set(), do_not_chase=set(),
    )
    pages.close()
    assert len(rows) == 2

    crawl = init_crawl(str(crawl_path))
    pages_w = sqlite3.connect(pages_path)
    written = q.apply_batch(crawl, pages_w, rows)
    assert written["inserted"] == 2
    assert written["pages_marked_enqueued"] == 2

    pending = crawl.execute(
        "SELECT count(*) FROM urls WHERE status='pending' AND discovered_via='new:s2'"
    ).fetchone()[0]
    assert pending == 2
    crawling = crawl.execute(
        "SELECT status FROM domains WHERE domain='a.com'"
    ).fetchone()[0]
    assert crawling == "crawling"
    enq = pages_w.execute(
        "SELECT count(*) FROM pages WHERE state='enqueued'"
    ).fetchone()[0]
    assert enq == 2

    # idempotent second apply: same URLs ignored
    written2 = q.apply_batch(crawl, pages_w, rows)
    assert written2["inserted"] == 0
    assert crawl.execute("SELECT count(*) FROM urls").fetchone()[0] == 2
