import gzip
import sqlite3
from urllib.parse import urlsplit

import pytest
from lxml import html as lxml_html

import phase3.s4_extract as s4_extract
from common.db import BUSY_TIMEOUT_MS
from phase3.ingredient_dict import connect, coverage, index_named_terms, match_all
from phase3.recipe_lang import path_folder_lang, path_words_lang, revise_page_language
from phase3.s2_food_match import (
    has_ingredient_marker,
    ingredient_block,
    placeholder_page,
)
from phase3.s2_phrases import phrase
from phase3.s4_extract import (
    QTY_UNIT,
    _decided_match_index,
    _match_terms,
    clean_recipe_url,
    ingredients,
    process_captured_html,
    select_sample_files,
    store,
    unresolved_english_residue,
    vegan_evidence,
    zero_match_review_rows,
)


def doc(markup):
    return lxml_html.fromstring(markup)


def test_structured_carrier_wins_and_is_bounded():
    page = doc("""
      <html><body>
        <script type="application/ld+json">
          {"@type":"Recipe","recipeIngredient":["olive oil and garlic"]}
        </script>
        <div class="ingredients"><p>wrong carrier sugar</p></div>
        <p>Method: add 2 cups water.</p>
      </body></html>
    """)
    lines, source = ingredient_block(page, allow_page_fallback=False)
    assert source == "jsonld"
    assert lines == ["olive oil and garlic"]


def test_json_encoded_ingredient_objects_expand_to_lines():
    page = doc("""
      <script type="application/ld+json">
        {"@type":"Recipe","ingredients":
         "[{\\"ingredient\\":\\"Beef tenderloin\\",\\"amount\\":\\"200\\",\\"measurement\\":\\"g\\"},
           {\\"ingredient\\":\\"White mushrooms\\",\\"amount\\":\\"100\\",\\"measurement\\":\\"g\\"}]"}
      </script>
    """)
    lines, source = ingredient_block(page, allow_page_fallback=False)
    assert source == "jsonld"
    assert lines == ["200 g Beef tenderloin", "100 g White mushrooms"]


def test_heading_with_more_approved_matches_beats_partial_itemprop():
    page = doc("""
      <h2>Ingredients</h2>
      <ul>
        <li itemprop="recipeIngredient">1 whole chicken</li>
        <li>2 lb red potatoes</li>
        <li>2 lb carrots</li>
        <li>1 yellow onion</li>
      </ul>
      <h2>Directions</h2>
    """)
    rows = ingredients(
        page, {"whole chicken", "red potatoes", "carrots", "yellow onion"})
    assert [row["raw"] for row in rows] == [
        "1 whole chicken", "2 lb red potatoes", "2 lb carrots", "1 yellow onion"]
    assert {row["carrier"] for row in rows} == {"heading"}


def test_mixed_header_table_cells_are_ingredient_rows():
    page = doc("""
      <h2>Ingredients</h2>
      <table>
        <tr><th>5</th><td>egg yolks</td></tr>
        <tr><th>¼ cup (50g)</th><td>sugar</td></tr>
      </table>
      <h2>Directions</h2>
    """)
    rows = ingredients(page, {"egg yolks", "sugar"})
    assert [row["foods"] for row in rows] == [["egg yolks"], ["sugar"]]


def test_placeholder_and_servings_lines_are_not_ingredients():
    page = doc("""
      <h2>Ingredients</h2>
      <p>number of servings</p>
      <p>1 - %ingredient_name%</p>
      <h2>Directions</h2>
    """)
    assert ingredients(page, {"ingredient name"}) == []
    assert has_ingredient_marker(page)


def test_s4_does_not_use_page_wide_quantity_fallback():
    page = doc("<html><body><p>Method: add 2 cups water.</p></body></html>")
    lines, source = ingredient_block(page, allow_page_fallback=False)
    assert lines == []
    assert source == ""


def test_recipe_url_policy_strips_fragments_and_rejects_non_ascii():
    assert clean_recipe_url("https://example.com/recipes/pie#comments") == (
        "https://example.com/recipes/pie")
    assert clean_recipe_url("https://example.com/recipes/ลอดกุ้งจักรพ") == ""
    assert clean_recipe_url(
        "https://example.com/recipes/%E0%B8%A5%E0%B8%AD%E0%B8%94") == ""


def test_fresh_selection_requires_unseen_urls_from_distinct_hosts(tmp_path):
    files = [
        tmp_path / "one.example" / "a.html.gz",
        tmp_path / "one.example" / "b.html.gz",
        tmp_path / "two.example" / "c.html.gz",
        tmp_path / "three.example" / "d.html.gz",
    ]
    urls = {
        "a.html.gz": "https://one.example/recipe/a",
        "b.html.gz": "https://one.example/recipe/b",
        "c.html.gz": "https://two.example/recipe/c",
        "d.html.gz": "https://three.example/recipe/d",
    }
    picked = select_sample_files(
        files, urls, 2, 3,
        excluded_urls={"https://two.example/recipe/c"},
        require_limit=True)
    picked_urls = {urls[path.name] for path in picked}
    assert len(picked_urls) == 2
    assert "https://two.example/recipe/c" not in picked_urls
    assert len({urlsplit(url).netloc for url in picked_urls}) == 2


