# 04 Load: from the page's fields to a first recipe record

The template results of one page go in. A recipe record comes out, with its printed ingredient lines, a first reading of the amount on each line, and the language. `python -m pipeline records` starts it as `phase5/loader_v2.py` (26NOV).

The printed line is stored as `raw` and is never changed. The loader also guesses the food while it looks for the amount; that guess is dropped, only the amount and unit are kept. The food is read later, in the capture.

Traced on the 28 example lines, except the language step and the page skips, which are read from the code.

## The whole step

Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["One page: fields and printed lines"]) --> B{"Is the page to be loaded? (read_pages, loader_v2.py (26NOV))"}
    B -->|no| X["Skipped, with a reason"]
    B -->|yes| C["Next printed line"]
    C --> D{"Does it look like a heading? (is_heading, line_heading.py (06DEC))"}
    D -->|yes| E["Noted as a heading; the line stays in the recipe, and is not used for the language"]
    D -->|no| F["Used for the language"]
    E --> G["Site rule, if the site has one (apply, line_rules_v2.py (22NOV))"]
    F --> G
    G --> H["Amount and unit read (extract, ingredient_lines_v2.py (25NOV))"]
    H --> I{"More lines?"}
    I -->|yes| C
    I -->|no| J["Language decided from name, lines and method (label_for, recipe_language.py (25NOV))"]
    J --> O["Name, author, servings, times, image, category and date copied (read_pages, loader_v2.py (26NOV))"]
    O --> K(["Recipe record with raw lines, amounts, language and the other fields"])
    A -. "read from" .-> Q1[("state/cc-templates.db, table field")]:::db
    X -.-> Q2[("load/recipes.db, table load_skip")]:::db
    O -. "date, time ranges, category terms" .-> Q3[("state/phase4.db, table page")]:::db
    O -. "date, only when the page has none" .-> Q4[("state/legacy-join.db, table recipe")]:::db
    K -.-> Q5[("load/recipes.db, tables recipes and recipe_processing")]:::db
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
```

## Paths per kind of line

### A plain amount line

Real line: `1-1/2 cups all-purpose flour`

```mermaid
flowchart TD
    A(["1-1/2 cups all-purpose flour"]) --> B["Characters tidied: 1-1/2 becomes 1 1/2 (clean, phase5/lines.py (25NOV))"]
    B --> C["Cut into quantity, unit and rest (split, phase5/lines.py (25NOV))"]
    C --> D["Unit gets its standard form: cups is cup (std_unit, units.py (14DEC))"]
    D --> E(["quantity 1 1/2, unit cups, standard cup"])
```

### A count word before the food, and a comma

Real line: `2 cloves garlic, minced`

```mermaid
flowchart TD
    A(["2 cloves garlic, minced"]) --> B["Everything after the first comma is set apart (split, phase5/lines.py (25NOV))"]
    B --> C{"Is the word after the number a unit? (split, phase5/lines.py (25NOV))"}
    C -->|"yes: cloves"| D(["quantity 2, unit cloves, standard clove"])
    C -->|no| E(["quantity only, as for 2 eggs"])
```

### A sum, or a range with the unit printed twice

No example line of this kind was traced. The function was reached, and answered "neither", for the 28 lines.

```mermaid
flowchart TD
    A(["Printed line"]) --> B{"Starts with amounts joined by plus, + or and? (amount_shape, ingredient_lines_v2.py (25NOV))"}
    B -->|yes| C(["Each part kept in the list amounts; no single quantity"])
    B -->|no| D{"Range with the same unit twice? (amount_shape, ingredient_lines_v2.py (25NOV))"}
    D -->|yes| E(["quantity: first to second, one unit"])
    D -->|no| F(["The reading of the plain path stands"])
