# CC templates — rough project plan

**Status 13-OCT 19:51.**

- Pilots 1 and 2 are done: `PILOT-RESULTS-13OCT2026.md`, `PILOT2-RESULTS-13OCT2026.md`.
- `state/cc-templates.db` and the toolkit are built: `README.md`.
- Overnight work: `HANDOVER-19h51-13OCT2026.md`.
- Usage pacing: `usage.py`.
- This track is separate from the Phase 4 queue track (`tasks/QUEUE.md`).

Drafted 13 October 2026 from the PO chat of the same date. Rough plan, not an approved task spec.

## Aim

Produce validated recipe fields per domain. A per-domain extraction template is written by Claude Code (CC). The template is run at scale by plain Python. Output is checked by Python scores and a CC review of extracted values.

Separate from the Qwen work stream, where Qwen proposes the answers itself.

## Why

- `reports/phase4/count-good-12OCT2026.csv`: 168,900 pages where line count and ingredient count agree.
- `reports/phase4/count-mismatch-12OCT2026.csv`: 828,495 pages where they do not. Of these, 805,363 have both counts above zero but different, 22,011 have ingredient count 0, and 1,121 have both 0.
- The Qwen discovery test (`chat-gpt/discovery-test/README.md`) produced no ingredients on 3 of 5 domains and wrong ingredients on a fourth.

## Scale

From `reports/phase4/domain-recipe-bands-12OCT2026.csv` (11,047 domains, 997,395 recipes):

- 3,305 domains have 50 or more recipes; they hold 893,027 recipes (89.5%).
- 7,742 domains have under 50; they hold 104,368 recipes (10.5%).
- A domain with 50 recipes counts as worth a template (PO, 13-OCT).

## Fields

Categories and qualification follow `reports/phase4/template-v2-handover/template-v2-handover-current.md` (Cumulative qualification and validation priority). Field names follow `state/phase4.db` (`field_value.field`) and the SSOT Target fields table (`MIRROR-BACKFILL-phase4-SSOT.md`). Cat1 and Cat2 are needed for the app; Cat3 is nice to have (PO, 13-OCT).

| Cat | Field | Template captures |
|---|---|---|
| 1 | `recipe_name` | text |
| 1 | `ingredients` (every full row, in order) | rows |
| 1 | `ingredient_group` (group headings, where the page has them) | headings, with the rows under each |
| 1 | `image_url` (PO, 13-OCT) | attribute |
| 2 | `author_name` | text |
| 2 | `servings` | raw text |
| 2 | `image_credit` (image source/author; PO, 13-OCT) | text |
| 3 | `prep_time`, `cook_time`, `additional_time`, `total_time` | raw text |
| 3 | `recipe_cuisine`, meal type, `recipe_category` | lists, page values only |
| 3 | `image_alt` (PO, 13-OCT) | attribute |
| 3 | `recipe_source` (origin printed besides the author: "Recipe from", "Adapted from", "Recipe courtesy of"; PO, 19-OCT; Cat3 PO, 20-OCT) | list, as printed |
| 3 | `recipe_book` (book title of a book or reprint notice; PO, 19-OCT; Cat3 PO, 20-OCT) | text, as printed |
| — | `image_sizes` | attributes; outside the gates |
| — | `date_published`, `date_modified`, `source_name`, `redirect_url` | outside the gates |

Qualification per recipe, cumulative:

- 1: title, ingredient rows, group headings and image URL validated. Publishable.
- 1–2: plus author, servings and image credit.
- 1–2–3: plus times, cuisine, meal type, category and image alt.
- Unqualified: Cat1 incorrect or unverified. Held.

Confirmed absence counts for optional fields, for missing group headings and for a page with no recipe image (PO, 13-OCT). An image that exists on the page but was not captured does not count. Unassessed or incorrect does not count. Report counts and percentages for 1, 1–2 and 1–2–3, overall and per domain, with denominators.

Rules carried from the handover:

- Several templates may serve one field on one domain.
- A good template is not changed to agree with a worse Qwen reading.
- Template agreement with any other source is not publication approval.

Not captured by a template: per-line quantity, unit and prep detail are parsed from the captured rows downstream. `is_raw` and `component_type` are judged from ingredients and method.