def test_fresh_selection_fails_when_exact_count_is_unavailable(tmp_path):
    files = [tmp_path / "one.example" / "a.html.gz"]
    urls = {"a.html.gz": "https://one.example/recipe/a"}
    with pytest.raises(ValueError, match="requested 2 URLs but only 1"):
        select_sample_files(files, urls, 2, 3, require_limit=True)


def test_existing_language_path_rules_cover_po_examples():
    assert path_words_lang("https://example.com/recettes/tarte", {}) == "fr"
    assert path_folder_lang("https://example.com/es-do/tarta") == "es"
    assert path_folder_lang("https://example.com/de-de/kuchen") == "de"
    assert path_folder_lang("https://www.dececco.com/at_de/rezepte/") == "de"


def test_explicit_placeholder_pages_are_rejected():
    assert placeholder_page(doc("<html><body>This is placeholder text</body></html>"))
    assert placeholder_page(doc(
        "<html><body><h2>Ingredients</h2><p>ingredient 1</p>"
        "<p>ingredient 2</p></body></html>"))
    assert not placeholder_page(doc(
        "<html><body><h2>Ingredients</h2><p>salt</p></body></html>"))


def test_match_all_finds_every_longest_non_overlapping_occurrence():
    terms = {"olive oil", "oil", "garlic", "soy sauce"}
    by_len, longest = index_named_terms(terms)
    hits, residue = match_all(
        "2 tbsp olive oil, garlic, soy sauce, mystery and more olive oil",
        by_len,
        longest,
    )
    assert hits == ["olive oil", "garlic", "soy sauce", "olive oil"]
    assert "oil" not in hits
    assert residue == ["mystery"]


def test_residue_exception_normalisation():
    terms = {"cheese", "pierogi", "cap'n crunch"}
    by_len, longest = index_named_terms(terms)
    hits, residue = match_all(
        "cheeses, pierogies and Cap'n Crunch's cereal", by_len, longest)
    assert hits == ["cheese", "pierogi", "cap'n crunch"]
    assert "cheeses" not in residue
    assert "pierogies" not in residue


def test_normalised_collision_uses_canonical_spelling():
    by_len, longest = index_named_terms({"olive oil", "olives oil"})
    hits, _ = match_all("olive oil", by_len, longest)
    assert hits == ["olive oil"]


def test_match_terms_excludes_approved_line_drops(tmp_path):
    import sqlite3

    foods = tmp_path / "foods.csv"
    foods.write_text("term\nsalt\n", encoding="utf-8")
    db = tmp_path / "dictionary.db"
    conn = sqlite3.connect(db)
    conn.executescript("""
      CREATE TABLE ingredients (ingredient TEXT, status TEXT);
      CREATE TABLE recipe_ingredients (recipe_ingredient TEXT, status TEXT);
      CREATE TABLE line_drops (line_drop TEXT);
      INSERT INTO recipe_ingredients VALUES ('garnish', 'approved');
      INSERT INTO recipe_ingredients VALUES ('garlic', 'approved');
      INSERT INTO line_drops VALUES ('garnish');
    """)
    conn.close()
    terms, drops = _match_terms(foods, db)
    assert terms == {"salt", "garlic"}
    assert drops == {"garnish"}


def test_s4_preserves_raw_line_matches_and_residue():
    page = doc("""
      <html><body><h2>Ingredients</h2>
        <p>olive oil, garlic and mystery leaves</p>
        <h2>Method</h2><p>Add soy sauce.</p>
      </body></html>
    """)
    rows = ingredients(page, {"olive oil", "garlic", "soy sauce"})
    assert len(rows) == 1
    assert rows[0]["raw"] == "olive oil, garlic and mystery leaves"
    assert rows[0]["foods"] == ["olive oil", "garlic"]
    assert rows[0]["residue"] == ["mystery"]
    assert rows[0]["carrier"] == "heading"


def test_compound_plus_fraction_qty_copies_unit_not_phrase():
    line = "2+1/2 tbsp yeast"
    assert phrase(line) == "yeast"
    m = QTY_UNIT.match(line)
    assert m is not None
    assert m.group(1) == "2+1/2"
    assert m.group(2) == "tbsp"
    page = doc("""
      <script type="application/ld+json">
        {"@type":"Recipe","recipeIngredient":["2+1/2 tbsp yeast"]}
      </script>
    """)
    rows = ingredients(page, {"yeast"})
    assert rows[0]["raw"] == line
    assert rows[0]["phrase"] == "yeast"
    assert rows[0]["quantity"] == "2+1/2"
    assert rows[0]["unit"] == "tbsp"


def test_unit_only_phrase_is_empty():
    assert phrase("tbsp") == ""
    assert phrase("cups") == ""
    assert phrase("tsp") == ""


