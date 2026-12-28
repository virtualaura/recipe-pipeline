# 08 Raw flag, in detail: every rule that decides whether a dish is raw

This file lists each decision and each text change of the raw flag, one rule at a time, in the order the code runs. The overview is `docs/flow-map/08-raw-flag.md`.

**The code.** Line numbers are those of `recipes/raw_flag.py`, the single file that takes over from `pipeline/raw_flag.py` and the files of `is-raw-cleanup-16DEC2026/`. It was not yet committed when this was written. It gives the flag the older files stored for every recipe of the sample.

**How the examples were made.** `venv/bin/python tools/flow_map_raw_flag_detail.py` runs the functions and writes four files in `docs/flow-map/`. The column `rule` holds the numbers used here.

- `raw-flag-detail-cases.csv`: one written recipe per rule, with how its produce is counted and the result.
- `raw-flag-detail-checks.csv`: the smaller functions, one call per row.
- `raw-flag-detail-sample-counts.csv`: the 27,666 English recipes of the sample run `work/v0.1-check-line-writer`, decided again. 0 differences with the stored flag.
- `raw-flag-detail-sample-recipes.csv`: up to 12 real recipes per step, and all recipes of the counts under "Points to check".

"Sample" marks a real recipe or a count of that run. "From the code" marks a rule that was read and not run. Produce means fruit, vegetables and herbs.

**What decided the 27,666 sample recipes.**

- G1, alcohol or junk: 8,094, not raw.
- G2, name of a raw dish: 436, raw.
- G3, dressing, dip or sauce: 706, empty.
- G4, cooked main: 10,723, not raw.
- G5, enough raw produce: 1,139, raw.
- G6, everything else: 6,568, not raw.

## The whole flow

```mermaid
flowchart TD
    A(["Recipe with its stored lines"]) --> A1{"A1. English, with written lines?"}
    A1 -->|no| X(["Flag left as it is"])
    A1 -->|yes| G1{"G1. Alcohol or junk on any line?"}
    G1 -->|yes| N(["Not raw"])
    G1 -->|no| B["B. Method text read from the saved page"]
    B --> C["C. Every line weighed in cups"]
    C --> D["D. Fresh produce lines chosen"]
    D --> E["E. Method: is each produce cooked?"]
    E --> F["F. Each produce line counted as raw, or not"]
    F --> G2{"G2. Name of a raw dish, salsa or smoothie?"}
    G2 -->|yes| R(["Raw"])
    G2 -->|no| G3{"G3. Name of a dressing, dip or sauce, without much raw produce?"}
    G3 -->|yes| O(["Empty"])
    G3 -->|no| G4{"G4. Cooked main at least 1 cup, and at least the raw produce?"}
    G4 -->|yes| N
    G4 -->|no| G5{"G5. Raw produce at least 1.5 cups and 25%?"}
    G5 -->|yes| R
    G5 -->|no| N2(["G6. Not raw"])
```

## A. Which recipes, and what is taken from a line

Code: `main:490`.

- **A1. Which recipes.** Language `en`, with lines written by the line writer (`lines_total` filled) and a row in `recipe_processing`. The flag of every other recipe is not touched.
- **A2. What is taken from each line.** The printed line; each food with its printed name, master food and up to three classes; the standard unit; the optional mark; and the quantity. The quantity is `quantity_min` when filled, so the lowest number of a range; otherwise `quantity`.

G1 runs at this point, before anything is read or weighed.

## B. The method text

Code: `method_for:460`, `method_of:443`, `phase4/cc-templates/checks.py`.

```mermaid
flowchart TD
    A(["Recipe"]) --> B1{"B1. Page row found?"}
    B1 -->|no| N(["No method text; address printed"])
    B1 -->|yes| B2{"B2. Method in the site template?"}
    B2 -->|yes| M(["Method text"])
    B2 -->|no| B3{"B3. Instructions in the page's JSON-LD?"}
    B3 -->|yes| M
    B3 -->|no| B4{"B4. End of the ingredient list found on the page?"}
    B4 -->|yes| P["Sentences after the list"]
    B4 -->|no| N
    P --> M
```