## Flow per domain (current, 13-OCT evening)

Steps and commands: `README.md`.

1. **Fingerprint** the platform (`kit.py fingerprint`), and reuse a tested starter template when one matches.
2. **Inspect and probe** about 5–20 saved pages. The output is stored as learning notes in `state/cc-templates.db`.
3. **CC writes the template.** Each fixed defect becomes a regression fixture. `kit.py save-template` refuses a version that breaks a fixture.
4. **`domain_run.py run DOMAIN`** applies the template to every saved English page. Python only, no model.
5. **Python checks per page:**
   - **end check:** no amount-led lines after the last captured row before the method or prose;
   - **method check:** foods named in the method appear in the rows;
   - **JSON-LD agreement** where present;
   - **title foods:** indicator only;
   - **`is_raw`** via `raw_flag`;
   - **a state per field:** captured, absent_confirmed, absent_no_label or not_captured;
   - **the level per page:** Cat1, 1–2 or 1–2–3.

   The join.db count and stored rows are not used as pass evidence. join.db is what is being re-checked; see `reports/phase4/cc-templates/join-ingredients-profile-13OCT2026.md`.
6. **Domain status** is set to `in_review`, with a per-domain CSV in `reports/phase4/cc-templates/`. `done` is set by the PO only.
7. **Later steps, not built:**
   - Qwen spot check per domain, sized for statistical significance, with Qwen calibrated on seeded errors first;
   - PO hand check of a 250-page sample to measure the checks' error rate.

## Cost measurement

The subscription is the Claude Pro plan. Usage is metered per 5-hour window and per week, shown as a percentage.

Per domain, record:

- `/usage` percentage before and after the CC steps;
- token totals from the session transcript (`~/.claude/projects/<project>/<session>.jsonl`, `usage` record on each reply). The project guard hook (CON-1) blocks scripts from reading that folder, so the PO adds up totals, or the guard is changed. Alternatively, each domain runs in its own session.

Domains per week = weekly cap ÷ average share per domain. Compare with 3,305 domains.

## Pilot

The 5 domains frozen in `chat-gpt/discovery-test/frozen-run/manifest.json`, 20 learning and 100 test pages each:

| Domain | Saved pages | Qwen discovery-test ingredient result |
|---|---:|---|
| epicurious.com | 60,650 | nothing extracted |
| tasteofhome.com | 29,179 | 99/100 pages, 20 with two competing lists |
| bonappetit.com | 3,173 | 100/100, separate lists run together (wrong) |
| bbc.co.uk | 2,694 | nothing extracted |
| pinchofyum.com | 2,276 | nothing extracted |

Saved page counts come from `chat-gpt/small-domain-inventory/initial-result.md` and are historical record counts, not current usable-page counts.

Pilot output:

- per-domain CSV: page, fields, score;
- CC tokens and `/usage` change per domain;
- share of pages scored high.

## PO decisions

Settled (13-OCT):

- pilots 1 and 2 run;
- one database with domain status;
- toolkit first;
- Cat1/2/3 membership, the publish gate and the ingredient rules (rulings below);
- tastelist and cookbooks.com out of scope;
- Supabase push out of scope;
- end-to-end processing delegated to CC (decision below).

Open:

- whether `image_sizes`, dates, `source_name` and `redirect_url` stay outside the gates;
- the ingredient error ceiling that makes a domain `done`;
- the Qwen spot-check sample size, once Qwen's catch rate is measured.

## Constraints

Supabase push is out of scope (PO, 13-OCT). Saved HTML only, no network fetch. Source databases are opened read-only. No writes to `join.db`, `recipes.db`, `pages.db`, `verify.db` or Supabase without a go.

## Database (PO, 13-OCT: "one db with domain status")

`state/cc-templates.db`, written only by `phase4/cc-templates/domain_run.py`. Sources are read-only.

- `domain`: one row per domain, holding the status, template path/version/sha, current run and level counts.
  - `running`: a run is in progress.
  - `in_review`: a run has finished.
  - `done`: set only by the PO (`domain_run.py set-status DOMAIN done`).
- `run`: one row per run, with template and code sha, page cap, errors and timings.
- `page`, `field`: one row per page and per page×field per run. History is kept.
  - Views `current_page` and `current_field` give each domain's latest run.
