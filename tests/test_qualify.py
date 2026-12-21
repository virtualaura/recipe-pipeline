"""B5 unit acceptance: every pure signal function on fixtures. CAL1 (live) is
run via the CLI, not pytest — results reviewed by the PO."""

import pathlib
import re

from discovery.a4_qualify import (
    access_blocked,
    classify,
    derive_prefixes,
    detect_bot_protection,
    detect_paywall,
    expand_samples_via_listing,
    find_jsonld_recipe,
    is_leaf_like,
    looks_like_listing,
    parse_sitemap,
    pick_sample_urls,
    recipe_score,
    robots_analysis,
)

FIXTURES = pathlib.Path(__file__).parent / "fixtures"
STATIC_RECIPE = (FIXTURES / "static_recipe.html").read_text()
MARKUP_RECIPE = (FIXTURES / "recipe_markup_no_jsonld.html").read_text()
SHOP = (FIXTURES / "shop.html").read_text()
JS_SHELL = (FIXTURES / "js_shell.html").read_text()
SITEMAP_INDEX = (FIXTURES / "sitemap_index.xml").read_text()
SITEMAP_URLSET = (FIXTURES / "sitemap_urlset.xml").read_text()
ROBOTS = (FIXTURES / "robots_sample.txt").read_text()

PACKS = {
    "en": [re.compile(r"/recipes?/", re.I)],
    "de": [re.compile(r"/rezepte?/", re.I)],
}


# --- JSON-LD ------------------------------------------------------------------

def test_jsonld_found_in_recipe_page():
    assert find_jsonld_recipe(STATIC_RECIPE) is True


def test_jsonld_absent_in_markup_only_page():
    assert find_jsonld_recipe(MARKUP_RECIPE) is False


def test_jsonld_absent_in_shop():
    assert find_jsonld_recipe(SHOP) is False


def test_jsonld_found_in_graph_wrapper():
    html = (
        '<html><body><script type="application/ld+json">'
        '{"@context":"https://schema.org","@graph":[{"@type":"WebSite"},'
        '{"@type":["Recipe","Article"],"name":"Pie"}]}'
        "</script></body></html>"
    )
    assert find_jsonld_recipe(html) is True


def test_jsonld_survives_broken_json():
    html = '<script type="application/ld+json">{not json]</script>'
    assert find_jsonld_recipe(html) is False


# --- markup score ---------------------------------------------------------------

def test_recipe_score_high_on_markup_recipe():
    assert recipe_score(MARKUP_RECIPE) >= 2   # ingredient classes + DE headings + wprm-


def test_recipe_score_zero_on_shop():
    assert recipe_score(SHOP) == 0


def test_recipe_score_zero_on_js_shell():
    assert recipe_score(JS_SHELL) == 0


def test_isolated_ingredients_heading_is_plus_two():
    """PO: standalone 'Ingredients' (capital I) in h*/p/… → +2; clears strong bar alone."""
    html = "<html><body><h2>Ingredients</h2><p>1 cup flour</p></body></html>"
    assert recipe_score(html) >= 2
    html_colon = "<html><body><h3>Ingredients:</h3></body></html>"
    assert recipe_score(html_colon) >= 2


def test_ingredients_in_sentence_does_not_trigger_plus_two():
    html = (
        "<html><body><p>Ingredients we source ethically are listed below.</p>"
        "</body></html>"
    )
    assert recipe_score(html) == 0
    html_lower = "<html><body><h2>ingredients</h2></body></html>"
    assert recipe_score(html_lower) == 0  # capital I required


# --- paywall / bot protection ----------------------------------------------------

def test_paywall_markers():
    assert detect_paywall('<div class="paywall">Subscribe to continue</div>') is True
    assert detect_paywall('<script>{"isAccessibleForFree": false}</script>') is True
    assert detect_paywall(STATIC_RECIPE) is False


