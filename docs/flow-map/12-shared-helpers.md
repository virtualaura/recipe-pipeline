# 12 Shared helpers: words, units and master lists

Functions that several line steps call. They look something up or compare two texts. The helper lists are CSV files in `input/masters/helper-files/`; the PO maintains them.

Traced on the 28 example lines, except where a rule says it is read from the code.

## Which step uses what

```mermaid
flowchart LR
    U(["UNITS.csv (13DEC)"]) --> US["Standard form of a unit (unit_standard, helper_lists.py (12DEC))"]
    Q(["QUALIFIERS.csv (14DEC)"]) --> QL["Qualifier words (clause_role, recipes/capture.py (28DEC))"]
    O(["OPTIONAL-WORDS.csv (11DEC)"]) --> OL["Optional headings and labels (line_optional, line_optional_v15.py (14DEC))"]
    N(["NUMBER-WORDS.csv (10DEC)"]) --> NL["Number words (number_word_map, helper_lists.py (12DEC))"]
    S(["SITE-RULES.csv (10DEC)"]) --> SL["Rules for one site (site_heading_match, helper_lists.py (12DEC))"]
    M(["Master lists, mapped/ first"]) --> ML["One entry per food (load_masters, masters_io_v15.py (28DEC))"]
    US --> C["Capture"]
    QL --> C
    OL --> C
    NL --> C
    SL --> C
    ML --> C
    US --> W["Line writer"]
    OL --> W
    ML --> W
```

## Rules

### 1. Every unit gets its standard form from one list

- `cups` is stored as printed, with the standard `cup`. A capital `T` alone is a tablespoon, a small `t` a teaspoon. A word that is not on the list has no standard; none is guessed.
- Code: `phase5/helper_lists.py:units:108` (12DEC), `phase5/helper_lists.py:unit_standard:118` (12DEC), `phase5/helper_lists.py:standard:94` (12DEC), `phase5/helper_lists.py:_key:85` (12DEC), `phase5/helper_lists.py:is_unit:126` (12DEC), `phase5/lines_v15.py:std_unit:71` (14DEC), `phase5/units.py:std_unit:155` (14DEC)
- Ruling: PO 4 Nov for `T`; PO 7 Dec for "never a guess"
- Example: `2 tablespoons soy sauce` → unit `tablespoons`, standard `tbsp`

### 2. The loader has its own unit list

- The loader takes the standard from the list in `phase5/units.py` (14DEC), the other steps from `UNITS.csv` (13DEC). The line writer sets every standard again from `UNITS.csv` (13DEC), so the stored standard always comes from that file.
- Code: `phase5/units.py:std_unit:155` (14DEC), `recipes/ingredient_json_write.py:fix_standards:165` (28DEC)
- Ruling: PO 26 Nov ("the one shared unit table")
- Example: `2 cloves garlic, minced`: both give `clove`

### 3. Master lists: one entry per food, with up to three labels

Read from the code; the lists are loaded once, before the first line.

- Within one file, spellings that differ only in capitals count as one food; the spelling with the most recipes is kept.
- A food on several files keeps the labels of all of them, at most three. A parent label beside its child is dropped.
- A food on the JUNK list is JUNK only.
- The folder `mapped/` goes before the main folder.
- A word that is both a heading word and a food keeps both; the line decides.
- Code: `phase5/masters_io_v15.py:load_masters:111` (28DEC), `phase5/masters_io_v15.py:merge:80` (28DEC), `phase5/masters_io_v15.py:labels_of:70` (28DEC), `phase5/masters_io_v15.py:read_folder_rows:47` (28DEC), `phase5/masters_io_v15.py:writer_foods:217` (28DEC)
- Ruling: PO 12 Dec ("label order does not matter"); 3 Dec for `mapped/` first
- Example: `2 tablespoons soy sauce` → `TOFU:SOY-SAUCE` and `WHEAT`

### 4. Texts are compared in small letters, without the final full stop

- The curly and the straight apostrophe are equal, and a comma counts as nothing. No spelling is corrected and no plural is turned into a singular when a food is looked up in the master lists.
- Code: `recipes/capture.py:key:181` (28DEC), `recipes/capture.py:run_key:194` (28DEC), `recipes/capture.py:clause_text:195` (28DEC), `recipes/capture.py:printed:196` (28DEC)
- Ruling: PO 19 Nov for the apostrophe; PO 9 Dec for the full stop. Part B `food-no-spelling-fixes`, matched by reading, not named in the code
- Example: `Salt` is found as `salt`; the stored food stays `Salt`

### 5. Plural and singular are equal only in the amount reader

- When the amount reader looks for a known food, `eggs` and `egg` count as the same. This does not touch the stored food.
- Code: `phase5/foodname.py:base:40` (28DEC), `phase5/foodname.py:singular:25` (28DEC), `phase5/foodname_v15.py:base:41` (28DEC), `phase5/foodname_v15.py:singular:26` (28DEC)
- ‼️ REMOVE IN v1. Ruling: against the PO's rulings. PO 28 Dec: "not what we want, ever"; the masters hold both forms. To be removed: #687, `docs/CC-PLURAL-ENDINGS-REVIEW-28DEC2026.md` (28DEC). The ruling of 25 September named in the code is about the stored food only.
- Example: `2 eggs`

