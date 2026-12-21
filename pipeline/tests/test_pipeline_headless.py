"""Ship 1 part B: headless test, 3 of 5 sampled pages must pass is_recipe_html (PO 05-DEC). No network."""
import asyncio
import csv

import pytest

from crawl.fetch import FetchResult
from pipeline import headless
from pipeline import states as S
from pipeline.browser import CHALLENGE_PAGE, is_check_page
from pipeline.tests.conftest import NOT_RECIPE_HTML, RECIPE_HTML


def fake_render(n_recipe: int, *, closed_at: int | None = None, error_rest: str | None = None):
    """First `n_recipe` calls return a recipe page; the rest a shop page (or an error)."""
    calls = []

    async def render(url):
        i = len(calls)
        calls.append(url)
        if closed_at is not None and i >= closed_at:
            return FetchResult(url=url, tier="headless", outcome="error",
                               error="TargetClosedError: browser has been closed")
        if i < n_recipe:
            return FetchResult(url=url, tier="headless", outcome="ok", http_status=200,
                               final_url=url, html=RECIPE_HTML)
        if error_rest:
            return FetchResult(url=url, tier="headless", outcome="error", http_status=200, error=error_rest)
        return FetchResult(url=url, tier="headless", outcome="ok", http_status=200,
                           final_url=url, html=NOT_RECIPE_HTML)
    render.calls = calls
    return render


def run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize("n_recipe,verdict,status,tier", [
    (5, "pass", S.CRAWLING, S.TIER_HEADLESS),
    (3, "pass", S.CRAWLING, S.TIER_HEADLESS),
    (2, "fail", S.NEEDS_PO, "T1"),
    (0, "fail", S.NEEDS_PO, "T1"),
])
def test_three_of_five(fx, tmp_path, n_recipe, verdict, status, tier):
    fx.domain("a.com", S.NEEDS_HEADLESS).urls("a.com", 12)
    csv_path = tmp_path / "classify.csv"
    render = fake_render(n_recipe)
    assert run(headless.classify_site(fx.conn, "a.com", render, csv_path=csv_path)) == verdict
    assert len(render.calls) == 5
    assert fx.status("a.com") == (status, tier)
    assert fx.url_counts("a.com") == {"pending": 12}       # the test writes no urls row
    row = list(csv.DictReader(csv_path.open()))[0]
    assert row["recipe_pages"] == str(n_recipe) and row["verdict"] == verdict and row["status_after"] == status
    kind = S.EV_HEADLESS_PASS if verdict == "pass" else S.EV_HEADLESS_FAIL
    assert fx.events(kind) == ["a.com"]


def test_check_pages_count_as_failures(fx):
    fx.domain("cf.com", S.NEEDS_HEADLESS).urls("cf.com", 5)
    render = fake_render(2, error_rest=f"{CHALLENGE_PAGE}: Just a moment...")
    assert run(headless.classify_site(fx.conn, "cf.com", render, csv_path=None)) == "fail"
    assert fx.status("cf.com")[0] == S.NEEDS_PO


def test_small_site_needs_every_sampled_page(fx):
    fx.domain("two.com", S.NEEDS_HEADLESS).urls("two.com", 2)
    fx.domain("two-bad.com", S.NEEDS_HEADLESS).urls("two-bad.com", 2)
    assert run(headless.classify_site(fx.conn, "two.com", fake_render(2), csv_path=None)) == "pass"
    assert run(headless.classify_site(fx.conn, "two-bad.com", fake_render(1), csv_path=None)) == "fail"


def test_no_pending_not_tested(fx):
    fx.domain("empty.com", S.NEEDS_HEADLESS).urls("empty.com", 3, status="fetched")
    render = fake_render(5)
    assert run(headless.classify_site(fx.conn, "empty.com", render, csv_path=None)) is None
    assert render.calls == [] and fx.status("empty.com")[0] == S.NEEDS_HEADLESS


def test_browser_closed_leaves_site(fx):
    fx.domain("a.com", S.NEEDS_HEADLESS).urls("a.com", 5)
    assert run(headless.classify_site(fx.conn, "a.com", fake_render(5, closed_at=2), csv_path=None)) is None
    assert fx.status("a.com")[0] == S.NEEDS_HEADLESS
    assert fx.events(S.EV_HEADLESS_PASS) == [] and fx.events(S.EV_HEADLESS_FAIL) == []


def test_only_needs_headless_sites_are_moved(fx):
    """A site the PO or another step moved in the meantime is not overwritten."""
    fx.domain("a.com", "paused").urls("a.com", 5)
    run(headless.classify_site(fx.conn, "a.com", fake_render(5), csv_path=None))
    assert fx.status("a.com") == ("paused", "T1")


def test_classify_waiting_takes_only_needs_headless(fx):
    fx.domain("h1.com", S.NEEDS_HEADLESS).urls("h1.com", 5)
    fx.domain("h2.com", S.NEEDS_HEADLESS).urls("h2.com", 5)
    fx.domain("plain.com", "crawling").urls("plain.com", 5)
    fx.domain("paused.com", "paused").urls("paused.com", 5)
    out = run(headless.classify_waiting(fx.conn, fake_render(100), log=lambda *_: None, csv_path=None))
    assert out == {"pass": 2, "fail": 0, "undecided": 0}
    assert fx.status("plain.com") == ("crawling", "T1")
    assert fx.status("paused.com") == ("paused", "T1")


def test_check_page_title_rule():
    assert is_check_page("Just a moment...", "<html><body>wait</body></html>", "https://x.com/")
    assert not is_check_page("Pasta", "<html></html>", "https://x.com/")
    # a recipe whose title holds a check word stays a recipe
    assert not is_check_page("Humane bacon, verified", RECIPE_HTML, "https://x.com/r")
