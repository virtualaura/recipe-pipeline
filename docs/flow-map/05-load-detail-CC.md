# 05 Capture, in detail: every rule applied to a printed line

This file lists each decision and each text change of the capture step, one rule at a time, in the order the code runs. The overview is `docs/flow-map/05-capture.md`. The step before it is in `docs/flow-map/04-load-detail-CC.md`.

**How the examples were made.** `venv/bin/python tools/flow_map_capture_detail.py` runs each example line through the load and the capture, with the switches of `pipeline records`, and writes two files. Most lines were written to test one rule; some are quoted from the flow map, the code or `AND-OR-PHRASES.csv`.

- `docs/flow-map/capture-detail-cases.csv`: every line example with its result. The column `rule` holds the numbers used here.
- `docs/flow-map/capture-detail-checks.csv`: smaller functions and the word lists in use.
- A rule marked "from the code" was read in the code and has no example that was run.

**What goes in.** The printed line, its group heading, and the quantity and unit the load stored.

**What comes out.** For each line: a state, and either a reason without food, or one or more foods. Each food has:

- `phrase`: the words left after all removals;
- `food`: the food as printed, with its qualifiers in front;
- `master_food` and up to three labels: the entry of the master lists;
- `qualifiers`.

The printed line itself is never changed. "Removed" below means removed from the working copy.

**Four word lists are used throughout.**

- **Unit word**: a word in `UNITS.csv` with `capture_strips` = yes, such as cup, g, can, stalk. The word "no" is one of them.
- **Container word**: 186 words, such as scoop, cube, leaf, bunch; printed in full in `capture-detail-checks.csv`.
- **Qualifier**: a word or phrase in `QUALIFIERS.csv`: preparation, form, size, fat and sugar, salt, and the four parts juice, peel, rind, zest.
- **Master food**: an entry of the master lists.

## The whole flow

```mermaid
flowchart TD
    A(["Printed line, with quantity and unit from the load"]) --> A1{"A. Same line and optional mark read before?"}
    A1 -->|yes| A2(["Earlier result used"])
    A1 -->|no| B["B. Optional mark"]
    B --> C["C. Reading copy made"]
    C --> D{"D. Does the whole line end here?"}
    D -->|yes| DX(["Heading, or unknown"])
    D -->|no| E{"E. and, or, &, + or / outside brackets?"}
    E -->|yes| E1{"In AND-OR-PHRASES.csv?"}
    E1 -->|no| EP(["Pending"])
    E1 -->|yes| E2["Each phrase of the file, one after the other"]
    E -->|no| F["F. Side of the colon chosen"]
    E2 --> G["G. Brackets and semicolons taken out"]
    F --> G
    G --> H["H. Amount removed"]
    H --> I["I. Cut at commas"]
    I --> J["J. Other words removed"]
    J --> K["K. Food looked up in the master lists"]
    K --> L["L. Food, labels and qualifiers settled"]
    L --> M["M. State of the line"]
    M --> N{"N. State unknown?"}
    N -->|yes| N1["Read once more from C, with three extra clean-ups"]
    N -->|no| N2["Fat and cocoa percentages added"]
    N1 --> N2
    N2 --> O(["O. Record written"])
```

G to L run once for a plain line. For an and/or line they run once per phrase.

## A. Which lines are read

Code: `recipes/capture.py:main:1998`, `phase5/optional_line_key_v15.py:line_key:23`.

- **A1. English recipes only.** Recipes with `language` = `en` are read.
- **A2. Unreadable ingredients.** A recipe whose ingredients cannot be read as a list, or whose list is empty, is skipped. An entry of the list that is not a line record is skipped. (From the code.)
- **A3. Spaces.** Several spaces, tabs or line breaks become one space; both ends are trimmed.
- **A4. One reading per line.** Lines with the same text and the same optional mark share one result. Capital letters count as a difference.
- **A5. The first one decides.** The reading uses the quantity and unit of the first recipe line met with that text. (From the code.)
- **A6. Lines that start with `Header,`.** The site is part of the comparison too, because of D1.

## B. Is the line optional?

Code: `phase5/line_optional_v15.py:optional_reason:36`. This runs before every other test, so a heading can be optional too. The load's own mark is not used. Any run of `-`, `•`, `*`, `▢`, "null " or "none " at the start is ignored. The first yes decides.

```mermaid
flowchart TD
    A(["Printed line and its group heading"]) --> B2{"B2. Word optional, and not after plus more?"}
    B2 -->|yes| Y(["Optional"])
    B2 -->|no| B3{"B3. Starts with optionally, suggested, suggestion(s)?"}
    B3 -->|yes| Y
    B3 -->|no| B4{"B4. optionally (be) omitted?"}
    B4 -->|yes| Y
    B4 -->|no| B5{"B5. Label before a colon on the list?"}
    B5 -->|yes| Y
    B5 -->|no| B6{"B6. Group heading on the list?"}
    B6 -->|yes| Y
    B6 -->|no| N(["B7. Required"])
```

- **B1. Letters.** Capital and small letters are equal in all tests of this part.
- **B2. The word "optional".** `Salt (optional)` → optional. When "plus more" stands before it, this test says no: `1 cup sugar, plus more for dusting (optional)` → required.
- **B3. Start of the line.** Optional, optionally, suggested, suggestion or suggestions, with or without an opening bracket. `Suggested: 1 cup rice` → optional.
- **B4. "optionally omitted" or "optionally be omitted".** `1 tsp salt, can optionally be omitted` → optional.
- **B5. Label.** The text before the first colon, up to 40 characters, without digits or brackets. Optional when it is one of: for garnish, for serving, garnish, garnishes, optional, optionals, serve with, to serve; or when it contains "optional". `Garnish: 1 lemon` → optional.
- **B6. Group heading.** Optional when the heading is on `OPTIONAL-WORDS.csv`, kind `heading`. For the comparison letters are made small, `(s)` is dropped and punctuation becomes a space. `1/2 cup powdered sugar` under `Glaze: (Optional)` → optional.
- **B7. Otherwise required.** The same line under `Glaze` → required.

## C. The reading copy

Code: `phase5/raw_clean_v15.py:clean_raw:104`, `recipes/capture.py:build_core:1843`. The changes run in this order.

