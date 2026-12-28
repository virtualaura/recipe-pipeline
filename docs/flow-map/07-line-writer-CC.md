# 07 Line writer, in detail: every rule applied to a printed line

This file lists each decision and each text change of the line writer, one rule at a time, in the order the code runs. The overview is `docs/flow-map/07-line-writer.md`.

**How the examples were made.** `venv/bin/python tools/flow_map_line_writer_detail.py` runs the functions of the line writer and writes four files. It takes about a minute and changes no recipe or database.

- `docs/flow-map/line-writer-detail-cases.csv`: written example lines for parts C to P, with the text after each stage, the amount of the second reading and the amount of the load.
- `docs/flow-map/line-writer-detail-lines.csv`: whole stored lines for parts Q to V. The food record is typed in, as the leftover pass would give it.
- `docs/flow-map/line-writer-detail-checks.csv`: the smaller functions, one call per row.
- `docs/flow-map/line-writer-detail-sample.csv`: the 292,987 lines of the sample run `work/v0.1-check-line-writer`, built again. All of them equal the stored lines. "In the sample" below means a count from this file.
- An example or rule marked "from the code" was read in the code and not run.

**What goes in.** The line as the load stored it (printed text, group heading, first amount), and the food record of the leftover pass. **What comes out:** one stored line with a fixed set of keys.

**What the food words do here.** Parts C to O read the amount again. They also find a food, and that food is dropped: the stored food comes from the leftover pass. Food rules are listed because they decide which amount is kept.

**Numbers.** Parts E to O hold the same steps as parts D to N of `docs/flow-map/04-load-detail-CC.md`, one letter further on, with the same number behind the letter where the rule is the same. "Differs from the load" marks every rule where the writer does something else.

## The whole flow

```mermaid
flowchart TD
    A(["Recipe of the load"]) --> A1{"A. Recipe and line taken?"}
    A1 -->|no| SK["Left out"]
    A1 -->|yes| B{"B. Food record found?"}
    B -->|no| BF["Failed check: the run stops"]
    B -->|yes| C["C. Site rule"]
    C --> D["D. Line cleaned"]
    D --> E["E to L. Line cut into quantity, unit, food words"]
    E --> M["M. Readers tried in turn"]
    M --> N["N. Amount tried once more"]
    N --> O["O. Sums and ranges"]
    O --> P{"P. Second reading found an amount?"}
    P -->|yes| P1["All amount fields from the second reading"]
    P -->|no| P2["All amount fields from the load"]
    P1 --> Q["Q. Unit compared with the food"]
    P2 --> Q
    Q --> R["R. Quantity as lowest and highest number"]
    R --> S["S. Cleaned text, optional mark, group"]
    S --> T{"T. Several foods?"}
    T -->|no| T1["One food, or none"]
    T -->|yes| U["U. Amount for each food, when every food has one"]
    T1 --> V["V. Standard units"]
    U --> V
    V --> W{"W. Checks passed?"}
    W -->|no| BF
    W -->|yes| X["X. Written, when equal to the check run"]
    X --> Y(["Y. Counts, hold at the push"])
```

The whole flow runs twice. The check run (`recipes/ingredient_json_write.py:dry_run:307`) writes no recipe; the write (`recipes/ingredient_json_write.py:write:463`) builds every line again.

## A. Which recipes and lines are taken

- **A1. English only.** Recipes whose language is `en` are read from `load/recipes.db`.
- **A2. In the leftover output.** A recipe whose id is not in `leftover/recipes.tsv` is left out. No message is given (from the code).
- **A3. Lines.** Every entry of the recipe's ingredient list, in page order. An entry that is no object is left out (from the code).
- **A4. Two records with one key** in `leftover/lines.jsonl` stop the run (`recipes/ingredient_json_write.py:load_capture:282`, from the code).

**The foods known here** (`phase5/masters_io_v15.py:master_foods:138`). **Differs from the load**, which uses the approved foods of `state/recipes.db`. "Known food" below means a name on this list:

- **A5.** All `.csv` files directly in `input/masters/` and in `input/masters/mapped/`; never `not-main/`. A word that is in `mapped/` uses only its rows there.
- **A6.** Left out: words whose kept row is in `NON-INGREDIENT.csv` or `IGNORE.csv`, or whose label starts with NOT FOOD, NON-FOOD or NON-INGREDIENT. A word on `JUNK.csv` stays known.
- **A7.** Every spelling of a kept word is known, in small letters.

## B. The food record is found

Code: `recipes/ingredient_json_write.py:stored_key:178`, `phase5/optional_line_key_v15.py:line_key:23`.

The key is the printed line, with several spaces read as one, plus the optional mark. The mark is decided here again; the one from the load is not used.

**The optional mark** (`phase5/line_optional_v15.py:optional_reason:36`). List marks at the start (`-`, `•`, `*`, `▢`, "null", "none") are ignored. The first yes decides:

```mermaid
flowchart TD
    A(["Printed line and group heading"]) --> B1{"B1. Word optional, and not after plus more?"}
    B1 -->|yes| O(["Optional"])
    B1 -->|no| B2{"B2. Starts with optional, optionally, suggested, suggestion?"}
    B2 -->|yes| O
    B2 -->|no| B3{"B3. optionally omitted?"}
    B3 -->|yes| O
    B3 -->|no| B4{"B4. Label at the start on the list?"}
    B4 -->|yes| O
    B4 -->|no| B5{"B5. Group heading on the list?"}
    B5 -->|yes| O
    B5 -->|no| R(["Required"])
```

- **B1.** "optional" anywhere: `1 cup nuts (optional)`. Not when "plus more" stands before it: `1 tsp thyme, plus more for garnish (optional)` is required.
- **B2.** The line, or a bracket at its start, begins with a word of `OPTIONAL-WORDS.csv`, kind `optional`: optional, optionally, suggested, suggestion, suggestions. `Suggested: lime wedges`.
- **B3.** "optionally omitted" or "optionally be omitted".
- **B4.** Up to 40 characters before the first colon, without digit or bracket, are on the list of kind `label`: optional, optionals, garnish, garnishes, for garnish, for serving, to serve, serve with. `Garnish: 2 lemons`.
- **B5.** The group heading is on the list of kind `heading` (2,505 rows). `To serve` is on it; `Toppings` and `For the sauce` are not.
- **B6. How B4 and B5 compare.** Small letters; `(s)` and `(es)` dropped; `'s` becomes `s`; everything except a to z, digits and `&` becomes a space (`phase5/helper_lists.py:heading_key:807`).
- **B7. "Header," lines.** A line that starts with `Header,` also has the site in its key: `Header, 2 waffles`. This holds for every site.
- **B8. No record with this key.** The line is noted as failed in the check run; see W8.

## C. Site rule

Code: `phase5/line_rules_v15.py:apply:100`. The rules come from `SITE-RULES.csv`. Letters of the site name may be large or small. The stored printed line is not changed. 1,468 lines in the sample.

