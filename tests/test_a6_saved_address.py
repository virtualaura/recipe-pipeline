"""A saved page is stored under the address that answered, not the address that redirected."""
import gzip
from pathlib import Path

from common import db
from crawl.a6_fetch import FetchWorker, saved_address
from crawl.canonicalize import url_hash, canonicalize
from crawl.fetch import FetchResult


def test_www_and_slash_are_the_same_page():
    asked = "https://www.epicurious.com/recipes/food/views/pie"
    assert saved_address(asked, "https://epicurious.com/recipes/food/views/pie/") == asked
    assert saved_address(asked, None) == asked


def test_a_different_landing_address_is_kept():
    asked = "https://www.epicurious.com/old"
    landed = "https://www.epicurious.com/recipes/food/views/pie"
    assert saved_address(asked, landed) == landed


def test_redirected_page_is_saved_under_the_landed_address(tmp_path: Path):
    conn = db.init_crawl(tmp_path / "crawl.db")
    asked = "https://www.epicurious.com/old"
    landed = "https://www.epicurious.com/recipes/food/views/pie"
    canonical = canonicalize(landed)
    conn.execute(
        "INSERT INTO urls (url_hash, domain, url, canonical_url, discovered_via, status)"
        " VALUES (?,?,?,?,?,?)",
        (url_hash(canonicalize(asked)), "epicurious.com", asked, canonicalize(asked),
         "sitemap", "pending"),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM urls").fetchone()
    worker = FetchWorker.__new__(FetchWorker)
    worker.conn = conn
    worker.staging = tmp_path / "staging"
    result = FetchResult(url=asked, tier="T1", outcome="ok", final_url=landed,
                         http_status=200, html="<html>pie</html>")
    worker._save_under_landed(row, landed, result, "abc", "2026-10-23T00:00:00+00:00")
    conn.commit()

    old = conn.execute("SELECT status, content_sha256, last_error FROM urls WHERE url=?",
                       (asked,)).fetchone()
    assert old["status"] == "skipped"
    assert old["content_sha256"] is None
    assert old["last_error"] == "redirected"

    new = conn.execute(
        "SELECT domain, status, content_sha256 FROM urls WHERE url_hash=?",
        (url_hash(canonical),),
    ).fetchone()
    assert new["domain"] == "epicurious.com"
    assert new["status"] == "fetched"
    assert new["content_sha256"] == "abc"
    saved = worker.staging / "epicurious.com" / f"{url_hash(canonical)}.html.gz"
    assert gzip.decompress(saved.read_bytes()) == b"<html>pie</html>"
    assert not (worker.staging / "epicurious.com" / f"{row['url_hash']}.html.gz").exists()
