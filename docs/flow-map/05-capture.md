# 05 Capture: which food does the printed line name

A printed line with its first amount reading goes in. One record comes out: the food as printed, the entry of the master lists it belongs to, its labels, the qualifiers, and a state. `python -m pipeline records` starts it for the English recipes of each part (`CC__capture_v3_15.py` (14DEC), which runs `CC__capture_body_v3_15.py` (15DEC)).

The states: **approved** (the food has a master entry, or the line is a heading), **unknown** (no entry), **pending** (an and/or line not yet in `AND-OR-PHRASES.csv` (04DEC)), **reject** (the entry is on a non-food list).

Traced on the 28 example lines. Every step of each line is in `docs/flow-map/examples.md` (27DEC).

## The whole step

Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["Printed line, amount from the load"]) --> B["Optional or not, from the line and its heading (line_optional, line_optional_v15.py (14DEC))"]
    B --> C["Cleaned for reading; such as examples dropped (clean_raw, raw_clean_v15.py (19DEC), strip_such_as, CC__capture_body_v3_15.py (15DEC))"]
    C --> D{"Heading by its words or by a site rule? (is_heading, line_heading_v15.py (14DEC), site_heading_match, helper_lists.py (12DEC))"}
    D -->|yes| H(["Heading, no food"])
    D -->|no| E{"No amount from the load, and none of the seven exceptions? (no_amount, CC__capture_body_v3_15.py (15DEC))"}
    E -->|yes| H
    E -->|no| F{"Starts like an instruction? (line_start_ignore, CC__capture_body_v3_15.py (15DEC))"}
    F -->|yes| H
    F -->|no| G{"and, or, &, + or / outside brackets? (build_core, CC__capture_body_v3_15.py (15DEC))"}
    G -->|yes| I{"Line in AND-OR-PHRASES.csv (04DEC)?"}
    I -->|no| P(["Pending"])
    I -->|yes| J["Each food phrase of the file read on its own (read_phrase, CC__capture_body_v3_15.py (15DEC))"]
    G -->|no| K["Text around a colon chosen (colon_pick, CC__capture_body_v3_15.py (15DEC))"]
    K --> L["The whole line read as one phrase (read_phrase, CC__capture_body_v3_15.py (15DEC))"]
    J --> M["Amount off, comma cut, food looked up (item_of, CC__capture_body_v3_15.py (15DEC), match_food, CC__capture_body_v3_15.py (15DEC))"]
    L --> M
    M --> N["State of each food, then of the line (food_state, line_state_v15.py (15DEC), combine, line_state_v15.py (15DEC))"]
    N --> O(["Record of the line"])
    A -. "read from" .-> Q1[("load/recipes.db, table recipes, column ingredients")]:::db
    O -.-> Q2[("capture/lines.jsonl")]:::db
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
```

## Paths per kind of line

### Non-Latin text

Real lines: `Salt (नमक) – to taste`, and `(마리브리자드)민트시럽_700ml*6ea/box 20ml`

```mermaid
flowchart TD
    A(["Line with letters of another script"]) --> B{"and/or sign outside brackets?"}
    B -->|"yes: / in ea/box"| C{"In AND-OR-PHRASES.csv (04DEC)?"}
    C -->|no| D(["Pending: not read further"])
    B -->|no| E["Text in brackets taken off (read_phrase, CC__capture_body_v3_15.py (15DEC))"]
    E --> F["Cut at the dash (item_of, CC__capture_body_v3_15.py (15DEC))"]
    F --> G{"Is a non-Latin letter left in the phrase? (non_latin_reason, CC__capture_body_v3_15.py (15DEC))"}
    G -->|"no: Salt"| I(["Food Salt"])
    G -->|yes| J(["Unknown, and listed in NON-LATIN.csv"])
```

### Heading

Real lines: `Olive oil`, and `[U+0002][U+0002] Cayenne, salt & pepper to taste`

```mermaid
flowchart TD
    A(["Olive oil"]) --> B{"Heading words, or a colon at the end? (is_heading, line_heading_v15.py (14DEC))"}
    B -->|no| C{"Quantity or unit from the load? (no_amount, CC__capture_body_v3_15.py (15DEC))"}
    C -->|none| D{"Any sign of an amount, or only salt and pepper? (seven checks)"}
    D -->|no| E(["Heading, approved, no food stored"])
