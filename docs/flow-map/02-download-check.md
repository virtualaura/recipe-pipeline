# 02 Download check

A page that was just fetched goes in, with its landing address. One of two answers comes out, kept or refused, with a reason and the page's language. It has no command of its own: `python -m pipeline run --hours N` and `python -m pipeline po` call it for every page. `tools/gate_sample.py` (26DEC) runs it on saved pages. The second half of this file is the content floor, a check on whole sites, started by `python -m pipeline refresh drop-tail --dry-run` or `--apply`, and also applied by every `pipeline refresh`.

Read from the code, not traced.

## Chart

One page. The content floor, a check on whole sites, is not in the chart. Red boxes are places where it stops. Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["One fetched page"]) --> B{"Can the page be read? (is_recipe_html, crawl/recipe_gate.py (04NOV))"}
    B -->|no| BX["Refused: unparseable_html"]:::stop
    B -->|yes| T1{"Test 1: recipe data in JSON-LD? (jsonld_recipe, phase3/s4_extract.py (30SEP))"}
    T1 -->|no| T2{"Test 2: recipe markup in the tags? (is_recipe_html, crawl/recipe_gate.py (04NOV))"}
    T2 -->|no| T3{"Test 3: a sign of ingredients? (has_ingredient_marker, phase3/s2_food_match.py (04SEP))"}
    T3 -->|no| T4{"Test 4: a link to a recipe on the same site? (recipe_links, phase3/s4_extract.py (30SEP))"}
    T4 -->|no| TX["Refused: no_recipe_content"]:::stop
    T1 -->|yes| L{"Is the language certain? (page_language, crawl/recipe_gate.py (04NOV))"}
    T2 -->|yes| L
    T3 -->|yes| L
    T4 -->|yes| L
    L -->|no| K(["Kept"])
    L -->|yes| P{"English, French, Spanish, Italian or German? (gate_verdict, crawl/recipe_gate.py (04NOV))"}
    P -->|yes| K
    P -->|no| PX["Refused: language_not_production"]:::stop
    K -.-> Q1[("page: staging/; state: state/crawl-new.db, table urls")]:::db
    BX -.-> Q2[("state/crawl-new.db, table urls, and reports/phase4/capture-rejects-v2.csv")]:::db
    TX -.-> Q2
    PX -.-> Q2
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

## Order

1. The page is refused when it is empty or cannot be read as a web page.
2. Test 1: recipe data in the page's JSON-LD block.
3. Test 2: recipe markup in the page's tags (microdata).
4. Test 3: a sign of ingredients.
5. Test 4: a link to a recipe on the same site.
6. The first test that says yes gives the reason, and later tests are not run. With no yes, the page is refused.
7. The page's language is determined, for kept and refused pages alike.
8. A page that passed is still refused when its language is certain and is not English, French, Spanish, Italian or German.
9. A kept page is saved; a refused page is recorded only as an address.
10. Content floor, separately: the registered pages of each site are counted, and sites under 50 are not refreshed, or are deleted from the download list by `drop-tail --apply`.

## Rules

### An empty or unreadable page is refused

- A page with no content, or one the page reader cannot open, is refused with the reason `unparseable_html`. No language is recorded.
- Code: `crawl/recipe_gate.py:is_recipe_html:53` (04NOV)
- Ruling: no ruling found
- Example: none yet

### Test 1: recipe data in JSON-LD

- The page is kept, reason `recipe_jsonld`, when a JSON-LD block holds an item whose type is `Recipe`. The item must be at the top of the block, in a list at the top, or directly inside its `@graph`. A block that is not valid JSON is passed over.
- Code: `phase3/s4_extract.py:jsonld_recipe:174` (30SEP)
- Ruling: no ruling found
- Example: the page "Classic Apple Pie" in `tests/fixtures/static_recipe.html` holds such a block.

### Test 2: recipe markup in the tags

- The page is kept, reason `recipe_microdata`, when any tag has an `itemtype` containing `schema.org/recipe`, in capitals or not.
- Code: `crawl/recipe_gate.py:is_recipe_html:53` (04NOV)
- Ruling: no ruling found
- Example: none yet

