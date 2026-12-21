"""B2 acceptance: golden-case table for canonicalize() and skip() (SSOT § D.3)."""

import re

import pytest

from crawl.canonicalize import canonicalize, skip, url_hash

# (input, expected canonical)
CANONICAL_CASES = [
    # host + scheme casing, default ports
    ("HTTPS://Example.COM/Recipes/Pie", "https://example.com/Recipes/Pie"),
    ("https://example.com:443/recipes/pie", "https://example.com/recipes/pie"),
    ("http://example.com:80/recipes/pie", "http://example.com/recipes/pie"),
    ("https://example.com:8443/r/pie", "https://example.com:8443/r/pie"),
    # path case preserved
    ("https://example.com/Rezepte/Apfelkuchen", "https://example.com/Rezepte/Apfelkuchen"),
    # fragments always dropped
    ("https://example.com/recipes/pie#comments", "https://example.com/recipes/pie"),
    ("https://example.com/recipes/pie#", "https://example.com/recipes/pie"),
    # Def-27: query is an allow-list — tracking, facet and CMS params all dropped
    ("https://example.com/recipes/pie?utm_source=x&utm_medium=y", "https://example.com/recipes/pie"),
    ("https://example.com/recipes/pie?fbclid=abc123", "https://example.com/recipes/pie"),
    ("https://example.com/recipes/pie?gclid=1&yclid=2&msclkid=3", "https://example.com/recipes/pie"),
    ("https://example.com/recipes/pie?mc_cid=a&mc_eid=b", "https://example.com/recipes/pie"),
    ("https://example.com/recipes/pie?ref=homepage", "https://example.com/recipes/pie"),
    ("https://example.com/recipes/pie?shareid=9&share_medium=fb", "https://example.com/recipes/pie"),
    ("https://example.com/recipes/pie?igshid=z&_ga=1.2", "https://example.com/recipes/pie"),
    # Def-27: parameters are an allow-list now, so facet/filter queries are dropped
    # rather than preserved — they address the same listing under many combinations.
    ("https://example.com/recipes?course=dinner&cuisine=thai", "https://example.com/recipes"),
    ("https://example.com/recipes?cuisine=thai&course=dinner", "https://example.com/recipes"),
    ("https://example.com/recipes/pie?utm_source=x&id=42", "https://example.com/recipes/pie"),
    # ...but old-style WordPress numeric permalinks address a real distinct page (PO 25-JUL)
    ("https://example.com/?p=123", "https://example.com/?p=123"),
    ("https://example.com/?page_id=77&utm_source=x", "https://example.com/?page_id=77"),
    ("https://example.com/?p=t4ijqa", "https://example.com/"),   # non-numeric = garbage
    # Def-26: an href is HTML, so &amp; must be undone before parsing
    ("https://example.com/?p=12&amp;utm_source=x", "https://example.com/?p=12"),
    ("https://example.com/recipes/pie?a=1&amp;amp;p=9", "https://example.com/recipes/pie?p=9"),
    # blank values are not on the allow-list either
    ("https://example.com/recipes?q=", "https://example.com/recipes"),
    # duplicate slashes collapse; trailing slash normalized; root kept as /
    ("https://example.com//recipes///pie", "https://example.com/recipes/pie"),
    ("https://example.com/recipes/pie/", "https://example.com/recipes/pie"),
    ("https://example.com/", "https://example.com/"),
    ("https://example.com", "https://example.com/"),
    # combined
    (
        "HTTPS://Example.com//recipes//pie/?utm_campaign=nl&id=42#step-3",
        "https://example.com/recipes/pie",
    ),
    # schemes not merged
    ("http://example.com/recipes/pie", "http://example.com/recipes/pie"),
    # Def-21/Def-27: UI display toggles are not page identity, so every variant of
    # importfood's widget URLs collapses to the one page row
    (
        "http://importfood.com/recipes/category/15?show_add_recipe_button=1&show_recipes=1",
        "http://importfood.com/recipes/category/15",
    ),
    (
        "http://importfood.com/recipes/category/15?show_recipes=1&id=7",
        "http://importfood.com/recipes/category/15",
    ),
]