- **C1. Every other site.** No change.
- **C2. recipecialist.com: label removed**, once. `Self Raising Flour: 275g self-raising flour` → `275g self-raising flour`.
- **C3. vivachefs.com: count moved.** `Onion 1 Count` → `1 Onion`.

The rule for performancefoodservice.com is on the list and switched off.

## D. The line is cleaned

Code: `phase5/raw_clean_v15.py:clean_raw:104`. **Differs from the load**, which has no such step. It changed 4,577 lines in the sample. The steps run in this order:

- **D1. Broken punctuation.** The control characters U+0091 to U+0097 become the quotation mark, bullet or dash they stand for, unless U+0080, `Â` or `Ã` stands before them. `Butter[U+0096] 2 tbsp` → `Butter – 2 tbsp`.
- **D2. Degree sign.** Kept in this reading, so `111° C` is not read as 111 cups.
- **D3. Characters removed anywhere:** emoji and symbols such as `✔ ▢ ★`; invisible characters such as U+200B; characters without a meaning; the broken-character mark. `®` and `™` stay. `✔️ 1 cup milk` → `1 cup milk`.
  - Control characters such as U+0002 are not removed.
- **D4. Marks become a space:**
  - at the start: a run of `- – — * • ▪ ◦`, or quotation marks `"` or `''`;
  - at the end: `"` or two or more hyphens;
  - anywhere: two or more `"`, or two or more hyphens with spaces around them.
  - `"1 can or carton of tomato sauce"` → 1 can; the load had nothing. `– 2 cups flour` → 2 cups; the load had nothing.
- **D5. Dash glued to the amount** (`phase5/raw_clean_v15.py:split_glued_dash:50`). A word or `)`, a dash, then a digit or fraction: the dash gets a space on both sides. `Water-3/4 cup` → `Water - 3/4 cup`. Not changed:
  - in a web address;
  - `)` with a digit or fraction before the bracket: `2 cups (480 ml)-3 cups milk`;
  - a word of 1 or 2 letters, "omega", or a number word: `V-8 juice`, `omega-3 oil`, `twelve-2 cups`;
  - a digit directly before the word, or a unit word with a digit earlier on the line: `1 lb-2 lb beef`;
  - a hyphen without a space before it, when no amount with a unit follows: `Level-1`.
- **D6. Unit glued to its number after a dash** (`phase5/raw_clean_v15.py:split_glued_unit:83`). `Sugar – 1cup` → `Sugar – 1 cup`. Not changed:
  - no food word before the dash; the unit is `c`; the unit is not marked `capture_strips` in `UNITS.csv`;
  - another dash with spaces earlier: `Potato - Chorizo – 1cup`;
  - a comma or `;` later, outside brackets: `Salt – 1tsp, sugar`;
  - an amount and unit directly before the dash: `1 cup – 200g flour`.
- **D7. Spaces.** Several become one; both ends are trimmed.

The result is read once per text and group heading, and reused.

## E. List marks, web codes and shop text

Code: `phase5/ingredient_lines_v15.py:_furniture:638`; E6 is in `phase5/ingredient_lines_v15.py:_extract_core:654`. Same as the load. D has already removed most marks.

- **E1. Web codes decoded.** `mac &amp; cheese` → `mac & cheese`.
- **E2. Start of the line.** Any run of `-`, `•`, `*`, `▢`, "null " or "none " is removed. `null 2 cups flour` → `2 cups flour`.
- **E3. Symbols become a space:** `☆ ★ ◎ ● ◆ ◇ ○ 〇 • ▢ ♦ ※ ✓ ✔ ➤ ►`.
- **E4. Shop text becomes a space:** "Add To Cart", "Added To Cart", "Add To Bag", "Added To Bag", "View Bag", "Continue Shopping", "Cart Error"; "Update the quantity" and "Some items became unavailable" with everything after them; prices after `∙ $` with their pack or weight. `2 cups flour Add To Cart` → `2 cups flour`.
- **E5. Spaces.** Several become one; both ends are trimmed.
- **E6. Half and half.** After part F, "half and half", "half & half", "half n half" and "half n' half" become `half-and-half`.

## F. An amount after the food goes to the front

Code: `phase5/lines_v15.py:reorder:128`. Same as the load, with the unit words of I5.

```mermaid
flowchart TD
    A(["Line"]) --> F1["F1. Commas around the unit removed"]
    F1 --> F2{"F2. Words, then a colon or spaced dash, then an amount?"}
    F2 -->|yes| F4["F4. Rebuilt: amount, words, rest after a comma"]
    F2 -->|no| F3{"F3. Words without a digit, then amount and unit at the very end?"}
    F3 -->|yes| F4
    F3 -->|no| Z(["Unchanged"])
```

- **F1. Commas around the unit.** `1, tbsp, Parsley` → `1 tbsp Parsley`.
- **F2. Colon or dash before the amount.** The words before must not start with a digit and must hold no colon, hyphen or dash. A dash needs a space on both sides. `brown sugar: 1/4 cup` → `1/4 cup brown sugar`; `pepper - a pinch` → `a pinch pepper`. A label counts as a food: `Garnish: 2 lemon wedges` → `2 lemon wedges Garnish`.
- **F3. Amount at the end.** The words hold no digit and none of `½⅓⅔¼¾⅛`; the line ends with a quantity and a unit. `Butter 2 tbsp` → `2 tbsp Butter`. A number without a unit is not moved: `egg 1` → no amount.
- **F4. Rebuilding.** The amount is cut at its first comma; what follows goes to the end. `ham: 1/4 pound, shaved` → `1/4 pound ham, shaved`.

## G. Which part of the line is read

Code: `phase5/ingredient_lines_v15.py:gate:95`. Result: the text to read and the text set aside, or "not read". Same as the load. The first rule that applies decides, except G6, which continues with the shortened text.

"Plus and an amount" means `plus` or `+` followed by a digit, one of `½⅓⅔¼¾⅛`, "one", "two", "three" or "a ".

```mermaid
flowchart TD
    A(["Line after E and F"]) --> G1{"G1. Two amounts joined by plus, then the food?"}
    G1 -->|yes| G1a["Only the food is read"]
    G1 -->|no| G2{"G2. Plus after the food?"}
    G2 -->|"plus extra, more, a little"| G2a["Text before plus is read"]
    G2 -->|"plus an amount"| G3{"G3. A second food after it?"}
    G3 -->|yes| G3a["plus becomes and; G starts again"]
    G3 -->|no| G3b["Text before plus is read; second amount marked"]
    G2 -->|no| G4{"G4. each: ?"}
    G4 -->|yes| G4a["Commas after each: become and; G starts again"]
    G4 -->|no| G5{"G5. Plus and an amount still there?"}
    G5 -->|yes| G5a["Every plus becomes and; G starts again"]
    G5 -->|no| G6["G6. Label removed"]
    G6 --> G6q{"No amount, and a list?"}
    G6q -->|yes| N["Not read"]
    G6q -->|no| G7{"G7. Zest or juice of …?"}
    G7 -->|yes| G7a["The fruit is read; G starts again on it"]
    G7 -->|no| G8{"G8. Ends in a colon, no amount?"}
    G8 -->|yes| N
    G8 -->|no| G9{"G9. such as, e.g., like?"}
    G9 -->|yes| G9a["Text before it is read"]
    G9 -->|no| G10["G10. Whole line is read"]
```

