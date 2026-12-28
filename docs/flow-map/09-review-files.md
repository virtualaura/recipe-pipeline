# 09 Review lists

The ingredient lines of a run go in, as the food reading left them. Five lists for the PO come out: foods that matched two master foods (`TIES.csv` (20DEC)), foods with no master row (`TO-CLASSIFY.csv` (20DEC), `LEFTOVERS.csv` (20DEC)), lines with two amounts and two foods (`UNCLEAR.csv` (20DEC)), and lines read as headings (`HEADINGS.csv` (20DEC)). `venv/bin/python -m pipeline records --all --review-files` starts it, after the recipes are merged. A separate program, `input/masters/not-main/promote_classified_15DEC2026.py` (15DEC), moves classified rows of `TO-CLASSIFY.csv` (20DEC) into the master files.

Read from the code, not traced.

## Chart

One printed line. The promote program is not in the chart. "Not listed" means that the food is written to none of the five lists, so the PO does not see it there. Red boxes are foods without a master food that no list shows. Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["One printed line of the run"]) --> H{"Read as a heading? (main, ingredient-cleanup/capture-v3/write_headings_csv_v15.py (14DEC))"}
    H -->|yes| HL(["HEADINGS.csv (20DEC), with a category"])
    H -->|no| N{"Is the line marked as having no food? (classify, ingredient-cleanup/capture-v3/build_to_classify_v15.py (14DEC))"}
    N -->|yes| N1["Not listed: no food on the line, for example a pointer to another recipe"]
    N -->|no| F["Each food of the line, one by one"]
    F --> M{"Does it have a master food?"}
    M -->|yes| M1["Not listed: the food is known, nothing to decide"]
    M -->|no| S{"Non-Latin text, a product code or a scientific name?"}
    S -->|yes| S1["Not listed, though without a master food"]:::stop
    S -->|no| O{"Could the and/or structure of the line be read?"}
    O -->|no| OX["Not listed, though without a master food; only counted in STEP6-COUNTS.csv (20DEC)"]:::stop
    O -->|yes| U{"Two amounts and two foods, without and/or?"}
    U -->|yes| UL(["UNCLEAR"])
    U -->|no| T{"Two master foods of the same length?"}
    T -->|yes| TL(["TIES"])
    T -->|no| P{"Is the line approved through another food?"}
    P -->|yes| P1["Not listed, though without a master food: the line is approved through another food"]:::stop
    P -->|no| Q{"Does the line have an amount? (printed_amount, ingredient-cleanup/capture-v3/build_to_classify_v15.py (14DEC))"}
    Q -->|yes| CL(["TO-CLASSIFY"])
    Q -->|no| LL(["LEFTOVERS"])
    UL --> J{"Is the food already in JUNK.csv (15DEC)? (main, ingredient-cleanup/capture-v3/build_to_classify_v15.py (14DEC))"}
    TL --> J
    CL --> J
    LL --> J
    J -->|yes| J1["Not listed: already known as junk"]
    J -->|no| W(["One row per food, in one list, with earlier notes and review marks"])
    A -. "read from" .-> Q0[("leftover-all/lines.jsonl in the work folder")]:::db
    HL -.-> Q1[("input/masters/not-main/")]:::db
    W -.-> Q1
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

## Order

1. The lines of every part of the run are joined into one set.
2. Lines with no food, such as headings, are set aside from the four food lists.
3. Each food without a master food is looked at, one by one, also when its line has several foods.
4. Foods on a line whose and/or structure could not be read are counted, and go to no list.
5. Each remaining food gets a list: first `UNCLEAR`, then `TIES`, then `TO-CLASSIFY` or `LEFTOVERS`.
6. The same food from many lines becomes one row, in one list.
7. A food already in `JUNK.csv` (15DEC) is dropped.
8. Notes and review marks from the previous lists are carried over.
9. The four food lists are written new.
10. The heading lines are grouped, given a category, and written to `HEADINGS.csv` (20DEC).
11. Separately, when started by hand, the promote program copies classified rows into the master files and removes them from `TO-CLASSIFY.csv` (20DEC).

## Rules

### The lists hold this run only

- The lists are made from the lines of the current run. A food that is not in this run leaves the lists. They are written only with `--review-files`, and not in a dry run.
- Code: `pipeline/records.py:review_files:202` (28DEC), `pipeline/records.py:cmd:221` (28DEC)
- Ruling: no ruling found
- Example: none yet

### A line without a food goes to none of the four food lists

- A line marked as having no food (a heading, or a line that points to another recipe) is passed over. So is a food marked as non-Latin text, a product code or a scientific name.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC)
- Ruling: PO 9 Dec, "NON-LATIN / SKU / binomial (and other stamped skips) — not a holding row".
- Example: none yet