```

### Brand

Real line: `1 envelope Lipton® Recipe Secrets® Onion Soup Mix`

```mermaid
flowchart TD
    A(["Phrase with ® or ™"]) --> B{"Whole phrase in the master lists? (match_food, CC__capture_body_v3_15.py (15DEC))"}
    B -->|"yes: Lipton"| C(["That entry: JUNK"])
    B -->|no| D["Name split into brand and the words after it (split_brand, brand_split_v15.py (14DEC))"]
    D --> E{"PO decision for this product: WHOLE?"}
    E -->|yes| F["Looked up as one product name; else brand on JUNK-BRANDS.csv (10DEC) is JUNK"]
    E -->|no| G["Longest master food in the words after the brand (longest_run, CC__capture_body_v3_15.py (15DEC))"]
    G --> H(["Tyson® Crispy Chicken Strip: chicken"])
```

### Optional

Real lines: `"Salt (optional)"`, and `1/2 cup powdered sugar` under `Glaze: (Optional)`

```mermaid
flowchart TD
    A(["Line"]) --> B{"Optional on the line or in its heading? (optional_reason, line_optional_v15.py (14DEC))"}
    B -->|yes| C["Marked optional first, before anything can end the reading"]
    C --> D["The word optional is left out of the phrase (read_phrase, CC__capture_body_v3_15.py (15DEC))"]
    D --> E["Read like any other line"]
    B -->|no| E
```

### And / or after a comma

Real line: `"1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices"`

```mermaid
flowchart TD
    A(["Line with a comma and an or"]) --> B["and/or is looked for before any comma is cut (build_core, CC__capture_body_v3_15.py (15DEC))"]
    B --> C["Phrases taken from AND-OR-PHRASES.csv (04DEC): grated cheddar cheese / pineapple / ham slices"]
    C --> D["Each phrase looked up on its own (read_phrase, CC__capture_body_v3_15.py (15DEC), match_food, CC__capture_body_v3_15.py (15DEC))"]
    D --> E{"Can the written structure 1 AND (2 OR 3) be read? (structure_ok, CC__capture_body_v3_15.py (15DEC))"}
    E -->|yes| F(["Three foods, line approved"])
    E -->|no| G(["Unknown, listed in MIXED.csv"])
```

### Amount range

Real line: `[U+0002][U+0002] 2 to 3 pounds chicken pieces`

```mermaid
flowchart TD
    A(["Range and unit"]) --> B{"Did the load read the amount?"}
    B -->|yes| C["Range and unit taken off the front (strip_amount, CC__capture_body_v3_15.py (15DEC))"]
    B -->|"no: this line"| D{"Number with a unit after the first word? (amount_after_food, CC__capture_body_v3_15.py (15DEC))"}
    D -->|yes| E["Range and unit removed from the phrase, not stored here (drop_after_food_amount, CC__capture_body_v3_15.py (15DEC))"]
    C --> F["Longest master food (match_food, CC__capture_body_v3_15.py (15DEC))"]
    E --> F
    F --> G(["Food chicken"])
```

### Brackets

Real lines: `salt (to taste)`, and `[U+0002][U+0002] 1 recipe filling (recipe below)`

```mermaid
flowchart TD
    A(["Line with brackets"]) --> B{"Page pointer, such as recipe below? (read_phrase, CC__capture_body_v3_15.py (15DEC))"}
    B -->|yes| C["Dropped; the food is still looked for"]
    B -->|no| D{"A list of qualifiers with or? (or_options, CC__capture_body_v3_15.py (15DEC))"}
    D -->|yes| E["One food per option"]
    D -->|no| F{"On the qualifier list? (take_clause, CC__capture_body_v3_15.py (15DEC), clause_role, CC__capture_body_v3_15.py (15DEC))"}
    F -->|yes| G["Kept as a qualifier"]
    F -->|"no: to taste"| H["Dropped from the food; the printed line keeps it"]
```

### Or

Real lines: `"1 can or carton of tomato sauce"`, and `1 tsp Salt (or to taste)`

```mermaid
flowchart TD
    A(["Line with or"]) --> B{"Is the or outside brackets? (build_core, CC__capture_body_v3_15.py (15DEC))"}
    B -->|"yes: can or carton"| C["Phrases from AND-OR-PHRASES.csv (04DEC): tomato sauce"]
    C --> D(["One food, tomato sauce"])
    B -->|"no: (or to taste)"| E["Read as a line with one food (colon_pick, CC__capture_body_v3_15.py (15DEC), read_phrase, CC__capture_body_v3_15.py (15DEC))"]
    E --> F(["Food Salt"])
