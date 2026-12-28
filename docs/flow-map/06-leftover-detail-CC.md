# 06 Leftover pass, in detail: every rule applied to an unknown line

This file lists each decision and each text change of the leftover pass, one rule at a time, in the order the code runs. The overview is `docs/flow-map/06-leftover.md`.

**How the examples were made.** `venv/bin/python tools/flow_map_leftover_detail.py` runs the functions of the step and writes four files in `docs/flow-map/`. The column `rule` holds the numbers used here.

- `leftover-detail-cases.csv`: written example lines, with the state after the capture and the result of the leftover rule.
- `leftover-detail-checks.csv`: the smaller functions, one call per row.
- `leftover-detail-lines.csv`: the 2,299 unknown lines of the sample run `work/v0.1-check-line-writer`, read again. The results equal `changes.csv` of that run, with 0 differences.
- `leftover-detail-carry-over.csv`: and/or lines read after two different previous lines (see E2).

`zzq` stands for a word that is on no list. "Sample" marks a real line of that run. "From the code" marks a rule that was read and not run on its own.

**What happened to the 2,299 sample lines.**

- 29 were not read again, because they are on `UNCLEAR-LINES.csv`.
- 2,230 were read again and stayed unknown: 2,194 with one food, 36 with several.
- 40 got a result: pointer to a recipe (B4) 16, punctuation (D5) 12, pomegranate seeds (D1) 5, makes / serves (B3) 4, amount at the end (D4) 2, read again as printed (C1) 1.
- B2, B5, B6, D2 and D3 decided no line of the sample.

## The whole flow

```mermaid
flowchart TD
    A(["Line from the capture"]) --> A1{"A1-A4. Unknown, and may it be read again?"}
    A1 -->|no| Z(["Copied unchanged"])
    A1 -->|yes| A5{"A5. Does the record hold a list of foods?"}
    A5 -->|"no: one food"| B1{"B1. Phrase on UNCLEAR.csv?"}
    B1 -->|yes| Z
    B1 -->|no| B{"B2-B6. Heading or pointer?"}
    B -->|yes| H(["Approved, no food"])
    B -->|no| C{"C. Printed line read again by the capture: approved or reject?"}
    C -->|yes| K(["New result"])
    C -->|no| D{"D1-D5. Does a text rule give a result?"}
    D -->|yes| K
    D -->|no| Z
    A5 -->|"yes: several foods"| E["E1-E5. Each unknown food read again"]
    E --> E6{"E6. New state of the line still unknown?"}
    E6 -->|yes| Z
    E6 -->|no| K
    H --> F["F. Result written"]
    K --> F
    Z --> F
```

C, D3, D4 and D5 send a text through the whole capture reading. E sends one phrase through its second half. That reading is written out rule by rule in R1 to R43.

## A. Is the line read again?

Code: `recipes/leftover.py:main:185`. The first "no" ends it; the line is then copied unchanged.

```mermaid
flowchart TD
    A(["Line"]) --> A1{"A1. State unknown?"}
    A1 -->|no| Z(["Copied unchanged"])
    A1 -->|yes| A2{"A2. On MIXED.csv?"}
    A2 -->|yes| Z
    A2 -->|no| A3{"A3. On UNCLEAR-LINES.csv?"}
    A3 -->|yes| Z
    A3 -->|no| A4{"A4. Optional mark the same when read now?"}
    A4 -->|no| Z
    A4 -->|yes| A5(["A5. Read again"])
```

- **A1. State.** Only `unknown` goes on. Approved, reject and pending lines are copied.
- **A2. MIXED.csv.** A line on the capture's list of and/or lines whose structure could not be read is copied. Lines are compared on three things: the printed line with spaces made single, the optional mark, and, only for a line starting `Header,`, the site.
- **A3. UNCLEAR-LINES.csv.** A line with two amounts, two foods and no "and" or "or" is copied. Same comparison as A2.
- **A4. Optional mark.** The mark is worked out again from the printed line and its group heading (R2). If it differs from the mark in the record, the line is copied and counted in `summary.csv`. Sample: 0 lines.
- **A5. One food or several.** A record with a filled `foods` list goes to E. Every other record goes to B.

## B. One food: is the line a heading or a pointer?

Code: `recipes/leftover.py:one_food:114`. These rules run before any reading. The first yes decides.

**Result of B2 to B6.** State approved, no food, no qualifiers, class `NON-INGREDIENT:SUB-HEADER`, and the whole printed line as phrase. The reason is `pointer` for B4 and `heading` for the others (`sub_header:99`).