def test_phrase_still_strips_simple_qty_unit():
    assert phrase("3 tbsp Worcestershire sauce") == "worcestershire sauce"
    assert phrase("2 cups fresh basil leaves, chopped") == "basil leaves"
    assert phrase("1 tbsp yeast") == "yeast"
    assert phrase("½ tbsp baking powder") == "baking powder"


def test_vegan_is_preserved_in_phrase_and_recorded_as_qualifier():
    page = doc("""
      <html><body><h2>Ingredients</h2>
        <p>100 ml vegan cooking cream</p>
        <h2>Method</h2><p>Stir.</p>
      </body></html>
    """)
    rows = ingredients(page, {"vegan cooking cream"})
    assert rows[0]["raw"] == "100 ml vegan cooking cream"
    assert rows[0]["foods"] == ["vegan cooking cream"]
    assert rows[0]["qualifiers"] == ["vegan"]


def test_glued_metric_units_match_food_without_changing_raw_line():
    page = doc("""
      <html><body><h2>Ingredients</h2>
        <p>225 gCream<br/>60 gGlucose<br/>15 gInvert sugar<br/>70 gButter</p>
        <h2>Method</h2><p>Stir.</p>
      </body></html>
    """)
    rows = ingredients(page, {"cream", "glucose", "invert sugar", "butter"})
    assert [row["raw"] for row in rows] == [
        "225 gCream", "60 gGlucose", "15 gInvert sugar", "70 gButter"]
    assert [row["foods"] for row in rows] == [
        ["cream"], ["glucose"], ["invert sugar"], ["butter"]]
    assert [(row["quantity"], row["unit"]) for row in rows] == [
        ("225", "g"), ("60", "g"), ("15", "g"), ("70", "g")]
    assert all(not row["residue"] for row in rows)


def test_recipe_vegan_flag_requires_explicit_page_evidence():
    assert vegan_evidence(doc("""
      <script type="application/ld+json">
        {"@type":"Recipe","recipeCategory":["Dinner","Vegan"]}
      </script>
    """)) == (1, "jsonld:recipeCategory")
    assert vegan_evidence(doc(
        "<h1>Vegan Mushroom Gravy</h1>")) == (1, "h1")
    assert vegan_evidence(doc(
        "<h1>Lentil Salad with Vegan Feta</h1>")) == (None, "")
    assert vegan_evidence(doc("""
      <h1>Chicken Pie</h1><h2>Ingredients</h2>
      <p>vegan cream cheese</p>
    """)) == (None, "")


def test_explicit_jsonld_ingredients_beat_food_rich_article_prose():
    page = doc("""
      <html><body>
        <script type="application/ld+json">
          {"@type":"Recipe","recipeIngredient":["2 carrots","1 cup lentils"]}
        </script>
        <h2>Ingredients in these recipes</h2>
        <p>Chicken, beef, garlic, onion, tomato, cheese and bread make these
           delicious recipes filling and crispy.</p>
      </body></html>
    """)
    rows = ingredients(
        page, {"carrot", "lentils", "chicken", "beef", "garlic", "onion",
               "tomato", "cheese", "bread"})
    assert [row["raw"] for row in rows] == ["2 carrots", "1 cup lentils"]
    assert {row["carrier"] for row in rows} == {"jsonld"}


def test_heading_section_never_reads_script_or_style_content():
    page = doc("""
      <html><body><h2>Ingredients</h2>
        <style>.garlic { display: flex; color: tomato; }</style>
        <script>const foods = ["beef", "chicken"];</script>
        <ul><li>2 carrots</li><li>1 cup lentils</li></ul>
        <h2>Method</h2><p>Cook.</p>
      </body></html>
    """)
    rows = ingredients(
        page, {"garlic", "tomato", "beef", "chicken", "carrot", "lentils"})
    assert [row["raw"] for row in rows] == ["2 carrots", "1 cup lentils"]


def test_shop_it_ends_ingredient_block():
    page = doc("""
      <html><body><h2>Ingredients</h2><p>salt</p>
      <h2>SHOP IT</h2><p>sugar</p></body></html>
    """)
    rows = ingredients(page, {"salt", "sugar"})
    assert [hit for row in rows for hit in row["foods"]] == ["salt"]


def test_prefixed_plain_and_unlabelled_method_boundaries():
    prefixed = doc("""
      <h2>Ingredients</h2><p>2 carrots</p><p>1 cup lentils</p>
      <h3>Directions for the soup</h3><p>Add garlic.</p>
    """)
    assert [row["raw"] for row in ingredients(
        prefixed, {"carrot", "lentils", "garlic"})] == [
            "2 carrots", "1 cup lentils"]

    plain = doc("""
      <div><h2>Ingredients</h2><p>2 carrots</p><p>1 cup lentils</p>
      <p><span>Preparation</span></p><p>Add garlic.</p></div>
    """)
    assert [row["raw"] for row in ingredients(
        plain, {"carrot", "lentils", "garlic"})] == [
            "2 carrots", "1 cup lentils"]

    unlabelled = doc("""
      <h2>Ingredients</h2><p>2 carrots</p><p>1 cup lentils</p>
      <p>Crush the garlic.</p><p>Mix everything together.</p>
    """)
    assert [row["raw"] for row in ingredients(
        unlabelled, {"carrot", "lentils", "garlic"})] == [
            "2 carrots", "1 cup lentils"]


