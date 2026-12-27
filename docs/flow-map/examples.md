# Example lines, step by step

Each line below was printed by a recipe page and went through the traced example run. For every step, the operations that changed the text or the fields are listed in the order they ran, and the tests that answered yes. The last block is what the run stored. The question for each line: is that an accurate processing of the printed line by the pipeline flow?

- `[U+0002]` stands for an invisible control character that is part of the printed line on that page.
- A step that lists nothing left the line as it was.
- Written by `tools/flow_map_examples.py` (27DEC) from `docs/flow-map/trace-calls.csv`. Every call is in that file.

## Non-Latin text

### `(마리브리자드)민트시럽_700ml*6ea/box 20ml`

- Recipe: 매일유업 포레스트 라떼, https://reciup.com/recipe/view/100462
- Load (amount reading)
  - characters tidied for the amount reader (`clean`): `(마리브리자드)민트시럽_700ml*6ea/box 20ml` → `민트시럽_700ml*6ea/box 20ml`
  - amount, unit and the other words split (`split`): words `마리브리자드`
  - result, the fields the loader passes on (`read_line`): group `필수재료`
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - the printed line starts with a quantity (`printed_quantity_start`)
  - result (`build`): group `필수재료`; state `pending`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - group: `필수재료`
  - line_state: `pending`
  - raw flag of the recipe: not raw

### `Salt (नमक) – to taste`

- Recipe: Achari Aloo | Charra Aloo Masala, https://www.chefkunalkapur.com/recipe/achari-aloo/
- Load (amount reading)
  - characters tidied for the amount reader (`clean`): `Salt (नमक) – to taste` → `Salt – to taste`
  - amount, unit and the other words split (`split`): words `Salt –`, rest `to taste`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - the line holds only salt or pepper (`salt_pepper_line`)
  - part after a comma, `;` or in brackets kept as a qualifier (`take_clause`): `नमक` → not on the list, dropped
  - longest master food in the phrase (`match_food`): `Salt` → food `Salt`, master `salt` (SPICES.csv)
  - result (`build`): phrase `Salt`, food `Salt`, master_food `salt`, classification `SPICES:SALT`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - food: `Salt`
  - phrase: `Salt`
  - master_food: `salt`
  - classification: `SPICES:SALT`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Heading

### `[U+0002][U+0002] Cayenne, salt & pepper to taste`

- Recipe: Dave’s Chicken Parmesan, https://kellerfamilyfavorites.com/recipes/detail/daves-chicken-parmesan
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `[U+0002][U+0002] Cayenne`, rest `salt & pepper to taste`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - result (`build`): no_food_reason `heading`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - no_food_reason: `heading`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `Olive oil`

- Recipe: Bandeja paisa (traditional platter), https://rouxtinerecipes.com/recipes/bandeja-paisa-traditional-platter/
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `Olive oil`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - result (`build`): no_food_reason `heading`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - no_food_reason: `heading`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Brand

### `(1) Tyson® Crispy Chicken Strip, heated according to package directions`

- Recipe: Crispy Chicken Wrap, https://www.simplydesigning.net/crispy-chicken-wrap/
- Load (amount reading)
  - amount, unit and the other words split (`split`): rest `(1) Tyson® Crispy Chicken Strip, heated according to package directions`
  - amount, unit and the other words split (`split`): words `Crispy Chicken Strip`, rest `heated according to package directions`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - the printed line starts with a quantity (`printed_quantity_start`)
  - part after a comma, `;` or in brackets kept as a qualifier (`take_clause`): `1` → not on the list, dropped
  - cut at the comma (`comma_split`): `Tyson® Crispy Chicken Strip, heated according to package directions` → food part `Tyson® Crispy Chicken Strip`, tails `heated according to package directions`
  - part after a comma, `;` or in brackets kept as a qualifier (`take_clause`): `heated according to package directions` → not on the list, dropped
  - longest master food in the phrase (`match_food`): `Tyson® Crispy Chicken Strip` → food `Chicken`, master `chicken` (MEAT.csv), note `brand`
  - result (`build`): phrase `Tyson® Crispy Chicken Strip`, food `Crispy Chicken`, qualifiers `Crispy`, master_food `chicken`, classification `MEAT:WHITE:CHICKEN`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - food: `Crispy Chicken`
  - phrase: `Tyson® Crispy Chicken Strip`
  - qualifiers: `Crispy`
  - master_food: `chicken`
  - classification: `MEAT:WHITE:CHICKEN`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `1 envelope Lipton® Recipe Secrets® Onion Soup Mix`