- **B1. The page.** Looked up in `state/phase4.db`, table `page`, by address and store; if absent, by site and file path. No row: no method text. The recipe is printed and still decided.
- **B2. Template.** The text at the places the site template names for the method. Sample: 16,543 recipes.
- **B3. JSON-LD.** Used when B2 is empty. All texts of `ld_instructions` are joined and page tags are removed. Sample: 2,695.
- **B4. Page text.** Used when B3 is empty too. Reading starts where the ingredient list was found to end. Only sentence-like lines are kept; it stops at three short lines in a row, and at 6,000 characters. Not possible when all ingredient lines came from JSON-LD. Sample: 330.
- **B5. One text change.** "tea towel", "tea light" and "tea cloth" are removed.
- **B6. Reading errors.**
  - The saved file, or the site template, is missing: the whole run stops and no flag is written.
  - Any other error: the recipe has no method text (see F2) and the run goes on. The kind of error is counted at the end. Sample: 4 recipes, all `PatternError`.

## C. The weight of a line in cups

Code: `qty:222`, `cups:235`. Every line is weighed, also optional lines and garnish.

```mermaid
flowchart TD
    A(["Line"]) --> C1{"C1. Quantity a number?"}
    C1 -->|no| C2{"C2. Unit bunch or handful?"}
    C2 -->|yes| W1(["Bunch 3, handful 1"])
    C2 -->|no| W0(["0 cups"])
    C1 -->|yes| C3{"C3. Unit?"}
    C3 -->|none| W2(["Quantity x cups of one piece"])
    C3 -->|head| W3(["Quantity x one piece; 0.25 if a piece is under 1 cup"])
    C3 -->|"other"| W4(["Quantity x cups of the unit; unit not on the list: 0"])
```

- **C1. Quantity as a number.** `½ ¼ ¾ ⅓ ⅔ ⅛` become fractions, and the parts are added: `1½` → 1.5. If that fails, the first plain number is taken: `2-3` → 2; `1/2-3/4` → 1. No number at all, or an empty quantity: no quantity. Sample: 187 of 206,333 lines have a quantity that is not read as a number.
- **C2. No quantity.** The line weighs 0, except a bunch (3 cups) and a handful (1 cup). Sample: 25,031 lines have no quantity.
- **C3. No unit.** Quantity × the cups of one piece (C5).
- **C4. With a unit.** Quantity × the cups of the unit, from `IS-RAW-CUP-WEIGHTS.csv`:
  - cup 1; tbsp 1/16; tsp 1/48; fl oz 1/8; ml 1/240; l 4.2; pint 2; qt 4;
  - g 1/150; kg 6.7; oz 1/5; lb 3;
  - can 1.75; jar 1.5; package, container, box, punnet 2; bag 3;
  - bunch 3; handful, piece, ear 1; stalk, rib, stick, wedge 1/2; slice, leaf 1/10; clove 1/48; sprig 0.03; inch, knob 1/20; cm 1/50;
  - pinch, dash, drop, splash, squeeze, strip, cube, sheet 0.
  - "head": the cups of one piece when that is 1 or more, else 0.25.
  - A unit that is not on this list weighs 0. Sample: 890 lines, most often fillet (151), block (67), bulb (64), loaf (59) and serving (57).
- **C5. Cups of one piece.** From the column `item` of `IS-RAW-FOOD-CODES.csv`, for the first produce food of the line: lettuce 4, tomatoes 1, garlic 0.03. An egg is 0.25. Every other food is 1.
- **C6. Cups of the recipe.** The weights of all lines added.

## D. Which lines are fresh produce

Code: `score_recipe:313`. A line that fails one test is not counted as raw produce. Its weight stays in the cups of the recipe.

```mermaid
flowchart TD
    A(["Line"]) --> D1{"D1. A food of class FRUIT, VEGGIES or HERBS?"}
    D1 -->|no| N(["Not counted as raw produce"])
    D1 -->|yes| D3{"D3-D4. Not fresh, or cooked, by a word on the line?"}
    D3 -->|yes| N
    D3 -->|no| D5{"D5-D6. Optional, or garnish?"}
    D5 -->|yes| N
    D5 -->|no| D7{"D7. Code R or D on the food list?"}
    D7 -->|no| N
    D7 -->|yes| Y(["Fresh produce line, to E and F"])
```

- **D1. Produce class.** One of the classes of a food starts with FRUIT, VEGGIES or HERBS.
- **D2. One food per line.** On a line with several foods, only the first produce food is used, with the weight of the whole line.
- **D3. Not fresh.** Unit "can" or "jar", or one of these on the printed line or in the food name:
  - canned, tinned, jarred, in a can / jar / tin; frozen; dried, dehydrated, sun-dried, freeze-dried;
  - pickle(d), brined, in brine, fermented, sauerkraut, kimchi;
  - juice(d), juices; puree, sauce, paste, ketchup, passata, concentrate, coulis;
  - jam, jelly, preserves, marmalade, chutney, compote; candied, crystallized, glacé;
  - powder(ed), flakes, granules, ground; zest, peel, rind; stock, broth, bouillon; chips, crisps.
  - Examples: `1 lemon, zested and juiced` → not fresh. `1 cucumber, peeled` → fresh.