- **C1. Amount words noted.** Each word of the load's quantity, unit, second quantity and second unit is put on a list for this line, with the standard form of the units. Part H uses it.
- **C2. Wrongly stored punctuation.** The characters U+0091 to U+0097 become `‘ ’ “ ” • – —`. Not when U+0080, `Â` or `Ã` stands before them.
  - `1 cup [U+0093]sugar[U+0094]` → `1 cup “sugar”`. Curly quotation marks are not removed later, so the line stays unknown.
- **C3. `n°` before a number stays.** `GIMBER N°1` keeps its `°`. Any other `°` is removed by C4: `110° to 115° water` → `110 to 115 water`.
- **C4. Characters removed.** Emoji and other symbols, checkboxes, invisible formatting characters and the broken-character mark. ® and ™ stay. Control characters such as U+0002 stay too.
  - `▢ 2 cups flour` → `2 cups flour`.
- **C5. Marks at the edges.** At the start, one run of dashes, `*`, `•`, `▪` or `◦`, or one run of quotation marks, is removed. At the end, quotation marks or two or more hyphens. Inside the line, doubled quotation marks, and two or more hyphens between spaces, become a space.
  - `- 2 cups flour` → `2 cups flour`. Only the first kind goes: `- * 2 cups flour` → `* 2 cups flour`.
- **C6. Dash glued to an amount.** A space is put on both sides. `Water–3/4 cup` → `Water – 3/4 cup`. Not changed:
  - a dash inside a web address;
  - a word under 3 letters, the word "omega", a number word, or a number before the dash: `omega-3 eggs`, `2-3 carrots`;
  - a unit before the dash with a number earlier on the line: `1 lb-2 lb beef`;
  - a closing bracket before the dash, when a number stands before the opening bracket;
  - a hyphen without a space, when no unit follows the number: `Level-1 flour`.
- **C7. Unit glued to a number, after a spaced dash.** `Sugar – 1cup` → `Sugar – 1 cup`. Only after a food word and for a unit word. Not changed: `Flour 1cup`; the unit `c`; a line with an earlier spaced dash; a line with a comma or semicolon after the amount (`Salt – 1tsp, sugar`); a conversion (`1 cup – 200g flour`).
- **C8. Square brackets become round.** `2 cups [plain] yogurt` → read as `(plain)`, qualifier `plain`.
- **C9. Examples after "such as".** `(such as …)` is removed, and so is "such as" with everything after it.
  - `1 cup neutral oil, such as canola or grapeseed oil` → `1 cup neutral oil`.
  - Only "such as" is on the list: `1 cup neutral oil like canola or grapeseed oil` keeps its "or" and is pending (E3).

Web codes are not decoded here: `mac &amp; cheese` stays as it is.

## D. Does the whole line end here?

Code: `recipes/capture.py:build_core:1843`. The tests run in this order; the first yes ends the reading. A heading gets the state approved and no food.

```mermaid
flowchart TD
    A(["Reading copy"]) --> D1{"D1. Site rule?"}
    D1 -->|yes| H(["Heading, approved"])
    D1 -->|no| D2{"D2. Amount alone?"}
    D2 -->|yes| U(["Unknown, no food"])
    D2 -->|no| D3{"D3. Heading by its words?"}
    D3 -->|yes| H
    D3 -->|no| D4{"D4. No amount from the load, and none of the seven exceptions?"}
    D4 -->|yes| H
    D4 -->|no| D5["D5. Count behind the food taken out"]
    D5 --> D6{"D6. Page text?"}
    D6 -->|yes| H
    D6 -->|no| D7{"D7. Starts like an instruction?"}
    D7 -->|yes| H
    D7 -->|no| D8{"D8. Between stars?"}
    D8 -->|yes| H
    D8 -->|no| Z(["Goes on to E"])
```

- **D1. Site rule.** On boarshead.com a line that starts with `Header,` is a heading. `Header, 2 onions` → heading there; on another site → food `onions`. Code: `phase5/helper_lists.py:site_heading_match:536`.
- **D2. Amount alone.** Unknown, without food. The line is one of:
  - one number, fraction, "one", "two" or "a", with or without tsp, tbsp, teaspoon(s), tablespoon(s), cup(s), g, kg, ml, l or oz: `1 cup`, `2`;
  - a number followed by a point or comma, with or without a dash;
  - "N grams (… metric …)"; "cup".

### D3. Heading by its words

Code: `phase5/line_heading_v15.py:is_heading:66`. The tests are the same as in part B of `docs/flow-map/04-load-detail-CC.md`. Here they run on the reading copy. Capital and small letters are equal.

- **D3a. Empty line.**
- **D3b. Site warning.** Starts with `*` and "when eating"; "pregnant women" and later "egg(s)"; "british lion stamp"; "laid in britain"; "when eating raw".
- **D3c. "delisted" anywhere.** `Cake Mix - delisted`.
- **D3d. Where to buy, or see notes.** Starts with `*` and "available at"; starts with "topping(s)" or "additional add-ins/toppings" and later has "see note(s)"; or starts with "additional add-ins/toppings". The leading `*` is removed by C5 before this test, so the first form no longer matches here; the same holds for "when eating" in D3b.
- **D3e. Yield in brackets.** The whole line is a bracket with makes, serves, yield or about. `(makes 12)`.
- **D3f. Page text.** The whole line is one of: you'll need; ingredient(s); to taste; garnish, with or without a bracket; coating; accompaniment(s); for N people or persons; topping(s) or garnish(es) of (your) choice; N serving(s); (optional); to serve, with or without (optional); "sweetener …:"; "for the … (… makes or serves …):". A line that starts with "for canned" counts too.
- **D3g. Separator.** Only spaces and `= _ - — – : · •`.
- **D3h. Preparation alone.** Chopped, sliced, grated, diced, minced, crushed, peeled, halved, drained, thawed, pieces or slices; with or without finely, thinly, roughly or freshly before it, and "(optional)" after it.
- **D3i. Starts with "serve(s)" and a number.** `Serves 4`.
- **D3j. "optional" or "optional topping(s)" alone.**
- **D3k. Nutrition.** Starts with protein, calorie(s), fat, carb(s), kcal or sodium and a colon.
- **D3l. Fixed list.** The whole line is one of: room temperature; 1 large; 1 small; N ml (metric); N milliliter(s) (metric); stew sauce or sauce stew, with or without `/`; Ng tin; Ng each; 1 topping; topping(s) (…); garnish to decorate; additional ingredients; for a N… word, use; 1 pinch; quartered.
- **D3m. Section title.** No digit and none of `½⅓⅔¼¾⅛`, at most 7 words, and the whole line is one of:
  - ingredient(s), method, directions, instructions, equipment, to serve, garnish(es), topping(s), filling, sauce, dressing, marinade, glaze, frosting, icing, crust, dough, batter;
  - "for" or "for the" with up to 40 characters;
  - up to 41 letters, spaces, `'`, `&`, brackets or hyphens, ending in a colon: `For the sauce:`, `Olive oil:`.