# (input, expected skip reason) — inputs are already-canonical forms
SKIP_CASES = [
    ("https://example.com/tag/desserts", "tag_page"),
    ("https://example.com/recipes/tag/pies", "tag_page"),
    ("https://example.com/recipes/pie/print", "print_view"),
    ("https://example.com/print/recipes/pie", "print_view"),
    ("https://example.com/recipes/pie?print=1", "query_print"),
    ("https://example.com/recipes/pie?replytocom=8721", "query_replytocom"),
    ("https://example.com/feed", "feed"),
    ("https://example.com/recipes/feed", "feed"),
    ("https://example.com/wp-json/wp/v2/posts", "wp_json"),
    ("https://example.com/recipes/pie/amp", "amp_variant"),
    ("https://example.com/search/pie", "search_page"),
    ("https://example.com/author/jane", "author_page"),
    ("https://example.com/category/mains/page/11", "deep_pagination"),
    ("https://example.com/recipes/page/47", "deep_pagination"),
    # Def-20 class (b): content-type exclusion. A recipe video is not a recipe.
    ("https://example.com/home-and-family/videos/cristina-cooks", "media_video"),
    ("https://example.com/video/how-to-poach", "media_video"),
    ("https://example.com/watch/episode-4", "media_watch"),
    ("https://example.com/shows/episodes/12", "media_episode"),
    ("https://example.com/podcast/season-2", "media_podcast"),
    ("https://example.com/player/embed-42", "media_player"),
    ("https://example.com/webinars/knife-skills", "media_webinar"),
    ("https://example.com/photos/plated-dish", "media_gallery"),
    ("https://example.com/photo/plated-dish", "media_gallery"),
    ("https://example.com/gallery/summer", "media_gallery"),
    ("https://example.com/galleries/summer", "media_gallery"),
    ("https://example.com/slideshow/10-cakes", "media_gallery"),
    ("https://example.com/tv/great-bake-off", "media_tv"),
    # Binary / archive downloads (28-JUL — osuosl.org .iso stalled the crawl)
    ("https://ftp2.example.com/pub/os.iso", "binary_file"),
    ("https://example.com/files/cookbook.pdf", "binary_file"),
    ("https://example.com/dl/data.tar.gz", "binary_file"),
    ("https://example.com/a/b/package.zip", "binary_file"),
    ("https://example.com/a/b/archive.tar", "binary_file"),
    ("https://example.com/files/clip.mp4", "binary_file"),
    # Def-20 class (c): CMS internals (PO 25-JUL). importfood.com harvested
    # 130,952 /plugins/system/bfnetwork/recipes/ URLs — a Joomla plugin route
    # that echoed SERP params and injection payloads back as links.
    ("https://example.com/plugins/system/bfnetwork/recipes/recipe/48-drink", "cms_plugins"),
    ("https://example.com/system/cache/recipes/pie", "cms_system"),
    # Def-20 class (d) / Def-27: not-a-URL. Real payloads observed on importfood.com,
    # harvested from links the vulnerable host echoed back into its own pages.
    ("https://example.com/x')||DBMS_PIPE.RECEIVE_MESSAGE(CHR(98),5)/a", "junk_chars"),
    ("https://example.com/recipes/a|b", "junk_chars"),
    ("https://example.com/recipes/a`b", "junk_chars"),
    ("https://example.com/recipes/a[0]", "junk_chars"),
    ("https://example.com/recipes/a{b}", "junk_chars"),
    ("https://example.com/recipes/5*5", "junk_chars"),
    ("https://example.com/recipes/a;b", "junk_chars"),
    ("https://example.com/recipes/;,https://example.com/recipes", "junk_chars"),
    ("https://example.com/recipes/,https://example.com/x", "junk_embedded_url"),
    ("https://example.com/recipes/category/8-mains=1", "junk_eq_in_path"),
    ("https://example.com/x/print(md5(31337))", "junk_digit_brackets"),
    ("https://example.com/recipes/dish-(2)", "junk_digit_brackets"),
    # percent-encoded payloads are caught too (1,666 live paths carry these)
    ("https://example.com/x%27%29%7C%7CDBMS_PIPE.RECEIVE_MESSAGE/a", "junk_chars"),
    ("https://example.com/recipes/a%60b", "junk_chars"),
]