- Recipe: Beef and Vegetable Fettuccine, https://www.operationintouch.com/recipes/beef-and-vegetable-fettuccine
- Load (amount reading)
  - amount, unit and the other words split (`split`): quantity `1`, unit `envelope`, words `Lipton® Recipe Secrets® Onion Soup Mix`
  - result, the fields the loader passes on (`read_line`): quantity `1`, unit `envelope`, unit_standard `envelope`
- Capture (food reading)
  - amount and unit removed from the front (`strip_amount`): `1 envelope Lipton® Recipe Secrets® Onion Soup Mix` → `Lipton® Recipe Secrets® Onion Soup Mix`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `1 envelope Lipton® Recipe Secrets® Onion Soup Mix` → `envelope Lipton® Recipe Secrets® Onion Soup Mix`
  - longest master food in the phrase (`match_food`): `Lipton® Recipe Secrets® Onion Soup Mix` → food `Lipton® Recipe Secrets® Onion Soup Mix`, master `Lipton® Recipe Secrets® Onion Soup Mix` (JUNK.csv)
  - result (`build`): phrase `Lipton® Recipe Secrets® Onion Soup Mix`, food `Lipton® Recipe Secrets® Onion Soup Mix`, master_food `Lipton® Recipe Secrets® Onion Soup Mix`, classification `JUNK`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag: set to not raw without scoring, because the recipe holds an alcohol or junk food
- Stored
  - quantity: `1`
  - quantity_min: `1`
  - quantity_max: `1`
  - unit: `envelope`
  - unit_standard: `envelope`
  - food: `Lipton® Recipe Secrets® Onion Soup Mix`
  - phrase: `Lipton® Recipe Secrets® Onion Soup Mix`
  - master_food: `Lipton® Recipe Secrets® Onion Soup Mix`
  - classification: `JUNK`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Optional

### `"Salt (optional)"`

- Recipe: Canned Sardine Tart with Vegetables, https://foodguide.top/recipe/torta-de-sardinha-em-conserva-com-legumes-d9fxc
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `"Salt`, rest `(optional)"`
  - result, the fields the loader passes on (`read_line`): optional `True`
- Capture (food reading)
  - the line is optional (`line_optional`)
  - line cleaned for reading (`clean_raw`): `"Salt (optional)"` → `Salt (optional)`
  - the loader read no quantity and no unit (`no_amount`)
  - the line holds only salt or pepper (`salt_pepper_line`)
  - longest master food in the phrase (`match_food`): `Salt` → food `Salt`, master `salt` (SPICES.csv)
  - result (`build`): optional `True`, phrase `Salt`, food `Salt`, master_food `salt`, classification `SPICES:SALT`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - the line is optional (`line_optional`)
  - line cleaned for reading (`clean_raw`): `"Salt (optional)"` → `Salt (optional)`
  - amount, unit and the other words split (`split`): words `Salt`, rest `(optional)`
  - amount read again by the writer's own copy, result (`extract`): nothing
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - raw_clean: `Salt (optional)`
  - optional: `True`
  - food: `Salt`
  - phrase: `Salt`
  - master_food: `salt`
  - classification: `SPICES:SALT`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `1/2 cup powdered sugar`

- Recipe: Lemon Zucchini Bread, http://micoopkitchen.com/recipes/lemon-zucchini-bread/
- Load (amount reading)
  - amount, unit and the other words split (`split`): quantity `1/2`, unit `cup`, words `powdered sugar`
  - result, the fields the loader passes on (`read_line`): quantity `1/2`, unit `cup`, unit_standard `cup`, group `Glaze: (Optional)`, optional `True`
- Capture (food reading)
  - the line is optional (`line_optional`)
  - amount and unit removed from the front (`strip_amount`): `1/2 cup powdered sugar` → `powdered sugar`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `1/2 cup powdered sugar` → `cup powdered sugar`
  - longest master food in the phrase (`match_food`): `powdered sugar` → food `powdered sugar`, master `powdered sugar` (SUGAR.csv)
  - result (`build`): group `Glaze: (Optional)`, optional `True`, phrase `powdered sugar`, food `powdered sugar`, master_food `powdered sugar`, classification `SUGAR:WHITE`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - the line is optional (`line_optional`)
  - amount, unit and the other words split (`split`): quantity `1/2`, unit `cup`, words `powdered sugar`
  - amount read again by the writer's own copy, result (`extract`): quantity `1/2`, unit `cup`, unit_standard `cup`
- Raw flag
  - weight of the line in cups (`cups`): 0.5
- Stored
  - quantity: `1/2`
  - quantity_min: `0.5`
  - quantity_max: `0.5`
  - unit: `cup`
  - unit_standard: `cup`
  - group: `Glaze: (Optional)`
  - optional: `True`
  - food: `powdered sugar`
  - phrase: `powdered sugar`
  - master_food: `powdered sugar`
  - classification: `SUGAR:WHITE`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## And / or after a comma