- **G1. Sum before the food.** Quantity, unit, plus, quantity, unit, then text starting with a letter; a bracket between them is skipped. Only the food is read; O1 reads the sum. Not used when the food part holds another "plus and an amount". `1/4 cup plus 2 Tbsp. olive oil` → reads `olive oil`.
- **G2. Plus after the food.** Applies when the line has "plus and an amount", or "plus" with extra, more, a little, a bit, some or additional, and a letter stands before the plus. The text before the plus goes through G on its own.
  - `6 tablespoons olive oil, plus a little for coating` → 6 tablespoons.
  - Not used when there is no "plus and an amount" and the line ends with an amount and a unit.
- **G3. A second amount after the plus.** The text after it starts with a digit, a fraction, "one", "two", "three" or "half", and is cut with H to L.
  - Food words are left that do not start with "for" or "to": plus becomes "and", and G starts again. `2 eggs plus 1 egg yolk` → quantity 2.
  - Otherwise the second amount is marked. When a food is found, the amount is emptied. `1 cup sugar plus 2 tablespoons` → no amount.
- **G4. "each:".** Commas after it become "and", the words "each:" go, and G starts again. With nothing after it: not read. `1 teaspoon each: salt, paprika, cumin` → 1 teaspoon.
- **G5. Any plus and amount left.** Every plus becomes "and", and G starts again.
- **G6. Label at the start.** "optional …", "garnish(es)", "topping(s)", "to serve" or "for serving" with a colon is removed. When the rest has no amount at its start, and has two commas, or a comma and later "and" or "or", it is not read: `To serve: spinach leaves, burger buns, red onion and tomatoes`.
- **G7. Zest, juice, rind or peel.** "The" at the start is ignored; "(finely) grated" may stand before the part; two parts may be joined by "and" or `&`. The fruit is read when an amount follows, or when only one or two words follow "of" or "from". `Zest of 1 lemon` → quantity 1. `juice of lemon` → `lemon`.
- **G8. Colon at the end.** Not read, unless the line starts with an amount. `Topping:`.
- **G9. Examples.** Only the text before "such as", "e.g.", "eg", "for example", "for instance" or "like" is read. `1 cup cheese, such as cheddar` → `1 cup cheese`.
- **G10. Otherwise** the whole line is read.

## H. Characters tidied before the cut

Code: `phase5/lines_v15.py:clean:109`; H10 and H11 in `phase5/lines_v15.py:split:172`. Same as the load.

- **H1.** Web codes decoded; the fraction slash `⁄` becomes `/`; the non-breaking hyphen becomes `-`.
- **H2.** Invisible characters removed: U+200B to U+200F, U+2060 to U+2064, U+FEFF, U+00AD.
- **H3.** Spaces around `/` between two digits removed: `1 ⁄ 4 cup sugar` → 1/4 cup.
- **H4.** `(s)` and `(es)` after a letter lose the brackets: `2 egg(s)` → `2 eggs`.
- **H5.** Whole number, hyphen, fraction: the hyphen becomes a space. `1-1/2 cups` → `1 1/2 cups`.
- **H6.** Two amounts with `/` between them at the start: the second goes into brackets. `30g/1oz butter` → 30 g, second measure 1 oz.
- **H7.** "each" at the end of a bracket that holds a digit is removed. `2 cans (14 1/2 ounces each) black beans` → second measure 14 1/2 ounces.
- **H8.** A bracket that holds a Greek, Cyrillic, Hebrew, Arabic, Indic, Thai, Japanese, Chinese or Korean letter becomes a space.
- **H9.** The symbols of E3 become a space, several spaces become one, both ends are trimmed.
- **H10.** Part F runs once more on the tidied text.
- **H11.** `3-to-4` and `4- to 5` become `3 to 4` and `4 to 5`.

## I. The pattern for quantity, unit and brackets

Code: `phase5/lines_v15.py:split:172`, pattern `LINE`. It is read from the first character of the text. Every element may be missing.

```mermaid
flowchart LR
    I1["I1, I2. Quantity or range"] --> I3["I3. Size word"]
    I3 --> I4["I4. Bracket with a measure"]
    I4 --> I5["I5. Unit"]
    I5 --> I6["I6. Bracket with one or two measures"]
    I6 --> I7["I7. Rest: the food words"]
```

- **I1. Quantity,** kept as printed. The first form that fits:
  - whole number and fraction, `1 1/2`; fraction, `1/2`;
  - number, with a point or comma and digits, with or without a fraction character: `2`, `1.5`, `1,5`, `1,000`, `1½`;
  - one of `½⅓⅔¼¾⅛⅜⅝⅞`. `⅙` is not on the list: `⅙ cup sugar` → no amount;
  - a word followed by a space: a few, a couple of, a couple, few, several, a, an, one to twelve, half a, half;
  - a point before the first digit does not fit: `.5 oz lime juice` → no amount.
- **I2. Range.** A second quantity after `-`, `–` or "to": `2–3`, `2 to 3`. The long dash `—` is no range sign: `2—3 carrots` → 2.
- **I3. Size word before a unit.** small, medium, large, big, heaping, heaped, level, fat, plump, scant, rounded or generous is set aside, only when a unit or a bracket follows. `1 heaping cup flour` → 1 cup.
- **I4. Measure in brackets before the unit.** `1 (14.5 oz) can diced tomatoes` → 1 can, second measure 14.5 oz.
- **I5. Unit.** A word of the list below, followed by a space, the end, `(` or a comma. A full stop after it is dropped. A unit needs no quantity: `pinch of salt` → pinch.
- **I6. Measure in brackets after the unit.** One measure, or two separated by `;`, `,` or `/`, with or without "or". "about", "approx.", "approximately", "around", "roughly" and `~` are skipped, only here. `1 can (14.5 oz; 411 g) diced tomatoes` → 1 can, 14.5 oz, 411 g.
- **I7. Rest.** Everything after that.
- **I8. Text before the amount.** The pattern does not search further on. `About 2 cups flour` → no amount. `[U+0002][U+0002] 1 small onion, minced` → no amount.

**The unit words. Differs from the load:** they are read from `UNITS.csv` (`phase5/helper_lists.py:amount_reader_entries:148`).

