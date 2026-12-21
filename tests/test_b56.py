"""B5.6 unit acceptance: CDATA sitemaps, 1990s-markup labels, anchor-text nav
evidence, weakness hop, CDX backoff + response cache."""

import asyncio

from crawl.fetch import FetchResult
from discovery.a4_qualify import (
    nav_recipe_text_links,
    needs_weakness_hop,
    parse_sitemap,
    recipe_signals,
    weakness_resample,
)
import discovery.cdx_sample as cdx


# --- fix a: CDATA in <loc> ----------------------------------------------------

def test_parse_sitemap_strips_cdata():
    xml = (
        "<urlset>"
        "<url><loc><![CDATA[https://canalcocina.es/receta/ceviche-de-corvina]]></loc></url>"
        "<url><loc>https://canalcocina.es/receta/helado-casero</loc></url>"
        "</urlset>"
    )
    kind, locs = parse_sitemap(xml)
    assert kind == "urlset"
    assert locs == [
        "https://canalcocina.es/receta/ceviche-de-corvina",
        "https://canalcocina.es/receta/helado-casero",
    ]


def test_parse_sitemap_cdata_with_inner_whitespace_and_index():
    xml = (
        "<sitemapindex><sitemap>"
        "<loc> <![CDATA[ https://x.com/sitemap-1.xml ]]> </loc>"
        "</sitemap></sitemapindex>"
    )
    kind, locs = parse_sitemap(xml)
    assert kind == "index"
    assert locs == ["https://x.com/sitemap-1.xml"]


# --- fix b: label scan covers 1990s table markup ------------------------------

def test_isolated_label_in_td_b_markup():
    # arab.it class: <td><b>Ingredienti:</b></td>
    page = (
        "<html><body><table><tr><td><b>Ingredienti:</b></td></tr>"
        "<tr><td>farina, acqua, ceci</td></tr></table>"
        "<p>" + "text " * 120 + "</p></body></html>"
    )
    assert "isolated_ingredients_label" in recipe_signals(page)


def test_isolated_label_in_li_th_font():
    for el in ("li", "th", "font", "b"):
        page = (
            f"<html><body><table><tr><{el}>Zutaten</{el}></tr></table>"
            "<p>" + "text " * 120 + "</p></body></html>"
        )
        assert "isolated_ingredients_label" in recipe_signals(page), el


def test_isolated_label_still_rejects_mid_sentence_in_td():
    page = (
        "<html><body><table><tr><td>The ingredienti are listed below</td></tr>"
        "</table></body></html>"
    )
    assert "isolated_ingredients_label" not in recipe_signals(page)


# --- fix d: anchor-TEXT nav evidence ------------------------------------------

def test_nav_recipe_text_links_tokenless_paths():
    html = (
        '<a href="/cook/">Recipes</a>'
        '<a href="/es/categoria">RECETAS</a>'
        '<a href="/about">About us</a>'
        '<a href="https://other.com/x">Ricette</a>'
        '<a href="/blog">Our recipes and stories</a>'
    )
    out = nav_recipe_text_links(html, "x.com")
    assert any("/cook" in u for u in out)          # "Recipes" text, tokenless path
    assert any("categoria" in u for u in out)      # uppercase menu text
    assert not any("about" in u or "blog" in u for u in out)   # not bare menu words
    assert not any("other.com" in u for u in out)  # offsite excluded


# --- fix c: listing-hop on weakness -------------------------------------------

def test_needs_weakness_hop_condition():
    assert needs_weakness_hop(0, [1, 1, 1, 1, 1]) is True    # bare-slug blog class
    assert needs_weakness_hop(0, [1, 1, 2, 1, 1]) is True    # one strong page ≠ yes
    assert needs_weakness_hop(0, [2, 2, 1, 0, 0]) is False   # already yes
    assert needs_weakness_hop(1, [0, 0, 0, 0, 0]) is False   # JSON-LD decides
    assert needs_weakness_hop(0, []) is False                # nothing fetched


def test_weakness_resample_prefers_post_slugs():
    hop = [
        "https://x.com/category/main-course",         # category tree — excluded
        "https://x.com/desserts",                     # not leaf-like
        "https://x.com/honey-garlic-chicken-thighs",  # many-hyphen post slug
        "https://x.com/recipe/dessert-recipes",       # token path, fewer hyphens
        "https://x.com/already-sampled-post-url",
    ]
    out = weakness_resample(hop, ["https://x.com/already-sampled-post-url"], 3)
    assert out[0] == "https://x.com/honey-garlic-chicken-thighs"
    assert "https://x.com/recipe/dessert-recipes" in out
    assert "https://x.com/category/main-course" not in out
    assert "https://x.com/already-sampled-post-url" not in out


def test_weakness_resample_respects_k():
    hop = [f"https://x.com/some-long-post-slug-{i}" for i in range(10)]
    assert len(weakness_resample(hop, [], 5)) == 5


# --- fix e: CDX backoff + response cache --------------------------------------

class _FakeSched:
    def try_acquire(self, host):
        return True

    def wait_time(self, host):
        return 0.0

    def record_response(self, host, outcome):
        pass


def test_cdx_fetch_backs_off_then_caches(monkeypatch):
    cdx._response_cache.clear()
    calls = {"n": 0}

    async def fake_fetch(url, client=None):
        calls["n"] += 1
        if calls["n"] < 3:
            return FetchResult(url=url, tier="T1", outcome="throttled", http_status=503)
        return FetchResult(url=url, tier="T1", outcome="ok", http_status=200, html="body")

    monkeypatch.setattr("crawl.fetch.fetch_t1", fake_fetch)
    sched = _FakeSched()
    url = "https://index.commoncrawl.org/CC-TEST-index?url=x.com%2F*&output=json"

    # throttled twice, third attempt succeeds after exponential backoff
    body = asyncio.run(cdx._cdx_fetch(url, None, sched, backoff_base_s=0.001))
    assert body == "body" and calls["n"] == 3

    # identical query answered from cache — no new fetches
    body = asyncio.run(cdx._cdx_fetch(url, None, sched, backoff_base_s=0.001))
    assert body == "body" and calls["n"] == 3
    cdx._response_cache.clear()


def test_cdx_fetch_gives_up_after_max_attempts(monkeypatch):
    cdx._response_cache.clear()
    calls = {"n": 0}

    async def fake_fetch(url, client=None):
        calls["n"] += 1
        return FetchResult(url=url, tier="T1", outcome="throttled", http_status=503)

    monkeypatch.setattr("crawl.fetch.fetch_t1", fake_fetch)
    body = asyncio.run(cdx._cdx_fetch(
        "https://index.commoncrawl.org/CC-TEST2-index?url=y.com%2F*",
        None, _FakeSched(), attempts=3, backoff_base_s=0.001,
    ))
    assert body is None and calls["n"] == 3
