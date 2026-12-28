# 04 Load, in detail: every rule applied to a printed line

This file lists each decision and each text change of the load step, one rule at a time, in the order the code runs. The overview is `docs/flow-map/04-load.md`.

**How the examples were made.** `venv/bin/python tools/flow_map_load_detail.py` runs each example line through the functions of the load step and writes two files. The lines were written to test one rule each; they are not taken from recipes.

- `docs/flow-map/load-detail-cases.csv`: every line example, with the text after each stage and the stored amounts. The column `rule` holds the numbers used here.
- `docs/flow-map/load-detail-checks.csv`: the heading test, times, servings, address key and language.
- An example marked "from the code" was read in the code or its comments and not run.

**What reaches the stored record.** The load stores the printed line unchanged (`raw`), the group heading, the amount fields and the optional mark. The food it finds is dropped. Food rules are still listed, because they decide which amount is kept. Each part says what its rules can change in the record.

**Two readings.** The line writer (`docs/flow-map/07-line-writer.md`) reads the amount again later. "Stored" below means stored by the load.

## The whole flow

```mermaid
flowchart TD
    A(["Address"]) --> PA{"A. Load this page?"}
    PA -->|no| SK["Skipped, with a reason"]
    PA -->|yes| L["Next printed line"]
    L --> B{"B. Heading?"}
    B -->|yes| B1["Noted as heading; not used for the language"]
    B -->|no| B2["Used for the language"]
    B1 --> C["C. Site rule"]
    B2 --> C
    C --> D["D. List marks and shop text removed"]
    D --> E["E. Amount after the food moved to the front"]
    E --> F["F. The part of the line to read is chosen"]
    F --> G["G. Characters tidied"]
    G --> H["H. Pattern takes quantity, unit, brackets"]
    H --> I["I. Quantity and unit repaired; standard unit added"]
    I --> J["J. Food words trimmed"]
    J --> K["K. Cut at and / or"]
    K --> R["L. Readers tried in turn"]
    R --> M["M. Amount tried once more"]
    C -->|"text after the site rule"| N["N. Sum or range with two units"]
    M --> N
    N --> O["O. Optional mark"]
    O --> P["P. Line stored"]
    P --> Q1{"More lines?"}
    Q1 -->|yes| L
    Q1 -->|no| Q["Q. Language"]
    Q --> RR["R. Other fields"]
    RR --> S["S. Two corrections after the load"]
```

G to K are one function, `split`. It is called several times for one line, by the choice of text (F), by several readers (L) and by the amount fallback (M), each time on the text that caller holds.

## A. Is the page loaded?

Code: `recipes/loader.py:read_pages:221`. The first rule that applies ends the page. A skipped page gets a row in `load_skip`.

```mermaid
flowchart TD
    A(["Row of pushable-pages.csv"]) --> A2{"A2. Site or address rejected?"}
    A2 -->|yes| X["Skipped"]
    A2 -->|no| A3{"A3. pushable = 1?"}
    A3 -->|no| X
    A3 -->|yes| A4{"A4. Last check: fetched, or no check?"}
    A4 -->|no| X
    A4 -->|yes| A5{"A5. Leads to another address?"}
    A5 -->|yes| X
    A5 -->|no| A6{"A6. Outcome of the spelling comparison is import?"}
    A6 -->|no| X
    A6 -->|yes| A7{"A7. Kept address already loaded?"}
    A7 -->|yes| X
    A7 -->|no| A8{"A8. Template result there?"}
    A8 -->|no| X
    A8 -->|yes| Y(["Loaded"])
```

- **A1. Which rows are looked at.** Only rows of `pushable-pages.csv` whose address equals an asked address exactly. A difference of one character, such as a space at the end, leaves the address out (see S1).
- **A2. Rejected.** Skipped when the site is in `input/rejected-domains.csv`, or the address is in `input/not-recipe-urls.csv`. For the address test, letters are made small, and `http(s)://`, `www.`, everything after `?` or `#`, and the last `/` are removed. Reason: `not a recipe`.
- **A3. Not pushable.** Skipped when `pushable` is not `1`. The stored detail is the row's `fail_reason`.
- **A4. Last address check.** When the address is in `state/legacy-verify.db` and its status is not `fetched`, it is skipped. An address that is not in that file passes.
- **A5. Redirect.** Skipped when the redirect target differs from the address after `http(s)://`, `www.` and the last `/` are removed. Capital letters count as a difference here. Example: `https://www.example.com/a/` and `http://example.com/a` are equal; `http://example.com/A` is not.
- **A6. Spelling comparison.** The address is looked up in `reports/phase5/url-variants-18OCT2026.csv`. Skipped when the outcome is not `import`. An address that is not in the file passes and keeps its own spelling.
- **A7. Second spelling.** Skipped when the kept spelling was already met in this run. The first one met wins.
- **A8. No template result.** Skipped when `state/cc-templates.db`, table `page`, has no row for this run and address. The address already counts as met for A7.

## B. Is the line a heading?

Code: `phase5/line_heading.py:is_heading:65`.

**Effect.** A heading is listed in `recipe_processing` with its position and is not used for the language. It stays among the lines and still goes through C to P. The test runs on the printed line, before any cleaning, except that spaces at both ends, U+200B and U+FEFF are removed and a non-breaking space becomes a space.

The tests run in this order; the first yes decides. Capital and small letters are equal.

- **B1. Empty line.** Heading.
- **B2. Site warning.** Starts with `*` and "when eating"; or contains "pregnant women" and later "egg" or "eggs"; "british lion stamp"; "laid in britain"; "when eating raw". Example: `Pregnant women should avoid raw eggs`.
- **B3. "delisted" anywhere.** Example: `Cake Mix - delisted`.
- **B4. Where to buy, or see notes.** Starts with `*` and "available at"; starts with "topping(s)" or "additional add-ins/toppings" and later has "see note(s)"; or starts with "additional add-ins/toppings". Example: `*Available at Whole Foods`.
- **B5. Yield in brackets.** The whole line is one bracket containing "makes", "serves", "yield" or "about". Example: `(makes 12)`.
- **B6. Page text.** The line is one of these:
  - "you'll need", "ingredient(s)", "to taste", "garnish" with or without a bracket, "coating", "accompaniment(s)", "for 4 people" or "for 4 persons";
  - "topping(s) of (your) choice", "garnish(es) of (your) choice";
  - "4 servings"; "(optional)"; "to serve", with or without "(optional)";
  - a line starting with "sweetener" and ending in a colon;
  - "for the … (… makes or serves …):";
  - a line starting with "for canned", with or without `*`.