### D4. No amount from the load

Code: `recipes/capture.py:no_amount:332`. When the load stored neither a quantity nor a unit, the line is a heading: `Olive oil` → heading, no food. It is read on when one of these is true, tried in this order.

- **D4a. Starts with a number.** The first word holds a digit or fraction sign, or is on `NUMBER-WORDS.csv` (one to twelve, a, an, half, few, several). Code: `recipes/capture.py:printed_quantity_start:710`.
- **D4b. Only salt and pepper.** Text in brackets, "(or) to taste" and "as needed" are left out; the rest is cut at and, or, `&`, `/`, `,` and `+`. Every part must be a salt or pepper entry of `SPICES.csv`, as it is or without its qualifiers. Code: `recipes/capture.py:salt_pepper_line:735`.
  - `Salt`, `Freshly ground black pepper to taste` → read on.
  - `Cayenne, salt & pepper to taste` → heading; cayenne is not salt or pepper.
  - `Salt and pepper to season` → heading; "to season" is not left out.
- **D4c. Number and unit behind the first word.** The unit is a unit, count or container word, or two words that form one (`tea spoon`). A number glued to a unit word counts too. `Cherry tomatoes 1 cup, halved`. Code: `recipes/capture.py:amount_after_food:810`.
- **D4d. Count behind the food.** Without the numbers and `x`, the line is a food entry, as it is or without its qualifiers. JUNK, NON-INGREDIENT, IGNORE and NON-FOOD entries do not count. `Onion 1`, `Eggs x 2`. Code: `recipes/capture.py:count_after_food:858`.
- **D4e. About and a number.** Starts with about, approx, approximately or around, then a quantity. `About 24 sage leaves`. The word stays in the phrase. Code: `recipes/capture.py:approx_quantity_start:833`.
- **D4f. Any number behind the first word.** `Butter for a 9 inch pan` → food `Butter`. Code: `recipes/capture.py:mid_line_quantity:822`.
- **D4g. Salt first in a comma list.** No and/or on the line; the first part is a salt; every later part is a qualifier or a food. `Salt, freshly ground pepper` → read on. `Paprika, salt` → heading. Code: `recipes/capture.py:salt_first_comma_list:778`.

### D5 to D8

- **D5. Count taken out.** When the load has no quantity, D4d is true and D4c is not, every number behind the first word and every `x` is removed. The numbers are stored as the quantity (M7). `Onion 1-2` → food `Onion`, quantity `1-2`. Code: `recipes/capture.py:count_split:888`.
- **D6. Page text at the start.** Heading. A list number such as `1.` or `2)` may stand before it. The starts, written in the code (`LINE_CHROME`), are:
  - "mix well", "mix together", "mix until", "mix everything": `Mix well 2 eggs`;
  - "this is", "this makes": `This makes 12 rolls`;
  - "to make": `To make 2 pies`;
  - "for the": `For the salad: 2 tomatoes` → heading, the tomatoes are lost;
  - a number, fraction or number word and "recipe": `1 recipe pie crust` → heading;
  - "recipe" and any word: `Recipe makes 12`.
- **D7. Instruction at the start.** Heading. Code: `recipes/capture.py:line_start_ignore:105`. Dashes, `*` and `•` before it are ignored. The starts come from `CONNECTORS.csv`, kind `line-start`; the longest is tried first:
  - source: based on; this recipe; feel free; (this recipe is, all recipes, mostly, recipes, slightly) adapted from; adapted them from; inspired by; photo(s) by; credit:; from *site*.com, .net, .org or .info;
  - cooking: preheat, pre-heat, preaheat; bake; cook for, over, according, at, down, on, them, until; heat (the, your) oven; allow to cool; let cool; refrigerate for; chill for, in, one, to, safely; blend to, all, together, until; remove from heat; set aside; cut into; cut in; whisk; add; add to; place; puree; blitz; brush off; adjust the;
  - use: serve; serve with; to serve; optional; optionally; to taste; add to taste; as required; to assemble, top, coat, season, cook, fry, dust, plate, thicken, accompany, fill, garnish, glaze, moisten, serve, soak, temper, grill, grind;
  - page: you will, you'll, you or also need; what you need; click here, below, the link, on the; tweet; shop the recipe; available at, in, by, from, refrigerated; calories; energy N; active time; ready in; step N; day N; part N; `=====`; h3; h4.
  - **Exception.** After optional(ly), (add) to taste, serve (with), to serve and to garnish the line is read on when a food follows. `Serve with 2 cups rice` → `rice`. `Serve with 2 xyz` → heading.
  - There is no exception for the others: `Add 2 cups flour` → heading.
- **D8. Between stars.** The whole printed line stands between two or more `*` on each side. `***2 cups flour***` → heading.

## E. And / or

Code: `recipes/capture.py:build_core:1843`, `recipes/capture.py:load_step3:343`.

```mermaid
flowchart TD
    A(["Line, text in brackets left out"]) --> E1{"E1. and, or, &, + or / ?"}
    E1 -->|no| F(["F. Read as one line"])
    E1 -->|yes| E3{"E2, E3. Printed line in AND-OR-PHRASES.csv?"}
    E3 -->|no| P(["Pending, no food"])
    E3 -->|yes| E4{"E4. Marked as header, or no phrases?"}
    E4 -->|yes| H(["Heading"])
    E4 -->|no| E5["E5. G to L for each phrase"]
    E5 --> E6{"E6. Any food found?"}
    E6 -->|no| X(["Heading, or pointer"])
    E6 -->|yes| M(["M. State"])
```

- **E1. The test.** The words "and" and "or", and `&`, `+` and `/`, outside brackets. A bracket that is not closed runs to the end of the line. A `/` between two digits does not count.
  - `1 tsp Salt (or to taste)` and `1/2 cup sugar` → read as one line. `1 cup half & half` → and/or.