def test_bot_protection():
    assert detect_bot_protection(403, None) == "403_wall"
    assert detect_bot_protection(503, "<html>rate limit</html>") == "rate_limited"
    assert detect_bot_protection(200, "<title>Just a moment...</title>") == "challenge_page"
    assert detect_bot_protection(200, STATIC_RECIPE) is None


def test_bot_markers_ignored_in_large_normal_html():
    """CAL1: incidental 'captcha' in page source must not flag challenge_page."""
    html = (
        "<html><head><title>Recipe Blog</title></head><body>"
        + ("<p>normal content paragraph.</p>\n" * 80)
        + '<a href="/privacy">captcha policy footnote</a>'
        + "</body></html>"
    )
    assert detect_bot_protection(200, html) is None


def test_bot_markers_in_tiny_body_still_flag():
    html = (
        "<html><head><title>Hold on</title></head>"
        "<body><p>Are you a robot?</p></body></html>"
    )
    assert detect_bot_protection(200, html) == "challenge_page"


# --- sitemap / robots -------------------------------------------------------------

def test_parse_sitemap_index():
    kind, locs = parse_sitemap(SITEMAP_INDEX)
    assert kind == "index" and len(locs) == 3
    assert locs[0] == "https://example.com/sitemap-recipes-1.xml"


def test_parse_sitemap_urlset():
    kind, locs = parse_sitemap(SITEMAP_URLSET)
    assert kind == "urlset" and len(locs) == 5


def test_robots_analysis_exclusion_delay_sitemaps():
    excluded, delay, sitemaps = robots_analysis(
        ROBOTS, "example.com", ["/rezepte/", "/recipes/"]
    )
    assert excluded == ["/rezepte/"]          # /recipes/ not disallowed
    assert delay == 5.0
    assert sitemaps == [
        "https://example.com/sitemap_index.xml",
        "https://example.com/news-sitemap.xml",
    ]


def test_robots_empty_text_excludes_nothing():
    excluded, delay, sitemaps = robots_analysis("", "example.com", ["/recipes/"])
    assert excluded == [] and delay is None and sitemaps == []


# --- prefix derivation --------------------------------------------------------------

def test_prefixes_from_language_packs():
    urls = [
        "https://example.com/recipes/apple-pie",
        "https://example.com/rezepte/apfelkuchen",
    ]
    assert derive_prefixes(urls, PACKS) == ["/recipes/", "/rezepte/"]


def test_prefix_clustering_without_language_token():
    urls = [f"https://example.com/cooking/dish-{i}" for i in range(5)] + [
        "https://example.com/about"
    ]
    assert "/cooking/" in derive_prefixes(urls, PACKS)


def test_no_cluster_below_majority():
    urls = [
        "https://example.com/a/x", "https://example.com/b/y",
        "https://example.com/c/z", "https://example.com/d/w",
    ]
    assert derive_prefixes(urls, PACKS) == []


def test_cluster_from_observed_only():
    """Homepage-majority segments must not invent junk prefixes (CAL1 /ee/)."""
    observed = [
        "https://example.com/recipes/apple-pie-with-crust",
        "https://example.com/recipes/banana-bread-loaf",
    ]
    homepage = [f"https://example.com/ee/page-{i}" for i in range(6)]
    prefixes = derive_prefixes(
        observed + homepage, PACKS, cluster_from=observed
    )
    assert "/recipes/" in prefixes
    assert "/ee/" not in prefixes


# --- sampling / classification --------------------------------------------------------

def test_is_leaf_like_and_listing():
    assert is_leaf_like("https://x.com/recipes/slow-cooked-lamb-shanks")
    assert is_leaf_like("https://x.com/recipes/apple-pie.html")
    assert looks_like_listing("https://x.com/recipes/dinner")
    assert not is_leaf_like("https://x.com/recipes/dinner")
    assert not looks_like_listing("https://x.com/recipes/garlic-butter-shrimp")


