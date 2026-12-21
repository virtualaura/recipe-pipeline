"""B5.3 unit acceptance: CDX parsing/ranking, signal naming, verdict reasons."""

import re

from discovery.a4_qualify import (
    SIGNAL_WEIGHTS,
    recipe_score,
    recipe_signals,
    verdict_reason,
)
from discovery.cdx_sample import parse_cdx

PACKS = [re.compile(r"/recipes?/", re.I)]

CDX_LINES = "\n".join([
    '{"url": "https://x.com/recipes/slow-cooked-lamb-shanks", "status": "200", "mime-detected": "text/html"}',
    '{"url": "https://x.com/recipes/", "status": "200", "mime-detected": "text/html"}',
    '{"url": "https://x.com/recipes/apple-pie-classic", "status": "200", "mime": "text/html"}',
    '{"url": "https://x.com/img/pie.jpg", "status": "200", "mime-detected": "image/jpeg"}',
    '{"url": "https://x.com/recipes/dead-link-post", "status": "404", "mime-detected": "text/html"}',
    '{"url": "https://x.com/recipes/tag/pies", "status": "200", "mime-detected": "text/html"}',
    '{"url": "https://x.com/about-our-test-kitchen", "status": "200", "mime-detected": "text/html"}',
    '{"url": "https://x.com/recipes/apple-pie-classic?utm_source=feed", "status": "200", "mime-detected": "text/html"}',
    'not json at all',
])


def test_parse_cdx_filters_and_ranks():
    urls = parse_cdx(CDX_LINES, PACKS, k=8)
    # pack+leaf first; non-html, non-200, skip-rule (tag), dupes-after-canonicalization excluded
    assert urls[0] == "https://x.com/recipes/slow-cooked-lamb-shanks"
    assert "https://x.com/recipes/apple-pie-classic" in urls[:2]
    assert urls.count("https://x.com/recipes/apple-pie-classic") == 1   # utm dupe collapsed
    # category root /recipes/ is neither pack-matched (post-canonicalization)
    # nor leaf-like → correctly excluded; listing pages are the hop's job
    assert not any(u.rstrip("/").endswith("/recipes") for u in urls)
    assert not any("tag/" in u or ".jpg" in u or "dead-link" in u for u in urls)
    # leaf-like non-pack URL ranked last bucket but present
    assert "https://x.com/about-our-test-kitchen" in urls


def test_parse_cdx_k_cap():
    assert len(parse_cdx(CDX_LINES, PACKS, k=2)) == 2


def test_recipe_signals_names_match_weights(tmp_path):
    import pathlib
    html = (pathlib.Path("tests/fixtures/recipe_markup_no_jsonld.html")).read_text()
    signals = recipe_signals(html)
    assert "ingredient_markup" in signals and "recipe_plugin_css" in signals
    assert set(signals) <= set(SIGNAL_WEIGHTS)
    assert recipe_score(html) == sum(SIGNAL_WEIGHTS[s] for s in signals)


def test_verdict_reasons():
    assert "JSON-LD Recipe found on 3/5" in verdict_reason("yes", 3, [0]*5, 5, 5, None, 0)
    assert "recipe markup (score ≥2) on 2/5" in verdict_reason("yes", 0, [2, 3, 0, 0, 0], 5, 5, None, 0)
    assert "zero recipe signals on all 5" in verdict_reason("no", 0, [0]*5, 5, 5, None, 0)
    assert "access wall" in verdict_reason("blocked", 0, [], 0, 0, "challenge_page", 0)
    # B5.8: no-samples is 'blocked' (B2); none-fetchable is 'limited_data' (L1)
    assert "(CDX also empty)" in verdict_reason("blocked", 0, [], 0, 0, None, 0)
    assert "fetchable" in verdict_reason("limited_data", 0, [], 0, 4, None, 4)
    assert "weak signals only" in verdict_reason("ambiguous", 0, [1, 1, 1], 3, 5, None, 0)


def test_build_cdx_queries_prefix_targeted():
    from discovery.cdx_sample import build_cdx_queries
    qs = build_cdx_queries("canalcocina.es", ["/recetas/", "/receta/"])
    assert qs == ["canalcocina.es/recetas/*", "canalcocina.es/receta/*"]
    assert build_cdx_queries("x.com", None) == ["x.com/*"]
    assert build_cdx_queries("x.com", []) == ["x.com/*"]
    # cap at 3 prefixes
    assert len(build_cdx_queries("x.com", ["/a/", "/b/", "/c/", "/d/"])) == 3


def test_recipe_listing_signal():
    from discovery.a4_qualify import is_recipe_listing
    links = "".join(
        f'<a href="/recetas/plato-numero-{i}">r{i}</a>' for i in range(20)
    )
    html = f"<html><body><h1>Recetas</h1>{links}</body></html>"
    assert is_recipe_listing(html, "canalcocina.es", ["/recetas/"]) is True
    few = f"<html><body>{''.join(f'<a href=chr(34)/recetas/p{i}chr(34)>r</a>' for i in range(3))}</body></html>"
    assert is_recipe_listing(few, "canalcocina.es", ["/recetas/"]) is False
    assert is_recipe_listing(html, "canalcocina.es", []) is True    # B5.5: token-based, prefixes not required


def test_hardened_no_requires_on_prefix_pages():
    from discovery.a4_qualify import classify
    # zero signals on 5 pages, but only 0-1 were on a recipe prefix → limited_data (L5, B5.8)
    assert classify(0, [0]*5, 5, sampled=5, on_prefix_fetched=0) == "limited_data"
    assert classify(0, [0]*5, 5, sampled=5, on_prefix_fetched=1) == "limited_data"
    assert classify(0, [0]*5, 5, sampled=5, on_prefix_fetched=2) == "no"
    assert classify(0, [0]*5, 5, sampled=5, on_prefix_fetched=None) == "no"   # no prefix info: old rule
    # hardening never blocks a yes
    assert classify(1, [0]*5, 5, sampled=5, on_prefix_fetched=0) == "yes"


def test_verdict_reason_off_section():
    from discovery.a4_qualify import verdict_reason
    reason = verdict_reason("limited_data", 0, [0]*5, 5, 5, None, 8, on_prefix_fetched=1)
    assert "recipe section" in reason and "1 of 5" in reason
