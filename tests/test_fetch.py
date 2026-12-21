"""B4 acceptance: T1 wrapper (mock transport + live), JS-shell detection on
fixtures, escalation path, T2 live render + screenshot (preflight)."""

import asyncio
import pathlib

import httpx
import pytest

from crawl.fetch import (
    BrowserPool,
    FetchResult,
    fetch_t1,
    fetch_with_escalation,
    looks_like_js_shell,
)

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
STATIC_RECIPE = (FIXTURES / "static_recipe.html").read_text()
JS_SHELL = (FIXTURES / "js_shell.html").read_text()
NOSCRIPT_THIN = (FIXTURES / "noscript_thin.html").read_text()


def mock_client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


# --- JS-shell detector -------------------------------------------------------

def test_static_recipe_is_not_a_shell():
    assert looks_like_js_shell(STATIC_RECIPE) is None


def test_empty_root_is_a_shell():
    assert looks_like_js_shell(JS_SHELL) == "empty_app_container:#root"


def test_noscript_thin_page_is_a_shell():
    assert looks_like_js_shell(NOSCRIPT_THIN) == "noscript_warning"


def test_trivially_empty_body_is_a_shell():
    assert looks_like_js_shell("<html><body></body></html>") == "thin_body"


# --- T1 wrapper (mock transport: status mapping, headers) --------------------

def test_t1_ok_and_html():
    async def run():
        def handler(request):
            assert "Chrome" in request.headers["user-agent"]
            return httpx.Response(200, text=STATIC_RECIPE)
        async with mock_client(handler) as client:
            return await fetch_t1("https://example.com/recipes/pie", client)
    r = asyncio.run(run())
    assert r.outcome == "ok" and r.tier == "T1" and r.http_status == 200
    assert "Classic Apple Pie" in r.html
    assert r.elapsed_ms is not None


@pytest.mark.parametrize("status,outcome", [
    (200, "ok"), (301, "ok"), (404, "error"), (403, "error"),
    (429, "throttled"), (503, "throttled"), (500, "error"),
])
def test_t1_outcome_mapping(status, outcome):
    async def run():
        def handler(request):
            return httpx.Response(status, text="x")
        async with mock_client(handler) as client:
            return await fetch_t1("https://example.com/", client)
    assert asyncio.run(run()).outcome == outcome


def test_t1_network_error_is_error_not_raise():
    async def run():
        def handler(request):
            raise httpx.ConnectError("refused")
        async with mock_client(handler) as client:
            return await fetch_t1("https://example.com/", client)
    r = asyncio.run(run())
    assert r.outcome == "error" and "ConnectError" in r.error


# --- escalation --------------------------------------------------------------

def test_shell_escalates_to_t2_and_records_reason():
    async def t1(url):
        return FetchResult(url=url, tier="T1", outcome="ok", http_status=200, html=JS_SHELL)
    async def t2(url):
        return FetchResult(url=url, tier="T2", outcome="ok", http_status=200,
                           html=STATIC_RECIPE, screenshot=b"\xff\xd8fake")
    r = asyncio.run(fetch_with_escalation("https://x.com/pie", t1, t2))
    assert r.tier == "T2"
    assert r.escalated_reason == "empty_app_container:#root"


def test_real_content_does_not_escalate():
    async def t1(url):
        return FetchResult(url=url, tier="T1", outcome="ok", http_status=200, html=STATIC_RECIPE)
    async def t2(url):  # pragma: no cover — must not be reached
        raise AssertionError("escalated on real content")
    r = asyncio.run(fetch_with_escalation("https://x.com/pie", t1, t2))
    assert r.tier == "T1" and r.escalated_reason is None


def test_t1_failure_returns_without_escalation():
    async def t1(url):
        return FetchResult(url=url, tier="T1", outcome="error", error="boom")
    async def t2(url):  # pragma: no cover
        raise AssertionError("escalated on error")
    r = asyncio.run(fetch_with_escalation("https://x.com/pie", t1, t2))
    assert r.outcome == "error" and r.tier == "T1"


# --- live (network): T1 fetch + T2 render preflight ---------------------------

def test_live_t1_fetch():
    r = asyncio.run(fetch_t1("https://example.com/"))
    assert r.outcome == "ok" and r.http_status == 200
    assert "<html" in r.html.lower()


def test_live_t2_render_and_screenshot():
    async def run():
        async with BrowserPool(size=1) as pool:
            return await pool.render("https://example.com/")
    r = asyncio.run(run())
    assert r.outcome == "ok" and r.tier == "T2" and r.http_status == 200
    assert "<html" in r.html.lower()
    assert r.screenshot[:2] == b"\xff\xd8"      # JPEG magic bytes
    assert len(r.screenshot) > 5_000


def test_t1_invalid_url_is_error_not_raise():
    r = asyncio.run(fetch_t1("/sitemap.xml"))
    assert r.outcome == "error" and r.error


