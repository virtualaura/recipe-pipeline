"""B.4c language: A1 folder, A2 TLD, A3 path words, B ingredients, und (PO 25-AUG)."""

from phase3.ingredient_dict import index_terms, scan
from phase3.recipe_lang import (
    count_slug_en_words, host_tld_lang, load_non_foods, path_folder_lang,
    path_words_lang, resolve, slug_is_english,
)

CRUMBS = ("https://www.crumbsonthetable.co.uk/a-maytime-menu-to-cook-together"
          "-asparagus-and-pea-ravioli-and-coffee-creme-caramel")
BAEKSEOLGI = "https://likebyregina.com/purple-yam-steamed-rice-cake-baekseolgi/"
MEET_TAO = "https://meet-tao.eu/it/recipe/peperoni-in-salsa-di-olive-nere/"
GRACE = "https://www.gracekennedybelize.com/recipe/grace-corned-beef-relleno-de-pollo/"
NO_KNEAD = "https://www.lamiacucina.co.uk/recipes/no-knead-overnight-focaccia/"
PEARS = "https://eatcannedpears.com/recipe/canned-pear-winter-squash-salad/"
RISOTTO = "https://example.com/recipes/risotto-milanese/"


def test_path_folder_beats_a_lying_english_label():
    assert path_folder_lang(MEET_TAO) == "it"
    lang, src = resolve(MEET_TAO, ["peperoni", "olive"], None, {})
    assert (lang, src) == ("it", "path_folder")


def test_no_knead_is_not_norwegian():
    assert path_folder_lang(NO_KNEAD) is None


def test_en_us_underscore_is_english_folder():
    assert path_folder_lang(
        "https://www.poptarts.com/en_US/recipes/chocolate-cherry-whipped-sammies-recipe.html"
    ) == "en"


def test_host_tld_fr():
    assert host_tld_lang("https://www.example.fr/recettes/tarte") == "fr"
    assert host_tld_lang("https://www.example.ec/receta/tarta") == "es"
    assert host_tld_lang("https://www.example.com/recipes/pie") is None
    assert host_tld_lang("https://www.example.co.uk/recipes/pie") is None


def test_uz_path_folder_is_not_classified_from_english_recipe_marker():
    url = "https://example.com/uz/recipes/tom-yam"
    assert path_folder_lang(url) == "uz"
    assert resolve(url, ["chicken broth"], None, {}) == ("uz", "path_folder")


def test_recipe_marker_makes_path_english():
    """`recipe` / `recipes` are English indications (not PATH_SKIP)."""
    words = {"en": {"pear", "winter", "squash", "canned"},
             "de": {"butter", "pepper"}}
    assert path_words_lang(PEARS, words) == "en"
    lang, src = resolve(PEARS, ["1 cup kosher salt", "butternut squash"], None, words)
    assert (lang, src) == ("en", "path_words")


def test_shared_path_word_does_not_elect_english():
    """risotto on en|it → shared → A3 returns None → ingredients or und."""
    words = {"en": {"risotto"}, "it": {"risotto", "milanese"}}
    assert path_words_lang(RISOTTO, words) is None
    lang, src = resolve(RISOTTO, [], None, words)
    assert (lang, src) == ("und", "und")


def test_crumbsonthetable_path_is_english():
    words = {"en": {"asparagus", "pea", "ravioli", "coffee", "caramel", "creme",
                    "together", "maytime", "menu"}}
    assert slug_is_english(CRUMBS, None, words) is True
    lang, src = resolve(CRUMBS, [], None, words)
    assert (lang, src) == ("en", "path_words")


def test_baekseolgi_with_only_shared_or_unknown_goes_to_und_or_ingredients():
    """Unknown token does not block; English-only path words → en via A3."""
    words = {"en": {"purple", "yam", "rice", "cake", "steamed"}}
    # purple/yam/rice/cake/steamed are en-only here → A3 en
    assert path_words_lang(BAEKSEOLGI, words) == "en"