```mermaid
flowchart TD
    A(["Unknown line, one food"]) --> B1{"B1. Phrase on UNCLEAR.csv?"}
    B1 -->|yes| U(["Stays unknown"])
    B1 -->|no| B2{"B2. At most 3 words, no digit, a section word?"}
    B2 -->|yes| H(["Heading"])
    B2 -->|no| B3{"B3. Starts with makes, yield, yields or serves?"}
    B3 -->|yes| H
    B3 -->|no| B4{"B4. Points to a recipe, or to below / above?"}
    B4 -->|yes| P(["Pointer"])
    B4 -->|no| B5{"B5. Header, on boarshead.com?"}
    B5 -->|yes| H
    B5 -->|no| B6{"B6. Phrase is a section word, and 6 more tests hold?"}
    B6 -->|yes| H
    B6 -->|no| C(["To C"])
```

- **B1. Food on UNCLEAR.csv.** The phrase the capture left, in small letters, equals a `food` in `input/masters/not-main/UNCLEAR.csv`: the line stays unknown and nothing else runs. PO 21 Nov: "we are only looking at these leftover lines, not in UNCLEAR".
- **B2. Section word alone (H2).** All three must hold:
  - no digit in the printed line (a sign such as `½` is not a digit here);
  - at most three words;
  - the line is a section word, after spaces, `-`, `–`, `—` and `*` are removed at the start, those and `:` at the end, and letters are made small.
  - The section words are 2,941 texts: the foods of `NON-INGREDIENT.csv` with class `NON-INGREDIENT:SUB-HEADER`, and the texts of `OPTIONAL-WORDS.csv` of kind `heading`.
  - Example: `Rub` → heading.
- **B3. Makes, yield, yields, serves (Y1).** The line starts with one of these words. Anything may follow. Sample: `Makes about 1 ½ cups` → heading.
- **B4. Pointer to a recipe (P1).** The line contains one of:
  - a bracket that starts with "see recipe" or "see the recipe", with any text after it. Sample: `1-1/4 cups (300 ml) Confidence Mix (see recipe # 000551)`;
  - "(see below)", "(see above)", "(see the below)", "(see the above)". Sample: `3 tbsp dressing (see below)`;
  - "recipe below" or "recipe above" anywhere. Sample: `¼ cup kale pesto, recipe below`.
  - Not a pointer: `2 cups zzq mix (see notes)`.
  - The amount and the food name of such a line are not stored as a food; they remain in the printed line.
- **B5. `Header,` on one site (HD).** The line starts with exactly `Header, `, and `SITE-RULES.csv` has a heading rule for the site. The only such site is boarshead.com. `Header, 2 Cheddar Waffles` is a heading there; `Header, 2 zzqfood` on another site is not.
- **B6. The phrase is a section word (H1).** All seven must hold:
  1. the phrase differs from the printed line;
  2. the printed line has no digit and none of `½¼¾⅓⅔⅛⅜⅝⅞`;
  3. the phrase, trimmed as in B2 and also of `.` at the end, is a section word, "ingredient" or "ingredients";
  4. in the printed line the phrase has no comma directly before or after it;
  5. the phrase does not contain the word "rub";
  6. the printed line has no colon followed by a word;
  7. the phrase stands in the printed line as written, with nothing but the word "optional" and punctuation in front of it.
  - Examples: `Glaze (optional)` → heading. `Rub (optional)` fails test 5. `Optional: Glaze` fails test 6.

## C. The printed line is read again

Code: `recipes/leftover.py:one_food:131`, `recipes/capture.py:build:1823`.

- **C1. Read again as printed (M0).** The printed line, with the amount the load stored, goes through R1 to R43. The result is kept when its state is approved or reject. A heading counts as approved, so no food is needed.
- **C2. What can differ from the first reading.** Two things:
  - the master lists, if they changed after the capture ran;
  - square brackets. The capture runs with switch `T34`, which reads `[ ]` as `( )`. The leftover pass does not set `T34`, so `[` stays a character of the word it touches. All other switches are the same (printed by the script).
  - Sample, the only M0 line: `1-1/2 cup [DOLE ® Frozen Fruit Frozen Blueberries`. The capture found a tie; with the `[` kept, the text equals a JUNK entry that starts with `[`.

## D. One food: text rules

They run only when C gave no result, in this order. The first result is kept.

**Each rule starts from the printed line, or for D1 and D2 from the phrase the capture left.** They do not build on each other: D4 does not get the text D3 shortened, and D5 does not remove an amount at the end.

**D3, D4 and D5 need a master food.** Their result counts only when the state is approved or reject and `master_food` is filled. The printed line is put back in the record; phrase and food come from the changed text.