def test_t1_non_httpx_exception_is_error_not_raise():
    class WeirdTransportError(Exception):
        pass
    async def run():
        def handler(request):
            raise WeirdTransportError("h2 state corruption")
        async with mock_client(handler) as client:
            return await fetch_t1("https://example.com/", client)
    r = asyncio.run(run())
    assert r.outcome == "error" and "WeirdTransportError" in r.error


def test_browserpool_caps_concurrent_renders():
    # § H.6 T2 bound: the semaphore caps concurrent Chromium contexts at pool
    # size regardless of how many renders are gathered. Fake browser — no Chromium.
    import asyncio
    from crawl.fetch import BrowserPool
    live = {"now": 0, "max": 0}

    class FakePage:
        url = "u"
        async def goto(self, *a, **k):
            return type("R", (), {"status": 200})()
        async def content(self):
            return "<html></html>"
        async def screenshot(self, *a, **k):
            return b"x"

    class FakeCtx:
        async def new_page(self):
            live["now"] += 1
            live["max"] = max(live["max"], live["now"])
            await asyncio.sleep(0.01)
            return FakePage()
        async def close(self):
            live["now"] -= 1

    class FakeBrowser:
        async def new_context(self, **k):
            return FakeCtx()

    pool = BrowserPool(size=2)
    pool._browser = FakeBrowser()

    async def _run():
        pool._sem = asyncio.Semaphore(pool.size)      # created inside the running loop
        await asyncio.gather(*(pool.render(f"u{i}") for i in range(6)))

    asyncio.run(_run())
    assert live["max"] <= 2          # never more than `size` renders at once


def test_browserpool_passes_storage_state():
    seen = {}

    class FakePage:
        url = "u"
        async def goto(self, *a, **k):
            return type("R", (), {"status": 200})()
        async def content(self):
            return "<html></html>"
        async def screenshot(self, *a, **k):
            return b"x"

    class FakeCtx:
        async def new_page(self):
            return FakePage()
        async def close(self):
            return None

    class FakeBrowser:
        async def new_context(self, **k):
            seen.update(k)
            return FakeCtx()

    pool = BrowserPool(size=1, storage_state="/tmp/wsj.storage_state.json")
    pool._browser = FakeBrowser()

    async def _run():
        pool._sem = asyncio.Semaphore(pool.size)
        await pool.render("https://wsj.com/recipes/a")

    asyncio.run(_run())
    assert seen["storage_state"] == "/tmp/wsj.storage_state.json"


def test_browserpool_storage_state_launches_installed_chrome():
    from crawl.fetch import BrowserPool
    pool = BrowserPool(size=1, storage_state="/tmp/wsj.storage_state.json")
    kw = pool._launch_kwargs()
    assert kw["channel"] == "chrome"
    assert kw["headless"] is True
    assert BrowserPool(size=1)._launch_kwargs() == {}




@pytest.mark.parametrize("header,expected", [
    ("120", 120.0),
    ("0", None),                 # nothing to wait for
    ("-5", None),                # nonsense
    ("", None),
    (None, None),
    ("not-a-number", None),      # malformed must not raise
    ("999999", None),            # a week out — ignored, max_delay governs instead
])
def test_parse_retry_after(header, expected):
    from crawl.fetch import parse_retry_after
    assert parse_retry_after(header) == expected


def test_parse_retry_after_http_date():
    """RFC 9110 allows an HTTP-date as well as delta-seconds; both are seen live."""
    import datetime as dt
    from email.utils import format_datetime
    from crawl.fetch import parse_retry_after
    when = dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=90)
    got = parse_retry_after(format_datetime(when))
    assert got is not None and 80 < got <= 90


def test_t1_timeout_is_granular_not_a_single_scalar():
    """Def-32: one scalar applied the same limit to connect, read, write and pool,
    so an unreachable host held a worker for the full 30 s read timeout — 1,936
    ConnectTimeout rows came from that. Connect must fail fast; read stays long."""
    from crawl.fetch import t1_timeout
    cfg = {"fetch": {"t1_timeout_s": 30, "t1_connect_timeout_s": 5,
                     "t1_write_timeout_s": 10, "t1_pool_timeout_s": 10}}
    t = t1_timeout(cfg)
    assert t.connect == 5
    assert t.read == 30
    assert t.write == 10
    assert t.pool == 10
    assert t.connect < t.read, "a dead host must fail before a slow page does"


def test_t1_timeout_defaults_when_keys_are_absent():
    """An older config without the granular keys must still work — connect falls
    back to 5 s rather than inheriting the read timeout."""
    from crawl.fetch import t1_timeout
    t = t1_timeout({"fetch": {"t1_timeout_s": 30}})
    assert t.connect == 5 and t.read == 30



def test_block_heavy_site_match():
    from crawl.fetch import _site
    assert _site("www.picky-palate.com") == _site("picky-palate.com") == "picky-palate.com"
    assert _site("ads.example.net") != _site("picky-palate.com")