- A row counts when `amount_reader_reads` is yes, or its proposal starts with "keep" or "add to the amount reader".
- Left out: quantity words (x, count, each, no, unit, half and others), modifiers (heaped, heaping, level, scant), proposals "keep out", and small-letter el, cs and p. `EL`, `El` and `P` count with these capitals only.
- Every unit word named in part H of the load document is still read (191 forms tested, none missing). New here:
  - counts and shares: ball, batch, bowl, chalice, crown, dozen, measure, part, portion, scoop, serving, shot, slab, sleeve, squirt, tot, tub, wedge, pouch, and their plurals;
  - spoons and cups: spoonful, tablespoonful, teaspoonful, dropperful, bar spoon, coffee spoon, dessert spoon, dsp, soup spoon, table spoon, tea spoon, rounded tsp, espresso cup, tea cup, soup can;
  - "grain of", "shake of", "spoonful of", "walnut of";
  - short forms: cc, cl, gm, gms, pck, pckg, pgk, pk, pks;
  - French: boîte, boite, gousse, pincée, tasse, tranche, cuillère à café, cuillère à soupe, and their short forms.
- `2 balls mozzarella`, `1 bowl rice`, `2 parts gin`, `1 dozen eggs`, `2 cl gin` and `1 pouch tuna` have a unit here and none in the load.
- `dl` is no unit word: `1 dl milk` → quantity 1, no unit.

## J. Repairs of quantity and unit

Code: `phase5/lines_v15.py:split:172`. Same as the load, except J7.

- **J1. Marks before the food removed:** `A)`, `A.`, `A -`, `*` and a full stop. `A) Sugar` → `Sugar`.
- **J2. Container with its size.** Only when I5 found no unit. A size (ounce, oz, gram, g, ml, pound, lb, liter, l) directly before can, jar, package, bottle, tin, box, bag, carton, container, tub, pouch, block or log: the container is the unit, the size the second measure. `2 14-ounce cans chickpeas` → 2 cans, 14 ounce. `12-ounce can coconut milk` → can, 12 ounce, no quantity.
- **J3. Weight of the item.** Only when J2 did not apply. A weight in pounds or ounces with a hyphen is set aside. `16-pound duck` → no amount. `1 4- to 5-pound chicken` → quantity 1.
- **J4. Number before a hyphen.** It is first given back to the food words, so that J2 and J3 can read it. When neither applies, it becomes the quantity again.
- **J5. Size and piece.** "N-inch", "N in." or "N cm" before piece, knob, chunk or length: the size is the quantity. `A 2-inch piece of ginger` → quantity `2-inch`, unit piece.
- **J6. Inch or cm read as the unit, then a piece word.** Both are joined: `1 inch piece of ginger` → quantity `1 inch`, unit piece.
- **J7. Standard unit. Differs from the load:** it comes from `UNITS.csv`, and a word that is not there has none. No final "s" is cut. Part V sets it again.

## K. The food words are trimmed

Code: `phase5/lines_v15.py:split:172`. **Only K7 changes the amount.** The other rules decide whether a reader in M recognises the food.

- **K1. Bracket inside the food.** `heavy (whipping) cream` → `heavy cream`.
- **K2. First comma or bracket.** Everything from it on is set aside. `garlic, minced` → `garlic`.
- **K3. Use at the end, repeatedly.** (or) to taste, as needed, as required, for garnish(ing), for serving, to serve, optional, for frying, for dusting, for greasing, for topping, of (your) choice, (at) room temperature.
- **K4. "cut", "torn", "broken", "chopped" or "sliced" with "into" or "in",** and all after it.
- **K5. "with" and juice(s), tops, seeds, skin(s), liquid, stem(s), leaves or bone(s)** at the end.
- **K6. "for" or "to" and one or two words at the end.** `oil to deep fry` → `oil`.
- **K7. Portion word at the start.** side, sheet, shot, dusting, sprinkle, cob, wedge, fillet, knob, stick, pinch, dash, slice, thumb, scoop, grating, glass, wheel, tub, grind, round or head, with or without a size word before it and "of" after it.
  - With a quantity and no unit, it becomes the unit: `8 cobs of corn` → 8 cobs. Otherwise it is set aside.
  - **Differs from the load:** without "of" the whole word is kept: `1 cob corn` → cob. The load cuts its last three letters.
  - **Differs from the load:** "round" counts only with "of": `1 round of brie` → 1 round; `1 round steak` → quantity 1, food `round steak`.
- **K8. Preparation at the end, repeatedly.** peeled, chopped, diced, minced, sliced, grated, roughly, finely, thinly, coarsely, crushed, drained, rinsed, softened, melted, beaten, divided, halved, quartered, cubed, shredded, torn, trimmed, juiced, zested, seeded, pitted, bone-in, skin-on, boneless, skinless.
- **K9. Words at the start, repeatedly:**
  - to taste, as needed, as required, as per (your) taste, of, about, approximately, each, some, additional;
  - small, medium, large, with or without "-sized", tiny, whole, little (not before "gem"), a little, a bit of, lots of, plenty of, (your) choice of, generous, heaping, level, packed;
  - freshly, finely, roughly, thinly, coarsely, thickly, lightly, diagonally, very;
  - chopped, minced, diced, sliced, grated, peeled, softened, melted, cubed, halved, quartered, julienned, drained, beaten, rinsed, squeezed;
  - cold, warm, chilled, refrigerated, hot (only before "cooked");
  - extra, but not before virgin, large, sharp, fine, firm, lean, strong, thick, dry, light or mature.
- **K10. Last tidying,** after part L: "a", "an" or "the" at the start and `. * ! ? † ‡` at both ends are removed. `1/4 of an onion` → 1/4, `onion`.

## L. Cut at "and" or "or"

Code: `phase5/lines_v15.py:split:172`. Connecting words: and, or, `&`, `+`, plus, each with a space on both sides. Same as the load.

- **L1. No cut possible.** With a `/` in the food words, or two or more connecting words, nothing is given back, and the quantity and unit found are lost. M11 and N may still find them: `1 cup red/green pepper` → 1 cup. `1 and 1/2 cups flour` and `salt 1 & 1/2 tsp` → no amount.
- **L2. One connecting word.** Two parts; K9 and K10 run on each. "or" gives the relation "or", all others "and".
- **L3. "ground" at the start of a part** is removed when pepper, black pepper or white pepper follows.
- **L4. No connecting word.** One food phrase.

## M. The readers, tried in turn

Code: `phase5/ingredient_lines_v15.py:_extract_core:654`. The first reader that gives a result ends the search. **What this decides is where the amount comes from.**

```mermaid
flowchart TD
    A(["Text to read, from G"]) --> M1{"M1. Brand or name with capitals?"}
    M1 -->|yes| AM["Amount: split, else N"]
    M1 -->|no| M2{"M2. List of three or more foods?"}
    M2 -->|yes| CH
    M2 -->|no| M3{"M3. Comma list with a shared ending?"}
    M3 -->|yes| M10
    M3 -->|no| M4{"M4. One or two known foods?"}
    M4 -->|one| CH
    M4 -->|two| M5{"M5, M6. Pair safe to read?"}
    M4 -->|no| M10
    M5 -->|yes| CH["M7, M8. Purpose off; count word becomes unit"]
    M5 -->|no| M10
    CH --> M9{"M9. Food refused?"}
    M9 -->|no| SP["Amount: split only"]
    M9 -->|"yes; M10 is left out"| M11
    M10{"M10. One known food covers the words?"}
    M10 -->|yes| SP
    M10 -->|no| M11{"M11. Any known food on the line?"}
    M11 -->|yes| AM
    M11 -->|no| M12["M12. Last resort: six tests"]
```

