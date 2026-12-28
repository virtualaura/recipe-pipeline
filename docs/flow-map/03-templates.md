# 03 Templates: learned per site, applied per page

A template is one small file per site that says where the recipe name, the ingredient lines and the other fields sit in that site's HTML. Learning takes the saved pages of a site and produces the template file; it starts with `./venv/bin/python -m pipeline templates learn --count N`. Applying takes a template and the site's saved pages and produces, per page, the ingredient lines, the other fields, a set of checks and one row in `pushable-pages.csv`; it starts with `./venv/bin/python -m pipeline templates apply --hours H`. `./venv/bin/python -m pipeline templates status` only counts what is waiting.

Read from the code, not traced.

Words used below:

- **JSON-LD**: a hidden copy of the recipe that many pages carry in their code, next to the printed text.
- **Container, row, heading**: the places in the HTML the template names for the whole list, for one ingredient line, and for a group title such as "For the sauce".
- **Cat1, Cat2, Cat3**: three groups of checks. Cat1 is name, ingredient lines and image. Cat2 is author, servings and photo credit. Cat3 is times, category or cuisine, image description, recipe source and book title.
- **Level**: how far a page gets. `1` passes Cat1, `1-2` also Cat2, `1-2-3` also Cat3, `unqualified` fails Cat1, `none_no_recipe` holds no recipe.

## Chart: learn

One site. Red boxes are places where it stops. Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["Sites with saved pages"]) --> U{"Is the week's model use at or above the target? (learn, pipeline/templates_cmd.py (13DEC))"}
    U -->|yes| UX["Learning does not start"]:::stop
    U -->|no| B["Next site: the PO's named sites first, then the largest site without a template (candidates, phase4/cc-headless/cc_loop.py (03NOV))"]
    B --> S{"Enough English pages, and not mostly bot checks or near-empty pages? (screen, phase4/cc-headless/cc_loop.py (03NOV))"}
    S -->|no| SX["Site skipped, with a reason"]:::stop
    S -->|yes| M["One model session writes the template from saved pages (run_session, phase4/cc-headless/cc_loop.py (03NOV))"]
    M --> V{"Up to 40 random pages: no errors, and at least one page with ingredient lines? (validate, phase4/cc-headless/cc_loop.py (03NOV))"}
    V -->|no| VX["Template not accepted"]:::stop
    V -->|yes| F{"Do the recorded test pages pass? (cmd_save, phase4/cc-templates/kit.py (20OCT))"}
    F -->|no| FX["Template not saved as a version"]:::stop
    F -->|yes| K(["Template saved as version 1"])
    K -.-> Q1[("phase4/cc-templates/templates/, one file per site")]:::db
    K -.-> Q2[("state/cc-templates.db, table template_version")]:::db
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

## JSON-LD: what was found, and what it is used for today

JSON-LD is a second copy of the recipe in the page's code. It is not trusted over the printed text.

- **What was found** (September, `MIRROR-BACKFILL-phase4-SSOT.md` in `recipe-global-database`). The counts are pages; no count per site was found.
  - 24 September: of 673,620 pages with a JSON-LD recipe, 510,922 had every JSON-LD ingredient line in the page text.
  - 25 September: 112,157 pages that failed that exact test were read again.
    - 65,440 differed only in form: 25,196 in format, 40,244 nearly the same.
    - 14,708 agreed only in part, for example amounts per serving or the amount "null".
    - 7,171 had lines that are not in the saved page.
    - 2,162 had a different list.
    - 22,676 had a page with almost no text, so nothing could be compared.
  - theguardian.com had garbled JSON-LD: "markup is not trusted over page text".
- **Ingredient lines today**: read from the printed page by the template. JSON-LD is used only when no line was found and the template allows it. One template does, nytimes.com.
- **Other fields today**: 187 of 4,708 templates may take a value from JSON-LD, 115 of them as first place. Mostly cook time (118), cuisine and category (64 each), preparation time (43) and total time (39). Script: `tools/template_jsonld_use.py` (28DEC); list: `docs/flow-map/template-jsonld-use.csv` (28DEC).
- **As a check today**: a list equal to the JSON-LD list passes the shape test; a JSON-LD author, servings, time or image that the template missed fails the field. Agreement is not needed to pass.
- **In the load**: the publication date, a printed time range, and extra category terms come from JSON-LD (`docs/flow-map/04-load.md` (28DEC)).

## Fields read by the template

Templates apply reads these fields, next to the ingredient lines. Each is one row in `state/cc-templates.db`, table `field`, with its value in `value_json`.

- Recipe name, image address, image description, photo credit.
- Author, recipe source, recipe book.
- Servings.
- Preparation, cooking, additional and total time.
- Category, cuisine, meal type.
- Method text, only for the checks. The raw or cooked mark found there is recorded; the raw flag of the recipe is set later (`docs/flow-map/08-raw-flag.md` (28DEC)).
- **Not read by any template: the publication date.**
- The ingredient lines are one row, field `ingredients`: a list with, per line, `text` (the printed line), `group` (its heading) and, for lines from JSON-LD, `source`.

## Order: learn

1. The command refuses a count below 1, and refuses to start when the week's model use is at or above the target.
2. Sites skipped earlier for too few pages are counted again when they have gained pages.
3. The next site is chosen: the PO's named sites first, then the largest site without a template.
4. The site is screened for too few English pages, bot-check pages and near-empty pages.
5. A digest of the site is written: 20 sample addresses, the known page system, and where known values sit in the HTML of 3 pages.
6. One model session reads the digest, tries selectors on saved pages and writes the template, test pages and a short note.
7. The template is tried on up to 40 random pages of the site.
8. The template file is put in place, up to 8 test pages are recorded, and the template is saved as version 1 when they pass.
9. The command stops once its sessions have ended. A run on all pages of the new site can start in the background, but the command does not wait for it; `templates apply` does that run.