- **E2. The look-up.** The whole printed line, with spaces as in A3, must be in the file exactly, capital letters included. The reading copy is not used.
  - `Salt and pepper to taste` → `Salt`, `pepper`. `SaLt and pepper to taste` → pending.
- **E3. Not in the file.** Pending, without food. `1 block firm tofu, drained and pressed between paper towels`; also `(마리브리자드)민트시럽_700ml*6ea/box 20ml`, because of its `/`.
- **E4. Header.** When the file marks the line as header or holds no phrase, it is a heading. `Herbs & Spices`.
- **E5. Phrases.** Each phrase of the file goes through G to L. The amount words of C1 are not used, and two rules differ: no or-list in brackets (G4), and no second food after a comma (I6a, J4).
  - `"1 can or carton of tomato sauce"` → one food, `tomato sauce`.
- **E6. No food in any phrase.** Reason `pointer` when a phrase was a page pointer (G3), else heading. (From the code.)

## F. Text around a colon

Code: `recipes/capture.py:colon_pick:961`. Only the first colon outside brackets counts. The first rule that applies decides.

```mermaid
flowchart TD
    A(["Line"]) --> F1{"F1. Colon outside brackets?"}
    F1 -->|no| W(["Whole line read"])
    F1 -->|yes| F2{"F2. Nothing before it?"}
    F2 -->|yes| R(["Text after it read"])
    F2 -->|no| F3{"F3. Page label?"}
    F3 -->|yes| N(["No food: metadata"])
    F3 -->|no| F4{"F4. Role label, or starts with for?"}
    F4 -->|yes| R
    F4 -->|no| F5{"F5. Only an amount before it?"}
    F5 -->|yes| R
    F5 -->|no| F6{"F6. Nothing after it?"}
    F6 -->|yes| L(["Text before it read"])
    F6 -->|no| F7{"F7. Juice, zest, rind or peel after it?"}
    F7 -->|yes| LP(["Text before it, and that part"])
    F7 -->|no| F8{"F8. No master food after it?"}
    F8 -->|yes| LR(["Text before it, comma, text after it"])
    F8 -->|no| R
```

- **F1. No colon.** The whole line is read.
- **F2. Nothing before the colon.** `: 2 cups flour` → `2 cups flour`.
- **F3. Page label.** No food, reason `metadata`, state approved. The labels: note(s), ingredient info, prep time, cook time, serves, cholesterol, total fat, saturated fat, carbohydrates, calcium, iron, instructions, yield, and "step N". `Note: 2 eggs`. "Step N" never gets this far; D7 ends it first.
- **F4. Role label.** The labels: optional, garnish, accompaniment(s), topping(s), to serve, to garnish, optional garnish, or any label that starts with "for". The text after the colon is read; when there is none, the line is a heading. `For dressing: 2 tomatoes` → `tomatoes`. "For the …" is ended by D6 first.
- **F5. Only amount words, or "each", before the colon.** `1 cup: sugar` → `sugar`.
- **F6. Nothing after the colon.** `2 tomatoes:` → `tomatoes`.
- **F7. A part after the colon.** With brackets and amount removed, the text after the colon starts with juice, zest, rind or peel, and a master food stands before it. `1 lemon: juice` → `1 lemon, juice` → master food `lemon juice`.
- **F8. No master food after the colon.** `Butter: 100 g melted` → `Butter, melted`.
- **F9. Otherwise the text after the colon.** `Dressing base: 2 tbsp olive oil` → `olive oil`.

## G. Brackets and semicolons

Code: `recipes/capture.py:read_phrase:1640`.

- **G1. The word "optional" is removed,** with a dash or comma before it. `1 cup walnuts, optional` → `walnuts`.
- **G2. "Such as" is removed once more,** as in C9. This also reaches the phrases of the and/or file.
- **G3. Page pointer in brackets.** "(see) page N", "above" or "recipe follows" is dropped. When a food entry is then found, the line keeps it; when not, there is no food, reason `pointer`, label NON-INGREDIENT, state approved.
  - `1 cup coconut (see page 9)` → `coconut`. `1 cup xyzzy (see page 9)` → pointer.
- **G4. Or-list in brackets.** Two or more qualifiers joined by "or" or `/` give one food each, joined by "or". Only the first such list counts. Code: `recipes/capture.py:or_options:952`.
  - `1 cup peas (fresh or frozen)` → `fresh peas` or `frozen peas`.
  - The bracket is cut at commas first, so `(fresh, frozen, or canned)` gives one food with the qualifiers `fresh` and `frozen`; "or canned" is left out.
  - `(olive or vegetable)` are not qualifiers: left out.
- **G5. Every other text in brackets.** It is cut at `;` and `,`; each piece is compared as a whole. Code: `recipes/capture.py:clause_role:942`, `recipes/capture.py:take_clause:1273`.
  - **G5a. Part word**: juice, juiced, juice only, zest, zested, zest only, rind, peel. Kept as a qualifier, and the food becomes that part (L2). `1 lemon (juiced)` → `lemon juice`. With two parts the first one counts.
  - **G5b. Qualifier**: kept. `1 onion (chopped)` → qualifier `chopped`.
  - **G5c. Anything else**: left out. `(from the garden)`; also `finely chopped` and `zest and juice`, which are not on the list as a whole.
- **G6. Brackets removed.** Closed brackets go with their text. For a bracket that is not closed only the sign goes: `1 cup flour (sifted` is read as `1 cup flour sifted`.
- **G7. Semicolon with a space behind it.** The first part is read; the later parts are cut at commas and treated as in G5. `2 cups flour; sifted, divided` → qualifiers `sifted`, `divided`. Without the space there is no cut: `1 cup milk;cream` → unknown.

## H. The amount is removed

Code: `recipes/capture.py:item_of:1453`. The text is cut into words; a comma is a word of its own.

```mermaid
flowchart TD
    A(["Words"]) --> H1["H1. Amount at the front removed"]
    H1 --> H2["H2. The load's amount removed where it stands"]
    H2 --> H3{"H3. Was a unit word part of a longer master food?"}
    H3 -->|yes| H3Y["Only the number is removed"]
    H3 -->|no| H4["H4. Two neighbouring words that form a unit removed"]
    H3Y --> H4
    H4 --> H5{"H5. Two amounts and two foods?"}
    H5 -->|yes| U(["Unknown, listed in UNCLEAR-LINES.csv"])
    H5 -->|no| H6["H6. Amount behind the food removed"]
    H6 --> I(["I. Commas"])
```