def test_html_lang_is_not_used():
    """resolve never sees a page lang label — only url + ingredient lines."""
    # Path has `recipe` (EN) and `neelam`/`samba` (ta-only) → mixed → B.
    lang, src = resolve(
        "https://nammanellu.com/recipe/recipes-using-neelam-samba-rice/",
        ["ragi", "thinai maavu", "samba rice", "neelam", "kambu"],
        None,
        {"en": {"rice"},
         "ta": {"ragi", "thinai maavu", "samba", "neelam", "kambu"}},
    )
    assert lang == "ta" and src == "ingredients"


def test_spanish_ingredients_when_path_does_not_settle():
    # No `recipe` marker and no EN-only path words — ingredients decide.
    url = "https://www.gracekennedybelize.com/p/12345"
    words = {"es": {"leche", "mantequilla", "pechuga", "pollo", "cebolla", "ajo"},
             "en": set()}
    lang, src = resolve(
        url,
        ["1 taza de leche", "2 cucharadas de mantequilla",
         "pechuga de pollo", "cebolla", "ajo"],
        None, words,
    )
    assert lang == "es" and src == "ingredients"


def test_four_ingredient_hits_is_not_enough():
    url = "https://www.gracekennedybelize.com/p/12345"
    lang, src = resolve(
        url,
        ["leche mantequilla pechuga pollo"],
        None,
        {"es": {"leche", "mantequilla", "pechuga", "pollo"}},
    )
    assert (lang, src) == ("und", "und")


def test_english_ingredients_counted_same_as_other_languages():
    """en is not in SKIP_POOL_LANG. Positive English signal from ingredients."""
    url = "https://example.com/p/12345"
    words = {
        "en": {"onion", "garlic", "celery", "carrot", "potato", "water"},
        "de": {"wasser", "zwiebel"},
    }
    lang, src = resolve(
        url,
        ["1 onion", "2 garlic", "celery", "carrot", "potato"],
        None, words,
    )
    assert (lang, src) == ("en", "ingredients")


def test_substring_does_not_make_german():
    """`butter` must not match inside `butternut`; `and` must not score."""
    url = "https://example.com/p/12345"
    words = {
        "de": {"and", "butter", "peel", "pepper", "juice", "dried", "fresh", "kosher salt"},
        "en": {"squash", "pear", "celery", "cranberries", "cinnamon", "vinegar"},
    }
    lines = [
        "6 pounds butternut squash, peeled and cut",
        "1 teaspoon kosher salt",
        "freshly ground black pepper",
        "dried cranberries",
        "pear juice",
        "celery",
        "cinnamon",
        "red wine vinegar",
    ]
    lang, src = resolve(url, lines, None, words)
    # Whole-token match: butter≠butternut, peel≠peeled, and skipped.
    # en has squash, pear, celery, cranberries, cinnamon, vinegar (≥5) → en
    assert (lang, src) == ("en", "ingredients")


def test_taza_is_not_proposed():
    by_len, longest = index_terms({"milk", "leche"})
    assert scan("1 taza de leche", by_len, longest) == []
    assert "taza" not in scan("2 taza agua caliente", by_len, longest)


def test_hyphen_matches_spaced_approved_term():
    by_len, longest = index_terms({"parmigiano reggiano"})
    assert scan("50g parmigiano-reggiano", by_len, longest) == []


def test_hapax_slug_token_is_not_harvested():
    words = count_slug_en_words([
        "https://a.example/recipes/skillet-chicken",
        "https://b.example/recipes/skillet-beef",
        "https://c.example/purple-yam-steamed-rice-cake-baekseolgi",
        "https://d.example/it/recipe/skillet-pasta",
    ])
    assert words.get("skillet") == 2
    assert "baekseolgi" not in words
    assert "chicken" not in words


def test_non_foods_file_loads():
    nf = load_non_foods()
    assert "taza" in nf and "cuillère" in nf and "thawed" in nf