```

### And

Real line: `Salt and pepper to taste`

```mermaid
flowchart TD
    A(["Salt and pepper to taste"]) --> B{"No amount: only salt and pepper? (salt_pepper_line, CC__capture_body_v3_15.py (15DEC))"}
    B -->|yes| C["Not a heading"]
    C --> D["Phrases from AND-OR-PHRASES.csv (04DEC): Salt / pepper"]
    D --> E(["Two foods joined by and; approved when both are"])
```

### No amount, or to taste

Real lines: `Salt`, and `[U+0002][U+0002] Pepper to taste`

```mermaid
flowchart TD
    A(["No quantity and no unit"]) --> B{"One of these? starts with a number; only salt or pepper; amount after the food; count after the food; about + number; number later on the line; salt first in a comma list"}
    B -->|"yes: Salt"| C(["Read as a food"])
    B -->|no| D(["Heading"])
```

### Qualifier word

Real line: `2 large eggs`

```mermaid
flowchart TD
    A(["large eggs"]) --> B["Longest master food: eggs (match_food, CC__capture_body_v3_15.py (15DEC))"]
    B --> C["Words outside it that are on QUALIFIERS.csv (14DEC): large (list_words, CC__capture_body_v3_15.py (15DEC))"]
    C --> D(["food large eggs, qualifier large, master food eggs"])
```

### Food on more than one master list

Real line: `2 tablespoons soy sauce`

```mermaid
flowchart TD
    A(["soy sauce"]) --> B["One entry with the labels of every list (load_masters, masters_io_v15.py (14DEC))"]
    B --> C(["TOFU:SOY-SAUCE and WHEAT"])
    A2(["Two different foods of the same length in one phrase"]) --> T{"Do the tie rules leave one? (match_food, CC__capture_body_v3_15.py (15DEC))"}
    T -->|yes| U(["That food"])
    T -->|no| V(["No food, unknown, listed as a tie"])
```

### Comma

Every line below was read by the loader and the capture with `tools/flow_map_commas.py` (28DEC); all results are in `docs/flow-map/comma-cases.csv` (28DEC). The tests run in this order.

```mermaid
flowchart TD
    A(["Printed line with a comma"]) --> S["An example list after such as is dropped (strip_such_as, CC__capture_body_v3_15.py (15DEC))"]
    S --> H{"No amount, and none of the exceptions? (no_amount, CC__capture_body_v3_15.py (15DEC))"}
    H -->|yes| HX(["Heading, no food"])
    H -->|no| G{"and, or, &, + or / outside brackets? (build_core, CC__capture_body_v3_15.py (15DEC))"}
    G -->|yes| GX(["The whole line is looked up in AND-OR-PHRASES.csv (04DEC), not cut at the comma; not in the file: pending"])
    G -->|no| B["Text in brackets is taken out, the amount is taken off the front"]
    B --> U{"A unit word still behind the food, not protected by a master food? (drop_after_food_unit, CC__capture_body_v3_15.py (15DEC))"}
    U -->|yes| UX["The unit word and the comma behind it are removed; the words after it join the food"]
    U -->|no| J{"Only qualifiers before the comma? (comma_split, CC__capture_body_v3_15.py (15DEC))"}
    UX --> J
    J -->|yes| JX["Both parts stay together"]
    J -->|no| T{"No master food in the first part, but one in the first two together?"}
    T -->|yes| JX
    T -->|no| Q{"First part as a whole a qualifier phrase? (qualifier_phrase, CC__capture_body_v3_15.py (15DEC))"}
    Q -->|yes| QX["The next part is the food"]
    Q -->|no| F["The first part is the food"]
    JX --> L["Each later part"]
    QX --> L
    F --> L
    L --> Z{"The food is a salt, and the part is a food? (salt_comma_food, CC__capture_body_v3_15.py (15DEC))"}
    Z -->|yes| ZX(["A food of its own"])
    Z -->|no| Y{"Names juice, zest, peel or rind? (clause_role, CC__capture_body_v3_15.py (15DEC))"}
    Y -->|yes| YX(["The master food becomes the juice or zest"])
    Y -->|no| P{"On the qualifier list? (take_clause, CC__capture_body_v3_15.py (15DEC))"}
    P -->|yes| PX(["Qualifier"])
    P -->|no| NX(["Left out of the food; only the printed line keeps it"])