def test_complete_heading_section_beats_weak_class_label_and_stops_at_steps():
    page = doc("""
      <html><body>
        <div class="ingredients">Ingredients: chicken</div>
        <h2>Ingredients</h2><p>salt</p><h2>Directions</h2><p>Cook.</p>
        <h2>Ingredients</h2>
        <p>4 lemons<br/>2 heads garlic<br/>1 whole chicken</p>
        <h2>Steps</h2><p>Add butter and cook.</p>
      </body></html>
    """)
    rows = ingredients(page, {"salt", "lemon", "garlic", "chicken", "butter"})
    assert [row["raw"] for row in rows] == [
        "4 lemons", "2 heads garlic", "1 whole chicken"]
    assert {row["carrier"] for row in rows} == {"heading"}


def test_plain_text_label_retains_every_item_across_multiple_lists():
    page = doc("""
      <div class="ingredient-column">Ingredients
        <p>For the sauce</p>
        <ul><li>2 plums</li><li>1 tsp vanilla paste</li></ul>
        <p>For the cake</p>
        <ul><li>3 eggs</li><li>100 g flour</li></ul>
      </div>
    """)
    rows = ingredients(page, {"plum", "vanilla paste", "egg", "flour"})
    assert [row["raw"] for row in rows] == [
        "For the sauce", "2 plums", "1 tsp vanilla paste",
        "For the cake", "3 eggs", "100 g flour"]
    assert [hit for row in rows for hit in row["foods"]] == [
        "plum", "vanilla paste", "egg", "flour"]


def test_food_lovers_elementor_tabs_yield_ingredients():
    page = doc("""
      <div class="elementor-tabs-wrapper">
        <div class="elementor-tab-title elementor-tab-desktop-title">Ingredients</div>
        <div class="elementor-tab-title elementor-tab-desktop-title">Directions</div>
      </div>
      <div class="elementor-tabs-content-wrapper">
        <div class="elementor-tab-title elementor-tab-mobile-title">Ingredients</div>
        <div class="elementor-tab-content"><h4>Turkey</h4>
          <p>3 kg turkey<br/>2 tbsp butter<br/>1 cup orange juice</p></div>
        <div class="elementor-tab-title elementor-tab-mobile-title">Directions</div>
        <div class="elementor-tab-content"><p>Cook the turkey.</p></div>
      </div>
    """)
    rows = ingredients(page, {"turkey", "butter", "orange juice"})
    assert [hit for row in rows for hit in row["foods"]] == [
        "turkey", "butter", "orange juice"]


def test_onions_usa_long_br_block_yields_ingredients():
    page = doc("""
      <div class="e-ingredients"><h2>Ingredients</h2><p>
        4 tablespoons extra virgin olive oil<br/>
        1 medium white onion, chopped<br/>
        1 ½ cups packed fresh basil leaves<br/>
        ¼ cup chopped raw walnuts<br/>
        5 tablespoons shredded parmesan cheese<br/>
        1 tablespoon fresh lemon juice<br/>
        ½ teaspoon fine sea salt
      </p></div>
      <div class="e-instructions"><h2>Directions</h2><p>Cook.</p></div>
    """)
    rows = ingredients(page, {"olive oil", "onion", "basil", "walnuts",
                              "parmesan cheese", "lemon juice", "salt"})
    assert len([hit for row in rows for hit in row["foods"]]) == 7


def test_alex_nested_heading_wrapper_yields_ingredients():
    page = doc("""
      <div class="elementor-widget-wrap">
        <div class="elementor-widget elementor-widget-heading">
          <div><h2>Ingredients</h2></div>
        </div>
        <div class="elementor-widget"><p>12 carrots<br/>olive oil<br/>kosher salt</p></div>
      </div>
      <div><h2>Instructions</h2><p>Roast the carrots.</p></div>
    """)
    rows = ingredients(page, {"carrots", "olive oil", "kosher salt"})
    assert [hit for row in rows for hit in row["foods"]] == [
        "carrots", "olive oil", "kosher salt"]


def test_coverage_counts_match_despite_residue(tmp_path):
    import json

    db = tmp_path / "recipes.db"
    conn = connect(db)
    conn.execute("""
      INSERT INTO ingredients
        (id, ingredient, lang, status, date_added, decided_at, notes)
      VALUES ('i1', 'garlic', 'en', 'approved', '2026-08-25',
              '2026-08-25', 'test')
    """)
    conn.execute("""
      INSERT INTO recipe
        (url, domain, recipe_name, ingredients, language, date_added, parsed_at)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    """, ("https://example.com/r", "example.com", "R",
          json.dumps([
              {"raw": "garlic and mystery leaves"},
              {"raw": "unknown item"},
          ]),
          "en", "2026-08-25", "2026-08-25"))
    conn.commit()
    conn.close()
    result = coverage(db)
    assert result["with_match"] == 1
    assert result["without_match"] == 1
    assert result["matched_occurrences"] == 1