### 6. The line is cleaned for reading; the printed line stays

- Emoji, checkboxes, quotation marks and dashes at the edges, and invisible characters are left out of the reading copy. A dash glued to an amount gets spaces: `Water–3/4 cup` is read as `Water – 3/4 cup`. ® and ™ stay. When the cleaned text differs from the printed line it is stored beside it as `raw_clean`.
- Code: `phase5/raw_clean_v15.py:clean_raw:104` (19DEC), `phase5/raw_clean_v15.py:split_glued_dash:50` (19DEC), `phase5/raw_clean_v15.py:split_glued_unit:83` (19DEC), `phase5/raw_clean_v15.py:needs_clean_raw:116` (19DEC)
- Ruling: PO 03-NOV, PO 05-NOV, PO 19 Dec. Part B `never-rewrite-text`, matched by reading, not named in the code
- Example: `"Salt (optional)"` → `Salt (optional)`

### 7. A line is optional when the page says so

- In this order: the word "optional" on the line, but not in "plus more … optional"; the line starts with optionally, suggested, suggestion; "optionally omitted"; a label before a colon that is on the list, such as `Garnish:`; a section heading that is on the list.
- Code: `phase5/line_optional_v15.py:line_optional:55` (14DEC), `phase5/line_optional_v15.py:optional_reason:36` (14DEC), `phase5/line_optional_v15.py:_list:30` (14DEC), `phase5/helper_lists.py:optional_word_texts:597` (12DEC), `phase5/helper_lists.py:heading_key:807` (12DEC), `phase5/helper_lists.py:_rows_lang:577` (12DEC), `phase5/helper_lists.py:_lang_ok:557` (12DEC), `phase5/helper_lists.py:read_rows:56` (12DEC)
- Ruling: PO 10-11 Dec
- Example: `1/2 cup powdered sugar` is optional through its heading `Glaze: (Optional)`

### 8. The same line is read once

- Two printed lines with the same text and the same optional mark share one capture result. On boarshead.com lines that start with `Header,` the site counts too.
- Code: `phase5/optional_line_key_v15.py:line_key:23` (14DEC), `phase5/optional_line_key_v15.py:record_key:29` (14DEC), `phase5/optional_line_key_v15.py:ws:19` (14DEC)
- Ruling: no ruling found
- Example: `2 eggs` stands in many recipes and has one capture record

### 9. Rules for one site stand in one file

- Active: `Header,` on boarshead.com is a heading; the label rule for recipecialist.com; the count rule for vivachefs.com. performancefoodservice.com is listed but not active.
- Code: `phase5/helper_lists.py:site_rules:497` (12DEC), `phase5/helper_lists.py:site_heading_match:536` (12DEC), `phase5/helper_lists.py:site_line_rule_domains:521` (12DEC)
- Ruling: PO 25 Nov (boarshead.com "not global"); PO 20-OCT (performancefoodservice.com parked)
- Example: `Header, For the sauce`, quoted from `SITE-RULES.csv` (10DEC)

### 10. Number words count as amounts

- `one`, `two`, `half` and the other words on `NUMBER-WORDS.csv` (10DEC) start an amount just as a digit does.
- Code: `phase5/helper_lists.py:number_word_map:614` (12DEC)
- Ruling: Controller review 13 Dec, v14a spec 4.1
- Example: none of the 28 lines starts with a number word

### 11. Text to a number

- `1 1/2`, `½`, `1,5` and `2 to 3` become numbers: lowest and highest. `225/8` is not a number, because it is two measures. The quantity text itself is not changed.
- Code: `phase5/quantities_v15.py:parse_quantity:79` (14DEC), `phase5/quantities_v15.py:_number:50` (14DEC), `phase5/quantities_v15.py:_tidy:73` (14DEC)
- Ruling: no ruling found
- Example: `1-1/2 cups all-purpose flour` → `1 1/2`, lowest and highest 1.5

### 12. What the state of a food and a line means

- A food with a master entry is approved, one on a non-food list is rejected, one without an entry is unknown. With "and" the line is as good as its weakest food; with "or", as its best one. With both, the written structure decides.
- Code: `phase5/line_state_v15.py:food_state:29` (15DEC), `phase5/line_state_v15.py:writer_food_state:40` (15DEC), `phase5/line_state_v15.py:combine:49` (15DEC), `phase5/line_state_v15.py:expr:56` (15DEC), `phase5/line_state_v15.py:term:62` (15DEC)
- Ruling: PO 1 Dec for an optional line, read as "or"
- Example: `Salt and pepper to taste` → both approved, line approved

## Points to check

- **Control characters are not removed.** The cleaning drops symbols, formatting characters and invisible characters, but not control characters such as U+0002. `[U+0002][U+0002] Pepper to taste` keeps them in the stored `phrase`.