```

The cases, each with a real line:

- **The later part is on the qualifier list.** `1 brown onion, diced` → food `brown onion`, qualifier `diced`.
- **The later part is not on the list.** `1/2 small onion, finely chopped` → master food `onion`; "finely chopped" is only in the printed line.
- **Several later parts.** Each is tested alone. `1 sweet pepper, any variety, chopped` → `sweet pepper`, qualifier `chopped`; "any variety" is left out.
- **The later part names juice or zest.** `1 lemon, juiced` → master food `lemon juice`.
- **Only qualifiers before the comma.** `4 boneless, skinless chicken breasts` → stays together, `boneless skinless chicken breasts`.
- **The food is found only with both parts.** `7-to-8-pound bone-in, skin-on pork shoulder` → `pork shoulder`, qualifiers `bone-in`, `skin-on`.
- **A whole qualifier phrase first.** `One 10-lb bone-in, fully cooked, spiral-sliced ham` → the next part, "fully cooked", is taken as the food, and the line stays **unknown**. The ham is lost.
- **Salt first.** `Salt, freshly ground pepper` → two foods, `salt` and `ground pepper`.
- **A second food after the comma, not after salt.** `1 lime, juiced, plus 2 limes cut into wedges` → one food, `lime`. The later limes are only in the printed line, and here "juiced" is not read either.
- **And/or on the line.** `2 cloves of garlic, peeled and chopped` is in `AND-OR-PHRASES.csv` (04DEC) → `garlic`. `1 block firm tofu, drained and pressed between paper towels` is not → **pending**, no food (#651).
- **A unit word directly before the comma.** This is where work stopped around 20 December.
  - `1 small garlic clove, minced` → master food `garlic`, unit `clove`.
  - `2 celery stalks, finely chopped`, unit `stalks` read by the load → master food `celery stalks`, correct.
  - The same line with the unit empty → "stalks" and the comma are removed together, food `finely chopped celery`, master food **`celery`**, wrong.
  - The unit was empty because the run of 19 and 20 December read finished recipes, in which the line writer had already emptied it. `pipeline records` starts from the saved page results, so the unit is there. The rule itself is unchanged: any line whose unit the load does not read still meets it (#668).
  - `1 lemongrass stalk, white part only, sliced` → `lemongrass`, no unit, qualifier `sliced`.
- **An example list after such as.** `Tbsp. neutral cooking oil, such as canola or grapeseed oil` → `neutral cooking oil`.
- **A comma inside brackets.** `3 tbsp Fresh cilantro (chopped, for garnish)` → `fresh cilantro`, qualifier `chopped`; "for garnish" is left out.
- **The amount after the comma.** `Smoked paprika, 1 teaspoon` → `smoked paprika`, 1 teaspoon.
- **A comma inside a number.** `1,5kg beef brisket` → `beef brisket`, quantity `1,5`.
- **A comma right after the amount.** `75, ml, Coconut Milk` → `coconut milk`, 75 ml.
- **No amount on the line.** `garlic cloves, crushed` → a heading, no food. The comma is never looked at.

### Plural

Real lines: `2 eggs`, and `[U+0002][U+0002] 1 teaspoon chopped fresh thyme leaves`

```mermaid
flowchart TD
    A(["eggs"]) --> B{"eggs in the master lists, as printed? (match_food, CC__capture_body_v3_15.py (15DEC))"}
    B -->|yes| C(["Food eggs"])
    B -->|no| D(["Unknown: the singular is not tried"])
```

## Rules, in the order they run

### 1. Optional is decided first

- The mark is set from the printed line and its heading before any rule can end the reading, so a heading line has it too. The loader's own mark is not used.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:build_core:1902` (15DEC), `phase5/line_optional_v15.py:line_optional:55` (14DEC)
- Ruling: PO 10-11 Dec
- Example: `"Salt (optional)"` → optional, food `Salt`

### 2. The reading copy is cleaned, square brackets count as round ones

- See the cleaning rule in `docs/flow-map/12-shared-helpers.md` (27DEC).
- Code: `phase5/raw_clean_v15.py:clean_raw:104` (19DEC)
- Ruling: PO 03-NOV, 05-NOV, 19 Dec
- Example: `"1 can or carton of tomato sauce"` → the same without quotation marks

### 3. "Such as" examples are dropped before and/or is looked for