def test_store_finalizes_recipe_rows_and_page_dispositions(tmp_path):
    import json
    import sqlite3

    recipes_db = tmp_path / "recipes.db"
    conn = connect(recipes_db)
    for url in ("https://example.com/good", "https://example.com/old#comments",
                "https://example.com/placeholder", "https://example.com/no-block"):
        conn.execute("""
          INSERT INTO recipe
            (url, domain, recipe_name, ingredients, language, date_added)
          VALUES (?, 'example.com', 'Old', '[]', 'en', '2026-08-25')
        """, (url,))
    conn.commit()
    conn.close()

    pages_db = tmp_path / "pages.db"
    pages = sqlite3.connect(pages_db)
    pages.execute("""
      CREATE TABLE pages (
        url TEXT PRIMARY KEY, domain TEXT NOT NULL, gcs_html TEXT,
        content_sha256 TEXT, route TEXT, route_reason TEXT, routed_at TEXT,
        confirmed INTEGER, parsed INTEGER)
    """)
    for url in ("https://example.com/good", "https://example.com/old#comments",
                "https://example.com/placeholder", "https://example.com/no-block"):
        pages.execute(
            "INSERT INTO pages(url,domain,route) VALUES (?,'example.com','RECIPE')",
            (url,))
    pages.commit()
    pages.close()

    rows = [
        {"url": "https://example.com/good", "url_original": "",
         "domain": "example.com", "recipe_name": "Good", "language": "en",
         "vegan": 1, "vegan_source": "h1"},
        {"url": "https://example.com/old",
         "url_original": "https://example.com/old#comments",
         "domain": "example.com", "recipe_name": "Clean", "language": "en"},
        {"url": "https://example.com/no-block", "url_original": "",
         "domain": "example.com", "recipe_name": "No block", "language": "en"},
    ]
    ingredient_rows = {
        "https://example.com/good": [{"raw": "salt", "foods": ["salt"]}],
        "https://example.com/old": [{"raw": "garlic", "foods": ["garlic"]}],
        "https://example.com/no-block": [],
    }
    stored, refused = store(
        recipes_db, rows, ingredient_rows, pages_db,
        [{"url": "https://example.com/placeholder",
          "reason": "explicit_placeholder", "clean_url": ""}])
    assert (stored, refused) == (2, 1)

    conn = sqlite3.connect(recipes_db)
    assert {r[0] for r in conn.execute("SELECT url FROM recipe")} == {
        "https://example.com/good", "https://example.com/old"}
    assert json.loads(conn.execute(
        "SELECT ingredients FROM recipe WHERE url='https://example.com/good'"
    ).fetchone()[0])[0]["foods"] == ["salt"]
    assert conn.execute(
        "SELECT vegan,vegan_source FROM recipe"
        " WHERE url='https://example.com/good'"
    ).fetchone() == (1, "h1")
    assert conn.execute(
        "SELECT validation_status FROM recipe"
        " WHERE url='https://example.com/good'"
    ).fetchone() == ("live",)
    conn.close()

    pages = sqlite3.connect(pages_db)
    assert pages.execute(
        "SELECT parsed FROM pages WHERE url='https://example.com/old'"
    ).fetchone() == (1,)
    assert pages.execute(
        "SELECT parsed FROM pages WHERE url='https://example.com/good'"
    ).fetchone() == (1,)
    assert pages.execute(
        "SELECT route,route_reason FROM pages"
        " WHERE url='https://example.com/placeholder'"
    ).fetchone() == ("NOT RECIPE", "s4:explicit_placeholder")
    assert pages.execute(
        "SELECT route,route_reason FROM pages"
        " WHERE url='https://example.com/no-block'"
    ).fetchone() == ("NOT RECIPE", "s4:no_ingredient_block")
    pages.close()


def test_store_fragment_collision_marks_both_page_rows(tmp_path):
    """Clean URL already in pages: do not rename; both rows parsed=1 (P3-Def-21)."""
    import sqlite3

    recipes_db = tmp_path / "recipes.db"
    connect(recipes_db).close()

    pages_db = tmp_path / "pages.db"
    pages = sqlite3.connect(pages_db)
    pages.execute("""
      CREATE TABLE pages (
        url TEXT PRIMARY KEY, domain TEXT NOT NULL, gcs_html TEXT,
        content_sha256 TEXT, route TEXT, route_reason TEXT, routed_at TEXT,
        confirmed INTEGER, parsed INTEGER)
    """)
    pages.execute(
        "INSERT INTO pages(url,domain,route) VALUES (?,'healthyrecipes101.com','RECIPE')",
        ("https://healthyrecipes101.com/shrimp/recipe/shrimp-bisque/",))
    pages.execute(
        "INSERT INTO pages(url,domain,route) VALUES (?,'healthyrecipes101.com','RECIPE')",
        ("https://healthyrecipes101.com/shrimp/recipe/shrimp-bisque/#comments",))
    pages.commit()
    pages.close()

    stored, refused = store(
        recipes_db,
        [{"url": "https://healthyrecipes101.com/shrimp/recipe/shrimp-bisque/",
          "url_original": "https://healthyrecipes101.com/shrimp/recipe/shrimp-bisque/#comments",
          "domain": "healthyrecipes101.com", "recipe_name": "Shrimp Bisque",
          "language": "en"}],
        {"https://healthyrecipes101.com/shrimp/recipe/shrimp-bisque/": [
            {"raw": "shrimp", "foods": ["shrimp"]}]},
        pages_db)
    assert (stored, refused) == (1, 0)

    conn = sqlite3.connect(recipes_db)
    assert [r[0] for r in conn.execute("SELECT url FROM recipe")] == [
        "https://healthyrecipes101.com/shrimp/recipe/shrimp-bisque/"]
    conn.close()

    pages = sqlite3.connect(pages_db)
    rows = {r[0]: r[1] for r in pages.execute("SELECT url, parsed FROM pages")}
    assert rows["https://healthyrecipes101.com/shrimp/recipe/shrimp-bisque/"] == 1
    assert rows["https://healthyrecipes101.com/shrimp/recipe/shrimp-bisque/#comments"] == 1
    pages.close()


