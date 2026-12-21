[auth: "build and run comparison, checking how model choice affects results" (PO, 14-OCT) → headless template trial, for phase4/cc-headless model comparison (headless-sessions-14OCT2026.md)]

This is a headless CC templates trial session. It is NOT the Phase 4 queue track: ignore the queue printed by the prompt hook, tasks/QUEUE.md and T-1.x. Do not narrate; work directly. No network, no git, no edits outside the trial directory.

## Task

Write one extraction template for the domain **{DOMAIN}** and save it to `{TRIAL}/template.json`. Then write `{TRIAL}/result.md` (at most 15 lines: pages, layout, decisions with page evidence, open points). Then stop.

Start by reading `phase4/cc-headless/digest/{DOMAIN}.md`. Use only the tool below for page evidence. Saved HTML only.

## Tool (the only shell command allowed)

```
/usr/bin/python3 phase4/cc-headless/tool.py sample DOMAIN [N]
/usr/bin/python3 phase4/cc-headless/tool.py fingerprint URL
/usr/bin/python3 phase4/cc-headless/tool.py inspect URL [URL ...]
/usr/bin/python3 phase4/cc-headless/tool.py probe 'css' ['css' ...] --urls URL ... [--take text|img|attr:NAME]
/usr/bin/python3 phase4/cc-headless/tool.py text URL 'css' [N]
/usr/bin/python3 phase4/cc-headless/tool.py html URL 'regex' [UP] [N]
/usr/bin/python3 phase4/cc-headless/tool.py count DOMAIN 'marker' ...
/usr/bin/python3 phase4/cc-headless/tool.py show {TRIAL}/template.json URL [URL ...]
/usr/bin/python3 phase4/cc-headless/tool.py try {TRIAL}/template.json [N]
```

Each Bash call is exactly one tool.py command: no shell variables, pipes, loops, `cd` or `&&`. Write the template with the Write tool.

`try` applies the template to N random pages (default 150) and reports the ingredient checks, the level per page, field fill counts and failing pages. Selectors are BeautifulSoup `select` CSS (soupsieve: `:-soup-contains('x')`, `:has()`, `:not()` work). Keep outputs short. Never print whole HTML.

## Template format

```json
{EXAMPLE}
```

- `"domain"`: the domain; `"version"`: 1; `"notes"`: one paragraph of layout facts with counts ("no servings on 20 of 20 sampled pages").
- `ingredients`:
  - `scope`: container alternatives, tried in order;
  - `rows`: CSS for one ingredient row inside the scope;
  - `headings`: CSS for group headings inside the scope (rows after a heading get that group);
  - `prefix`: an amount element joined to the next row;
  - `skip`: regex, matching rows dropped;
  - `skip_groups`: regex, drop rows under matching headings (e.g. equipment);
  - `split_br`: true to split one element into rows at `<br>` or source lines;
  - `continuation`: regex, a matching line is appended to the previous row (a row the site split at a comma);
  - `heading_regex`: a line that is a group heading (group 1 = name); it stays a row, tagged;
  - `row_strip`: regex removed from the start of each row;
  - `take`: as for fields.
- `method`: `{"css": [...]}`, the method text, used by the checks. Optional.
- `fields`: `recipe_name`, `image_url`, `author_name`, `servings`, `image_credit`, `prep_time`, `cook_time`, `additional_time`, `total_time`, `recipe_cuisine`, `meal_type`, `recipe_category`, `image_alt`, `recipe_source`, `recipe_book`. Each field:
  - `css` (alternatives in order);
  - `take`: `text`, `tight`, `img` (largest URL; also meta `content`), `content`, `attr:NAME`;
  - `strip` and `drop` (regex);
  - `many` (list);
  - `absent_if_unmatched`: the site does not show this field. Set it only with page evidence (for example 20 of 20 sampled pages). `css: []` with `absent_if_unmatched` declares the field never shown.

## Rules (PO)

- Cat1, needed to publish: `recipe_name`; every ingredient row, one row per ingredient, in order; group headings where the page has them; `image_url` when the page shows a recipe photo.
- Cat2: `author_name` (every author the page prints), `servings`, `image_credit`. Cat3: times, cuisine, category, `image_alt`, `recipe_source`, `recipe_book` (PO, 20-OCT).
- Ingredients:
  - A missing or wrong food fails the recipe. Quantity and unit errors are tolerated.
  - A section heading captured as a row is tolerated. A row running into prose is tolerated.
  - Not tolerated: capturing one section and missing the following sections, or all ingredients in one text blob.
  - Never drop a line that might be an ingredient.
- Take the recipe card's list, not an intro list or a related-recipe list.
- `author_name`: every name the page prints as an author, as printed (PO, 18-OCT: "we need ALL the authors"; 19-OCT: "our goal is NOT TO DETERMINE THE LOGIC OF THE PRINTED TEXT IT IS TO CAPTURE IT"). Use `many`, one entry per name: bylines, every co-author ("By Clark Frasier and Mark Gaier" -> "Clark Frasier", "Mark Gaier"), "Recipe by" credits, the article writer, an adapter ("Adapted by William Grimes"), the author named in a book notice ("… by Dorie Greenspan"), a publication printed as the source ("Gourmet"), team or site names printed as the author. Strip the lead phrase ("By", "Recipe by", "Written by", "Author:"), locations ("Pam Thompson, Girard, Illinois" -> "Pam Thompson"), bios, greetings and taglines ("Katrina - The Organised Housewife" -> "Katrina"). Not authors: photographers, food or prop stylists, commenters, footer names.
- `recipe_source` (`many`): the origin the page names besides the author, as printed: "Recipe from Margherita and Valeria Simili" -> "Margherita and Valeria Simili"; "Adapted from Saveur" -> "Saveur"; "Recipe courtesy of the Manitoba Oat Growers Association" -> "Manitoba Oat Growers Association". Absent when the page names none. Cat3.
- `recipe_book`: the book title of a book or reprint notice, as printed, without copyright, year or publisher: "From Paris Sweets by Dorie Greenspan" -> "Paris Sweets"; "Reprinted from The Barefoot Contessa Cookbook, Copyright 1999 by Ina Garten, Clarkson Potter" -> "The Barefoot Contessa Cookbook". Absent when the page names none. Cat3.
- A site name or account name is not an author unless the page shows it as the author. Logos, avatars, share-card and placeholder images are not recipe photos.
- Listing pages, bot checks and pages without a recipe should give no rows. Note their count.
- `try` reports failing pages. The checks flag foods named in the method that are not in the rows, and amount lines after the last row. Fix template causes. Do not chase single pages or site omissions (salt and pepper only in the method).
- Stop after the template is good on `try`, or after about 4 `try` rounds.
