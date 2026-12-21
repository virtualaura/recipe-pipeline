"""B1 acceptance tests (SSOT § E.1): schema creation, idempotency, WAL concurrency."""

import json
import sqlite3
import threading

import pytest

from common import db


@pytest.fixture()
def discovery(tmp_path):
    conn = db.init_discovery(tmp_path / "discovery.db")
    yield conn
    conn.close()


@pytest.fixture()
def crawl(tmp_path):
    conn = db.init_crawl(tmp_path / "crawl.db")
    yield conn
    conn.close()


def table_names(conn):
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {r["name"] for r in rows}


def test_discovery_schema_creates_from_empty(discovery):
    assert {"candidates", "evidence", "cc_files_done", "cc_counts"} <= table_names(discovery)


def test_crawl_schema_creates_from_empty(crawl):
    assert {"domains", "urls", "events"} <= table_names(crawl)
    assert crawl.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_double_init_is_idempotent(tmp_path):
    path = tmp_path / "discovery.db"
    c1 = db.init_discovery(path)
    db.upsert_candidate(c1, "example.com", "cc")
    c1.commit()
    c1.close()
    c2 = db.init_discovery(path)  # re-init must not drop or duplicate anything
    count = c2.execute("SELECT count(*) FROM candidates").fetchone()[0]
    assert count == 1
    c2.close()


def test_upsert_candidate_merges_without_duplicates(discovery):
    db.upsert_candidate(discovery, "example.com", "cc")
    db.upsert_candidate(discovery, "example.com", "serp", "https://example.com/recipes/pie")
    db.upsert_candidate(discovery, "example.com", "serp", "https://example.com/recipes/pie")
    db.upsert_candidate(discovery, "example.com", "cc")
    row = discovery.execute("SELECT * FROM candidates").fetchone()
    assert discovery.execute("SELECT count(*) FROM candidates").fetchone()[0] == 1
    assert json.loads(row["discovered_via"]) == ["cc", "serp"]
    assert json.loads(row["observed_urls"]) == ["https://example.com/recipes/pie"]


def test_write_evidence_is_one_row_per_domain(discovery):
    db.upsert_candidate(discovery, "example.com", "cc")
    db.write_evidence(discovery, "example.com", dns_ok=1, is_recipe_site="yes")
    db.write_evidence(discovery, "example.com", dns_ok=1, is_recipe_site="no")
    rows = discovery.execute("SELECT * FROM evidence").fetchall()
    assert len(rows) == 1
    assert rows[0]["is_recipe_site"] == "no"
    assert rows[0]["qualified_at"] is not None


def test_cc_file_done_roundtrip(discovery):
    assert not db.cc_file_is_done(discovery, "CC-MAIN-2026-26", "part-001.parquet")
    db.mark_cc_file_done(discovery, "CC-MAIN-2026-26", "part-001.parquet")
    db.mark_cc_file_done(discovery, "CC-MAIN-2026-26", "part-001.parquet")  # idempotent
    assert db.cc_file_is_done(discovery, "CC-MAIN-2026-26", "part-001.parquet")


def test_insert_url_if_new(crawl):
    new = db.insert_url_if_new(crawl, "abc123", "example.com",
                               "https://example.com/recipes/pie?utm_source=x",
                               "https://example.com/recipes/pie", "sitemap")
    dup = db.insert_url_if_new(crawl, "abc123", "example.com",
                               "https://example.com/recipes/pie",
                               "https://example.com/recipes/pie", "sitemap")
    assert new is True and dup is False
    assert crawl.execute("SELECT count(*) FROM urls").fetchone()[0] == 1
    assert crawl.execute("SELECT status FROM urls").fetchone()[0] == "pending"


def test_set_domain_status_rejects_invalid(crawl):
    crawl.execute("INSERT INTO domains(domain) VALUES ('example.com')")
    db.set_domain_status(crawl, "example.com", "paused")
    assert crawl.execute("SELECT status FROM domains").fetchone()[0] == "paused"
    with pytest.raises(ValueError):
        db.set_domain_status(crawl, "example.com", "sleeping")


def test_concurrent_reader_and_writer(tmp_path):
    """WAL: a reader on its own connection reads while a writer commits."""
    path = tmp_path / "crawl.db"
    db.init_crawl(path).close()
    errors = []

    def writer():
        try:
            conn = db.connect(path)
            for i in range(200):
                db.insert_url_if_new(conn, f"h{i}", "example.com",
                                     f"https://example.com/r/{i}",
                                     f"https://example.com/r/{i}", "sitemap")
                conn.commit()
            conn.close()
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    def reader():
        try:
            conn = db.connect(path)
            for _ in range(200):
                conn.execute("SELECT count(*) FROM urls").fetchone()
            conn.close()
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=writer), threading.Thread(target=reader)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT count(*) FROM urls").fetchone()[0] == 200
    conn.close()