```mermaid
flowchart TD
    A(["No result in C"]) --> D1{"D1. Seeds from / of a pomegranate?"}
    D1 -->|yes| K(["Result kept"])
    D1 -->|no| D2{"D2. Exactly Salt - Pepper?"}
    D2 -->|yes| K
    D2 -->|no| D3{"D3. '- to grease' cut: master food found?"}
    D3 -->|yes| K
    D3 -->|no| D4{"D4. Amount at the end cut: master food found?"}
    D4 -->|yes| K
    D4 -->|no| D5{"D5. Punctuation at word edges removed: master food found?"}
    D5 -->|yes| K
    D5 -->|no| U(["Stays unknown"])
```

- **D1. Pomegranate seeds (PS).** Code: `tie_rules:84`.
  - Test: the phrase starts with "seed" or "seeds" (or "the seeds"), then "from" or "of", then later "pomegranate(s)". Between them only these may stand: numbers and fractions, a, an, the, one, two, three, four, half, whole, small, medium, large, sized, leftover, about, of.
  - Result: food `pomegranate`, master food `pomegranate seeds`. The phrase stays.
  - Examples: `Seeds of 1 large pomegranate` → yes. `Seeds from 1 ripe pomegranate` → no, because of "ripe".
- **D2. Salt - Pepper (SP).** Code: `tie_rules:84`.
  - Test: the phrase is exactly "salt", a dash with spaces around it, "pepper". Capital letters do not matter.
  - Result: two foods joined by "and". Any other word stops the rule: `Salt - Black Pepper` is not matched.
- **D3. "- To Grease" (TG).** Code: `one_food:141`.
  - A dash followed by "to grease", and everything after it, is removed. The rest goes through R.
  - Example: `Ghee - To Grease` → `Ghee` → ghee.
- **D4. Amount at the end (T27).** Code: `text_variants:69`, `recipes/capture.py:drop_trailing_amount:917`.
  - The printed line goes through R once more with one extra step after R22. That step removes `,` and dashes at the end of the phrase, then the first that applies:
    1. a number and a unit or count word: `Lemon 1/2 uni` → `Lemon`;
    2. a number written against a unit: `Penne 250g` → `Penne`;
    3. a number alone, unless it holds `%`: `Lemon 1` → `Lemon`; `Sour Cream 14%` stays.
  - A `,`, dash or `x` then left at the end is removed too: `Lemon x 2` → `Lemon`. At least one word must remain.
  - Sample: `White Balsamic vinegar Maison Brémond 1830` → `White Balsamic vinegar Maison Brémond` → white balsamic vinegar.
- **D5. Punctuation at word edges (N3).** Code: `text_variants:69`, pattern `EDGE:66`.
  - Not tried when the line contains `?`, or when nothing would change.
  - Removed: `;`, `!`, and straight or curly quotation marks and apostrophes, one or more together, when they stand:
    - at the start of a word, unless a digit follows;
    - at the end of a word, unless a digit stands before them (so `9"` stays).
  - Marks inside a word stay. The new text goes through R. The step of D4 is off.
  - Sample: `One tablespoon of milk;` → milk. `3 fresh lambs' kidneys` → lambs kidneys.
  - An and/or line is looked up in `AND-OR-PHRASES.csv` by its printed text (R14). The changed text is not in that file, so the reading ends as pending and is not kept. Check: `2 cups blueberries and raspberries` is approved; with `;` behind it, pending. The same holds for D3 (from the code).

## E. Several foods

Code: `recipes/leftover.py:several_foods:154`. The heading rules B2 to B6 do not run. Neither does "- to grease" (D3).

```mermaid
flowchart TD
    A(["Next food of the line"]) --> E1{"E1. Has a master food, no phrase, or on UNCLEAR.csv?"}
    E1 -->|yes| N(["Left as it is"])
    E1 -->|no| E2{"E2. Phrase read again: one food with a master?"}
    E2 -->|yes| K(["Food replaced"])
    E2 -->|no| E3{"E3. Pomegranate seeds?"}
    E3 -->|yes| K
    E3 -->|no| E4{"E4. Amount at the end removed: one food with a master?"}
    E4 -->|yes| K
    E4 -->|no| E5{"E5. Punctuation removed: one food with a master?"}
    E5 -->|yes| K
    E5 -->|no| N
    N --> M{"More foods?"}
    K --> M
    M -->|yes| A
    M -->|no| E6["E6. State of the line"]
```

