"""Ship 1 part C: headless download of crawling+headless sites. No network: render is injected."""
import asyncio
import gzip

from crawl.fetch import FetchResult
from crawl.politeness import PolitenessScheduler
from pipeline import fetch as pf
from pipeline import states as S
from pipeline.browser import CHALLENGE_PAGE
from pipeline.tests.conftest import NOT_RECIPE_HTML, RECIPE_HTML


def fast_sched():
    return PolitenessScheduler(default_delay=0.0, max_delay=0.0, min_delay=0.0, speedup_after_ok=50)


def render_by_path(rules):
    """rules: list of (substring, kind) checked in order; kind in recipe | shop | check | gone."""
    calls = []

    async def render(url):
        calls.append(url)
        for sub, kind in rules:
            if sub in url:
                break
        else:
            kind = "recipe"
        if kind == "recipe":
            return FetchResult(url=url, tier="headless", outcome="ok", http_status=200, final_url=url, html=RECIPE_HTML)
        if kind == "shop":
            return FetchResult(url=url, tier="headless", outcome="ok", http_status=200, final_url=url, html=NOT_RECIPE_HTML)
        if kind == "check":
            return FetchResult(url=url, tier="headless", outcome="error", http_status=200, final_url=url,
                               error=f"{CHALLENGE_PAGE}: Just a moment...")
        if kind == "gone":
            return FetchResult(url=url, tier="headless", outcome="error", http_status=404, final_url=url)
        raise AssertionError(kind)
    render.calls = calls
    return render


def go(fx, tmp_path, render, **kw):
    return asyncio.run(pf.fetch_headless(fx.conn, render, staging=tmp_path / "staging", sched=fast_sched(),
                                         reject_log=tmp_path / "rejects.csv", log=lambda *_: None, **kw))


def test_downloads_headless_sites_only(fx, tmp_path):
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 6).urls("h.com", 2, prefix="shop")
    fx.domain("plain.com", "crawling", "T1").urls("plain.com", 3)
    fx.domain("wait.com", S.NEEDS_HEADLESS).urls("wait.com", 3)
    render = render_by_path([("/shop", "shop")])
    out = go(fx, tmp_path, render)
    assert out["sites"] == 1 and out["pages"] == 8
    assert all("h.com" in u for u in render.calls)
    assert fx.url_counts("h.com") == {"fetched": 6, "rejected": 2}
    assert fx.url_counts("plain.com") == {"pending": 3}
    assert fx.url_counts("wait.com") == {"pending": 3}
    staged = list((tmp_path / "staging" / "h.com").glob("*.html.gz"))
    assert len(staged) == 6 and b"recipe" in gzip.decompress(staged[0].read_bytes()).lower()
    tiers = {r[0] for r in fx.conn.execute("SELECT tier_used FROM urls WHERE domain='h.com' AND status='fetched'")}
    assert tiers == {"headless"}
    assert fx.status("h.com") == ("crawling", S.TIER_HEADLESS)


def test_check_pages_move_site_to_needs_po(fx, tmp_path):
    fx.domain("cf.com", "crawling", S.TIER_HEADLESS).urls("cf.com", 40)
    render = render_by_path([("cf.com", "check")])
    go(fx, tmp_path, render)
    assert fx.status("cf.com")[0] == S.NEEDS_PO
    assert fx.events(S.EV_HEADLESS_CHALLENGE) == ["cf.com"]
    # the window trips at 20 answers; the check pages cost one attempt each, nothing is rejected or failed
    counts = fx.url_counts("cf.com")
    assert counts == {"pending": 40}
    assert len(render.calls) == 20
    assert fx.conn.execute("SELECT COUNT(*) FROM urls WHERE domain='cf.com' AND attempts=1").fetchone()[0] == 20


def test_mixed_site_below_half_keeps_going(fx, tmp_path):
    fx.domain("m.com", "crawling", S.TIER_HEADLESS).urls("m.com", 30).urls("m.com", 10, prefix="chk")
    go(fx, tmp_path, render_by_path([("/chk", "check")]))
    assert fx.status("m.com")[0] == "crawling"
    assert fx.url_counts("m.com").get("fetched") == 30


def test_gone_pages_fail(fx, tmp_path):
    fx.domain("g.com", "crawling", S.TIER_HEADLESS).urls("g.com", 3)
    go(fx, tmp_path, render_by_path([("g.com", "gone")]))
    assert fx.url_counts("g.com") == {"failed": 3}


def test_stop_leaves_rows_pending(fx, tmp_path):
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 5)
    out = go(fx, tmp_path, render_by_path([]), should_stop=lambda: True)
    assert out["pages"] == 0 and fx.url_counts("h.com") == {"pending": 5}


def test_browser_closed_stops_and_leaves_rows(fx, tmp_path):
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 5)

    async def closed(url):
        return FetchResult(url=url, tier="headless", outcome="error",
                           error="TargetClosedError: browser has been closed")
    out = go(fx, tmp_path, closed)
    assert out["browser_closed"] is True
    assert fx.url_counts("h.com") == {"pending": 5}
    assert fx.conn.execute("SELECT MAX(attempts) FROM urls").fetchone()[0] == 0