### `"1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices"`

- Recipe: Slice of Heaven, https://foodguide.top/recipe/refeicao-numa-fatia-fjzgf
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `"1 cup grated cheddar cheese"`, rest `"1 pineapple or 4 small ones, or 4 ham slices"`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - line cleaned for reading (`clean_raw`): `"1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices"` → `1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices`
  - the loader read no quantity and no unit (`no_amount`)
  - the printed line starts with a quantity (`printed_quantity_start`)
  - phrase read (`read_phrase`): `grated cheddar cheese`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `grated cheddar cheese` → food `grated cheddar cheese`, master `grated cheddar cheese` (DAIRY.csv)
  - phrase read (`read_phrase`): `pineapple`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `pineapple` → food `pineapple`, master `pineapple` (FRUIT.csv)
  - phrase read (`read_phrase`): `ham slices`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `ham slices` → food `ham`, master `ham` (MEAT.csv)
  - result (`build`): food_relation `mixed`, structure `1 AND (2 OR 3)`, foods `grated cheddar cheese; grated cheddar cheese | pineapple; pineapple | ham; ham`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - line cleaned for reading (`clean_raw`): `"1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices"` → `1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices`
  - amount, unit and the other words split (`split`): quantity `1`, unit `cup`, words `cheddar cheese"`, rest `grated, "1 pineapple or 4 small ones, or 4 ham slices`
  - amount read again by the writer's own copy, result (`extract`): quantity `1`, unit `cup`, unit_standard `cup`
- Raw flag
  - weight of the line in cups (`cups`): 1
- Stored
  - raw_clean: `1 cup grated cheddar cheese", "1 pineapple or 4 small ones, or 4 ham slices`
  - quantity: `1`
  - quantity_min: `1`
  - quantity_max: `1`
  - unit: `cup`
  - unit_standard: `cup`
  - food_relation: `mixed`
  - structure: `1 AND (2 OR 3)`
  - line_state: `approved`
  - food 1: phrase `grated cheddar cheese`, food `grated cheddar cheese`, master_food `grated cheddar cheese`, classification `DAIRY:CHEESE`, food_state `approved`
  - food 2: phrase `pineapple`, food `pineapple`, master_food `pineapple`, classification `FRUIT:TROPICAL:PINEAPPLE`, food_state `approved`
  - food 3: phrase `ham slices`, food `ham`, master_food `ham`, classification `MEAT:RED:PORK`, food_state `approved`
  - raw flag of the recipe: not raw

### `1 lemon, zested and juiced`

- Recipe: Citrus Tilapia, https://epicurious.com/recipes/food/views/citrus-tilapia-356149
- Load (amount reading)
  - amount, unit and the other words split (`split`): quantity `1`, words `lemon`, rest `zested and juiced`
  - result, the fields the loader passes on (`read_line`): quantity `1`
- Capture (food reading)
  - phrase read (`read_phrase`): `zest of lemon`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `lemon` → food `lemon`, master `lemon` (FRUIT.csv)
  - zest / juice / rind / peel gives its own master food (`yield_master`): `lemon` and `zest` → master `lemon zest`
  - phrase read (`read_phrase`): `juice of lemon`, a phrase from AND-OR-PHRASES.csv
  - zest / juice / rind / peel gives its own master food (`yield_master`): `lemon` and `juice` → master `lemon juice`
  - result (`build`): food_relation `and`, foods `lemon; lemon zest | lemon; lemon juice`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0.25
  - the printed words show a form that is not fresh (`form_of`): `juice`
- Stored
  - quantity: `1`
  - quantity_min: `1`
  - quantity_max: `1`
  - food_relation: `and`
  - line_state: `approved`
  - food 1: phrase `lemon`, food `lemon`, qualifiers `zest`, master_food `lemon zest`, classification `FRUIT:CITRUS:LEMON`, food_state `approved`
  - food 2: phrase `lemon`, food `lemon`, qualifiers `juice`, master_food `lemon juice`, classification `FRUIT:CITRUS:LEMON`, food_state `approved`
  - raw flag of the recipe: not raw

## Amount range

### `[U+0002][U+0002] 2 to 3 pounds chicken pieces`

