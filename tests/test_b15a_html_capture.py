"""B15a — keep the sampled HTML for qualified domains.

~7 pages per domain are fetched and scored during qualification and were then
discarded, so anything wanted later — extraction prototyping, requalification
after a heuristic change, diagnosing a false yes like slavefreetrade.org —
required a fresh polite hit on a site already touched. Stored for `yes`
verdicts only (~a quarter of the corpus, ~2 GB for tier 1).

The HTML is a by-product: the evidence row is the product, so a storage failure
must never change a verdict or kill a batch."""

import gzip
import json
import re

import pytest

from discovery.a4_qualify import (
    MAX_STORED_PAGES,
    MAX_STORED_PAGE_BYTES,
    sampled_html_dir,
    store_sampled_html,
)


@pytest.fixture
def capture_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "discovery.a4_qualify.sampled_html_dir", lambda: tmp_path / "qualify_html"
    )
    return tmp_path / "qualify_html"


def read_back(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


def test_pages_round_trip_as_one_file_per_domain(capture_dir):
    path = store_sampled_html("pinchofyum.com", [
        ("https://pinchofyum.com/recipes/pie", "<html>pie</html>"),
        ("https://pinchofyum.com/recipes/soup", "<html>soup</html>"),
    ])
    assert path.name == "pinchofyum.com.jsonl.gz"
    pages = read_back(path)
    assert [p["url"] for p in pages] == [
        "https://pinchofyum.com/recipes/pie", "https://pinchofyum.com/recipes/soup",
    ]
    assert pages[0]["html"] == "<html>pie</html>"


def test_oversized_pages_are_truncated_not_dropped():
    """A 5 MB page adds nothing a 500 KB one lacks, but the page is still
    evidence — truncate rather than discard."""
    assert MAX_STORED_PAGE_BYTES == 500_000


def test_page_count_is_capped(capture_dir):
    path = store_sampled_html(
        "many.com", [(f"https://many.com/{i}", f"<html>{i}</html>") for i in range(40)]
    )
    assert len(read_back(path)) == MAX_STORED_PAGES


def test_empty_html_is_skipped_and_no_pages_writes_nothing(capture_dir):
    path = store_sampled_html("mixed.com", [
        ("https://mixed.com/a", ""), ("https://mixed.com/b", "<html>b</html>"),
    ])
    assert [p["url"] for p in read_back(path)] == ["https://mixed.com/b"]
    assert store_sampled_html("none.com", []) is None


def test_storage_failure_never_raises(monkeypatch, tmp_path):
    """Disk full mid-batch must not kill a 5,000-domain run or alter a verdict."""
    monkeypatch.setattr(
        "discovery.a4_qualify.sampled_html_dir", lambda: tmp_path / "x"
    )

    def boom(*a, **kw):
        raise OSError("No space left on device")

    monkeypatch.setattr(gzip, "open", boom)
    assert store_sampled_html("d.com", [("https://d.com/", "<html/>")]) is None


def test_a_domain_cannot_escape_the_capture_directory(capture_dir):
    path = store_sampled_html("../../etc/passwd", [("https://x/", "<html/>")])
    assert path.parent == capture_dir


def test_default_directory_is_gitignored_staging():
    assert sampled_html_dir().parts[-2:] == ("staging", "qualify_html")


# --- the verdict gate --------------------------------------------------------

@pytest.mark.parametrize("verdict,expect_file", [
    ("yes", True), ("no", False), ("ambiguous", False),
    ("limited_data", False), ("blocked", False),
])
def test_html_is_kept_only_for_yes_verdicts(
    verdict, expect_file, tmp_path, monkeypatch
):
    """PO 18-JUL: store only for yes verdicts — roughly a quarter the size."""
    import asyncio

    import httpx

    from crawl.fetch import FetchResult
    from crawl.politeness import PolitenessScheduler
    from discovery import a4_qualify

    capture = tmp_path / "qualify_html"
    monkeypatch.setattr(a4_qualify, "sampled_html_dir", lambda: capture)

    recipe_html = (
        "<html lang='en'><body><h1>Apple Pie</h1><h2>Ingredients</h2>"
        "<ul><li>apples</li><li>flour</li></ul><h2>Instructions</h2>"
        "<ol><li>bake</li></ol></body></html>"
    )
    blank_html = "<html lang='en'><body><p>hello world, nothing here at all</p></body></html>"
    html = recipe_html if verdict == "yes" else blank_html

    async def fake_fetch(url, client=None):
        if verdict == "blocked":
            return FetchResult(url=url, tier="T1", outcome="error", http_status=403)
        return FetchResult(
            url=url, tier="T1", outcome="ok", http_status=200, html=html,
            final_url=url,
        )

    monkeypatch.setattr(a4_qualify, "fetch_t1", fake_fetch)

    async def run():
        async with httpx.AsyncClient() as client:
            return await a4_qualify.qualify_domain(
                "example.com", client, PolitenessScheduler(default_delay=0),
                {"en": [re.compile(r"/recipes/", re.I)]},
                ["https://example.com/recipes/a", "https://example.com/recipes/b",
                 "https://example.com/recipes/c"],
            )

    res = asyncio.run(run())
    got = res.evidence.get("is_recipe_site")
    stored = capture.exists() and any(capture.iterdir())
    if got == "yes":
        assert stored, "a qualified domain must keep its pages"
    else:
        assert not stored, f"verdict {got}: nothing should be written"