def test_unresolved_residue_is_english_only_and_excludes_all_decisions(tmp_path):
    db = tmp_path / "recipes.db"
    conn = connect(db)
    conn.execute("""
      INSERT INTO ingredients
        (id, ingredient, lang, status, date_added)
      VALUES ('i1', 'salt', 'en', 'approved', '2026-08-25')
    """)
    conn.execute("""
      INSERT INTO recipe_ingredients
        (id, recipe_ingredient, lang, status, date_added)
      VALUES ('r1', 'fake flakes', 'en', 'rejected', '2026-08-25')
    """)
    conn.execute("""
      INSERT INTO line_drops(id,line_drop,category,date_added)
      VALUES ('d1','chopped','prep','2026-08-25')
    """)
    conn.commit()
    conn.close()

    rows = [
        {"url": "https://example.com/en", "language": "en"},
        {"url": "https://example.com/fr", "language": "fr"},
        {"url": "https://example.com/wrong-en", "language": "en"},
    ]
    ingredient_rows = {
        "https://example.com/en": [
            {"raw": "salt, fake flakes, chopped mystery root"}],
        "https://example.com/fr": [{"raw": "aliment inconnu"}],
        "https://example.com/wrong-en": [
            {"raw": "öl einer pfanne erhitzen hoher hitze"}],
    }
    counts, urls, examples = unresolved_english_residue(
        rows, ingredient_rows, _decided_match_index(db), {"chopped"},
        {"de": {"öl", "einer", "pfanne", "erhitzen", "hoher", "hitze"}})
    assert counts == {"mystery": 1, "root": 1}
    assert urls["mystery"] == {"https://example.com/en"}
    assert examples["root"] == "salt, fake flakes, chopped mystery root"


def test_long_ingredients_heading_beats_table_of_contents_method_entry():
    page = doc("""
      <nav class="lwptoc"><div>Step 5: Combine the Ingredients</div></nav>
      <h3>Ingredients for the Perfect Chicken with Cashew Nuts</h3>
      <p>Gather the following ingredients:</p>
      <ul>
        <li>500g boneless chicken thighs</li>
        <li>1 cup raw cashew nuts</li>
        <li>2 tablespoons vegetable oil</li>
      </ul>
      <h3>Step-by-Step Guide</h3><p>Cook the chicken.</p>
    """)
    rows = ingredients(page, {"chicken thighs", "cashew nuts", "vegetable oil"})
    assert [row["raw"] for row in rows if row["foods"]] == [
        "500g boneless chicken thighs",
        "1 cup raw cashew nuts",
        "2 tablespoons vegetable oil",
    ]


def test_bold_single_ingredient_is_not_discarded_as_a_heading():
    page = doc("""
      <div><h3>Ingredients:</h3>
      <p><strong>Day-old cookies (any flavor)</strong></p>
      <button>Print Recipe</button></div>
      <div><h3>Directions:</h3><p>Break the cookies into chunks.</p></div>
    """)
    rows = ingredients(page, {"cookies"})
    assert [row["raw"] for row in rows if row["foods"]] == [
        "Day-old cookies (any flavor)"]


def test_custom_ingredient_rows_are_kept_together_before_nutrition():
    page = doc("""
      <div class="ingredients-content"><h2>Ingredients</h2>
        <div class="calculator__ingredient">
          <div class="calculator__ingredient__amount">2</div>
          <div class="calculator__ingredient__label">ciabattas</div>
        </div>
        <div class="calculator__ingredient">
          <div class="calculator__ingredient__amount">150 g</div>
          <div class="calculator__ingredient__label">Greek yoghurt</div>
        </div>
      </div>
      <h2>Nutritional facts</h2><p>30.6 g Protein</p>
    """)
    rows = ingredients(page, {"ciabattas", "greek yoghurt", "protein"})
    assert [row["raw"] for row in rows] == ["2 ciabattas", "150 g Greek yoghurt"]