### H1. At the front

Code: `recipes/capture.py:strip_amount:590`. The first word is tested again and again, until no rule applies.

- **H1a. Comma.** Removed.
- **H1b. Amount word.** Removed when it is:
  - made only of digits, fraction signs and `/ . , - – ⁄ ~`;
  - an amount word of the load (C1), or a unit with the same standard form;
  - "of" or "x".
  - After a unit only this rule and H1a still run: `2 cups of flour` → `flour`; `2 cups 3 flour` → `flour`.
- **H1c. Container word after a number.** Only when an amount word was removed, no unit yet, and a word remains after it. Two-word measures such as `grains of` go first, but not when a master food starts there: `2 grains of paradise` → `grains of paradise`. Then one container word: `4 scoops protein powder` → `protein powder`.
  - "Part" before "baked" is spared here, but H1e removes it: `4 Part baked rustic bread rolls` → `baked rustic bread rolls`.
- **H1d. Unit written in two words.** `1 table spoon sugar` → `sugar`. No number is needed.
- **H1e. Unit word, number glued to a unit, or `x`.** `1 x 200g can tomatoes` → `tomatoes`. No number is needed: `Tbsp. sugar` → `sugar`.
- **H1f. "sprinkle(s) of".** `2 sprinkles of sugar` → `sugar`.
- **H1g. Stop.** After H1d, H1e or H1f, or a unit in H1b, the food starts.

### H2. The load's amount elsewhere

Code: `recipes/capture.py:drop_loader_amount:1292`.

- **H2a. The line starts with the load's quantity, and the unit is not the next word.** The first word equal to the unit is removed. `2 large cloves garlic` → `large garlic`.
- **H2b. The quantity stands later.** It is removed with its unit and every dash before it. `Garlic – 1 clove` → `Garlic`.
- **H2c. The load has no quantity.** Nothing is removed.

### H3. A unit word that belongs to the food

Code: `recipes/capture.py:keep_unit_food:1334`. The text with only the number removed is compared with the text after H1 and H2, up to the first comma. The unit word stays when all hold:

- the longest master food in the longer text covers the load's unit word or the last word;
- it is longer than the longest master food in the shorter text;
- it is not in the shorter text already.

`2 celery stalks, finely chopped` → `celery stalks`. `4 cube steak` → `cube steak`. `1 leaf lettuce` → `leaf lettuce`.

**Exception:** garlic with clove(s), on the line or as the load's unit. `2 cloves garlic, minced` → `garlic`. A food kept here is protected in H4, H6 and I9.

### H4. Unit from two neighbouring words, anywhere

Code: `recipes/capture.py:drop_after_food_unit:934`. The first two neighbours that together form a unit word are removed, with every dash before them. `Butter - 1 tea spoon` → `Butter`.

A comma counts as nothing, so a unit word and the comma behind it are also removed:

- `2 celery stalks, finely chopped` with an empty unit → `celery finely chopped`, master food `celery`;
- `[U+0002][U+0002] 1 small garlic clove, minced` → master food `garlic minced`.

### H5. Two amounts, two foods

Code: `recipes/capture.py:two_amounts:678`. Runs only when the load has a quantity or the first word holds a digit. All must hold:

- a number, or a range, stands behind the first word and is followed by a unit, count or container word;
- the longest master food before it ends directly before the number;
- the text behind it, up to a comma, semicolon or full stop, holds a different master food;
- neither is JUNK.

The line is one phrase without the second amount, has no master food, and is unknown. Example: `1cup finely shredded low-moisture part-skim mozzarella cheese 1/4 cup grated Parmesan cheese`.

### H6. Amount behind the food

Code: `recipes/capture.py:drop_after_food_amount:898`. Only when the load has no quantity. The first number behind the first word, or a range, followed by a unit word or by clove(s), piece(s), pc(s), slice(s) or sprig(s), is removed with every dash before it. The amount is not stored. `[U+0002][U+0002] 2 to 3 pounds chicken pieces` → `chicken pieces`.

`Cherry tomatoes 1 cup, halved` does not reach this rule whole: H4 removes "cup" and the comma first, so the phrase is `Cherry tomatoes 1 halved`.

## I. Commas

Code: `recipes/capture.py:comma_split:988`, `recipes/capture.py:item_of:1453`.

```mermaid
flowchart TD
    A(["Text cut at commas"]) --> I2{"I2. Only qualifiers in this part?"}
    I2 -->|yes| J["Stays together with the next part"]
    I2 -->|no| I3{"I3. Master food only in parts 1 and 2 together?"}
    J --> I3
    I3 -->|yes| B["Both are the food"]
    I3 -->|no| I4{"I4. Part 1 as a whole a qualifier phrase?"}
    I4 -->|yes| S["Part 2 is the food"]
    I4 -->|no| F["Part 1 is the food"]
    B --> T["Each later part"]
    S --> T
    F --> T
    T --> I6a{"I6a. A food?"}
    I6a -->|"yes, and the food before is a salt"| N(["A food of its own"])
    I6a -->|"yes, after another food"| X(["Left out"])
    I6a -->|no| R(["I6b, I6c. Part word, qualifier or left out, as in G5"])
```

- **I1. "Such as" is removed once more,** as in C9.
- **I2. Qualifiers before the comma.** When every word of a part, amount words aside, is a qualifier by itself, the next part is joined to it. `4 boneless, skinless chicken breasts` stays together.
- **I3. Food only in both parts.** `7-to-8-pound bone-in, skin-on pork shoulder` → master food `pork shoulder`.
- **I4. Part 1 is one qualifier phrase.** Its amount is removed first (H1). It becomes a qualifier and part 2 the food. `One 10-lb bone-in, fully cooked, spiral-sliced ham` → food `fully cooked`, unknown.
  - The example named in the code fails: in `1 cup no added salt, chopped tomatoes` "no" is a unit word and is removed. The result is two foods, `salt` and `chopped tomatoes`.