### Test 3a: ingredient lines in a known place

- The page is kept, reason `ingredient_marker`, when ingredient lines are found in one of these places, tried in this order:
  - `recipeIngredient` or `ingredients` in JSON-LD, whatever the type of the item;
  - an `ingredients` list inside a Next.js page script;
  - a tag with `itemprop` `recipeIngredient` or `ingredients`;
  - a `li`, `p`, `span`, `div` or `td` tag with `ingredient` in its class.
- A line must be longer than 3 characters, and under 5,000 in the first two places or under 200 in the last two. Filler text such as `lorem ipsum` or `%ingredient_name%` does not count.
- Code: `phase3/s2_food_match.py:ingredient_block:91` (04SEP)
- Ruling: no ruling found
- Example: none yet

### Test 3b: the word "ingredient" in the page's tags

- The page is also kept, with the same reason, when any tag has `ingredient` anywhere in its class or id, or has the `itemprop` named above, even with no text in it.
- Code: `phase3/s2_food_match.py:has_ingredient_marker:265` (04SEP)
- Ruling: no ruling found
- Example: none yet

### Test 3c: a short text naming ingredients

- The page is also kept, with the same reason, when a heading, bold text, label, table cell, paragraph, `span` or `div` starts with a text of at most 100 characters containing one of these as whole words:
  - `ingredient`, `ingredients`, `ingrédient(s)`, `zutaten`, `ingrediënten`, `ingredienti`, `ingredientes`, `ingredienser`;
  - `what you need`, `what you'll need`, `you will need`, `you'll need`, `shop it`.
- Code: `phase3/s2_food_match.py:has_ingredient_marker:265` (04SEP)
- Ruling: no ruling found
- Example: a page with only the heading `Ingredients` counts (`tests/test_s4_ingredient_blocks.py` (29SEP), `test_explicit_ingredient_heading_is_recipe_evidence_without_line_extraction`).

### Test 4: one link to a recipe on the same site

- The page is kept, reason `recipe_links`, when it has at least one link that meets all of these:
  - the link is on exactly the same host;
  - its path has a folder `recipe`, `recept`, `rezept`, `recette`, `receta`, `ricetta`, `receita` or `kochrezept`, with or without a final `s`, or a part starting with one of the first seven;
  - its path has no part named `blog`, `blogs`, `article`, `articles`, `news`, `terms`, `privacy`, `legal`, `policy`, `about` or `contact`.
- When the page has a main or article part, only links there are read.
- This keeps listing pages, which hold no ingredients. The comment in the code gives the reason: "it holds the links the crawl follows to reach recipes".
- Code: `phase3/s4_extract.py:recipe_links:342` (30SEP)
- Ruling: no ruling found
- Example: on `https://example.com/recipes/`, `/recipes/pie` and `/recipe/cake` count; `/blog/story`, `/terms` and a link to another site do not (`tests/test_recipe_links.py` (04SEP)).

### Links in menus and side blocks do not count

- A link does not count when it is inside a navigation, header, footer or aside tag, or inside a block whose class or id has one of the words `nav`, `menu`, `header`, `footer`, `sidebar`, `related`, `share`, `social`, `comment` or `breadcrumb`.
- Code: `phase3/s4_extract.py:_in_listing_chrome:328` (30SEP)
- Ruling: no ruling found
- Example: `/recipes/nav-one` in a menu and `/recipes/related` in a `related-posts` block do not count (`tests/test_recipe_links.py` (04SEP)).

### A page that passes no test is refused

- The reason is `no_recipe_content`. The address itself is never a test: a recipe address with no sign of a recipe on the page is refused.
- Code: `crawl/recipe_gate.py:is_recipe_html:53` (04NOV)
- Ruling: no ruling found
- Example: the furniture page "Oak Dining Table" in `tests/fixtures/shop.html` is the refused page in `pipeline/tests/test_pipeline_fetch.py` (05DEC).

### The page's own text decides the language

