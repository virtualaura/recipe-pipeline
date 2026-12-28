# 07 Line writer: the stored record of each printed line

The recipe from the load and the food record from the capture and leftover pass go in. The stored line comes out: printed text, amount, food or foods, labels and state. It runs twice (`ingredient_json_write_v15.py` (28DEC)): first a check run that writes nothing, then the write.

The amount on the line is read here a second time, by the writer's own copy of the amount reader. That second reading is the one stored when it finds anything.

Traced on the 28 example lines.

## The whole step

Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["Printed line from the load"]) --> B["Food record found by printed line and optional mark (stored_key, ingredient_json_write_v15.py (28DEC))"]
    B --> C["Line cleaned, amount read again (__call__, ingredient_json_write_v15.py (28DEC), extract, ingredient_lines_v15.py (14DEC))"]
    C --> D{"Did the second reading find an amount? (amounts_of, ingredient_json_write_v15.py (28DEC))"}
    D -->|yes| E["Second reading used"]
    D -->|no| F["Reading of the load used"]
    E --> G["Unit compared with the food (unit_from_capture_food, ingredient_json_write_v15.py (28DEC))"]
    F --> G
    G --> H["Lowest and highest number (parse_quantity, quantities_v15.py (14DEC))"]
    H --> I{"Several foods? (build_line, ingredient_json_write_v15.py (28DEC))"}
    I -->|yes| J["Amount per food, if every food has one (item_amounts, item_amounts_v15.py (14DEC))"]
    I -->|no| K["One food written"]
    J --> L["Unit standards set from UNITS.csv (13DEC) (fix_standards, ingredient_json_write_v15.py (28DEC))"]
    K --> L
    L --> M["Checked (check_line, ingredient_json_write_v15.py (28DEC), check_line_v14, ingredient_json_write_v15.py (28DEC))"]
    M --> N(["Stored line"])
    A -. "read from" .-> Q1[("load/recipes.db, table recipes, column ingredients")]:::db
    B -. "looked up in" .-> Q2[("leftover/lines.jsonl")]:::db
    N -. "written back" .-> Q1
    Q1 -. "after the merge" .-> Q3[("state/phase5.db, table recipes, column ingredients")]:::db
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
```

## The ingredient line as JSON: which step fills which key

The column `ingredients` of table `recipes` holds one list per recipe, with one object per printed line, in page order.

- **Template apply** (`state/cc-templates.db`, table `field`, field `ingredients`): `text`, the printed line, and `group`, its heading.
- **Load** (`load/recipes.db`): `text` becomes `raw` and never changes after this. It adds `quantity`, `unit`, `unit_standard`, `amounts`, the second and third amount (`alt_` and `alt2_` with `quantity`, `unit`, `unit_standard`), `group` and `optional`.
- **Capture and leftover pass** (`capture/lines.jsonl`, `leftover/lines.jsonl`): read `raw`, the amount keys and `group`. They add `phrase` (the words around the food), `food` (as printed), `master_food` (the entry of the master lists), `classification`, `classification_2`, `classification_3`, `qualifiers`, `no_food_reason` and `state`. A line with several foods has `foods`, `food_relation` and `structure` instead of one food.
- **Line writer** (`load/recipes.db`, then `state/phase5.db`): reads `raw` again for the amount, takes the food keys from the leftover pass, and adds `raw_clean`, `quantity_min`, `quantity_max`, `food_state` and `line_state` (the `state` of the capture).

`2 cloves garlic, minced` as stored; the keys left out here are empty:

```json
{
  "raw": "2 cloves garlic, minced",
  "quantity": "2", "quantity_min": 2, "quantity_max": 2,
  "unit": "cloves", "unit_standard": "clove",
  "optional": false,
  "phrase": "garlic", "food": "garlic",
  "qualifiers": [{"word": "minced"}],
  "master_food": "garlic", "classification": "VEGGIES:ROOT:GARLIC",
  "food_state": "approved", "line_state": "approved"
}
```

## Paths per kind of line

### One food with an amount

Real line: `1-1/2 cups all-purpose flour`

```mermaid
flowchart TD
    A(["1-1/2 cups all-purpose flour"]) --> B["Read again: 1 1/2, cups (extract, ingredient_lines_v15.py (14DEC))"]
    B --> C["As a number: 1.5 to 1.5 (parse_quantity, quantities_v15.py (14DEC))"]
    C --> D(["quantity 1 1/2, unit cups, standard cup, food all-purpose flour"])