- **E1. Which foods.** A food that has a master entry is left alone. So is one with an empty phrase, and one whose phrase is on `UNCLEAR.csv`; only that food is skipped, not the line.
- **E2. Phrase read again (M0).** The phrase goes through R16 to R40 as a phrase of an and/or line (the differences are named there). Kept only when exactly one food comes back and it has a master entry. The old phrase text is kept.
  - **The amount used is the one of an earlier line.** The rules that look at the stored amount (R18, R19, R21, R22, R27, R28e, R35, R36) use the last line that went through R1, not this line. The result can therefore depend on line order.
  - Sample: `½ cup sliced Spanish olives + 1 cup of brine`. After a line without an amount, "brine" is accepted and the line is approved. After `1 cup milk`, or with its own amount, it stays unknown.
  - Of the 36 and/or lines of the sample, this one gives a different result (`leftover-detail-carry-over.csv`).
- **E3. Pomegranate seeds.** As D1. "Salt - Pepper" gives two foods and is not accepted here.
- **E4. Amount at the end.** As D4, on the phrase.
- **E5. Punctuation.** As D5, on the phrase. After E4 and E5 the phrase stored is the shortened one: `milk;` → `milk`.
- **E6. State of the line.** If no food changed, the line stays as it was. Otherwise each food is approved, unknown or reject (R41), and:
  1. optional line: the best state counts (approved, then unknown, then reject). `zzqfood` and `milk`, optional → approved;
  2. "and": the worst state counts. The same two, not optional → unknown;
  3. "or": the best state counts;
  4. mixed "and" and "or": the written structure is worked out, "and" as worst, "or" as best. `(1 OR 2) AND 3` is readable. If the structure cannot be read, the line stays as it was: `1 OR 2` for three foods.
  - A structure is readable when it holds only numbers, AND, OR and brackets, the brackets close, and every food number appears (`structure_ok:1711`).

## F. What is written

Code: `recipes/leftover.py:main:225`.

- **F1. When a result is kept.** Only when the new state is not unknown.
- **F2. What stays from the old record.** The optional mark, the site of a `Header,` line and the number of recipe lines.
- **F3. Safety stop.** The program stops when a line's key changed (printed line, optional mark, site), or when two records have the same key.
- **F4. lines.jsonl.** Every line, changed or not, in the order of the capture.
- **F5. changes.csv.** One row per changed line: rule, printed line, old phrase, food and master food, class, state, recipe lines. Several rules on one line are joined with `+`.
- **F6. rules-result.csv.** Lines and recipe lines per rule and new state.
- **F7. recipes.tsv.** For each English recipe, its lines are looked up by key and counted per state. A line that is not found counts as "missing".
- **F8. summary.csv.** Recipe lines per state before and after, recipes with every line approved, and the lines of A4.
- **F9. Copies.** `MIXED.csv` and `UNCLEAR-LINES.csv` are copied. `masters-files.csv` records the rows and checksum of each master list.

## R. The reading that C, D and E use

C, D3, D4 and D5 start at R1. E starts at R16. Code is in `recipes/capture.py` unless another file is named.

```mermaid
flowchart TD
    A(["Text"]) --> R1["R1-R3. Cleaned; optional mark; such as dropped"]
    R1 --> R6{"R6. Site heading rule?"}
    R6 -->|yes| H(["Heading"])
    R6 -->|no| R7{"R7. Amount alone?"}
    R7 -->|yes| U(["Unknown"])
    R7 -->|no| R8{"R8. Heading words?"}
    R8 -->|yes| H
    R8 -->|no| R9{"R9. No stored amount, and none of 7 exceptions?"}
    R9 -->|yes| H
    R9 -->|no| R10["R10. Count after the food set aside"]
    R10 --> R11{"R11-R13. Instruction, line start, or title in stars?"}
    R11 -->|yes| H
    R11 -->|no| R14{"R14. and / or outside brackets?"}
    R14 -->|yes| S{"On AND-OR-PHRASES.csv?"}
    S -->|no| PE(["Pending"])
    S -->|yes| PH["Each phrase of the file"]
    R14 -->|no| R15["R15. Side of the colon chosen"]
    PH --> R16
    R15 --> R16["R16. Brackets and ; clauses taken off"]
    R16 --> R17["R17-R22. Amount words removed"]
    R17 --> R23["R23-R26. Commas and juice / zest of"]
    R23 --> R27["R27-R28. Phrase cleaned"]
    R27 --> R29{"R29. Another language?"}
    R29 -->|yes| U
    R29 -->|no| R30["R30-R32. Food looked up"]
    R30 --> R33["R33-R40. Entry checked, food text and qualifiers"]
    R33 --> R41["R41-R42. State; percentages"]
    R41 --> R43{"R43. Unknown?"}
    R43 -->|"yes, first time"| AG["Read once more with R4, R5 and R28c on"]
    AG --> R1
    R43 -->|no| O(["Result"])
```