- The recipe's name, ingredients and method from JSON-LD are read first, then the visible page text. The address is used only when neither gives a language. The language the page declares for itself is not used.
- Code: `phase3/recipe_lang.py:classify_page_language:265` (29SEP)
- Ruling: PO 29-SEP: "the page's own text decides"
- Example: `https://x.com/recettes/a` with English page text is English (`tests/test_recipe_lang_markers.py` (29SEP), with a stand-in for the language detector).

### Which page text is read for the language

- The main part of the page is read, else the article, else the whole body. Scripts, styles, navigation, header, footer, forms and side blocks are removed first.
- Code: `phase3/recipe_lang.py:page_body_text:122` (29SEP)
- Ruling: no ruling found
- Example: none yet

### The language is a majority of up to three samples

- A text of 90 words or more is cut in three parts, a shorter one is read whole. The language found in more than half of the parts is taken. A text under 5 words gives no language.
- Code: `phase3/recipe_lang.py:text_language:236` (29SEP)
- Ruling: no ruling found
- Example: none yet

### The address gives a language only as a last resort

- Read in this order: a language folder such as `/es/` or `/pt-BR/`, the country ending of the site, then words in the path such as `recette`. With no sign, the language is `und` (undecided). A language found this way never refuses a page.
- Code: `phase3/recipe_lang.py:resolve:501` (29SEP)
- Ruling: PO 25-AUG, the order in the file's heading: "A1. path folder", "A2. host TLD", "A3. path words"
- Example: none yet

### The language is certain at 95 percent

- The language is certain when it came from the page's own text, and at least one sample gave that same language with a probability of 0.95 or more.
- Code: `crawl/recipe_gate.py:page_language:100` (04NOV)
- Ruling: no ruling found
- Example: none yet

### A page in another language is refused when the language is certain

- A page that passed a recipe test is refused, reason `language_not_production`, when its language is certain and is not English (tier 1) or French, Spanish, Italian or German (tier 2). An uncertain language keeps the page.
- Code: `crawl/recipe_gate.py:gate_verdict:120` (04NOV), `common/language_tiers.py:tier_of:71` (18JUL)
- Ruling: PO 4-NOV: "a recipe page is kept in a tier 1 or tier 2 language"; tiers, PO 18-JUL-2026: "Tier 1 (en) and tier 2 (fr/es/it/de) are immediate production"
- Example: none yet

### A fault in the check keeps the page

- An error inside one test counts as "no" for that test. An error in the language step leaves the answer of the recipe tests. An error in the whole check keeps the page, reason `gate_error`.
- Code: `crawl/recipe_gate.py:gate_verdict:120` (04NOV), `crawl/a6_fetch.py:_gate_verdict:292` (14DEC)
- Ruling: no ruling found
- Example: none yet

### The check is always enforced

- `pipeline run` and the PO's Chrome refuse pages for real. A counting-only mode and an off switch exist only in the older command `crawl.a6_fetch`.
- Code: `crawl/recipe_gate.py:resolve_gate_mode:90` (04NOV)
- Ruling: no ruling found
- Example: none yet

### Listing pages are saved

- A switch exists to refuse pages kept only for their recipe links. `pipeline run` sets it off, so those pages are saved with the reason `recipe_links`.
- Code: `pipeline/plain.py:download:79` (08DEC)
- Ruling: no ruling found
- Example: none yet

### The Chrome test of a site uses the recipe tests only

- When a site is tested in Chrome on 5 pages, tests 1 to 4 decide whether a page counts. The language is not looked at.
- Code: `pipeline/headless.py:page_counts:46` (06DEC)
- Ruling: PO 05-DEC: "3 of 5, crawl.recipe_gate.is_recipe_html"
- Example: none yet

### Content floor: a site's pages are counted with and without www

- The count is the number of rows in the page table (`state/phase4.db`, `page`) for the site and its `www.` form together. A site with no rows counts 0.
- Code: `pipeline/content_floor.py:load_page_counts:78` (09DEC)
- Ruling: PO 09-DEC, cited for the module: "the bare host and the www. host counted together"
- Example: 40 pages on `split.com` and 20 on `www.split.com` make 60 (`pipeline/tests/test_pipeline_ship6b.py` (09DEC)).