- **B7. Separator.** Only spaces and the characters `= _ - — – : · •`. Example: `----`.
- **B8. Amount alone.** One of these:
  - one number, fraction, "one", "two" or "a", with or without tsp, tbsp, teaspoon(s), tablespoon(s), cup(s), g, kg, ml, l or oz. Examples: `1 cup`, `2`;
  - a number followed by a point or comma, with or without a dash;
  - "N grams (… metric …)"; "cup".
- **B9. Preparation alone.** With or without "finely", "thinly", "roughly" or "freshly" before it, one of: chopped, sliced, grated, diced, minced, crushed, peeled, halved, drained, thawed, pieces, slices; with or without "(optional)". Example: `Finely chopped (optional)`.
- **B10. Starts with "serve(s)" and a number.** Example: `Serves 4`.
- **B11. "optional" or "optional topping(s)" alone.**
- **B12. Nutrition.** Starts with protein, calorie(s), fat, carb(s), kcal or sodium and a colon. Example: `Protein: 20g`.
- **B13. Fixed list.** The whole line is one of: "room temperature"; "1 large"; "1 small"; "N ml (metric)"; "N milliliter(s) (metric)"; "stew sauce" or "sauce stew", with or without `/`; "Ng tin"; "Ng each"; "1 topping"; "topping(s) (…)"; "garnish to decorate"; "additional ingredients"; "for a N… word, use"; "1 pinch"; "quartered". Example: `400g tin`.
- **B14. Section title.** All three must hold: no digit and none of `½⅓⅔¼¾⅛`; at most 7 words; and the whole line is one of:
  - ingredient(s), method, directions, instructions, equipment, to serve, garnish(es), topping(s), filling, sauce, dressing, marinade, glaze, frosting, icing, crust, dough, batter;
  - "for" or "for the" with up to 40 characters. Example: `For the Marinade`;
  - any text of up to 41 letters, spaces, `'`, `&`, brackets or hyphens that ends in a colon. Example: `Olive oil:` is a heading.
- **B15. Anything else is an ingredient line.** Examples: `Salt`; `For the sauce: 2 eggs`.

## C. Site rule

Code: `phase5/line_rules_v2.py:apply:82`. The site name must match exactly. The printed line is not changed; the rest of the flow reads the changed copy. The rule used is noted in `recipe_processing`.

- **C1. Every other site.** No change.
- **C2. recipecialist.com: label removed.** A capital letter, up to 41 more letters, digits, spaces, `'`, `&` or hyphens, a colon and a space at the start are removed, once.
  - `Self Raising Flour: 275g self-raising flour` → `275g self-raising flour` → 275 g.
- **C3. vivachefs.com: count moved.** "food, number, count" becomes "number food". The number may be a decimal or one of `½¼¾⅓⅔`.
  - `Onion 1 Count` → `1 Onion` → quantity 1.

A third rule, for performancefoodservice.com, is in the file and switched off.

## D. List marks, web codes and shop text

Code: `phase5/ingredient_lines_v2.py:_furniture:611`; D6 is in `phase5/ingredient_lines_v2.py:_extract_core:627`.

- **D1. Web codes decoded.** `mac &amp; cheese` → `mac & cheese`.
- **D2. Start of the line.** Any run of `-`, `•`, `*`, `▢`, "null " or "none " is removed. `- 2 cups flour` and `null 2 cups flour` → `2 cups flour`.
- **D3. Symbols become a space, anywhere:** `☆ ★ ◎ ● ◆ ◇ ○ 〇 • ▢ ♦ ※ ✓ ✔ ➤ ►`.
- **D4. Shop text becomes a space.**
  - "Add To Cart", "Added To Cart", "Add To Bag", "Added To Bag", "View Bag", "Continue Shopping", "Cart Error";
  - "Update the quantity" and "Some items became unavailable", each with everything after it;
  - prices after `∙ $`, with the pack or weight before them ("Single (…) ∙ $5", "12 oz ∙ $5").
  - `2 cups flour Add To Cart` → `2 cups flour`.
- **D5. Spaces.** Several become one; both ends are trimmed.
- **D6. Half and half.** After part E, "half and half", "half & half", "half n half" and "half n' half" become `half-and-half`, so the line is not cut at "and" later.

## E. An amount after the food goes to the front

Code: `phase5/lines.py:reorder:127`. D2 runs once more first.

```mermaid
flowchart TD
    A(["Line"]) --> E1["E1. Commas around the unit removed"]
    E1 --> E2{"E2. Words, then a colon or spaced dash, then an amount?"}
    E2 -->|yes| E4["E4. Rebuilt: amount, words, rest after a comma"]
    E2 -->|no| E3{"E3. Words without a digit, then amount and unit at the very end?"}
    E3 -->|yes| E4
    E3 -->|no| Z(["Unchanged"])
```

- **E1. Commas around the unit.** Quantity, comma, unit, comma at the start lose the commas. `1, tbsp, Parsley` → `1 tbsp Parsley`.
- **E2. Colon or dash before the amount.** The words before must not start with a digit and must hold no colon, hyphen or dash. A dash needs a space on both sides. Number words must be in small letters.
  - `brown sugar: 1/4 cup` → `1/4 cup brown sugar`. `pepper - a pinch` → `a pinch pepper`.
  - A label is treated as a food: `Garnish: 2 lemon wedges` → `2 lemon wedges Garnish`.
- **E3. Amount at the end.** The words hold no digit and none of `½⅓⅔¼¾⅛`; the line ends with a quantity and a unit. `Butter 2 tbsp` → `2 tbsp Butter`.
- **E4. Rebuilding.** The amount is cut at its first comma; what follows goes to the end. `ham: 1/4 pound, shaved` → `1/4 pound ham, shaved`.

## F. Which part of the line is read

Code: `phase5/ingredient_lines_v2.py:gate:69`. Result: the text to read and the text set aside, or "not read". The first rule that applies decides, except F6, which continues with the shortened text.

"Plus and an amount" means `plus` or `+` followed by a digit, one of `½⅓⅔¼¾⅛`, "one", "two", "three" or "a ".