- Recipe: Dave’s Chicken Parmesan, https://kellerfamilyfavorites.com/recipes/detail/daves-chicken-parmesan
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `[U+0002][U+0002] 2 to 3 pounds chicken pieces`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - an amount with a unit stands after the first word (`amount_after_food`)
  - amount after the food removed (`drop_after_food_amount`): `[U+0002][U+0002] 2 to 3 pounds chicken pieces` → `[U+0002][U+0002] chicken pieces`
  - longest master food in the phrase (`match_food`): `[U+0002][U+0002] chicken pieces` → food `chicken`, master `chicken` (MEAT.csv)
  - result (`build`): phrase `[U+0002][U+0002] chicken pieces`, food `chicken`, master_food `chicken`, classification `MEAT:WHITE:CHICKEN`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - food: `chicken`
  - phrase: `[U+0002][U+0002] chicken pieces`
  - master_food: `chicken`
  - classification: `MEAT:WHITE:CHICKEN`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `1-1/2 cups all-purpose flour`

- Recipe: Lemon Zucchini Bread, http://micoopkitchen.com/recipes/lemon-zucchini-bread/
- Load (amount reading)
  - characters tidied for the amount reader (`clean`): `1-1/2 cups all-purpose flour` → `1 1/2 cups all-purpose flour`
  - amount, unit and the other words split (`split`): quantity `1 1/2`, unit `cups`, words `all-purpose flour`
  - result, the fields the loader passes on (`read_line`): quantity `1 1/2`, unit `cups`, unit_standard `cup`
- Capture (food reading)
  - amount and unit removed from the front (`strip_amount`): `1-1/2 cups all-purpose flour` → `all-purpose flour`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `1-1/2 cups all-purpose flour` → `cups all-purpose flour`
  - longest master food in the phrase (`match_food`): `all-purpose flour` → food `all-purpose flour`, master `all-purpose flour` (WHEAT.csv)
  - result (`build`): phrase `all-purpose flour`, food `all-purpose flour`, master_food `all-purpose flour`, classification `WHEAT:FLOUR`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 1.5
- Stored
  - quantity: `1 1/2`
  - quantity_min: `1.5`
  - quantity_max: `1.5`
  - unit: `cups`
  - unit_standard: `cup`
  - food: `all-purpose flour`
  - phrase: `all-purpose flour`
  - master_food: `all-purpose flour`
  - classification: `WHEAT:FLOUR`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Brackets

### `[U+0002][U+0002] 1 recipe filling (recipe below)`

- Recipe: Ultimate Stuffed Chicken Breasts, https://kellerfamilyfavorites.com/recipes/detail/ultimate-stuffed-chicken-breasts
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `[U+0002][U+0002] 1 recipe filling`, rest `(recipe below)`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - a number stands after the first word (`mid_line_quantity`)
  - part after a comma, `;` or in brackets kept as a qualifier (`take_clause`): `recipe below` → not on the list, dropped
  - longest master food in the phrase (`match_food`): `[U+0002][U+0002] 1 recipe filling` → food `filling`, master `filling` (JUNK.csv)
  - result (`build`): phrase `[U+0002][U+0002] 1 recipe filling`, food `filling`, master_food `filling`, classification `JUNK`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag: set to not raw without scoring, because the recipe holds an alcohol or junk food
- Stored
  - quantity: none
  - food: `filling`
  - phrase: `[U+0002][U+0002] 1 recipe filling`
  - master_food: `filling`
  - classification: `JUNK`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `salt (to taste)`

- Recipe: Lemon Herb BBQ Baste, https://online-cookbook.com/goto/cook/rpage/00000B
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `salt`, rest `(to taste)`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - the line holds only salt or pepper (`salt_pepper_line`)
  - part after a comma, `;` or in brackets kept as a qualifier (`take_clause`): `to taste` → not on the list, dropped
  - longest master food in the phrase (`match_food`): `salt` → food `salt`, master `salt` (SPICES.csv)
  - result (`build`): phrase `salt`, food `salt`, master_food `salt`, classification `SPICES:SALT`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - food: `salt`
  - phrase: `salt`
  - master_food: `salt`
  - classification: `SPICES:SALT`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Or

### `"1 can or carton of tomato sauce"`

- Recipe: Parmesan Chicken Burgers, https://foodguide.top/recipe/hamburguer-a-parmegiana-mn7gp
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `"1 can | carton of tomato sauce"`, joined by `or`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - line cleaned for reading (`clean_raw`): `"1 can or carton of tomato sauce"` → `1 can or carton of tomato sauce`
  - the loader read no quantity and no unit (`no_amount`)
  - the printed line starts with a quantity (`printed_quantity_start`)
  - phrase read (`read_phrase`): `tomato sauce`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `tomato sauce` → food `tomato sauce`, master `tomato sauce` (VEGGIES.csv)
  - result (`build`): phrase `tomato sauce`, food `tomato sauce`, master_food `tomato sauce`, classification `VEGGIES:NIGHTSHADE:TOMATO`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - line cleaned for reading (`clean_raw`): `"1 can or carton of tomato sauce"` → `1 can or carton of tomato sauce`
  - amount, unit and the other words split (`split`): quantity `1`, unit `can`, words `or carton of tomato sauce`
  - amount read again by the writer's own copy, result (`extract`): quantity `1`, unit `can`, unit_standard `can`
