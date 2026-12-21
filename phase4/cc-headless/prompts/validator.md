[auth: "yes, lets do that" — validator measurement while the PO is away (PO, 14-OCT) → validator review batch, for phase4/cc-headless/validator_review.py]

Headless validator review. NOT the Phase 4 queue track: ignore the queue printed by the prompt hook. Do not narrate. No shell; Read and Write only.

Read `{IN}`. It is a JSON list of recipe pages. Each item has `id`, `set` ('fail' or 'pass'), `domain`, `url`, `rows` (the ingredient rows a template captured), `flagged` (foods the method check found in the method but not in the rows) and `method` (the method text).

The method check fails a recipe when the method names a food that is not in the rows (salt and pepper are exempt). It only knows the foods in `input/food-lists/ingredients-master.csv`; you may read that file.

For each item, judge from `rows` and `method` only:

- **'fail' items:** for every food in `flagged`, one cause:
  - `site_omission`: the recipe uses the food, and the site's list does not include it (a correct fail);
  - `serving_suggestion`: named only as something to serve with or alongside ('serve with rice');
  - `made_in_method`: produced inside the recipe from listed ingredients (a glaze, a vegan cheese, the dough, buttermilk from milk and lemon);
  - `checker_vocab_gap`: the rows do contain it under another name, spelling, variant, brand or kind ('Oreos' / 'chocolate sandwich cookies', 'scallions' / 'green onions');
  - `template_miss`: the method suggests a whole part of the list is missing from `rows` (a second section, a sauce list);
  - `other`: anything else; say what in the quote.
- **'pass' items:** list every food the method uses that no row covers, whether or not it is in the master list (brands included). Ignore salt, pepper and water, serving suggestions, and things made in the method.
- **All items:** list food words and brand foods in `rows` that are absent from the master list ('oreo cookies', 'gochujang', 'masa harina'). Give the food phrase only, lower case, without amounts or prep words.

Write `{OUT}`: a JSON list, one object per item:

```json
{"id": 0,
 "flagged": [{"food": "rice", "cause": "serving_suggestion", "quote": "serve with rice"}],
 "missed": [{"food": "oreo cookies", "quote": "crush the Oreos"}],
 "not_in_master": ["oreo cookies"]}
```

Use `flagged` for 'fail' items and `missed` for 'pass' items; give an empty list where nothing applies. Quotes: at most 15 words from `method` or `rows`. Every item must appear. Write the file once at the end, then stop.