```

### An "or" or "and" line

Real line: `"1 can or carton of tomato sauce"`

```mermaid
flowchart TD
    A(["1 can or carton of tomato sauce, printed in quotation marks"]) --> B["Cut at or, before the amount is known (split, phase5/lines.py (25NOV))"]
    B --> C["Two parts: 1 can / carton of tomato sauce"]
    C --> D{"Is each part a known food? (parse, phase5/lines.py (25NOV))"}
    D -->|no| E["Last reader looks for foods on the whole line (one_food_reading, ingredient_lines_v2.py (25NOV))"]
    E --> F(["No quantity, no unit at this step"])
```

### A line with no amount

Real line: `Olive oil`

```mermaid
flowchart TD
    A(["Olive oil"]) --> B["No number at the start (split, phase5/lines.py (25NOV))"]
    B --> C["Line pattern tried once more for an amount (line_amount, ingredient_lines_v2.py (25NOV))"]
    C --> D(["No quantity, no unit"])
```

### A line under an optional heading

Real line: `1/2 cup powdered sugar`, printed under `Glaze: (Optional)`

```mermaid
flowchart TD
    A(["1/2 cup powdered sugar"]) --> B["Amount read as on a plain line (split, phase5/lines.py (25NOV))"]
    B --> C{"Word optional on the line or in its heading? (extract, ingredient_lines_v2.py (25NOV))"}
    C -->|yes| D(["1/2 cup, marked optional; the mark is decided again later"])