### Cleaning and headings

- **R1. Cleaning.** Code: `phase5/raw_clean_v15.py:clean_raw`. In this order:
  1. Seven control characters (U+0091 to U+0097) become quotation marks, a bullet or dashes: `Butter[U+0096] 2 tbsp` → `Butter – 2 tbsp`.
  2. `°` stays only in `n°` or `N°` before a number. `110° F` → `110 F`.
  3. Emoji, symbols and invisible characters are removed. `®` and `™` stay.
  4. Removed: list marks and quotation marks at the start (`-`, `–`, `—`, `*`, `•`, `▪`, `◦`, `"`, `''`); `"` or `--` at the end; two or more `"` together; `--` between spaces.
  5. A dash between a food word and an amount gets spaces: `Water-3/4 cup` → `Water - 3/4 cup`. Not changed: web addresses, words under 3 letters (`V-8`), "omega", number words, ranges, and a hyphen with no unit after the number (`Level-1`).
  6. After such a dash a number and its unit are separated: `Sugar – 1cup` → `Sugar – 1 cup`. Not changed: `1 cup – 200g flour`.
  7. Spaces are made single.
- **R2. Optional mark.** Code: `phase5/line_optional_v15.py:optional_reason`. Optional when one holds:
  - the word "optional" is in the line, unless "plus more" stands before it;
  - the line starts with "optional" or "optionally";
  - it says "optionally omitted" or "optionally be omitted";
  - the text before the first colon is a label: garnish(es), for garnish, for serving, optional(s), serve with, to serve;
  - the group heading is a `heading` text of `OPTIONAL-WORDS.csv`.
- **R3. "Such as" dropped.** A bracket that starts with "such as" is removed. Otherwise "such as" and everything after it is removed. `1 cup cheese, such as cheddar and brie` → `1 cup cheese`.
- **R4. Dash before an amount (T4n, second reading only).** A dash written against a word and followed by a space and a number is removed: `Oil- 1 tbsp` → `Oil 1 tbsp`.
- **R5. Words between dashes or colons (T28, second reading only).** The whole line is 1 to 40 characters without a digit, colon or dash, and ends in a dash or colon: heading. `Dressing-`, `Filling:`, `-DOUGH-`.
- **R6. Site heading rule (T32).** Needs the site of the line. The leftover pass gives no site here, so the rule never fires; B5 takes its place.
- **R7. Amount alone.** One number, a fraction, "one", "two", "a" or "cup", with or without a common unit: the line is unknown and the reading stops. `1 cup`, `½`.
- **R8. Heading words.** Code: `phase5/line_heading_v15.py:is_heading`. Heading when the first of these holds:
  1. empty line;
  2. site warning about raw eggs or the "British Lion" stamp; "delisted"; "* available at"; "toppings … see notes"; "additional add-ins / toppings";
  3. one bracket with makes, serves, yield or about: `(makes 12)`;
  4. page text alone: "you'll need", "ingredients", "to taste", "garnish", "coating", "accompaniments", "for 4 people", "toppings of your choice", "4 servings", "(optional)", "to serve", "sweetener …:", "for the … (makes …):", or a line starting "for canned";
  5. only separators: `----`;
  6. preparation alone: `Finely chopped`;
  7. "serve(s)" and a number at the start; "optional" or "optional toppings" alone;
  8. protein, calories, fat, carbs, kcal or sodium with a colon at the start;
  9. a fixed list: "room temperature", "1 large", "1 small", "N ml (metric)", "stew sauce", "Ng tin", "Ng each", "1 topping", "toppings (…)", "garnish to decorate", "additional ingredients", "for a N… …, use", "1 pinch", "quartered";
  10. no digit, at most 7 words, and one of: a title word (ingredients, method, directions, instructions, equipment, garnish, topping, filling, sauce, dressing, marinade, glaze, frosting, icing, crust, dough, batter); "to serve"; "for (the) …"; or up to 41 letters ending in a colon.
- **R9. No stored amount.** When the load stored neither quantity nor unit, the line is a heading, unless one of seven exceptions holds:
  1. it starts with a quantity: a digit or fraction in the first word, or a word of `NUMBER-WORDS.csv`. `few basil leaves`;
  2. only salt and pepper foods, after "to taste" and "as needed" are left out. `Freshly ground black pepper and salt, to taste`;
  3. a number and a unit after the first word. `Cherry tomatoes 1 cup, halved`;
  4. a count after a known food. `onion 1`;
  5. "about", "approx", "approximately" or "around" and then a quantity. `About 24 sage leaves`;
  6. any number after the first word. `Noodles (approx 200)`;
  7. a comma list that starts with a salt, where every later part is a qualifier or a known food. `Salt, onion, chopped`.
