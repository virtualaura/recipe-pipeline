# CC templates — 5-domain pilot results

13 October 2026. PO go: "same 5, go for the pilot" (13-OCT). Plan: `phase4/cc-templates/PLAN.md`.

## Aim

Measure what it costs CC to write per-domain extraction templates, and how well plain Python running those templates captures Cat1/Cat2/Cat3 fields.

## Who ran what

- CC (this session) wrote the applier, the scorer, the inspection tools and five templates, and reviewed a sample of values.
- Python applied the templates and scored the output. No Qwen call, no other model call, no network fetch.
- Sources read-only: the frozen manifest `chat-gpt/discovery-test/frozen-run/manifest.json` and saved HTML under `mirror/`. No DB was written.
- Scripts ran directly with Python, outside `phase4.runner`, on the PO go above. Nothing was written outside `phase4/cc-templates/`.
- CC did not open Qwen's rules, replies or results for these domains.

## Pages

The frozen set: per domain, 20 learning pages and 100 test pages, chosen at random before the Qwen test.

- Templates were written and checked on the 20 learning pages only. The plan said about 5; all 20 were used because the extra 15 cost only Python time.
- Round 1 is the 100 test pages per domain, run with templates as built from the learning pages.
- Final is the same test pages after fixes for defects found on them. This is diagnostic, not a fresh accuracy estimate.

Of the 500 test pages, 264 are in `reports/phase4/count-mismatch-12OCT2026.csv`, 50 in `count-good`, and 186 in neither.

## Method

1. `inspect_page.py` prints where the page's JSON-LD values sit in the DOM as short tag/class paths. CC read these, not full HTML.
2. `probe.py` runs a CSS selector over the 20 learning pages; `diff.py` shows template rows against JSON-LD rows.
3. `templates/<domain>.json` holds CSS selectors per field: alternatives in order, ingredient container/row/heading selectors, skip rules.
4. `apply.py` applies a template to saved pages. It runs in about 3 seconds per 100 pages, with no model.
5. `score.py` checks each page against independent evidence: the page's JSON-LD, the stored (join.db) ingredient count recorded in the manifest, and shape rules. It writes `runs/<domain>-evaluation-<round>-scored.csv`.
6. CC reviewed extracted values on 30 random test pages, 6 per domain.

Qualification levels below mean the checks passed. They are not validation; template agreement is not publication approval.

## Results: qualification by checks, 100 test pages per domain

| Domain | Round 1: Cat1 | Round 1: 1–2 | Round 1: 1–2–3 | Final: Cat1 | Final: 1–2 | Final: 1–2–3 | Not a recipe page |
|---|---:|---:|---:|---:|---:|---:|---:|
| epicurious.com | 96 | 95 | 93 | 98 | 97 | 95 | 1 |
| tasteofhome.com | 96 | 93 | 92 | 96 | 93 | 92 | 1 |
| bonappetit.com | 98 | 22 | 21 | 100 | 97 | 90 | 0 |
| bbc.co.uk | 98 | 31 | 30 | 98 | 98 | 91 | 2 |
| pinchofyum.com | 100 | 0 | 0 | 100 | 100 | 99 | 0 |

Each level counts pages at that level or higher. Round 1 1–2 is low on three domains because image credit was not assessed. The final templates record that BBC and Pinch of Yum show no per-image credit, and Bon Appétit uses a page-wide credit search.

Of the 264 test pages in `count-mismatch`, 262 pass the Cat1 checks in the final run.

"Not a recipe page" means no ingredients on the page and none in JSON-LD. One example is a Taste of Home category listing. The template correctly returns nothing.

Field results and pages still failing (final run):

- **Ingredients.** Agree with JSON-LD exactly or nearly on 470 pages. Count agrees with the stored count on 10. Differ on 4: 3 Taste of Home, 1 Epicurious.
- **Images.**
  - Captured on 405 pages.
  - Confirmed absent on 95: no image in JSON-LD or `og:image`, or only the site's placeholder.
  - Missed on 0.