**Differs from the load in all of M:**

- the foods are those of A5 to A7;
- how often a food is printed alone in the corpus is not counted; every rule of the load that uses such a count gets 0;
- the lists of refused words, preparation endings, bare generics, ignored words and brand names are empty.

A food is looked up as written, then with its last word in the singular (`phase5/lines_v15.py:known_as:281`, `phase5/foodname_v15.py:base:41`; marked in the code for removal in v1, #687).

### M1. Brand or name with capitals

Code: `phase5/rule_score_v15.py:brand_whole_food:60`. Tested on the cleaned line, then on the text from G.

- **M1a.** Food words come from `split`; when it gives none, the line without the amounts at its start is used. Fewer than two words: no.
- **M1b.** ® or ™ on the line: yes.
- **M1c.** Two or more words with a capital, not counting a, an, the, of, and, or, with, for, to, in, on, optional, by: yes. `Red Wine`.
- **M1d.** Exactly one such word, of 5 or more characters, and at most 4 words in all: yes. `Olive oil` is taken as a name; `olive oil` is not.
- **M1e.** Any capital, and one of these words: mix, sauce, seasoning, blend, rub, paste, puree, marinade, dressing, stock, broth, dinner, sachet, envelope, box, grill, protein, edition, barista: yes.
- **M1f. Brand taken off** (`phase5/lines_v15.py:lookup_clean:378`). Up to six times, the words up to ® or ™ (at most five) are removed, until the rest is known. `2 tbsp Roland® Olive Oil` → 2 tbsp. **Differs from the load:** no brand list or word list is used.
- **M1g. Rest not known.** The words up to ® or ™ are removed (`phase5/lines_v15.py:strip_brand:367`), and the shortened line goes through E to O again, without M1. That result is used when it has a food.
- **M1h. Otherwise** the whole name is the food.

### M2. List of three or more foods

Code: `phase5/ingredient_lines_v15.py:many_foods:232`. All must hold, else no:

- `split` gives one food phrase, and from there the line is a list with commas and a last "or" or "and", without brackets;
- three or more items, none with a digit or a sign other than letters, `-`, `'`, `&`, `%`, `™`, `®`, `.`;
- every item is a known food;
- no item makes a known food with the last word of another item;
- with "and", there is no unit, or "each" follows.

`6 cups chicken stock, vegetable stock, or water` → 6 cups.

### M3. Comma list with a shared ending

Code: `phase5/ingredient_lines_v15.py:_b7_reading:546`. A word, a comma, one or two words, "or" or "and", then a known food: M4 is left out. `2 orange, red, or yellow bell peppers` goes on to M11 → 2.

### M4. One or two known foods

Code: `phase5/lines_v15.py:parse:391`.

- **M4a.** `split` gave nothing: no.
- **M4b.** The food words must stand on the line exactly as found, with or without its brackets: else no.
- **M4c. Two foods.** The first takes the longest ending of the second that gives a known food (`phase5/lines_v15.py:shared_ending:327`). Then both must be known, directly or after M1f: else no.
- **M4d. One food.** It must be known, directly or after M1f: else no.
- **Differs from the load:** "whole" and "refrigerated" are not put back, and "optional" is not taken out of the text set aside. Neither changes the amount.

### M5. Is a pair safe to read?

Code: `phase5/ingredient_lines_v15.py:two_foods:185`. A is the first food, B the second. "A C" is A with an ending of B; endings are tried from long to short. **Differs from the load:** without counts, fewer branches are left.

```mermaid
flowchart TD
    A(["A and B"]) --> a{"A equals B?"}
    a -->|yes| N["Refused"]
    a -->|no| b{"B starts with A?"}
    b -->|yes| W["A and B as written"]
    b -->|no| c{"A has a hyphen, is known, B has 2+ words?"}
    c -->|yes| W
    c -->|no| d{"B has 2+ words?"}
    d -->|yes| e{"A C is a known food?"}
    e -->|"yes, with or"| S["A C and B"]
    e -->|"yes, with and"| N
    e -->|no| f{"A is one word and the first word of B is a known food?"}
    f -->|yes| N
    f -->|no| W
    d -->|no| g{"B is a known food?"}
    g -->|yes| W
    g -->|no| h{"First words of A with B are a known food?"}
    h -->|yes| T["A, and first words of A with B"]
    h -->|no| N
```

- `sugar or sugar syrup` → as written. `corn or peanut oil` → corn oil, peanut oil. `vanilla bean paste or extract` → vanilla bean paste, vanilla bean extract. `garlic and onion powder` and `zzqfood or olive oil` → refused.
- **M5a.** After this, both foods must be known.
- **M5b.** Refused when B ends in a count word (leaves, sprigs, stalks, fillets, slices, wedges, florets, pieces, halves, cubes, strips, sticks, heads, bulbs, pods, ears, cloves, rashers, segments, rounds, chunks, stems, or one of them) and A with that word is a known food (`phase5/ingredient_lines_v15.py:count_ending:348`).

### M6. Second chance for a refused pair

Code: `phase5/ingredient_lines_v15.py:or_alternatives:360`. For "or"; for "and" only when the line has no quantity and no unit. Each food must match exactly one known food that covers all its words, and A with the last word of B must not be a known food. Otherwise the pair is dropped.

### M7. Purpose taken off the food

Code: `phase5/ingredient_lines_v15.py:purpose_off:152`. "for (the)" and one or two words at the end go, when the rest is known. K6 has usually done this already.

### M8. A count word after the food becomes the unit

Code: `phase5/ingredient_lines_v15.py:unit_after_food:526`. **Changes the unit.** All must hold: a quantity, no unit, one food, and the food without its last word is a known food.

- The words: sprig, clove, stalk, stick, slice, rib, bulb, head, bunch, fillet, leaf, pod, ear, floret, wedge, knob, strip, rasher, cube, and their plurals.
- `2 thyme sprigs` → 2 sprigs. `3 bay leaves` → 3 leaves, because "bay" is known here; part Q takes "leaves" off again. The load gives no unit.

### M9. Foods that are refused

Code: `phase5/ingredient_lines_v15.py:_bad_food_words:538`. One yes refuses the result of M2 to M8. M10 is then left out, and M11 is next.

- the first word printed twice: `lime Lime juice`;
- the food starts with a unit word, also before a hyphen: `part-skim ricotta`;
- it holds a colon, or a sign not allowed in M2;
- it holds "of" and an amount;
- it holds a digit, except in "2%", "2-inch", "5-spice", "5-minute" and "7-grain".
- **Differs from the load:** no list of words that are no food, and no test for a preparation word at the end.

### M10. One known food that covers the food words

Code: `phase5/ingredient_lines_v15.py:scan_fallback:424`. Only when M2 to M6 gave no result at all.

- **M10a.** Starts with "for" and has no digit or fraction: no.
- **M10b.** Two foods, or "or" in the text set aside: read as a list of alternatives (`phase5/ingredient_lines_v15.py:scan_list:290`). It needs an "or", and no "and", `&`, "plus" or digit; at least two items; each item exactly one known food that covers its words; and no item that makes a known food with the last word of another.
- **M10c.** Descriptive words only: the part after the comma is added (`phase5/ingredient_lines_v15.py:join_descriptors:337`). `4 boneless, skinless chicken thighs` → quantity 4.
- **M10d.** No food words, but a bracket without a digit and then words: those words are used.
- **M10e.** No words, a digit in them, or "or", "and" or `&` set aside outside brackets: no.
- **M10f.** Preparation words are taken off the front. Then exactly one known food must be found, with no word left over (`phase5/ingredient_lines_v15.py:uncovered:268`). Next, the words as printed are tried in the same way. A word that `QUALIFIERS.csv` marks as staying in the food does not count as left over.
- **M10g.** Otherwise a food with its count word, such as "banana leaves", is looked for (`phase5/ingredient_lines_v15.py:count_compound:407`).
- **M10h.** `split` gave nothing: the whole line is scanned, only without digit, fraction or `/`. No amount is taken here.
- **M10i.** The result is refused by the tests of M9, without the "of" test, and also when it holds `/`.

### How the words are compared with the known foods

Code: `phase5/phrase_scan_v15.py:match_all:135`. Used by M5b, M6 and M10, and in a changed form by M11 (`phase5/rule_score_v15.py:scan:112`).

- Letters are made small, invisible characters removed, curly apostrophes made straight (`phase5/phrase_scan_v15.py:tokenise:66`).
- A comma, `;`, `:`, `•`, `|`, "and", "or", "plus" and any word with a digit end a run of words. A hyphen or `/` splits a word and does not end the run.
- Plural endings are cut and hyphens read as spaces, on both sides (`phase5/phrase_scan_v15.py:norm:55`, `phase5/phrase_scan_v15.py:fold:44`; marked for removal in v1, #687).
- From left to right, the longest known food at each place wins.
- A word counts as left over unless it is a filler word, a preparation word, shorter than 3 letters, or a one-word entry of `NON-INGREDIENT.csv`. **Differs from the load,** which uses `line_drops` of `state/recipes.db`. chicken, milk, soy, citrus, breast(s), thigh(s) and sugar(s) are never treated as such an entry.

### M11. Any known food on the line

Code: `phase5/ingredient_lines_v15.py:one_food_reading:505`, `phase5/rule_score_v15.py:foods_on_line:205`. The amount comes from `split`, else from N.

- **M11a. Text changes first:** full stops after words and all brackets removed; "or other …" cut off; fixed pairs such as "rinsed and drained" removed; "4 and 1" joined; "and/or" becomes "or"; "half and half" joined.
- **M11b.** "salt" and "pepper" both on the line: these two are the foods. `salt and pepper and sugar` → salt, pepper.
- **M11c.** M1 is tested again.
- **M11d.** The line is cut at comma, `;`, and, or, `&`, plus, `+`. In each part the last known food is taken (`phase5/rule_score_v15.py:head_food:163`). A unit word in front of it is removed. With "with", "mixed with" or "for" in the part, a food before that word is preferred: `2 tbsp cornstarch mixed with water` → cornstarch.
- **M11e. Not in the writer.** The load's shared ending by counts is left out.
- **M11f.** With "or", earlier foods take the last word of the last one when it is soup, stock, broth, oil, sauce, juice, pepper(s), milk or cream. `2 cups pasta, chicken or beef stock` → pasta stock, chicken stock, beef stock; 2 cups.
- **M11g.** The first food is kept. Later foods are kept only when their part has no unknown word.
- **M11h.** Two or more foods with both "and" and "or" on the line: not read. `1 cup sugar and 2 tbsp butter or oil` → no amount.
- **M11i.** zest, juice, peel or rind beside one fruit printed first: `1 lemon, zest and juice` → lemon zest, lemon juice. With no such fruit: not read.
- **M11j.** Two or more foods, one starting with a unit word: not read.

### M12. Last resort

Code: `phase5/ingredient_lines_v15.py:_extract_core:654`. In this order:

- **M12a.** The line is a heading (`phase5/line_heading_v15.py:is_heading:66`, the test of part B of the load document): no amount. `1 cup` → nothing.
- **M12b.** The unit is the only word and is a known food: only the quantity is kept. `2 cloves` → 2, no unit.
- **M12c.** No food words outside brackets: M11 is tried on each bracket. `20g (knob of ginger, sliced)` → 20 g. With no known food there, no amount: `3 tablespoons (or more) ice water`.
- **M12d.** The food words hold no letter: no amount.
- **M12e. Probable misspelling** (`phase5/ingredient_lines_v15.py:_likely_typo_phrase:603`). One word of 6 or more letters that is no word of a known food, one letter away from such a word with the same first three letters, no ® or ™, and not the beginning or extension of one: no amount. `1/2 cup mayonaisse`.
- **M12f.** Otherwise the amount from `split` is kept. `2 cups zorbleflax` → 2 cups.

## N. The amount is tried once more

Code: `phase5/ingredient_lines_v15.py:amount_of:496`, `phase5/ingredient_lines_v15.py:line_amount:475`. Used by M1 and M11; N3 and N4 also by part U. Same as the load.

- **N1.** `split` found any amount, unit or measure: that is used, also when it is incomplete. `one and a half cups flour` → `one`.
- **N2.** "plus and an amount" on the line: no further try.
- **N3.** Otherwise the pattern of I is used on the text from G, without the tidying of H.
- **N4.** Nothing is given back when no quantity was found; when `&`, `/`, or a hyphen and a letter follows the quantity, or a unit followed by `/`; or when another digit or fraction stands later on the line. `1 and 1/2 cups flour` → no amount.

## O. Sums, and ranges with the unit printed twice

Code: `phase5/ingredient_lines_v15.py:amount_shape:767`, `phase5/ingredient_lines_v15.py:extract:817`. Runs last, on the cleaned text of D, and replaces the amount found before.

```mermaid
flowchart TD
    A(["Cleaned text"]) --> B{"Starts with quantity and unit?"}
    B -->|no| Z(["Earlier amount stands"])
    B -->|yes| C{"O1. More amounts joined by plus, + or and, then a word, and no other amount later?"}
    C -->|yes| D(["List of amounts; quantity and unit empty"])
    C -->|no| E{"O2. to or a dash, then an amount with the same unit, then a word?"}
    E -->|yes| F(["Quantity: first to second; one unit"])
    E -->|no| Z
```

- **O1. Sum.** Each part is stored in `amounts`; quantity and unit are emptied. A measure in brackets directly after the sum becomes the second measure. `1 cup plus 2 Tbsp. (225 g) granulated sugar` → two amounts, second measure 225 g. An amount with a unit later on the line, outside brackets, stops it.
  - **Differs from the load:** a list mark no longer stops it, because D has removed it: `▢ 1/4 cup plus 2 Tbsp. olive oil`.
- **O2. Range.** Separators: "to", `-`, `–`, `—`. "plus", `+` or "and" directly after it stops it. `1/3 cup to 1/2 cup agave` → `1/3 to 1/2` cup.
  - The unit is the same when both have the same standard. **Differs from the load:** two units without any standard must be the same word.
- **O3. Two different units are not a range.** `250 g – 1½ cups flour` → 250 g. `2 tablespoons to 1/4 cup oil` → no amount.

## P. Which reading is stored

Code: `recipes/ingredient_json_write.py:amounts_of:134`.

- **P1.** The second reading has any amount field, or a sum: all amount fields come from it. 262,677 lines in the sample.
- **P2.** Otherwise all come from the load. 44 lines, such as `3 tablespoons (or more) ice water` and `1/2 cup mayonaisse`.
- **P3.** The two are never mixed. A sum of the load is not taken over under P2.
- **P4.** No amount in either: all fields stay empty. 30,266 lines, such as `Salt and pepper to taste`.

Against the load, 206 lines gained an amount and 2,190 have another quantity or unit before part Q.

## Q. The unit against the food

Code: `recipes/ingredient_json_write.py:unit_from_capture_food:145`. The food here is the stored one, from the leftover pass.

```mermaid
flowchart TD
    A(["Amount from P, food from the leftover pass"]) --> Q1{"Q1. One food, and no no-food reason?"}
    Q1 -->|no| Z(["Unchanged"])
    Q1 -->|yes| Q2{"Is there a unit?"}
    Q2 -->|yes| Q3{"Q2. Count word, last word of the food, printed once?"}
    Q3 -->|yes| E(["Unit emptied"])
    Q3 -->|no| Z
    Q2 -->|no| Q4{"Q4. A quantity, and a count word directly behind the food?"}
    Q4 -->|yes| F(["That word becomes the unit"])
    Q4 -->|no| Z
```

- **Q1.** Lines with several foods, without a food, or with a no-food reason are not changed.
- **Q2. Unit is part of the food.** `3 bay leaves`, food "bay leaves": the unit "leaves" is emptied. 1,975 lines in the sample. The count words are those of M8.
- **Q3. Printed twice.** The unit stays: `2 cloves cloves` → 2 cloves.
- **Q4. Count word behind the food.** `2 Garlic Cloves`, food "Garlic" → unit `Cloves`. 447 lines in the sample.

## R. The quantity as a number

Code: `phase5/quantities_v15.py:parse_quantity:79`. The printed quantity stays; `quantity_min` and `quantity_max` are added. The first form that fits:

- **R1. Number word** of `NUMBER-WORDS.csv`: a, an and one are 1; two to twelve; half, half a and half an are 0.5. "a few", "few", "a couple" and "several" have no value there: both stay empty.
- **R2. Thousands.** `1,000` → 1000.
- **R3. Decimal.** `1.5` and `1,5` → 1.5.
- **R4. Fraction character.** `½` → 0.5.
- **R5. Fraction:**
  - a lost space is put back: `11/2` → 1.5. Only for a top number of 10 or more, a bottom number of 2, 3, 4 or 8, and a last digit that is not 0 and is smaller than the bottom number. From 100 on, not for 8;
  - over 12: up to 5, the 1 is read as "and a half": `2/12` → 2.5; 6 to 11: empty;
  - a top number of 100 or more that is not smaller than the bottom, and pairs that add up to 100, are empty: `225/8`, `50/50`;
  - otherwise divided: `3/2` → 1.5.
- **R6. Whole number and fraction,** with a space or dash: `1 1/2`, `1-1/2`, `1½` → 1.5. The fraction must be smaller than 1.
- **R7. Range** with `-`, `–`, `—` or "to": both sides are read with R1 to R6. `2 to 3` → 2 and 3.
- **R8. Empty** when a side cannot be read, a number is 0 or less, or the first is larger: `3 to 2`, `0`, `2-inch`, `5cm`.
- **R9.** Rounded to three decimals; whole numbers are stored without a decimal point.

One number gives the same lowest and highest. In the sample, 799 lines have a quantity and no number, such as `Few curry leaves`, `0.00 tsp tsp Salt` and `2cm piece ginger`.

## S. The other fields of the line

Code: `recipes/ingredient_json_write.py:build_line:184`.

- **S1. `raw`:** the printed line, unchanged. **`raw_clean`:** the line after D, only when it differs by more than spaces. Here the degree sign is removed too, except in "n° 171": `111° C water` → `111 C water`. 4,667 lines in the sample.
- **S2. `optional`:** the result of B1 to B5.
- **S3. `group`:** from the load.
- **S4. Empty texts** become empty values.
- **S5. `line_state` and `no_food_reason`:** from the food record, unchanged.

## T. One food, or none

Code: `recipes/ingredient_json_write.py:build_line:184`, `phase5/line_state_v15.py:writer_food_state:40`.

- **T1. One food.** `phrase`, `food`, `master_food`, the three labels and the qualifiers are copied from the food record.
- **T2. State of the food,** decided here: no master food → unknown; label starts with NOT FOOD or NON-FOOD → reject; else approved. It stays empty when the line is pending or has a no-food reason.
- **T3. A no-food reason, such as a heading.** `phrase`, `food` and `master_food` are emptied. Everything else stays: labels, qualifiers and the amount.
  - `1 batch pie dough (see recipe)` with the reason "pointer" → 1 batch stays, and its label stays.
  - In the sample, 287 of 19,036 no-food lines keep an amount.

## U. Several foods, and an amount for each

Code: `recipes/ingredient_json_write.py:build_line:184`, `recipes/ingredient_json_write.py:build_item:126`, `phase5/item_amounts_v15.py:item_amounts:55`.

- **U1.** The food keys of the line are emptied. Each food gets an entry in `foods`, with its own state (T2). `food_relation` and `structure` are copied.
- **U2. The line is cut at its foods.** This works on the printed line, without C and D. Each phrase of the leftover pass is searched after the one before it; capital and small letters are equal. When a phrase is empty or not found, no food gets an amount.
- **U3. The text before each food** loses commas, `;`, `&`, `+`, `/`, "and", "or" and "and/or" at its start.
- **U4. It is read with N3 and N4.** A food has an amount when a quantity is found. "a" or "an" without a unit does not count: `1 egg and a banana`.
- **U5. Every food has an amount:** each keeps its own, with its lowest and highest number, and quantity and unit of the line are emptied. `1 tablespoon minced fresh basil or 1 teaspoon dried basil`.
- **U6. One is missing:** no food gets an amount; the amount of P stays on the line. `2 cups chicken or vegetable stock` → 2 cups on the line.
- **U7. Second measures** in brackets are not stored for the foods. The second measure and a sum of the line are not emptied in U5: `1 cup (240 ml) milk and 2 tbsp sugar` → 240 ml stays on the line, without a quantity.

In the sample, 15,208 lines have several foods: 492 with an amount for every food, 10,545 with an amount on the line, 4,171 without any.

## V. Standard units

Code: `recipes/ingredient_json_write.py:fix_standards:165`, `phase5/helper_lists.py:unit_standard:118`. Every standard of the line, its second and third measure, its foods and its sum is set again from the printed unit:

- **V1.** Capital `T`, with or without a full stop: tbsp.
- **V2.** The word as printed, in a row of `UNITS.csv` marked `cased`: `EL` → tbsp, `P` → P.
- **V3.** The word in small letters: `cups` → cup, `leaves` → leaf, `tins` → can, `t` → tsp.
- **V4.** V2 and V3 once more without the full stop at the end.
- **V5.** Otherwise none: `cobs`, `side`, `thumb`, `glass`. 280 lines in the sample have a unit without a standard.

## W. The checks

Code: `recipes/ingredient_json_write.py:check_line:216`, `recipes/ingredient_json_write.py:check_line_v14:237`, `recipes/ingredient_json_write.py:dry_run:307`. Each failure is counted in `dry/summary.csv`; the first 20 of each kind are in `dry/problems.csv`.

- **W1. Keys.** The line, and each food, has exactly the agreed keys in the agreed order. None of the removed keys (prep, word, phrases, pile, value, decided_by, state, occurrences) is there.
- **W2. No empty text,** except in the printed line.
- **W3. State** is approved, unknown, reject or pending.
- **W4. Standard unit** equals `UNITS.csv`, for the line and its foods.
- **W5. Labels.** A food with a master food carries at least as many labels as its master row, and a third one when the row has three. Not tested for the label JUNK, coriander and fenugreek.
- **W6. Salt words.** A qualifier such as `unsalted` must be in the food or the master food.
- **W7. Optional mark** equals B, and equals the mark of the food record. Every food record has the mark yes or no.
- **W8. Food record** found for every line.
- **W9. Counts per recipe:** lines in all, approved, unknown, rejected and pending equal `leftover/recipes.tsv`.
- **W10. Any failure of W1 to W9** stops this part of the run before the write (`pipeline/records.py:one_part:131`, from the code).
- **W11. Master files.** Number of rows and content of every master file are compared with what the capture and the leftover pass had read (`recipes/ingredient_json_write.py:masters_rows_differ:263`). The number of differences is written in `dry/summary.csv`. **It does not stop the run;** see "Points to check".

## X. The write

Code: `recipes/ingredient_json_write.py:write:463`. Everything here was read in the code.

```mermaid
flowchart TD
    A(["Write starts"]) --> X1{"X1, X2. Guards passed?"}
    X1 -->|no| S["Nothing written"]
    X1 -->|yes| L["Next recipe; lines built again"]
    L --> X3{"X3. Record for every line?"}
    X3 -->|no| K["Recipe skipped"]
    X3 -->|yes| X4{"X4. Equal to the check run?"}
    X4 -->|no| K
    X4 -->|yes| W["X5. Old lines kept, new lines and counts written"]
    K --> X6{"X6. Written and skipped add up to all recipes?"}
    W --> X6
    X6 -->|no| R["Everything taken back"]
    X6 -->|yes| Z(["Saved"])
```

- **X1. Live database.** `state/phase5.db` is refused without `--real`, or while one of three background jobs is loaded (`recipes/ingredient_json_write.py:guard:443`). In a normal run the target is `load/recipes.db`.
- **X2. Refused** without a backup, with a backup that has another number of recipes, or without the hashes of the check run.
- **X3. A line without a food record:** the recipe is skipped.
- **X4. Lines that differ from the check run** (compared by sha256): the recipe is skipped.
- **X5. Written per recipe:** the lines, the number of lines in all, approved, unknown, rejected, pending and heading, and the time. The old lines go to table `stage7_before_image`.
- **X6. One transaction.** When written and skipped recipes do not add up to `recipes.tsv`, or an error occurs, everything is taken back.
- **X7.** Skipped recipes are listed in `write/write-skipped.csv`.
- **X8. Undo.** `--rollback` puts the old lines back, except for recipes changed since (`recipes/ingredient_json_write.py:rollback:527`).

## Y. Headings and the hold at the push

Code: `phase5/line_state_v15.py:heading_lines:21`, `phase5/line_state_v15.py:heading_overload:25`.

- **Y1.** Lines with the no-food reason "heading" are counted.
- **Y2.** More than 30% headings: the recipe is written and later held at the push. 3 of 10 is not held; 4 of 10 is.

## Points to check

**Amounts still missing.** In the sample, 3,747 food lines have a digit or fraction on the line and no stored amount. Not every one is an error: a number may belong to the food. Examples from the file:

- `1 and 1/2 cups all-purpose flour`, `salt 1 & 1/2 tsp` (L1, N4), already in #639;
- `egg 1`, `onion 0.5`, `bell pepper 1` (F3: a number at the end without a unit);
- `Cream (30%) 300g | 1 ½ cups` (I8).

**Standard unit with a full stop.** 26 lines in the sample store `tsp.`, `tbsp.` or `oz.` as standard unit, beside `tsp`, `tbsp` and `oz` elsewhere. Example: `1 to 2 Tbsp honey or ¼ tsp. stevia`. Two causes come together: N3 and U4 keep the full stop on the unit, and `UNITS.csv` has rows such as `tsp.` with the standard `tsp.` (V3 finds them before V4).

**Second measure left on the line.** In 7 lines of the sample every food has its own amount, and the second measure of the first food stays on the line without a quantity (U7). Example: `50 g (2 oz) butter and 1 tablespoon oil`.

**No-food lines keep labels and amounts** (T3). Rule 8 of `docs/flow-map/07-line-writer.md` says such a line keeps only its printed text.

**A changed master file does not stop the run** (W11). Rule 10 of `docs/flow-map/07-line-writer.md` says one failure stops the run. In a test with one changed file, `dry/summary.csv` had the row `master files changed since capture or leftover = 1` and no row that starts with `FAILED`. `pipeline/records.py:one_part:131` stops only on `FAILED` rows.

**Skipped recipes do not stop the run** (X3, X4; from the code). `pipeline/records.py:one_part:131` does not read `write/write-skipped.csv`. A skipped recipe keeps the lines of the load. The raw flag leaves it out, because it reads only recipes with a line count; the merge copies it to `state/phase5.db`. `write/write-skipped.csv` shows whether a run had any.

**`P` as a unit** has the standard `P` here and `package` in the load; small-letter `p` has `package` in `UNITS.csv` and is not read as a unit.