- **R10. Count after the food.** With no stored quantity, a count but no unit after a known food: the count and any "x" are taken out of the text, and the count is stored as quantity. `Eggs x 2` → quantity 2, text `Eggs`.
- **R11. Instruction words at the start.** With or without a list number, the line starts with "mix well / together / until / everything", "this is", "this makes", "to make", "for the", a number and "recipe", or "recipe" and another word: heading. `2 recipe pie dough`.
- **R12. Line starts of CONNECTORS.csv.** The line starts with a text of kind `line-start`, longest first: heading. `Preheat oven to 350`. For "optional", "optionally", "to taste", "add to taste", "serve", "serve with", "to serve" and "to garnish", the line is read on when the rest holds a food: `Serve with 2 cups rice`.
- **R13. Title in stars (T15).** The whole printed line stands between two or more stars on each side: heading. `***Icing***`.

### And / or, colon, brackets

- **R14. And / or.** Text in brackets is ignored. The line is an and/or line when it holds "and", "or", `&`, `+`, or a `/` that is not between two digits. `1/2 cup milk` is not; `red/green pepper` is.
  - The exact printed text is looked up in `AND-OR-PHRASES.csv`. Not there: pending. Marked as header, or without phrases: heading.
  - Otherwise each phrase of the file goes through R16 to R40 separately, without the stored amount words. No food from any phrase: pointer if one phrase was a pointer, else heading.
- **R15. Colon.** Code: `colon_pick:961`. The first colon outside brackets splits the line. The first rule that applies decides:
  1. nothing before it: the text behind it is read;
  2. "note(s)", "ingredient info", "prep time", "cook time", "serves", "yield", "instructions", a nutrition word, or "step N" before it: no food, reason `metadata`;
  3. "optional", "garnish", "topping(s)", "accompaniment(s)", "to serve", "to garnish", "optional garnish", or a text starting with "for" before it: the text behind it is read; if empty, heading;
  4. only amount words or "each" before it: the text behind it is read;
  5. nothing behind it: the text before it is read;
  6. "juice", "zest", "rind" or "peel" first behind it, and a food before it: `Lemon: juice` → `Lemon, juice`;
  7. no food behind it: `Milk: zzq` → `Milk, zzq`;
  8. otherwise the text behind it is read.
- **R16. Brackets and semicolons.** Code: `read_phrase:1640`.
  1. The word "optional" is removed, with a dash or comma before it; "such as" again as in R3.
  2. Each closed bracket is cut at `;`. A piece "page N", "see page N", "above" or "recipe follows" is a pointer and is dropped.
  3. Other pieces are cut at commas. A piece that lists only qualifiers with "or" or `/` gives one food per option: `berries (fresh or frozen)` → fresh berries or frozen berries. Not for a phrase of an and/or line.
  4. Every other piece goes to R24.
  5. Brackets are removed from the text. Text behind `; ` is cut at commas and goes to R24. Only the text before the first `; ` is read for the food.

### Amount words removed

- **R17. Amount at the start.** Code: `strip_amount:590`. Words are removed from the front, one at a time, until none applies:
  1. a comma;
  2. a number, a word of the stored amount, "of" or "x";
  3. once a unit was removed, stop here;
  4. after a number: a measure of two or more words (`tea cup`, `grains of`), unless a longer master food starts there (`grains of paradise` stays);
  5. after a number: one measure word (`4 scoops protein` → `protein`). "part baked" stays;
  6. two words that together are a unit: `tea spoon`;
  7. a number written against a unit (`200g`), "x", or a unit word;
  8. "sprinkle of".
- **R18. Stored amount elsewhere in the text.** Code: `drop_loader_amount:1292`.
  - Line starts with the stored quantity, but the unit does not follow it: the unit word is removed where it stands. `large cloves garlic` → `large garlic`.
  - Quantity printed later: quantity and unit are removed there, with any loose dash before them. `Garlic – 1 clove` → `Garlic`.