## Chart: apply

One page. The tests that decide "pushable" are drawn one after another; the program runs them all and writes every reason it can name. Red boxes are places where it stops. Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["A saved page of a site with a template"]) --> B{"Does the address lead to another address? (redirected, phase4/cc-templates/domain_run.py (03NOV))"}
    B -->|yes| BX["Not read"]:::stop
    B -->|no| C{"Already measured with the same template and code? (reusable_run, phase4/cc-templates/domain_run.py (03NOV))"}
    C -->|yes| CP["The earlier result is copied"]
    C -->|no| D["Ingredient lines and the other fields are read with the template"]
    D --> R{"An ingredient line, or recipe data in the page? (check, phase4/cc-templates/score.py (08NOV))"}
    CP --> R
    R -->|neither| RX["No recipe: left out of pushable-pages.csv"]:::stop
    R -->|yes| N{"Name accepted? (check, phase4/cc-templates/score.py (08NOV))"}
    N -->|no| X["Not pushable, with the reason (main, phase4/cc-headless/category_report.py (21DEC))"]:::stop
    N -->|yes| I{"Ingredient list present and in a good shape? (check, phase4/cc-templates/score.py (08NOV))"}
    I -->|no| X
    I -->|yes| E{"End check: is the captured list complete? (end_check, phase4/cc-templates/checks.py (08NOV))"}
    E -->|no| X
    E -->|yes| M{"Method check: a method text, and no food missing from the lines? (run, phase4/cc-templates/checks.py (08NOV))"}
    M -->|no| X
    M -->|yes| G{"Image captured, or does the page show none? (check, phase4/cc-templates/score.py (08NOV))"}
    G -->|no| X
    G -->|yes| H{"Author, servings and photo credit: captured, or not shown by the page? (check, phase4/cc-templates/score.py (08NOV))"}
    H -->|no| X
    H -->|yes| J{"Is every author the page prints captured? (main, phase4/cc-headless/category_report.py (21DEC))"}
    J -->|no| X
    J -->|yes| K(["Pushable"])
    A -. "read from" .-> Q0[("mirror/")]:::db
    D -.-> Q1[("state/cc-templates.db, table field: one row per page and field")]:::db
    CP -.-> Q1
    H -. "checks and level" .-> Q2[("state/cc-templates.db, table page")]:::db
    K -.-> Q3[("pushable-pages.csv")]:::db
    X -.-> Q3
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

## Order: apply

1. The sites with a template whose number of saved pages has changed are listed, and the one with the most new pages goes first.
2. The run is refused when the site is out of scope or its template is not a saved version.
3. The site's saved English pages are chosen. Redirected addresses are left out.
4. Pages already measured with the same template and the same code are copied from the last run. The rest go through steps 5 to 15.
5. The saved page is opened, its JSON-LD recipe is read, and scripts, styles and other hidden code are removed.
6. The template's first container is searched for rows, headings and separate amounts, in page order.
7. Each element becomes one line, or several when the template splits at line breaks, and its text is cleaned.
8. Each line is taken as a heading, a continuation of the line above, an amount for the next line, a skipped line or an ingredient line.
9. A second list in Chinese or Japanese beside an English list is dropped.
10. When no line was found, the next container is tried. For a template with the JSON-LD option, the JSON-LD list is used last.
11. The method text and the other fields are taken. Empty image fields are tried again with the images kept for browsers without scripts.
12. The end check looks for ingredient lines after the last captured line.
13. The method check compares the foods named in the method with the captured lines.
14. Name, ingredient lines, image, author, servings, credit and the Cat3 fields each get a result, and the page gets its level.
15. Every field gets a state: captured, absent or missed.
16. After a cycle with at least one finished run, the category report rewrites `pushable-pages.csv` for all sites.

## Rules

### Learn: the week's model use stops the start

- Learning does not start when the week's use is at or above `week_target` in the pipeline settings. When the use cannot be read, the start goes ahead and the loop does its own check before each session.
- Code: `pipeline/templates_cmd.py:learn:161` (13DEC)
- Ruling: no ruling found
- Example: none yet

### Learn: which site comes next

- A site qualifies with 50 or more saved pages, no saved template, no earlier result in the loop's state file, and no skip line in the status report. The sites the PO named come first, with any number of pages above 0. The rest follow by number of pages, largest first. All `tastelist` sites and `cookbooks.com` are left out.
- Code: `phase4/cc-headless/cc_loop.py:candidates:304` (03NOV), `phase4/cc-headless/cc_loop.py:seed_domains:321` (03NOV)
- Ruling: "domains below this get no template session (PO, 3-NOV; was 103, PO, 14-OCT)"; "PO priority list first, any size"
- Example: none yet

### Learn: sites skipped without a session

- After the page choice, a site is skipped when it has fewer than 50 English pages (1 for a site the PO named), when more than 80% of its page titles look like a bot check, or when more than 90% of its pages show fewer than 500 characters.
- Bot-check titles hold one of: checkpoint, client challenge, just a moment, attention required, access denied, captcha.
- Code: `phase4/cc-headless/cc_loop.py:screen:333` (03NOV)
- Ruling: "PO, 3-NOV" for the 50 pages; no ruling is cited for the 80%, 90% and 500
- Example: none yet