```mermaid
flowchart TD
    A(["Line after D and E"]) --> F1{"F1. Two amounts joined by plus, then the food?"}
    F1 -->|yes| F1a["Only the food is read"]
    F1 -->|no| F2{"F2. Plus after the food?"}
    F2 -->|"plus extra, more, a little"| F2a["Text before plus is read"]
    F2 -->|"plus an amount"| F3{"F3. A second food after it?"}
    F3 -->|yes| F3a["plus becomes and; F starts again"]
    F3 -->|no| F3b["Text before plus is read; second amount marked"]
    F2 -->|no| F4{"F4. each: ?"}
    F4 -->|yes| F4a["Commas after each: become and; F starts again"]
    F4 -->|no| F5{"F5. Plus and an amount still there?"}
    F5 -->|yes| F5a["Every plus becomes and; F starts again"]
    F5 -->|no| F6["F6. Label removed"]
    F6 --> F6q{"No amount, and a list?"}
    F6q -->|yes| N["Not read"]
    F6q -->|no| F7{"F7. Zest or juice of …?"}
    F7 -->|yes| F7a["The fruit is read; F starts again on it"]
    F7 -->|no| F8{"F8. Ends in a colon, no amount?"}
    F8 -->|yes| N
    F8 -->|no| F9{"F9. such as, e.g., like?"}
    F9 -->|yes| F9a["Text before it is read"]
    F9 -->|no| F10["F10. Whole line is read"]
```

- **F1. Sum before the food.** Quantity, unit, plus, quantity, unit, then text starting with a letter; a bracket between them is skipped. The food alone is read, and the sum is set aside. Not used when the food part holds another "plus and an amount". The sum itself is read in N1.
  - `1/4 cup plus 2 Tbsp. olive oil` → reads `olive oil`.
- **F2. Plus after the food.** Applies when the line has "plus and an amount", or "plus" with extra, more, a little, a bit, some or additional, and a letter stands before the plus. The text before the first plus goes through F on its own; the rest is set aside.
  - `6 tablespoons olive oil, plus a little for coating` → 6 tablespoons.
  - Not used when there is no "plus and an amount" and the line ends with an amount and a unit.
- **F3. A second amount after the plus.** The text after plus starts with a digit, a fraction, "one", "two", "three" or "half". It is cut with G to K.
  - Food words are left, and they do not start with "for" or "to": the first plus becomes "and", and F starts again. `2 eggs plus 1 egg yolk` → `2 eggs and 1 egg yolk`; stored quantity 2.
  - Otherwise the second amount is marked, and P1 empties the amount. `1 cup sugar plus 2 tablespoons` → nothing stored.
- **F4. "each:".** Commas after `each:` become "and", the words "each:" are removed, and F starts again. With nothing after it, the line is not read.
  - `1 teaspoon each: salt, paprika, cumin` → `1 teaspoon salt and paprika and cumin` → 1 teaspoon.
- **F5. Any plus and amount left.** Every plus becomes "and", and F starts again.
- **F6. Label at the start.** "optional …", "garnish(es)", "topping(s)", "to serve" or "for serving" with a colon is removed.
  - The rest has no amount at its start, and has two commas, or a comma and later "and" or "or": not read. `To serve: spinach leaves, burger buns, red onion and tomatoes`.
  - `Optional: fresh basil` → `fresh basil`.
  - A label directly before an amount never arrives here; E2 has moved it.
- **F7. Zest, juice, rind or peel.** "The" at the start is ignored. "(finely) grated" may stand before the part, and two parts may be joined by "and" or `&`. The part is set aside, and F starts again on the rest:
  - an amount follows: `Zest of 1 lemon` and `The juice of 1 lemon` → `1 lemon` → quantity 1;
  - only one or two words follow "of" or "from": `juice of lemon` → `lemon`.
- **F8. Colon at the end.** Not read, unless the line starts with an amount. `Topping:`.
- **F9. Examples.** The text before "such as", "e.g.", "eg", "for example", "for instance" or "like" is read; the rest is set aside.
  - `1 cup cheese, such as cheddar` → `1 cup cheese`.
- **F10. Otherwise** the whole line is read.

## G. Characters tidied before the cut

Code: `phase5/lines.py:clean:108`; G10 and G11 in `phase5/lines.py:split:181`.

- **G1.** Web codes decoded; the fraction slash `⁄` becomes `/`; the non-breaking hyphen becomes `-`.
- **G2.** Invisible characters removed: U+200B to U+200F, U+2060 to U+2064, U+FEFF, U+00AD. U+0002 is not on this list (see H8).
- **G3.** Spaces around `/` between two digits removed: `1 ⁄ 4 cup sugar` → 1/4 cup.
- **G4.** `(s)` and `(es)` after a letter lose the brackets: `2 egg(s)` → `2 eggs`.
- **G5.** Whole number, hyphen, fraction: the hyphen becomes a space. `1-1/2 cups` → `1 1/2 cups`.
- **G6.** Two amounts with `/` between them at the start: the second goes into brackets. `30g/1oz butter` → `30g (1oz) butter` → 30 g, second measure 1 oz. `1 cup / 240 ml milk` works the same way.
- **G7.** "each" at the end of a bracket that holds a digit is removed. `2 cans (14 1/2 ounces each) black beans` → second measure 14 1/2 ounces.
- **G8.** A bracket that holds a Greek, Cyrillic, Hebrew, Arabic, Indic, Thai, Japanese, Chinese or Korean letter becomes a space, with everything in it.
- **G9.** The symbols of D3 become a space, several spaces become one, both ends are trimmed.
- **G10.** Part E runs once more on the tidied text.
- **G11.** Ranges with extra hyphens: `3-to-4` and `4- to 5` become `3 to 4` and `4 to 5`.

## H. The pattern for quantity, unit and brackets

Code: `phase5/lines.py:split:181`, pattern `LINE`. It is read from the first character of the text. Every element may be missing.

```mermaid
flowchart LR
    H1["H1, H2. Quantity or range"] --> H3["H3. Size word"]
    H3 --> H4["H4. Bracket with a measure"]
    H4 --> H5["H5. Unit"]
    H5 --> H6["H6. Bracket with one or two measures"]
    H6 --> H7["H7. Rest: the food words"]
```

- **H1. Quantity.** The first form that fits:
  - whole number and fraction, `1 1/2`; fraction, `1/2`;
  - number, with a point or comma and digits, with or without a fraction character: `2`, `1.5`, `1,5`, `1,000`, `1½`;
  - one of `½⅓⅔¼¾⅛⅜⅝⅞`. `⅙` is not on the list: `⅙ cup sugar` → nothing stored;
  - a word followed by a space: a few, a couple of, a couple, few, several, a, an, one to twelve, half a, half.
  - The quantity is kept as printed.