- **D4. Cooked on the line.** One of: roasted, cooked, baked, fried, grilled, smoked, boiled, steamed, poached, sautéed, braised, caramelized, charred, seared, broiled, blanched, melted, warmed, precooked, hard-boiled, leftover. `2 cups roasted tomatoes`.
- **D5. Optional.** The line has the optional mark.
- **D6. Garnish.** The printed line contains "garnish".
- **D7. The food list.** The master food (else the printed food) is looked up in `IS-RAW-FOOD-CODES.csv`. Only codes R and D go on. `tomatoes` is R; `corn` is D; `potatoes` and `shiitake mushrooms` are C and stop here. A food that is not on the list stops here too.

## E. What the method does with each produce

Code: `has_heat:123`, `clauses:127`, `produce_status:138`. The result per produce is cooked, raw, only named, or not named.

### E1 to E2: preparing the text

- **E1. Does the method heat anything?** Yes when it holds a cooking verb or a hot vessel. If not, the rest of E is left out and F3 applies.
  - Cooking verbs: bake, fry, sauté, simmer, boil, roast, grill, broil, cook, heat, reheat, steam, poach, sear, braise, caramelize, blanch, microwave, wilt, char, sweat, soften, stew, smoke, bring to a boil. "Preheat" is not one.
  - Hot vessel: "to", "into", "in" or "on", then a pan, pot, skillet, oven, grill, tray, baking dish, slow cooker, foil and the like.
  - Examples: `Preheat the oven.` heats nothing. `Soften the butter.` heats. `Remove from the heat.` heats.
