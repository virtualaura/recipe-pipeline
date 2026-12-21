# CC templates — pilot 2: 5 mismatch domains without JSON-LD

13 October 2026. PO go: "lets move on to next 5" (13-OCT). Pilot 1: `PILOT-RESULTS-13OCT2026.md`.

## Aim

Run the same method on domains where the earlier pipeline struggled. Every domain here:

- appears in `reports/phase4/count-mismatch-12OCT2026.csv` with at least 200 pages;
- has no JSON-LD or microdata on at least 90% of its saved pages (`phase4.db` `page.markup='none'`).

## Domain choice

86 domains meet the rule above (cookbooks.com excluded). Five were taken at evenly spaced ranks by mismatch count (ranks 1, 18, 35, 52 and 69), so sizes vary:

| Domain | Mismatch pages | Saved pages | Platform |
|---|---:|---:|---|
| tastelist.co.uk | 6,351 | 6,560 | Nuxt app |
| vegweb.com | 1,049 | 1,287 | Drupal, user recipes |
| rouxtinerecipes.com | 703 | 872 | Hugo static |
| micoopkitchen.com | 544 | 548 | WordPress |
| sweetfreedom.co.uk | 426 | 461 | Shopify blog |

The manifest is `pilot2/manifest.json`, built by `make_manifest.py`: seed 20261013, 20 learning and 100 test pages per domain, English pages with readable saved HTML.

## Evidence without JSON-LD

The independent evidence is the stored join.db record: ingredient lines (`rgd_ingredients`, else `srp_ingredients_orig`), name and image. On these domains the stored record is often wrong:

- **micoopkitchen.com:** stored "ingredients" are the sidebar category menu, 65 links ("Amazing Apples (15)") on most pages.
- **rouxtinerecipes.com:** stored rows include the "Related" recipe links on about a third of pages.
- **tastelist.co.uk:** the stored row is the word "ADVERTISING".
- **Stored authors** include "Name *" (a comment form label) and dates.

So a template can be right where the stored record disagrees. Those pages score `needs_review`, not pass, and the CC value review decides them.

Absence of a field counts as confirmed only where CC checked the learning pages and recorded in the template that the site never shows that field. Otherwise it is `unassessed`.

## Results: 100 test pages per domain (final)

| Domain | Cat1 by checks | 1–2 | 1–2–3 | Needs review | Unqualified | No ingredients extracted |
|---|---:|---:|---:|---:|---:|---:|
| tastelist.co.uk | 0 | 0 | 0 | 1 | 99 | 99 |
| vegweb.com | 84 | 25 | 9 | 7 | 9 | 5 |
| rouxtinerecipes.com | 65 | 65 | 0 | 31 | 4 | 1 |
| micoopkitchen.com | 3 | 0 | 0 | 95 | 2 | 1 |
| sweetfreedom.co.uk | 87 | 82 | 0 | 6 | 7 | 5 |

Round 1, with templates as built from the learning pages, is identical except sweetfreedom.co.uk: Cat1 85, 1–2 81, needs review 4, unqualified 11. The final sweetfreedom template adds a layout found on test pages (rows in `<p>`, a nested "ingredients" heading). The final row is diagnostic.

## CC review of `needs_review` and missing pages

29 pages reviewed:

- **micoopkitchen.com:** 8 random `needs_review` pages; all 8 are complete, correct ingredient lists.
- **rouxtinerecipes.com:** 6 random `needs_review` pages; all 6 correct.
- **sweetfreedom.co.uk:** 10 pages with no ingredients in round 1. About half are roundup or guide articles ("wimbledon strawberry recipes", "5 low-sugar brunch recipes"), not single recipes. The rest were single recipes in a layout the template had missed; the final template captures them.
- **vegweb.com:** 5 pages with no ingredients. The ingredient field is empty in the saved page, so there is nothing to extract.

Review-adjusted estimate (an inference from the samples, not a measured rate):

- **micoopkitchen.com:** Cat1 likely holds on about 95 of 100, against 3 by checks.
- **rouxtinerecipes.com:** about 95 of 100, against 65 by checks.

A larger review sample would settle these rates.

## Per-domain findings

- **tastelist.co.uk.** The ingredient list is loaded in the browser and is not in the saved HTML. The page shows a loading spinner, and the embedded `__NUXT__` state has no ingredient rows. Name, image, author, servings and tags are captured.
  - No template can meet Cat1 from these saved pages. Re-fetching the ingredient data would need its own network go.
  - tastelist.com.au, rank 2 by mismatch count with 6,347 pages, is probably the same platform. Not checked.
- **vegweb.com.**
  - Ingredients are one text field with rows split by `<br>`, BBCode headings (`[u]Crust[/u]:`) and Word-pasted markup.
  - Author is a username and is missing on about half the pages.
  - Some pages are not food, such as "antimicrobial shower spray".
  - The source text sometimes merges a row with a heading ("1 teaspoon salt Filling:"), and the template keeps the page text as written.
- **rouxtinerecipes.com.** Ingredients are a `ul` after `h2#ingredients`, or one paragraph of "-" lines. Cuisine tag captured. The site shows no author, servings or times.
- **micoopkitchen.com.** Ingredients are a `ul` under `#recipe_content_pro`. The site shows no author or servings.
- **sweetfreedom.co.uk.** Shopify blog. Time and servings are in `.recipe-meta-item`. Some pages are multi-recipe articles.

Cat3 reaches 0 on four domains because these sites do not show times, cuisine and category, or show only some of them.

## Code changes in this pilot

All in `phase4/cc-templates/`; pilot-1 results unchanged.

- **`apply.py`:**
  - A `CCT_PILOT` folder variable (manifest, templates, runs).
  - Rows split by `<br>` or source lines (`split_br`).
  - Line-based group headings (`heading_regex`) and a `row_strip` for leading bullets.
  - Relative image URLs resolved against the page URL.
- **`score.py`:**
  - Stored join.db rows as evidence where a page has no JSON-LD.
  - Absence confirmed only by a template declaration.
  - A `needs_review` state.
  - On pilot-1 files the only effect is a label rename: "differs" becomes `needs_review`. Epicurious has 1 such page and Taste of Home 3.
- **New:** `make_manifest.py`.

## Cost

Measured from the session transcript, from the PO's "next 5" prompt to this report. Plan usage is the PO's `/usage` reading.

| Measure | Pilot 2 |
|---|---:|
| Model calls | 29 |
| Tool calls | 30 |
| Output tokens | 36,747 |
| Cache-read tokens | 8,288,272 |
| Total tokens | 8,400,152 |
| Plan usage, 5-hour window | 16% → 24% (PO, 13-OCT) |
| Plan usage, week | 4% → 5% (PO, 13-OCT) |

## Limits

- Review samples are small (8 and 6 pages). The 95-of-100 estimates are inferences.
- Cat2 needs author and servings to be captured or confirmed absent. Where the site omits them on some pages only, the pages stay `unassessed`, so Cat2 counts are conservative on vegweb and micoopkitchen.
- Multi-recipe articles are not detected as such. They show as "no ingredients extracted".

## Proposed next step

1. Raise the CC review sample on micoopkitchen.com and rouxtinerecipes.com to 30 pages each. That settles whether `needs_review` pages can be accepted per domain.
2. Decide what to do with client-rendered sites such as tastelist.co.uk: re-fetch the ingredient data with a network go, or exclude the site.

## PO ruling, 13 October 2026

tastelist (all TLD versions) and cookbooks.com are out of scope for this work. tastelist is a known issue.