def test_bold_subgroups_do_not_hide_br_separated_ingredients():
    page = doc("""
      <article><p><b>Ingredients<br/></b></p>
        <p><b>(A) To marinate</b><br/>
          1 kg chicken<br/>1 tablespoon turmeric powder<br/>Salt</p>
        <p><b>(B) To blend together</b><br/>
          6 tablespoons dried chilli paste<br/>5 cloves garlic</p>
        <p><b>Directions</b><br/>1. Cook everything with oil and chicken.</p>
      </article>
    """)
    rows = ingredients(
        page, {"chicken", "turmeric powder", "salt", "dried chilli paste", "garlic"})
    assert [row["raw"] for row in rows if row["foods"]] == [
        "1 kg chicken",
        "1 tablespoon turmeric powder",
        "Salt",
        "6 tablespoons dried chilli paste",
        "5 cloves garlic",
    ]


def test_zero_match_review_is_language_filtered_and_po_ready():
    rows = [
        {"url": "https://example.com/en/recipe", "language": "en",
         "match_count": 0, "recipe_name": "A", "ingredient_carrier": "heading",
         "ingredients": "mystery", "residue": "mystery"},
        {"url": "https://example.com/de/rezept", "language": "de",
         "match_count": 0, "recipe_name": "B", "ingredient_carrier": "heading"},
        {"url": "https://example.com/und/recipe", "language": "und",
         "match_count": 0, "recipe_name": "C", "ingredient_carrier": "heading"},
        {"url": "https://example.com/en/matched", "language": "en",
         "match_count": 1, "recipe_name": "D", "ingredient_carrier": "heading"},
        {"url": "https://example.com/en/no-block", "language": "en",
         "match_count": 0, "recipe_name": "E", "ingredient_carrier": ""},
    ]
    review = list(zero_match_review_rows(rows))
    assert [row["url"] for row in review] == [
        "https://example.com/en/recipe"]
    assert list(review[0]) == ["url"]


def test_explicit_ingredient_heading_is_recipe_evidence_without_line_extraction():
    page = doc("<html><body><h2>Ingredients</h2></body></html>")
    assert has_ingredient_marker(page)


def test_non_english_page_never_calls_ingredient_extraction(tmp_path, monkeypatch):
    sample_dir = tmp_path / "sample" / "example.com"
    sample_dir.mkdir(parents=True)
    capture = sample_dir / "page.html.gz"
    capture.write_bytes(gzip.compress(
        ("<html><body><main>" + "Український рецепт борщу " * 20 + "</main></body></html>").encode()))

    pages_db = tmp_path / "pages.db"
    conn = sqlite3.connect(pages_db)
    conn.execute("CREATE TABLE pages(url TEXT, gcs_html TEXT, route TEXT)")
    conn.execute(
        "INSERT INTO pages VALUES (?, ?, 'RECIPE')",
        ("https://example.com/recipes/borshch", "page.html.gz"))
    conn.commit()
    conn.close()

    foods_csv = tmp_path / "foods.csv"
    foods_csv.write_text("term\nbeetroot\n", encoding="utf-8")
    import phase3.recipe_lang as recipe_lang
    monkeypatch.setattr(recipe_lang, "_page_fasttext_prediction", lambda _t: ("uk", 0.99))

    def ingredient_extraction_must_not_run(*_args, **_kwargs):
        raise AssertionError("ingredients() called for a non-English page")

    monkeypatch.setattr(
        s4_extract, "ingredients", ingredient_extraction_must_not_run)
    result = s4_extract.run(
        str(tmp_path / "sample"),
        str(pages_db),
        str(foods_csv),
        None,
        None,
        limit=1,
    )
    assert result["language_skipped"] == 1
    assert result["english_selected"] == 0


def test_und_with_english_body_consensus_becomes_en():
    language, source = revise_page_language(
        "und", "und", "https://atkins.com/low-carb-cauliflower",
        "herb whipped feta " * 40,
        [("en", 0.99), ("en", 0.99)],
    )
    assert (language, source) == ("en", "page_body_consensus")


def test_und_without_other_language_still_extracts(tmp_path, monkeypatch):
    sample_dir = tmp_path / "sample" / "atkins.com"
    sample_dir.mkdir(parents=True)
    capture = sample_dir / "page.html.gz"
    capture.write_bytes(gzip.compress(
        b"<html><body><h1>Pie</h1>"
        b"<script type='application/ld+json'>"
        b'{"@type":"Recipe","name":"Pie","recipeIngredient":["1 cup flour"]}'
        b"</script></body></html>"))
    pages_db = tmp_path / "pages.db"
    conn = sqlite3.connect(pages_db)
    conn.execute(
        "CREATE TABLE pages(url TEXT, gcs_html TEXT, route TEXT,"
        " language TEXT, parsed INTEGER)")
    conn.execute(
        "INSERT INTO pages VALUES (?, ?, 'RECIPE', 'und', NULL)",
        ("https://atkins.com/recipes/pie", "page.html.gz"))
    conn.commit()
    conn.close()
    foods_csv = tmp_path / "foods.csv"
    foods_csv.write_text("term\nflour\n", encoding="utf-8")
    monkeypatch.setattr(
        s4_extract, "revise_page_language", lambda *a, **k: ("und", "und"))
    result = s4_extract.run(
        str(tmp_path / "sample"),
        str(pages_db),
        str(foods_csv),
        None,
        None,
        limit=1,
        recipes_db=str(tmp_path / "recipes.db"),
    )
    assert result["english_selected"] == 1
    assert result["language_skipped"] == 0
    assert result["stored"] == 1