### Learn: a site skipped for too few pages is looked at again

- Only a skip for the number of pages is repeated, once, and after that only when the site has more saved pages than at the last look. A bot-check or near-empty skip is never repeated.
- Code: `phase4/cc-headless/cc_loop_v2.py:due_for_rescreen:47` (07DEC), `phase4/cc-headless/cc_loop_v2.py:rescreen:59` (07DEC)
- Ruling: "#597 re-screen (Ship 4, O3/O4, PO 07-DEC)"
- Example: none yet

### Learn: what the model session is told

- The session writes the template from saved pages only, with the rules in `phase4/cc-headless/prompts/production.md` (20OCT). Those rules say: one row per ingredient, in order; the recipe card's list, not an intro list or a related-recipe list; never drop a line that might be an ingredient; no rows on pages without a recipe.
- They also say what is tolerated: a heading captured as a row, a row running into prose, an error in quantity or unit. A missing or wrong food is not tolerated, nor is one section captured and the next missed.
- Code: `phase4/cc-headless/cc_loop.py:run_session:349` (03NOV)
- Ruling: the prompt lists these under "Rules (PO)"; dated there are the author and credit rules (PO, 14-OCT) and the Cat3 list (PO, 20-OCT)
- Example: none yet

### Learn: when a new template is accepted

- The template is tried on up to 40 random pages. It fails when any page gives an error, or when no page gives an ingredient line. One page with lines is enough to pass.
- Code: `phase4/cc-headless/cc_loop.py:validate:381` (03NOV)
- Ruling: no ruling found
- Example: none yet

### Learn: test pages guard later versions

- The session names test pages. Their expected values are what the template itself returns at that moment. A later version is not saved when one of these values changes, unless the version before it also fails that same test. Redirected addresses are not tested. A new version needs a higher number than the last one.
- Code: `phase4/cc-templates/kit.py:cmd_add_fixture:136` (20OCT), `phase4/cc-templates/kit.py:run_fixtures:86` (20OCT), `phase4/cc-templates/kit.py:cmd_save:158` (20OCT)
- Ruling: no ruling found
- Example: a comment in `run_fixtures` names a redirected bonappetit.com page (cherry_smash) that blocked every save until redirected addresses were left out.

### Apply: which sites are due

- A site is due when its number of saved pages differs from the number at its last apply. A site not yet recorded there is due when it has pages and no run, or has new pages its last run did not cover. One site runs per cycle, the one with the most new pages.
- Code: `phase4/cc-headless/remeasure_loop.py:due:69` (22OCT), `phase4/cc-headless/remeasure_loop.py:cycle:148` (22OCT)
- Ruling: PO 21-OCT: "add the piece that will check for new pages, then run domain_run.py for domains that already have a template"
- Example: none yet

### Apply: sites and templates that are refused

- `cookbooks.com` and every `tastelist` site are refused. A template that is not stored as a saved version with exactly the same content is refused.
- Code: `phase4/cc-templates/domain_run.py:run:354` (03NOV)
- Ruling: "is out of scope (PO 13-OCT)"; none cited for the saved version
- Example: none yet

### Apply: which pages of the site are read

- A page is read when its file is saved and its address does not redirect to another address. An address that differs only by `http`, `www.` or a final `/` is the same address.
- A page known from the old database is read only when its language there is English. A page from the new crawl is taken as English without a check. Any other page is left out.
- Code: `phase4/cc-templates/domain_run.py:pages_for:197` (03NOV), `phase4/cc-templates/domain_run.py:redirected:189` (03NOV), `phase4/cc-templates/domain_run.py:url_key:183` (03NOV)
- Ruling: PO 18-OCT, SSOT G-14: "a redirected URL cannot be imported, so it is never worked on"; PO 20-OCT: "the default for all new fetch and capture is english"
- Example: none yet

### Apply: pages already measured are copied, not read again

- When the template and the deciding code are the same as in the last full run, a page measured without an error keeps its old result, and its file is not opened. Any change to the template or that code makes every page be read again.
- Code: `phase4/cc-templates/domain_run.py:reusable_run:331` (03NOV), `phase4/cc-templates/domain_run.py:pages_to_keep:321` (03NOV), `phase4/cc-templates/domain_run.py:results_sha:305` (03NOV)
- Ruling: B30, PO 20-OCT: "we need to NOT extract everything over and over again"
- Example: `phase4/cc-templates/test_pages_to_keep.py` (06NOV): of two pages, the one already measured is kept.

### Lines: hidden parts of the page are not read

- Everything inside `script`, `style`, `noscript`, `svg` and `template` tags is removed before the template looks at the page. The JSON-LD recipe is read first, and only the first one on the page is used.
- Code: `phase4/cc-templates/apply.py:load:328` (08NOV), `phase4/cc-templates/apply.py:recipe_ld:291` (08NOV)
- Ruling: no ruling found
- Example: none yet

### Lines: the first container that gives lines is used

- The template lists containers in order. All places on the page that match the first container are read, in page order. Only when they give no line at all is the next container tried. Containers are never added together.
- When one matching place lies inside another, only the outer one is read. Lines repeated in two separate matching places are both kept.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: `phase4/cc-templates/test_cjk_second_list.py` (08NOV), tanigawa-recipe-f52: "first scope returned; second scope holds method steps".

### Lines: one element is one line

- Every element that matches the template's row, heading or amount place becomes one line, in page order. When one match lies inside another, only the outer one is used.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: none yet