- `(such as …)` and everything after "such as" is left out, so that an "or" inside the examples does not split the line.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:strip_such_as:1036` (15DEC)
- Ruling: "PO: already rule", without a date
- Example: no example line changed here

### 4. Headings by site rule, amount alone, headings by their words

- In this order: `Header,` on boarshead.com is a heading. An amount with nothing else, `1 cup`, is unknown. A line with heading words, a yield note or a site warning is a heading.
- Code: `phase5/helper_lists.py:site_heading_match:536` (12DEC), `phase5/line_heading_v15.py:is_heading:66` (14DEC)
- Ruling: PO 25 Nov (boarshead.com); PO 7 Dec (amount alone); PO 21 and 22-OCT (heading words)
- Example: none of the 28 lines ended here

### 5. A line without an amount is a heading, with seven exceptions

- When the load found no quantity and no unit, the line is a heading and no food is stored, unless one of these is true. They are tried in this order.
  - The line starts with a digit, a fraction or a number word. `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:printed_quantity_start:765` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:lead_amount:759` (15DEC) (PO 13 Dec 09:13)
  - The line holds only salt or pepper foods. `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:salt_pepper_line:790` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:salt_pepper_keys:781` (15DEC) (PO 13 Dec 10:44)
  - A number with a unit stands after the first word. `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:amount_after_food:865` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:unit_after:854` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:second_measure_unit:719` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:glued_unit:847` (15DEC) (PO 13 Dec 10:46 and 15:13)
  - A count stands after the food: `onion 1`. `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:count_after_food:913` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:food_master_keys:902` (15DEC) (PO 13 Dec 12:42)
  - It starts with about, approx, approximately or around, and a quantity. `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:approx_quantity_start:888` (15DEC) (PO 13 Dec 15:13)
  - A number stands anywhere after the first word. `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:mid_line_quantity:877` (15DEC) (PO 14 Dec 07:40, #626)
  - Salt comes first in a comma list of foods. `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:salt_first_comma_list:833` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:_piece_toks:812` (15DEC) (v15 spec 14)
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:no_amount:380` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:no_food:1809` (15DEC)
- Ruling: PO 13 Dec 09:13. Part B `no-amount-lines-stay-headings` (#650), matched by reading, not named in the code
- Example: `Olive oil` → heading, no food. `Salt` → food `Salt`

### 6. A count after the food is taken out

- `onion 1` gives the food `onion` and the count 1. The count is written as quantity in the capture record. The line writer does not take amounts from that record.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:count_split:943` (15DEC)
- Ruling: PO 13 Dec 13:28
- Example: `[U+0002][U+0002] 1 small onion, minced` → `small onion, minced`, count 1; the stored quantity is empty

### 7. A line that starts like an instruction is a heading

- The starts are listed in `CONNECTORS.csv` (11DEC): "preheat", "to serve", "adapted from" and others. For "optional", "to taste" and "serve" starts the line stays when a food follows. A line written as `***X***` is a heading too.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:line_start_ignore:175` (15DEC)
- Ruling: PO 9 Dec for shop text; otherwise no ruling found
- Example: none of the 28 lines ended here

### 8. Order effect: and/or is looked for before the comma and before the amount

- The words and, or and the signs &, + and / outside brackets send the whole line to `AND-OR-PHRASES.csv` (04DEC). That file holds the food phrases of each printed line and how they are joined. The line itself is then not cut at commas, and its amounts are not looked at.
- A line that is not in the file is pending.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:build_core:1902` (15DEC)
- Ruling: PO 11 Dec for the name of the file; no ruling found for the order
- Example: `"1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices"` → `grated cheddar cheese`, `pineapple`, `ham slices`, joined as `1 AND (2 OR 3)`
- Example: `1 tsp Salt (or to taste)` → the "or" stands in brackets, so the line is read as one food

### 9. Text before or after a colon

- "Note:", "Serves:" and "Step 1:" lines hold no food. After "Optional:", "Garnish:" or "For …:" the text behind the colon is read. Otherwise the side that holds a master food is read, the right side first.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:colon_pick:1016` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:find_outside:419` (15DEC)
- Ruling: no ruling found
- Example: no example line has a colon

### 10. Text in brackets

- A pointer such as "recipe below" or "page 9" is dropped, and the food is still looked for. A list such as `(fresh or frozen)` gives one food per option, joined by "or". Other bracket texts are kept as a qualifier when they are on `QUALIFIERS.csv` (14DEC) or name zest, juice, rind or peel; the rest is left out of the food. The printed line keeps all of it.
- The same is done with parts after a semicolon.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:read_phrase:1696` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:or_options:1007` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:take_clause:1328` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:clause_role:997` (15DEC)
- Ruling: PO 15 Dec (food first, pointer second)
- Example: `salt (to taste)` → food `salt`, "to taste" left out

### 11. The amount is taken off the front

- Quantity, then unit. Once a unit is taken, nothing more is removed. After a number alone, one container word goes too (`4 scoops protein`), and a unit written in two words (`table spoon`).
- The amount that the load read elsewhere on the line is removed where it stands.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:strip_amount:645` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:is_amount_tok:429` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:is_unit_word:624` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:is_number:708` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:_measure_phrase_len:612` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:drop_loader_amount:1347` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:unit_tok_match:1337` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:std_unit:358` (15DEC)
- Ruling: PO 19 Nov, PO 20 Nov
- Example: `2 cloves garlic, minced` → `garlic, minced`

### 12. A unit word stays when it is part of a longer master food

- The phrase with the unit word is compared with the phrase without it. The longer master food wins. Garlic with clove or cloves is the exception: clove is then always the unit.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:keep_unit_food:1389` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:strip_quantity:1373` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:holds_run:1414` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:garlic_clove_line:1381` (15DEC)
- Ruling: PO 13 Dec 08:26
- Example: `2 cloves garlic, minced` → food `garlic`, although `garlic cloves` is a master entry

### 13. Order effect: a unit word behind the food goes before the comma is cut

- A unit behind the food is removed. The check joins two neighbouring words, so that `tea spoon` is found. A comma counts as nothing, so `clove` followed by a comma is found too, and both are removed together. The text can then no longer be cut at that comma.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:drop_after_food_unit:989` (15DEC)
- Ruling: no ruling found for the comma; PO 19 Nov for units in two words
- Example: `2 celery stalks, finely chopped` with an empty unit → master food `celery` instead of `celery stalks`. With the unit read by the load it stays `celery stalks` (`docs/flow-map/comma-cases.csv` (28DEC))

### 14. Two amounts with two foods and no and/or: unclear

- The line is kept as one phrase without food, is unknown, and is listed for the PO in `UNCLEAR-LINES.csv`.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:two_amounts:733` (15DEC)
- Ruling: PO 1 Dec (#580): "there are 2 quantities, 2 measurements ... has to go to UNCLEAR"
- Example: `1cup finely shredded low-moisture part-skim mozzarella cheese 1/4 cup grated Parmesan cheese`, quoted from the code

### 15. An amount behind the food is removed

- Only when the load stored no quantity. A range counts as one amount. The amount is removed from the phrase and is not stored by this step.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:drop_after_food_amount:953` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:amount_unit:714` (15DEC)
- Ruling: no ruling found
- Example: `[U+0002][U+0002] 2 to 3 pounds chicken pieces` → `chicken pieces`

### 16. The text is cut at commas

- The first part is the food. "boneless, skinless chicken" stays together, because the part before the comma holds only qualifiers. When the first part is a whole qualifier phrase, the second part is the food. When only the first two parts together hold a master food, they stay together.
- Each later part is kept as a qualifier when it is on the list, and is otherwise left out of the food. After salt, every later part that is a food becomes a food of its own.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:comma_split:1043` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:qualifier_phrase:817` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:salt_comma_food:824` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:take_clause:1328` (15DEC)
- Ruling: no ruling found for the cut; v15 spec 14 for salt
- Example: `1 brown onion, diced` → food `brown onion`, qualifier `diced`. All cases with an example each: "Comma" above

### 17. Zest, juice, rind and peel have their own master food

- `zest of lemon`, or `lemon, zested`, is looked up as `lemon zest`. The printed food stays `lemon`, with `zest` as qualifier.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:yield_master:1318` (15DEC)
- Ruling: PO 14 Dec 07:49 for the container words behind "juice from the jar"
- Example: `1 lemon, zested and juiced` → `lemon` with master `lemon zest`, and `lemon` with master `lemon juice`

### 18. Clove as a spice

- When the amount has another unit and the only word left is clove or cloves, it is the spice.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:spice_clove_after_amount:932` (15DEC)
- Ruling: PO 13 Dec 13:10-13:14
- Example: `1/4 teaspoon cloves`, quoted from the code

### 19. Words taken out of the phrase before the lookup

- In this order, and most of them only when the phrase is not itself a master food:
  - the full stop at the end and asterisks at the edges (PO 20 Nov);
  - "no salt added", "low sodium" and similar, kept as qualifiers (PO 20 Nov);
  - clove with garlic (PO 20 Nov: "clove with garlic in string = measurement");
  - `salt pepper` becomes two foods (PO 20 Nov);
  - everything behind salt, sugar, honey or flour (PO 20 Nov);
  - "your", "use", "using", "my", "our" at the start (PO 21 Nov);
  - everything from "for", "plus", "to grease", "if using" and similar, or from a dash; not in a phrase where every word is capitalised (PO 20 and 21 Nov).
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:item_of:1509` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:title_case:491` (15DEC)
- Ruling: as given with each point
- Example: `Pepper to taste` → `Pepper`; `Salt (नमक) – to taste` → `Salt`

### 20. Non-Latin letters left in the phrase

- The line has no food, is unknown, and is listed in `NON-LATIN.csv`. The same is done with a few Italian, Dutch, French and German words, with article codes and with Latin plant names.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:non_latin_reason:255` (15DEC)
- Ruling: PO 4 Dec, 6 Dec, 9 Dec
- Example: `Salt (नमक) – to taste`: the non-Latin word is in brackets, so nothing is left and the food is `Salt`

### 21. The longest food of the master lists wins

- The whole phrase is tried first, then ever shorter runs of neighbouring words. With two runs of equal length, see the next rule. Only the master lists count.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:match_food:1092` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:longest_run:1071` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:__contains__:351` (15DEC)
- Ruling: part B `longest-phrase-first`, `masters-only-matcher`, `food-no-spelling-fixes`, matched by reading, not named in the code
- Example: `chopped fresh thyme leaves` → `fresh thyme leaves`

### 22. Brands

- A phrase with ® or ™ that is no master entry is split into the brand and the words behind it. When the PO decided WHOLE for the product, the full name is looked up, and a brand on `JUNK-BRANDS.csv` (10DEC) makes it JUNK. Otherwise the food is looked for in the words behind the brand.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:match_food:1092` (15DEC), `phase5/brand_split_v15.py:split_brand:25` (14DEC), `phase5/brand_split_v15.py:product_key:50` (14DEC), `phase5/brand_split_v15.py:strip_units:16` (14DEC)
- Ruling: PO 4 Dec (WHOLE); PO 9 Dec, #610 (JUNK-BRANDS)
- Example: `Tyson® Crispy Chicken Strip` → food `Crispy Chicken`, master `chicken`, qualifier `Crispy`; the word `Strip` is not in the food

### 23. Two foods of equal length: a tie

- In this order: words the PO listed are ignored in a tie; entries on the non-ingredient and ignore lists are ignored; qualifiers are taken out and the lookup is repeated; when all tied entries are ALCOHOL, or all JUNK, or all IGNORE, the words are taken together with that label. When more than one food is still left, no food is stored, the line is unknown and is listed as a tie.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:match_food:1092` (15DEC)
- Ruling: PO 19 and 20 Nov (ignored words); PO 3 Dec (qualifiers, all-ALCOHOL, all-JUNK, all-IGNORE). Part B `ties-no-master-rows`, matched by reading, not named in the code
- Example: none of the 28 lines has a tie

### 24. No refusal for names with capitals

- A check that refuses a short master food inside a name with capital letters is in the code, but is switched off.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:tc_should_refuse:529` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:ok_outside_food:498` (15DEC)
- Ruling: PO 4 Dec for the check; no ruling found for switching it off
- Example: `Tyson® Crispy Chicken Strip` → `chicken`, not refused

### 25. Coriander and fenugreek: herb or spice

- The words on the line decide: seeds, ground or powder make it the spice; leaves, bunch, fresh, chopped or cup make it the herb; a spoon measure alone makes it the spice; otherwise it is unknown.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:t30_row:1498` (15DEC)
- Ruling: PO 22 Nov (#542)
- Example: none of the 28 lines

### 26. A heading word is no food on an amount line

- "Sauce" or "Base" as the only match on a line with quantity and unit is not taken: the phrase is kept and the line is unknown. On a line without an amount, a heading word that is the whole phrase makes the line a heading.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:item_of:1509` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:build_core:1902` (15DEC)
- Ruling: PO 25 Nov (#549): "a string that matches (quantity) (measurement) (phrase) is not a header"
- Example: `1 Teaspoon Chili-Garlic Sauce`, quoted from the code

### 27. Qualifiers are printed in front of the food

- Words of the phrase that are on `QUALIFIERS.csv` (14DEC) and outside the master food are stored as qualifiers, and stand in front of the food. Other words outside the master food are not stored with the food; they stay in `phrase`. A salt qualifier such as "unsalted" is always printed with the food.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:list_words:1298` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:leftover_qualifiers:1311` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:o23_food:449` (15DEC); the same words are taken off for a comparison by `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:strip_qual_37_toks:1174` (15DEC)
- Ruling: "PO: fresh blueberries"; PO 6 and 12 Dec for salt words
- Example: `2 large eggs` → food `large eggs`, qualifier `large`. `English Worcestershire sauce` → food `Worcestershire sauce`; "English" is not on the list

### 28. Only qualifiers left: no food

- A phrase that holds only qualifier words gives no food. The line becomes a heading when nothing else is left.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:item_of:1509` (15DEC)
- Ruling: PO 4 Dec
- Example: none of the 28 lines

### 29. Dairy-free is no dairy

- A food printed as dairy-free or non-dairy that would match a DAIRY entry without those words loses the match and is unknown.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:dairy_free_demote:1748` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:has_dairy_free:1744` (15DEC)
- Ruling: PO 15 Dec
- Example: none of the 28 lines

### 30. State of a line with several foods

- With "and" the weakest food decides, with "or" the best. A line with both needs a structure that can be read; if not, it is unknown and listed in `MIXED.csv`. An optional line counts as "or".
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:structure_ok:1770` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:expr:1791` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:term:1783` (15DEC), `phase5/line_state_v15.py:combine:49` (15DEC), `phase5/line_state_v15.py:food_state:29` (15DEC)
- Ruling: PO 1 Dec for optional; #580 for the structure
- Example: `Salt and Black pepper.` → both approved, line approved

### 31. An unknown line is read a second time

- Only a line that is still unknown is read again, with three more clean-ups: a dash before an amount, a short text ending in a dash or colon as heading, and a full stop at the end. The second result is kept only when it is not unknown.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:build:1882` (15DEC)
- Ruling: PO 21 Nov: "why would we UNAPPROVE anything that has been approved?"
- Example: none of the 28 lines was unknown

### 32. Fat and cocoa percentages

- `% fat` on a MEAT food and `% cocoa` or `% cacao` on chocolate are stored as qualifiers.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:apply_percent_qualifiers:1871` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:add_percent_qualifiers:1836` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:_qual_word:1832` (15DEC)
- Ruling: PO 10 and 11 Dec
- Example: none of the 28 lines

### 33. One result per printed line

- `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:new:453` (15DEC) and the comparison functions `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:key:229` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:run_key:242` (15DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:clause_text:243` (15DEC) and `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:printed:244` (15DEC) serve all rules above; see `docs/flow-map/12-shared-helpers.md` (27DEC).
- Code: `phase5/optional_line_key_v15.py:line_key:23` (14DEC)
- Ruling: no ruling found
- Example: `2 eggs` is read once for all recipes that print it

## Points to check

- **`Olive oil`** is stored as a heading, without a food, because it has no amount. The line stays in the recipe as printed.
- **`Cayenne, salt & pepper to taste`** is a heading: cayenne is not a salt or pepper food, and salt is not first in the list. `Salt and pepper to taste` gives two foods.
- **`(1) Tyson® Crispy Chicken Strip, heated according to package directions`**: the stored food is `Crispy Chicken`; "Strip" is only in `phrase`.
- **`1 small garlic clove, minced`** gives the master food `garlic minced`, because of the comma rule above. Checked with `tools/flow_map_control_characters.py` (27DEC): without the two U+0002 characters in front, the same line gives food `small garlic`, master food `garlic`, unit clove.
- **`1 recipe filling (recipe below)`** is stored with the JUNK food `filling`. Same check: without the two U+0002 characters it is a heading, without food. A JUNK food also sets the raw flag of the recipe to not raw.
- **`(마리브리자드)민트시럽_700ml*6ea/box 20ml`** is pending, not listed as non-Latin: the sign / is tested before the letters.

## Files read and written

- Read: `load/recipes.db`; the master lists in `input/masters/` and `input/masters/mapped/`; `AND-OR-PHRASES.csv` (04DEC), `brand-decisions-applied.csv` (04DEC), `JUNK-BRANDS.csv` (10DEC), `QUALIFIERS.csv` (14DEC), `UNITS.csv` (13DEC), `CONNECTORS.csv` (11DEC), `OPTIONAL-WORDS.csv` (11DEC), `NON-ENGLISH-MARKERS.csv` (10DEC), `SMALL-WORDS.csv` (10DEC), `NUMBER-WORDS.csv` (10DEC) and `SITE-RULES.csv` (10DEC) in `input/masters/helper-files/`.
- Written in the work folder `capture/`: `lines.jsonl`, `recipes.tsv`, `MIXED.csv`, `UNCLEAR-LINES.csv`, `NON-LATIN.csv`, `TITLE-CASE-REFUSED.csv` and lists of counts.
- Written outside the work folder: `input/masters/helper-files/NON-LATIN.csv`, on every run.