- **R19. A unit that belongs to the food stays.** Code: `keep_unit_food:1334`. When the text with the unit word holds a longer master food that covers that word, the unit stays. `4 lime leaves` → lime leaves; `1 cinnamon stick` → cinnamon stick. Garlic with clove(s) is excluded. R20, R22 and D4 may not break the kept food.
- **R20. Split unit in the text (T10).** The first two neighbouring words that together are a unit are removed, with loose dashes before them. `Butter - tea spoon` → `Butter`.
- **R21. Two amounts, two foods.** Code: `two_amounts:678`. Only on a line that starts with an amount. A later number with a unit, a food that ends right before it, and another food behind it: unknown, no food looked up. JUNK does not count as a food here. `mozzarella cheese 1/4 cup grated Parmesan cheese`.
- **R22. Amount after the food (T11).** Only when no quantity is stored. The first number, or range, followed by a unit is removed. `Garlic 7 to 8 cloves` → `Garlic`. The removed amount is not stored.
- **D4 runs here** when it is switched on.

### Commas and parts

- **R23. Comma split.** Code: `comma_split:988`.
  1. A part made only of qualifiers is joined to the next part: `boneless, skinless chicken breasts` stays whole.
  2. No food in the first part, but one in the first two together: both are kept together (`zzq, black pepper`).
  3. The first part is as a whole a qualifier phrase: it becomes a qualifier and the second part is read. `low fat, plain yogurt` → plain yogurt. Not for a phrase of an and/or line.
  4. Otherwise the first part is read and the others are tails.
- **R24. What a tail, bracket or `;` piece does.** Code: `clause_role:942`, `take_clause:1273`. The whole piece is compared:
  - "juiced", "juice (only)", "zested", "zest (only)", "rind", "peel": names a part (R33) and is a qualifier;
  - a word or phrase of `QUALIFIERS.csv`: qualifier;
  - anything else: dropped (`to taste`, `any variety`).
- **R25. A second food after salt.** A tail that is a known food is set aside. It becomes a food of its own only when the first food ends in "salt". `salt, black pepper` → two foods; `onion, black pepper` → onion. Not for a phrase of an and/or line.
- **R26. Juice, peel, rind or zest "of" or "from".** The words behind are the food, and the first word is the part: `zest of 1 lemon` → lemon, zest. If only a container follows, the words before it stay: `pickle juice from the jar` → pickle juice.

### The phrase is cleaned

- **R27. Cloves, the spice.** With a stored amount whose unit is not clove(s), a text that is only "clove(s)" is the spice and is not removed as a unit. In all other cases R17 runs once more on the text left.
- **R28. Clean-ups, in this order.**
  - **a. Comma** at the end removed.
  - **b. Phrase set.** The phrase of the record is the text at this point. Rules c to k change it.
  - **c. Full stop** at the end removed (T5, second reading only).
  - **d. Stars** at a word edge removed: `flour**` → `flour`; `m*lk` stays (T15).
  - **e. No-salt words** (T13): taken out and stored as a qualifier when the phrase is not a master food and not in title case: `no-salt-added black beans` → black beans. Kept inside a longer master food: `low-sodium soy sauce`. Only the first one is taken out.
  - **f. Garlic** (T16): "clove(s)", an "of" behind it, and "fat" before garlic or clove are removed when the line has garlic and clove(s), or the stored unit is clove. `fat garlic cloves` → `garlic`.
  - **g. "Salt pepper"** at the start gives two foods (T17). Not for a phrase of an and/or line.
  - **h. Text after salt, sugar, honey, flour** (T18, T24): when the longest master food at the start ends in one of these words, everything behind it is removed. `sea salt from the mill` → `sea salt`; `salt cod` stays.
  - **i. Lead words** "your", "use", "using", "my", "our" removed while the phrase is not a master food (T26).
  - **j. Usage tail** (T14, T20, T21, T26): the phrase is cut at the first text of kind `for-tail` in `CONNECTORS.csv`, such as "for", "plus", "to fry", "if", "like", or at a dash with a space, whichever comes first.
    - Not cut: a master food; title case; at the very start; "ready to roll"; "plus" with an amount behind it; a dash beside a digit; a broken hyphen of a known word.
    - Cut only when a food stands before it: `butter for the pan` → `butter`; `zzq for the pan` stays.
  - **k. Brand before a dash**: with capitals or title case before the dash and a food behind it, the text behind it is read. `HEWITT'S - milk` → `milk`.
  - Nothing left after a: no food, heading.
- **R29. Another language.** Code: `non_latin_reason:207`. Unknown, without a food, when the phrase holds a letter of another script, a text of `NON-ENGLISH-MARKERS.csv` (`suiker`), a product code (`g0SX…`), or a Latin plant or animal name (`Solanum lycopersicum`).

### The food is looked up