- **I5. Otherwise part 1 is the food.** `1 brown onion, diced` → `brown onion`.
- **I6. Each later part, in order:**
  - **I6a. A food that is not itself a qualifier.** After a food that ends in "salt" it becomes a food of its own: `1 tsp salt, black pepper`. After any other food it is left out: `1 onion, black pepper` → `onion`. Code: `recipes/capture.py:salt_comma_food:769`.
  - **I6b. A part word** (G5a). `1 lemon, juiced` → master food `lemon juice`.
  - **I6c. A qualifier is kept, the rest is left out.** `1 sweet pepper, any variety, chopped` → qualifier `chopped`.
- **I7. Juice, peel, rind or zest "of" or "from" something.** The words behind it become the food, the part is set, and the words before it are dropped. `1 tsp grated zest of lemon` → master food `lemon zest`; "grated" is lost.
  - When only a jar, can, tin, bottle, packet, package, tub or pot follows, the words before it stay: `1 cup pickle juice from the jar` → `pickle juice`.
  - `1 cup lemon juice from concentrate` → food `concentrate`, unknown.
- **I8. Clove as a spice.** When the load has an amount whose unit is not clove, and the only word left is clove or cloves, the word stays. `1/4 teaspoon cloves` → `cloves`. Code: `recipes/capture.py:spice_clove_after_amount:877`.
- **I9. Amount at the front removed again,** as in H1. When that would break a food kept by H3, only the number is removed.
- **I10. Commas at the end are removed.** When no word is left, there is no food.

## J. Other words removed before the look-up

Code: `recipes/capture.py:item_of:1453`. In this order. "Not a master food" means the whole phrase is not an entry.

- **J1. Asterisks at the edge of a word.** `1 cup flour**` → `flour`. Inside a word they stay: `1 cup m*lk` → unknown.
- **J2. No-salt words.** Only when the phrase is not a master food and not every word has a capital. The first one found is removed and kept as a qualifier, unless it is part of a longer master food. The words: no added salt; no salt (added), not before "substitute"; salt free; without salt; sodium free; no sodium; low, lower, reduced, less or zero with salt or sodium; salt or sodium reduced; saltfree. A hyphen may stand for the space.
  - `1 cup no-salt-added black beans` → `black beans`.
  - `1 cup Salt Free Butter` has capitals, so nothing is removed here; J5 then leaves food `Salt`.
- **J3. Clove with garlic.** When the phrase holds garlic, and clove(s) is in it or is the load's unit: clove(s), "of" behind it, and "fat" before garlic or clove are removed. `2 fat garlic cloves` → `garlic`.
- **J4. "salt pepper" at the start.** Pepper becomes a second food. `1 tsp salt pepper`.
- **J5. Words behind salt, sugar, honey or flour.** When the longest master food at the start ends in one of these four words, everything behind it is removed. `1 tsp sea salt from the mill` → `sea salt`. `1 lb salt cod` stays, because `salt cod` is an entry.
- **J6. First word your, use, using, my or our.** Removed, again and again, while the phrase is not a master food. `2 cups your favorite salsa` → `favorite salsa`.
- **J7. Tail words.** Only when the phrase is not a master food. The text is cut before the first of these, with "also", "can", "or" or "you can" before it:
  - for; plus; plus more; sub in; sub with; sub (not before roll, bun, sandwich); substitute (with a word behind it); including; alternatively; preferably; ideally; aka; also known as;
  - i use, used, like, prefer, have, take, love, had, keep, also; i'm; i am; we use, used, love; you; you can; you could; your; my; our;
  - use; if; if using; if you, not, making, needed; can be; can sub, replace, swap, also; depending on; see note(s); which is; as needed; approx(imately); like; works; will work; would work; available; whatever; whichever;
  - is a, an, the, my, our, best, great, optional, available, fine, ok; any kind, type, variety, colour, brand;
  - mixed with; dissolved in; beaten with; made with; soaked in; reserved from; packed in; drained well; *word* removed;
  - to garnish, cover, roll, spread, grease, fry, make, brush, coat, roast, dip, sprinkle, cook, mix, dust, soak, sauté, top, toast, rub, shallow, thin, brown, squeeze, dot, sweeten, drizzle, flavour, pickle, serve, work, melt, help, bread, poach, whisk, activate, balance, taste.
  - `2 cups oil for frying` → `oil`.
- **J8. Dash.** Only when the phrase is not a master food. The text is also cut at the first dash with a space behind it, when that comes before the tail word. `1 cup butter - cold kind` → `butter`.
- **When J7 and J8 do not cut:**
  - a tail word at the very start; "ready to roll"; "plus" before a number and a unit;
  - a dash whose two neighbours, joined, are a word of the master lists; a dash next to a digit: `2 tbsp butter - 30 g`;
  - every word has a capital: `2 cups Oil For Frying`;
  - no master food stands before the cut.
- **Brand before the dash.** When the text before the dash is in capitals, or each of its words has one, and a master food stands behind it, the text behind it is kept. `1 cup HEWITT'S - milk` → `milk`.
- **J9. Not English.** No food, unknown, listed in `NON-LATIN.csv`. Code: `recipes/capture.py:non_latin_reason:207`. The tests run in this order:
  - a letter that is not Latin: `1 cup 牛奶`;
  - the code `g0SX` with digits, or a word of `NON-ENGLISH-MARKERS.csv`: q.b., sale e pepe, peper en zout, suiker, eieren, uovo, uova, glutenvrij, kristalsuiker, tempo di realizzazione, a phrase that starts with poivre; and sel, sale, sal, salz, pepe, pfeffer as the whole phrase;
  - a Latin plant or animal name: a capitalised word, a small word, and a marker such as lycopersicum, vulgaris, sativa: `2 Solanum lycopersicum`.
  - `Salt (नमक) – to taste` → `Salt`, because G6 removed the bracket.

## K. The look-up in the master lists

Code: `recipes/capture.py:match_food:1037`, `recipes/capture.py:longest_run:1016`.

- **K1. Compare form.** Small letters; `’` equals `'`; the full stop at the end of a word is dropped; a comma counts as nothing. No spelling is corrected and no plural is changed. Code: `recipes/capture.py:key:181`.