### Only foods without a master food are listed

- A food that already has a master food is passed over. On a line with several foods, each food is judged alone.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC)
- Ruling: no ruling found
- Example: test record in `ingredient-cleanup/capture-v3/test_build_to_classify_v15.py` (14DEC): in "mint or zzqa and zzqb", mint has a master food, and only the two invented foods are counted.

### Foods on a line with an unreadable and/or structure go to no list

- The food reading writes these lines to `MIXED.csv` in the run folder. Their foods are counted in `STEP6-COUNTS.csv` (20DEC) and appear in none of the five lists. The line is recognised by its printed words and its optional mark; a line starting with "Header," also by its site.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC), `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:write_mixed:2046` (15DEC)
- Ruling: no ruling found
- Example: test "v5 required MIXED reading is c (2 foods)" in `ingredient-cleanup/capture-v3/test_build_to_classify_v15.py` (14DEC).

### UNCLEAR: two amounts and two foods, with no "and" or "or"

- The food reading looks, on a line that starts with an amount, for a second amount with a unit after the first food. When a different master food stands on each side, the line is unclear. The food column shows the food words with the second amount removed.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:two_amounts:733` (15DEC), `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC)
- Ruling: PO 1 Dec (#580): "there are 2 quantities, 2 measurements ... and two foods with NO AND/ OR ... has to go to UNCLEAR".
- Example: `input/masters/not-main/UNCLEAR.csv` (20DEC): "4 eggs 130 g caster sugar", listed as "eggs caster sugar".

### A food in UNCLEAR is not read a second time

- The next run gives this list to the second reading of unknown lines, which leaves those foods as they are.
- Code: `ingredient-cleanup/capture-v3/leftover_pass_v15.py:one_food:175` (14DEC), `ingredient-cleanup/capture-v3/leftover_pass_v15.py:several_foods:215` (14DEC)
- Ruling: PO 21 Nov, "we are only looking at these leftover lines, not in UNCLEAR".
- Example: none yet

### TIES: two master foods of the same length match

- When two or more master foods with the same number of words match different parts of the food text, and no longer one does, no food is chosen and the food goes to `TIES`. An empty food without that mark is not a tie and is dropped.
- Before a tie is declared, certain words are ignored, listed qualifier words are removed and the match is tried again, and a tie where every candidate is alcohol, junk or ignore is settled as that class.
- Code: `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:match_food:1092` (15DEC), `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC)
- Ruling: PO 9 Dec, "TIES only when leftover stamps `match_note=tie`. Empty `food` alone is not a tie."
- Example: `input/masters/not-main/TIES.csv` (20DEC): "80 millilitres curry broth (for the third stage)", listed as "curry broth".

### TO-CLASSIFY: no master food, and the line has an amount

- The food has no master row, and the line has any of: a stored quantity or unit; a first word with a digit, a fraction or a number word; an amount after the food; "about", "approx", "approximately" or "around" before a quantity; a unit as its first word.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:printed_amount:41` (14DEC), `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC)
- Ruling: PO 13 Dec 11:11 (spec 8 and 13).
- Example: `input/masters/not-main/TO-CLASSIFY.csv` (20DEC): "1 cup dairy-free milk", listed as "dairy-free milk". In the test file, "pinch black pepepr" lands here because "pinch" is a unit.

### LEFTOVERS: no master food, and no amount

- The food has no master row and its line has none of the amounts above.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC)
- Ruling: PO 13 Dec 11:11 (spec 8 and 13).
- Example: `input/masters/not-main/LEFTOVERS.csv` (20DEC): "Coriander 1 hand".

### An unmatched food on an approved line is dropped

- When the line as a whole is approved, for example because another food of an "or" line has a master food, a food that would go to `TO-CLASSIFY` or `LEFTOVERS` is not listed. A tie on an approved line is listed, with the label `TIES:OR`.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC)
- Ruling: no ruling found
- Example: test "v14 4.4.4 topping" in `ingredient-cleanup/capture-v3/test_build_to_classify_v15.py` (14DEC): "topping" in "whipped cream or topping, optional" is dropped on an approved line and goes to `LEFTOVERS` on an unknown line. `input/masters/not-main/TIES.csv` (20DEC) has "Oatly Matcha Oat Drink" as `TIES:OR`.

### A food on a rejected line is marked

- When the line is rejected because of another food, the label gets `:OR-FOOD-REJECT` after the list name.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:classify:91` (14DEC)
- Ruling: no ruling found
- Example: none yet

### One food is one row, in one list

- Lines are joined when the food text is the same, ignoring capitals and the kind of apostrophe. The list with the most recipe lines wins. If `LEFTOVERS` wins but any line belongs in `TO-CLASSIFY`, the row goes to `TO-CLASSIFY`. An equal count goes to the first of `TIES`, `TO-CLASSIFY`, `LEFTOVERS`, `UNCLEAR`.
- The `food` column shows the most frequent spelling. The `recipes` column adds the recipe lines of all cases.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:choose:155` (14DEC), `ingredient-cleanup/capture-v3/build_to_classify_v15.py:key:63` (14DEC), `ingredient-cleanup/capture-v3/build_to_classify_v15.py:main:194` (14DEC)
- Ruling: PO 13 Dec 11:11 (spec 13), for `TO-CLASSIFY` over `LEFTOVERS`.
- Example: test in `ingredient-cleanup/capture-v3/test_build_to_classify_v15.py` (14DEC): "½turmeric powder", with 5 lines without a stored amount and 1 with "1 tsp", goes to `TO-CLASSIFY`.

### A food already in JUNK.csv is not listed

- The row is left out of all four lists when its text equals a food in `JUNK.csv` (15DEC).
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:junk_keys:73` (14DEC), `ingredient-cleanup/capture-v3/build_to_classify_v15.py:main:194` (14DEC)
- Ruling: no ruling found
- Example: none yet

### Notes and review marks are carried over

- When the food was in any of the four lists before, a filled `note`, `review` or `validated` is kept. Up to three example lines come from this run; free places are filled from the previous row. The other columns, including both classification columns and `rank`, are not carried.
- Code: `ingredient-cleanup/capture-v3/build_to_classify_v15.py:apply_carry:182` (14DEC), `ingredient-cleanup/capture-v3/build_to_classify_v15.py:merge_examples:167` (14DEC), `ingredient-cleanup/capture-v3/build_to_classify_v15.py:prior_by_key:78` (14DEC)
- Ruling: no ruling found
- Example: `input/masters/not-main/TO-CLASSIFY.csv` (20DEC): "stock" keeps the review text of a run of 9 December.

### HEADINGS: every line read as a heading

- Each printed line marked as a heading is listed, one row per text, ignoring capitals and extra spaces. A line marked as pointing to another recipe is not included. The whole file is overwritten and nothing is carried over.
- Code: `ingredient-cleanup/capture-v3/write_headings_csv_v15.py:main:118` (14DEC), `ingredient-cleanup/capture-v3/write_headings_csv_v15.py:food_key:60` (14DEC)
- Ruling: PO 13 Dec 12:35, "create masters/not-main/HEADINGS.csv from leftover headings"; PO 13 Dec 12:53, overwrite.
- Example: `input/masters/not-main/HEADINGS.csv` (20DEC): "Oil for frying".

### A heading gets the first category that fits

- The categories are tried in this order:
  - `REFERENCE`: "(see below)", "(see above)", "(see notes)", "(see recipe ...)", "recipe below", "recipe above", "recipe follows", or a page number;
  - `INGREDIENTS`: starts with "ingredients";
  - `OPTIONAL`: "optional" or "optionally";
  - `GARNISH`: "garnish", "garnishes" or "garnishing";
  - `AS-NEEDED`: "as needed", "as required", "as desired", "if desired", "if needed";
  - `FOR`: the word "for";
  - `TO`: "to serve", "to finish", "to decorate".
- Without any of these the category is empty. It is a label only; it does not change the line.
- Code: `ingredient-cleanup/capture-v3/write_headings_csv_v15.py:category:41` (14DEC)
- Ruling: no ruling found
- Example: `input/masters/not-main/HEADINGS.csv` (20DEC): "Fresh parsley for garnish (optional)" is `OPTIONAL`, and "Fresh parsley for garnish" is `GARNISH`.

### A heading that ends a recipe is marked LAST-ROW

- `LAST-ROW` is set when the text is the last ingredient line of at least one English recipe in `state/phase5.db`. It applies to the whole row, also when the text stands elsewhere in other recipes. Up to three recipe addresses are added.
- Code: `ingredient-cleanup/capture-v3/write_headings_csv_v15.py:scan_recipes:88` (14DEC), `ingredient-cleanup/capture-v3/write_headings_csv_v15.py:last_raw:77` (14DEC)
- Ruling: PO 13 Dec 12:47, "LAST-ROW when that heading key is the last ingredient line of a recipe".
- Example: `input/masters/not-main/HEADINGS.csv` (20DEC): "Water as needed".

### A heading that is also a master food shows the master file

- When the whole heading text equals a food in a main master file, `master_file` names the first such file in alphabetical order. The files in `mapped/` are not read. The line stays a heading.
- Code: `ingredient-cleanup/capture-v3/write_headings_csv_v15.py:master_files:64` (14DEC)
- Ruling: no ruling found
- Example: `input/masters/not-main/HEADINGS.csv` (20DEC): "Vegetable oil for frying" shows `OILS.csv` (09DEC).

### Promote: a TO-CLASSIFY row counts as classified when it starts with a known class

- The first cells of the row are read as classes as long as they are in the program's class table; the part before a colon decides, so `SPICES:SALT` is `SPICES`. The next filled cell is the food, with its spelling unchanged. A row still labelled `TO-CLASSIFY`, or starting with an unknown class, stays in the list.
- `STAPLES-PO` is read as `STAPLE-PO`, and `BEANS&GRAINS:BEANS` as `BEANS&PULSES:BEANS`.
- Code: `input/masters/not-main/promote_classified_15DEC2026.py:parse_row:98` (15DEC), `input/masters/not-main/promote_classified_15DEC2026.py:looks_like_class:72` (15DEC), `input/masters/not-main/promote_classified_15DEC2026.py:top_of:65` (15DEC)
- Ruling: PO 15-DEC-2026, "Food strings unchanged."
- Example: none yet

### Promote: a food with several classes gets a row in each master file

- Each class has its file. Spices, vegetables, herbs, meat, fish, seeds and nuts, beans, fruit, grains, tofu and tea are also written to the file of the same name in `mapped/`. In each file, the class of that file comes first and one other class goes in the second column. The new row is marked validated.
- Code: `input/masters/not-main/promote_classified_15DEC2026.py:paths_for_label:87` (15DEC), `input/masters/not-main/promote_classified_15DEC2026.py:primary_for_file:146` (15DEC), `input/masters/not-main/promote_classified_15DEC2026.py:main:162` (15DEC)
- Ruling: PO 15-DEC-2026, "Multi-class → one row per matching master file".
- Example: the program's own text: "Pâte Sucrée → WHEAT, DAIRY, SUGAR".

### Promote: a food already in the master file is not added twice

- The comparison ignores capitals and outer spaces. The row is removed from `TO-CLASSIFY.csv` (20DEC) in either case.
- Code: `input/masters/not-main/promote_classified_15DEC2026.py:load_foods:130` (15DEC), `input/masters/not-main/promote_classified_15DEC2026.py:fold:61` (15DEC), `input/masters/not-main/promote_classified_15DEC2026.py:main:162` (15DEC)
- Ruling: no ruling found
- Example: none yet

## Points to check

- The promote program reads and writes the master files of another folder, `/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters`, not `input/masters` of this repository.
- A class the PO writes in one of the four lists is not carried into the next run. The next lists show the list name again, unless the row was promoted first.
- With three or more classes, only one other class is written next to the main one in each file. The program prints these foods.
- A carried note can describe an earlier list. `input/masters/not-main/TO-CLASSIFY.csv` (20DEC) has "Ragu Homestyle Sauce" with the note "tie", and `TIES.csv` (20DEC) has "streusel topping" with the note "no master row". The `review` text can likewise name an older run.
- Lines that point to another recipe, and lines with an unreadable and/or structure, appear in none of the five lists.
- The `recipes` column counts recipe lines, so a line printed twice in one recipe counts twice.
- `--review-files` is described as "for a run on all recipes". The code does not check this; after a run on a few recipes the lists hold only those.
- A part of a run with no English recipe has no reading output. `review_files` opens that output for every part, so it would stop there, after the merge. This is read from the code, not tested.
- The four food lists are copied to a backup only when no backup exists yet, so the backup holds the first version, not the previous one.
- When a list has other column names than expected, the program stops with the message "nothing written". `STEP6-COUNTS.csv` (20DEC), and any list before that one, has been written by then.

## Files read and written

- Read: `leftover/lines.jsonl`, `MIXED.csv` and `UNCLEAR-LINES.csv` of every part of the run, joined in `leftover-all/` in the run's work folder.
- Read: `state/phase5.db` (addresses and last lines, for `HEADINGS.csv` (20DEC)), `input/masters/JUNK.csv` (15DEC), and the main master files.
- Read and written: `input/masters/not-main/TIES.csv` (20DEC), `TO-CLASSIFY.csv` (20DEC), `LEFTOVERS.csv` (20DEC), `UNCLEAR.csv` (20DEC).
- Written: `input/masters/not-main/HEADINGS.csv` (20DEC), `input/masters/not-main/STEP6-COUNTS.csv` (20DEC), and one `.bak-before-v4-fresh` copy per food list.
- Promote, read and written: `not-main/TO-CLASSIFY.csv` (20DEC), the main master files and `mapped/` in `/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters`.
