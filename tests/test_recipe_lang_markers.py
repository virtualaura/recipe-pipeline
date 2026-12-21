from phase3.recipe_lang import OTHER_PATH_MARKERS, _langs_for_token


def test_other_language_recipe_words():
    for word, lang in (("receita", "pt"), ("recepten", "nl"), ("oppskrifter", "nb"),
                       ("przepisy", "pl"), ("tarifi", "tr"), ("recettes", "fr")):
        assert OTHER_PATH_MARKERS[word] == lang
        assert _langs_for_token(word, {}) == {lang}


def test_classify_page_language_text_first():
    from phase3.recipe_lang import classify_page_language
    fake = lambda t: ("fr", 0.9) if "recette" in t else ("en", 0.9)
    assert classify_page_language("https://x.com/recipes/a", "une recette de gratin au four ce soir",
                                  predict=fake) == ("fr", "recipe_text")
    assert classify_page_language("https://x.com/recettes/a", "", "a lovely english page body text here",
                                  predict=fake) == ("en", "page_text")
    assert classify_page_language("https://x.com/recettes/a", "", "", predict=fake)[0] in ("fr", "und")