KEEP_CASES = [
    "https://example.com/recipes/pie",
    "https://example.com/recipes/best-tagine",          # 'tag' inside a word
    "https://example.com/recipes/blueprint-cake",       # 'print' inside a word
    "https://example.com/recipes/page/2",               # shallow pagination kept
    "https://example.com/category/mains/page/10",       # at the cap, kept
    "https://example.com/recipes/authorized-copy",      # 'author' inside a word
    "https://example.com/rampage/3",                    # 'page' inside a word
    "https://example.com/recipes/feedback-cake",        # 'feed' inside a word
    "https://example.com/recipes/pie?id=42",   # skip() is clean; canonicalize drops the param
    # Def-20 anchoring: localized recipe vocabulary must survive the media rules
    "https://bread.su/recipes/tvorog",                  # Russian cheese, not '/tv'
    "https://example.com/television-dinners",           # 'tv' inside a word
    "https://example.com/recipes/photography-tips",     # 'photo' inside a word
    "https://example.com/video-recipes/pie",            # 'video' inside a word
    "https://example.com/recipes/watching-pots",        # 'watch' inside a word
    "https://example.com/players-choice-pie",           # 'player' inside a word
    "https://example.com/recipes/episodes-guide",       # 'episodes' inside a word
    "https://example.com/gallery-of-cakes",             # 'gallery' inside a word
    "https://example.com/recipes/plugins-guide",         # 'plugins' inside a word
    "https://example.com/recipes/systems-of-flavor",     # 'system' inside a word
    # Def-27 must not touch real recipe slugs. Every one of these is a live URL from
    # the crawl set; a character-class rule that rejected them would lose recipes.
    "https://www.chelsea.co.nz/recipes/browse-recipes/caramel-s'mores-slice",
    "https://myhealthpartner.co.za/recipes/green-'n-gold-sosaties",
    "https://www.birdseye.ie/recipes/crispy-chicken-with-grilled-courgette,-pesto",
    "https://www.dfamilk.com/stories-inspiration/press/dfa-gets-$46m-for-amp-grants",
    "https://www.callebaut.com/en/recipes/fried lamb chops/1303",     # space: browser encodes it
    "http://www.thisvegetarian.com/recipe/1996-Krispy-kreme-donut-(doughnut)-recipe",
    "https://forkandsalt.com/recipes/hubei/doupi-(bean-skin)",
    "http://diabetesindia.com/recipes/tamil-nadu/t_vendhya_(Methi)_kozambhu.html",
    "http://diabetesindia.com/recipes/karnataka/kt_chitraana_(Lemon%20Rice).html",  # %20 digits ignored
]


@pytest.mark.parametrize("raw,expected", CANONICAL_CASES)
def test_canonicalize(raw, expected):
    assert canonicalize(raw) == expected


def test_canonicalize_is_idempotent():
    for raw, _ in CANONICAL_CASES:
        once = canonicalize(raw)
        assert canonicalize(once) == once


@pytest.mark.parametrize("raw", ["not-a-url", "/relative/path", "mailto:a@b.c"])
def test_canonicalize_rejects_non_absolute(raw):
    with pytest.raises(ValueError):
        canonicalize(raw)


@pytest.mark.parametrize("url,reason", SKIP_CASES)
def test_skip(url, reason):
    assert skip(url) == reason


@pytest.mark.parametrize("url", KEEP_CASES)
def test_keep(url):
    assert skip(url) is None


def test_skip_extra_domain_patterns():
    extra = [re.compile(r"/fwp_")]
    # NB: no "=" in the fixture — Def-27's junk_eq_in_path would fire first.
    assert skip("https://example.com/recipes/fwp_dinner-bowls", extra) == "domain_rule:/fwp_"
    assert skip("https://example.com/recipes/pie", extra) is None


def test_url_hash_stable_across_aliases():
    a = canonicalize("https://Example.com/recipes/pie/?utm_source=x#top")
    b = canonicalize("https://example.com//recipes//pie")
    assert a == b
    assert url_hash(a) == url_hash(b)
    assert re.fullmatch(r"[0-9a-f]{40}", url_hash(a))