- `spot_check`: Qwen, PO or CC verdicts per page/field. Empty until a spot check runs.

Field states:

- `captured`.
- `absent_confirmed`: the page's JSON-LD lacks the field, or the template records that the site never shows it.
- `absent_no_label`: nothing captured and no label for the field in the page text. This is an inferred absence.
- `not_captured`: nothing captured, but JSON-LD or a label in the page text shows the field is there.

Per-domain CSV: `reports/phase4/cc-templates/<domain>.csv`. tastelist (all TLDs) and cookbooks.com are refused (PO, 13-OCT).

## PO rulings, 13 October 2026 (publish gate)

- **Title** is Cat1. A recipe is not published without it.
- **Image** is Cat1 when the page has one. A recipe is not published when the page has an image and it was not captured.
- **Ingredients:**
  - No error is allowed in the food names. A missing or wrong food (butter shown to a vegan) fails the recipe.
  - Errors in quantity or unit are tolerated.
  - Tolerated: section-header text captured as a row ("for the sauce"), and rows that run into prose. Both can be parsed out later in the DB.
  - Not tolerated:
    - capturing one section and missing the following sections;
    - all ingredients in one text blob instead of one row per ingredient.
  - Dropping the final ingredients has not been seen and is not a concern.
- **Gating:** per page and per domain, ingredients decide pass or fail. Errors in times and other Cat3 fields do not fail a recipe.
- **Spot check:** must be statistically significant per domain, not 20-page samples.
- Title foods missing from the ingredient list are an indicator, not a gate ("can't believe it's not chicken tikka masala"). PO, 13-OCT.
- `is_raw` is Cat1, possibly Cat2 (PO, 13-OCT, provisional). It uses `phase4.extract_all.raw_flag`: method text with a cooking verb (`COOK`) means not raw.
- Group headings in plain text: the default is that a line is an ingredient (PO, 13-OCT). Heading detection is kept simple. A line taken as a heading is annotated as a possible heading but never removed from the ingredient rows, so no food can be lost by a wrong guess.

## PO rulings, 14 October 2026

- **Author** is whatever the page shows as the author, including a site name ('Epicurious') or a persona ('Savannah'). The work captures the HTML; whether the app shows it is a later decision.
- **Image credit** is the credit of the main recipe photo. Credits shown only on step photos do not count; such a page has no image credit.
- **Headless sessions** may commit locally, with the fixture gate. No push.
- **Domain choice:** ignore the bottom 20% of recipe volume (domains under 103 recipes, `reports/phase4/domain-recipe-deciles-12OCT2026.csv`); the top 50% (444 domains, 403+ recipes) first. cookbooks.com and tastelist (all TLDs) out of scope.
- **Seed domains first:** `input/seed-domains-po-17SEP2026.txt` (57 domains) are priority. The 34 with saved pages go first in the loop, any size; the 23 without HTML are listed in `phase4/cc-headless/seed-domains-without-html-14OCT2026.txt` (fetching is a separate work stream, started only once per-domain extraction works; PO 14-OCT).
- **Usage target:** about 95% of each 5-hour window and of the week, with weekly use spread proportionally to the reset (Tuesday 01:00).

## Decision: process each domain end to end (CC, 13-OCT; PO delegated the call)

Each domain is processed to the database in one pass. The pass covers:

- all saved English pages;
- capture by the saved template;
- the Python checks: end check, method-food check, JSON-LD agreement where present, title indicator, `is_raw` via `raw_flag`;
- per-field states and the Cat1 / 1–2 / 1–2–3 level per page;
- the domain status set to `in_review`, and a status line in the overnight report.

Reasons:

- Python costs no plan usage. The CC cost is the template, so stopping after a sample wastes it.
- Running every page shows where the template fails, which drives the next fixes.
- It avoids more partly done processing.

Not included yet:

- **Qwen spot check:** it needs a seeded-error calibration first.
- **`done` status:** set by the PO only.
- **Any write outside `state/cc-templates.db`.**

This track is separate from the Phase 4 queue track (`tasks/QUEUE.md`, T-1.x). The two do not share tasks, handovers or launchers.
