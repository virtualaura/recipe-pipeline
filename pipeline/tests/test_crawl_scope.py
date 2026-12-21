"""PO 11-DEC crawl scope: cooking.nytimes.com only, Hindustan Times recipe path, faxo.com blocked."""
from pipeline.crawl_scope import allowed_url, blocked_domain


def test_nytimes_news_host_is_blocked_and_cooking_host_is_allowed():
    assert blocked_domain("nytimes.com")
    assert blocked_domain("www.nytimes.com")
    assert not allowed_url("nytimes.com", "https://www.nytimes.com/2026/12/11/dining/a.html")
    assert not allowed_url("nytimes.com", "https://cooking.nytimes.com/recipes/1-soup")
    assert not allowed_url("cooking.nytimes.com", "https://www.nytimes.com/section/food")
    assert allowed_url("cooking.nytimes.com", "https://cooking.nytimes.com/recipes/1-soup")
    assert allowed_url("cooking.nytimes.com", "http://cooking.nytimes.com/recipes/6626-caliente-lemonade")


def test_hindustantimes_keeps_only_lifestyle_recipe_path():
    assert allowed_url(
        "hindustantimes.com",
        "https://www.hindustantimes.com/lifestyle/recipe/aloo-gobi-101693646647527.html",
    )
    assert not allowed_url("hindustantimes.com", "https://www.hindustantimes.com/lifestyle/health/a.html")
    assert not allowed_url("hindustantimes.com", "https://www.hindustantimes.com/india-news/a.html")
    assert not allowed_url("hindustantimes.com", "https://www.hindustantimes.com/lifestyle/recipe-roundup/a.html")


def test_faxo_is_blocked():
    assert blocked_domain("faxo.com")
    assert not allowed_url("faxo.com", "https://faxo.com/recipes/1/soup")
    assert not allowed_url("other.com", "https://www.faxo.com/post")


def test_ordinary_recipe_url_stays_allowed():
    assert allowed_url("example.com", "https://example.com/recipes/soup")


def test_domain_rules_skip_news_and_keep_recipe_paths():
    import re
    from crawl.canonicalize import skip
    from common.config import load as load_config

    rules = {d: [re.compile(p) for p in pats] for d, pats in load_config()["domain_rules"].items()}
    assert skip("https://www.nytimes.com/2026/12/11/dining/a.html", rules["nytimes.com"])
    assert skip("https://cooking.nytimes.com/recipes/1-soup", rules["nytimes.com"]) is None
    assert skip("https://www.hindustantimes.com/india-news/a.html", rules["hindustantimes.com"])
    assert skip("https://www.hindustantimes.com/lifestyle/recipe/aloo.html", rules["hindustantimes.com"]) is None
