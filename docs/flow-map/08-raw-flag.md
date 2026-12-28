# 08 Raw flag: is the dish raw

The stored lines of an English recipe, its name and the method text of the saved page go in. One value comes out for the recipe: raw, not raw, or empty. It is the last step before the merge (`python -m pipeline.raw_flag`).

The amounts of the lines are traced on the example lines. The recipe decision, the method reading, and the skip for alcohol and junk are read from the code, not traced.

## The whole step

Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["Recipe with its stored lines"]) --> B{"Alcohol or junk food on any line? (SKIP_CLASS in pipeline/raw_flag.py (21DEC))"}
    B -->|yes| N1(["Not raw; nothing else is looked at"])
    B -->|no| C["Weight of every line in cups (cups, is_raw_v4_score.py (18DEC))"]
    C --> D["Fresh fruit and vegetables that stay raw in the method counted (produce_status, is_raw_v4_heat.py (17DEC))"]
    D --> E{"Name is a raw dish, a salsa or a smoothie? (step, is_raw_final.py (18DEC))"}
    E -->|yes| R1(["Raw"])
    E -->|no| F{"Name is a dressing, dip or sauce?"}
    F -->|"yes, and not mostly raw produce"| X(["Empty"])
    F -->|no| G{"Cooked main at least 1 cup and at least the raw produce?"}
    G -->|yes| N2(["Not raw"])
    G -->|no| H{"Raw produce at least 1.5 cups and 25%?"}
    H -->|yes| R2(["Raw"])
    H -->|no| N3(["Not raw"])
    A -. "read from" .-> Q1[("load/recipes.db; method text from the saved page in mirror/")]:::db
    N1 -.-> Q2[("load/recipes.db, table recipes, column is_raw")]:::db
    R1 -.-> Q2
    X -.-> Q2
    N2 -.-> Q2
    R2 -.-> Q2
    N3 -.-> Q2
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
```

## Paths per kind of line

### A line with a unit

Real line: `1 can or carton of tomato sauce`

```mermaid
flowchart TD
    A(["1, can"]) --> B["Quantity as a number: 1 (qty, is_raw_v4_score.py (18DEC))"]
    B --> C["Cups for one can: 1.75, from IS-RAW-CUP-WEIGHTS.csv (17DEC)"]
    C --> D(["1.75 cups (cups, is_raw_v4_score.py (18DEC))"])
```

### A line with a number and no unit

Real line: `2 large eggs`

```mermaid
flowchart TD
    A(["2, no unit"]) --> B["Weight of one piece: egg 0.25 cup; else from IS-RAW-FOOD-CODES.csv (18DEC); else 1 cup"]
    B --> C(["0.5 cups (cups, is_raw_v4_score.py (18DEC))"])
```

### A line without an amount

Real line: `Salt and pepper to taste`

```mermaid
flowchart TD
    A(["No quantity"]) --> B(["0 cups; bunch counts 3, handful 1 (cups, is_raw_v4_score.py (18DEC))"])
```

### Fruit or vegetable that is not fresh

Real line: `1 lemon, zested and juiced`

```mermaid
flowchart TD
    A(["Produce line"]) --> B{"A word such as juice, dried, canned or cooked on it? (form_of, is_raw_v4_food_units.py (17DEC))"}
    B -->|"yes: juice"| C(["Counts in the total, not as raw produce"])
    B -->|no| D["Looked for in the method (produce_status, is_raw_v4_heat.py (17DEC))"]
