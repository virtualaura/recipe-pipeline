"""B5.7 unit acceptance: recipe-directory structural signal, language guard,
pagination exclusion, host-variant dedup, pack-only prefixes, review taxonomy."""

import re

from discovery.a4_qualify import (
    classify,
    dedup_host_variants,
    is_directory_leaf,
    is_pagination,
    language_covered,
    pack_prefixes,
    recipe_signals,
    verdict_reason,
    weakness_resample,
)


def wrap(label):
    return f"<html><body><article><h3>{label}</h3><p>" + "text " * 120 + "</p></article></body></html>"


# --- fix: Czech + CJK ingredient labels now score ------------------------------

def test_czech_ingredience_label_scores():
    # farmarsky-obchudek.cz uses "Ingredience", not the previously-listed "Suroviny"
    assert "isolated_ingredients_label" in recipe_signals(wrap("Ingredience"))
    assert "isolated_ingredients_label" in recipe_signals(wrap("Suroviny"))


def test_cjk_ingredient_labels_score():
    for label in ["材料", "食材", "用料"]:
        assert "isolated_ingredients_label" in recipe_signals(wrap(label)), label


# --- fix A: recipe-directory leaf signal + structural yes ----------------------

def test_is_directory_leaf():
    vocab = ["/recepty/", "/recipe/"]
    assert is_directory_leaf("https://x.cz/recepty/kure-na-mlece", vocab) is True
    assert is_directory_leaf("https://x.com/recipe/1127.html", vocab) is True
    # index/category root under the prefix is not a leaf
    assert is_directory_leaf("https://x.cz/recepty", vocab) is False
    # leaf but not under a confirmed recipe directory
    assert is_directory_leaf("https://x.com/blog/some-long-post-title", vocab) is False
    # pagination page under the prefix does not count
    assert is_directory_leaf("https://x.net/recipe/pagina12.htm", ["/recipe/"]) is False
    # no confirmed directory at all
    assert is_directory_leaf("https://x.com/recipe/1127.html", []) is False


def test_structural_yes_without_content_signals():
    # farmarsky/akazake class: no JSON-LD, no markup, but 3 distinct recipe leaves
    assert classify(0, [1, 1, 1], 3, sampled=3, on_prefix_fetched=3, non_shell_fetched=3,
                    directory_leaf_pages=3) == "yes"
    # two leaves is not enough on structure alone → limited_data (too few pages)
    assert classify(0, [1, 1], 2, sampled=2, directory_leaf_pages=2) == "limited_data"
    # structural yes overrides what would otherwise be a 'no'
    assert classify(0, [0, 0, 0], 3, sampled=3, on_prefix_fetched=3, non_shell_fetched=3,
                    directory_leaf_pages=3) == "yes"


def test_structural_yes_reason():
    reason = verdict_reason("yes", 0, [1, 1, 1], 3, 3, None, 0, directory_leaf_pages=3)
    assert "3 distinct leaf pages" in reason and "structural" in reason


# --- fix B: language guard -----------------------------------------------------

def test_language_covered_set():
    assert language_covered("ja") is True     # added in B5.7
    assert language_covered("cs") is True
    assert language_covered("th") is False    # Thai not covered → guard applies
    assert language_covered(None) is False


def test_language_guard_withholds_no_on_uncovered_language():
    # zero signals, on-prefix, non-shell — but language not covered → limited_data not no
    assert classify(0, [0]*5, 5, sampled=5, on_prefix_fetched=5, non_shell_fetched=5,
                    language_covered_=False) == "limited_data"
    # same but covered language → no
    assert classify(0, [0]*5, 5, sampled=5, on_prefix_fetched=5, non_shell_fetched=5,
                    language_covered_=True) == "no"


def test_language_barrier_reason():
    reason = verdict_reason("limited_data", 0, [0]*5, 5, 5, None, 0, on_prefix_fetched=5,
                            non_shell_fetched=5, language_covered_=False,
                            primary_language="th")
    assert "outside the" in reason and "cannot read" in reason and "th" in reason


# --- fix C: pagination detection + host-variant dedup --------------------------

def test_is_pagination():
    assert is_pagination("https://x.net/ricette/antipasti/pagina12.htm") is True
    assert is_pagination("https://x.com/blog/page2") is True
    assert is_pagination("https://x.de/rezepte/seite3") is True
    assert is_pagination("https://x.net/ricette/ricetta19747.htm") is False   # a recipe leaf
    assert is_pagination("https://x.com/recipe/honey-garlic-chicken") is False


def test_pagination_excluded_from_weakness_resample():
    hop = [
        "https://x.net/ricette/antipasti/pagina12.htm",   # pagination — excluded
        "https://x.net/ricette/ricetta19747.htm",         # live recipe leaf — kept
        "https://x.net/ricette/ricetta6614.htm",
    ]
    out = weakness_resample(hop, [], 5)
    assert "https://x.net/ricette/antipasti/pagina12.htm" not in out
    assert "https://x.net/ricette/ricetta19747.htm" in out


def test_dedup_host_variants():
    urls = [
        "https://www.farmarsky-obchudek.cz/recepty/kure-na-mlece",
        "https://farmarsky-obchudek.cz/recepty/kure-na-mlece",   # bare host — same page
        "https://www.farmarsky-obchudek.cz/recepty/kralik-cesnek",
    ]
    out = dedup_host_variants(urls)
    assert len(out) == 2
    assert out[0] == "https://www.farmarsky-obchudek.cz/recepty/kure-na-mlece"


# --- pack-only prefixes (structural rule must not trust clustered prefixes) -----

def test_pack_prefixes_are_vocabulary_only():
    packs = {"cs": [re.compile(r"/recept(y)?/", re.I)], "en": [re.compile(r"/recipes?/", re.I)]}
    urls = [
        "https://x.cz/recepty/kure",
        "https://x.cz/produkty/mleko",       # not a recipe word — must NOT become a prefix
        "https://x.com/recipe/pie",
    ]
    out = pack_prefixes(urls, packs)
    assert "/recepty/" in out and "/recipe/" in out
    assert not any("produkty" in p for p in out)