- **E2. Cut into clauses, and names.**
  - Seasoning pepper is taken out first ("salt and pepper", "black pepper", "pepper flakes"), so it is not read as the vegetable.
  - The text is cut into sentences at `. ! ? ; :`, at step numbers and at "then"; and each sentence into clauses at commas and brackets.
  - The name searched for is the last word of the printed food and of the master food, from 3 letters. Its ending "ies", "es" or "s" is cut, and up to 3 other letters may follow. `tomatoes` finds "tomato"; `peas` also finds "pearl" and "pears"; `leaves` does not find "leaf". This cutting is marked in the code for removal in v1 (#687).
  - The last words of the other foods of the recipe are searched too, for E10.

### E3 to E11: clause by clause

```mermaid
flowchart TD
    A(["Next clause"]) --> S["E6. Pan state: off after a serving or cooling phrase; on after a cooking clause"]
    S --> Q{"Produce named in the clause?"}
    Q -->|yes| E3{"E3. Cooking verb, or a cooked result?"}
    E3 -->|yes| C(["Cooked"])
    E3 -->|no| E4{"E4. Cooked-form word before the name?"}
    E4 -->|yes| C
    E4 -->|no| E5{"E5. Put in a hot vessel?"}
    E5 -->|yes| C
    E5 -->|no| E6{"E6. Added while the pan is hot?"}
    E6 -->|yes| C
    E6 -->|no| E8{"E8. Serving or salad words in the sentence?"}
    E8 -->|yes| R(["Raw"])
    E8 -->|no| E9(["E9. Only named, if nothing was found before"])
    Q -->|no| E10{"E10. Cooks the whole mix?"}
    E10 -->|yes| C2(["Every waiting produce cooked"])
    E10 -->|no| Z(["Next clause"])
```

- **E3. Cooking verb or cooked result.** Cooked when the clause that names the produce has one of:
  - a cooking verb, unless the clause also has while, once, after, when or as soon as. `Fry the tomatoes.` → cooked; `While the pasta cooks, chop the tomatoes.` → not;
  - "until", "till" or "for about" and then a result such as tender, soft, golden, melted, hot, done, reduced; or a time in minutes. Not in a clause with a word of E6b. `Leave the tomatoes 10 minutes.` → cooked.
- **E4. Cooked-form word before the name.** Such as roasted, fried, warm, hot, mashed, pickled, reserved, glazed, with at most one word between. `Add roasted tomatoes.`
- **E5. Hot vessel.** `Put the tomatoes in a large pan.`
- **E6. Hot pan.**
  - a. The pan is hot after any clause with a cooking verb. Produce named with add, stir (in), return, toss in, fold in, mix in and the like is then cooked. `Fry the pasta. Add the tomatoes.`
  - b. The pan is no longer hot after a clause without a cooking verb that has: remove from the heat, off the heat, take off, transfer, set aside, let cool, in a bowl / jar / plate / blender, serve, meanwhile, refrigerate, chill, assemble, arrange, garnish, dressing, vinaigrette, top with, topping, plate, platter, salad. `Fry the pasta. Set aside. Add the tomatoes.` → not cooked.
  - c. "Remove from the heat" and "off the heat" do not work as in b: "heat" is itself a cooking verb. `Fry the pasta. Remove from the heat. Add the tomatoes.` → cooked.
- **E7. Verb later in the same sentence.** Produce named earlier in a sentence is cooked when a later clause of it has a cooking verb and no word of E6b. `Chop the tomatoes and salt, fry with oil.`
- **E8. Serving or salad words.** Raw when the sentence has, up to or in this clause, one of: salad, slaw, salsa, guacamole, pico de gallo, tzatziki, raita, dressing, vinaigrette, serve, garnish, platter, plate, on a bed, lettuce cup / wrap, sandwich, top with, arrange, scatter, sprinkle, spoon over, layer, toss with. A clause that cooks or names a hot vessel does not count.
  - This overwrites an earlier "cooked": `Fry the tomatoes. Serve with the tomatoes.` → raw.
- **E9. Only named.** None of E3 to E8. `Boil the pasta. Chop the tomatoes.`
- **E10. A later step cooks the mix.** Every produce that is named and not cooked waits. All waiting produce becomes cooked at a clause that names no produce and either has a cooking verb and names no other food of the recipe, or puts something in a hot vessel. `Chop the tomatoes. Bake 25 minutes.`
  - The waiting list is emptied, without cooking, at a clause of E6b, at a clause that starts with "in a …" (with or without "meanwhile", "next", "then"), and at a clause that cooks another food. `Chop the tomatoes. Bake the pasta.` → only named.
- **E11. Not named.** The produce is nowhere in the method.

## F. How each fresh produce line is counted

Code: `score_recipe:348`. The first rule that applies decides. A food with code D is never counted as raw, whatever the result ("dfood"). The letter in brackets is the one in `score.csv`.

```mermaid
flowchart TD
    A(["Fresh produce line"]) --> F1{"F1. Cooking word and this produce in the recipe name?"}
    F1 -->|yes| N(["Not counted"])
    F1 -->|no| F2{"F2. No method text?"}
    F2 -->|yes| N
    F2 -->|no| F3{"F3. Method heats nothing?"}
    F3 -->|yes| Y(["Counted as raw"])
    F3 -->|no| F4{"F4. Cooked?"}
    F4 -->|yes| N
    F4 -->|no| F5{"F5. Eaten raw by nature?"}
    F5 -->|yes| Y
    F5 -->|no| F6{"F6. Not named in the method?"}
    F6 -->|yes| N
    F6 -->|no| F7{"F7. Raw by serving words, E8?"}
    F7 -->|yes| N
    F7 -->|no| F8{"F8. Recipe name is a salad?"}
    F8 -->|yes| Y
    F8 -->|no| N
```

- **F1. Name of the recipe.** The name has a cooking word (roasted, grilled, baked, fried, stuffed, smoked, pickled, cooked and the like) and also names this produce: cooked. Here every word of 4 letters or more of the food is tried, except general words such as fresh, large, chopped. `Roasted Tomato Plate`.
- **F2. No method text (nomethod).** Not counted. Sample: 14 lines.
- **F3. The method heats nothing (B).** Counted as raw. Sample: 4,853 lines.
- **F4. Cooked.** Not counted. When the printed and the master name give different results, cooked wins, then raw, then only named. Sample: 17,850 lines.
- **F5. Eaten raw by nature (C).** Counted, also when the method does not name it (PO 18 Dec). Lettuce, romaine, iceberg, greens, arugula, rocket, (water)cress, mesclun, spring mix, salad, leaves, endive, radicchio, frisée, cucumber, radish, sprouts (not Brussels or bean), microgreens, jicama. Sample: 1,783 lines.
- **F6. Not named (absent).** Not counted. Sample: 3,554 lines.
- **F7. Raw by serving words (D).** Not counted, also in a salad. `Tomato Salad`: `Boil the pasta. Serve with the tomatoes.` → 0 cups raw. Sample: 3,248 lines.
- **F8. Only named, in a salad (S).** Counted when the recipe name has salad, slaw, salsa, guacamole, pico de gallo, tzatziki, raita or crudités. `Tomato Salad`: `Boil the pasta. Chop the tomatoes.` → 2 cups raw. Sample: 1,270 lines.
- **F9. Only named, elsewhere (E).** Not counted. Sample: 2,900 lines.

**Raw produce cups** = F3 + F5 + F8.

## G. The decision

Code: `main:507` for G1, `step:415` for the others. The first that applies decides.

- **G1. Alcohol or junk: not raw.** One food of class ALCOHOL or JUNK on any line, also an optional one. Nothing else is looked at.
- **The dish in the name.** G2 (salsa) and G3 look at the last word of the dish. The dish is the name up to " with ", " for ", " and served with ", a bracket, a colon, `|` or a dash between spaces; "recipe", "easy", "homemade" and "ever" at its end are dropped. `Tomato Salsa with Chips` → `Tomato Salsa`.
- **G2. Name of a raw dish: raw.** One of:
  - the name has a raw-dish word (ceviche, tartare, crudo, carpaccio, poke, sashimi, nigiri, sushi, maki, tataki, tiradito, aguachile, kinilaw, gravlax, gazpacho, crudités, slaw, coleslaw, raw and a few more), and the whole name has code R in `IS-RAW-TITLE-CODES.csv`. `Tuna Ceviche` is R. A name that is not on the list does not pass: `Ceviche Sauce`;
  - the dish ends in "salsa". `Fish with Mango Salsa` does not;
  - "smoothie" is anywhere in the name: `Berry Smoothie Bowl`.
  - The method is not looked at. Sample: `Roasted Onion Salsa` → raw.
- **G3. A dressing, dip or sauce: empty.** The dish ends in dressing, sauce, dip, vinaigrette, frosting, seasoning, guacamole, spread, marinade, rub or syrup, unless raw produce is at least 1.5 cups and at least 50% of the cups of the recipe (PO 18 Dec).
  - `Tomato Dip` with 2 cups of tomatoes goes on to G4. `Pasta in Tomato Sauce` → empty, because the name ends in "sauce".
- **G4. Cooked main: not raw.** The cooked main weighs at least 1 cup and at least as much as the raw produce (PO 17 Dec). Code: `main_cups:404`.
  - Counted: lines that are not optional and whose first food has as first class pasta, grains and rice, beans and pulses, potato, meat, eggs or cheese; or fish with canned, tinned, smoked, can, tin, jar or pouch on the line.
  - One piece without a unit weighs 0.5 cup here, also an egg.
  - 2 cups pasta with 2 cups tomatoes → not raw. With 4 cups lettuce → on to G5.
- **G5. Enough raw produce: raw.** At least 1.5 cups and at least 25% of the cups of the recipe.
- **G6. Everything else: not raw.** 1 cup of tomatoes alone; 2 cups of tomatoes with 8 cups of milk.

## H. What is written

- **H1. The flag.** `is_raw` in the recipe database: `1` raw, `0` not raw, empty for G3. All flags are written in one go at the end.
- **H2. Work files.** `scope.jsonl` (recipes to score), `methods.jsonl` (method texts and their source) and `score.csv` (cups per way of counting, and the reason for each produce line). The older files are called `v4-scope.jsonl`, `v4-methods.jsonl` and `v4-score.csv`.
- **H3. Columns that decide nothing.** `tier` and the `herb_` columns of `score.csv` are not used for the flag.

## Points to check

- **Produce with serving words is not counted (F7).** A comment in the code (`raw_flag.py:277`) says other produce "needs a serving / salad clause or a salad-type title", but only the salad title counts. Sample: 378 recipes would change to raw if it counted. Example: `Tomato Salad With Crème Fraîche and Olive Granola`, 6 cups of tomatoes, now not raw. The others include `Strawberry Pizza`, so the count is not a count of errors.
- **Serving words turn cooked back into raw (E8).** The comment at `raw_flag.py:97` says "Named both ways = cooked". Sample: 13 recipes would change from raw to not raw. Example: `Instant Pot Collard Greens`.
- **"Remove from the heat" counts as cooking (E6c).** Sample: 4 recipes would change to raw if it did not. Example: `Lemon Asparagus Arugula Salad`.
- **An error other than a missing file does not stop the run (B6).** 4 sample recipes lost their method text this way, among them `Prawn Power Salad`. The error traced for `Creamy Daikon Radish Celery Soup` is a pattern in the site template (`phase4/cc-templates/apply.py:169`).
- **Units without cups weigh 0 (C4).** 890 sample lines, among them `tsp.`, `tbsp.` and `oz.` with a full stop (12 lines).