### Lines: splitting one element into several lines

- With the template option `split_br`, an element that is not a heading is split at every `<br>` and at every line break in the page's source. Empty pieces are dropped. Without the option the whole element stays one line.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: the notes in `phase4/cc-templates/templates/1883.com.json` (23OCT): "one p per row, or one p with <br> lines and bullet prefixes".

### Lines: a word split over formatting tags is joined

- Text from neighbouring tags is normally joined with a space. No space is added when the page has none there and a single letter meets the rest of its word. A unit letter (c, t, g, l) after a number stays apart from the next word, and so do the words `a` and `i`.
- Code: `phase4/cc-templates/apply.py:joined_text:64` (08NOV), `phase4/cc-templates/apply.py:closes:48` (08NOV)
- Ruling: PO 04-NOV, cited for "`<strong>c</strong><strong>hives</strong>` prints `chives`"
- Example: from the same comments: `c` + `hives` becomes `chives`; `tablesp` + `o` + `ons` is one word; `2 c` + `flour` stays apart.

### Lines: spaces are tidied

- Every run of spaces and line breaks becomes one space. A space before `,` `.` `;` `:` or `)` is removed, and so is a space after `(`. In an ingredient line, a space before the `/` of a fraction between two digits is removed.
- Code: `phase4/cc-templates/apply.py:clean:33` (08NOV), `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: none yet

### Lines: printed code is turned back into text

- When a line shows HTML code as text, the code is replaced by the text it stands for, up to three layers deep. Lines made by `split_br` do not go through this step.
- Code: `phase4/cc-templates/apply.py:plain:90` (08NOV), `phase4/cc-templates/apply.py:take:126` (08NOV)
- Ruling: no ruling found
- Example: from the comment on `plain`: `<em>gougères</em>` and `&amp;amp;`.

### Lines: headings from the page's own heading element

- An element in the template's heading place gives its text, without a final `:`, as the group name of all lines below it, until the next heading. The heading itself is not kept as a line, unless its text also matches the template's `heading_regex` (next rule). The group name carries on into the next matching container.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: the notes in `phase4/cc-templates/templates/3jamigos.com.json` (27OCT) name the headings "The Star" and "The Sauce".

### Lines: a line that reads as a heading stays a line

- With the template option `heading_regex`, a line whose text matches gives the group name for the lines below it. It is also kept as a line, marked as a possible heading.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: "Kept as a row, tagged, never removed (PO 13-OCT)"
- Example: from the same comment: `[u]Crust[/u]:` and `For the sauce:`.

### Lines: a piece cut off at a comma goes back to the line above

- With the template option `continuation`, a line whose start matches is added to the line above it after a comma and a space.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: from the comment: "a row the site split at a comma, e.g. 'drained'".

### Lines: an amount in its own element is joined to its food

- With the template option `prefix`, an amount held apart is put in front of the next line. When that next line turns out to be a heading, a continuation or a skipped line, the amount is dropped.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: `phase4/cc-templates/templates/alittlebityummy.com.json` (22OCT): the amount is in `b.ingredient-unit-display`, the food in `span.ingredient-name-display`.

### Lines: lines the template says to skip are dropped

- With `skip`, a line that holds a match anywhere in its text is dropped. With `skip_groups`, every line under a matching group name is dropped. Capitals make no difference in either. Dropped lines are not stored.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: the notes in `phase4/cc-templates/templates/3jamigos.com.json` (27OCT): a "DIRECTIONS" group holding method steps is dropped, and so is the line "From Food & Wine Magazine by Dorie Greenspan".

### Lines: a fixed piece is cut from a line

- With `row_strip`, the text that matches is removed from the line, such as a bullet at the start.
- Code: `phase4/cc-templates/apply.py:ingredients:185` (08NOV)
- Ruling: no ruling found
- Example: `phase4/cc-templates/templates/1883.com.json` (23OCT) removes a leading `•`, `·`, `-` or `–`.

### Lines: a second list in Chinese or Japanese is dropped

- This happens only when the captured lines hold at least two English-type lines in a row. Then every run of two or more Chinese or Japanese lines in a row is dropped.
- A line counts as Chinese or Japanese when it has such a character and no Latin word of two or more letters. The units ml, cc, cm, g, kg, tbsp, tsp, cup and oz do not count as words.
- A single Chinese or Japanese line stays. A line with both scripts stays.
- Code: `phase4/cc-templates/apply.py:drop_second_list:267` (08NOV), `phase4/cc-templates/apply.py:row_script:247` (08NOV)
- Ruling: no ruling found
- Example: `phase4/cc-templates/test_cjk_second_list.py` (08NOV): on the anncoojournal.com page `120克 牛油` is dropped and `120g Butter` kept; on a tastefrance.com page the single line `卵 1 個` stays.

### Lines: the JSON-LD list as a last resort

- Only when no container gives a line, and only for a template with the option `ld_fallback`, the lines come from the JSON-LD list. They have no group names. A whole number stuck to a fraction gets its space back.
- Code: `phase4/cc-templates/apply.py:ld_ingredients:281` (08NOV), `phase4/cc-templates/apply.py:apply:351` (08NOV)
- Ruling: "PO ruling G-v2-8, 21-OCT: nytimes.com only, where saved pages were cut off before the ingredient block"
- Example: from the comment: `11/2` becomes `1 1/2`.

### Fields: the first place with a value is used

- Each field has a list of places, tried in order; the first that gives a value is used. A place can also be a key of the JSON-LD recipe. The template can cut a piece from a value (`strip`), refuse a value (`drop`) or take all values (`many`); repeated values are taken once.
- Code: `phase4/cc-templates/apply.py:field_value:159` (08NOV), `phase4/cc-templates/apply.py:ld_values:311` (08NOV)
- Ruling: no ruling found
- Example: `phase4/cc-templates/templates/nytimes.com.json` (21OCT): the name comes from the page title `h1`, else from the JSON-LD name.

### Fields: a time keeps one unit

- For the four times, text meant only for screen readers is left out, unless the visible text then has no letters. A template cut that would remove the only unit is not applied.
- Code: `phase4/cc-templates/apply.py:take:126` (08NOV), `phase4/cc-templates/apply.py:field_value:159` (08NOV)
- Ruling: no ruling found
- Example: from the comment: `5 minutes mins`.

### Fields: categories and cuisines are split at commas

- Each part becomes its own value, once. A leading "and" or "&" is removed.
- Code: `phase4/cc-templates/apply.py:split_list:103` (08NOV)
- Ruling: no ruling found
- Example: from the comments: `Dinner, Lunch` becomes `Dinner` and `Lunch`; `Sauces, Dips, and Dressings` loses its "and".

### Fields: which image address is taken

- With `take: img`, the widest version the page offers is taken, else the image's own address. A partial address is completed from the page's address.
- When the image or its description is still empty, the images kept for browsers without scripts are searched. A description is then taken only from the captured photo itself. A value already found is never replaced.
- Code: `phase4/cc-templates/apply.py:largest_from_srcset:114` (08NOV), `phase4/cc-templates/apply.py:take:126` (08NOV), `phase4/cc-templates/apply.py:apply:351` (08NOV)
- Ruling: "thekitchn.com, PO go 20-OCT" for the second search; none cited for the widest version
- Example: from the comment: on the thekitchn.com coconut-and-mango-rice page the next hidden image was another recipe's, "Boozy Campari Citrus Pops".

### End check: finding where the captured list ends

- The page's visible text is read line by line, and the captured lines are looked up in it, in order. The last one found is the end of the list. A captured line that is not found is passed over. When none is found, the result is `unlocated` and the page fails Cat1.
- Two texts match when their letters a to z and digits are the same, or when one holds the other: the captured line inside the page line (4 or more characters), or the page line at the start or end of the captured line and at least half as long.
- Code: `phase4/cc-templates/checks.py:locate_end:228` (08NOV), `phase4/cc-templates/checks.py:_matches:221` (08NOV)
- Ruling: "Ingredient checks per page (PO rulings, 13-OCT)"
- Example: none yet

### End check: a line with an amount after the list fails the page

- Up to 40 page lines after the end are read. A line that starts with a digit, a fraction or a unit word, before any sign that the list is over, means a missed section: `amount_after`, and the page fails Cat1.
- Code: `phase4/cc-templates/checks.py:end_check:255` (08NOV)
- Ruling: "Ingredient checks per page (PO rulings, 13-OCT)"
- Example: `phase4/cc-templates/test_cjk_second_list.py` (08NOV): an English list followed by one Chinese line and then `1 cup walnuts` gives `amount_after`.

### End check: what confirms that the list is over

- The first of these gives `confirmed`:
  - a method or notes heading: directions, instructions, method, preparation, steps, notes, nutrition, recipe notes, "how to make", "step 1", or a number of comments;
  - an equipment heading: cookware, equipment, tools, utensils;
  - a numbered step with 8 or more words or a final full stop;
  - any line with 12 or more words or a final full stop.
- A button such as "Print recipe" confirms the end only when no amount line follows within the 40 lines.
- When nothing is found, the result is `unconfirmed` and the page fails Cat1.
- Code: `phase4/cc-templates/checks.py:end_check:255` (08NOV)
- Ruling: "Ingredient checks per page (PO rulings, 13-OCT)"
- Example: from the comments: `Instructions ¶` counts as a method heading; `Download Recipe` is a button.

### End check: lines with a number that are not ingredients

- These lines are passed over: energy and nutrition values, counts of recipes, reviews, ratings, comments, servings or views, bare times, a unit on its own, page buttons, and code-like identifiers. A line with two or more nutrition words is passed over too.
- Code: `phase4/cc-templates/checks.py:end_check:255` (08NOV)
- Ruling: no ruling found
- Example: from the comment on `NOT_ROW`: `1200 kJ` (sanitarium.com), `255 Recipes` (mykitchendiaries.com), `60 minutes` (oetker.co.uk).

### End check: the same list printed twice is one list

- When the captured list appears again after its end, the copy is passed over and the check goes on after it. A copy needs 80% or more of the lines found again in order, at most 6 page lines apart. A Chinese or Japanese run after an English list is passed over in the same way.
- Code: `phase4/cc-templates/checks.py:copy_end:239` (08NOV), `phase4/cc-templates/checks.py:end_check:255` (08NOV)
- Ruling: "PO go G-1 a, 18-OCT" for the copy; none cited for the second script
- Example: `phase4/cc-templates/test_cjk_second_list.py` (08NOV): English list, Chinese list, then "Instructions" gives `confirmed`.

### End check: lines from JSON-LD count as complete

- When all lines came from the JSON-LD list, the end is confirmed without looking at the page.
- Code: `phase4/cc-templates/checks.py:run:421` (08NOV)
- Ruling: "G-v2-8"; the comment says the page "was saved cut off before its list; JSON-LD holds it whole (nytimes.com)"
- Example: none yet

### Method check: which text is the method

- The template's method place is used first, then the JSON-LD instructions, then the longer lines of page text after the confirmed end of the list. With no method text the result is `no_method`, and the page fails Cat1.
- Code: `phase4/cc-templates/checks.py:run:421` (08NOV), `phase4/cc-templates/checks.py:ld_method:318` (08NOV), `phase4/cc-templates/checks.py:text_method:304` (08NOV)
- Ruling: "Ingredient checks per page (PO rulings, 13-OCT)"; none cited for `no_method`
- Example: none yet

### Method check: finding the foods named in the method

- The method is searched for the terms of `ingredients.csv` (06SEP) and `ingredients-master.csv` (18AUG) under `input`, longest term first, whole words only. A term used as equipment is not a food. A word that is also a verb is not a food when it is used as one.
- Code: `phase4/cc-templates/checks.py:foods:78` (08NOV)
- Ruling: no ruling found
- Example: from the comments: `muffin tin`, `cookie sheet`, `cream the butter`.

### Method check: foods in the method that are not asked for

- Whole sentences are left out when they are about serving, garnish, options, swaps, taste, storing or leftovers.
- Left out word by word: oil, butter or spray for the pan; plain water, ice and general words such as dough, meat, herbs; a dish made in the method, such as sauce, dough or filling, unless it is a known bought product such as soy sauce; comparisons such as "resembles breadcrumbs"; and the dish named in the title.
- Code: `phase4/cc-templates/checks.py:method_unlisted:144` (08NOV)
- Ruling: "PO, 16-OCT: pan fat, garnish and optional foods are not blockers; review of the 232 validator pages"
- Example: from the comments: `blend the chilled custard`, `make the vinaigrette`, `resembles breadcrumbs`.

### Method check: when a food counts as listed

- A food counts as listed when it is in the captured lines in singular or plural, when one of its words is itself a known food and is there, or when a kind of it is there: cheddar for cheese, spaghetti for pasta, broth for stock, egg for yolk. Accents and spaces make no difference.
- Code: `phase4/cc-templates/checks.py:listed:206` (08NOV), `phase4/cc-templates/checks.py:method_unlisted:144` (08NOV)
- Ruling: no ruling found
- Example: from the comments: `corn starch` = `cornstarch`, `jalapeño` = `jalapeno`.

### Method check: when an unlisted food fails the page

- An unlisted food fails the page (`unlisted_food`) in two cases: the food stands in a page line with an amount that no captured line matches, or a captured line holds only an amount and preparation words, so its food is missing.
- In all other cases the food is taken as left out by the site, and the page passes. Salt and pepper never fail a page.
- Code: `phase4/cc-templates/checks.py:run:421` (08NOV), `phase4/cc-templates/checks.py:_only_amount_and_prep:175` (08NOV)
- Ruling: "Salt and pepper named only in the method pass (PO, 14-OCT)"; "A food the page does not list in any ingredient line is the site's omission, not a template miss (PO, 16-OCT)"; "`cloves` is a food: '2 cloves, minced' stays in (PO 04-NOV, P5-R69)"
- Example: `phase4/cc-templates/test_cloves_check.py` (04NOV): `2 cups, chopped` has lost its food; `2 cloves, minced` has not.

### Recorded only: title foods, possible headings, raw or cooked

- Foods in the title that are not in the lines are noted. Lines that read as a heading ("For the …", or up to 6 words ending in `:`) are noted by position. Neither changes the lines or the level.
- A cooking word in the method marks the recipe as not raw. A method without one leaves the mark empty. With no method, a title word such as ceviche, smoothie or pesto marks it raw.
- Code: `phase4/cc-templates/checks.py:possible_headings:338` (08NOV), `phase4/cc-templates/checks.py:run:421` (08NOV), `phase4/extract_all.py:raw_flag:179` (25NOV)
- Ruling: title foods are "Indicator only, never a gate" (PO rulings, 13-OCT); raw or cooked is "check 1 (PO 24-25 Nov 2026)", "not a gate" (PO 13-OCT)
- Example: `phase4/cc-templates/test_is_raw.py` (25NOV): "Bake for 20 minutes." is cooked; "Crumble the cookies over the cream." has no cooking word; no method and the title "Tomato Gazpacho" is raw.

### Result: recipe name

- The name fails when it is empty, longer than 150 characters, or the same as the site's name. A name that differs from the JSON-LD name passes and is noted.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV)
- Ruling: no ruling found
- Example: none yet

### Result: shape of the ingredient list

- The list has a good shape with at least 2 lines, no line over 300 characters, and a number or measure word in at least 60% of the lines. Otherwise it is `bad_shape` and the page fails Cat1. Measures without a number, such as dash, splash, wedge or "as needed", count.
- A list that agrees line for line with the JSON-LD list passes whatever its shape. Dropped Chinese or Japanese lines are counted in this test.
- Agreement with the JSON-LD list or the old database is noted. It is not needed to pass.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV)
- Ruling: "PO go G-1 e, 18-OCT: 'ok to fix ... add handful, pour'" for the measure words; "PO 13-OCT" for passing on the end and method checks
- Example: from the comments: `A dash`, `A splash of olive oil`, `Lime wedges`.

### Result: a page without a recipe

- No captured line and no JSON-LD recipe in the saved page means `none_no_recipe`: the page is not counted and is left out of `pushable-pages.csv`. No captured line with a JSON-LD recipe is `missing`, and the page fails Cat1.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV)
- Ruling: "a listing or other non-recipe page (PO 14-OCT: mark them so they are not extracted again)"
- Example: none yet

### Result: image

- `captured`: a full web address that is not a placeholder, logo or icon.
- `missed`, which fails Cat1: nothing usable was captured, but the page's JSON-LD, its share image or the old database shows a photo.
- `absent_confirmed`, which passes: nothing was captured and there is no such evidence.
- Not evidence: placeholders and icons, a share image found on 5 or more pages of the site, and an old database image whose file name is not in the page.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV), `phase4/cc-templates/score.py:real_images:56` (08NOV), `phase4/cc-templates/domain_run.py:site_cards:172` (03NOV)
- Ruling: "PO go G-1 b, 18-OCT"
- Example: from the comments: nytimes.com no-photo images; `android-chrome-512x512` on publicdomainrecipes.org.

### Result: author

- A captured author passes, also when it is the site's name. It fails as `bad_shape` when it has more than 80 characters or 8 words, is only digits and signs, or holds a date.
- With no author captured: it passes when the template says the site shows none, or when the page has JSON-LD ingredients and no JSON-LD author other than the site. It fails as `missed` when the JSON-LD names one. Otherwise the page text outside the footer decides: "By Name", "recipe by", "written by", "posted by" or "author" means `missed`, else `not_found`, which passes.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV), `phase4/cc-templates/checks.py:text_without_footer:361` (08NOV)
- Ruling: PO, 18-OCT: "we need ALL the authors"; "A username or brand with digits … is the author the page shows (PO, 14-OCT)"; PO, 17-OCT: "photo credit, author and servings are not looked for in the footer"
- Example: from the comments: `hiropon08020` and `818 Tequila` are authors.

### Result: servings

- A captured value passes with a digit or a number word (one, two, three, four, six, eight, dozen); without one it is `bad_shape` and fails.
- With nothing captured, the order is the same as for the author. The words looked for in the page text are serves, servings, yield, makes and portions. "Per serving" and "for serving" do not count. A label followed by N/A, a dash or a time means the page shows no servings.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV), `phase4/cc-templates/checks.py:run:421` (08NOV)
- Ruling: "PO go G-1 c, 18-OCT"; "PO go G-1 d, 18-OCT"; "PO 16-OCT: record that it was looked for"
- Example: from the comment: bonapetite.com "Servings / N/A".

### Result: photo credit

- It passes when captured, when the page has no image, or when the template says the site shows none. Otherwise "photo by", "image credit", "credit:", "courtesy of" or "©" in the page text outside the footer means `missed`, which fails Cat2; without these it is `not_found` and passes.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV), `phase4/cc-templates/checks.py:run:421` (08NOV)
- Ruling: PO, 17-OCT, footer left out; "PO 16-OCT: record that it was looked for"
- Example: none yet

### Result: Cat3 fields

- Times pass when captured with a length of time in them. They fail when they hold none, or when nothing was captured and the JSON-LD has a time.
- Category or cuisine passes when captured. It fails only when a JSON-LD value is printed on the page and was not captured.
- The image description passes when captured, when there is no image, or when the page's image has none.
- Cat3 changes the level. It does not decide whether a page is pushable.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV), `phase4/cc-templates/checks.py:image_alt_on_page:389` (08NOV), `phase4/cc-templates/checks.py:category_on_page:406` (08NOV)
- Ruling: "A Cat3 field the page does not show was looked for and not found (PO, 16-OCT): 'not_found' passes"
- Example: from the comment on `DURATION`: `40m` and `PT5M` are times.

### Result: the level of the page

- Level 1 needs all of these: an accepted name; ingredient lines with a good shape or full agreement; the end check `confirmed`; the method check `clean`; and the image `captured` or `absent_confirmed`. Level 1-2 adds author, servings and credit. Level 1-2-3 adds the Cat3 checks.
- Group headings are not part of the level.
- Code: `phase4/cc-templates/score.py:check:69` (08NOV)
- Ruling: "Group headings (ingredient_group) are not tested here, by intent (PO, 17-OCT)"
- Example: none yet

### Recorded only: the state of each field

- `captured`: the template gave a value. `not_captured`: none, but the JSON-LD or a label in the page text shows the field is there. `absent_confirmed`: the JSON-LD lacks it too, or the template says the site never shows it. `absent_no_label`: no sign of it.
- For the recipe source, a label counts only at the start of a line or in a clear credit phrase, outside comments, related posts and captions.
- Code: `phase4/cc-templates/domain_run.py:field_states:230` (03NOV), `phase4/cc-templates/domain_run.py:credit_match:78` (03NOV), `phase4/cc-templates/domain_run.py:credit_lines:83` (03NOV)
- Ruling: "H-20, PO go 20-OCT" for the recipe source label; none cited for the states
- Example: from the comment: "I got this recipe from a coworker" is not a source label; "Recipe adapted from Moosewood" is.

### Pushable: every author the page names must be captured

- Each author in the JSON-LD must be inside the captured author text. Not asked for: the site's own name, names with team, editorial, editor, test kitchen, staff or kitchen in them, and names that the page's visible text does not print.
- Code: `phase4/cc-headless/category_report.py:ld_names:51` (21DEC), `phase4/cc-headless/category_report.py:main:97` (21DEC), `phase4/cc-headless/cc_loop.py:_visible_text:492` (03NOV)
- Ruling: PO 19-OCT: "this needs to include the new author fields too"; "H-19" for names not printed
- Example: from the comments: mydailymoment.com `mdmadmin` is not printed, so not asked for; `Cyndi O&#039;Meara` is read as printed.