- **R30. Longest master food.** Code: `longest_run:1016`. Every row of neighbouring words is compared with the master lists, longest first. Capital letters, commas, a full stop at the end of a word and the form of the apostrophe do not matter. `zzq milk` → milk. The same food twice counts once.
- **R31. Order of the look-up.** Code: `match_food:1037`.
  1. **Whole phrase** is a master food: taken.
  2. **`®` or `™`**: the name is split into brand and the words behind the last mark.
     - PO decision WHOLE: the full name is looked up; if absent, a brand of `JUNK-BRANDS.csv` makes it JUNK; else unknown.
     - Any other case: only the words behind the mark are searched. `Tyson® Crispy Chicken Strip` → chicken. With nothing behind the mark, the name without the mark is searched.
  3. **Longest master food** (R30).
  4. **A tie**, two or more of the same length. The first that leaves one wins:
     - words on a fixed ignore list are left out, such as "water", "ice", "notes": `ice milk` → milk;
     - rows of `NON-INGREDIENT.csv` and `IGNORE.csv` are left out;
     - qualifiers are removed and the search is repeated: `ground ginger garlic` → ginger garlic;
     - all are ALCOHOL, all JUNK, or all IGNORE, and they stand next to each other: the whole stretch is the food. `vodka gin` → ALCOHOL.
     - Otherwise it stays a tie: unknown, no food. `milk butter`.
- **R32. No master food found.** A phrase of qualifiers only gives no food, so the line is a heading: `1 cup chopped`. Any other phrase is kept as food without a master entry: unknown.

### The entry is checked

- **R33. Part named (R24, R26).** Code: `yield_master:1263`. The entry "food part" is looked for: `lemon` and juice → lemon juice. The food is tried without its last "s", then without "es", then as printed. This cutting is marked in the code for removal in v1 (#687). If no such entry exists, the entry already found stays.
- **R34. Coriander and fenugreek alone (T30).** Code: `t30_verdict:1420`.
  - Coriander: powder, ground or seed → spice; else leaf words, bunch, cup, chopped and the like → herb; else a spoon, pinch or dash → spice; else unknown.
  - Fenugreek: leaf words without a seed word → herb; seed or ground without a leaf word → spice; else a spoon, pinch or dash → spice; else unknown.
- **R35. Section title on an amount line (T36).** The entry is a SUB-HEADER and the line has a stored quantity and unit: the entry is dropped and the whole phrase is the food, unknown. `1 cup dressing`.
- **R36. Section title without an amount.** With no stored amount, a SUB-HEADER word that is the whole phrase is a heading. Inside a longer phrase the entry is dropped: unknown. `dressing 2`.
- **R37. The food text.** Qualifiers of the phrase that are not part of the entry are put before it, and stored as qualifiers: `chopped fresh spinach` → entry fresh spinach, qualifier chopped (T37). Salt words are put back where they were printed: `butter, unsalted`.
- **R38. Foods after salt.** Foods set aside in R25 and R28g are read from R17 on, when the first food ends in "salt". Otherwise they are dropped.
- **R39. Pointer.** A pointer in brackets (R16) and no master food: no food, reason `pointer`. With a master food the pointer is ignored.
- **R40. Dairy-free.** The phrase says dairy-free or non-dairy, the entry is DAIRY, and the entry's name does not say so: the entry is dropped, unknown. `dairy-free cream cheese`.

### The result of the line

- **R41. State.** Code: `phase5/line_state_v15.py`. No entry: unknown. Class NOT FOOD or NON-FOOD: reject. Any other entry, also JUNK and IGNORE: approved. Several foods are combined as in E6. A line without a stored amount whose food is a SUB-HEADER word is a heading.
- **R42. Percentages.** Code: `add_percent_qualifiers:1777`. "N% fat" on MEAT and "N% cocoa / cacao" on chocolate are stored as qualifiers. State and entry do not change.
- **R43. Second reading.** Code: `build:1823`. A line that is unknown is read once more from R1, with R4, R5 and R28c on. The second result is kept only when it is not unknown.

## Points to check

- **And/or lines use the amount of an earlier line (E2).** The result can change with the order of the lines.
- **Square brackets (C2).** The capture reads `[ ]` as brackets; the leftover pass does not.
- **"No added salt" as the first part (R23).** "no" is also a unit in `UNITS.csv` and is removed first, so the phrase is not recognised. `1 cup no added salt, chopped tomatoes` gives two foods, salt and chopped tomatoes.
- **Food taken from another word of the line (D5).** Sample:
  - `1 tsp spice mix of your choice *optional; see Note 3` → `note`, approved;
  - `1 tsp evergrate Spice "Bella Italia"` → `bella`, approved;
  - `An alternative way to have your ‘apple a day’` → `apple`, approved.
- **The overview says the clean-ups follow each other.** `docs/flow-map/06-leftover.md`, rule 5, reads as if D3, D4 and D5 work on one text. Each starts from the printed line.