- **H2. Range.** A second quantity after `-`, `–` or "to" belongs to the quantity: `2–3`, `2 to 3`. The long dash `—` is not a range sign: `2—3 carrots` → 2.
- **H3. Size word before a unit.** small, medium, large, big, heaping, heaped, level, fat, plump, scant, rounded or generous is set aside, only when a unit or a bracket follows. `1 heaping cup flour` → 1 cup. In `2 large eggs` no unit follows; J9 removes "large".
- **H4. Measure in brackets before the unit.** `1 (14.5 oz) can diced tomatoes` → 1 can, second measure 14.5 oz.
- **H5. Unit.** A word of the list below, followed by a space, the end, `(` or a comma; a full stop after it is dropped. A unit needs no quantity: `pinch of salt` → unit pinch.
- **H6. Measure in brackets after the unit.** One measure, or two separated by `;`, `,` or `/`, with or without "or". "about", "approx.", "approximately", "around", "roughly" and `~` are skipped, only here.
  - `1 can (14.5 oz; 411 g) diced tomatoes` → 1 can, 14.5 oz, 411 g.
- **H7. Rest.** Everything after that.
- **H8. Text before the amount.** The pattern does not search further on. Any word or unknown character at the start hides the amount.
  - `About 2 cups flour` → nothing stored.
  - `[U+0002][U+0002] 1 small onion, minced` → nothing stored.

**The unit words** (capital and small letters are equal, except where noted):

- Spoons and cups: teaspoon(s), tsp(s), t, tablespoon(s), tbsp(s), tbs, tbls, tblsp, tbl, tb, cup(s), c.
- Weight: ounce(s), oz, ozs, pound(s), lb(s), gram(s), g, gr, kilogram(s), kg.
- Volume: milliliter(s), millilitre(s), ml, "ml di", liter(s), litre(s), l, "l di", ltr(s), pint(s), quart(s), qt, qts, gallon(s), fl oz, floz, fluid ounce(s).
- Containers: can(s), tin(s), jar(s), package(s), pkg(s), packet(s), pack(s), pkt(s), sachet(s), punnet(s), bottle(s), box(es), bag(s), tube(s), container(s), envelope(s), carton(s).
- Pieces: clove(s), stick(s), slice(s), sprig(s), bunch(es), head(s), piece(s), pc(s), fillet(s), stalk(s), leaf, leaves, knob(s), sheet(s), cube(s), loaf, loaves, ear(s), rack(s), disk(s), disc(s), link(s), rib(s), bulb(s), strip(s), rasher(s), strand(s), pat(s), block(s).
- Small amounts: pinch(es), dash(es), handful(s), drop(s), drizzle(s), splash(es), glug(s), dollop(s), squeeze(s), twist(s).
- Length: inch(es), cm.
- Other languages: päckchen, packchen, tl; EL or El and P with these capitals only; cucharadita(s), cucharada(s), taza(s), rebanada(s); cucchiaio, cucchiai, cucchiaii, cucchiaino, cucchiaini; pouchette(s), botte(s).

## I. Repairs of quantity and unit

Code: `phase5/lines.py:split:181`; I7 is `phase5/units.py:std_unit:155`.

- **I1. Marks before the food removed:** `A)`, `A.`, `A -`, `*` and a full stop, at the start of the rest. `A) Sugar` → `Sugar`.
- **I2. Container with its size.** Only when H5 found no unit. A size (ounce, oz, gram, g, ml, pound, lb, liter, l) directly before can, jar, package, bottle, tin, box, bag, carton, container, tub, pouch, block or log: the container is the unit, the size the second measure.
  - `12-ounce can coconut milk` → unit can, second measure 12 ounce, no quantity.
  - `2 14-ounce cans chickpeas` → 2 cans, 14 ounce. `2 x 400g tins tomatoes` → 2 tins, 400 g.
- **I3. Weight of the item.** Only when I2 did not apply. A weight in pounds or ounces, joined with a hyphen, is set aside and not stored as the amount.
  - `16-pound duck` → nothing stored. `1 4- to 5-pound chicken` → quantity 1.
- **I4. Number before a hyphen.** A number followed by a hyphen is first given back to the food words, so that I2 and I3 can read it. When neither applies, it becomes the quantity again.
- **I5. Size and piece.** "N-inch", "N in." or "N cm" before piece, knob, chunk or length: the size is the quantity. `A 2-inch piece of ginger` → quantity `2-inch`, unit piece.
- **I6. Inch or cm read as the unit, then a piece word.** Both are joined: `1 inch piece of ginger` → quantity `1 inch`, unit piece; `5cm piece pandan` → `5cm`, piece.
- **I7. Standard unit.** The printed unit is kept, and a standard form is stored beside it:
  - capital `T` is tbsp, small `t` is tsp: `2 T butter`, `2 t salt`;
  - otherwise letters are made small, the full stop is dropped, and the word is looked up in the unit table (`cups` → cup, `C` → cup, `tins` → can, `pkg` and `packet` → package);
  - a word not in the table loses a final "s" when it has more than 3 letters: `cloves` → clove, but `leaves` → `leave`.

## J. The food words are trimmed

Code: `phase5/lines.py:split:181`. **Only J7 changes the stored amount.** The other rules decide whether a reader in L recognises the food. What is removed is set aside, and the load does not store it.

- **J1. Bracket inside the food.** `heavy (whipping) cream` → `heavy cream`.
- **J2. First comma or bracket.** Everything from it on is set aside. `garlic, minced` → `garlic`.
- **J3. Use at the end, repeatedly.** to taste, or to taste, as needed, as required, for garnish(ing), for serving, to serve, optional, for frying, for dusting, for greasing, for topping, of (your) choice, (at) room temperature. `salt to taste` → `salt`.
- **J4. "cut", "torn", "broken", "chopped" or "sliced" with "into" or "in",** and all after it. `butter cut into small pieces` → `butter`.
- **J5. "with" and juice(s), tops, seeds, skin(s), liquid, stem(s), leaves or bone(s)** at the end. `tomatoes with juice` → `tomatoes`.
- **J6. "for" or "to" and one or two words at the end.** `oil to deep fry` → `oil`.
- **J7. Portion word at the start.** side, sheet, shot, dusting, sprinkle, cob, wedge, fillet, knob, stick, pinch, dash, slice, thumb, scoop, grating, glass, wheel, tub, grind, round or head, with or without a size word before it and "of" after it.
  - With a quantity and no unit, it becomes the unit: `8 cobs of corn` → 8 cobs; `1 side of salmon` → 1 side.
  - Otherwise it is set aside: `dusting of cocoa powder` → no amount.
  - The code always cuts the last three characters, meant for " of". Without "of" the word itself is cut: `1 scoop ice cream` → unit `sc`; `2 wedges lemon` → unit `wed`.