```

## Rules, in the order they run

### 1. A page that must not be loaded is skipped with a reason

- In this order: the site or address is on the rejected list; the page is not pushable; the last address check did not fetch it; the address leads to a different address; the address was left out when spellings were compared; another spelling is already loaded; the page has no template result.
- Code: `phase5/loader_v2.py:read_pages:225` (26NOV)
- Ruling: PO 5-NOV for the rejected list; P5-R40, P5-R42 and P5-R36 for the address rules. Part B `no-redirected-urls` and `out-of-scope-domains`, matched by reading, not named in the code
- Example: read from the code, not traced

### 2. A heading is noted, and stays in the recipe

- A line such as `For the sauce:`, a yield note, a site warning, an amount alone or a separator is listed as a heading. It stays among the printed lines, but is not used to decide the language.
- Code: `phase5/line_heading.py:is_heading:65` (06DEC)
- Ruling: "PO 20-OCT: listed in recipe_processing; the line stays"
- Example: none of the 28 lines answered yes

### 3. Two sites have their own line rule

- recipecialist.com: a label before the line is removed for the reading (`Self Raising Flour: 275g self-raising flour`). vivachefs.com: `Onion 1 Count` is read as `1 Onion`. The stored printed line does not change.
- Code: `phase5/line_rules_v2.py:apply:82` (22NOV)
- Ruling: PO 20-OCT for the label; #97 for the count
- Example: both lines are quoted from `input/masters/helper-files/SITE-RULES.csv` (10DEC); no example line is from these sites

### 4. List marks, shop text and symbols are removed for the reading

- Bullets, checkboxes, `Add to Cart` texts and web codes for characters are taken out of the reading copy.
- Code: `phase5/ingredient_lines_v2.py:_furniture:611` (25NOV)
- Ruling: PO 21-OCT ("furniture")
- Example: no example line changed here

### 5. An amount printed after the food is moved to the front

- `brown sugar: 1/4 cup` is read as `1/4 cup brown sugar`. `1, tbsp, Parsley` is read as `1 tbsp Parsley`.
- Code: `phase5/lines.py:reorder:127` (25NOV)
- Ruling: no ruling found (the comment says "PO overnight")
- Example: lines quoted from the code comments

### 6. Some words decide first what part of the line is read

- "plus": the text before it is read, or the whole line as an "and" line when a second food follows. "each:": the list after it is read as foods. A label such as `Garnish:` is removed. `Zest of 1 lemon` is read as `1 lemon`. Text after "such as" is set aside. A line that ends in a colon and has no amount is not read.
- Code: `phase5/ingredient_lines_v2.py:gate:69` (25NOV)
- Ruling: PO 21-OCT for "plus" with a second food, for "The juice of" and for amounts in brackets
- Example: no example line changed here

### 7. Characters are tidied before the split

- `1-1/2` becomes `1 1/2`; `cup(s)` becomes `cups`; `30g/1oz` becomes `30g (1oz)`; a translation in brackets in another script is dropped; invisible characters are dropped. The control character U+0002 is not one of them.
- Code: `phase5/lines.py:clean:108` (25NOV)
- Ruling: no ruling found
- Example: `1-1/2 cups all-purpose flour` → `1 1/2 cups all-purpose flour`

### 8. The line is cut into quantity, unit and the rest

- Quantity and unit are read at the start of the line. Text after the first comma or bracket is set aside. Words such as "to taste", "for serving" and "chopped" are set aside too. A phrase with one "and" or "or" gives two parts; a phrase with more gives no reading here.
- Code: `phase5/lines.py:split:181` (25NOV)
- Ruling: PO 17-OCT for `12-ounce can coconut milk`; PO 25-SEP for the words after the food
- Example: `2 cloves garlic, minced` → quantity `2`, unit `cloves`, words `garlic`, rest `minced`

### 9. Order effect: the "or" is cut before the amount is known

- On an "or" line the text left of "or" is one part and the text right of it another. When the parts are no foods, the first reading gives no amount.
- Code: `phase5/lines.py:split:181` (25NOV)
- Ruling: no ruling found
- Example: `"1 can or carton of tomato sauce"` → parts `"1 can` and `carton of tomato sauce"`, no quantity. The line writer later reads `1` and `can` from the same line without its quotation marks (`docs/flow-map/07-line-writer.md` (27DEC))

### 10. A named product is taken whole

- A phrase with ® or ™, or with two or more capitalised words, is taken as one name before any other reader looks at it. The approved food after the brand is then looked for. This guess of the food is dropped at the end; only its effect on the amount remains.
- Code: `phase5/rule_score.py:brand_whole_food:70` (22OCT), `phase5/lines.py:strip_brand:401` (25NOV), `phase5/lines.py:lookup_clean:417` (25NOV)
- Ruling: PO 22-OCT ("any brand With Caps"); PO 02-NOV for `Roland® Olive Oil`
- Example: `1 envelope Lipton® Recipe Secrets® Onion Soup Mix` → `1`, `envelope`

### 11. The readers are tried in turn

- First a list of three or more foods, then one or two foods, then the scan for approved phrases, then the last reader, then the bare phrase. A later reader runs only when the earlier ones gave nothing. For the stored result this matters in one way: the amount found by the reader that succeeds is the one kept.
- Code: `phase5/ingredient_lines_v2.py:_extract_core:627` (25NOV), `phase5/ingredient_lines_v2.py:_b7_reading:516` (25NOV), `phase5/ingredient_lines_v2.py:_finish_reading:552` (25NOV), `phase5/ingredient_lines_v2.py:scan_fallback:392` (25NOV), `phase5/ingredient_lines_v2.py:one_food_reading:474` (25NOV)
- Ruling: P5-R69; PO 20-OCT for the scan
- Example: `Salt and pepper to taste` is read by the reader for two foods; `"1 can or carton of tomato sauce"` reaches the last reader
- Functions these readers call:
  - lists and pairs of foods: `phase5/ingredient_lines_v2.py:many_foods:208` (25NOV), `phase5/ingredient_lines_v2.py:scan_list:272` (25NOV), `phase5/ingredient_lines_v2.py:two_foods:161` (25NOV), `phase5/ingredient_lines_v2.py:or_alternatives:344` (25NOV), `phase5/lines.py:shared_ending:333` (25NOV), `phase5/ingredient_lines_v2.py:count_ending:331` (25NOV)
  - one food: `phase5/lines.py:parse:438` (25NOV), `phase5/lines.py:known_as:283` (25NOV), `phase5/lines.py:restore_lead:319` (25NOV), `phase5/ingredient_lines_v2.py:join_descriptors:320` (25NOV), `phase5/ingredient_lines_v2.py:count_compound:373` (25NOV), `phase5/ingredient_lines_v2.py:uncovered:249` (25NOV), `phase5/ingredient_lines_v2.py:is_app:157` (25NOV)
  - refusals: `phase5/ingredient_lines_v2.py:_bad_food_words:508` (25NOV), `phase5/ingredient_lines_v2.py:_likely_typo_phrase:574` (25NOV) (PO 22-OCT)
  - approved foods and phrases: `phase5/lines.py:app_foods:296` (25NOV), `phase5/lines.py:approved_foods:309` (25NOV), `phase5/food_counts.py:counts:40` (20OCT), `phase5/rule_score.py:foods_on_line:231` (22OCT), `phase5/rule_score.py:and_terms:97` (22OCT), `phase5/rule_score.py:head_food:183` (22OCT), `phase5/rule_score.py:scan:122` (22OCT), `phase5/rule_score.py:touching:115` (22OCT), `phase5/rule_score.py:at:135` (22OCT), `phase5/rule_score.py:__init__:107` (22OCT)
  - text comparison: `phase5/phrase_scan.py:match_all:132` (21DEC), `phase5/phrase_scan.py:tokenise:61` (21DEC), `phase5/phrase_scan.py:runs:95` (21DEC), `phase5/phrase_scan.py:labels:90` (21DEC), `phase5/phrase_scan.py:norm:50` (21DEC), `phase5/phrase_scan.py:fold:39` (21DEC), `phase5/foodname.py:base:40` (20OCT), `phase5/foodname.py:singular:25` (20OCT)

### 12. A count word after the food can become the unit

- `2 thyme sprigs` is read as 2, sprigs, thyme: only with a number, without another unit, and when the rest is an approved food.
- Code: `phase5/ingredient_lines_v2.py:unit_after_food:496` (25NOV); words such as "for cooking" are taken off before it: `phase5/ingredient_lines_v2.py:purpose_off:126` (25NOV), `phase5/ingredient_lines_v2.py:cut:128` (25NOV)
- Ruling: PO 20-OCT, P5-R63 ("sprigs is a measurement like cup or kg")
- Example: line quoted from the code

### 13. The amount is taken even when the food words fail

- When the split gave no amount, the pattern at the start of the line is tried alone. It is not used on a "plus" line, nor when another number stands later on the line.
- Code: `phase5/ingredient_lines_v2.py:amount_of:465` (25NOV), `phase5/ingredient_lines_v2.py:line_amount:444` (25NOV)
- Ruling: no ruling found (#546)
- Example: no example line got its amount only here

### 14. A sum has no single quantity

- `1/4 cup plus 2 Tbsp. olive oil`: both amounts are kept in a list, and the quantity and unit of the line stay empty. `1/3 cup to 1/2 cup agave`: quantity `1/3 to 1/2`, unit cup.
- Code: `phase5/ingredient_lines_v2.py:amount_shape:743` (25NOV), `phase5/ingredient_lines_v2.py:_units:738` (25NOV), `phase5/ingredient_lines_v2.py:extract:789` (25NOV)
- Ruling: no ruling found (#541)
- Example: lines quoted from the code

### 15. "optional" is taken off the words and marked

- The word is removed from the text set aside, and the line is marked. The capture and the line writer decide the mark again from the printed line and its heading; that later answer is stored.
- Code: `phase5/lines.py:take_optional:349` (25NOV)
- Ruling: no ruling found
- Example: `"Salt (optional)"` → optional

### 16. Only the amount goes on

- Of everything read, the loader passes on the printed line, its heading, the quantities, the units and the optional mark. The same text under the same heading is read once and reused.
- Code: `phase5/loader_v2.py:read_line:208` (26NOV)
- Ruling: P5-R61 for the amount; amounts come from the printed line only (PO 20 Dec, #653), matched by reading, not named in the code
- Example: `2 large eggs` → quantity `2`

### 17. The language is decided from the recipe's own text

Read from the code, not traced.

- The label starts as the one stored with the address, or English when there is none. Then, in this order:
  - epicurious.com is always English;
  - an address on the hand-reviewed list takes the language written there;
  - each line and the method text is compared with word lists. Text in brackets is ignored. A foreign word makes a line foreign; an English food or unit makes it English. With more foreign than English lines the recipe gets the foreign language; with at least one English line otherwise, English;
  - with neither, the script of the letters decides, then letters such as ä or ø give no answer, then a language program guesses.
- When there is no answer, the starting label stays. It can therefore be English for a recipe nobody recognised.
- Code: `phase5/recipe_language.py:label_for:225` (25NOV), `phase5/recipe_language.py:classify:234` (25NOV)
- Ruling: PO 5 Nov ("this site publishes English only"); PO 26 Nov (the 63-site list is not used, "the text decides")
- Example: none traced (#665)

### 18. The other recipe fields are copied from the template results

Read from the code, not traced.

- Only a field with the state `captured` in `state/cc-templates.db`, table `field`, is copied. Each goes to the column of the same name in table `recipes`, unless named otherwise:
  - `recipe_name`; `image_url`, `image_alt`, `image_credit`; `author_name`; `recipe_source`; `recipe_book`; `recipe_cuisine`;
  - servings: the printed text in `servings_text`, its numbers in `servings_min` and `servings_max`;
  - `prep_time`, `cook_time`, `additional_time`, `total_time`, in minutes. A printed range takes the JSON-LD time. The sum goes to `total_time_calculated` when both preparation and cooking time are there and the cooking time is not from JSON-LD;
  - `recipe_category` and `meal_type`: terms of the template and of JSON-LD together, kept only when they are on the course or meal list.
- `source_name` comes from the old database, else it is the site's address.
- How each value was found is kept in table `recipe_processing`, column `template_fields`.
- Code: `phase5/loader_v2.py:read_pages:225` (26NOV)
- Ruling: P5-R46 (a time range takes JSON-LD); P5-R48 and P5-R49 (category and meal terms)
- Example: none traced

### 19. The publication date comes from JSON-LD, else from the old database

Read from the code, not traced.

- `date_published` is the day the site says it published the recipe. The first source is JSON-LD, saved when the page was registered (`state/phase4.db`, table `page`, column `ld_published`). When it is empty, the date stored for the same address in `state/legacy-join.db` is used. With neither, it stays empty. A date that is only printed on the page is not read.
- Code: `phase5/loader_v2.py:read_pages:225` (26NOV), `phase5/loader_v2.py:date_only:180` (26NOV)
- Ruling: PO, 28 December: the call to the old database is not likely what is wanted, and will not be needed in any pipeline that captures new recipes.
- Example: none traced

## Points to check

- **The date from the old database** (PO, 28 December) is to be removed from the flow for new recipes. v0.1 changes no results, so it is a v1 item (#670). The same lookup in `state/legacy-join.db` also gives `source_name`, the starting language and the origin of the address; the PO's remark was about the date.

- **Two control characters at the start of a line hide the amount.** The lines from kellerfamilyfavorites.com start with the invisible character U+0002, printed twice.
  - `[U+0002][U+0002] 2 to 3 pounds chicken pieces` is stored without quantity and unit. `[U+0002][U+0002] 1 small onion, minced` is stored without quantity.
  - Checked with `tools/flow_map_control_characters.py` (27DEC), which reads each line with and without the two characters: without them the same lines give `2 to 3 pounds` and `1`. All eight lines tested are in `docs/flow-map/control-characters.csv` (27DEC).
- **A Korean recipe with the label English.** The first example line, `(마리브리자드)민트시럽_700ml*6ea/box 20ml`, belongs to a recipe the pipeline labels English. The page title is Korean.

## Files read and written

- Read: `pushable-pages.csv`; the template results database; `state/phase4.db`; `verify.db`; `join.db`; `state/recipes.db` (approved foods); `state/phase5.db` (how often a food was written, and known ids); `input/food-lists/`.
- Written: `load/recipes.db` in the work folder, with the tables `recipes`, `recipe_processing` and `load_skip`.