def test_heading_climbs_past_servings_wrapper_to_ingredient_list():
    page = doc("""
      <section><div class="ingredient-card">
        <div class="header"><h2>Ingredients</h2><span>Servings: 1</span></div>
        <ul><li>1 cup oats</li><li>2 tsp matcha powder</li></ul>
      </div><div><h2>Directions</h2><p>Mix the oats.</p></div></section>
    """)
    rows = ingredients(page, {"oats", "matcha powder"})
    assert [row["raw"] for row in rows] == ["1 cup oats", "2 tsp matcha powder"]


def test_ingredient_table_rows_combine_amount_and_food():
    page = doc("""
      <div><div><h3>Ingredients</h3><span>6 people</span></div>
        <table>
          <tr><th>Name</th><th>Amount</th></tr>
          <tr><td>Sesame oil</td><td><strong>60 ml</strong></td></tr>
          <tr><td>Fresh ginger</td><td><strong>6 g</strong></td></tr>
        </table>
      </div><h3>Preparation</h3><p>Heat the oil.</p>
    """)
    rows = ingredients(page, {"sesame oil", "fresh ginger"})
    assert [row["raw"] for row in rows] == [
        "60 ml Sesame oil", "6 g Fresh ginger"]


def test_shop_it_is_an_ingredient_heading_and_mise_it_stops_it():
    page = doc("""
      <section><h2>🛒 SHOP IT</h2>
        <h3>Produce</h3><ul><li>1 clove garlic</li><li>1 lemon</li></ul>
        <h3>Pantry</h3><ul><li>2 tbsp capers</li></ul>
        <h2>🔪 MISE IT</h2><ul><li>Empty plate</li></ul>
      </section>
    """)
    rows = ingredients(page, {"garlic", "lemon", "capers"})
    assert [row["raw"] for row in rows] == [
        "1 clove garlic", "1 lemon", "2 tbsp capers"]


def test_ingredient_lines_demote_false_english(monkeypatch):
    import phase3.recipe_lang as recipe_lang
    monkeypatch.setattr(recipe_lang, "_page_fasttext_prediction", lambda _t: ("en", 0.99))
    html = gzip.compress(
        b"<html><body><h1>Tarte</h1>"
        b"<script type='application/ld+json'>"
        b'{"@type":"Recipe","name":"Tarte","recipeIngredient":'
        b'["farine","beurre","sucre","oeufs","lait","creme"]}'
        b"</script></body></html>")
    foods = {"farine"}
    words = {
        "fr": {"farine", "beurre", "sucre", "oeufs", "lait", "creme"},
        "en": {"flour", "butter"},
    }
    page = process_captured_html(
        "https://mrcuisto.com/recipes/tarte", html, "mrcuisto.com",
        foods, index_named_terms(foods), set(), set(), words)
    assert page["outcome"] == "language_fr"
    assert page["row"] is None
    assert page["language_decision"] == {
        "url": "https://mrcuisto.com/recipes/tarte",
        "language": "fr",
        "language_source": "ingredients",
    }
    assert page["flags"]["language_skipped"] == 1
    assert page["flags"]["english_selected"] == 0


def test_undetermined_page_is_not_extracted(monkeypatch):
    """PO 29-SEP: only `en` is extracted; a page whose language cannot be read is refused."""
    html = gzip.compress(
        b"<html><body><h1>Pie</h1>"
        b"<script type='application/ld+json'>"
        b'{"@type":"Recipe","name":"Pie","recipeIngredient":["onion"]}'
        b"</script></body></html>")
    foods = {"onion"}
    page = process_captured_html(
        "https://example.com/item/xyzzy", html, "example.com",
        foods, index_named_terms(foods), set(), set(), {"en": {"onion"}})
    assert page["outcome"] == "language_und"
    assert page["row"] is None


def test_dictionary_connect_sets_busy_timeout(tmp_path):
    conn = connect(tmp_path / "recipes.db")
    assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == BUSY_TIMEOUT_MS
    conn.close()


def test_next_flight_ingredient_array_is_a_structured_carrier():
    page = doc(r"""
      <html><script>
      self.__next_f.push([1,"x:{\"ingredients\":[{\"name\":\"Tequila\",\"subtext\":\"30mL\"},{\"name\":\"\u003cstrong\u003eSoda Water\u003c/strong\u003e\",\"subtext\":\"20mL\"},{\"name\":\"Salt\"}]}"])
      </script></html>
    """)
    lines, source = ingredient_block(page, allow_page_fallback=False)
    assert source == "embedded_json"
    assert lines == ["30mL Tequila", "20mL Soda Water", "Salt"]
