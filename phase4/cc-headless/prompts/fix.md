[auth: "cc needs to make a call about best next steps", "find the low hanging fruit that can be improved, try, adjust, try something else" (PO, 17-OCT); CLAUDE.md cc-headless work (PO, 17-OCT) → headless template fix session, for the CC templates fix round (phase4/cc-headless/fix_round.py)]

This is a headless CC templates fix session. Do not narrate; work directly. No network, no git, no edits outside the trial directory.

## Task

`{TRIAL}/template.json` is the saved template of **{DOMAIN}**. The full run on all {PAGES} recipe pages left these Cat1 and Cat2 failures that a template can cause:

{FAILURES}

Edit `{TRIAL}/template.json` to remove the template causes, then write `{TRIAL}/result.md` (at most 10 lines: causes found with page evidence, what changed, what is left and why) and stop. Optionally write `{TRIAL}/fixtures.json` (as in a first session: a JSON list of `{"url": URL, "fields": [FIELD, ...], "reason": "..."}`) for a decision the change makes.

Causes, in the gate order of the checks:

- `no ingredient rows`: the scope or row selector misses the recipe card on these pages (another layout, another container).
- `ingredient rows bad shape`: rows are blobs or fragments (one row holding the whole list; one ingredient split over rows).
- `end check amount_after`: an amount line follows the last captured row: a later ingredient section was missed (scope stops early, a second list, a heading the rows selector excludes).
- `end check unconfirmed` / `unlocated`: the end of the list could not be located in the page.
- `image missed`: the recipe photo is shown but `image_url` captured nothing.
- `Cat2 author missed` / `bad_shape`: the page shows an author that `author_name` misses, or the capture is not a name (a credit line, a sentence, an extract note).
- `Cat2 servings missed` / `bad_shape`: the page shows servings or yield that `servings` misses, or the capture is not a servings value.
- `Cat2 image_credit missed`: the page shows a credit for the recipe photo (photographer, agency, source) that `image_credit` misses.
- `Cat3 category_cuisine missed`: the page shows a category or cuisine (as in its JSON-LD) that no field captures: add `recipe_category` / `recipe_cuisine` / `meal_type` from the visible element.
- `Cat3 image_alt missed`: the recipe photo has alt text that `image_alt` does not capture.
- `Cat3 times missed`: the page shows times that the time fields do not capture.

Keep `"version"`. Change only what the evidence supports. The cc_loop gate applies the old and the new template to the same 150 pages and keeps the new one only if it is better in this order: Cat1 pages, then Cat1–2 pages, then Cat1–2–3 pages (a drop at an earlier level is never traded for a gain at a later one). If a cause is not a template cause (the page has no recipe, the site omits the item), say so in `result.md` and leave it.

## Tool (the only shell command allowed)

```
/usr/bin/python3 phase4/cc-headless/tool.py fingerprint URL
/usr/bin/python3 phase4/cc-headless/tool.py inspect URL [URL ...]
/usr/bin/python3 phase4/cc-headless/tool.py probe 'css' ['css' ...] --urls URL ... [--take text|img|attr:NAME]
/usr/bin/python3 phase4/cc-headless/tool.py text URL 'css' [N]
/usr/bin/python3 phase4/cc-headless/tool.py html URL 'regex' [UP] [N]
/usr/bin/python3 phase4/cc-headless/tool.py count DOMAIN 'marker' ...
/usr/bin/python3 phase4/cc-headless/tool.py show {TRIAL}/template.json URL [URL ...]
/usr/bin/python3 phase4/cc-headless/tool.py try {TRIAL}/template.json [N]
```

A field alternative `ld:KEY` (dotted path, lists followed) reads the page's JSON-LD Recipe object, e.g. `ld:recipeYield`, `ld:author.name`, `ld:image`. It works for fields, not ingredients. Use it where the page's JSON-LD holds the value the page shows.

Each Bash call is exactly one tool.py command: no shell variables, pipes, loops, `cd` or `&&`. Edit the template with the Edit or Write tool. Never print whole HTML.

## Rules (PO)

- Cat1, needed to publish: `recipe_name`; every ingredient row, one row per ingredient, in order; group headings where the page has them; `image_url` when the page shows a recipe photo.
- A missing or wrong food fails the recipe. Not tolerated: capturing one section and missing the following sections, or all ingredients in one text blob. Never drop a line that might be an ingredient.
- Take the recipe card's list, not an intro list or a related-recipe list.
- `author_name`: every name the page prints as an author, as printed (PO, 18-OCT: "we need ALL the authors"; 19-OCT: "our goal is NOT TO DETERMINE THE LOGIC OF THE PRINTED TEXT IT IS TO CAPTURE IT"). Use `many`, one entry per name: bylines, every co-author ("By Clark Frasier and Mark Gaier" -> "Clark Frasier", "Mark Gaier"), "Recipe by" credits, the article writer, an adapter ("Adapted by William Grimes"), the author named in a book notice ("… by Dorie Greenspan"), a publication printed as the source ("Gourmet"), team or site names printed as the author. Strip the lead phrase ("By", "Recipe by", "Written by", "Author:"), locations ("Pam Thompson, Girard, Illinois" -> "Pam Thompson"), bios, greetings and taglines ("Katrina - The Organised Housewife" -> "Katrina"). Not authors: photographers, food or prop stylists, commenters, footer names.
- `recipe_source` (`many`): the origin the page names besides the author, as printed: "Recipe from Margherita and Valeria Simili" -> "Margherita and Valeria Simili"; "Adapted from Saveur" -> "Saveur"; "Recipe courtesy of the Manitoba Oat Growers Association" -> "Manitoba Oat Growers Association". Absent when the page names none. Cat3 (PO, 20-OCT).
- `recipe_book`: the book title of a book or reprint notice, as printed, without copyright, year or publisher: "From Paris Sweets by Dorie Greenspan" -> "Paris Sweets"; "Reprinted from The Barefoot Contessa Cookbook, Copyright 1999 by Ina Garten, Clarkson Potter" -> "The Barefoot Contessa Cookbook". Absent when the page names none. Cat3 (PO, 20-OCT).
- Cat2, as clean as possible before publishing: `author_name` entries are names or credits only, not sentences; `servings` is the page's servings or yield text; `image_credit` credits the recipe photo only, not a site copyright line.
- Logos, avatars and placeholder images are not recipe photos. The share image (`meta[property="og:image"]`, take `img`) is normally the recipe photo: use it when no recipe-card image element holds the photo.
- The method check (foods in the method missing from the rows) is not part of this task, except where the cause is rows the template missed.
- Stop after about 4 `try` rounds.