def test_pick_samples_evidence_order():
    samples = pick_sample_urls(
        prefixes=["/recipes/"],
        sitemap_locs=["https://x.com/recipes/stew", "https://x.com/about"],
        homepage_links=["https://x.com/recipes/pie", "https://x.com/slow-cooked-lamb-shanks"],
        observed=["https://x.com/recipes/curry"],
        k=3,
    )
    assert samples == [
        "https://x.com/recipes/curry",       # observed evidence first
        "https://x.com/recipes/stew",        # sitemap under prefix
        "https://x.com/recipes/pie",         # homepage under prefix
    ]


def test_pick_samples_prefers_leaves_over_listings():
    samples = pick_sample_urls(
        prefixes=["/recipes/"],
        sitemap_locs=[],
        homepage_links=[
            "https://x.com/recipes/dinner",
            "https://x.com/recipes/garlic-butter-shrimp-pasta",
        ],
        observed=[],
        k=2,
    )
    assert samples[0] == "https://x.com/recipes/garlic-butter-shrimp-pasta"
    assert "https://x.com/recipes/dinner" in samples


def test_pick_samples_falls_back_to_slugs():
    samples = pick_sample_urls(
        prefixes=[], sitemap_locs=[], observed=[],
        homepage_links=["https://x.com/cart", "https://x.com/slow-cooked-lamb-shanks"],
        k=5,
    )
    assert samples == ["https://x.com/slow-cooked-lamb-shanks"]


def test_pick_samples_falls_back_to_sitemap_leaves_without_prefix():
    """Zero-sample fix: leaf sitemap URLs usable when prefixes are empty."""
    samples = pick_sample_urls(
        prefixes=[],
        sitemap_locs=["https://x.com/post/best-ever-chocolate-cake"],
        homepage_links=["https://x.com/about"],
        observed=[],
        k=3,
    )
    assert samples == ["https://x.com/post/best-ever-chocolate-cake"]


def test_expand_samples_via_listing_fills_leaves():
    filled = expand_samples_via_listing(
        samples=["https://x.com/recipes/dinner"],
        listing_links=[
            "https://x.com/recipes/category",
            "https://x.com/recipes/lemon-garlic-chicken-thighs",
            "https://x.com/blog/unrelated-long-slug-here",
        ],
        prefixes=["/recipes/"],
        k=3,
    )
    assert "https://x.com/recipes/lemon-garlic-chicken-thighs" in filled
    assert "https://x.com/blog/unrelated-long-slug-here" not in filled


def test_classify_rules():
    assert classify(jsonld_hits=1, scores=[0, 0], fetched=3, sampled=3) == "yes"
    assert classify(jsonld_hits=0, scores=[2, 3, 0], fetched=3, sampled=3) == "yes"
    assert classify(jsonld_hits=0, scores=[0, 0, 0], fetched=3, sampled=3) == "no"
    assert classify(jsonld_hits=0, scores=[2], fetched=1, sampled=3) == "limited_data"  # L1 too few
    assert classify(jsonld_hits=0, scores=[], fetched=0, sampled=0) == "blocked"        # B2 nothing found
    assert classify(
        jsonld_hits=0, scores=[], fetched=0, access_blocked=True
    ) == "blocked"


def test_access_blocked_is_not_content_ambiguous():
    assert access_blocked("challenge_page", 200, fetched=0) is True
    assert access_blocked("403_wall", 403, fetched=0) is True
    assert access_blocked(None, 402, fetched=0) is True  # Serious Eats-style wall
    assert access_blocked("challenge_page", 200, fetched=3) is False  # got samples
    assert access_blocked(None, 200, fetched=0) is False  # empty for other reasons


def test_robots_relative_sitemap_is_absolutized():
    text = "User-agent: *\nSitemap: /sitemap.xml\n"
    _, _, sitemaps = robots_analysis(text, "example.com", [])
    assert sitemaps == ["https://example.com/sitemap.xml"]