```mermaid
flowchart TD
    A(["Phrase"]) --> K2{"K2. Whole phrase an entry?"}
    K2 -->|yes| F(["That entry"])
    K2 -->|no| K3{"K3. ® or ™?"}
    K3 -->|yes| K3a{"K3a. PO decision WHOLE?"}
    K3a -->|yes| W(["Product entry, or JUNK brand, or no entry"])
    K3a -->|no| K4["K4. Words behind the brand"]
    K3 -->|no| K4B["K4. All words"]
    K4 --> R{"Longest run that is an entry"}
    K4B --> R
    R -->|none| N(["No master food"])
    R -->|one| F
    R -->|"several of equal length"| K5["K5. Tie rules, a to e, in turn"]
    K5 -->|one left| F
    K5 -->|still several| T(["K5f. Tie: no food, unknown"])
```

- **K2. Whole phrase.** `2 eggs` → `eggs`. `Lipton® Recipe Secrets® Onion Soup Mix` is an entry as a whole: JUNK.
- **K3. Brand.** The brand is the word before the first mark and the capitalised words before it; the rest runs to a comma, bracket or semicolon. Unit words at its start are dropped. Code: `phase5/brand_split_v15.py:split_brand:25`.
  - **K3a. Decision WHOLE** in `brand-decisions-applied.csv`. The product is looked up by its name without marks, then as printed. If absent, a brand on `JUNK-BRANDS.csv` gives JUNK. If that fails too, there is no master food. `Success® White Rice` → JUNK. When two entries share a name, JUNK wins, then the more detailed label, then the first by alphabet.
  - **K3b. Nothing behind the mark.** The mark is removed and the name looked up. `1 bunch Broccolini®` → `broccolini`.
  - **K3c. Otherwise** only the words behind the last mark go to K4. `Blue Plate® Mayonnaise` → `mayonnaise`. `Tyson® Crispy Chicken Strip` → `chicken`.
- **K4. Longest run.** All runs of neighbouring words are tried, longest first. `chopped fresh thyme leaves` → `fresh thyme leaves`. No run: `1 cup zorbleflax` → food as printed, unknown.
- **K5. Several runs of the same length.** Tried in this order:
  - **K5a. The same food twice.** The last one is taken. `rice rice` → `rice`.
  - **K5b. Words ignored in a tie.** Water, roses, ice, bold, cold water, grate; the JUNK entries green, gold, fillets, flakes, flake, spray, sprinkle, drizzle, whipped; the NON-INGREDIENT entries count, to garnish, pan, ingredients, brine, notes, decoration, to decorate, glaze, toppings, to finish. If one entry is left, it wins. `1 green apple` → `apple`.
  - **K5c. NON-INGREDIENT and IGNORE entries dropped.** If one is left, it wins. `dried string pasta` → `pasta`.
  - **K5d. Qualifiers taken out and K4 repeated.** Used when one entry wins. `frozen corn kernels` → `corn`. Code: `recipes/capture.py:match_after_qual_strip:1145`.
  - **K5e. All ALCOHOL, or all JUNK, or all IGNORE.** The neighbouring words together become the food, with that label. `blended Scotch whisky` → `Scotch whisky`, ALCOHOL.
  - **K5f. Still a tie.** No food, unknown. `1 cup butter flour`.

**How one entry is made from the lists.** Code: `phase5/masters_io_v15.py:merge:80`. (From the code.)

- Within one file, spellings that differ only in the compare form are one entry; the one with the most recipes is kept.
- The folder `mapped/` goes before the main folder.
- A food in several files gets all labels, at most three; a parent label beside its child is dropped.
- A food on `JUNK.csv` is JUNK only.
- A word that is a heading word and a food keeps both (L5).

## L. Food, labels and qualifiers settled

Code: `recipes/capture.py:item_of:1453`. In this order.