- **Taste of Home author.** "Taste Of Home Editorial Team" on 66 pages. Scored as no person author, per the SSOT rule that the site name is never the author.

## Cost

Usage records were read from the session transcript (`~/.claude/projects/<project>/<session>.jsonl`). The baseline was the transcript at the PO's go: line 425, 47 model calls. Pilot figures are the difference.

| Measure | Pilot (go → report written) |
|---|---:|
| Model calls (assistant turns) | 47 |
| PO prompts | 1 |
| Tool calls | 53 |
| Input tokens, uncached | 94 |
| Cache-write tokens | 128,558 |
| Cache-read tokens | 8,353,125 |
| Output tokens | 58,942 |
| Total | 8,540,719 |

Measured at transcript line 861, after the report draft; the final fill-in and commit add about 3 calls. Per domain, divide by 5: about 9 model calls, 12k output tokens and 1.7M total tokens. That is an average: Bon Appétit reused the Epicurious template, while Pinch of Yum and Taste of Home needed new structure handling.

Plan usage (PO, 13-OCT, from `/usage`): 5-hour window 5% → 16%; week 3% → 4%. So 5 domains used about 11% of a 5-hour window and about 1% of the week. The weekly reading has 1% resolution. At this rate one 5-hour window covers about 45 domains of this kind, and 3,305 domains would need roughly 7 weeks of the weekly cap; that is an extrapolation from one pilot.

Cache reads dominate the total: every model call re-reads the whole conversation. How Anthropic weights cache reads against the plan limit is not published. The `/usage` difference is the cost figure that counts.

## CC value review (30 pages)

Defects found and fixed in the final run:

- **Bon Appétit split fractions.** Amounts were held apart from their rows, giving "2 /3 cup", on 77 pages. Now joined.
- **Equipment as ingredients.** "Special Equipment" items were captured as ingredients on 12 Condé Nast pages. Now skipped.
- **Pinch of Yum image size.** The image was the 400px card thumbnail; `og:image` is full size and is now used.
- **Condé Nast nutrition block.** It was captured as ingredient rows on 6 pages in round 1. Found by the scorer, not the review; now excluded by container.

Open, not fixed:

- **BBC times** are bands ("less than 30 mins"), not durations. That is what the page shows.
- **BBC category** captures dietary tags ("Nut-free", "Vegan"), not category, cuisine or meal type. Those fields are not on BBC pages.
- **Epicurious and Bon Appétit tags** mix dish type, ingredient and diet in one list. Recorded as `recipe_category` without splitting.
- **Condé Nast image alt** is often machine text ("Image may contain Food Dessert Cake"): 31 Epicurious pages, 91 Bon Appétit.
- **Cat3 scoring is lenient.** A tag list counts as captured even when it is mixed. The Cat3 counts above overstate usable Cat3.
- **Confirmed absence** of author, servings and times relies on the JSON-LD also lacking them. For image credit it relies on a page-wide selector finding nothing.

## Limits

- All 5 domains carry JSON-LD on 98–99% of pages. JSON-LD made checking possible and cheap. This pilot does not show results on domains without JSON-LD, which is where checking is hardest.
- Three of the five templates share a platform. Bon Appétit reused the Epicurious template with one change, so the per-domain cost is lower than for a site with an unseen layout.
- Learning and test pages come from one saved crawl per domain. Older layouts in the same domain may differ.

## Files

- Code: `phase4/cc-templates/apply.py`, `score.py`, `inspect_page.py`, `probe.py`, `diff.py`.
- Templates: `phase4/cc-templates/templates/*.json`.
- Output per page:
  - `runs/<domain>-evaluation.jsonl`: the final run.
  - `runs/<domain>-evaluation-round1.jsonl`: round 1.
  - Scored CSVs: `runs/<domain>-evaluation-{round1,round2,final}-scored.csv`.
- Summaries: `runs/summary-evaluation-{round1,round2,final}.json`.

## Proposed next step

Run the same pilot on 5 domains from the `count-mismatch` file that carry no JSON-LD. That tests the case this pilot did not, and checks would rely on the stored count and the CC value review.