### Content floor: a site needs 50 pages

- A site with 50 or more pages is kept, one with fewer is marked for dropping. `--min-pages` changes the number; below 1 is refused. In refresh, a site under the floor is not checked for new addresses.
- Code: `pipeline/content_floor.py:plan:97` (09DEC)
- Ruling: PO 09-DEC, cited for the module: "at least CONTENT_MIN_PAGES rows"
- Example: `edge.com` with 50 is kept, `below.com` with 49 is dropped (`pipeline/tests/test_pipeline_ship6b.py` (09DEC)).

### Content floor: `drop-tail --apply` deletes the site from the download list

- The site and all its addresses are deleted from `state/crawl-new.db`, whatever its state, including `rejected` and `closed`. Registered pages, recipes and saved files are not touched. `--dry-run` only writes the list.
- Code: `pipeline/content_floor.py:drop_tail:177` (09DEC), `pipeline/content_floor.py:delete_domains:161` (09DEC)
- Ruling: PO rule 5, cited in the module: "whatever its status (rejected and closed included; PO rule 5)"
- Example: `below.com` (`rejected`) and `none.com` (`closed`) are deleted (`pipeline/tests/test_pipeline_ship6b.py` (09DEC)).

### Content floor: without page counts, nothing is dropped

- When `state/phase4.db` or its `page` table is missing, the command stops, so no site is read as having 0 pages. `--apply` also stops while a `pipeline run` or a refresh is writing.
- Code: `pipeline/content_floor.py:open_phase4:53` (09DEC), `pipeline/content_floor.py:writers_idle:140` (09DEC)
- Ruling: no ruling found
- Example: `test_apply_refused_while_a_writer_holds_its_lock` in `pipeline/tests/test_pipeline_ship6b.py` (09DEC).

## Points to check

- A page that begins with an XML line naming its encoding (`<?xml version="1.0" encoding="UTF-8"?>`) is refused as unreadable. The page reader raises an error on that line; this was checked on a one-line sample with the reader alone, not on a real page. How many pages are affected is not known.
- One recipe link is enough to keep a page. Elsewhere in the code a page counts as a listing from 5 such links (`LISTING_LINK_MIN` in `phase3/s4_extract.py` (30SEP)).
- Any page with `ingredient` in a class or id, or in one short text, is kept. That includes a page that is not a recipe, such as a product page with an ingredients tab.
- The languages of test 3c's words are English, French, German, Dutch, Italian, Spanish or Portuguese, and Scandinavian. A page in another language can still pass by tests 1, 2, 3a, 3b and 4.
- Listing pages count as recipe pages in the Chrome test of a site, and as pages in the content floor once registered.
- Test 1 does not find a recipe placed deeper inside a JSON-LD block; test 3a does not look deeper either. The registration step (`phase4/markup_census.py` (05DEC)) searches every level.
- The file's heading says the check and the later extraction "cannot disagree". The extraction step also revises the language with `revise_page_language`, which the check does not call.
- A language is certain when one sample of three reaches 0.95, while the language itself is chosen by majority.
- The content floor counts every row of the page table, including pages with no recipe markup and pages whose file is missing. An address held in two stores counts twice.
- `drop-tail --apply` also removes the row that marks a site as `rejected`. The list `input/rejected-domains.csv` (14DEC) still holds the sites entered there; the enqueue step reads the row, not that list.
- `min_pages_template` in `pipeline/settings.json` (08DEC) is also 50, but the floor does not read it.

## Files read and written

- Read, download check: the page in memory, `input/lid.176.bin` (language detector), `all-recipe-words.csv` (24AUG) (words in an address).
- Written, download check: `state/crawl-new.db` (state, reason and language of the address), `reports/phase4/capture-rejects-v2.csv` (refused pages), `staging/<site>/` (kept pages).
- Read, content floor: `state/phase4.db` (table `page`), `state/crawl-new.db`.
- Written, content floor: `reports/phase4/pipeline-refresh-drop-tail.csv`; with `--apply`, deletions in `state/crawl-new.db`.