- **L1. Only qualifiers in the phrase.** No food; the line is a heading when nothing else was found. `1 cup chopped`.
- **L2. Juice, zest, rind or peel.** When a part was set (G5a, I6b, I7), the entry "food part" is used if it exists; if not, the entry stays. The food is first tried without `s`, then without `es`, then as printed. `2 oranges, juiced` → `orange juice`. Code: `recipes/capture.py:yield_master:1263`; marked for removal in v1 (#687).
- **L3. Coriander and fenugreek.** Only when the entry is that single word. Code: `recipes/capture.py:t30_verdict:1420`.
  - **L3a. Coriander.** Powder, ground or seed(s) → spice. Else a herb word (leaves, bunch, sprig, stem, root, cup, handful, fresh, chopped, cilantro, garnish and others) → herb. Else a spoon, pinch or dash → spice. Else no entry.
  - **L3b. Fenugreek.** A leaf word without seed(s) or whole → herb. Seed(s), whole, ground or powder without a leaf word → spice. None of them but a spoon, pinch or dash → spice. Else no entry.
  - On an and/or line the spice words count only in the food's own phrase; herb words count on the whole line, and so do neighbouring herbs such as parsley or mint.
  - `1 tsp coriander` → spice. `1 bunch coriander` → herb. `2 coriander` → unknown.
- **L4. Heading word on a line with quantity and unit.** An entry labelled NON-INGREDIENT:SUB-HEADER, such as sauce or base, is not used; the food is the phrase, unknown. `1 cup xyzzy sauce`. With a quantity only, the entry stays: `2 sauce` → `Sauce`, approved.
- **L5. Heading word on a line without quantity and unit.** Inside a longer phrase the entry is dropped: `About 2 sauce` → unknown. When it is the whole phrase, the heading label is used, and M2 makes the line a heading. (The second half from the code.)
- **L6. Qualifiers in the phrase.** Words outside the entry that are qualifiers, longest first, are put in front of the food and stored. `2 large eggs` → food `large eggs`, qualifier `large`. Other words are only in `phrase`: "English" in `English Worcestershire sauce`. Code: `recipes/capture.py:list_words:1243`.
  - The order of the words can change: `frozen corn kernels` → food `frozen kernels corn`.
- **L7. Salt words printed back.** The words of J2, and "unsalted", go back to where they stood. From the front or a bracket: `1 stick of butter (unsalted)` → `unsalted butter`. After a comma: `1 cup butter, unsalted` → `butter, unsalted`. Code: `recipes/capture.py:o23_food:401`.
- **L8. Dairy-free.** A phrase or food with dairy-free, dairy free, non-dairy, non dairy or nondairy loses a DAIRY entry that has none of these words, and is unknown. `1 cup dairy-free cheddar cheese`. Code: `recipes/capture.py:dairy_free_demote:1692`.
  - The hyphen counts: `dairy free milk` is an entry; `dairy-free milk` is not, and is unknown.

## M. The state of the line

Code: `phase5/line_state_v15.py:food_state:29`, `phase5/line_state_v15.py:combine:49`, `recipes/capture.py:structure_ok:1711`.

```mermaid
flowchart TD
    A(["Foods of the line"]) --> M2{"M2. No amount, and a food is a heading word?"}
    M2 -->|yes| H(["Heading"])
    M2 -->|no| M1["M1. State of each food"]
    M1 --> S{"One food?"}
    S -->|yes| O(["State of that food"])
    S -->|no| P{"M3. Optional line?"}
    P -->|yes| B(["Best state"])
    P -->|no| Q{"Relation"}
    Q -->|"or"| B
    Q -->|"and, none"| W(["Weakest state"])
    Q -->|"mixed, or(and)"| M4{"M4. Structure readable?"}
    M4 -->|no| U(["Unknown, listed in MIXED.csv"])
    M4 -->|yes| C(["Worked out from the structure"])
```

- **M1. One food.** No entry → unknown. Label starts with NOT FOOD or NON-FOOD → reject: `1 large sausage casing`. Any other entry → approved, also JUNK, IGNORE and NON-INGREDIENT.
- **M2. Heading word without an amount.** The line becomes a heading with the label NON-INGREDIENT:SUB-HEADER. (From the code.)
- **M3. Several foods.** The order from best to weakest is approved, unknown, reject. "Or" takes the best, "and" the weakest. An optional line always takes the best.
- **M4. Mixed lines.** The structure in the and/or file, such as `1 AND (2 OR 3)`, is worked out with M3. It must use only numbers, AND, OR and brackets, and name every phrase. The line is unknown, and listed in `MIXED.csv`, when the structure cannot be read, or a phrase gave no food or more than one. An optional line is excused.
  - `1/2 teaspoon lemon juice, and rind, or soda, or nutmeg` → "rind" gives no food → unknown.
- **M5. Relation stored for a comma list after salt.** Two foods → "and". Three or more → "none": `Salt, pepper, paprika`.
- **M6. Quantity and unit** are copied from the load.
- **M7. Count behind the food** (D5) is stored as quantity when the load has none and the line has one food.

## N. Second reading and percentages

- **N1. Second reading.** Only when the line is unknown, it is read again from C with the rules below. The second result is kept only when it is not unknown. Code: `recipes/capture.py:build:1823`.
  - **N1a. Hyphen between a letter and a space with a number behind it** is removed: `Oil- 1 tbsp` → `Oil`. Unknown without the second reading.
  - **N1b. Up to 40 characters without digits, ending in a dash or colon,** is a heading: `Two zorble -`.
  - **N1c. Full stop at the end of the phrase** is removed. `1 cup olive oil.` is already approved in the first reading, because K1 drops that full stop.
- **N2. Fat on meat.** On a food labelled MEAT, "N% fat" anywhere on the line is stored as a qualifier; not "N% fat free". The bare qualifier "fat" is dropped. `1 lb ground beef, 80% lean 20% fat` → `20% fat`. Code: `recipes/capture.py:add_percent_qualifiers:1777`.
- **N3. Cocoa on chocolate.** When "chocolate" is on the line and the entry has no `%`, "N% cocoa" or "N% cacao", with or without "solids", is stored as a qualifier; not "cocoa butter". `100 g dark chocolate 70% cocoa`.

## O. What is written

Code: `recipes/capture.py:main:1998`. (From the code.)

- **O1. `capture/lines.jsonl`:** one record per distinct line, with its state and how often it occurs.
- **O2. `capture/recipes.tsv`:** per recipe, the number of lines in each state.
- **O3. Review lists:** `MIXED.csv` (M4), `UNCLEAR-LINES.csv` (H5), `NON-LATIN.csv` and `NON-EN-RECIPES.csv` (J9), and counts of ties, left-out texts and foods without an entry.
- **O4. Outside the work folder:** `input/masters/helper-files/NON-LATIN.csv` is replaced on every run.

## P. In the code, but switched off

These do nothing in `pipeline records`, whose switches are in `pipeline/records.py:CAPTURE_TESTS:38`.

- **P1. Names with capitals refused** (`recipes/capture.py:tc_should_refuse:481`); `TITLE-CASE-REFUSED.csv` therefore stays empty.
- **P2. Amount at the end of the phrase removed,** T27 (`recipes/capture.py:drop_trailing_amount:917`).
- **P3. Amount removed by H6 stored as quantity,** T11q.
- **P4. Percentage in the phrase kept as a qualifier,** T35.
- **P5. Unit word left in the phrase removed,** T33.
- **P6. "plus" left after a sum removed,** T31.
- **P7. Dash at the end of a word ignored in the look-up,** T2 and T4. **JUNK-CHECK list for brands,** T1.

## Points to check

Seen on the example lines only. How many recipe lines are affected was not counted.

**Food lost or wrong**

- `For the salad: 2 tomatoes` and `Add 2 cups flour` are headings (D6, D7).
- `1 cup no added salt, chopped tomatoes` gives the food `salt` (I4).
- `1 cup Salt Free Butter` gives the food `Salt` (J2, J5).
- `1 cup lemon juice from concentrate` gives `concentrate` (I7).
- `One 10-lb bone-in, fully cooked, spiral-sliced ham` gives `fully cooked` (I4).
- A unit word before a comma is removed together with the comma (H4, #668).

**Printed form changed or missed**

- `frozen corn kernels` is stored as `frozen kernels corn` (L6).
- `1 cup dairy-free milk` is unknown, `1 cup dairy free milk` is approved (L8).
- `1 cup “sugar”` with curly quotation marks is unknown (C2).
- `Salt, pepper, paprika` gets the relation "none" (M5).

**Differences from `docs/flow-map/05-capture.md`**

- It does not name D6, the page-text starts written in the code.
- Its rule 9 says the text after "For …:" is read. After "For the …:" it is not (D6).
- Its rule 11 says nothing more is removed after a unit. Numbers, "of" and the load's amount words still are (H1b).
- Its rule 7 says the line stays after "optional", "to taste" and "serve" when a food follows; the same holds for "to garnish" (D7).