### Pushable: yes or no, and every reason for no

- A page is pushable (`pushable` = 1) when Cat1 passes, Cat2 passes, and every printed JSON-LD author is captured. Cat3 is shown in its own column and does not decide.
- The reasons written in `fail_reason`:
  - `redirected (G-14)`: the address now leads to another address.
  - `cat1: level unqualified`: at least one Cat1 check failed. These are:
    - name empty, too long, or the site's name;
    - no ingredient lines although the page has a JSON-LD recipe;
    - ingredient list with a bad shape;
    - end check `amount_after`, `unlocated` or `unconfirmed`;
    - method check `unlisted_food` or `no_method`;
    - image `missed`.
  - `cat2: author missed` or `cat2: author bad_shape`.
  - `cat2: servings missed` or `cat2: servings bad_shape`.
  - `cat2: image_credit missed`.
  - `authors not captured: …`, with up to 3 names. It is written only when the other Cat2 checks pass.
- Code: `phase4/cc-headless/category_report.py:main:97` (21DEC), `phase4/cc-templates/overnight.py:why_not_cat1:19` (14OCT)
- Ruling: PO 19-OCT: "share and count of those that can be pushed e.g. 100% on cat1 and 100% on cat2 - and this needs to include the new author fields too"; "Cat3 since PO 20-OCT" for recipe source and book title
- Example: none yet