- **J8. Preparation at the end, repeatedly.** peeled, chopped, diced, minced, sliced, grated, roughly, finely, thinly, coarsely, crushed, drained, rinsed, softened, melted, beaten, divided, halved, quartered, cubed, shredded, torn, trimmed, juiced, zested, seeded, pitted, bone-in, skin-on, boneless, skinless. `onion peeled roughly chopped` → `onion`.
- **J9. Words at the start, repeatedly.** `freshly grated parmesan` → `parmesan`. The list:
  - to taste, as needed, as required, as per (your) taste, of, about, approximately, each, some, additional;
  - small, medium, large, with or without "-sized", tiny, whole, little (not before "gem"), a little, a bit of, lots of, plenty of, (your) choice of, generous, heaping, level, packed;
  - freshly, finely, roughly, thinly, coarsely, thickly, lightly, diagonally, very;
  - chopped, minced, diced, sliced, grated, peeled, softened, melted, cubed, halved, quartered, julienned, drained, beaten, rinsed, squeezed;
  - cold, warm, chilled, refrigerated, hot (only before "cooked");
  - extra, but not before virgin, large, sharp, fine, firm, lean, strong, thick, dry, light or mature.
- **J10. Last tidying.** "a", "an" or "the" at the start, and `. * ! ? † ‡` at both ends, are removed. `1/4 of an onion` → 1/4, `onion`. This runs after part K.

## K. Cut at "and" or "or"

Code: `phase5/lines.py:split:181`. Connecting words: and, or, `&`, `+`, plus, each with a space on both sides.

- **K1. No cut possible.** With a `/` in the food words, or two or more connecting words, `split` gives nothing at all, and the quantity and unit it had found are lost here. L11 and M may still find them.
  - `1 cup red/green pepper` → 1 cup, recovered by M. `1 and 1/2 cups flour` → not recovered (M4).
- **K2. One connecting word.** Two parts; J9 and J10 run on each. The relation is "or" for or, "and" for all others.
- **K3. "ground" at the start of a part.** It is removed when pepper, black pepper or white pepper follows; before other foods it stays.
- **K4. No connecting word.** One food phrase.

## L. The readers, tried in turn

Code: `phase5/ingredient_lines_v2.py:_extract_core:627`. The first reader that gives a result ends the search. **What this decides for the record is where the amount comes from.**

```mermaid
flowchart TD
    A(["Text to read, from F"]) --> L1{"L1. Brand or name with capitals?"}
    L1 -->|yes| AM["Amount: split, else M"]
    L1 -->|no| L2{"L2. List of three or more foods?"}
    L2 -->|yes| CH
    L2 -->|no| L3{"L3. Comma list with a shared ending?"}
    L3 -->|yes| L10
    L3 -->|no| L4{"L4. One or two known foods?"}
    L4 -->|"one"| CH
    L4 -->|"two"| L5{"L5, L6. Pair safe to read?"}
    L4 -->|no| L10
    L5 -->|yes| CH["L7, L8. Purpose off; count word becomes unit"]
    L5 -->|no| L10
    CH --> L9{"L9. Food refused?"}
    L9 -->|no| SP["Amount: split only"]
    L9 -->|"yes; L10 is left out"| L11
    L10{"L10. One approved phrase covers the words?"}
    L10 -->|yes| SP
    L10 -->|no| L11{"L11. Any approved food on the line?"}
    L11 -->|yes| AM
    L11 -->|no| L12["L12. Last resort: six tests"]
```

**The food lists.** "Known" means approved in `state/recipes.db`, tables `ingredients` or `recipe_ingredients`, or marked as a food in `state/phase4.db`, table `phrase_memory`. "App food" means approved in table `ingredients`. "Written alone" is the count in `state/phase5.db`, table `food_count`. A food is looked up as written, then with its last word in the singular (`phase5/lines.py:known_as:283`, `phase5/foodname.py:base:40`).

### L1. Brand or name with capitals

Code: `phase5/rule_score.py:brand_whole_food:70`. Tested on the printed line after the site rule, then on the text from F.

- **L1a.** Food words come from `split`. When it gives none, the amounts at the start are removed and the rest is used. Fewer than two words: no.
- **L1b.** ® or ™ on the line: yes.
- **L1c.** Two or more words with a capital, not counting a, an, the, of, and, or, with, for, to, in, on, optional, by: yes.
- **L1d.** Exactly one such word, of 5 or more characters, and at most 4 words in all: yes. So `Olive oil` is taken as a name; `olive oil` is not.
- **L1e.** Any capital, and one of these words: mix, sauce, seasoning, blend, rub, paste, puree, marinade, dressing, stock, broth, dinner, sachet, envelope, box, grill, protein, edition, barista: yes.
- **L1f. Brand taken off** (`phase5/lines.py:lookup_clean:417`). Up to six times, one of these is removed from the front: the words up to ® or ™ (at most five), a name of `input/food-lists/brands.txt`, a word or phrase of `input/food-lists/ignore-words.txt` ("soft" stays before "shelled"). It stops as soon as the rest is known. `2 tbsp Roland® Olive Oil` → `Olive Oil`, 2 tbsp.
- **L1g. Rest not known.** The brand alone is removed (`phase5/lines.py:strip_brand:401`), and the shortened line goes through D to N again, without L1. That result is used when it has a food.
- **L1h. Otherwise** the whole name is the food.

### L2. List of three or more foods

Code: `phase5/ingredient_lines_v2.py:many_foods:208`. All must hold, else no:

- `split` gives one food phrase, and from there the line is a list with commas and a last "or" or "and", without brackets;
- three or more items; none is on the not-a-food list, holds a digit, or holds a sign other than letters, `-`, `'`, `&`, `%`, `™`, `®`, `.`;
- each item is known, and is an app food or written alone 5 or more times;
- no item makes a food with the last word of another item. "chicken" with "stock" does, so "chicken or beef stock" is not read here;
- with "and", there is no unit, or "each" follows. In "1 clove garlic, chilli and herbs" the amount belongs to the first food only.

`6 cups chicken stock, vegetable stock, or water` → 6 cups.

### L3. Comma list with a shared ending

Code: `phase5/ingredient_lines_v2.py:_b7_reading:516`. When a one-word item, a comma, one or two words, and "or" or "and" are followed by a known food, L4 is left out. `2 orange, red, or yellow bell peppers` goes on to L11 → 2.

### L4. One or two known foods

Code: `phase5/lines.py:parse:438`.

- **L4a.** `split` gave nothing: no.
- **L4b.** "optional" is taken out of the text set aside, and the line is marked (`phase5/lines.py:take_optional:349`).
- **L4c.** The food words must stand on the line exactly as found, with or without its brackets: else no.
- **L4d.** "whole" or "refrigerated", removed by J9, goes back when the joined phrase is approved. `1 cup whole milk` → `whole milk` (`phase5/lines.py:restore_lead:319`).
- **L4e. Two foods.** The first takes the longest ending of the second that gives an app food (`phase5/lines.py:shared_ending:333`). Then both must be known, directly or after L1f: else no.
- **L4f. One food.** It must be known, directly or after L1f: else no.