- Raw flag
  - weight of the line in cups (`cups`): 1.75
- Stored
  - raw_clean: `1 can or carton of tomato sauce`
  - quantity: `1`
  - quantity_min: `1`
  - quantity_max: `1`
  - unit: `can`
  - unit_standard: `can`
  - food: `tomato sauce`
  - phrase: `tomato sauce`
  - master_food: `tomato sauce`
  - classification: `VEGGIES:NIGHTSHADE:TOMATO`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `1 tsp Salt (or to taste)`

- Recipe: Afghan Kashk-e-Bademjan, https://world.food/recipes/afghanistan/kashk-e-bademjan
- Load (amount reading)
  - amount, unit and the other words split (`split`): quantity `1`, unit `tsp`, words `Salt`, rest `(or to taste)`
  - result, the fields the loader passes on (`read_line`): quantity `1`, unit `tsp`, unit_standard `tsp`
- Capture (food reading)
  - part after a comma, `;` or in brackets kept as a qualifier (`take_clause`): `or to taste` → not on the list, dropped
  - amount and unit removed from the front (`strip_amount`): `1 tsp Salt` → `Salt`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `1 tsp Salt` → `tsp Salt`
  - longest master food in the phrase (`match_food`): `Salt` → food `Salt`, master `salt` (SPICES.csv)
  - result (`build`): phrase `Salt`, food `Salt`, master_food `salt`, classification `SPICES:SALT`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0.0208333
- Stored
  - quantity: `1`
  - quantity_min: `1`
  - quantity_max: `1`
  - unit: `tsp`
  - unit_standard: `tsp`
  - food: `Salt`
  - phrase: `Salt`
  - master_food: `salt`
  - classification: `SPICES:SALT`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## And

### `[U+0002][U+0002] Salt and Black pepper.`

- Recipe: Ultimate Stuffed Chicken Breasts, https://kellerfamilyfavorites.com/recipes/detail/ultimate-stuffed-chicken-breasts
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `[U+0002][U+0002] Salt | Black pepper`, joined by `and`
  - result, the fields the loader passes on (`read_line`): group `Ham and Cheese Filling with Thyme`
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - the line holds only salt or pepper (`salt_pepper_line`)
  - phrase read (`read_phrase`): `Salt`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `Salt` → food `Salt`, master `salt` (SPICES.csv)
  - phrase read (`read_phrase`): `Black pepper`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `Black pepper` → food `Black pepper`, master `black pepper` (SPICES.csv)
  - result (`build`): group `Ham and Cheese Filling with Thyme`, food_relation `and`, foods `Salt; salt | Black pepper; black pepper`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag: set to not raw without scoring, because the recipe holds an alcohol or junk food
- Stored
  - quantity: none
  - group: `Ham and Cheese Filling with Thyme`
  - food_relation: `and`
  - line_state: `approved`
  - food 1: phrase `Salt`, food `Salt`, master_food `salt`, classification `SPICES:SALT`, food_state `approved`
  - food 2: phrase `Black pepper`, food `Black pepper`, master_food `black pepper`, classification `SPICES:SPICY:PEPPER`, food_state `approved`
  - raw flag of the recipe: not raw

### `Salt and pepper to taste`

- Recipe: Mashed Cauliflower, http://micoopkitchen.com/recipes/mashed-cauliflower/
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `Salt | pepper`, joined by `and`, rest `to taste`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - the line holds only salt or pepper (`salt_pepper_line`)
  - phrase read (`read_phrase`): `Salt`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `Salt` → food `Salt`, master `salt` (SPICES.csv)
  - phrase read (`read_phrase`): `pepper`, a phrase from AND-OR-PHRASES.csv
  - longest master food in the phrase (`match_food`): `pepper` → food `pepper`, master `pepper` (SPICES.csv)
  - result (`build`): food_relation `and`, foods `Salt; salt | pepper; pepper`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - food_relation: `and`
  - line_state: `approved`
  - food 1: phrase `Salt`, food `Salt`, master_food `salt`, classification `SPICES:SALT`, food_state `approved`
  - food 2: phrase `pepper`, food `pepper`, master_food `pepper`, classification `SPICES:SPICY:PEPPER`, food_state `approved`
  - raw flag of the recipe: not raw

## No amount or to taste

### `[U+0002][U+0002] Pepper to taste`