## Points to check

- A page with no method text fails Cat1 (`no_method`). The description at the top of `phase4/cc-templates/checks.py` (08NOV) says the ingredients pass when "the method check finds no unlisted food" and does not mention this case.
- `fail_reason` gives `cat1: level unqualified` for every Cat1 failure. Which check failed is stored per page in `state/cc-templates.db`, not in `pushable-pages.csv`.
- A page that gave an error while being read has no level. The report's selection leaves out pages without a level, so such a page is in `pushable-pages.csv` neither as pushable nor as failed.
- A heading found by the template's heading place is not kept as a line. A heading found by its text is kept as a line and marked. The PO ruling of 13-OCT, "tagged, never removed", is cited in the code only for the second kind.
- When a page has JSON-LD ingredients but no JSON-LD author or servings, an empty author or servings passes as `absent_confirmed`. The printed text is then not looked at.
- A captured image is tested for placeholder words, but not against the share images found on 5 or more pages of the site. That test is used only when no image was captured.
- A list with one ingredient line is `bad_shape`, unless it agrees with the JSON-LD list.
- The end check stops at the first confirming line. Ingredient lines printed after a "Notes" heading or after a long sentence are not seen by it. They can still count in the method check.
- Lines made by `split_br` are not passed through the joining of split words, nor through the step that turns printed code back into text.
- The description of `phase4/cc-headless/remeasure_loop.py` (22OCT) says "only new or changed pages are extracted". `pages_to_keep` does not compare the saved file, so a changed file of a page already measured is not read again unless the template or the code changes.
- A site is due by its number of saved pages only. A new template version for a site already measured does not make it due. After a failed run the page number is recorded too, so the site is due again only when that number changes.
- The description of `phase4/cc-templates/test_cjk_second_list.py` (08NOV) says "The check is not written yet". The check exists as `drop_second_list`.
- `phase4/cc-headless/cc_loop.py` (03NOV) also holds sessions that improve an existing template. `templates learn` starts new-site sessions only, and `templates apply` starts none.
- `phase4/cc-templates/PLAN.md` (20OCT) holds further PO rulings of 13 and 14 October on names, images, ingredient lines and headings. The code cites only some of them.