### L5. Is a pair safe to read?

Code: `phase5/ingredient_lines_v2.py:two_foods:161`. Only for two foods from L4. A is the first, B the second; "A C" is A with an ending of B.

```mermaid
flowchart TD
    A(["A and B"]) --> a{"B starts with A, or equals A?"}
    a -->|"starts with"| W["A and B as written"]
    a -->|equal| N["Not read"]
    a -->|no| b{"A has a hyphen, is approved, B has 2+ words?"}
    b -->|yes| W
    b -->|no| c{"B has 2+ words?"}
    c -->|yes| d{"A C is a food?"}
    d -->|"yes, or"| S["A C and B"]
    d -->|"yes, and"| e{"A C rare, A an app food, A C no app food?"}
    e -->|yes| W
    e -->|no| N
    d -->|no| f{"A C plausible, or B starts with an app food and A is one word?"}
    f -->|yes| N
    f -->|no| W
    c -->|no| g{"B an app food?"}
    g -->|yes| W
    g -->|no| h{"First words of A with B are a food?"}
    h -->|yes| T["A, and first words of A with B"]
    h -->|no| i{"B written alone 5+ times?"}
    i -->|yes| W
    i -->|no| N
```

- **"A C is a food":** it is an app food; or it is written alone 5 or more times and at least 2% as often as B, and A is not itself a phrase of two or more words that is an app food or written alone 50 or more times. Endings are tried from long to short.
- **"Rare":** A C is written alone less than 1% as often as A.
- **"Plausible":** A C is approved or written alone 5 or more times. It stops the reading only when A is not an app food or the line has "or".
- **After this,** both foods must be known. The pair is also refused when B ends in a count word (list in L8) and A with that word is an approved phrase (`phase5/ingredient_lines_v2.py:count_ending:331`).
- `2 cups chicken or vegetable stock` → chicken stock, vegetable stock; 2 cups.
- `1 cup butter or olive oil` is refused here and read by L11 → 1 cup.

### L6. Second chance for a refused pair

Code: `phase5/ingredient_lines_v2.py:or_alternatives:344`. For "or"; for "and" only when the line has no quantity and no unit. Each food must match exactly one approved phrase that covers all its words, and A with the last word of B must not be an approved phrase. Otherwise the pair is dropped.

### L7. Purpose taken off the food

Code: `phase5/ingredient_lines_v2.py:purpose_off:126`. "for (the)" and one or two words at the end of a food go, when the rest is known. J6 has usually done this already.

### L8. A count word after the food becomes the unit

Code: `phase5/ingredient_lines_v2.py:unit_after_food:496`. **Changes the stored unit.** All must hold: a quantity, no unit, one food, and the food without its last word is an app food.

- The words: sprig, clove, stalk, stick, slice, rib, bulb, head, bunch, fillet, leaf, pod, ear, floret, wedge, knob, strip, rasher, cube, and their plurals.
- `2 thyme sprigs` → 2 sprigs. `3 bay leaves` → 3, no unit, because "bay" is not an app food.

### L9. Foods that are refused

Code: `phase5/ingredient_lines_v2.py:_bad_food_words:508`. One yes refuses the result of L2 to L8. L10 is then left out, and L11 is next.

- on `input/food-lists/non-foods.txt`, or one of: topping(s), sauces, filling(s), garnish(es), seasonings, extras, sides, ingredients, accompaniments, condiments;
- the first word printed twice; starts with a unit word; holds a colon; holds a sign not allowed in L2;
- ends in a preparation word (chopped, minced, melted, cooked, roasted, toasted, boiled, mashed and others);
- holds "of" and an amount, such as "juice of one orange";
- holds a digit, except in "2%", "2-inch", "5-spice", "5-minute" and "7-grain".

### L10. One approved phrase that covers the food words

Code: `phase5/ingredient_lines_v2.py:scan_fallback:392`. Only when L2 to L6 gave no result at all.

- **L10a.** Starts with "for" and has no digit or fraction: no.
- **L10b.** Two foods, or "or" in the text set aside: read as a list of alternatives (`phase5/ingredient_lines_v2.py:scan_list:272`). It needs an "or", and no "and", `&`, "plus" or digit; at least two items; each item exactly one approved phrase that covers its words; and no item that makes a food with the last word of another.
- **L10c.** One phrase of descriptive words only: the part after the comma is added (`phase5/ingredient_lines_v2.py:join_descriptors:320`). `4 boneless, skinless chicken thighs` → quantity 4.
- **L10d.** No food words, but a bracket without a digit and then words: those words are used. "¼ cup (or more) jam", from the code.
- **L10e.** No words, a digit in them, or "or", "and" or `&` set aside outside brackets: no.
- **L10f.** Preparation and ignored words are taken off the front. Then exactly one approved phrase must be found, with no word left over (`phase5/ingredient_lines_v2.py:uncovered:249`). Next, the words as printed are tried in the same way.
- **L10g.** Otherwise a food with its count word, such as "banana leaves", is looked for (`phase5/ingredient_lines_v2.py:count_compound:373`).
- **L10h.** `split` gave nothing: the whole line is scanned, only without digit, fraction or `/`. No amount is taken here.
- **L10i.** The result is refused by the tests of L9, without the "of" test, and also when it holds `/`.

### How the lines are compared with the approved phrases

Code: `phase5/phrase_scan.py:match_all:132`. Used by L6, L10 and, in a changed form, L11.

