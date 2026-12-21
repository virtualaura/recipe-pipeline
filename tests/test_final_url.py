"""18-JUL: `final_url` capture — the landed URL after redirects, stored and not
interpreted. Motivating case: weber.com is an English-domain US company that
geolocation-redirects to /CH/de/home/, so language detection records the
crawler's location, not the site's language. Storing the redirect turns
"which domains language-redirect" into a query over the R4 corpus instead of a
heuristic written before the pattern has been measured (PO direction, 18-JUL)."""

import asyncio
import sqlite3
import tempfile

import httpx

from common.db import init_discovery, upsert_candidate, write_evidence
from crawl.fetch import fetch_t1


def mock_client(handler):
    return httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=True
    )


# --- fetch layer -------------------------------------------------------------

def test_t1_records_final_url_when_no_redirect():
    async def run():
        def handler(request):
            return httpx.Response(200, text="<html><body>ok</body></html>")
        async with mock_client(handler) as client:
            return await fetch_t1("https://example.com/", client)
    r = asyncio.run(run())
    assert r.final_url == "https://example.com/"


def test_t1_records_landed_url_after_geo_redirect():
    """The weber.com shape: root → locale path. final_url must show the landing
    place, while `url` keeps what was requested."""
    async def run():
        def handler(request):
            if request.url.path == "/":
                return httpx.Response(
                    302, headers={"Location": "https://www.weber.com/CH/de/home/"}
                )
            return httpx.Response(200, text="<html lang='de'><body>Grill</body></html>")
        async with mock_client(handler) as client:
            return await fetch_t1("https://www.weber.com/", client)
    r = asyncio.run(run())
    assert r.url == "https://www.weber.com/"            # requested, unchanged
    assert r.final_url == "https://www.weber.com/CH/de/home/"
    assert r.final_url != r.url                          # redirect is detectable


def test_t1_error_leaves_final_url_none():
    async def run():
        def handler(request):
            raise httpx.ConnectError("boom")
        async with mock_client(handler) as client:
            return await fetch_t1("https://example.com/", client)
    r = asyncio.run(run())
    assert r.outcome == "error" and r.final_url is None


# --- persistence -------------------------------------------------------------

def test_evidence_round_trips_final_url():
    with tempfile.TemporaryDirectory() as d:
        conn = init_discovery(f"{d}/discovery.db")
        upsert_candidate(conn, "weber.com", via="cc")
        write_evidence(
            conn, "weber.com", language="de",
            final_url="https://www.weber.com/CH/de/home/",
        )
        row = conn.execute(
            "SELECT language, final_url FROM evidence WHERE domain=?", ("weber.com",)
        ).fetchone()
        assert row["language"] == "de"
        assert row["final_url"] == "https://www.weber.com/CH/de/home/"


def test_migration_adds_final_url_to_a_pre_existing_db():
    """Existing discovery.db files predate the column; init must add it without
    touching the rows already there (same additive pattern as B5.7's language)."""
    with tempfile.TemporaryDirectory() as d:
        path = f"{d}/discovery.db"
        old = sqlite3.connect(path)
        old.executescript(
            "CREATE TABLE candidates (domain TEXT PRIMARY KEY, discovered_via TEXT,"
            " observed_urls TEXT, first_seen_at TEXT NOT NULL);"
            "CREATE TABLE evidence (domain TEXT PRIMARY KEY, language TEXT);"
            "INSERT INTO evidence VALUES ('chefkoch.de','en');"
        )
        old.commit()
        old.close()

        conn = init_discovery(path)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(evidence)")}
        assert "final_url" in cols
        row = conn.execute(
            "SELECT language, final_url FROM evidence WHERE domain=?", ("chefkoch.de",)
        ).fetchone()
        assert row["language"] == "en" and row["final_url"] is None