def test_slash_keeps_compound_match():
    """`pudina/mint leaves` must match approved mint leaves (PO 25-AUG)."""
    by_len, longest = index_terms({"mint leaves"})
    assert scan("150g pudina/mint leaves", by_len, longest) == []


def test_parens_keep_compound_match():
    """`bay (leaves)` must match approved bay leaves (PO 25-AUG)."""
    by_len, longest = index_terms({"bay leaves"})
    assert scan("2 bay (leaves)", by_len, longest) == []


def test_known_food_covers_prefixed_phrase():
    """Known `oregano` covers `dried oregano`; `dried` is not PO work."""
    by_len, longest = index_terms({"oregano"})
    assert scan("1 tbsp dried oregano", by_len, longest) == []
    by_len, longest = index_terms({"dried oregano"})
    assert scan("1 tbsp dried oregano", by_len, longest) == []


def test_longest_phrase_before_shorter():
    """Any approved food sub-phrase covers the run."""
    by_len, longest = index_terms({"chili"})
    assert scan("2 red fresno chili", by_len, longest) == []
    by_len, longest = index_terms({"fresno chiles"})
    assert scan("2 red fresno chili", by_len, longest) == ["red fresno chili"]


def test_adjacent_modifier_does_not_reopen_known_food():
    by_len, longest = index_terms({"butter", "oil", "dill"})
    assert scan("2 tbsp clarified butter", by_len, longest) == []
    assert scan("2 tbsp grapeseed oil", by_len, longest) == []
    by_len, longest = index_terms({"butter", "oil", "dill", "clarified butter", "grapeseed oil"})
    assert scan("2 tbsp clarified butter", by_len, longest) == []


def test_wholly_unknown_food_reaches_review():
    by_len, longest = index_terms({"butter", "oil"})
    assert scan("allulose", by_len, longest) == ["allulose"]


def test_brand_prefix_skipped_when_food_known():
    from phase3.ingredient_dict import norm
    by_len, longest = index_terms({"chicken breasts", "soy sauce", "vegan mozzarella"})
    assert scan("2 maple hill chicken breasts", by_len, longest,
                approved_norm={norm("chicken breasts")}) == []
    assert scan("2 tbsp kikkoman naturally brewed soy sauce", by_len, longest,
                approved_norm={norm("soy sauce")}) == []


def test_packaging_suffix_dropped():
    by_len, longest = index_terms({"vegan mozzarella"})
    assert scan("1 cup vegan mozzarella shreds", by_len, longest) == []


def test_prep_stripped_mussels_covers_line():
    by_len, longest = index_terms({"mussels"})
    assert scan("48-60 cleaned unopened mussels", by_len, longest) == []


def test_brand_stripped_green_beans():
    by_len, longest = index_terms({"green beans"})
    assert scan("farms organic green beans", by_len, longest) == []


def test_typo_dessicated_coconut():
    by_len, longest = index_terms({"desiccated coconut"})
    assert scan("3 dessicated coconut", by_len, longest) == []


def test_birds_eye_chili_not_truncated():
    by_len, longest = index_terms({"bird's eye chili"})
    assert scan("2 bird's eye chili", by_len, longest) == []
    assert scan("2 bird's eye", by_len, longest) == []
    assert scan("2 bird\u2019s eye", by_len, longest) == []


def test_lean_minced_beef_covers():
    by_len, longest = index_terms({"beef", "lean beef"})
    assert scan("600g lean minced beef", by_len, longest) == []


def test_churro_not_churro_loops():
    by_len, longest = index_terms({"churro"})
    assert scan("churro loops", by_len, longest) == []


def test_mincemeat_brand_stripped():
    by_len, longest = index_terms({"mincemeat"})
    assert scan("classic original mincemeat", by_len, longest) == []


def test_caraway_sauerkraut_split():
    by_len, longest = index_terms({"caraway seeds", "sauerkraut"})
    assert scan("caraway seeds squeezable sauerkraut", by_len, longest) == []


def test_vermouth_bianco_stripped():
    by_len, longest = index_terms({"vermouth"})
    assert scan("bianco vermouth", by_len, longest) == []