- Recipe: Dave’s Chicken Parmesan, https://kellerfamilyfavorites.com/recipes/detail/daves-chicken-parmesan
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `[U+0002][U+0002] Pepper`, rest `to taste`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - the line holds only salt or pepper (`salt_pepper_line`)
  - longest master food in the phrase (`match_food`): `[U+0002][U+0002] Pepper` → food `Pepper`, master `pepper` (SPICES.csv)
  - result (`build`): phrase `[U+0002][U+0002] Pepper`, food `Pepper`, master_food `pepper`, classification `SPICES:SPICY:PEPPER`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - food: `Pepper`
  - phrase: `[U+0002][U+0002] Pepper`
  - master_food: `pepper`
  - classification: `SPICES:SPICY:PEPPER`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `Salt`

- Recipe: Crispy Chicken & Carrot Rice, https://preview.mob.co.uk/recipes/crispy-chicken-and-carrot-rice
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `Salt`
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - the line holds only salt or pepper (`salt_pepper_line`)
  - longest master food in the phrase (`match_food`): `Salt` → food `Salt`, master `salt` (SPICES.csv)
  - result (`build`): phrase `Salt`, food `Salt`, master_food `salt`, classification `SPICES:SALT`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0
- Stored
  - quantity: none
  - food: `Salt`
  - phrase: `Salt`
  - master_food: `salt`
  - classification: `SPICES:SALT`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Qualifier word

### `[U+0002][U+0002] 1 small garlic clove, minced`

- Recipe: Ultimate Stuffed Chicken Breasts, https://kellerfamilyfavorites.com/recipes/detail/ultimate-stuffed-chicken-breasts
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `[U+0002][U+0002] 1 small garlic clove`, rest `minced`
  - result, the fields the loader passes on (`read_line`): group `Ham and Cheese Filling with Thyme`
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - a count stands after the food (`count_after_food`)
  - count after the food taken out (`count_split`): `[U+0002][U+0002] 1 small garlic clove, minced` → `[U+0002][U+0002] small garlic clove, minced`, count `1`
  - split unit word after the food removed (`drop_after_food_unit`): `[U+0002][U+0002] small garlic clove, minced` → `[U+0002][U+0002] small garlic minced`
  - longest master food in the phrase (`match_food`): `[U+0002][U+0002] small garlic minced` → food `garlic minced`, master `garlic minced` (VEGGIES.csv)
  - result (`build`): group `Ham and Cheese Filling with Thyme`, phrase `[U+0002][U+0002] small garlic minced`, food `small garlic minced`, qualifiers `small`, master_food `garlic minced`, classification `VEGGIES:ROOT:GARLIC`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag: set to not raw without scoring, because the recipe holds an alcohol or junk food
- Stored
  - quantity: none
  - group: `Ham and Cheese Filling with Thyme`
  - food: `small garlic minced`
  - phrase: `[U+0002][U+0002] small garlic minced`
  - qualifiers: `small`
  - master_food: `garlic minced`
  - classification: `VEGGIES:ROOT:GARLIC`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `2 large eggs`

- Recipe: A Really Big Chicken Parm, https://bonappetit.com/recipe/a-really-big-chicken-parm
- Load (amount reading)
  - amount, unit and the other words split (`split`): quantity `2`, words `eggs`, rest `large`
  - result, the fields the loader passes on (`read_line`): quantity `2`
- Capture (food reading)
  - amount and unit removed from the front (`strip_amount`): `2 large eggs` → `large eggs`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `2 large eggs` → `large eggs`
  - longest master food in the phrase (`match_food`): `large eggs` → food `eggs`, master `eggs` (EGGS.csv)
  - result (`build`): phrase `large eggs`, food `large eggs`, qualifiers `large`, master_food `eggs`, classification `EGGS`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0.5
  - weight of the line in cups (`cups`): 1
- Stored
  - quantity: `2`
  - quantity_min: `2`
  - quantity_max: `2`
  - food: `large eggs`
  - phrase: `large eggs`
  - qualifiers: `large`
  - master_food: `eggs`
  - classification: `EGGS`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Food on more than one master list

### `"1 1/2 tablespoons English Worcestershire sauce"`

- Recipe: Mixed Burger, https://foodguide.top/recipe/hamburguer-misto-2xy0z
- Load (amount reading)
  - result, the fields the loader passes on (`read_line`): nothing