## Files read and written

Learn:

- Read: `pipeline/settings.json` (08DEC), `state/phase4.db`, `state/cc-templates.db`, `state/legacy-join.db`, `state/legacy-verify.db`, saved pages under `mirror/`, `input/seed-domains-po-17SEP2026.txt` (18SEP), `reports/phase4/cc-templates/OVERNIGHT-STATUS.md` (11DEC), `phase4/cc-headless/prompts/production.md` (20OCT), `phase4/cc-templates/templates/pcosmealplanner.com.json` (20OCT) (the example in the prompt).
- Written: `phase4/cc-templates/templates/<site>.json`, `phase4/cc-headless/digest/<site>.md`, `phase4/cc-headless/loop/work/<site>/`, `phase4/cc-headless/loop/state.json` (11DEC), `phase4/cc-headless/loop/pace.json` (06NOV), `state/cc-templates.db` (template versions and test pages), logs in `phase4/cc-headless/loop/` and `reports/phase4/pipeline-templates.log`. The loop also makes local git commits.

Apply:

- Read: `phase4/cc-templates/templates/<site>.json`, else `phase4/cc-templates/pilot2/templates/<site>.json`; `state/phase4.db`, `state/legacy-join.db`, `state/legacy-verify.db`, `state/cc-templates.db`; saved pages under `mirror/`; `ingredients.csv` (06SEP) and `ingredients-master.csv` (18AUG) under `input/`.
- Written: `state/cc-templates.db` (one row per page and per field, for each run), `reports/phase4/cc-templates/<site>.csv`, `reports/phase4/cc-templates/OVERNIGHT-STATUS.md` (11DEC), `reports/phase4/cc-templates/no-recipe/<site>.txt`, `phase4/cc-headless/loop/remeasure-state.json`, `phase4/cc-headless/loop/remeasure.log`. The loop also makes local git commits.
- Written by the category report, in `reports/phase4/cc-templates/category-report-19oct/`: `pushable-pages.csv`, `pushable-domains.csv`, `category-report.csv`, `category-report.md`.