```

### A line in quotation marks, with or

Real line: `"1 can or carton of tomato sauce"`

```mermaid
flowchart TD
    A(["Line in quotation marks"]) --> B["Quotation marks off first (clean_raw, raw_clean_v15.py (19DEC))"]
    B --> C["1 and can stand at the start (split, lines_v15.py (14DEC))"]
    C --> D(["quantity 1, unit can; the load had found none"])
```

### Several foods with one amount

Real line: `"1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices"`

```mermaid
flowchart TD
    A(["Three foods"]) --> B{"Has every food an amount right before it? (item_amounts, item_amounts_v15.py (14DEC))"}
    B -->|"no"| C(["1 cup stays on the line; the three foods have no amount"])
    B -->|yes| D(["Each food gets its amount; the line has none"])
```

### No amount

Real line: `Salt and pepper to taste`

```mermaid
flowchart TD
    A(["No amount in either reading"]) --> B(["Quantity and unit empty; foods as captured"])
```

### Heading

Real line: `Olive oil`

```mermaid
flowchart TD
    A(["Record says heading"]) --> B(["Printed line stored; phrase, food and master food empty; reason: heading"])
```

## Rules, in the order they run

### 1. The food record is found by the printed line

- Printed line plus optional mark; on boarshead.com `Header,` lines also the site. A line without a record stops the run.
- Code: `phase5/ingredient_json_write_v15.py:stored_key:189` (28DEC), `phase5/ingredient_json_write_v15.py:line_of:309` (28DEC), `phase5/optional_line_key_v15.py:line_key:23` (14DEC)
- Ruling: no ruling found
- Example: every line of the 28 found its record

### 2. The amount is read again on the cleaned line

- The site rule comes first, then the cleaning, which keeps the degree sign, so that `111° C` is not 111 cups. The steps of the reading are those described in `docs/flow-map/04-load.md` (28DEC).
- Code: `phase5/ingredient_json_write_v15.py:__call__:113` (28DEC), `phase5/line_rules_v15.py:apply:100` (14DEC), `phase5/line_rules_v15.py:domains:91` (14DEC), `phase5/raw_clean_v15.py:clean_raw:104` (19DEC), `phase5/ingredient_lines_v15.py:extract:817` (14DEC)
- Ruling: PO 22 Nov for one amount reader; 19 Dec for the cleaned line
- Example: `"1 1/2 tablespoons English Worcestershire sauce"`: the load read nothing because of the quotation mark; the writer reads `1 1/2`, `tablespoons`
- The writer's own copies of the amount reader's functions:
  - cutting the line: `phase5/ingredient_lines_v15.py:_furniture:638` (14DEC), `phase5/lines_v15.py:reorder:128` (14DEC), `phase5/ingredient_lines_v15.py:gate:95` (14DEC), `phase5/ingredient_lines_v15.py:cut:154` (14DEC), `phase5/lines_v15.py:clean:109` (14DEC), `phase5/lines_v15.py:split:172` (14DEC), `phase5/lines_v15.py:take_optional:343` (14DEC)
  - readers in turn: `phase5/ingredient_lines_v15.py:_extract_core:654` (14DEC), `phase5/ingredient_lines_v15.py:_b7_reading:546` (14DEC), `phase5/ingredient_lines_v15.py:_finish_reading:581` (14DEC), `phase5/ingredient_lines_v15.py:scan_fallback:424` (14DEC), `phase5/ingredient_lines_v15.py:one_food_reading:505` (14DEC), `phase5/lines_v15.py:parse:391` (14DEC)
  - lists and pairs: `phase5/ingredient_lines_v15.py:many_foods:232` (14DEC), `phase5/ingredient_lines_v15.py:scan_list:290` (14DEC), `phase5/ingredient_lines_v15.py:two_foods:185` (14DEC), `phase5/ingredient_lines_v15.py:count_ending:348` (14DEC), `phase5/lines_v15.py:shared_ending:327` (14DEC)
  - one food: `phase5/ingredient_lines_v15.py:join_descriptors:337` (14DEC), `phase5/ingredient_lines_v15.py:count_compound:407` (14DEC), `phase5/ingredient_lines_v15.py:uncovered:268` (14DEC), `phase5/ingredient_lines_v15.py:is_app:181` (14DEC), `phase5/ingredient_lines_v15.py:_kept_stays:401` (14DEC), `phase5/helper_lists.py:kept_before_hit:404` (12DEC), `phase5/ingredient_lines_v15.py:purpose_off:152` (14DEC), `phase5/ingredient_lines_v15.py:unit_after_food:526` (14DEC), `phase5/ingredient_lines_v15.py:_bad_food_words:538` (14DEC), `phase5/lines_v15.py:known_as:281` (14DEC), `phase5/lines_v15.py:lookup_clean:378` (14DEC), `phase5/lines_v15.py:restore_lead:313` (14DEC), `phase5/lines_v15.py:strip_brand:367` (14DEC), `phase5/lines_v15.py:app_foods:295` (14DEC), `phase5/lines_v15.py:approved_foods:308` (14DEC), `phase5/rule_score_v15.py:brand_whole_food:60` (14DEC)
  - amounts: `phase5/ingredient_lines_v15.py:amount_of:496` (14DEC), `phase5/ingredient_lines_v15.py:line_amount:475` (14DEC), `phase5/ingredient_lines_v15.py:amount_shape:767` (14DEC), `phase5/ingredient_lines_v15.py:_units:762` (14DEC)
  - finding foods in the text: `phase5/rule_score_v15.py:foods_on_line:205` (14DEC), `phase5/rule_score_v15.py:and_terms:87` (14DEC), `phase5/rule_score_v15.py:head_food:163` (14DEC), `phase5/rule_score_v15.py:scan:112` (14DEC), `phase5/rule_score_v15.py:touching:105` (14DEC), `phase5/rule_score_v15.py:at:125` (14DEC), `phase5/rule_score_v15.py:__init__:97` (14DEC), `phase5/phrase_scan_v15.py:match_all:135` (14DEC), `phase5/phrase_scan_v15.py:tokenise:66` (14DEC), `phase5/phrase_scan_v15.py:runs:100` (14DEC), `phase5/phrase_scan_v15.py:labels:95` (14DEC), `phase5/phrase_scan_v15.py:norm:55` (14DEC), `phase5/phrase_scan_v15.py:fold:44` (14DEC)

### 3. Where the two amount readings differ

- The copy in the writer has the same steps as the one in the load, with other word lists:
  - units come from `UNITS.csv` (13DEC); in the load from a list in the code;
  - known foods come from the master lists; in the load from the approved foods in `state/recipes.db`;
  - several lists of refused words are empty in the writer, so fewer lines are refused;
  - the line is cleaned first in the writer, not in the load;
  - "round" is a unit only when "of" follows.
- Code: `phase5/ingredient_json_write_v15.py:setup:126` (28DEC), `phase5/ingredient_lines_v15.py:extract:817` (14DEC), `phase5/ingredient_lines_v2.py:extract:789` (25NOV)
- Ruling: #619, PO 14 Dec (lists from files); PO 8 Dec ("round"); PO 12 Dec (words that are no food)
- Example: `"1 can or carton of tomato sauce"`: load none, writer `1 can`

### 4. All amounts of a line come from one reading

- When the second reading finds any amount, all amount fields come from it; otherwise all come from the load. The two are never mixed.
- Code: `phase5/ingredient_json_write_v15.py:amounts_of:145` (28DEC)
- Ruling: no ruling found (#537, #546)
- Example: the Worcestershire line above

### 5. The unit is a printed word outside the food

- One-food lines only. When the unit word is also the last word of the food and is printed once, it is removed as unit. When there is a quantity but no unit, and a count word stands directly behind the food, it becomes the unit.
- Code: `phase5/ingredient_json_write_v15.py:unit_from_capture_food:156` (28DEC), `phase5/ingredient_json_write_v15.py:is_count_word:152` (28DEC)
- Ruling: PO 7 Dec
- Example: none of the 28 lines changed here

### 6. Quantity as a number

- Lowest and highest are stored beside the printed quantity.
- Code: `phase5/quantities_v15.py:parse_quantity:79` (14DEC)
- Ruling: no ruling found
- Example: `1-1/2 cups all-purpose flour` → 1.5 and 1.5

### 7. An amount for each food only when every food has one

- On a line with several foods the text before each food is read as an amount. When all foods have one, each food gets its own and the line has none. When one is missing, the amount stays on the line, and the foods have none.
- Code: `phase5/item_amounts_v15.py:item_amounts:55` (14DEC), `phase5/item_amounts_v15.py:_parts:30` (14DEC), `phase5/item_amounts_v15.py:_amount:46` (14DEC)
- Ruling: PO 25 Nov (#541): "try to run this where the phrases …"
- Example: `"1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices"` → `1 cup` on the line; `1` pineapple and `4` ham slices are not stored as amounts

### 8. A line without a food keeps only its printed text

- For a heading or a pointer the phrase, the food and the master food are emptied; the reason is stored. The line itself stays in the recipe.
- Code: `phase5/ingredient_json_write_v15.py:build_line:195` (28DEC), `phase5/ingredient_json_write_v15.py:build_item:138` (28DEC), `phase5/ingredient_json_write_v15.py:nn:83` (28DEC)
- Ruling: no ruling found
- Example: `Olive oil` → reason `heading`

### 9. The standard of every unit is set from the unit list

- Code: `phase5/ingredient_json_write_v15.py:fix_standards:176` (28DEC), `phase5/ingredient_json_write_v15.py:table:88` (28DEC)
- Ruling: PO 7 Dec
- Example: `tablespoons` → `tbsp`

### 10. Every line is checked before anything is written

- The checks: right fields, no empty texts, a valid state, the unit standard equals the list, all labels of the master food are there, salt words are in the food, and the optional mark equals the rule. The capture and the writer must have read the same master files. One failure stops the run.
- Code: `phase5/ingredient_json_write_v15.py:check_line:227` (28DEC), `phase5/ingredient_json_write_v15.py:check_line_v14:248` (28DEC), `phase5/ingredient_json_write_v15.py:_labels:244` (28DEC), `phase5/ingredient_json_write_v15.py:masters_rows_differ:274` (28DEC), `phase5/ingredient_json_write_v15.py:dry_run:317` (28DEC)
- Ruling: JSON SSOT section 2 is cited; no PO ruling found
- Example: 0 failures in the check run of the example addresses (`work/flow-map/examples/p0/dry/summary.csv`)

### 11. The write equals the check run

- A recipe is written only when its lines are identical to those of the check run. The number of approved, unknown, rejected, pending and heading lines is stored with the recipe.
- Code: `phase5/ingredient_json_write_v15.py:write:471` (28DEC), `phase5/line_state_v15.py:heading_lines:21` (15DEC)
- Ruling: 15 Dec (PO) for the count of headings
- Example: `https://www.simplydesigning.net/crispy-chicken-wrap/` is held at the push for its share of headings

## Points to check

- **Lines that start with U+0002** have no amount in the second reading either: `[U+0002][U+0002] 1 teaspoon chopped fresh thyme leaves` is stored without quantity and unit. Without the two characters the reader gives `1`, `teaspoon` (`docs/flow-map/control-characters.csv` (27DEC)).
- **`1 lemon, zested and juiced`**: the quantity 1 is on the line; the two foods, zest and juice, have none.
- **`(1) Tyson® Crispy Chicken Strip, heated according to package directions`**: the number in brackets is not read as a quantity.
- **`1 can or carton`**: the unit stored is `can`; "carton" is only in the printed line.

## Files read and written

- Read: `load/recipes.db`, `leftover/lines.jsonl`, `leftover/recipes.tsv`, `UNITS.csv` (13DEC), `QUALIFIERS.csv` (14DEC), `OPTIONAL-WORDS.csv` (11DEC), the master lists.
- Written: the line records and counts in `load/recipes.db`; `dry/` and `write/` in the work folder, with `summary.csv` and `problems.csv`.