- Capture (food reading)
  - line cleaned for reading (`clean_raw`): `"1 1/2 tablespoons English Worcestershire sauce"` → `1 1/2 tablespoons English Worcestershire sauce`
  - the loader read no quantity and no unit (`no_amount`)
  - the printed line starts with a quantity (`printed_quantity_start`)
  - amount and unit removed from the front (`strip_amount`): `1 1/2 tablespoons English Worcestershire sauce` → `English Worcestershire sauce`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `1 1/2 tablespoons English Worcestershire sauce` → `tablespoons English Worcestershire sauce`
  - longest master food in the phrase (`match_food`): `English Worcestershire sauce` → food `Worcestershire sauce`, master `worcestershire sauce` (STAPLE-PO.csv)
  - result (`build`): phrase `English Worcestershire sauce`, food `Worcestershire sauce`, master_food `worcestershire sauce`, classification `STAPLE-PO`, classification_2 `CONDIMENTS`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - line cleaned for reading (`clean_raw`): `"1 1/2 tablespoons English Worcestershire sauce"` → `1 1/2 tablespoons English Worcestershire sauce`
  - amount, unit and the other words split (`split`): quantity `1 1/2`, unit `tablespoons`, words `English Worcestershire sauce`
  - amount read again by the writer's own copy, result (`extract`): quantity `1 1/2`, unit `tablespoons`, unit_standard `tbsp`
- Raw flag
  - weight of the line in cups (`cups`): 0.09375
- Stored
  - raw_clean: `1 1/2 tablespoons English Worcestershire sauce`
  - quantity: `1 1/2`
  - quantity_min: `1.5`
  - quantity_max: `1.5`
  - unit: `tablespoons`
  - unit_standard: `tbsp`
  - food: `Worcestershire sauce`
  - phrase: `English Worcestershire sauce`
  - master_food: `worcestershire sauce`
  - classification: `STAPLE-PO`
  - classification_2: `CONDIMENTS`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `2 tablespoons soy sauce`

- Recipe: Stir-Fried Chicken with Almonds, http://micoopkitchen.com/recipes/stir-fried-chicken-with-almonds/
- Load (amount reading)
  - amount, unit and the other words split (`split`): quantity `2`, unit `tablespoons`, words `soy sauce`
  - result, the fields the loader passes on (`read_line`): quantity `2`, unit `tablespoons`, unit_standard `tbsp`
- Capture (food reading)
  - amount and unit removed from the front (`strip_amount`): `2 tablespoons soy sauce` → `soy sauce`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `2 tablespoons soy sauce` → `tablespoons soy sauce`
  - longest master food in the phrase (`match_food`): `soy sauce` → food `soy sauce`, master `soy sauce` (TOFU.csv)
  - result (`build`): phrase `soy sauce`, food `soy sauce`, master_food `soy sauce`, classification `TOFU:SOY-SAUCE`, classification_2 `WHEAT`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0.125
- Stored
  - quantity: `2`
  - quantity_min: `2`
  - quantity_max: `2`
  - unit: `tablespoons`
  - unit_standard: `tbsp`
  - food: `soy sauce`
  - phrase: `soy sauce`
  - master_food: `soy sauce`
  - classification: `TOFU:SOY-SAUCE`
  - classification_2: `WHEAT`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Comma

### `[U+0002][U+0002] 1 small onion, minced`

- Recipe: Ultimate Stuffed Chicken Breasts, https://kellerfamilyfavorites.com/recipes/detail/ultimate-stuffed-chicken-breasts
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `[U+0002][U+0002] 1 small onion`, rest `minced`
  - result, the fields the loader passes on (`read_line`): group `Ham and Cheese Filling with Thyme`
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - a count stands after the food (`count_after_food`)
  - count after the food taken out (`count_split`): `[U+0002][U+0002] 1 small onion, minced` → `[U+0002][U+0002] small onion, minced`, count `1`
  - cut at the comma (`comma_split`): `[U+0002][U+0002] small onion, minced` → food part `[U+0002][U+0002] small onion`, tails `minced`
  - part after a comma, `;` or in brackets kept as a qualifier (`take_clause`): `minced` → qualifier
  - longest master food in the phrase (`match_food`): `[U+0002][U+0002] small onion` → food `onion`, master `onion` (VEGGIES.csv)
  - result (`build`): group `Ham and Cheese Filling with Thyme`, phrase `[U+0002][U+0002] small onion`, food `small onion`, qualifiers `small, minced`, master_food `onion`, classification `VEGGIES:ROOT:ONION`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag: set to not raw without scoring, because the recipe holds an alcohol or junk food
- Stored
  - quantity: none
  - group: `Ham and Cheese Filling with Thyme`
  - food: `small onion`
  - phrase: `[U+0002][U+0002] small onion`
  - qualifiers: `small, minced`
  - master_food: `onion`
  - classification: `VEGGIES:ROOT:ONION`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `2 cloves garlic, minced`