- Letters are made small, invisible characters removed, curly apostrophes made straight (`phase5/phrase_scan.py:tokenise:61`).
- A comma, `;`, `:`, `•`, `|`, "and", "or" and "plus" end a run of words. A word with a digit also ends it. A hyphen or `/` splits a word and does not end the run.
- Plural endings are cut and hyphens read as spaces, on both sides of the comparison (`phase5/phrase_scan.py:norm:50`, `phase5/phrase_scan.py:fold:39`). Marked in the code for removal in v1 (#687).
- From left to right, the longest approved phrase at each place wins.
- A word counts as left over unless it is a filler word, a preparation word, shorter than 3 letters, or on the list `line_drops` of `state/recipes.db`.

### L11. Any approved food on the line

Code: `phase5/ingredient_lines_v2.py:one_food_reading:474`, `phase5/rule_score.py:foods_on_line:231`. The amount comes from `split`, else from M.

- **L11a. Text changes first:** full stops after words and all brackets removed; "or other …" cut off; fixed pairs such as "rinsed and drained" and "peeled and deveined" removed; "4 and 1" joined; "and/or" becomes "or"; "half and half" joined.
- **L11b.** "salt" and "pepper" both on the line: the foods are salt and pepper, and nothing else is looked at. `salt and pepper and sugar` → salt, pepper.
- **L11c.** L1 is tested again.
- **L11d.** The line is cut at comma, `;`, and, or, `&`, plus, `+`. In each part the last approved food is taken (`phase5/rule_score.py:head_food:183`).
  - A unit word in front of the food is removed.
  - With "with", "mixed with" or "for" in the part, a food before that word is preferred.
  - seed, puree, powder or flake alone, after a word that is not known: the part gives nothing.
- **L11e. Shared ending.** An earlier food takes the ending of a later one when the joined food is written alone 5 or more times and at least 5% as often as the earlier food alone. When that happens without "or" on the line, the line is not read.
- **L11f.** With "or", earlier foods also take the last word when it is soup, stock, broth, oil, sauce, juice, pepper(s), milk or cream.
- **L11g.** The first food is kept. Later foods are kept only when their part has no unknown word.
- **L11h.** Two or more foods with both "and" and "or" on the line: not read.
- **L11i.** zest, juice, peel or rind beside one fruit printed first: "lemon zest", "lemon juice". With no such fruit: not read.
- **L11j.** Two or more foods, one starting with a unit word: not read.

### L12. Last resort

Code: `phase5/ingredient_lines_v2.py:_extract_core:627`. In this order:

- **L12a.** The line is a heading by part B: no result, no amount. `1 cup` → nothing stored.
- **L12b.** The unit is the only word and is a known food: only the quantity is kept. `2 cloves` → 2, no unit.
- **L12c.** No food words outside brackets: L11 is tried on each bracket. `20g (knob of ginger, sliced)` → 20 g.
- **L12d.** The food words are on the not-a-food list of L9, or hold no letter: no result, no amount.
- **L12e. Probable misspelling** (`phase5/ingredient_lines_v2.py:_likely_typo_phrase:574`). One word of 6 or more letters that is no approved word, one letter away from an approved word with the same first three letters, no ® or ™, and not the beginning or extension of an approved word: no result, no amount. `1 cup ladyfiners` → nothing stored.
- **L12f.** Otherwise the food words are kept as they are, with the amount from `split`. `2 cups zorbleflax` → 2 cups.

## M. The amount is tried once more

Code: `phase5/ingredient_lines_v2.py:amount_of:465`, `phase5/ingredient_lines_v2.py:line_amount:444`. Used only by L1 and L11.

- **M1.** `split` found any amount, unit or measure: that is used, also when it is incomplete. `one and a half cups flour` → quantity `one`. `1 stick 113 gr butter` → 1 stick.
- **M2.** "plus and an amount" on the line: no further try.
- **M3.** Otherwise the pattern of H is used on the text from F, without the tidying of G.
- **M4.** The result is dropped, and nothing is stored, when:
  - no quantity was found;
  - `&`, `/`, or a hyphen and a letter follows the quantity; or a unit followed by `/`. `⅓ cup/90 gms sugar`;
  - another digit or fraction stands later on the line. `1 and 1/2 cups flour`.

## N. Sums, and ranges with the unit printed twice

Code: `phase5/ingredient_lines_v2.py:amount_shape:743`, `phase5/ingredient_lines_v2.py:extract:789`. Runs last, on the text after the site rule, without the cleaning of D, E and G. It replaces the amount found before.

```mermaid
flowchart TD
    A(["Text after the site rule"]) --> B{"Starts with quantity and unit?"}
    B -->|no| Z(["Earlier amount stands"])
    B -->|yes| C{"N1. More amounts joined by plus, + or and, then a word, and no other amount later?"}
    C -->|yes| D(["List of amounts; quantity and unit empty"])
    C -->|no| E{"N2. to or a dash, then an amount with the same standard unit, then a word?"}
    E -->|yes| F(["Quantity: first to second; one unit"])
    E -->|no| Z
```

- **N1. Sum.** Two or more amounts with units. Each part is stored in `amounts`; quantity and unit are emptied. A measure in brackets directly after the sum becomes the second measure.
  - `½ c. + 1 T. + 1 tsp. butter` → three amounts. `1 cup plus 2 Tbsp. (225 g) granulated sugar` → two amounts, second measure 225 g.
  - An amount with a unit later on the line, outside brackets, stops it.
  - A list mark at the start stops it: `▢ 1/4 cup plus 2 Tbsp. olive oil` → nothing stored.
- **N2. Range.** Separators: "to", `-`, `–`, `—`. "plus", `+` or "and" directly after it stops it.
  - `1/3 cup to 1/2 cup agave` → `1/3 to 1/2` cup. `250g-300g of salmon` → `250 to 300` g.
- **N3. Two different units are not a range.** `250 g – 1½ cups flour` → 250 g, from M1. `2 tablespoons to 1/4 cup oil` → nothing stored.

## O. The optional mark

Code: `phase5/ingredient_lines_v2.py:_extract_core:627`. One yes marks the line. The capture and the line writer decide the mark again later.

- **O1.** L4b found "optional" in the text set aside. `1 cup nuts (optional)`.
- **O2.** The word "optional" stands anywhere on the line.
- **O3.** The group heading holds one of: to serve, serving, topping(s), to accompany, optional, garnish(es), add-in(s), to finish. `½ cup sugar` under `For serving` is marked; under `For the sauce` it is not.
- **O4.** The line starts with a label of F6 that holds one of these words.

## P. What is stored for the line

Code: `recipes/loader.py:read_line:204`.

- **P1. Marked second amount.** When F3 marked a second amount and a food was found, all amount fields are emptied. This happens before N.
- **P2. Fields stored:** `raw`, `quantity`, `unit`, `unit_standard`, `amounts`, second and third measure (`alt_…`, `alt2_…`), `group`, `optional`.
- **P3. Dropped:** the food, the food words and the text set aside.
- **P4. Repeated lines.** The same text under the same group heading is read once per run and reused.

## Q. The language of the recipe

Code: `phase5/recipe_language.py:label_for:225`, `phase5/recipe_language.py:classify:234`.

```mermaid
flowchart TD
    A(["Name, lines that are no heading, method"]) --> Q2{"Q2. epicurious.com?"}
    Q2 -->|yes| EN(["English"])
    Q2 -->|no| Q3{"Q3. On the reviewed list?"}
    Q3 -->|yes| RV(["Language written there"])
    Q3 -->|no| Q5["Q5. Each line, and the method as one line, judged"]
    Q5 --> Q6{"Q6. More foreign than English lines?"}
    Q6 -->|yes| FL(["Language of the first foreign line"])
    Q6 -->|no| Q7{"Q7. One or more English lines?"}
    Q7 -->|yes| EN
    Q7 -->|no| Q8{"Q8. Mostly another script?"}
    Q8 -->|yes| SC(["Language of that script"])
    Q8 -->|no| Q9{"Q9. Non-English letters?"}
    Q9 -->|yes| ST(["Starting label stays"])
    Q9 -->|no| Q10{"Q10. Language program gives an answer?"}
    Q10 -->|yes| FT(["That language"])
    Q10 -->|no| ST
```

- **Q1. Starting label.** The language stored for the address in `state/legacy-join.db`, else English.
- **Q2. epicurious.com** is always English.
- **Q3. Reviewed addresses.** A list in the code gives the language.
- **Q4. Text used.** The method comes from the template, else from JSON-LD. Text in brackets is removed. With no text at all, the starting label stays.
- **Q5. Each line,** first yes decides:
  - `EL` or `TL` in capitals: German;
  - "à soupe", "à café" or "à thé": French; "de sal": Spanish;
  - the first word that is on the list `FOREIGN` in the code (German, French, Spanish, Italian, Portuguese);
  - a letter such as ř, ł, ő or ã: the language program judges the line. Not English: that language. English or no answer: noted for Q9;
  - a food of `input/food-lists/ingredients-master.csv` marked `en` or `all`, or an English unit word: English. g, kg and ml do not count;
  - otherwise the line does not count.
- **Q6. More foreign than English lines:** the language of the first foreign line. Two German lines and one English line → German.
- **Q7. Otherwise, one English line is enough.** One German and one English line → English.
- **Q8. Script.** At least 8 letters of another script, and at least as many as Latin letters; first in the lines alone, then in all text.
- **Q9. ä, ö, ü or ß in the lines, or a line noted in Q5:** no answer.
- **Q10. Language program (fastText).** At least 5 words are needed. Below 90 words it judges the text once; from 90 words, in three equal parts, and more than half must agree.
- **Q11. No answer:** the starting label stays, so an unrecognised recipe can be labelled English.

## R. The other fields of the recipe

Code: `recipes/loader.py:read_pages:221`. Only template fields with the state `captured` are used.

- **R1. Copied unchanged:** `recipe_name`; and the yes/no value of `is_raw`.
- **R2. Web codes decoded and ends trimmed:** `image_url`, `image_alt`, `image_credit`, `servings_text`.
- **R3. Lists.** `author_name`, `recipe_source` and `recipe_cuisine` become a list, decoded and trimmed, without empty entries. `recipe_book` keeps only the first entry.
- **R4. Source name.** From `state/legacy-join.db`, else the site.
- **R5. Servings** (`recipes/loader.py:servings:140`). The first two whole numbers are taken.
  - Joined by `-`, `–` or "to", with the second not smaller: lowest and highest. `4-6` → 4 to 6.
  - Otherwise the first number twice: `12 cookies, 2 trays` → 12; `6 to 4` → 6. No number, or 0: empty.
- **R6. Times to minutes** (`recipes/loader.py:to_minutes:101`), first yes decides:
  - ISO form: `PT1H30M` → 90;
  - the comma in thousands and "about", "approximately", "approx." or "around" at the start are removed;
  - a number alone is minutes: `30` → 30;
  - "or" or "if": empty. `30 minutes or longer`;
  - "plus" or `+`: only the text before it counts. `20 minutes plus chilling` → 20;
  - a range: empty here, see R7. `10-15 minutes`;
  - days, hours, minutes and seconds are added; a unit printed twice counts once. `1 hour 15 minutes` → 75. `15 minutes mins` → 15;
  - other words left, or no time found: empty. `overnight`;
  - rounded to whole minutes; 0 becomes empty.
- **R7. Printed range.** `prep_time`, `cook_time` and `total_time` take the JSON-LD time. `additional_time` stays empty.
- **R8. Calculated total.** Preparation, cooking and additional time are added, only when preparation and cooking time are both there and the cooking time is not from JSON-LD.
- **R9. Category and meal type.** Terms of the template and JSON-LD are put together. Text is cut at `,` and `;`, letters made small, hyphens made spaces. Only terms on the lists `COURSE` and `MEAL` are kept (`phase5/category_master.py:match:44`). One term can count for both, such as "snack".
- **R10. Publication date.** JSON-LD, else `state/legacy-join.db`. Only a valid `YYYY-MM-DD` at the start is taken (`recipes/loader.py:date_only:176`).
- **R11. Recipe id.** A stored recipe keeps its id from `state/phase5.db`; a new one gets a new id.

## S. Two corrections directly after the load

Code: `pipeline/records.py:one_part:131`. They change `load/recipes.db` before the capture starts. `docs/flow-map/04-load.md` does not name them.

- **S1. Lost addresses** (`pipeline/records.py:record_dropped:115`). An asked address with no recipe and no skip row gets a skip row: `address not read by the loader`.
- **S2. Language kept** (`pipeline/records.py:reviewed_languages:103`). When `state/phase5.db` already holds a language other than English for the address, it replaces the label of part Q.
- **S3.** Only recipes labelled English go on to the capture.

## Points to check

**Amounts the load does not store.** Tested on the example lines only; how many recipe lines are affected was not counted. The last column of `docs/flow-map/load-detail-cases.csv` shows the amount after the second reading of the line writer, before its check of the unit against the food.

- Still missing or incomplete after the second reading:
  - `1 and 1/2 cups flour` (K1, M4); `one and a half cups flour` gives `one` (M1);
  - `About 2 cups flour` (H8); `⅙ cup sugar` (H1); `2—3 carrots` gives 2 (H2);
  - `1 cup sugar plus 2 tablespoons` (F3, P1); `2 tablespoons to 1/4 cup oil` (N3);
  - `16-pound duck` (I3); `1 cup ladyfiners` (L12e);
  - a line that starts with U+0002 (H8), already named in `docs/flow-map/04-load.md`.
- Repaired by the second reading: `⅓ cup/90 gms sugar`, `▢ 1/4 cup plus 2 Tbsp. olive oil`, and the cut units `sc` and `wed` (J7).

**Differences from `docs/flow-map/04-load.md`.**

- Its rule 6 says a label such as `Garnish:` is removed. Directly before an amount it is not: E2 moves it behind the food first.
- Its rule 10 names two or more capitalised words. One is enough in short lines (L1d).

**Write access.** `phase5/lines.py:load_phrases:138` opens `state/phase4.db` with write access and runs `CREATE TABLE IF NOT EXISTS phrase_memory`. The table exists, so nothing changes.
