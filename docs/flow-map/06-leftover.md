# 06 Leftover pass: lines still unknown are read once more

The capture result goes in. The same lines come out; some that were unknown now have a food or are headings. Approved, pending and rejected lines are copied unchanged. It runs right after the capture (`leftover_pass_v15.py` (14DEC)).

**None of the 28 example lines was unknown, so no rule of this step was traced.** The rules below are read from the code. The functions it shares with the capture are in `docs/flow-map/05-capture.md` (28DEC).

## The whole step

Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["Line from the capture"]) --> B{"Is it unknown?"}
    B -->|no| C(["Copied unchanged"])
    B -->|yes| D{"On MIXED.csv or UNCLEAR-LINES.csv, or its food in UNCLEAR.csv (20DEC)?"}
    D -->|yes| C
    D -->|no| E{"One food or several?"}
    E -->|one| F["Rules for one food, in order (one_food, leftover_pass_v15.py (14DEC))"]
    E -->|several| G["Rules for each unknown food (several_foods, leftover_pass_v15.py (14DEC))"]
    F --> H{"Does a rule give another state than unknown?"}
    G --> H
    H -->|yes| I(["New result kept, listed in changes.csv"])
    H -->|no| C
    A -. "read from" .-> Q1[("capture/lines.jsonl")]:::db
    I -.-> Q2[("leftover/lines.jsonl")]:::db
    C -.-> Q2
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
```

## Paths per kind of line

### One food

```mermaid
flowchart TD
    A(["Unknown line, one food"]) --> B{"Heading: section word alone, makes / serves, see recipe below, Header, on boarshead.com?"}
    B -->|yes| H(["Heading or pointer, no food"])
    B -->|no| C["Read again as printed, with today's master lists"]
    C --> D{"Food found?"}
    D -->|yes| K(["Kept"])
    D -->|no| E["Seeds of a pomegranate; Salt - Pepper (tie_rules, leftover_pass_v15.py (14DEC))"]
    E --> F["To Grease behind a dash removed"]
    F --> G["Amount at the end removed; then quotation marks and semicolons removed (text_variants, leftover_pass_v15.py (14DEC))"]
    G --> I{"Food found?"}
    I -->|yes| K
    I -->|no| J(["Stays unknown"])
```

### Several foods (and, or)

```mermaid
flowchart TD
    A(["Unknown and/or line"]) --> B["Foods that already have a master entry are left alone"]
    B --> C["Each other phrase is read again, then through the tie and clean-up rules (read_item, leftover_pass_v15.py (14DEC), tie_rules, leftover_pass_v15.py (14DEC), text_variants, leftover_pass_v15.py (14DEC))"]
    C --> D{"Line optional?"}
    D -->|yes| E(["The best food decides the line"])
    D -->|no| F(["The state follows and / or, or the written structure"])
```

## Rules, in the order they run

### 1. Which lines are read again

- Only unknown lines. Not read again: a line on `MIXED.csv` or `UNCLEAR-LINES.csv`, and a food listed in `input/masters/not-main/UNCLEAR.csv` (20DEC).
- Code: `ingredient-cleanup/capture-v3/leftover_pass_v15.py:main:246` (14DEC), `ingredient-cleanup/capture-v3/leftover_pass_v15.py:one_food:175` (14DEC), `ingredient-cleanup/capture-v3/leftover_pass_v15.py:several_foods:215` (14DEC)
- Ruling: PO 21 Nov: "we are only looking at these leftover lines, not in UNCLEAR"
- Example: none traced

### 2. Lines that are headings after all

- In this order: at most three words, no digit, and the text is a section word (`Spice Rub`); starts with makes, yields or serves; points to another recipe (`(see below)`); starts with `Header,` on boarshead.com; the phrase the capture left is a section word (`Optional Garnish`). The section words come from the master list NON-INGREDIENT and from `OPTIONAL-WORDS.csv` (11DEC).
- All five run before the line is read again.
- Code: `ingredient-cleanup/capture-v3/leftover_pass_v15.py:one_food:175` (14DEC), `ingredient-cleanup/capture-v3/leftover_pass_v15.py:heading_words:114` (14DEC), `ingredient-cleanup/capture-v3/leftover_pass_v15.py:sub_header:159` (14DEC)
- Ruling: PO 21 Nov
- Example: lines quoted from the code

### 3. Read again as printed

- The capture reading is repeated with the present master lists.
- Code: `ingredient-cleanup/capture-v3/leftover_pass_v15.py:one_food:175` (14DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:build:1882` (15DEC)
- Ruling: PO 21 Nov
- Example: none traced

### 4. Pomegranate seeds, and salt - pepper

- `Seeds from 1 pomegranate` → pomegranate seeds. `Salt - Pepper` → two foods.
- Code: `ingredient-cleanup/capture-v3/leftover_pass_v15.py:tie_rules:143` (14DEC)
- Ruling: PO 21 Nov ("review of the tie families")
- Example: lines quoted from the code

### 5. Text clean-ups

- "- To Grease" and all behind it is removed. Then an amount at the end is removed (`Lemon 1 uni`). Then quotation marks, `;` and `!` at the edge of a word are removed, not on a line with a question mark. The result counts only when a master food is found. The printed line does not change.
- Code: `ingredient-cleanup/capture-v3/leftover_pass_v15.py:text_variants:127` (14DEC), `ingredient-cleanup/capture-v3/leftover_pass_v15.py:with_tests:168` (14DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:drop_trailing_amount:972` (15DEC)
- Ruling: PO 21 Nov: "how can the script remove */* uni and * uni and all of the other measurements THAT ARE CLEAR IN THE STRINGS"
- Example: lines quoted from the code

### 6. Six rules that changed the food text were dropped

- Cut at a full stop, one comma part kept, "meat from", "gluten free" removed, brand before a dash, and "&" rewritten. Such lines stay unknown.
- Code: `ingredient-cleanup/capture-v3/leftover_pass_v15.py:text_variants:127` (14DEC)
- Ruling: PO 11 Dec
- Example: none

### 7. A new result keeps its optional mark

- The mark set by the capture stays. A line whose mark would change is not read again.
- Code: `ingredient-cleanup/capture-v3/leftover_pass_v15.py:main:246` (14DEC), `phase5/optional_line_key_v15.py:record_key:29` (14DEC)
- Ruling: PO 1 Dec for the state of an optional line
- Example: none traced

## Files read and written

- Read: `capture/lines.jsonl`, `capture/MIXED.csv`, `capture/UNCLEAR-LINES.csv`, the master lists, `input/masters/not-main/UNCLEAR.csv` (20DEC), `load/recipes.db`.
- Written in the work folder `leftover/`: `lines.jsonl`, `changes.csv`, `rules-result.csv`, `summary.csv`, `recipes.tsv`, and copies of `MIXED.csv` and `UNCLEAR-LINES.csv`.