- Recipe: Chicken Tacos, http://micoopkitchen.com/recipes/chicken-tacos/
- Load (amount reading)
  - amount, unit and the other words split (`split`): quantity `2`, unit `cloves`, words `garlic`, rest `minced`
  - result, the fields the loader passes on (`read_line`): quantity `2`, unit `cloves`, unit_standard `clove`
- Capture (food reading)
  - amount and unit removed from the front (`strip_amount`): `2 cloves garlic, minced` → `garlic, minced`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `2 cloves garlic, minced` → `cloves garlic, minced`
  - garlic with clove(s): clove stays a unit (`garlic_clove_line`)
  - cut at the comma (`comma_split`): `garlic, minced` → food part `garlic`, tails `minced`
  - part after a comma, `;` or in brackets kept as a qualifier (`take_clause`): `minced` → qualifier
  - longest master food in the phrase (`match_food`): `garlic` → food `garlic`, master `garlic` (VEGGIES.csv)
  - result (`build`): phrase `garlic`, food `garlic`, qualifiers `minced`, master_food `garlic`, classification `VEGGIES:ROOT:GARLIC`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag
  - weight of the line in cups (`cups`): 0.0416667
- Stored
  - quantity: `2`
  - quantity_min: `2`
  - quantity_max: `2`
  - unit: `cloves`
  - unit_standard: `clove`
  - food: `garlic`
  - phrase: `garlic`
  - qualifiers: `minced`
  - master_food: `garlic`
  - classification: `VEGGIES:ROOT:GARLIC`
  - line_state: `approved`
  - raw flag of the recipe: not raw

## Plural

### `[U+0002][U+0002] 1 teaspoon chopped fresh thyme leaves`

- Recipe: Ultimate Stuffed Chicken Breasts, https://kellerfamilyfavorites.com/recipes/detail/ultimate-stuffed-chicken-breasts
- Load (amount reading)
  - amount, unit and the other words split (`split`): words `[U+0002][U+0002] 1 teaspoon chopped fresh thyme leaves`
  - result, the fields the loader passes on (`read_line`): group `Ham and Cheese Filling with Thyme`
- Capture (food reading)
  - the loader read no quantity and no unit (`no_amount`)
  - an amount with a unit stands after the first word (`amount_after_food`)
  - amount after the food removed (`drop_after_food_amount`): `[U+0002][U+0002] 1 teaspoon chopped fresh thyme leaves` → `[U+0002][U+0002] chopped fresh thyme leaves`
  - longest master food in the phrase (`match_food`): `[U+0002][U+0002] chopped fresh thyme leaves` → food `fresh thyme leaves`, master `fresh thyme leaves` (HERBS.csv)
  - result (`build`): group `Ham and Cheese Filling with Thyme`, phrase `[U+0002][U+0002] chopped fresh thyme leaves`, food `chopped fresh thyme leaves`, qualifiers `chopped`, master_food `fresh thyme leaves`, classification `HERBS:THYME`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag: set to not raw without scoring, because the recipe holds an alcohol or junk food
- Stored
  - quantity: none
  - group: `Ham and Cheese Filling with Thyme`
  - food: `chopped fresh thyme leaves`
  - phrase: `[U+0002][U+0002] chopped fresh thyme leaves`
  - qualifiers: `chopped`
  - master_food: `fresh thyme leaves`
  - classification: `HERBS:THYME`
  - line_state: `approved`
  - raw flag of the recipe: not raw

### `2 eggs`

- Recipe: Banana Chocolate Chip Bread, http://micoopkitchen.com/recipes/banana-chocolate-chip-bread/
- Load (amount reading)
  - amount, unit and the other words split (`split`): quantity `2`, words `eggs`
  - result, the fields the loader passes on (`read_line`): quantity `2`
- Capture (food reading)
  - amount and unit removed from the front (`strip_amount`): `2 eggs` → `eggs`
  - only the number removed, the unit word kept, for comparison (`strip_quantity`): `2 eggs` → `eggs`
  - longest master food in the phrase (`match_food`): `eggs` → food `eggs`, master `eggs` (EGGS.csv)
  - result (`build`): phrase `eggs`, food `eggs`, master_food `eggs`, classification `EGGS`; state `approved`
- Leftover pass: not read again, because the capture did not leave it unknown
- Line writer
  - amount read again by the writer's own copy, same result
- Raw flag: set to not raw without scoring, because the recipe holds an alcohol or junk food
- Stored
  - quantity: `2`
  - quantity_min: `2`
  - quantity_max: `2`
  - food: `eggs`
  - phrase: `eggs`
  - master_food: `eggs`
  - classification: `EGGS`
  - line_state: `approved`
  - raw flag of the recipe: not raw