```

## Rules, in the order they run

### 1. Alcohol or junk food: not raw

- One food labelled ALCOHOL or JUNK on any line sets the recipe to not raw. It is not scored.
- Code: `pipeline/raw_flag.py:main:28` (21DEC) (the test on `SKIP_CLASS`)
- Ruling: no ruling found in this file. Part B `junk-made-at-home-test` for what counts as junk, matched by reading, not named in the code
- Example: read from the code, not traced (#666). In the example run the recipe with `1 envelope Lipton® Recipe Secrets® Onion Soup Mix` is stored as not raw

### 2. The weight of a line in cups

- Quantity × the cups of its unit, from a list. Without a quantity a line weighs 0, except a bunch (3 cups) and a handful (1 cup). Without a unit the weight of one piece is used. The lowest number of a range counts.
- Code: `is-raw-cleanup-16DEC2026/is_raw_v4_score.py:qty:60` (18DEC), `is-raw-cleanup-16DEC2026/is_raw_v4_score.py:cups:73` (18DEC)
- Ruling: PO 17 Dec ("every word in master helper CSVs, not in scripts")
- Example: `1-1/2 cups all-purpose flour` → 1.5; `2 tablespoons soy sauce` → 0.125; `[U+0002][U+0002] 2 to 3 pounds chicken pieces` → 0

### 3. Produce that is not fresh does not count as raw

- Not counted: words for a form that is not fresh, such as juice, dried or canned; words for cooked; an optional line; a garnish. Only produce that the PO's list marks as eaten raw counts.
- Code: `is-raw-cleanup-16DEC2026/is_raw_v4_food_units.py:form_of:27` (17DEC), `is-raw-cleanup-16DEC2026/is_raw_v4_score.py:main:95` (18DEC)
- Ruling: PO 18 Dec (lists in helper files)
- Example: `1 lemon, zested and juiced` → form `juice`

### 4. The method decides whether produce stays raw

Read from the code, not traced.

- Produce is cooked when it is named with a cooking verb, put into a hot pan, or cooked by a later step for the whole mix. In a recipe without any heating step all fresh produce counts as raw. In a recipe with a heating step it counts as raw when it is not cooked and is by nature eaten raw, or when the recipe name is a salad.
- Code: `is-raw-cleanup-16DEC2026/is_raw_v4_heat.py:has_heat:45` (17DEC), `is-raw-cleanup-16DEC2026/is_raw_v4_heat.py:produce_status:60` (17DEC)
- Ruling: no ruling found
- Example: none traced

### 5. The recipe decision

Read from the code, not traced.

- In this order; the first that applies gives the result:
  - the name is a raw dish on the PO's title list, ends in salsa, or holds smoothie: raw;
  - the name ends in dressing, dip, sauce or similar: empty, unless raw produce is at least 1.5 cups and at least 50% of the recipe;
  - pasta, grains, beans, potatoes, meat, eggs, cheese and preserved fish together weigh at least 1 cup and at least as much as the raw produce: not raw;
  - raw produce is at least 1.5 cups and at least 25% of the recipe: raw;
  - everything else: not raw.
- Code: `is-raw-cleanup-16DEC2026/is_raw_final.py:step:29` (18DEC), `is-raw-cleanup-16DEC2026/is_raw_v5_cascade.py:main_cups:45` (18DEC), `is-raw-cleanup-16DEC2026/is_raw_v5_cascade.py:first_classes:41` (18DEC), `is-raw-cleanup-16DEC2026/is_raw_v5_cascade.py:title_head:79` (18DEC)
- Ruling: PO 18 Dec (dressings and sauces); PO 17 Dec (cooked main). Part B `is-raw-simple-test-no-borderline`, matched by reading, not named in the code
- Example: none traced

### 6. An unreadable saved page stops the run

- A page without an entry in the page database counts as having no method text, and is printed. A saved page that cannot be read stops the run, so that it does not silently become "not raw".
- Code: `pipeline/raw_flag.py:main:28` (21DEC)
- Ruling: no ruling found
- Example: none traced

## Points to check

- **A missing amount weighs 0.** The lines from kellerfamilyfavorites.com that lost their amount (see `docs/flow-map/04-load.md` (27DEC)) count as 0 cups here: the chicken in `2 to 3 pounds chicken pieces` weighs nothing in this step.

## Files read and written

- Read: `load/recipes.db`; the saved pages in `mirror/`, through `state/phase4.db`; `IS-RAW-WORDS.csv` (18DEC), `IS-RAW-CUP-WEIGHTS.csv` (17DEC), `IS-RAW-FOOD-CODES.csv` (18DEC) and `IS-RAW-TITLE-CODES.csv` (18DEC) in `input/masters/helper-files/`.
- Written: `is_raw` in `load/recipes.db`; `v4-scope.jsonl`, `v4-methods.jsonl` and `v4-score.csv` in the work folder `raw/`.
