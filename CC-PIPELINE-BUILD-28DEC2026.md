# Recipe pipeline build file (28 December 2026)

This is the build file of `recipe-pipeline`: v0.1, then v0.2, then v1. It holds every point of the spec of 21 December, `/Users/laura/GitHub-mini2025/recipe-pipeline/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, unchanged, with the state of the work added at each point.

**How to read it**

- Text without a mark is the spec, word for word, with all PO, CC and Cursor comments.
- A block that starts with "Build, 28 Dec." is new. **Adapted** says what was decided or found since the spec and now applies in its place. **Work done** says what exists today. **Backlog** names the items.
- A path without a leading `/` is in `/Users/laura/GitHub-mini2025/recipe-pipeline/`.
- Check: `venv/bin/python tools/build_file_check.py` shows that every line of the spec is here, in order, and that every backlog number and file named in the new blocks exists. Result: `docs/results/build-file-check.csv`.

**State on 28 December**

- **v0.1, done:** start state and tools; flow map; baseline; the loader in `recipes/loader.py`; the capture in `recipes/capture.py`; the leftover pass in `recipes/leftover.py`; the review lists in `recipes/build_to_classify.py` and `recipes/write_headings_csv.py`; the line writer in `recipes/ingredient_json_write.py`; the raw flag in `recipes/raw_flag.py`. Each of the six steps gave the same sample recipes, ready list and review lists as the baseline.
- **v0.1, open:** shared helpers; templates; download; unreached files; layout check; full check; clean up; code map; record. They are listed at 14.3.
- **v0.2:** not started.
- **v1:** not started. Nothing is added to the databases until v0.1 is accepted (PO, 28 December: "adding anything now will mess up the v0 counts").

**Where the commands are.** Every command of v0.1, with its bar, is in section 6 of `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md`.

**Backlog items added since the spec**

- v0.1 work: #654 (missing raw flag answer file), #655 to #658 (start blockers, decisions, docstrings, plan gaps), #659 (compare tool passes when a recipe is missing), #660 (old file names stored in recipe data), #661 (99 stored recipes that are not rebuilt), #663 (two commands of the plan), #673 (`legacy-hygiene` stops), #674 (two lines that differ only in the full check).
- Flow map: #664, #666, #669.
- Reading of ingredient lines, for v1: #667 (invisible character in front of an amount), #668 (comma behind a unit word), #686 (which of two equal food texts the line writer keeps changes from start to start; `tools/food_list_order.py`, `docs/results/food-list-order.csv`), ‼️ #687 (REMOVE IN v1, PO 28 December: the code that takes plural endings off food words; `docs/CC-PLURAL-ENDINGS-REVIEW-28DEC2026.md`).
- Data and running programs, after v0.1: #670 (publication date from the old database), #671 (what the old programs added since 21 December), #672 (restart download and template reading here).
- Added with this file, for points of the spec that had no item: #675 (deletions waiting for a go), #676 (the 223 pages), #677 (the 46 queued sites), #678 (language of new recipes), #679 (garnish and serving lines), #680 (food list of the method check), #681 (second reading), #682 (push list older than the templates), #683 (keep the method text), #684 (v0.2, the backlog move).
  - #676 and #682 exist as issues but are not on the board: the backlog tool stopped halfway (#591).
  - The four template files outside the templates folder are noted on #652, because the backlog stream has reached GitHub's limit of 100 items.

---

# Pipeline review, tested v0 and plan, v3 (21 December 2026)

For the PO, a senior architect and a code reviewer. This version replaces `Claude-PIPELINE-OPTIONS-REVIEW-v2-21DEC2026.md` and can be read without it.

v2 proposed a new repository. v3 reports on one that exists and was tested: `/Users/laura/GitHub-mini2025/recipe-pipeline`, called v0 below. It holds the current v15 pipeline from web address to push, with its own copy of every database. "v15" means the committed state of `recipe-global-database` on 21 December.

**Evidence.** Test scripts are in `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/`, results in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/` and `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/port/`. Evidence carried over from v2 is in `/Users/laura/GitHub-mini2025/recipe-global-database/ingredient-cleanup/pipeline-options-review-21DEC2026/` of this repository. Each claim names its check. A figure marked *projection* is calculated, not measured.

**What was not changed.** No database of the old repositories, no master list and no Supabase table was written. The live run uploaded 223 new recipe pages to the existing bucket folder `new/`.

## 1. Result

**v0 works and gives the same results as v15. The recommendation is to continue in v0, keep v15 behaviour for the first push, and decide each improvement separately.**

### In human terms

There is now one folder that takes a web address and makes a recipe out of it. It does not look into the old folders. All current recipes were made again in it, and compared with today's recipes line by line. Where they differ, the cause is known.

**Build, 28 Dec. Adapted:** `legacy-hygiene` is the one command that stops here, on a table that was not copied. **Work done:** the path runs in this repository; code is moving into the folders `recipes/`, `templates/` and `download/`, file by file. **Backlog:** #652, #673

### In product terms

- The recipes the app would receive differ from today's only as listed in section 4.2. Of the 778,429 English recipes, 44,035 have other lines. 3,578 are no longer ready, and 53,134 are ready for the first time (corrected 22 December, section 12.3).
- New recipes can follow the same path. Twelve known sites were visited, and two new sites were learned from start to finish.
- Up to 21 December nothing was improved. Since then, three changes asked for by the PO are in v0: the compound list is no longer read, the 18 October validation file is no longer read, and a rejected site is deleted from all databases (section 12.3). Other known weaknesses of v15 are copied on purpose and listed in section 7.
- **Build, 28 Dec. Work done:** v0.1 improves nothing either; it must give the same recipes as v0. Reading faults found on the way are v1 items. **Backlog:** #651, #667, #668

### In technical terms

v0 is a copy of the committed code. In the copied program files folder paths were changed (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/port_paths.py`, and the masters folder in four capture files). The changes made after the copy are listed per file in section 12.3. Added are two new programs (`/Users/laura/GitHub-mini2025/recipe-pipeline/pipeline/records.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/pipeline/raw_flag.py`) and three small extracts of large old databases. The two new programs replace steps that were started by hand. The old repositories were blocked by the operating system during the tests.

**Build, 28 Dec. Adapted:** the code is no longer a plain copy: v0.1 puts each step in one file. **Work done:** loader, capture, leftover pass, review lists, line writer and raw flag run from `recipes/`. **Backlog:** #652

## 2. The databases

This section details which databases are needed, what each is for, and who reads and writes it. The full list of readers and writers per table is `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/port/db-access.csv`. 

| database in v0 | size GB | rows in main table |
| --- | ---: | ---: |
| `crawl-new.db` | 10.3 | 2,179,448 |
| `pages-new.db` | 0.5 | 1,340,571 |
| `phase4.db` | 51.3 | 2,572,614 |
| `cc-templates.db` | 63.1 | 8,742,048 |
| `phase5.db` | 16.9 | 914,569 |
| `recipes.db` | 0.006 | 41,465 |
| `legacy-join.db` | 6.4 | 3,058,682 |
| `legacy-verify.db` | 0.5 | 2,123,259 |
| `legacy-hygiene.db` | 0.5 | 980,112 |
| `discovery.db` | 0.2 | 91,625 |
| `seed-bar.db` | 0.004 | 5 |
| `crawl.db` | 2.9 | 37,832 |
| `pages.db` | 1.9 | 3,927,006 |

**Build, 28 Dec. Adapted:** the old programs kept writing to the databases of `recipe-global-database` until 28 December. The copies here are those of 21 December (`docs/results/since-move-counts.csv`). **Work done:** none on the databases; v0.1 runs write no recipe to them. **Backlog:** #671

### 2.1 `crawl-new.db`: the reviewed sites and their addresses

**Role.** The only list of sites the pipeline may visit, and the state of every address on them. It is the starting point for all new recipes.

**Content.** 14,168 sites, of which 13,920 are open for download. 2,247 have been checked for new pages at least once. 934,113 addresses wait for download and 477,303 are uploaded (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/domain-review-counts.csv`).

**Written by.** The search for new addresses (`pipeline/refresh.py`), the queue step (`fetch/queue_s2_batch.py`), the download (`crawl/a6_fetch.py`, `pipeline/headless.py`), the upload (`crawl/a7_upload.py`), and the reject page.

**Rules.**

- One run at a time. A lock file next to the database enforces it.
- An address moves from `pending` to `fetched` to `uploaded`, or ends as `rejected`, `skipped` or `failed`.
- A site is checked again after 1, 2, 5, 7, 10 or 14 days, depending on how often it had something new. A quiet site is checked every 90 days.
- Sites with fewer than 50 pages, closed and rejected sites are not checked.
- A page is kept only if it is a recipe page in a language of tier 1 or 2. An undecided language keeps the page.
- **Build, 28 Dec. Adapted:** `crawl-new.db` here still lists as waiting 777,439 addresses that are finished in the old one (`docs/results/since-move-counts.csv`). The PO decided on 28 December that they are not brought over before v0.1 is accepted. **Work done:** none on the data. **Backlog:** #671, #672

### 2.2 `pages-new.db`: addresses found earlier

**Role.** A waiting room. It holds addresses from the first site scans. The queue step moves them into `crawl-new.db` in portions.

**State.** 792,174 already moved, 458,993 closed, 89,404 still waiting. It is needed until those are used up. The search for new addresses does not write to it.

**Build, 28 Dec. Work done:** none; no change since the spec.

### 2.3 `phase4.db`: one row per saved page

**Role.** The link between an address and its saved page file. Table `page` also keeps the recipe data the page carries in hidden form.

**Written by.** Registration only (`phase4/markup_census.py --add-new`). **Read by** the template step, the push list, the loader and the raw flag.

**Rule.** One row per address and origin: `srp` and `rgd` for the first two collections, `new` for this pipeline.

**Finding.** The file has 30 tables. The path reads `page`, `redirect` and `phrase_memory`. The others come from the first extraction with a local language model. They are kept in v0 because v15 has them, and can be dropped later.

**Build, 28 Dec. Adapted:** 530,491 pages of 1,459 sites are registered only in the old `phase4.db` (`docs/results/since-move-counts.csv`). They wait until v0.1 is accepted. **Work done:** none on the data. **Backlog:** #671; unused tables #652

### 2.4 `cc-templates.db`: templates and what they read

**Role.** The template of each site in all its versions, every run, and every value read from every page with its check result. It is the source of all recipe content.

**Written by.** `phase4/cc-templates/domain_run.py` for each run, and `phase4/cc-templates/kit.py` while a site is learned.

**Rules.**

- A run is never changed. A repeated site gets a new run, and the newest one counts.
- A template is accepted after its test pages pass.
- Every page gets a level, and the push list says whether it is good enough, with the reason if not.
- **Build, 28 Dec. Adapted:** 109 template runs exist only in the old database (`docs/results/since-move-counts.csv`). **Work done:** none on the data. **Backlog:** #671

### 2.5 `phase5.db`: the recipes

**Role.** The finished recipes, the reason for every page that did not become one, and the record of what was sent to Supabase.

**Written by.** `/Users/laura/GitHub-mini2025/recipe-pipeline/pipeline/records.py` in v0. In v15 this took several programs started by hand. The push writes only its own record (`pushed`, `push_dead`). PO dashboard for management of this pipeline has been lightly specced but is out of scope for this work. 

**Rules.**

- A recipe keeps its id for ever. A repeated run updates it under the same id.
- Two spellings of one address, such as with and without `www.`, are one recipe. The first in the push list currently wins (PO: TBD if this is what we want going forward). Recorded as #649. The other spelling is skipped as `merged spelling (P5-R36)`: 609 pages in v0 (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/legacy-db-use.csv`).
- A recipe is sent when it is English, every line is approved, and at most 30% of its lines are headings.
- A sent recipe is not sent twice.
- **Build, 28 Dec. Adapted:** 99 stored recipes are not in the list of recipes that are rebuilt; they stay stored and unused through v0.1 (PO, 26 December). **Work done:** rebuilt in full with v0 as the bar of v0.1: 912,691 recipes compared, 5 differ from the stored ones (`docs/results/v0.1-full-check-v0-differences.csv`). **Backlog:** #661, #674

### 2.6 `recipes.db`: approved food phrases

**Role.** The loader's amount reader looks up food phrases in it. The old file has 5.5 GB; v0 holds the five small tables that are read (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/slim_recipes_db.py`).

**Test.** 3,568 recipes gave the same result with the small file as with the full one.

PO: why do we need this? 

**Answer.** The loader uses two of its tables as its list of known food phrases: `ingredients` and `recipe_ingredients`, rows with status `approved` (`/Users/laura/GitHub-mini2025/recipe-pipeline/phase5/lines.py`, functions `load_phrases`, `app_foods`, `approved_foods`). The amount reader uses the list to find where the food starts in a line, for example to keep `whole milk` and `half-and-half` as one food.

- **Test without it.** With the masters in place of these tables, 909 of 242,477 English lines get another amount or unit (test of 22 December, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/phrases-vs-masters-lines.csv`, section 4.4, which also replaces the figure of 35 lines given on 21 December).
- **So** it is needed until the amount reader is corrected for these lines. That correction is step 3 of the plan (#647); after it, the masters can replace the file.
- **Build, 28 Dec. Adapted:** the PO has not confirmed the change to the masters only (see 13, item 3). **Work done:** the phrase tables are read by `recipes/loader.py` as before. **Backlog:** #647

### 2.7 `legacy-join.db` and `legacy-verify.db`: facts from the first collections

**Role.** Source name, publication date and address check of recipes collected before this pipeline. New recipes have no entry there. v0 holds only the columns that are read, taken from `join.db` and `verify.db`.

**They stay needed** as long as current recipes can be made again from their pages. PO: this is unclear. Why are they needed now? 

**Answer.** Each run that makes recipes reads them again, because a recipe is always made fresh from its page. Counts from `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/legacy_use.py`, file `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/legacy-db-use.csv`:

- `legacy-join.db`**, read by the loader (**`phase5/loader_v2.py`**).** 669,627 of the 914,569 recipes in v0 have a row there.
  - The row gives the source name: for 433,108 recipes it is another name than the site name.
  - The row also holds a publication date for 357,928 recipes. The loader takes it when the page itself gives none. How many recipes took their date from it was not counted.
  - The template step (`phase4/cc-templates/domain_run.py`) also reads the row: a page whose row says another language than English is not read.
- `legacy-verify.db`**, read by the loader and the template step.** It holds the address check of the first collections.
  - 12,736 pages are not made into a recipe because their status there is not `fetched` (reason `verify.db status`).
  - 697,880 addresses have a recorded redirect. The template step leaves out the ones that end at another address. How many of the 697,880 that is was not counted.
- **Without them**, read from the code and not tested by a run: the 433,108 source names would become site names, some dates would be missing, and the 12,736 pages would no longer be skipped. That changes results, so the files stay until a PO decision says otherwise.
- **Build, 28 Dec. Adapted:** the publication date is no longer wanted from this database (PO, 28 December). That changes stored recipes, so it is v1 work. The loader named here is now `recipes/loader.py`. **Work done:** none in the code. **Backlog:** #670

### 2.8 `legacy-hygiene.db`: addresses not to visit again

**Role.** 980,112 addresses known as dead or redirected, and 8 dead sites. The search for new addresses leaves them out. It was filled once from the old databases and is only read now. PO: describe use / need. What reads it / when / why? 

**Answer.** It is read by the find step, `/Users/laura/GitHub-mini2025/recipe-pipeline/pipeline/refresh.py`, each time a site's map is read for new addresses (step 1 of section 3).

- **Per address.** An address found in a site map is not queued if it is in the table `do_not_chase_url`. It holds 980,112 addresses: 500,986 redirected to a page that is gone, 398,381 that failed to download, 79,565 whose site name does not exist, and 1,180 unreachable.
- **Per site.** The 8 sites in the table `legacy_domain` are dead, and their maps are not read at all.
- **Why.** These addresses failed in the first collections. Without the file they would be queued and downloaded again on each run, and fail again. This is an inference from the code; it was not tested by a run without the file.
- Counts: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/legacy-db-use.csv`.
- **Build, 28 Dec. Work done:** the file is read by `pipeline refresh` as before. **Backlog:** the one-time command that made it stops here: #673

### 2.9 `discovery.db`: the first web-wide search

**Role.** The judgement on each site found by the first search. 41,232 were judged recipe sites, and 13,737 of them are in `crawl-new.db`.

**Correction to v2.** This file is not only an archive. The search for new addresses reads each site's known recipe paths from it, for example `/recipes/`. Without it, that filter is skipped without a message.

**Build, 28 Dec. Work done:** none; no change since the spec. **Backlog:** missing row in the database list: #648

### 2.10 `seed-bar.db`

**Role.** Remembers how far the site maps of starting sites were read. Used by the queue step only.

**Build, 28 Dec. Work done:** none; no change since the spec.

### 2.11 `crawl.db` and `pages.db`: the first download round

**Role.** Finished work. Only the reject page still uses them: the names of a site's files in the bucket are in `pages.db`. Without it a rejected site would leave its files there. v0 therefore holds both. PO: explain this in more detail. 

**Answer.** When the PO rejects a site, `/Users/laura/GitHub-mini2025/recipe-pipeline/common/reject_domains.py` deletes the site from every database and deletes its saved pages in the bucket. To find those bucket files it reads the column `gcs_html` of the table `pages` in `pages.db`: the file name of each page saved in the first download round. 2,277,053 pages of 24,634 sites have such a name (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/legacy-db-use.csv`, `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/legacy_use.py`).

- Without `pages.db`, a rejected site would leave its first-round files in the bucket.
- `crawl.db` holds the address list of that round (table `urls`). The reject program deletes the site's rows there, and no other step of the path reads it (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/port/db-access.csv`).
- Files of later rounds are in the bucket folder `new/` and are not in `pages.db`. That gap is in section 7.4 ("Reject page").
- **Build, 28 Dec. Work done:** none; no change since the spec. **Backlog:** #652

**Not carried into v0:** `join.db`, `verify.db` and the full `recipes.db`. Extracts replace them (2.6, 2.7).

### 2.12 What this means for the design

v2 proposed to join all inputs in one new file, `state/source.db`. **That is withdrawn.** Each database has one clear role, one or two writers, and already works. Another file would only be a further copy to keep in step. The remaining weak point is the CSV file between template and recipe (`pushable-pages.csv`). It is written by one program and read by one, and v0 keeps it.  `pushable-pages.csv` is the list of pages whose template result is good enough to become a recipe.

- **Creation.** `phase4/cc-headless/category_report.py` writes the whole file again, in about five minutes. It takes the newest run of each site in `cc-templates.db`. It does not run by itself, so it is started after templates were applied. Today's file has 1,115,116 pages, 947,141 of them good enough.
- **Content.** One row per page: site, address, run, result per check group, good enough yes or no, and the reason if not.
- **Use.** "Read by one" was wrong. The loader (`phase5/loader_v2.py`) and the recipe command (`/Users/laura/GitHub-mini2025/recipe-pipeline/pipeline/records.py`) read it. The PO dashboard counts from it.
- **Need.** The list is needed. The CSV form is not. Its weakness: a site applied after the file was written is missing or outdated in it, and nothing says so during a run.
- **Proposal.** Keep it for the first push. After that, write the same rows as a table in `cc-templates.db`, and let the recipe command stop when a site has a newer run than the list.
- **Build, 28 Dec. Adapted:** the loader named here is now `recipes/loader.py`. **Work done:** none. The full check and the sample use this file as it is. **Backlog:** #682

## 3. The path and its commands

The commands are in `/Users/laura/GitHub-mini2025/recipe-pipeline/README.md`.

1. **Find.** Reads the site maps of sites that are due and queues unknown addresses.
2. **Download and upload.** Keeps recipe pages only, stores them in the bucket folder `new/` and on this computer.
3. **Register.** One row per saved page in `phase4.db`. It is the last part of the download command.
4. **Learn.** A site without a template gets one from a Claude session. Two sites were learned for this test, as agreed (PO, 21 Dec).
5. **Apply.** The template reads every page of its site.
6. **Push list.** Lists which pages are good enough.
7. **Make recipes.** One command: load, read foods and amounts, write the line JSON, set the raw flag, save. It works on what is new, on named sites, on named addresses, or on all.
8. **Push.** Sends ready recipes to Supabase in batches.

A page that stops has its reason in the database of that step.

**Build, 28 Dec. Adapted:** "Make recipes" now starts `recipes/loader.py`, `recipes/capture.py` and `recipes/leftover.py`; the other parts still run from the old folders. **Work done:** each step is described with its charts in `docs/flow-map/`, starting at `docs/flow-map/00-pipeline.md`. **Backlog:** #652, #669

## 4. What was tested

### 4.1 Same code, same result

| check | compared | different |
| --- | ---: | ---: |
| recipes made by the v15 code and by v0, random sample (rerun 22 Dec) | 28,311 | 0 |
| recipes whose stored version differs, made again by the v15 code and by v0 | 59,927 | 0 |
| recipes with several address spellings, all columns except line counts | 556 | 0 |
| pages read with a template, v15 code and v0 (rerun 22 Dec) | 2,938 | 0 |
| pages judged at download, v15 code and v0 (rerun 22 Dec) | 3,000 | 0 |
| recipes made in a fresh clone of the repository and in v0 (rerun 22 Dec) | 1,447 | 0 |
| review lists written into the masters (rerun 22 Dec) | 5 | 0 |
| recipes sent to a local Postgres, rejected | 746,612 | 0 |

The rows marked "rerun 22 Dec" were run again on 22 December, each with its file in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/` of v0 (section 12.3).

**The push.** The unchanged push program sent all 746,612 recipes that were ready at that time to an empty Postgres 14 database on this computer.

- All were inserted and none was rejected. The database is 4.3 GB. With batches of 250,000 it takes about 40 minutes here; Supabase will be slower.
- It was stopped once and started again. No recipe was sent twice by that.
- Every pushed row was then compared with `phase5.db` (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/compare_push.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/push-compared.csv`). The only differences are the time stamps the push sets itself and the non-Latin letters it removes on purpose, for example in 578 recipe names and 976 ingredient lists.
- Two defects appeared: broken links, and a push that does not end by itself (section 7.3).

**Tests.** 1,277 automated tests (9 more skipped) and four ingredient test scripts pass inside v0, on 22 December both with `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/run_tests.sh` (about 75 seconds) and with Cursor's single command (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/test-log-22DEC2026.txt`). Three one-time tests of finished work were left out (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/port/left-out.txt`).

**Build, 28 Dec. Adapted:** the figure 28,567 is replaced by 28,311. From here on v0 is the reference, not v15. **Work done:** the same checks now guard v0.1. Sample baseline: 29,257 addresses, 28,311 recipes, 23,370 ready, 4,941 held (`docs/results/v0.1-baseline-run.csv`). Tests: 1,420 passed, 9 skipped after the capture move (`docs/results/v0.1-tests-capture.csv`). **Backlog:** #648

### 4.2 All current recipes made again

Every page of the push list was made into a recipe again, in v0, from the saved page and its template result. The result was compared with the recipe stored in the old `phase5.db`, line by line (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/full_check.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/rebuild-totals.csv`).

| | recipes |
| --- | ---: |
| English recipes stored before | 776,551 |
| of these: ingredients byte-identical | 732,512 |
| of these: at least one line differs | 44,039 |
| other languages, stored before | 15,831 |
| recipes made for the first time | 117,294 |

**The differences come from the age of the stored recipes, not from v0.** All 59,927 recipes with any difference were made again with the v15 code as well. v15 and v0 gave the same result for every one, in all 847,005 lines (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/old-code-and-v0-same-recipes.csv`). The stored rows were loaded mainly in October, and a later change of code or push list does not update them.

**What differs in the 44,039 English recipes** (8.3 million lines compared):

- 68,532 lines are added, almost all headings such as `Filling:` and `For the sauce:`. The October loader dropped them. PO: so to be clear: this is because of better heading identification? 

  **Answer: no.** The test of which line is a heading is the same (`phase5/line_heading.py`, function `is_heading`). What changed is what happens to such a line.
  - Until 11 November, the loader left a heading line out of the ingredient list.
  - Since 11 November (commit f2859edc6 in `/Users/laura/GitHub-mini2025/recipe-global-database`, plan v7 5.8.2 row 2 (a)), the line stays in its place and is marked as a heading.
  - The stored recipes were loaded before that change, mainly in October. The rebuild uses the current loader, so the headings are back.
- 1,097 lines with a food or an object are added, for example `1 teaspoon butter to grease loaf pan` and `Equipment: an adjustable-blade slicer`. The October loader took them for headings.
- 10,682 lines have the same text and other values (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/changed_values.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/changed-values.csv`): PO this file does not show the changes so is useless. 

  **Answer.** A new file shows each change: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/changed-values-lines.csv` (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/line_detail.py`). One row per changed key of each of the 10,682 lines: address, site, recipe name, line position, printed line, the key, the stored value and the v0 value. 27,283 keys changed in all; most often `phrase` (7,195), `raw_clean` (5,162), `quantity` (2,366) and `unit` (1,941). Examples:
  - `Chicken-1kg, cleaned and cut in to pieces` (`baileyfarmsinc.com`): `quantity` empty → `1`.
  - `6 (20g / 0.7oz) garlic cloves, minced` (`3catsfoodie.com`): `master_food` `garlic minced` → `garlic`.
  - The summary file `changed-values.csv` stays as it is.
  - 8,156 keep amount and food; the cleaned wording or another key changed;
  - 2,291 gained an amount, for example `– ½ tsp salt`;
  - 180 keep the amount and have another food or master food;
  - 39 lost an amount, for example `⅓ cup (80ml / 2.7floz) thickened / heavy cream`;
  - 16 have another amount, mostly a full range (`½ cup – ¾ cup`) in place of its first number.
- 156 lines exist only in the stored recipe. 149 are in 13 Epicurious recipes, see 7.1. Six of the seven others are the same line in both, stored with a stray space (`50g Cornflake s`).
- 75 recipes have another source name and 13 of them other authors. In October these Epicurious and Bon Appétit pages were read with the template of the other site.
- 21 recipes have another raw flag. All 21 also have changed ingredient lines. PO: does this v0 use the is_raw work of the last week? or is that not included? this is critical.

  **Answer: yes, it is included.** v0 uses the final rule of 18 December, with the master lists of that work (`/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters/helper-files/IS-RAW-FOOD-CODES.csv`, `/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters/helper-files/IS-RAW-TITLE-CODES.csv`, `/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters/helper-files/IS-RAW-WORDS.csv`, `/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters/helper-files/IS-RAW-CUP-WEIGHTS.csv`).
  - **Same code.** Of the 14 raw flag files in v0, 12 are identical to the approved ones. The other two differ only in the folder path of the master lists.
  - **Same values.** The stored database holds the 45,317 "raw" recipes of the approved result. All 778,429 English recipes stored before were compared (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/raw_flag_compare.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/raw-flag-compared.csv`): 778,408 have the same flag, 21 another one.
  - **The 21.** 11 went from raw to not raw, 7 from not raw to raw, 3 from empty to not raw. Their ingredient lines changed in the rebuild, and the same rule then gives another answer.
  - **New recipes** were flagged with the same rule. What is still missing for them is in section 7.2.

**In the 15,831 recipes in other languages** almost every line differs, because v15 no longer reads non English recipes. They are not pushed.

**Database after the rebuild** (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/check_rebuild.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/rebuild-check.csv`): every earlier recipe is there with its id and first date, no address is stored twice, and every page of the push list is a recipe, another spelling of one, or skipped with a reason. PO: where is this doc? 

**Answer.** `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/rebuild-check.csv`, committed in v0 on 21 December (commit bbc3a3a). The same applies to all result files: see the answer on `changed-values.csv` above. PO: this is a summary only, not a list of " every earlier recipe" or of "every page of the push list is a recipe". it cannot be used for verification. 

**Answer.** Lists per recipe and per page now exist (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/recipes_old_vs_v0.py`, read-only on both databases). The full lists are too large for git, so they are on this computer only, in `/Users/laura/GitHub-mini2025/recipe-pipeline/reports/review-v3-22DEC2026/`:

- `/Users/laura/GitHub-mini2025/recipe-pipeline/reports/review-v3-22DEC2026/recipes-stored-vs-v0.csv`: one row for each of the 914,569 recipes. It gives the stored and v0 id, first date and language, and "same id" and "same first date". It also gives ready yes or no with the reason, and the six line counts on both sides.
- `/Users/laura/GitHub-mini2025/recipe-pipeline/reports/review-v3-22DEC2026/push-list-pages-outcome-good-enough.csv`: one row for each of the 947,141 good-enough pages of the push list, with its outcome in v0. That is a recipe (914,382), another spelling of a recipe (658, with the recipe's address), or skipped with the reason (32,101). No page is without a recipe or reason.
- `/Users/laura/GitHub-mini2025/recipe-pipeline/reports/review-v3-22DEC2026/push-list-pages-outcome-not-good-enough.csv`: the other 167,975 pages, with the push list's reason.

Committed, to check against these:

- `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/recipes-stored-vs-v0-by-site.csv`: the same counts per site, with a total row. All 794,260 stored recipes are kept with the same id and first date; none is missing.
- `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/rebuild-check-exceptions.csv`: every recipe or page that fails a check (missing, other id, other first date, id used twice, page without recipe or reason). It has no rows: no check fails.

**Effect on the push** (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/ready_compare.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/ready-to-push.csv`). Ready means the push program's own test. PO: where is this doc? 

**Answer.** `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/ready-to-push.csv`, committed in v0 on 21 December (commit 5b35528). PO: this is also summary doc only and cannot be used for verification. 

**Answer.** `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/ready-changes-recipes.csv` lists every recipe whose ready result differs, 56,824 rows. That is 3,578 no longer ready, 112 newly ready that were stored before, and 53,134 newly ready new recipes. Each row has both reasons and both sets of line counts. The ready result of every recipe, changed or not, is in `/Users/laura/GitHub-mini2025/recipe-pipeline/reports/review-v3-22DEC2026/recipes-stored-vs-v0.csv`. Both come from the push program's own test (`phase5/push_supabase.py`, function `ready`), run on the stored database and on v0.

| | recipes |
| --- | ---: |
| ready in the old database | 697,365 |
| ready in v0, with the new pages of section 4.3 | 747,033 |
| ready in both | 693,787 |
| no longer ready | 3,578 |
| newly ready, stored before | 112 |
| newly ready, made for the first time | 53,134 |

Of the 3,578, 2,490 now have more than 30% headings because the dropped headings are back. 1,088 have a line that is not approved. The list with reasons is `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-longer-ready.csv`. This is a PO decision (section 10). PO: where is this doc? 

**Answer.** `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-longer-ready.csv`, 3,578 rows, committed in v0 on 21 December (commit 5b35528). PO: this does not show the changes so is difficult to interpret, also difficult to understand how high-quzality recipes from [cooking.nytimes.com](http://nytimes.com) now end up with "not every ingredient line approved" - bring in columns that show lines that were approved before, lines heading lines, etc. This needs to be actionable data. 

**Answer.** Two new files (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/line_detail.py`):

- `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-longer-ready-recipes.csv`: one row per recipe, with the stored and the v0 line counts (total, approved, heading), the heading share in both, how many lines are only in v0, only in the stored version, or have another state, and the text and state of every v0 line that is not approved.
- `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-longer-ready-lines.csv`: every line of the 3,578 recipes in both versions (47,313 rows): position, printed line, stored and v0 state, heading mark, food.

**Why the cooking.nytimes.com recipes are held.** The lines that are not approved are lines the stored recipe did not have at all. In the 1,088 recipes held for "not every ingredient line approved", 1,200 such lines are new in v0: 607 `unknown` and 593 `pending`. Only 17 lines went from `approved` to `unknown`.

- On cooking.nytimes.com they are lines that name an object next to the food, for example `6 tablespoons olive oil, plus oil for greasing the baking sheet and mixing bowl` and `½ small red onion, finely diced, soaked in cold water for five minutes, drained, rinsed and dried on paper towels`. 23 recipes of the site are held, each for exactly one such line, new in v0 and `pending`.
- The stored recipe did not have the line; v0 has it and the food reader left it `pending`. Why the October loader left it out was not traced: today's heading test (`phase5/line_heading.py`, column `is_heading today` in the lines file) calls none of the 23 lines a heading, and 477 of the other 1,177 new lines. Why the food reader leaves the line pending was not traced either. That the object words (`paper towels`, `baking sheet`) cause the pending state is an inference; reading these 1,200 lines through the food reader with the object words removed would settle it.
- So the recipe was not better before: one printed line was missing from it.

**Build, 28 Dec. Adapted:** lines with text after a comma, such as `rinsed and drained`, are now listed: `tools/comma_tails.py` writes 363,144 different texts, counts in `docs/results/comma-tails-totals.csv`. **Work done:** none needed; these are results of 21 and 22 December. **Backlog:** #651, #643

### 4.3 New pages

- **Search:** one site that was due gave 28 new addresses.
- **Download:** 12 known sites, 352 addresses and 150 pages through a hidden browser. 223 recipe pages were uploaded and none failed. One site went to PO review.
- **Learning:** `thenovicechefblog.com` (814 pages) and `laurafuentes.com` (820 pages) were learned without an error. 739 and 803 of their pages are good enough. PO: define "good enough" 

  **Answer.** A page is good enough when it passes two groups of checks (`phase4/cc-headless/category_report.py`):
  - **Name, ingredient lines and image** are found and pass their checks.
  - **Author, servings and photo credit** are found, or the check accepts that the page does not have them. Every author named in the page's hidden data and visible on the page must be among those read.

  Times, category, cuisine and image description do not hold a page back. Passing means the program's checks passed, not that a person read the page.
- **New recipes:** 1,542 recipes were made from the two new sites in 66 seconds. The same command run again changed none of them. `records --new` then made the 1,473 other pages that sites read again since 11 December had brought. After it, no page of the push list is without a recipe or a reason.
- PO: why does note in chat say "**New recipes:** 120,309 were made for the first time, including two newly learned sites." but this says only 1542 were?

  **Answer.** Both are right; 120,309 is the total and 1,542 is one part of it. The text above gave only the parts:
  - 117,294 from pages that were already saved and read by a template, but never made into recipes because the last load was in October;
  - 1,542 from the two sites learned today;
  - 1,473 from sites whose template was applied again since 11 December.

**Build, 28 Dec. Adapted:** the 223 downloaded pages are still not recipes. **Work done:** none. **Backlog:** #676

### 4.4 No hidden dependence on the old folders

During the tests the operating system refused access to both old repositories. That alone was not enough. Many v15 steps skip a missing file without a message, so v0 could give a slightly different result and nothing would show it. Five such files were found and added:

- `discovery.db`, read by the search for new addresses;
- `input/b4-snapshot/ingredients.csv`, read while templates are applied;  PO: why is this being read if the rule is ingredients come from master files only? 

  **Answer.** No food name in a recipe comes from this file. It serves the check that a template read the full ingredient list (`phase4/cc-templates/checks.py`): if the method says "add the flour" and the list has no flour, the page fails.
  - The rule "masters only" therefore holds for foods. It does not yet hold for this check, which uses an older list of 1,635 words, together with `input/food-lists/ingredients-master.csv` (1,135 rows; see the answer below); 1,386 of the 1,635 are also a food in the masters (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/word-lists-in-masters.csv`).
  - Reading the masters here would be cleaner. It changes which pages pass and needs an edit of `checks.py`, which is protected. Proposal: after the first push. PO: we need to understand this check (afaik foods listed in method) as well as how the cat1 and cat2 classifications are used (if they still are)

    **Answer.** Correct: the check compares the foods named in the method with the ingredient lines. The description above was not exact. PO: when / where are foods in the method captured? That is not described anywhere. 

    **Answer.** The foods of the method are found when a template is applied to a page, by `/Users/laura/GitHub-mini2025/recipe-pipeline/phase4/cc-templates/checks.py`, function `run`. They are not stored as a recipe field; only the result of the check is stored, per page, in `cc-templates.db` (table `page`, column `checks_json`).
    - **The method text** comes from the first source that has one: the template's method field; else the page's hidden recipe data (JSON-LD `recipeInstructions`); else the prose lines after the ingredient list on the page. The source is stored as `method_source`.
    - **The foods in it** are the words of a food dictionary found in that text, longest first (function `foods`). The dictionary is two files: `/Users/laura/GitHub-mini2025/recipe-pipeline/input/b4-snapshot/ingredients.csv` (1,635 rows) and `/Users/laura/GitHub-mini2025/recipe-pipeline/input/food-lists/ingredients-master.csv` (1,135 rows).
    - **The comparison** (function `method_unlisted`) goes sentence by sentence, skips the cases listed below, and keeps each food that is in no ingredient row. Stored as `method_unlisted`.
    - **Example.** `https://sweetfreedom.co.uk/blogs/recipes/3-ingredient-chocolate-cookies`: the method comes from the page text and names `egg`. The three rows read are `270g almond flour`, `1/2 tsp baking powder` and `130g Sweet Freedom CHOC SHOT`. The page prints a line with an amount and egg that no row matches, so the page is held (`method_unlisted_beyond_seasoning: ["egg"]`).
    - **When a page fails.** A food is in the method but not in the lines the template read, and the page prints it in a line with an amount. That means the template missed an ingredient. If the page prints no such line, the site forgot it, and the page passes.
    - **What is ignored.** Salt and pepper, fat for the pan, garnish, serving suggestions, optional foods, and things made in the method such as "the sauce".
    - **Effect.** Of 1,115,116 pages, 17,316 are held back by this check alone (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/page-check-failures.csv`). PO: this gives no detail per line and is not enough to serve as a data-based validation of the work. 

      **Answer.** Two files now list every held page with its check values (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/page_check_detail.py`):
      - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/page-check-method-pages.csv`: the 17,316 pages held by the method check alone. Per page: where the method came from, the foods that hold the page, all method foods not in the rows, and every ingredient row the template read. Example: `https://bonappetit.com/recipe/roast-cod-with-chorizo-crisp`, method from JSON-LD, held for `breadcrumbs`; the 13 rows are in the file.
      - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/page-check-other-pages.csv`: the 88,269 pages held for another check, with each check value (ingredients, list end, method, name, image).
      - The summary `page-check-failures.csv` stays as it is.
    - **The two groups are still used.** Name, ingredient lines and image are called `cat1` in the code. Author, servings and photo credit are `cat2`. A page goes on the push list only if both pass. The repair of templates also uses them to choose which sites to work on. The loader does not look at them, only at the result "good enough".
    - **Proposal.** Keep the check, and let it read the foods from the masters in place of the old list.
- `/Users/laura/GitHub-mini2025/recipe-global-database/reports/phase4/cc-templates/validation-sample-18oct/items.csv`, read for the push list; PO: explain how and why this is used / needed? 

  **Answer.** It holds the pages a reader judged right or wrong on 18 October. The push list program only uses it for the column "Validated correct" in its summary, `category-report.md`. It does not decide about any page. It is needed only because the program stops at that point without it, after the push list is written. The column can be dropped, and the file with it. PO: this use needs to be removed from the pipeline. 

  **Answer.** Removed from v0, and the file with it. The push list was made again without it: all 1,115,116 rows are the same.
- `/Users/laura/GitHub-mini2025/recipe-global-database/phase5/foods/compounds-added.txt`, 938 compound foods read by the loader. Without it, one of 4,346 compared recipes had another amount; PO: where is this file? we only see /recipe-global-database/reports/phase5/food-lists/compounds-added.csv. what is this file and how is it used? 

  **Answer.** Full path: `/Users/laura/GitHub-mini2025/recipe-global-database/phase5/foods/compounds-added.txt`, with the same path in `recipe-pipeline`. The CSV named in the comment is the review copy of the same list: all 934 foods in the CSV are among the 938 in the text file.
  - **What it is.** Names of more than one word, such as `canned pumpkin puree` and `matcha powder`, added in October by a rule.
  - **Use today.** Not for foods; that ended with the PO ruling of 6 December. Only the loader's older amount reader still looks into it, to see where the amount ends and the food begins. The amount it reads is used when the newer reader finds none.
  - **Need.** Low. 686 of the 938 are in the masters. The way out is one amount reader that uses the masters only. Then this file, `recipes.db` and the table `phrase_memory` are no longer read. Proposal: after the first push, compared on all recipes.
  - PO: why is loader_v2 using this? this should not be the case. Has the code been tested without the call to this file?

    **Answer.** It should not, and in v0 it no longer does. The call was left over: the ruling of 6 December was carried out in the newer food reader, but not in the older amount reader inside the loader.
    - **Tested without it.** 24,000 random pages were made into 23,134 recipes with and without the file. All 246,266 lines are the same. All tests pass.
    - **Still used by the loader:** the food phrases in `recipes.db` and in the table `phrase_memory`. Replaced by the masters, lines change in amount, unit or food (corrected figure in the answer below). So this needs a correction of the amount reader first. It is in step 3 of the plan (#647). PO: explain with a very clear example how food phrases in `recipes.db` and in the table `phrase_memory`are used, what the 35 lines are and why they get worse. Why are the quanties not being captured in these cases? This does not make sense. And what are the the 246,266 lines? 

      **Answer, with a correction.** The figure of 35 lines came from a script that was not saved, so it could not be checked. The test was written again as `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/phrases_vs_masters.py` and run on 22 December. Its result replaces the 35: **909 of 242,477 English lines change**. Every one is in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/phrases-vs-masters-lines.csv`, counts in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/phrases-vs-masters-counts.csv`. The file `loader-masters-only-changed-lines.csv` of 21 December is replaced by it.
      - **What the lines are.** All ingredient lines of the English recipes that v0 holds for the 24,000 random addresses of the compound test (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/sample-24000-addresses.txt`). The 246,266 of 21 December were the lines of the 23,134 recipes made in that test, all languages; the new count takes English recipes only.
      - **How the phrases are used.** The loader reads each line with `phase5/loader_v2.py` `read_line` and stores amount and unit. The food is not taken from this step: the capture step fills it later from the masters. To split a line into amount, unit and the rest, the reader looks the rest up among known food phrases (`/Users/laura/GitHub-mini2025/recipe-pipeline/phase5/lines.py`, functions `parse`, `known_as`, `lookup_clean`). The known phrases are the approved rows of `recipes.db` (tables `ingredients` and `recipe_ingredients`) and the table `phrase_memory`: 52,606 phrases.
      - **Example, unit.** `2 Bay leaves`. Today: amount `2`, no unit. With the masters only: amount `2`, unit `leaves`, because the masters know `bay` as a food and `leaves` is then read as the unit. 887 of the 909 changes are of this kind (`leaves`, `leaf`, `fillets`, `pods`, `sprigs`, `slices`).
      - **Example, amount.** `1 cup mayonaisse`, spelled so on the page. Today: `1 cup`. With the masters only: no amount and no unit. 14 lines lose their amount this way, for example `1 ½ teaspoons of cornstartch` and `2 slice`; 8 gain one, for example `1 tsp doubajiang`.
      - **Why amounts get lost.** Read from the code, not yet traced line by line: when no step of the reader accepts the rest of the line, the line is left without a reading, and the amount goes with it. Which step accepts `mayonaisse` today was not traced. The correction planned in #647 is to read the amount first, whatever the food; a test of that on these 909 lines settles it.
- `all-recipe-words.csv`, read by the language check at download. Without it, 3 of 3,000 pages got another language label, and no keep or refuse decision changed. PO: what is this file and how is it used? isnt this all now in masters?

  **Answer.** Full path: `/Users/laura/GitHub-mini2025/recipe-global-database/all-recipe-words.csv`, with the same path in `recipe-pipeline`. It is a language list, not a food list: 2,098 words, each with the languages it occurs in, for example `kosher salt` for English and `minutes` for English and French.

- **Use.** When a page is downloaded, its ingredient lines are compared with these words to help decide its language. No food is read with it.
- **In the masters?** Only partly: 548 of the 2,098 words. The masters have foods without a language, so they cannot replace it.
- PO: critical backog TODO.

  **Answer.** Recorded as a critical backlog item (#646): the language words move into a master helper file with a language per word, are cleaned there, and the download reads that file.

A tracer now notes every file a step looks for and does not find (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/trace/`). It was tested by removing a file, which it reported. Traced so far: making recipes, the push list, applying templates, the download gate, the status commands, redirects, the full-size push, and all tests. Not traced: a live download and a learning session.

**Build, 28 Dec. Adapted:** a missing file still gives no message. The answer file of the raw flag is also missing here (#654). **Work done:** a second trace was added, which lists every file a step opens (`tools/trace/run_traced.py`, `docs/results/v0.1-trace-files.csv`). **Backlog:** #644, #646, #647, #654, #680

### 4.5 Errors in v0 found and corrected by these tests

- **Spellings split.** The addresses are divided over eight copies of the program. Two spellings of one recipe could land in different copies, and the last one to finish won. 556 recipes were at risk; for BBC recipes the address check was lost. All spellings now stay together, in list order, as in v15.
- `records --new` **repeated work.** It took up 946 pages again that are stored under another spelling. Corrected; no recipe had changed.
- **Missing page row.** Two hindustantimes.com recipes have no row in `phase4.db`. v15 sets them to "not raw" without a message. v0 stopped. It now does as v15 does and names them.
- **Address with a space.** One address on the push list ends with a space. The loader leaves it out without a message. v0 now records every address that comes back neither as recipe nor as skipped.
- **Check before the push.** `pre_push_check.py` was not in v0, because it lies under `backlog-issues/` in the old repository. It was added and tested on an empty local database.
- **Files hidden from git.** `.gitignore` left out files the pipeline reads, among them the list of address spellings. They are now in git. A fresh clone passes all tests. What git cannot hold is listed in `README.md`.
- **Missing page files.** Pages that are not good enough to push were first left out of v0, which stopped the template step for some sites. PO: what does this mean? is this the same as v15 or is this a new problem? 

  **Answer.** It was an error in copying to v0, not a v15 problem, and it is corrected. v15 has all saved pages. For v0, at first only the pages that are good enough to push were copied. The template step also opens the others and stopped when a file was not there. They were then added.

**Build, 28 Dec. Work done:** none needed; all corrected in v0.

## 5. What v0 does not show yet

- **Registration of new pages.** The safety hook of this Claude Code session (`/Users/laura/GitHub-mini2025/recipe-global-database/.claude/hooks/guard.sh`) refuses the page scan command, so the run of 21 December was started with `--no-register` (corrected 22 December). The 223 new pages therefore wait. The PO can run it. The step itself is the unchanged v15 program. PO: unclear. chat says "**New recipes:** 120,309 were made for the first time"  

  **Answer.** These are two different groups, without overlap:
  - **120,309 recipes** come from pages that were already saved and registered. They are finished in v0.
  - **223 pages** were downloaded today. They are in the bucket and on this computer, but have no row in `phase4.db` yet, so they are not recipes and not among the 120,309. After registration they need a template result, the push list and the recipe command, like any new page.
- **Build, 28 Dec. Adapted:** the hook named here does not exist in this repository (12.2, item 6). **Work done:** not run. **Backlog:** #676
- **The push to Supabase.** Tested in full size on a local Postgres only (section 4.1).
- **Build, 28 Dec. Adapted:** the live push is not part of v0 or v0.1. **Work done:** not run. **Backlog:** #641, #207
- `legacy-hygiene`**.** This one-time import from the old databases cannot run in v0. Its result is included. PO: unlcear. what does this mean? what is the point? 

  **Answer.** It is a command that ran once, in the old repository. It collected the 980,112 addresses known as dead or redirected, so that the search does not visit them again. The result is in v0 and is used. The command itself needs the old databases, so it cannot run again in v0, and it does not have to. Nothing is open here. It is listed only because it is the one v15 command that does not work in v0; it can be removed. PO: what can be removed? the db? 

  **Answer.** Only the command. The database stays: the search reads it to leave out the 980,112 addresses.
- **Build, 28 Dec. Work done:** run in `docs/results/v0.1-command-traces.csv`: it stops on a missing table. **Backlog:** #673
- **Rejecting a site.** The preview for `gojifitness.com` lists the same 68 bucket files and the same rows as the old page. The rejection itself was not run, because it deletes files in the bucket. PO : what does this mean? are sites that have been rejected still rejected in v0? what is the point? 

  **Answer: yes, rejected sites are still rejected in v0.**
  - The reject list is the same file: 67 sites in both repositories. 36 of them are in `crawl-new.db`, all with status rejected. The other 31 are not in it. So none can be downloaded.
  - The recipe command skipped 21,350 pages because of the reject lists.
  - **The point of the line above** is the button that rejects a further site. It deletes files in the bucket, so only its preview was tested.
  - **Found while checking.** `adorit.online` was rejected on 13 December, but its 1,747 recipes made in October and November are still in `phase5.db`, in v15 and in v0. None is ready to push, because their lines do not pass. The push itself does not look at the reject list. Proposal: it should (#644).
  - PO: still totally unclear.

    **Answer.** In short: a rejected site stays rejected in v0. Its pages are not made into recipes.
    - **How a site is rejected.** On the reject page it is first added to the list, and no page of it becomes a recipe from then on. The button "Delete selected domains" then deletes its rows and files.
    - **66 of the 67 sites** went through both parts.
    - `**adorit.online**` is on the list, but was not deleted (status `pending` in `input/rejected-domains.csv`). Its 1,747 earlier recipes are therefore still stored, none of them ready to push. The button removes them.
    - **Not tested in v0:** the button on a real site, because it deletes. The program behind it was tested on small test databases.
- **Build, 28 Dec. Work done:** not run; it deletes. **Backlog:** #675, #567
- **Long unattended running.** The longest single run was the rebuild of all recipes, 1 hour 50 minutes.
- **Build, 28 Dec. Adapted:** the two programs that ran unattended in the old repository were switched off on 28 December; they are to be started again here later (PO). **Work done:** longest run since: the full check, 6,098 seconds (`docs/results/v0.1-baseline-run.csv`). **Backlog:** #672
- **Two Python versions.** The template steps need the system's Python 3.9, because seven templates contain a search pattern that Python 3.11 and later refuse. PO: is this best practice? 

  **Answer: no.** One Python version is best practice, and Python 3.9 no longer gets security updates. v0 keeps two only to give the same results as v15.
  - **Cause.** Seven templates have a setting in the middle of a search pattern: `(?i)`, ignore capitals, and in `seward.coop` `(?s)`, a dot also matches a line end. Newer versions accept it only at the start. The sites are `peninsula717.com`, `lkfitness.co.za`, `motivation.ie`, `seward.coop`, `glutenfreeforthefamily.com`, `fitmomjourney.com` and `doughp.com`.
  - **Correction.** Move the setting to the start in these seven, read all pages of the seven sites again, and compare. This is step 12 of the plan.
- **Build, 28 Dec. Work done:** none; v0.1 keeps both versions, so that results stay the same. **Backlog:** #644

## 6. The three earlier plans

Compared in v2: `CC-RECIPE-DOMAIN-URL-DB-FLOW-v2-20DEC2026.md` (the CC flow), `CURSOR-RECIPE-DOMAIN-URL-DB-FLOW-PLAN-20DEC2026.md` (the Cursor plan) and `CURSOR-RECIPE-DOMAIN-URL-DB-FLOW-PLAN-ALTERNATIVE-20DEC2026.md` (the Cursor alternative).

- **The CC flow** has the right run order and warns correctly against starting from a finished file. It repairs one situation in the old repository and is not an architecture. Its risk of creating a recipe twice when the list is divided is real: it is the first error in section 4.5.
- **The Cursor plan** has the right aim, one path without old databases. It changes the amount reader before the path stands, and on 20 December that lost 610 of 54,025 foods.
- **The Cursor alternative** has the best order: one path first, then current recipes, then new ones, then improvements. It stays in the old repository and leaves out the raw flag and the push.

v0 follows the order of the Cursor alternative, in a new repository, with the raw flag and the push included. None of the three had a check against the printed line. That check is in section 7.1.

**Build, 28 Dec. Work done:** none needed.

## 7. Known weaknesses of v15, copied into v0

None of these is corrected in v0. Each needs a PO decision, and each changes results. The order is by effect on the app.

### 7.1 Ingredient lines

**Foods without an amount (#625).** The ruling stands: a line without quantity or unit is a heading (PO, 13 and 21 Dec). Single foods can be treated when the PO names them.

- 498 of 23,601 push-ready sample recipes (2.1%) have a wheat, sugar, junk or alcohol food stored as heading and no other food of that group. The app's labelling cannot see it (`/Users/laura/GitHub-mini2025/recipe-global-database/ingredient-cleanup/pipeline-options-review-21DEC2026/results/global-avoid-named-food-candidates.csv`). PO: where is this file? 

  **Answer.** `/Users/laura/GitHub-mini2025/recipe-global-database/ingredient-cleanup/pipeline-options-review-21DEC2026/results/global-avoid-named-food-candidates.csv`. The garnish list named below is in the same folder. PO: file is useless in this format; we need to see the actual raw strings with up to 3 examples. 

  **Answer.** New file with the printed lines, up to three per food: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-amount-foods-with-printed-lines.csv`. It has 168 foods with their group and the number of ready recipes, counted over all recipes. Foods found in only one recipe are left out. Examples: `Cooking spray` (2,031 recipes), `Powdered Sugar` (555), `All-purpose flour (for surface)` (75).
- Cooking spray accounts for 122 of the 498. Sugar, flour and all-purpose flour follow with up to 37.
- Outside these groups: oil and cooking spray, 1,705 lines in 1,186 recipes; salt and pepper wordings such as `Salt as per taste`, 682 lines in 428 recipes.
- A general rule would be wrong. Of 70 bare lines read, about five were titles, such as `Ranch Dipping Sauce`.
- **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #625

**Printed amount cut off by the template (#642).** Some pages show the amount in its own box, and the site's template reads only the text next to it. `1/3 cup whole milk` is then stored as `/3 cup whole milk`, and `1 1/2 pounds ground beef` as `1/2 pounds ground beef`. Here the printed line itself is wrong, not only the amount, so the app would show it.

- The page's hidden recipe data has the full line, so it can be checked. Of 581,445 English recipes with such data, 2,041 have at least one cut amount, and 1,558 of these are ready to push (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/cut_amounts.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/cut-amounts.csv`).

  Every cut line, with the full line from the page's hidden data, is in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/cut-amounts-lines.csv` (10,678 lines, 22 December; one recipe more than on 21 December: 2,042, of which 1,558 are ready). Some rows show hidden data that differs from the page, for example `0 Oil or Ghee` on `abplive.com`. Those rows are not cut amounts.
- `epicurious.com` has 818 and `gastrofun.net` 707. Five sites account for 1,831 of the 2,041.
- The comparison is by text only and was not read line by line. Some hits may be hidden data that differs from the page.
- 311,258 recipes have no hidden lines and cannot be checked this way.
- The correction is a new template for each of these sites. PO: list the sites in a separate csv. 

  **Answer.** Done: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/cut-amounts-sites.csv`, 53 sites, most affected first, with recipe counts, an address and an example line. The first five hold 89.7% of the affected recipes. It is made by `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/cut_amounts_sites.py`.
  - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #642

**Extra names as authors.** The Epicurious template also reads names from other parts of the page. 844 Epicurious recipes have four or more authors, for example ten for `Our Favorite French Onion Soup`, which was written by one.

List of the 844 with their author names: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/epicurious-authors.csv`.

**Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #642, #231

**Garnish at the end of a line.** `2 tablespoons chopped fresh basil, for garnish` is stored as required. The code recognises garnish only at the start of a line. In the sample this is 697 lines in 605 recipes (`/Users/laura/GitHub-mini2025/recipe-global-database/ingredient-cleanup/pipeline-options-review-21DEC2026/results/garnish-lines-stored-as-required.csv`).

**All recipes (22 December).** In ready recipes, 31,138 lines end with `for garnish`, `to garnish`, `for serving` or `to serve` and are stored as required. 10,537 of them also print `plus more` or `and more`, which stays required. Another 55,881 such lines are stored as headings (no amount) and 3,249 as optional. Counts by ending: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/serving-endings.csv`. The printed lines with three example recipes each: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/serving-endings-lines.csv` (3,407 lines found in two or more recipes).

**Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #679

`to taste`**.** Two notes disagree. On 10 December it stays required; on 13 December the PO wrote that it should be optional. The code follows the first. PO: to taste is optional. 

**Answer.** Recorded as decided (PO, 21 December): `to taste` is optional. The note of 10 December no longer applies. It is not in v0 yet; it is one of the corrections in step 3 of the plan.

- **Size.** 175,815 lines print `to taste` and are stored as required (#645, `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/to_taste_lines.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/to-taste-lines.csv`).
- **Effect.** The raw flag does not count optional lines as raw food, so the flags are calculated again with this change. No program in `supabase-recipe-labelling` was found that reads the optional mark. PO: why is that relevant? 

  **Answer.** It is not relevant to the decision. The sentence is withdrawn.
- **Open.** 129,134 of these lines have no amount, such as `salt and ground black pepper, to taste`. The other 46,681 also print one, such as `1/2 teaspoon salt, or to taste`. Are those optional too? PO: what part of "`to taste` is optional" is not clear?

  **Answer.** It is clear, and the question is withdrawn. Every line that prints `to taste` is optional, with or without an amount.
  - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #645

**Printed amounts not read (#639).** 1,476 lines in 753 of 23,601 push-ready recipes (3.2%) start with a number and store no amount, such as `1 and 1/2 cups all-purpose flour`. The printed line is always kept. The labelling does not read amounts. A tested repair brings the lines down to 614 and changes no food. It is partial: sums, package sizes and slashes remain.  PO: why is this happening? 

**All recipes (22 December).** In ready recipes, 44,846 lines in 35,908 of 747,033 recipes (4.8%) start with a number and store no amount: no `quantity`, no `amounts`, no second amount. By printed form: `1 and 1/2` 1,759 lines; a leading dot (`.5`) 1,889; a number joined to a word (`2x`, `3tbsp`) 1,908; a range or choice 1,360; `heaping`/`scant` 60; other forms 37,870, for example `1 tablespoon minced fresh basil or 1 teaspoon dried basil` and `1 egg + 1 egg yolk`. `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/unread-amounts.csv`, with the printed lines and examples in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/unread-amounts-lines.csv`. The sample of 21 December gave 3.2%. That sample counted a line as unread only when its `quantity` was empty, and did not check the other keys.

**Answer.** The amount reader knows a fixed set of printed forms. A line written in another form gets no amount. Tested with the v15 reader:

- `1 1/2 cups all-purpose flour` is read, `1 and 1/2 cups all-purpose flour` is not;
- `0.5 oz Fresh Lime Juice` is read, `.5 oz Fresh Lime Juice` is not;
- `1 heaping 1/4 cup blueberries` is not read.

The repair adds the first two forms and reads the first amount when nothing else was read. It is not an error in the saved pages or in old data.

**Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #639

**Amount lost for certain foods.** In `¼ pound each fresh green and white tagliolini or linguine noodles` the amount is lost only when the list of compound foods is present. One such recipe was found among 4,346.

**Build, 28 Dec. Adapted:** the PO decided on 20 December that every amount is read from the printed line, and a stored amount is never copied. **Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #653

**Singular and plural units (#636).** Not harmonised.  PO: what does this mean? There is extensive work done on this.

**Answer.** The sentence was wrong and is withdrawn. Units are harmonised: `/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters/helper-files/UNITS.csv` gives `sprig` and `sprigs`, or `clove` and `cloves`, the same standard unit, and v0 uses it.

What remains is small. The masters have `thyme sprigs` and `parsley sprigs`, but not the singular. So `2 thyme sprigs` gets the unit `sprig`, and `1 thyme sprig` gets the amount 1 and no unit. `1 garlic clove` is read correctly. The tested repair lets the reader accept both forms and needs no new master rows. PO: what is "the tested repair"? 

**Answer.** A small change in the amount reader, written and tried for v2 on the sample of 21 December, but not built into v0: `ingredient-cleanup/pipeline-options-review-21DEC2026/prototype/amount-reader-repair.diff`. It has two parts. One reads `1 and 1/2 cups` and `.5 oz`. The other treats `thyme sprig` and `thyme sprigs` as the same food. No food changed in that trial.

**Build, 28 Dec. Adapted:** the second part of the tested repair, treating `thyme sprig` and `thyme sprigs` as the same food, is dropped. PO, 28 December: taking plural endings off words is not wanted, ever; the masters hold both forms. The singular forms that are missing are for the PO to add to the masters. The code that already does this is described in `docs/CC-PLURAL-ENDINGS-REVIEW-28DEC2026.md`. **Work done:** not started. ‼️ **Removed in v1:** #687. **Backlog:** #636

**Reading by eye.** 200 random push-ready lines were read against the printed text. Five had a problem: three amounts, one wrong food, one missing food. One reader and 200 lines give a rough rate only. A second reading of 500 lines by a reader who did not write the code is part of the plan. PO: is 500 on a corpus of 800k relevant feedback? 

**Answer: for the overall error rate yes, for finding errors on single sites no.**

- **Overall rate.** For a random sample, the number of lines read decides the precision, not the size of the corpus. The 200 lines gave 2.5%; the true rate is then probably between 1.1% and 5.7%. With 500 lines and the same result it is 2.5% plus or minus 1.4 points, and with 2,000 lines plus or minus 0.7.
- **Single sites.** The cut amounts show the limit: they affect 0.4% of the checked recipes, but sit on a few sites. A random sample would easily miss them.
- **Better plan.** Three parts: 500 random lines for the rate; three recipes from each of the 3,589 sites with a ready recipe, because a template error repeats over its whole site; and programs that check every recipe, such as `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/cut_amounts.py`. Step 4 of the plan is changed to this. The reading is done by Claude readers, not by the PO.
- **Build, 28 Dec. Adapted:** two more kinds of misread line were found while writing the flow map: an invisible character in front of the amount, and a comma behind a unit word (`docs/flow-map/control-characters.csv`, `docs/flow-map/comma-cases.csv`). **Work done:** not started. **Backlog:** #681, #667, #668, #628

### 7.2 Raw flag (#629)

- For the 776,551 recipes that already existed, see section 4.2 for the values that differ from the approved ones.
- New recipes: a title such as `Swordfish Carpaccio` needs a decision by a reader. PO: disagree, there is a list of raw title words that has already been suggested. find it. Such decisions were made once, on 16 December. A new title without one passes without a message. In the sample 39 of 44 new titles of this kind were undecided.

  **Answer.** Found, and the PO is right: no reader is needed.
  - **The words** are in the master helper file `/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters/helper-files/IS-RAW-WORDS.csv`, list `RAW_TITLE`: ceviche, tartare, crudo, carpaccio, poke, sashimi, nigiri, sushi, tataki, gravlax, gazpacho, slaw, coleslaw and others, 26 in all.
  - **The exceptions** were suggested in `CC-is_raw-cleanup-plan-v3-16DEC2026.md` (option O2): tartare sauce, poke cake, "with … slaw" as a side dish, and grilled or roasted before the dish word.
  - **Rule made from both** (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/raw_title_rule.py`): the dish itself, not its side dish, is named with a raw-dish word, and no cooking word or exception is in the title. Then the recipe is raw. In every other case the amount of raw produce decides, as for all recipes.
  - **Measured** on the 5,598 titles already decided: 90.4% of the titles the rule calls raw were also raw in those decisions, and it finds 83.4% of the raw ones. The rule was adjusted once on these same titles, so new titles may score a little lower.
  - **Most disagreements** are chicken or shrimp poke bowls, and beet carpaccio, where the beets may be cooked.
- The template step finds the method text and discards it, so the raw flag reads the saved page again. Keeping it means a change in `apply.py`, which is protected.  

  **Decided.** The approved values of 18 December stay, and that work is not reopened. v0 calculates them with the same rule and reaches the same value for 778,408 of 778,429 recipes. No new method and no PO list is needed.

  **Raw-dish titles.** The step that collects these titles for a reader exists (`is_raw_v4_title_units.py`), but is started by hand. In all of v0, 915 recipes with 851 different titles have no decision, for example `Nigiri and Sashimi`. All 915 are new recipes, and 365 are ready to push (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/raw_titles_undecided.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/raw-titles-undecided.csv`). Path:
  1. Claude readers decide the 851 titles with the instructions of 16 December. The answers go into `/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters/helper-files/IS-RAW-TITLE-CODES.csv`. PO: why does this need a reader? Normally rules have been defined. We don't want a reader on 800k titles. 

     **Answer.** It does not. The three steps above are withdrawn. New path:
     - The rule decides the 915 recipes. 498 are raw by title, 212 of them ready to push. For the other 417 the amount of raw produce decides, as now. The list is `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/raw-titles-by-rule.csv`.
     - The 5,598 titles already decided keep their answer.
     - New titles are decided by the same rule in every run. No title waits for anyone.
  2. The flag is calculated again for these recipes.
  3. From then on, the recipe command names titles without a decision, and the push holds them. This is step 8 of the plan. It moves before the first push if the new recipes go with it.

  **Method text.** The template step finds the method for 5,014 of 5,137 template versions and does not keep it. The raw flag therefore opens the saved page again. This gives the right result and costs only time, so it does not hold up the push. Path: leave it now, and store the method when `apply.py` is next changed with a PO go. After that, new recipes no longer need their saved page for the raw flag.

**Build, 28 Dec. Adapted:** the PO wrote about deciding titles by words: "not decided. we may need a hybrid" (13, item 2). The statement "Built with the corrections" no longer applies. **Work done:** none in the code; the raw flag is described in `docs/flow-map/08-raw-flag.md`. **Backlog:** #629, #654, #683

### 7.3 Push

- **Broken links (#641).** The push removes non-Latin letters from every value, also from links. 107 ready recipes would get a picture link that does not work, and one a web address that does not exist (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/stripped_links.py`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/links-changed-by-push.csv`).
- **The push does not end (#641).** The recipe with the changed address (`miakouppa.com`, a bean soup with a Greek address) is recorded as sent under the changed address. Its real address stays waiting, so `push_loop` sends it again and again. Found in the full-size test; the pilot of 2,000 did not show it. PO: unclear. 

  **Answer.** In plain words:
  - The push keeps a list of sent addresses, so that nothing is sent twice.
  - One recipe has Greek letters in its address. The push removes them before sending and notes the shortened address as sent. PO: how does it have greek letters in its address and not get flagged? this is unclear. what is URL? 

    **Answer.** The address is `https://miakouppa.com/fasolatha-with-tomato-φασολάδα-με-ντομάτα/`.
    - The site is in English and adds the Greek name of the dish to its addresses.
    - The language check reads the title, the ingredient lines and the method. These are English, so the recipe is correctly kept as English. No check looks at the letters of an address.
    - It is the only ready recipe of 747,033 with such an address.
  - When it looks for what is left, it finds the full address, which is not on the list. It sends the recipe again, and this never ends.
  - Supabase does not get a second copy, but the program never reports that it is finished.
  - **Correction:** leave addresses and links out of the letter removal. This also repairs the 107 picture links. PO: give 2-3 examples of these damaged links.

    **Answer.** The full list is `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/links-changed-by-push.csv` in v0.
    - `https://gokitch.com/wp-content/uploads/2024/04/Halva-Baklava-بقلاوة-بالحلاوة.jpg` becomes `…/Halva-Baklava- -.jpg`
    - `https://elasdenis.com/wp-content/uploads/2025/05/Sichuan-Mapo-Tofu-麻婆豆腐-2-scaled.jpg` becomes `…/Sichuan-Mapo-Tofu- -2-scaled.jpg`
    - `https://club.cooking/wp-content/uploads/2019/06/Сoconut-Cream-Cake-prev.jpg` becomes `…/ oconut-Cream-Cake-prev.jpg`. The first letter of "Coconut" is a Cyrillic letter that looks like a C.
- **No update.** A recipe already sent cannot be corrected later (#207). This matters most before the first push.
- `repair_ledger` **(#630).** An older function would mark up to 30,809 recipes as sent although they were not. It runs only in `phase5.catalogue_loop`, which stays off.
- **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #641, #207, #630

### 7.4 Operation (#644)

- **Silent gaps.** Steps skip a missing file without a message (section 4.4). A plain stop would be safer. PO: explain

  **Answer.** If a list is missing, for example after a move or a wrong copy, many programs go on as if the list were empty. The run ends normally and the result is slightly wrong. Without `all-recipe-words.csv`, for example, 3 of 3,000 pages got another language and no message appeared. Correction: each step first checks that its files exist and stops with the name of the missing one.
- **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #644
- **Finished file as input (#633).** The food-reading step accepts its own result as input and then changes foods. In v0 the one command always starts from the page, so this can only happen by hand. PO: unclear. 

  **Answer.** The step that finds the foods must start from the printed lines. If it is started on a database that is already finished, it takes its own earlier result for the printed text and shortens it again: `2 celery stalks` became `celery`. The recipe command of v0 always starts from the saved page, so this cannot happen in normal use. It is possible only if someone starts that single step by hand on `phase5.db`. Correction: the step refuses a finished database.  PO: is this a real issue if now the v0 does not read from DB? please dont waste energies on non-issues. 

  **Answer.** Not an issue in v0. The point is withdrawn, and no work is planned (noted in #633).
  - **Build, 28 Dec. Work done:** none needed; withdrawn. **Backlog:** #633
- `NON-LATIN.csv`**.** Each parallel copy writes this same list into the masters, and only the last one survives. PO: add more detail. 

  **Answer.**
  - **What it is.** A review list of ingredient lines that were set aside because they have non-Latin letters, a botanical name or a product code. It has the recipe, the printed line and the reason, and is in `/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters/helper-files/`.
  - **What goes wrong.** A full run works in eight parts at the same time. Each part writes this one file and replaces what another part wrote. At the end it has the lines of one part, not of all.
  - **Effect.** None on recipes: no program reads the file. Only a person who opens it sees an incomplete list, and the masters show a change after each run.
  - **Correction.** Write it once, after the parts are joined, into the results folder and not into the masters. PO: why results and not masters ? Justify.

    **Answer.** There is no good reason to move it; that part is withdrawn. The PO decided on 6 December that the list is in the masters and holds the latest run only. The correction is only this: write it once, after the eight parts are joined, in the same place.
    - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. During v0.1 checks the list is put back after each run. **Backlog:** #644
- **Slow export.** After each site the template step writes a CSV by reading the whole database: 230 to 385 seconds per site, for about 9 seconds of real work. PO: explain

  **Answer.** After a site is read, a CSV with its values is written for people to look at (`reports/phase4/cc-templates/<site>.csv`). To collect the values of one site, the program reads the values of all sites, 63 GB, each time. PO: what does "collect the values of one site" mean? how are any of these csv used in the pipeline? 

  **Answer.** For each page of the site, the template read a name, ingredient lines, author, servings and so on. These values are in `cc-templates.db`. The program looks up all values of that one site and writes them into one CSV.
  - **Use in the pipeline: none.** No program of the path was found that reads these CSV files (search of the code in v0). The next steps read the database.
  - **Proposal.** Stop writing them. The values stay in the database, and a CSV for one site can still be made on request. This answers the open question in #484.
  - **Effect.** Results are right, only slow. For the 1,686 waiting sites (step 10), these files alone would take 108 to 180 hours one after another (*projection*).
  - **Correction.** Ask only for the run of that site, which gives the same file in seconds. Or stop writing the files, if nobody uses them; that question is open in #484.
  - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #484, #644
- **Pages without a row.** 16,717 addresses on the push list have no row in `phase4.db` (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-page-row.csv`). Two of them are recipes today; the others are left out by the loader, mostly as rejected sites. PO: explain. is this a real problem or not? 

  **Answer: not a real problem.** 16,715 of the 16,717 are on the reject lists, for example 3,619 pages of `performancefoodservice.com`. Rejecting a site removes its rows from `phase4.db`, but the push list is made from `cc-templates.db`, where they still are. The loader leaves them out, so none becomes a recipe. The push list only looks longer than it is; it could leave them out itself. PO: why is site reject not deleting from ALL DB?

  **Answer.** The reject program was written on 29 September. `cc-templates.db` came later and was never added to it. It is now corrected in v0 (`common/reject_domains.py`):
  - **Added:** `cc-templates.db`, `legacy-verify.db`, `legacy-hygiene.db`, `seed-bar.db`, and the files of newly downloaded pages.
  - **Kept on purpose:** the mark "rejected" and the list of addresses never to visit again. Without them the site would come back.
  - All deleted rows are first saved in `/Users/laura/GitHub-mini2025/recipe-global-database/state/rejected/`, as before. A new test covers this.
  - **Old leftovers.** Sites rejected earlier still have rows in `cc-templates.db`: 33 sites, all their template runs (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/rejected-leftovers.csv`). Removing them is a deletion and needs a PO go.

  The other two are real recipes from `hindustantimes.com`. Without a row, their method cannot be found, so their raw flag is "not raw" without a check. Registering these two pages solves it. PO: what does "registering" mean? why do they not have rows? 

  **Answer.** Registering means adding a row for a saved page to `phase4.db`. The proposal to register these two was wrong.
  - **They are outside the PO rule** of 11 December: from `hindustantimes.com` only `/lifestyle/recipe/` is taken. The two addresses are under `/lifestyle/health/` and `/lifestyle/`. They were loaded in October and November, before that rule. How their rows disappeared was not found.

    All 20 `hindustantimes.com` recipes, inside the rule or not, ready or not: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/hindustantimes.csv` (15 inside and ready, 3 inside and not ready, 2 outside and ready).
  - **Proposal:** the two recipes are removed and their addresses go on the list of pages that are not wanted. Both are ready to push today, so this is done before the push (step 3).
  - **Build, 28 Dec. Adapted:** the reject program covers all databases since 21 December. The two pages are not registered. **Work done:** none; no deletion go was given. **Backlog:** #675, #644
- **Reject page.** It finds a site's files in the bucket through `pages.db`, which holds the first download round only. Files of newer pages, in the bucket folder `new/`, stay when their site is rejected (`_files` in `common/reject_domains.py`). PO: explain

  **Answer.** When a site is rejected, its saved pages should be deleted, on this computer and in the bucket. The program looks up the bucket files in `pages.db`. That database knows only the first download round. Pages downloaded since then are in `crawl-new.db`, which is not asked. So these files stay in the bucket. The site is still rejected and gives no recipes; the effect is unused storage. Correction: also look in `crawl-new.db` PO: AND ALL OTHER DBS see point above. 

  **Answer.** Done in v0, see the point above. The files of new pages in the bucket and on this computer are now found through `crawl-new.db`.
  - **Build, 28 Dec. Work done:** done in v0 on 21 December (`common/reject_domains.py`). **Backlog:** #644
- **Unused tables.** 27 of the 30 tables in `phase4.db` belong to the earlier extraction. PO: explain impact. 

  **Answer.** No effect on recipes or speed was found: no step of the path reads them. They take 11.3 GB of the 51.3 GB (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/phase4_tables.sh`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/phase4-tables.csv`), without their indexes. Every copy of the database carries this along. Removing them is a deletion and needs a PO go. It is not needed for the push. PO: what is "the earlier extraction" ?

  **Answer.** The first way of reading the pages, from 24 September to about 13 October, before the Claude templates. `phase4/extract_all.py` read every saved page with fixed rules (JSON-LD, page markup, ingredient headings), and `phase4/sites_run.py` (6 to 11 October) let a local model (qwen) learn site templates. Their results went into tables of `phase4.db`, such as `recipe_out` (7 GB) and `field_value` (1.8 GB). Since 13 October the templates are Claude templates (`phase4/cc-templates/`), with results in `cc-templates.db`. Dates from the git history of `/Users/laura/GitHub-mini2025/recipe-global-database`; writers per table in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/port/db-access.csv` (many have no writer left in the code).

  **Answer.** The first attempt to get recipes out of the saved pages, before the site templates. Programs searched each page for its lines, a language model on this computer read the difficult ones, and the results went into these tables (`phase4/extract_all.py`). The templates replaced this in October. The tables hold those old results, for example `recipe_out` with 7 GB.
  - **Build, 28 Dec. Work done:** none. **Backlog:** #652

## 8. Plan

Every step has a check that stops the work if it fails.

### Milestone 1: accept v0 and push the current recipes

**1. Review of v0.** By the code reviewer and the architect. Start with `README.md`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/port/manifest.csv` (which files equal v15) and `tools/`.
*Check:* `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/run_tests.sh` passes on the reviewer's side.

**Build, 28 Dec. Work done:** reviewed by Cursor on 22 December (section 12). **Backlog:** #640

**2. PO decisions on section 7.** Only what must be in the first push. Because a sent recipe cannot be corrected yet, each correction is either made before the push or waits for step 7. 

**Build, 28 Dec. Work done:** open; see section 10.

**3. Corrections, one at a time.** Decided so far (PO, 21 December):

- `to taste` is optional (#645);
- raw-dish titles are decided by words (#629);
- the loader reads foods from the masters only (#647).

Needs a PO go, because it deletes: the two `hindustantimes.com` recipes outside `/lifestyle/recipe/`, and the old rows of 33 rejected sites (section 7.4).

All recipes are made again once, after the last correction.

*Check:* after each, the sample is compared. Every changed line belongs to that change.

**Build, 28 Dec. Adapted:** only `to taste` is decided. Raw titles and the masters-only loader were put back to open by the PO (13, items 2 and 3). **Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #645, #629, #647, #675

**4. Second reading.** Three parts, by a reader who did not write the code: 500 random push-ready lines, three recipes from each of the 3,589 sites with a ready recipe, and the programs that check all recipes (section 7.1).

**Build, 28 Dec. Adapted:** the question for each line is: is that an accurate processing of the printed line by the pipeline flow? (PO) **Work done:** not started. **Backlog:** #681

**5. Move over (PO go).**

- The master lists have uncommitted changes in their old place. They are committed first, and the copy in v0 is renewed.
- `crawl-new.db`, `phase4.db` and `cc-templates.db` in v0 already hold today's new pages and sites. The old files do not. From the go on, only v0 is used.
- `mirror/` in v0 holds the pages of the push list. The remaining saved pages are moved as a whole. PO: do we need mirror? 

  **Answer: yes, for now.** `mirror/` holds the saved pages on this computer: 68 GB in v0, 142 GB in the old repository. Four steps open these files: registration, learning, applying a template, and the raw flag. The bucket has the same pages, but reading about a million of them from there for each full run would be slower and may cost money (an estimate, not measured). It can become smaller later. Once a template and the method are stored (section 7.2), a page is needed only when its template changes.
- If the old files changed after 21 December, the copies are renewed first. PO: what does this mean? Unclear. 

  **Answer.** v0 works with copies of the databases and master lists, made on 21 December. If someone changes a master list or a database in the old repository after that, v0 does not know. So on the day of the move, old and new are compared. Whatever changed in the old one is brought into v0 first. After that, only v0 is changed. PO: what is "the day of the move"? 

  **Answer.** The day the PO decides that `recipe-pipeline` is the only place where the pipeline runs, and `recipe-global-database` is no longer changed. It is step 5 of this plan. No date is set.

*Check:* a full run in v0 changes nothing.

**Build, 28 Dec. Adapted:** the databases are not renewed now. What the old programs added is brought over after v0.1 is accepted; the old databases and the old `mirror/` are kept until then (PO, 28 December). **Work done:** this repository is the only place where pipeline code changes. The two old programs were stopped and switched off on 28 December. **Backlog:** #671, #672

**6. Push (PO go).** `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/pre_push_check.py`, a pilot of 2,000, then all. About 4.3 GB is needed on the Supabase plan. After it, the global avoids are applied again, as decided on 18 December. That program is in `supabase-recipe-labelling` and not part of v0.
*Check:* counts and a random sample equal the local file.

**Build, 28 Dec. Adapted:** comes after v1 corrections, and together with step 7. **Work done:** not started. **Backlog:** #641, #207

### Milestone 2: new recipes

**7. Update of sent recipes (#207).  PO: what does this mean? **  

**Answer.** Today the push can only add recipes. If a recipe is in Supabase and is corrected later, for example with a repaired amount, the correction does not get there. Step 7 adds this: the push finds recipes that changed since they were sent and replaces that row in Supabase, under the same id.

*Check:* on a local copy, 100 changed recipes are updated and no other row changes.

**Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #207

**8. Raw-dish titles (#629).** Decided by the title words and their exceptions, without a reader (section 7.2). Built with the corrections of step 3.

**Build, 28 Dec. Adapted:** not decided; see 13, item 2. **Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #629

**9. The pages that already have a template result.** Done in v0: 120,309 recipes were made for the first time, and 53,134 of them are ready to push (section 4.2). They can go with the first push. PO: again, unclear. What are now these 53k versus the 233 listed above.   

**Answer.** They are different groups:

- **120,309** recipes were made for the first time in v0, from pages saved earlier. PO: unclear. what is a recipe "made for the first time" ? 

  **Answer.** The page was saved, but `phase5.db` had no recipe from it. In v0 the recipe was made from that page, so it is new in the database. The other recipes were already there and were made again.
- **53,134** of these 120,309 pass all tests of the push. The other 67,175 are held, for example because a line is not approved. PO: where are these holds now recoreded in new repo? 

  **Answer.** In `state/phase5.db`, in two forms:
  - **Pages that did not become a recipe:** table `load_skip`, with the reason.
  - **Recipes that are held:** no reason is stored as such. Each recipe has its language and the number of lines, approved lines and headings. The push tests these each time and writes the held ones with the reason into a CSV of that push.
  - **The 67,175:** 56,044 have a line that is not approved, 6,560 have more than 30% headings, 4,357 are not in English, 214 have a name or line that is empty without non-Latin letters.
  - All counts are in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/push-holds.csv`. The list per recipe is `/Users/laura/GitHub-mini2025/recipe-pipeline/reports/push-holds-by-recipe.csv`, made by `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/push_holds.py`.
- **223** pages were downloaded today. They are not recipes yet and are in neither number.

*Check:* no recipe appears twice; each is pushed or held with a reason.

**Build, 28 Dec. Adapted:** the 67,175 held recipes have no stored reason. **Work done:** done in v0. **Backlog:** #650, #676

**10. Saved pages without a template result (#635).** 82,782 in the count of 21 December. PO: what does this mean? 

**Answer.** 82,782 saved pages have not been read by their site's template yet. They were added after the last time it was applied. v0 lists 1,686 such sites today (`python -m pipeline templates status`); the two learned today are done. The templates exist, so nothing new has to be learned. Step 10 applies them, makes the push list again, and makes recipes from the pages that are good enough. The slow export (section 7.4) is corrected first.

**Build, 28 Dec. Adapted:** 2,296 sites were due in the old repository when its program was stopped on 28 December. **Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #635, #671, #672

**11. Regular running.** Search, download, apply, make recipes, with one daily status line. Learning stays limited by the weekly allowance.
*Check:* one week without a page stuck for no reason.

**Build, 28 Dec. Work done:** not started. **Backlog:** #672

**12. One Python version.** The seven templates are corrected (PO go). PO: unclear. 

**Answer.** Seven templates work only in the old Python 3.9, as explained in section 5. After their search patterns are rewritten, the whole pipeline runs with one newer version.
*Check:* all pages of the seven sites give the same values as before.

**Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #644

**13. Archive the old repository,** once 20 sites went from address to Supabase without it.

**Build, 28 Dec. Adapted:** v0.2 comes first, because an archived repository can no longer change its backlog. **Work done:** not started. **Backlog:** #684

### Rules for later changes

- Pipeline code changes only in the new repository.
- A code or master change runs on the sample, then on all recipes. Finished recipes are not edited by a side script. PO: what is "the sample" ? 

  **Answer.** 29,225 pages drawn at random from the push list on 21 December: 25,225 of recipes stored before and 4,000 never loaded. They gave the 28,567 recipes compared in section 4.1. They are made in two to three minutes, so a change can quickly be compared with the result before it. All recipes take almost two hours, which is why they come second. The list of these pages is not yet a file in v0; it is added in step 3.
- After files are added, moved or removed, the tracer runs. PO: what is "the tracer" ? 

  **Answer.** A small test aid in v0 (`/Users/laura/GitHub-mini2025/recipe-pipeline/tools/trace/`, with `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/trace_report.py`). While a step runs, it notes every file the step looks for and does not find. It shows the silent gaps of section 7.4. It is off in normal use.
- A wrong recipe is corrected at its cause: template, code or masters.
- **Build, 28 Dec. Adapted:** the sample gives 28,311 recipes, not 28,567. **Work done:** the sample list is in git (`docs/results/sample-29225-addresses.txt`). The rules stand in `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`.

## 9. Risks

- **Work continues in both places.** From step 5 only one may be used. Until then a change in the old one is missing in v0.
- **Build, 28 Dec. Adapted:** the risk was real. The old programs downloaded pages again from 25 to 27 December, after the check of 23 December (`docs/results/since-move-pages-by-day.csv`). **Work done:** closed on 28 December: both old programs are switched off. **Backlog:** #671
- **The disk.** 34 GB is free (21 December, after the test copies were removed). A full run needs about 12 GB while it runs. The copies in v0 share space with the originals until one of them changes.
- **Build, 28 Dec. Adapted:** 217 GB were free on 26 December (`docs/results/v0.1-start.csv`). **Work done:** corpus runs go through `tools/guarded_run.py`, which stops when memory, swap or disk runs low.
- **Hidden differences remain possible** in the two steps that were not traced.
- **Build, 28 Dec. Adapted:** download, push and template learning are still not traced; no such run was made. **Work done:** the sample gives the same recipes with and without the trace (`docs/results/v0.1-baseline-trace-check.csv`). **Backlog:** #669

## 10. PO decisions

1. Is v0 accepted as the base for the pipeline (#640)?
   - **Build, 28 Dec. Work done:** in use as the base; the record of the decision is on the item. **Backlog:** #640
2. Which foods without an amount are read as food (#625)? Data: in ready recipes, lines stored as heading that name oil 36,608, salt 16,601, sugar 11,030, pepper 8,481, cooking spray 6,283, flour 3,567. Each line is counted once, under the first of these words it holds (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-amount-food-lines.csv`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-amount-foods-with-printed-lines.csv`). Measured candidates: cooking spray, oil, sugar, flour, and the salt and pepper wordings now missed.
   - **Build, 28 Dec. Work done:** open. **Backlog:** #625
3. Does `for garnish`, `to garnish`, `for serving` or `to serve` at the end of a line make it optional? Data: 20,601 required lines in ready recipes without `plus more` (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/serving-endings.csv`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/serving-endings-lines.csv`). `plus more for garnish` would stay required.
   - **Build, 28 Dec. Work done:** open. **Backlog:** #679
4. `to taste` is optional, with or without an amount (#645). **Decided (PO, 21 December).**
   - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #645
5. Is the partial repair of unread amounts (#639) made before the push? Data: 44,846 lines in 35,908 ready recipes (`/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/unread-amounts.csv`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/unread-amounts-lines.csv`). The repair covers the forms `1 and 1/2` and `.5`, 3,648 of the lines.
   - **Build, 28 Dec. Work done:** open. **Backlog:** #639
6. Are links left out of the letter removal, so that 107 picture links and one web address stay whole and the push ends by itself (#641)? Data: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/links-changed-by-push.csv`, and every value the removal changes in a ready recipe in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/non-latin-stripped-values.csv`: 578 names, 10,707 printed lines, 107 picture links, 1 address, in 1,526 recipes. Recipes held because a value is empty after the removal: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/non-latin-held-v15.csv` (952) and `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/non-latin-held-v0.csv` (1,157). Of the v0 holds, 40 recipes have a food that was already empty before the removal, for example `None + SPAM! + fishcake`. The push test gives them the reason "non-Latin letters" anyway (#641).
   - **Build, 28 Dec. Work done:** open. **Backlog:** #641
7. Are the five sites with cut amounts, first of all `epicurious.com`, given a new template before the push, or are the 1,558 affected recipes held back (#642)? Data: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/cut-amounts-sites.csv`, `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/cut-amounts-lines.csv`.
   - **Build, 28 Dec. Work done:** open. **Backlog:** #642
8. The 3,578 recipes that would no longer be ready (section 4.2): are they held back, or is the 30% heading limit changed (#643)? Data: `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/no-longer-ready.csv`.
   - **Build, 28 Dec. Work done:** open. **Backlog:** #643, #650

All files named in this section are in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/` and were made on 21 or 22 December by the script named in the file's own section.

The move, the push, and any change to `apply.py` need their own go when they are reached.

**Build, 28 Dec. Work done:** none of the three was reached.

## 11. Changes from v2

**Withdrawn**

- The new file `state/source.db`, and with it the plan to leave the first half for later. v0 holds the whole path.
- "The approved `is_raw` values are copied by id." v0 calculates them with the approved rule; the differences are in section 4.2.
- "The full rebuild takes about one hour." It was measured: 1 hour 50 minutes with eight parallel copies.

**Corrected**

- `discovery.db` is read by the search for new addresses.
- The added heading lines come from the October loader, which dropped lines it took for headings. A few of these were real foods, such as `Vegetable oil (for baking sheet)`.
- v2 listed six databases for the loader. v0 holds thirteen, described in section 2.
- "26 code files" was the ingredient part only. The whole path uses 192 files.

**Unchanged and carried over**

- The recommendation of a new repository, the content findings of section 7.1, and the push of 18 to 19 December as the one to use.
- **Build, 28 Dec. Adapted:** v0.1 counted 193 reached files after the correction of the inventory (`docs/results/v0.1-inventory-fix.csv`; count on #655). **Work done:** none needed. **Backlog:** #655

## 12. Independent review (Cursor, 22 December 2026, evening)

This section is the Cursor SSOT for the v0 code. It replaces the 21 December review and the 22 December morning notes. Sections 1 to 11 remain the CC review, with PO comments, CC answers, and the supporting files CC added on 22 December. Where this section and sections 1 to 11 disagree, this section is the Cursor finding.

"v0" is `/Users/laura/GitHub-mini2025/recipe-pipeline`. "v15" is `recipe-global-database`. "v1" in this review means the next code of `recipe-pipeline` after v0, where remaining v0 errors and decided corrections are made. No folder or repository named v1 was found.

**Checks run 22 December evening.** File reads and greps of v0 code, `docs/results/`, `docs/port/`, `reports/review-v3-22DEC2026/`, `README.md` and `pipeline/README.md`. Read-only queries of v0 and v15 `state/phase5.db` and `state/crawl-new.db`, and of v0 `state/cc-templates.db`, `state/phase4.db` and `state/crawl.db`. `git status` and `git log` in both repositories. Pytest in v0: `venv/bin/python -m pytest -q tests pipeline phase4/cc-templates phase4/cc-headless --import-mode=importlib phase5`.

**Checks not run this evening.** `tools/run_tests.sh` and the four capture-v3 scripts were not rerun here. Process listing of launchd jobs was not run. Glob of `mirror/`** and of `mirror/`* in v0 returned no files. Hosted Supabase was not queried. The 21 December count of 82,782 pages waiting for a template result was not re-queried.

**CC - Feedback (23 Dec).** Several of these gaps were closed on 23 December with read-only checks on this computer. The results are given at the points below:

- `launchctl list`: no job named recipe, capture, remeasure or catalogue is loaded.
- `mirror/`: present, with the folders `new` (2,309 entries), `raw` (3,025) and `verify` (48).
- The tests that failed in the Cursor run pass here.

### 12.0 Confirmed decisions (PO, 22 December 2026)

These four points are decisions. They are not a written scope document.

1. Common Crawl discovery and first crawl of brand-new domains are omitted.

   **CC - Feedback (23 Dec).** Agreed. `discovery.db` stays, because refresh reads each site's recipe paths from it (section 2.9).
   - **Build, 28 Dec. Work done:** none needed.
2. Safari folder import stays out. Safari-tier sites stay in through `pipeline refresh`.

   **CC - Feedback (23 Dec).** Agreed. Of the 5 Safari-tier sites, `nytimes.com` is `closed`, so refresh does not visit it; its recipes stay as they are.
   - **Build, 28 Dec. Work done:** none needed.
3. Ingest / Add Back stays unbuilt until a later go.

   **CC - Feedback (23 Dec).** Agreed. In 12.4, the language review of new recipes is put into ingest. That ties a check of every new recipe to a step that does not exist; see the feedback there.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #678 for the language check
4. The 47 `queued` sites in `crawl-new.db` are unfinished capture work on known join.db refetch sites. Detail is in 12.5.

   **CC - Feedback (23 Dec).** Correction needed. One of the 47 is `cookbooks.com`, which the PO ruled out of scope (13 October, 3 November).
   - It is not on `/Users/laura/GitHub-mini2025/recipe-pipeline/input/rejected-domains.csv` (0 matches, 23 Dec).
   - It holds 879,907 of the 944,781 `phase4.db` page rows of the 47 (12.5), and has 0 recipes in v0 `phase5.db` (read-only query, 23 Dec).
   - So it is not unfinished capture work. It belongs on the reject list; that is a deletion and needs a PO go.
   - `101cookbooks.com` is another site and is not affected.
   - **Build, 28 Dec. Work done:** none; the site still has status `queued` and is not on the reject list (checked 28 December). **Backlog:** #675, #677

### 12.1 Can v0 take the work, and can recipe-global-database be left

**Use v0.** Yes, as the working copy of the path in v0 `README.md`: refresh and capture of sites already in `crawl-new.db`, then templates, recipes and local push. The copies in v0 have already left v15. Read-only query this evening: v0 `phase5.db` has 914,569 recipes, of which 894,176 English; v15 has 794,260 recipes, of which 778,429 English. v0 `crawl-new.db` has 477,303 uploaded addresses; v15 has 477,080. Status counts also differ: v0 `crawling` 13,920 and `needs_po` 5; v15 `crawling` 13,921 and `needs_po` 4. Both still have 47 `queued` and `pushed` 0.

**CC - Feedback (23 Dec).** Agreed; the figures match `/Users/laura/GitHub-mini2025/recipe-pipeline/reports/review-v3-22DEC2026/recipes-stored-vs-v0.csv`. One point is open: whether the v0 commits are on GitHub. v0 has the remote `virtualaura/recipe-pipeline`, and no local copy of it was fetched, so this computer cannot tell. Pushing both repositories is the PO's step.

**Build, 28 Dec. Work done:** the PO pushed `recipe-pipeline` on 23 December (section 13, step 0). Of `recipe-global-database`, the last commit was not pushed that day.

**Leave the pipeline in recipe-global-database.** Not yet for all work. Pipeline code changes can start in `recipe-pipeline` now. Stopping all pipeline work in `recipe-global-database` needs the shore-up list in 12.2. After that go, only `recipe-pipeline` is changed.

**CC - Feedback (23 Dec).** Agreed. The 23 December checks close most of 12.2; what is left is listed there.

**Build, 28 Dec. Work done:** code changes are made only here.

**Fix errors in v1.** Yes. v1 is the next code of `recipe-pipeline`. The work list is section 13. Hosted Supabase stays out of v0 (PO, 22 December). A later hosted push is not a reason to keep changing the old repository.

**CC - Feedback (23 Dec).** Agreed.

**Build, 28 Dec. Adapted:** v0.1 was put before v1 (PO, 23 December). **Work done:** none.

### 12.2 What to shore up before all work moves to recipe-pipeline

These items block leaving the old pipeline. Each names the check.

1. **PO go** that `recipe-pipeline` is the only place pipeline code, databases and masters change. Section 8 step 5 already names this move. No date is set. PO: agreed.

  **Answer.** Recorded. The go is given. No date is set. The other shore-up items in this list still stand.

  **CC - Feedback (23 Dec).** Recorded. The date of the freeze is the PO's.
  - **Build, 28 Dec. Work done:** code changes only here since 21 December.
2. **No writer still using the old databases.** Launchd jobs were not listed this evening. The PO lists them before the freeze. v0 code still names the old loop labels `com.recipe-global-database.capture-loop`, `remeasure-loop` and `catalogue-loop` (`phase5/ingredient_json_write_v15.py`).

  **CC - Feedback (23 Dec).** Checked; this item can be closed.

- `launchctl list` shows none of these jobs loaded.
- The old databases were last written on 19 December: `state/phase5.db` at 16:44, the others between 11 and 16 December. That is before the copy of 21 December, so nothing has written to them since.
- The old labels in `phase5/ingredient_json_write_v15.py` are a safety check: the writer refuses to write while such a job is loaded (function `loaded_loops`). Keep it. If v0 gets launchd jobs of its own, their labels must be added there.
- **Build, 28 Dec. Adapted:** after the check of 23 December, `capture-loop` and `remeasure-loop` were running again: the pages they added were downloaded from 25 to 27 December (`docs/results/since-move-pages-by-day.csv`). **Work done:** both programs stopped and switched off on 28 December, on PO request. Their start files are kept. **Backlog:** #671, #672

3. **v0 holds the live copies.** All 13 `state/*.db` files named in v0 `README.md` are present (glob). `secrets/gcs-key.json` is present. `input/lid.176.bin` is present. `input/masters/` is present. `config.yaml` still uses bucket `global-recipes`. PO: what needs to be done here? we dont change the bucket.

  **Answer.** Nothing is done to the bucket. `config.yaml` keeps `global-recipes`. The GCS key stays. What remains is a check, on the day of the move, that v0 still holds the live copies: the 13 databases in `state/`, `secrets/gcs-key.json`, `input/lid.176.bin`, and `input/masters/`. If any of those files changed in the old repository after the 21 December copy, the v0 copy is renewed first (section 8 step 5). After that, only v0 is changed. The 22 December glob showed those files present. It did not compare them with the old repository.

  **CC - Feedback (23 Dec).** Compared; this item can be closed.

- The old `state/*.db` files have not changed since 19 December (item 2), so the v0 copies are not behind.
- The masters were compared file by file: `/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters` and `/Users/laura/GitHub-mini2025/recipe-pipeline/input/masters` are the same, except `helper-files/NON-LATIN.csv`. That file is rewritten by every capture run (section 7.4).
- `supabase-recipe-labelling` has 126 uncommitted changes of its own. The master content v0 reads equals it today.
- **Build, 28 Dec. Adapted:** the copies are behind the old databases (item 2). They are deliberately not renewed before v0.1 is accepted. **Work done:** the differences are counted per table, day and site (`docs/results/since-move-counts.csv`, `docs/results/since-move-pages-by-day.csv`). **Backlog:** #671

4. **Saved pages.** Section 8 says v0 `mirror/` holds the push-list pages, and the remaining pages move as a whole. This evening’s glob of `mirror/`** and of `mirror/`* returned no files. Pytest in this Cursor run reported `mirror_dir /Users/laura/GitHub-mini2025/recipe-pipeline/mirror is not writable` (`tests/test_upload.py::test_orchestrate_main_unaffected_when_mirror_unset`). That shows the path is configured. It does not list the saved pages. Confirm `mirror/` on disk before the freeze.

  **CC - Feedback (23 Dec).** Shown. `/Users/laura/GitHub-mini2025/recipe-pipeline/mirror/` holds `new` (2,309 entries), `raw` (3,025) and `verify` (48). These are top-level folders, not a page count. The empty glob was a limit of the Cursor environment, not of the disk. Open: the pages were not counted against the push list.
  - **Build, 28 Dec. Adapted:** of the 530,491 pages added by the old programs, 51 files are in `mirror/` here (`docs/results/since-move-counts.csv`). **Work done:** none. **Backlog:** #671
5. **Runbooks point at recipe-pipeline.** v0 `pipeline/README.md` still has `cd /Users/laura/GitHub-mini2025/recipe-global-database` (lines 744, 780, 819). v0 `README.md` still says the copy has no change in behaviour.

  **CC - Feedback (23 Dec).** Confirmed: `README.md` line 3, and `pipeline/README.md` lines 744, 780 and 819. It is a text change with no effect on results, and belongs in the first v1 step (13, item 6).
  - **Build, 28 Dec. Adapted:** done at the end of v0.1, not in v1. **Work done:** none; the lines are still there (checked 28 December). **Backlog:** #648, #652
6. **One new page through to a recipe** on `crawl-new.db`. The 223 pages of 21 December were uploaded and not registered. `state/live-slice.db` is absent (glob). Section 5 still names the old-repository Claude hook as the cause. v0 has no `.claude/` folder. The v0 log of 21 December shows register off, on `live-slice.db`.

  **CC - Feedback (23 Dec).** Agreed, and the stated cause is out of date. v0 has no `.claude/` folder, so the hook that refused the page scan in the old repository does not apply there.

- Register, apply, push list and `records` on the 223 pages would be the first run of the whole path in v0. It writes v0's own `phase4.db`, `cc-templates.db` and `phase5.db`. It needs a PO ok to run (13, item 13).
- This is the one shore-up item that cannot be closed by a check: it needs that run.
- **Build, 28 Dec. Work done:** not run. **Backlog:** #676

7. **Masters stay the food lists.** Further master edits happen in the copy v0 reads, or that copy is renewed on the day of the move. `supabase-recipe-labelling` was not opened this evening (`isolated.sb` denies it). Section 8 step 5 says the master lists have uncommitted changes in their old place. That sentence was not rechecked this evening.

  **CC - Feedback (23 Dec).** Checked: the main master files are identical in both places (item 3). One question is the PO's to decide: from the freeze on, which folder does the PO edit?

- If it stays `supabase-recipe-labelling`, the v0 copy has to be renewed before each run.
- If it becomes v0 `input/masters`, the labelling repository goes stale.
- **Build, 28 Dec. Work done:** each v0.1 run compares the masters with the baseline copy before and after.

These items do not block the freeze. They are v1 work in section 13: decided corrections not yet in the running code; the 47 `queued` sites; apply of 1,686 sites; section 10 decisions; hosted push.

**CC - Feedback (23 Dec).** Agreed, with one correction: two of the "decided corrections" are not decided. Raw titles (PO: "not decided, we may need a hybrid") and the masters-only loader (PO: "not confirmed"). See 13, items 2 and 3.

**Build, 28 Dec. Work done:** none.

### 12.3 Verdict on the v0 code

v0 is a working copy of capture-to-local-recipe, with its own databases. It is ahead of v15 on recipe count. It is not a hosted load. The path starts at sites already in `crawl-new.db`, which matches the 22 December decisions.

What the 22 December files support:

- Same code, same result: `docs/results/v15-code-vs-v0-29225-counts.csv` has 28,311 recipes on both sides, all byte-identical ingredients. `docs/results/v15-code-vs-v0-29225-differences.csv` has a header and no data rows. The 21 December figure 28,567 is withdrawn. Section 8 still prints 28,567.
- Same code on the recipes the rebuild changed: `docs/results/old-code-and-v0-same-recipes.csv` compares 44,096 English recipes and 15,831 other-language recipes, all byte-identical ingredients, 0 rows in the differences file. 44,096 + 15,831 = 59,927.
- Full English compare: `docs/results/final-vs-v15-english.csv` covers 778,429 English recipes. 734,394 identical ingredient lists. 44,035 other lines. 21 other raw flags. Section 1 now uses 44,035. Section 4.2 still prints 44,039, which is the rebuild-round compare of 776,551 English recipes in `docs/results/rebuild-totals.csv`.
- Rebuild: `docs/results/rebuild-check.csv` keeps 794,260 original recipes, 0 missing. `docs/results/rebuild-check-exceptions.csv` has a header and no data rows. Per-recipe list: `reports/review-v3-22DEC2026/recipes-stored-vs-v0.csv`, last line 914,570 (914,569 data rows).
- Ready: `docs/results/ready-to-push.csv` has 747,033 ready in v0 and 697,365 in the original. `recipes-stored-vs-v0-by-site.csv` ALL SITES row matches. `docs/results/ready-changes-recipes.csv` has 56,824 data rows.
- Count gaps: `docs/results/reconcile-v15-counts.csv` shows 697,446 − 63 − 18 = 697,365. English in both databases: 778,429. 187 English recipes kept, not rebuilt.
- Other 22 December reruns, each with a file in `docs/results/`: template step `template-v15-vs-v0-3000.csv` (3,000 addresses, 2,938 results, 7 differ on Python 3.9); download check `gate-v15-vs-v0-3000.csv` (3,000 addresses, 0 differ); fresh clone `fresh-clone-vs-v0-1500-counts.csv` (1,447 recipes, both sides); review lists `review-lists-v15-vs-v0-29225.csv` (five lists, same rows and order); later recipes `new-recipes-by-run.csv` (117,294 + 1,542 + 1,473 = 120,309).
- Compounds off: glob finds no `compounds-added.txt` in v0. `phrase_scan.py` has no `compounds-added` match. `docs/results/compounds-on-vs-off-24000-counts.csv`: 23,295 recipes, both sides. The differences file has a header and no data rows.
- Push list without `items.csv`: `category_report.py` has no `items.csv` match.
- Reject program: `common/reject_domains.py` names `cc-templates.db`, `legacy-verify.db`, `legacy-hygiene.db`, `seed-bar.db` and `crawl-new.db`.
- Manifest regenerated: 38 `changed`, 162 `new here`, 5,156 `same`. `phrase_scan.py`, `reject_domains.py` and `category_report.py` are `changed`.
- Loader phrases: `loader_v2.py` still calls `load_phrases()`. `phase5/lines.py` still reads `recipes.db` and `phrase_memory` in `phase4.db`. `docs/results/phrases-vs-masters-counts.csv`: 909 of 242,477 English lines change. `phrases-vs-masters-lines.csv` has 909 data rows. The 21 December figure of 35 lines is withdrawn.
- Legacy databases still in use: `docs/results/legacy-db-use.csv`.

**CC - Feedback (23 Dec), point by point.**

- **Same code, same result:** agreed. Section 8 should use 28,311 and name the file.
- **Recipes the rebuild changed:** agreed.
- **Full English compare:** both figures are right, for two different compares. 44,039 is the rebuild-round compare of 776,551 recipes; 44,035 is the final compare of all 778,429 English recipes. Section 4.2 should say which is which, not drop one.
- **Rebuild:** agreed. `/Users/laura/GitHub-mini2025/recipe-pipeline/reports/review-v3-22DEC2026/` is not in git. It is on this computer only, because its files are too large.
- **Ready:** agreed. The line-level detail of the 3,578 recipes that are no longer ready is in `no-longer-ready-lines.csv` (47,313 rows) and `no-longer-ready-recipes.csv`.
- **Count gaps:** agreed.
- **Other reruns:** agreed. In the template file, 7 addresses differ under Python 3.9, all from the two sites learned in v0, and 10 under 3.13.
- **Compounds off, push list, manifest:** agreed.
- **Reject program:** agreed. It also deletes the site's rows in `phase5.db` (`recipes`, `recipe_processing`, `url_check`), which matters for the push point in 12.4.
- **Loader phrases:** agreed, with a limit. The 909 lines are measured at the loader step only, which reads amount and unit. What the capture then stores as food for those lines was not compared; see 13, item 3.
- **Legacy databases:** agreed.
- **23 December (PO): run results over 1 MB are kept out of git in v0.** Eleven files in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/` stay on disk only and are listed in v0's `.gitignore`. Among them are `changed-values-lines.csv`, `no-longer-ready-lines.csv`, `ready-changes-recipes.csv` and the two `page-check-*-pages.csv` files. The scripts in `tools/` write them again.
  - v0's history was rewritten to remove them. Every v0 commit id changed; the ids cited in this document are the new ones.
  - The old history is kept as `/Users/laura/GitHub-mini2025/recipe-pipeline-before-history-clean-23DEC2026.bundle`.
  - The PO force-pushed the cleaned history on 23 December. GitHub `main` is `858e1c5`, the same as local `main` (`git ls-remote` before the push, the push output, and `git status` after).
  - After the push, the old local references were removed and the history compacted: `.git` went from 145 MB to 105 MB, with a 42 MB compressed history.
  - The largest tracked files left are the master files `AND-OR-PHRASES.csv` (75 MB) and `not-main/HEADINGS.csv` (58 MB). No decision has been taken on them.

What remains wrong or unfinished in v0 is in 12.4.
- **Build, 28 Dec. Adapted:** the figures that apply to v0.1 are in `docs/results/v0.1-baseline-run.csv`. **Work done:** none needed; these are records of 22 and 23 December. **Backlog:** #647, #648

### 12.4 Remaining defects and unfinished work in v0

Each line is still true after the CC answers of 22 December, unless a check this evening closed it.

**Code and records**

- `README.md`: "copied without a change in behaviour." False. Three PO-requested edits and two new programs are in the tree (manifest).
- `pipeline/register.py` still says register is off by default. `pipeline/__main__.py` sets `register=True`.
- `docs/port/db-access.csv` has no `discovery.db` row. `pipeline/refresh.py` reads that file.
- `pipeline/README.md` runbooks still `cd` to `recipe-global-database`.
- `phase5/push_supabase.py` does not read `input/rejected-domains.csv`.
- `refresh.py` still skips missing lookup files without a stop.
- `phase5/lines.py` `load_phrases` still opens `phase4.db` without `mode=ro` and runs `CREATE TABLE IF NOT EXISTS phrase_memory`. Same as v15.
- `line_optional_v15.py` reads OPTIONAL-WORDS kinds `optional`, `heading` and `label` only. `OPTIONAL-WORDS.csv` has kind `to-taste`. `docs/results/to-taste-lines.csv` still counts `to taste` lines as required. PO decided on 21 December that `to taste` is optional (#645). The running capture code does not yet do that.
- `tools/raw_title_rule.py` writes `docs/results/raw-titles-by-rule.csv` (915 data rows: 417 `not decided by title`). `pipeline/raw_flag.py` does not call that rule. It still uses `is_raw_final.step`. `is_raw_final.py` still reads `IS-RAW-TITLE-CODES.csv`. PO decided raw-dish titles by words (#629). The running raw-flag code does not yet do that. PO: explain in human words what this means. We have two systems - which one does what? 

  **Answer.** Two programs exist. Only one runs when recipes are made.

  **What runs today.** `pipeline records` calls `pipeline/raw_flag.py`. That program calls `is_raw_final.step`. For the title, it looks the recipe name up in `input/masters/helper-files/IS-RAW-TITLE-CODES.csv`. That file holds titles a reader decided on 16 December (5,598 data rows). Code `R` means the title is a raw dish, so the recipe is raw. A title that is not in the file gets no title decision. The other steps then decide: salsa at the end of the title, a smoothie, a cooked main, or enough raw produce. A new title that was never read does not become raw from the title alone.

  **What does not run.** `tools/raw_title_rule.py` is a measure script. It decides a title by words: poke, ceviche, gazpacho, coleslaw, and the other words in the script. It writes `docs/results/raw-titles-by-rule.csv`. `raw_flag.py` does not call it.

  **Example.** `5 Minute Poke Bowl` is not in `IS-RAW-TITLE-CODES.csv`. Today the stored flag is not raw. The word rule would call it raw (`raw-titles-by-rule.csv`). PO decided titles by words (#629). The running code does not yet do that. That change is v1 item 2 in section 13.
- Loader still uses `recipes.db` phrases. PO asked for masters only (#647). Not done. The 909-line file is the measure. PO: explain in human words what this means.

  **Answer.** When a recipe is made, the loader first splits each printed line into amount, unit and the rest of the line. To find where the food starts, it uses a list of known food phrases from `recipes.db` and from the table `phrase_memory` (`phase5/lines.py` `load_phrases`, called by `loader_v2.context`). The food name itself is filled later from the masters. PO asked that the loader use the masters only (#647). That change is not in the running code.

  The measure is `docs/results/phrases-vs-masters-counts.csv`: 242,477 English lines were read; 909 would change if the masters replaced those phrases. Most of the 909 are a unit change (887). Example from `phrases-vs-masters-lines.csv`: `2 Bay leaves` today stores amount 2 and no unit. Masters only stores amount 2 and unit `leaves`. Another example: `1 cup mayonaisse` today stores 1 cup. Masters only stores no amount. That change is v1 item 3 in section 13.
- Seven templates still need Python 3.9. `docs/results/template-v15-vs-v0-3000.csv` shows Python 3.13 `PatternError` on `fitmomjourney.com` and `peninsula717.com`.
- Four sites have a template version and a JSON file under `phase4/cc-templates/pilot2/templates/`: `micoopkitchen.com`, `rouxtinerecipes.com`, `sweetfreedom.co.uk`, `vegweb.com`. Read-only query of `cc-templates.db`: each `domain.template_path` names that pilot2 file. `domain_run.template_for` looks in `templates/` and then `pilot2/templates/`. `apply.py` reads `templates/<domain>.json` unless `CCT_PILOT` is set. The live apply path is `pipeline templates apply` → `remeasure_loop.py` → `domain_run.py run`. On that path the four files are found. `dietghar.com.json` and `forkly.com.json` are in `templates/`. Those two have no `template_version` row and no `domain` row.
- `docs/results/domain-review-counts.csv` says "sites with a template" 4,709. This evening’s query of `cc-templates.db` found 4,710 distinct domains in `template_version`.
- `reports/phase4/phase5-ship-counts.json`: `passers_waiting` 699,039 at 21 December 12:52. Ready in v0 is 747,033.
- `category-report-19oct/` in v0 holds only `pushable-pages.csv` (glob). `po_pipeline_dashboard.py` reads `category-report.csv`.
- `reports/phase5/pre-push-check.csv` shows Homebrew Postgres 14.20 and `hosted rows recipes` 0.
- Method check still reads `input/b4-snapshot/ingredients.csv` and `input/food-lists/ingredients-master.csv` through `count_ingredients_lines.dictionary`. Both files are present.
- `adorit.online` is `pending` in `input/rejected-domains.csv`. The reject list has 67 data rows (68 lines with header).
- Two `hindustantimes.com` recipes sit outside `/lifestyle/recipe/` and are ready (`docs/results/hindustantimes.csv`).
- Language rulings of November are copied only for recipes that already have a stored non-English label (`records.py` `reviewed_languages`). A new recipe gets no such review. PO: explain why not . this should be part of ingest pipeline. 

  **Answer.** A new recipe is labelled from its own text. `loader_v2` calls `label_for` on the name, the ingredient lines and the method. `pipeline records` then runs `reviewed_languages`. That function copies a stored non-English label from `state/phase5.db` only when the same address already has a recipe row there. A new address has no such row, so nothing is copied.

  There is no review step for a new non-English label on this path. `phase5/recipe_language.py` can write `language-for-review-<stamp>.csv` when it is run as its own command. `pipeline records` does not run that command. If `classify` cannot decide, it returns an empty label, and the loader keeps the language it already had (often `en`).

  PO: this should be part of ingest. Ingest is unbuilt (12.0, 12.5). The 10 December ingest proposal covers look-up, add site and Add Back. It does not cover language review of a new recipe. Putting that review into ingest is a later build, when ingest is built. It is not in v0 today.
- `NON-LATIN.csv` is still written by each parallel part (section 7.4).
- `docs/results/rejected-leftovers.csv` lists leftover rows of rejected sites, including `cc.domain` rows. Deletion needs a PO go.
- **Build, 28 Dec. Adapted:** raw titles and the masters-only loader are open PO decisions, not decided corrections. **Work done:** the loader part is unchanged in `recipes/loader.py`; every point of this list is still open, except where noted at section 13. **Backlog:** #645, #629, #647, #644, #648, #650, #675, #677, #678, #680

**Live path not shown**

- Register, apply, push list and `records` on the 223 uploaded pages, on `crawl-new.db`, through to a recipe or a skip reason: not shown.
- Apply of pages with a saved page and no current template result: `docs/results/templates-status-22DEC2026.txt` says `due apply 1,686`. The 21 December count 82,782 pages was not re-queried this evening.
- Long unattended week: not shown.
- Reject button on a real site: not run (it deletes).
- Hosted push: out of scope for v0.
- **Build, 28 Dec. Work done:** none of the five was run. **Backlog:** #676, #635, #672, #675, #207

**Tests**

Saved log `docs/results/test-log-22DEC2026.txt`: Cursor’s command 1,277 passed, 9 skipped; `tools/run_tests.sh` all groups passed; four capture-v3 scripts fails 0.

This evening, Cursor’s command again: 11 failed, 1,265 passed, 10 skipped, 265.71 s. Failures: `test_cdx_hang_fix.py` `KeyError: 'cdx_urls'`; `test_live_t1_fetch`; `test_live_t2_render_and_screenshot` (Playwright); `test_run_pass_storage_state_opens_pool_when_t1_only` (`PermissionError` on staging); `test_orchestrate_main_unaffected_when_mirror_unset` (mirror not writable); six `test_pipeline_ship5g.py` tests `PermissionError` on `ps`. The saved 22 December log and this evening’s run disagree. The disagreement is not closed. `run_tests.sh` was not rerun this evening.

v0 `git status`: working tree clean. Latest commit `7718275` (trace of two cooking.nytimes.com recipes; `tools/pending_lines.py` and `tools/trace_lines.py`). `docs/results/trace-nytimes-pending.csv` is present.

**Build, 28 Dec. Work done:** closed. The suite passes outside the Cursor sandbox: 1,277 passed, 9 skipped before v0.1 (`docs/results/v0.1-tests-before.txt`) and 1,421 passed, 9 skipped now (`docs/results/v0.1-tests-leftover.csv`). **Backlog:** #655

**CC - Feedback (23 Dec) on 12.4, point by point.** Checks are read-only queries, greps and file reads on this computer, 23 December.

*Code and records*

- `README.md` **"without a change in behaviour":** confirmed (line 3). Text fix, first v1 step.
- `register.py`**:** its docstring still describes `pipeline run --register`; `__main__.py` says register is on by default. Text fix.
- `db-access.csv` **without** `discovery.db`**:** confirmed (0 rows).
- **Runbooks:** confirmed (12.2, item 5).
- **Push does not read** `input/rejected-domains.csv`**:** confirmed (no match in `phase5/push_supabase.py`). The effect is smaller than it reads: the reject program deletes the site's recipes from `phase5.db`, so a site rejected through the reject program cannot be pushed. The gap is a site put on the list by hand without running the program. Low risk; keep in v1.
- `refresh.py` **skips missing files:** agreed (section 7.4).
- `load_phrases` **opens** `phase4.db` **writable:** confirmed (`phase5/lines.py` line 147, `sqlite3.connect(DB)` and `CREATE TABLE IF NOT EXISTS phrase_memory`). This is more than "same as v15": every recipe run opens an input database for writing. Fix in the first v1 step: open it read-only. That changes no result while the table exists.
- `to taste`**:** confirmed. `OPTIONAL-WORDS.csv` has 4 rows of kind `to-taste`, and `phase5/line_optional_v15.py` reads only the kinds `optional`, `heading` and `label`. The PO decision (#645) is not in the code.
- **Raw titles:** the facts are right, but the PO calls this not decided ("we may need a hybrid"). So it is an open decision, not a defect; see 13, item 2.
- **Loader** `recipes.db` **phrases:** right; the PO has not confirmed the change (13, item 3).
- **Seven templates on Python 3.9:** agreed.
- `pilot2/templates/`**:** agreed. No result is wrong today: the live path finds the four files. Two loose JSON files (`dietghar.com`, `forkly.com`) have no version row. Low risk.
- **4,709 against 4,710:** one site difference between two counts made at different times. Not a defect; the next count should name its query.
- `phase5-ship-counts.json` **stale,** `category-report.csv` **missing:** agreed. The PO dashboard in v0 cannot show current figures until both are written.
- `pre-push-check.csv`**:** agreed; local Postgres only.
- **Method-check dictionary:** agreed. It is not the masters; whether to change it is a v1 decision (PO rule: foods from the masters only).
- `adorit.online`**,** `hindustantimes.com`**, rejected leftovers:** agreed; each waits for a PO deletion go.
- **Language of new recipes:** the facts are right; the conclusion is not. New recipes come in through `refresh` and `records`, not through ingest. A new non-English recipe whose language cannot be decided keeps `en` and can be pushed. That is a v1 check on the path, not an ingest feature. How many of the 120,309 new recipes took the fallback was not counted.
- `NON-LATIN.csv` **per part:** confirmed; it is the only file that differs between v0 and the labelling masters (12.2, item 3).
- **Build, 28 Dec. Work done:** checked again on 28 December: `pipeline/register.py`, `README.md`, the database list and the writable opening in `phase5/lines.py` are unchanged. **Backlog:** #648, #678

*Live path not shown:* agreed on all five points. Register on the 223 pages is the first of them to run (12.2, item 6).

*Tests:* the disagreement can be closed. On this computer, 23 December, the files with the 11 Cursor failures pass: `tests/test_cdx_hang_fix.py`, `pipeline/tests/test_pipeline_ship5g.py` and `tests/test_upload.py`, 68 passed and 3 skipped. The failures in the Cursor run were the errors of its sandbox: no network, no `ps`, no write access to `staging/` or `mirror/`. That last point is an inference from the error messages; the run here supports it. The full suite was not run again.

*Missing from 12.4.* Each of these is in v0 and is not listed above:

- **Heading share counts food lines without an amount as headings (#650).** In v0, 41,611 recipes are held for a heading share above 0.30 (`/Users/laura/GitHub-mini2025/recipe-pipeline/reports/push-holds-by-recipe.csv`). Example: cakejournal Apple Pie Fries, 3 of 9 lines, of which 2 are foods without an amount. The hold is stored nowhere, so the recipes cannot be listed or reviewed.
- **The** `and` **/** `or` **test reads text after a comma (#651, #573).** A line such as `½ medium onion, …, rinsed and drained again on paper towels` becomes `pending` with no food and is on no review list. It holds, for example, 23 cooking.nytimes.com recipes. The total number of such lines in v0 is not counted.
- **Push defects of section 7.3 (#641).** The letter removal damages 107 picture links and 1 address, and the push does not end by itself. Both must be fixed before a hosted push.
- **40 recipes held as "non-Latin letters" whose real cause is an empty food (#641).** The reason the push prints is wrong for them.
- **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #650, #651, #573, #641

### 12.5 Completeness of the path, and the 47 queued sites

PO: explain each of these also in product terms.

The path Cursor checks starts at sites already in `crawl-new.db` (12.0). Common Crawl discovery and first crawl of brand-new domains are omitted. Safari folder import stays out. Safari-tier sites stay in through refresh. Ingest / Add Back stays unbuilt until v1 or later.

**In product terms, each row of the table below.**

- **Common Crawl / graph discovery.** This is how new websites were found on the public web. It is omitted. The product does not add new sites from that search. Work starts from sites already in `crawl-new.db`.
- **First crawl of brand-new domains.** This is the first download of a site the pipeline has never visited. It is omitted. A site that is not already in `crawl-new.db` does not enter through v0.
- **Safari folder import.** This is loading pages saved from a Safari folder. It stays out. Those saved files are not a way into the product.
- **Safari-tier sites.** These are sites that need Safari to download. They stay in. `pipeline refresh` can still look for new addresses on those sites.
- **Refresh, download, upload, register.** For a known site: find new recipe addresses, download the pages, store them, and list each saved page. The code is present. The 223 pages of 21 December were stored and not listed as pages.
- **Learn and apply.** Learn a reading template for a site that has none. Apply the template to that site's pages. The code is present. 1,686 sites still wait for apply.
- **Make recipes.** Turn a page that is good enough into a recipe row: lines, foods, amounts, language, raw flag. `pipeline records` does this.
- **Local push.** Send ready recipes to the local copy of the catalogue. The code is present. The last saved check used local Postgres.
- **Hosted Supabase.** Send ready recipes to the live catalogue the app reads. Out of scope for v0. The live catalogue does not yet hold these recipes from this copy.
- **Update of a sent recipe.** Change a recipe that was already sent. Not built. A later correction would not reach the live catalogue.
- **Ingest / Add Back.** Add a new site, or put a dropped site back on the path. Unbuilt until v1 or later. Until then a new site cannot be added, and a dropped site cannot be restored, through this product.
- **47** `queued` **sites.** Known sites whose capture is unfinished. While they stay `queued`, refresh does not look for new addresses and download does not fetch them. Their old addresses stay skipped under the 20 October ruling.

Read-only query this evening, v0 `crawl-new.db`: 5 sites with `fetch_tier` `safari`: `loveandlemons.com` `crawling`, `nytimes.com` `closed`, `southernliving.com` `crawling`, `spendwithpennies.com` `crawling`, `tastesoflizzyt.com` `browser`.

| step | in v0 today | check |
| --- | --- | --- |
| Common Crawl / graph discovery | omitted (PO, 22 December). `a1_discover_cc.py` absent. `discovery.db` kept for refresh. | glob; `refresh.py` |
| First crawl of brand-new domains | omitted (PO, 22 December). `crawl/engine.py` and `crawl/load_batch.py` absent. | glob |
| Safari folder import | out. `fetch/import_collection.py` absent. | glob |
| Safari-tier sites | in through `pipeline refresh`. | query this evening |
| Refresh, download, upload, register | present. 21 December slice did not register. | logs; glob of `live-slice.db` |
| Learn and apply | present. 1,686 sites due apply. | `templates-status-22DEC2026.txt` |
| Make recipes | `pipeline records` | `records.py` |
| Local push | code present. Last saved check is local Postgres. | `pre-push-check.csv` |
| Hosted Supabase | out of scope for v0. `secrets/catalogue-loop.env` and `supabase/.temp/pooler-url` absent. | README; glob of secrets |
| Update of a sent recipe | not built (#207) | section 8 step 7 |
| Ingest / Add Back | unbuilt until a later go | proposal v2 |
| 47 `queued` sites | unfinished capture work | query this evening |

**The 47** `queued` **sites (read-only query this evening).** v0 `crawl-new.db` has 47 sites with `status` `queued`. v15 also has 47. Every v0 note is `new pipeline: join.db refetch (cc-fetch-backlog-SSOT-06OCT2026.md)`. Every one of the 129,898 addresses is `skipped`. `last_error` on all 129,898 is `H-29: old-store URL (verify.db / recipes.db via join.db list), not fetched (PO 20-OCT)`. Pending 0. Uploaded 0. `discovered_via` is `new:join:A` 74,767, `new:join:F` 54,916, `new:join:B` 213, `new:join:C` 2.

`crawl/a6_fetch.py` `PLAIN_PASS_SQL` takes only `crawling`. `pipeline/refresh.py` `NOT_DUE` includes `queued`. Refresh’s comment says queued means the first crawl has not run. The rows themselves are the 6 October join.db refetch load of known sites.

These 47 are not the 30 sites in `backlog-issues/598-queued-domains/queued-domains.csv`. That file lists other domains, starting with `cookpad.com`.

19 of the 47 have 944,781 rows in v0 `phase4.db` table `page`. `cookbooks.com` holds 879,907 of those. 12 of the 47 have 8,418 recipes in v0 `phase5.db`. Five of the 47 are in v0 `crawl.db` with status `done`: `177milkstreet.com`, `bbc.co.uk`, `ecurry.com`, `food.com`, `tablespoon.com`.

The unfinished work is the site status. While they stay `queued`, refresh does not look for new sitemap addresses and `pipeline run` does not download them. The H-29 addresses stay skipped under the 20 October ruling.

**CC - Feedback (23 Dec) on 12.5.**

- **Product terms:** clear, and agreed row by row.
- **Update of a sent recipe (#207):** this is the gap with the largest product effect once the hosted push starts. Every v1 correction after the first hosted push (to taste, raw titles, heading share, `and` / `or` lines) would change recipes the app already holds, and no path sends those changes. So it must be built before, or together with, the hosted push, not after it.
- **The 47** `queued` **sites:** take `cookbooks.com` out first; it is out of scope by PO ruling (12.0, item 4). It holds 879,907 of the 944,781 page rows quoted above. The other 46 then hold 64,874 page rows; the 8,418 recipes of 12 sites are not affected (`cookbooks.com` has 0 recipes).
- **Safari-tier:** agreed; `nytimes.com` is `closed`.
- **Build, 28 Dec. Adapted:** `pipeline refresh`, download and template reading stay off until v0.1 is accepted (PO, 28 December). **Work done:** none on the 46 sites, on learning or on the push. **Backlog:** #672, #677, #207

### 12.6 What "the same as last v15" means now

Last v15 local state on 21 December (`live-facts-21DEC.txt`): 794,260 recipes, 778,429 English, push-ready 697,446, `pushed` 0. This evening’s query still finds 794,260 recipes and `pushed` 0 in v15.

Same as last v15 code: supported for the 28,311 recipes in the 22 December sample, and for the 59,927 recipes counted in `old-code-and-v0-same-recipes.csv`.

Same as last v15 stored English rows: false for 44,035 recipes (`final-vs-v15-english.csv`).

Same as last v15 push set: false. v0 ready 747,033. v15 push test 697,365.

Same as last v15 hosted Supabase: no current hosted recipe set was shown. The saved pre-push check is local Postgres.

v0 `phase5.db` is no longer a copy of v15 `phase5.db`. After the rebuild it holds 914,569 recipes.

Section 1 still opens with "v0 works and gives the same results as v15." Same code holds. The stored corpus and the ready set differ, as the files above show.

**CC - Feedback (23 Dec) on 12.6.** Agreed. Section 1 should say it in one sentence: "v0 runs the v15 code with the same results; its database is newer than v15's: 914,569 recipes, 747,033 ready." The 697,446 against 697,365 is settled in `reconcile-v15-counts.csv` (63 empty names, 18 empty lines).

**Build, 28 Dec. Adapted:** the full check with v0 differs from the stored recipes in 5 of 912,691; v0.1 must differ in the same 5 (PO, 25 December). **Work done:** v0.1 is compared with v0, not with v15. **Backlog:** #674

### 12.7 What must be true before v0 is the only pipeline

1. PO go to freeze pipeline work in `recipe-global-database` and use only `recipe-pipeline`.
2. Shore-up items in 12.2, including a shown `mirror/` and a process listing that the old loops are not writing.
3. Register, apply, push list and `records` on the 223 uploaded pages, on `crawl-new.db`.
4. The 47 `queued` sites: either take that unfinished capture work, or record that they stay outside run and refresh.
5. Do not archive `recipe-global-database` until a site already in `crawl-new.db` has gone from address to a local recipe without the old repository. First crawl of brand-new domains is omitted.

These items belong to the first push or to v1, and do not by themselves keep the old repository as the place of work: section 10 items still open; the decided code changes (`to taste` #645, raw titles #629, masters-only loader #647); apply of the 1,686 waiting sites.

Until the freeze items are done, v0 can be used and v1 fixes can start in `recipe-pipeline`. All pipeline work should not yet leave `recipe-global-database`. Hosted Supabase does not yet hold the existing recipes.

**CC - Feedback (23 Dec) on 12.7.**

1. The go is given (12.2, item 1). The date is the PO's.
2. Closed by the checks of 23 December: no old loop is loaded, `mirror/` is shown, the old databases are unchanged since 19 December, and the masters are identical apart from `NON-LATIN.csv`. One question stays: which folder the PO edits the masters in (12.2, item 7).
3. Open. It is the only freeze item that needs a run, and that run needs a PO ok.
4. Take `cookbooks.com` out first (reject list). The other 46 need the PO's choice: capture them, or record that they stay outside run and refresh.
5. Agreed. Item 3 is that proof, if one of the 223 pages becomes a local recipe.

The last paragraph is right that the remaining work is v1 work. In practice no pipeline step writes to the old repository's databases any more: none has changed since 19 December. Its documents and the backlog cache are still committed there.

**Build, 28 Dec. Adapted:** after 23 December the old programs were running again and wrote to the old databases, so item 2 was open again until 28 December. **Work done:** items 1 and 2 are closed since 28 December; 3 and 4 are open; 5 stands. **Backlog:** #671, #672, #676, #677, #684

## 13. Work for v1 in recipe-pipeline

v1 is the next code of `recipe-pipeline` after v0. Work stays in that repository. `recipe-global-database` is not the place for these fixes.

Each item names the defect in section 12 and the check that closes it.

**Decided, not yet in the running code**

1. `to taste` optional (#645). Change the optional-line reader so kind `to-taste` is read. Rebuild affected recipes. Check: `to-taste-lines.csv` no longer counts those lines as required.
    - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #645
2. Raw-dish titles by words (#629). Wire `tools/raw_title_rule.py` into `pipeline/raw_flag.py`, or the same rule in `is_raw_final`. Check: the 915 titles in `raw-titles-by-rule.csv` get the rule result, and stored decided titles keep their answer. PO: not decided. we may need a hybrid.
    - **Build, 28 Dec. Adapted:** open PO decision, not decided. **Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #629
3. Loader reads foods and amount phrases from the masters only (#647). Check: rerun `tools/phrases_vs_masters.py`; the 909 lines are the before measure. PO: not confirmed. We need to understand losses from current system with migration to masters only eg. why `2 Bay leaves` today stores amount 2 and no unit. Masters only stores amount 2 and unit `leaves`. Thoser errors shoud not be happening at this point.
    - **Build, 28 Dec. Adapted:** open PO decision, not confirmed. The measure through to the stored food is not made. **Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #647

**v0 errors and stale records**

4. Align `pipeline/register.py` with `pipeline/__main__.py` (#648).
    - **Build, 28 Dec. Work done:** not done (checked 28 December). **Backlog:** #648
5. Put `discovery.db` into `docs/port/db-access.csv` (#648).
    - **Build, 28 Dec. Work done:** not done (checked 28 December). **Backlog:** #648
6. Point `pipeline/README.md` runbooks at `recipe-pipeline`. Correct `README.md` "copied without a change in behaviour."
    - **Build, 28 Dec. Adapted:** moved into v0.1, clean up (14.3, step 6). **Work done:** not done (checked 28 December). **Backlog:** #648, #652
7. Write `category-report.csv` and `category-report.md` in v0. Refresh `phase5-ship-counts.json` after the rebuild.
    - **Build, 28 Dec. Work done:** not done; the folder holds only the push list (checked 28 December). **Backlog:** #648
8. Make each path step stop when a required file is missing (section 7.4).
    - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #644
9. Push reads `input/rejected-domains.csv` (#644).
    - **Build, 28 Dec. Work done:** not done (checked 28 December). **Backlog:** #644
10. Seven templates: move the mid-pattern flag to the start. Read those sites again under one Python version.
     - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #644
11. Four template JSON files live under `pilot2/templates/`; `apply.py` reads `templates/` unless `CCT_PILOT` is set. Two JSON files have no version: `dietghar.com`, `forkly.com` (12.4).
     - **Build, 28 Dec. Adapted:** the four files move with the template lane of v0.1; the two files without a version are v1. **Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** noted on #652
12. `NON-LATIN.csv` written once after the eight parts join (section 7.4).
     - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #644

**Unfinished capture and recipe work**

13. Register the 223 uploaded pages, then apply, push list and `records`, on `crawl-new.db`.
     - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #676
14. Apply the 1,686 sites waiting for a template result (#635), then rebuild the push list and `records --new`.
     - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #635, #671
15. The 47 `queued` join.db refetch sites (12.5). Needs a PO go before any status change.
     - **Build, 28 Dec. Work done:** not started. No v1 step starts before v0.1 has passed. **Backlog:** #677
16. Two `hindustantimes.com` recipes outside `/lifestyle/recipe/`. Deletion needs a PO go.
     - **Build, 28 Dec. Work done:** waits for a PO go. **Backlog:** #675
17. Old rows of 33 rejected sites in `cc-templates.db`. Deletion needs a PO go.
     - **Build, 28 Dec. Work done:** waits for a PO go. **Backlog:** #675
18. `adorit.online` is on the reject list and not deleted.
     - **Build, 28 Dec. Work done:** waits for a PO go. The 1,747 recipes are still stored (checked 28 December). **Backlog:** #675, #567

**Open PO decisions that change the first local or later hosted push**

19. Section 10 items 2, 3, 5, 6, 7 and 8. Data files are in v0 `docs/results/`.
     - **Build, 28 Dec. Work done:** open. **Backlog:** #625, #679, #639, #641, #642, #643

**Out of v0, later go**

20. Hosted Supabase push.
     - **Build, 28 Dec. Work done:** not started. **Backlog:** #641
21. Update of a sent recipe (#207).
     - **Build, 28 Dec. Work done:** not started. **Backlog:** #207
22. Ingest / Add Back.
     - **Build, 28 Dec. Work done:** not started.
23. ~~Common Crawl discovery and~~ first crawl of brand-new domains.
     - **Build, 28 Dec. Work done:** not started; omitted (PO, 22 December).
24. Safari folder import.
     - **Build, 28 Dec. Work done:** not started; out (PO, 22 December).

A v1 change runs on the sample, then on all recipes, as section 8 already says. Finished recipes are not edited by a side script.

**CC - Feedback (23 Dec) on section 13, item by item.**

*Decided, not yet in the running code*

1. `to taste`**:** agreed; decided by the PO (#645). The check is right. Add one more: the raw flag is set again for the changed recipes, because it does not count optional lines (section 7.1).
2. **Raw titles:** move this item to the open decisions; the PO has not decided it. The data for a hybrid exists, so it can be measured before the decision: keep the stored code from `IS-RAW-TITLE-CODES.csv` where a title has one, and use the word rule only for titles without one. Of the 915 titles in `raw-titles-by-rule.csv`, 417 are not decided by the title rule.
3. **Masters-only loader:** move to open decisions as well; the PO has not confirmed it. On the PO question about `2 Bay leaves`:
   - With the masters only, `bay` is a master food, and `leaves` is a count unit in the PO's `UNITS.csv` (row 104, example `2 leaves bay leaves`). So the reader stores amount 2, unit `leaves`.
   - Today `bay leaves` is a known phrase from `recipes.db`, so the whole `bay leaves` is taken as the food and no unit is stored.
   - So the masters-only change does not create a new error. It shows that the reader's result depends on which phrase list it reads. Which reading is wanted for such lines is the PO's to decide.
   - The 909-line measure stops at the loader. Before a decision, the same 909 lines need a measure through to the stored line (amount, unit, food and master food), with and without the change. That extends `tools/phrases_vs_masters.py`; it is not done.

*v0 errors and stale records*
4. to 7. Agreed. These are text and record fixes with no effect on results; together they make the first v1 step. Add the read-only opening of `phase4.db` in `phase5/lines.py` (12.4).
8. **Stop on a missing file:** agreed, but it is larger than it reads: it touches every path step. Each stop needs a test of its own.
9. **Push reads the reject list:** agreed; low risk (12.4).
10. **Seven templates, one Python version:** agreed. The 3 template failures under Python 3.13 must be 0 before the switch.
11. `pilot2/` **templates:** agreed; low risk.
12. `NON-LATIN.csv` **once:** agreed.

*Unfinished capture and recipe work*
13. **The 223 pages:** the first run of the whole path in v0, and the last freeze item. Needs a PO ok to run.
14. **Apply of 1,686 sites:** agreed. It is the longest run (#635). It should come after items 4 to 12, so it runs on corrected code once.
15. **The 47** `queued` **sites:** take `cookbooks.com` out first (12.0, item 4).
16. to 18. Deletions; each needs a PO go. They were put to the PO on 22 December.

*Open PO decisions:* 19. Agreed. Items 2 and 3 above, and the question in #650 (whether food lines without an amount count as headings), belong here too.

*Out of v0:* 20. to 24. Agreed. Item 21 (update of a sent recipe) must come before or with item 20 (12.5).

**Build, 28 Dec. Work done:** as at each item above.

**Missing from section 13.**

- **#653, decided (PO, 20 December 12:32):** the capture takes every amount from the printed line; "a stored amount is never copied, also when the reader finds none". The ruling is restated in `/Users/laura/GitHub-mini2025/recipe-global-database/CC-RECIPE-DOMAIN-URL-DB-FLOW-v2-20DEC2026.md` (line 517, and best practice, item 1).
  - The change (`AmountReader` / `current_line`) was built on 20 December but left uncommitted, because 4 old capture tests failed. Their fixtures `mint` and `zzqfood` store quantity 1 on lines that print no amount.
  - v0 was copied from the committed code, so v0 still copies stored amounts.
  - For v1: carry the change into `recipe-pipeline`, correct the fixtures, then measure on the sample and on all recipes, with a before and after file per line.
- **#650:** store the heading-share hold, so the 41,611 held recipes can be listed and reviewed.
- **#651 and #573:** `and` / `or` lines, including connectors in text after a comma.
- **#641:** the push defects (damaged links, a push that does not end, and the wrong hold reason for 40 recipes). They must be fixed before item 20.
- **Language check of new recipes on the path (12.4).**
- **The PO pushes both repositories,** so that v0 and its result files are on GitHub.
- **Build, 28 Dec. Adapted:** found since, also for v1: an invisible character in front of an amount; a comma behind a unit word; the publication date from the old database; old file names in the recipe data. **Work done:** none of the v1 changes here is started. `recipe-pipeline` was pushed on 23 December. **Backlog:** #653, #650, #651, #573, #641, #678; new: #667, #668, #670, #660

**Initial order for v1.** A proposal, for the PO to approve or change. Each step is measured on the sample, then on all recipes:

- **Step 0, close v0.** Commit this review. The PO pushes `recipe-pipeline` and `recipe-global-database`. The freeze date is set.
  - State on 23 December:
    - `recipe-pipeline` is committed, pushed and clean.
    - `recipe-global-database` is pushed except for its last commit. Two data files are left for the PO: an edit of `ingredient-cleanup/CURSOR-STEP3-PHRASES-14NOV2026.csv`, and the never-committed `ingredient-cleanup/CC-shared-cleanup-v14/headings-caught-v14a.csv`.
    - No freeze date has been set.
- **Step 1, changes with no effect on results.** Items 4 to 12, plus the read-only opening of `phase4.db`. Check: the 29,225-page sample gives the same result as before.
- **Step 2, the live proof.** Item 13 on the 223 pages, with a PO ok. That closes the freeze.
- **Step 3, decided result changes.** Amounts from the printed line only (#653), `to taste` (item 1), the `and` / `or` lines after a comma (#651), and the push defects (#641). Each change gets its own before and after file.
- **Step 4, apply of the 1,686 sites** (item 14), then `records --new`.
- **Step 5, PO decisions.** Raw titles (item 2), the masters-only loader (item 3), heading share (#650) and section 10. Each comes with its measure first.
- **Step 6, hosted push.** Update of a sent recipe (item 21) before or with the hosted push (item 20).
- **Build, 28 Dec. Adapted:** step 2 is best decided together with the pages the old programs added. Item 6 of step 1 is done in v0.1. **Work done:** step 0 is done except for the freeze date. Steps 1 to 6 are not started. **Backlog:** #671, #676

**Change of 23 December (PO):** v0.1 comes between step 0 and step 1. It puts each step in one standalone file (section 14). No v1 step starts before v0.1 has passed. v0.2 follows v0.1: it moves the backlog and its flow to `recipe-pipeline` (section 15).

**Build, 28 Dec. Work done:** v0.1 is running; see section 14.

## 14. v0.1: one standalone file per step (PO, 23 December 2026)

PO, 23 December: "this needs to be rather v0.1 or whatever version is next. we cant start new build if we have all this to clean up. we need standalone, independent, SINGLE files, not chains of loaded files."

v0.1 changes how the code is laid out. It does not change what the pipeline produces. Backlog item #652 holds the rest of the clean-up (unused data files, review scripts in `tools/`).

**Build, 28 Dec. Work done:** loader, capture, leftover pass, review lists, line writer and raw flag are done; the other steps are open. **Backlog:** #652

### 14.1 What is there today (measured 23 December, corrected the same day)

Scripts: `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/chain_inventory.py` and `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/chain_functions.py`. They read and parse the tracked Python files; they run nothing. Results, all in `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/results/`:

- `version-chains.csv`: one row per file, with its family, version, whether a pipeline command reaches it, its lines and the project modules it imports.
- `version-families.csv`: one row per family with more than one file.
- `runtime-patches.csv`: one row per place where a file replaces a function or value of another module while the program runs.
- `chain-functions.csv`: every function and class of the files in scope.
- `chain-takes.csv`: every name a file takes from another module, and the file where it is defined.
- `chain-function-diffs.csv`: functions defined in two or more reached versions of a family, and whether the code is the same.

Correction of 23 December. The first count read file names in docstrings as scripts the program starts. It gave 69 reached files, 23,076 lines and 56 patches, and it described the line JSON writer as a chain of 10 files. Both were wrong.
- `ingredient_json_write_v15.py` is one file: its docstring says the v4 to v12 functions it reaches "at run time [are] copied in".
- Its versions `_v4` to `_v13` are leftover files that nothing loads.

Findings:

- 384 tracked Python files. 23 step families have more than one file. 44 files in those families are reached by a pipeline command, with 12,728 lines.
- **Leftover versions that nothing loads:** 26 files, about 10,700 lines. Among them:
  - the capture body `CC__capture_body_v3_8`, `_v3_12`, `_v3_14a` and `_v3_14c` (7,126 lines);
  - the line JSON writer `_v4` to `_v13`;
  - `ingredient_lines_v3`, `lines_v14`, `line_rules_v3`, `item_amounts_v3` and `_v4`, `line_optional_v14`, `line_state_v14`, `masters_io_v14`, `paths_v14`, `optional_line_key.py` and `helpers_ship.py`;
  - `recipe-language/lexicon.py` and `lexicon_v14.py`.
  - The list is in `version-chains.csv` (families with more than one file, reached = no).
- **Several versions of the same step running in one pipeline run.** This is the main problem:
  - The load step (`pipeline/records.py` → `phase5/loader_v2.py`) reads lines with `ingredient_lines_v2`, `line_rules_v2`, and the unversioned `lines`, `phrase_scan`, `rule_score`, `line_heading` and `foodname`.
  - The line JSON writer (`ingredient_json_write_v15.py`) reads the same lines with `ingredient_lines_v15`, `line_rules_v15`, `lines_v15`, `phrase_scan_v15`, `rule_score_v15`, `word_sets_v15`, `quantities_v15` and `item_amounts_v15`.
  - `phase5/helper_lists.py`, which the writer imports, loads `ingredient_lines_v4`, `lines_v3`, `lines_v4`, `rule_score_v4` and the unversioned `quantities`.
  - The capture (`CC__capture_body_v3_15.py`) imports both `line_optional.py` and `line_optional_v15.py`.
  - The push (`phase5/push_supabase.py`) and other steps import the unversioned `loader.py`.
- **Code that differs between versions in use** (`chain-function-diffs.csv`): 29 functions differ, and 60 same-named functions are identical.
  - `ingredient_lines`: 14 differ, among them `extract`, `line_amount`, `_units`, `amount_shape`, `or_alternatives` and `scan_list`.
  - `lines`: 6 differ (`split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods`, `approved_foods`).
  - `loader`: 3 differ (`main`, `read_pages`, `context`).
  - `line_rules`: 2 (`apply`, `catalogue`). `phrase_scan`: 1 (`index`). `rule_score`: 1 (`foods_on_line`). `cc_loop`: 2 (`main`, `candidates`).
  - In `brand_split`, `foodname`, `line_heading`, `line_optional`, `quantities` and `word_sets`, every function is the same in all versions.
- **38 run-time patches in reached files:**
  - 28 in `phase5/helper_lists.py`. It installs the `UNITS`, `LINE`, `split`, `PLUS_MID`, `UNIT_WORD`, `KEEP_IN_FOOD`, `KEEP_IN_FOOD_PHRASES`, `qualifier_table` and `WORDS` values from the helper CSV files into `ingredient_lines_v4`, `lines_v3`, `lines_v4`, `rule_score_v4` and `quantities`.
  - 4 in `pipeline/templates_probe.py`, 2 in `pipeline/raw_flag.py`, 2 in `phase5/holdout_match.py`, 1 in `phase4/cc-headless/fix_round.py` and 1 in `phase4/cc-headless/cc_loop_v2.py`.
  - A patch means the code a reader sees in a file is not the code that runs.
- How "reached" is counted:
  - The script starts from `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/port/used-files.csv`.
  - It then adds every module a reached file imports, and every script a reached file names in a string other than a docstring. `pipeline/records.py`, for example, starts the capture, the leftover pass and the line JSON writer as separate programs.
  - This is a reading of the code. A file loaded under a name built while the program runs would be missed. The traced run in 14.3, step 1 settles this.
- What this means for "same results": a merge into one file per step can only keep the results unchanged if it keeps each behaviour that differs, under its own name, for the caller that uses it today. Choosing one version for all callers changes results; that is a v1 decision.
- **Build, 28 Dec. Adapted:** 60 functions with the same code can still act differently, because they read different fixed values. Their values are compared in `docs/results/chain-module-values.csv`. A trace of the runs settled what is opened: `docs/results/v0.1-trace-vs-inventory.csv`. **Work done:** the inventory was corrected on 26 December and written again: 193 reached files, 27 leftover version files (count on #655; `docs/results/v0.1-inventory-fix.csv`). **Backlog:** #655

### 14.2 Target

1. **One file per step, without a version in its name.** For example `phase5/ingredient_json_write.py`, `ingredient-cleanup/capture-v3/capture_body.py`, `phase5/lines.py`. The pipeline commands call these names. PO: can we also remove these inherited directories and make this a truly clean, well organized pipeline? 
   - **Build, 28 Dec. Adapted:** yes, the old folders go (PO). `recipes/` takes the recipe steps, `templates/` the template steps, `download/` search and download. `pipeline/`, `common/`, `tools/`, `tests/` and the data folders stay. The example names in this point are replaced: the capture is `capture.py`. The approval of a path list was dropped on 28 December: "no point in the list this is a file by file migration" (PO). **Work done:** `recipes/loader.py` and `recipes/capture.py`. **Backlog:** #652, #656
2. **No chains.** No file imports an older version of its own step.
   - **Build, 28 Dec. Adapted:** it means: no load of an older version of the same step (PO, 25 December). A step may still use shared files. **Work done:** holds for every file in `recipes/`.
3. **No run-time patches.** No file replaces a function or value of another module. `runtime-patches.csv` has 0 rows for reached files.
   - **Build, 28 Dec. Work done:** holds for every file in `recipes/`. The patches in `phase5/helper_lists.py`, the raw flag and the templates are open.
4. **Readable top to bottom.** What a step does to a recipe line can be read in its one file and is annotated for human review.
   - **Build, 28 Dec. Work done:** the flow map in `docs/flow-map/` shows what happens to a line in each step. The map of every function comes at the end. **Backlog:** #669
5. **No code of dropped approaches.** The pipeline loads no file of the local-model (qwen) approach. Checked on 23 December:
   - `phase4/working_set.py` loads `phase4/sites_run.py`. That file holds both the template run and the overnight model run of 6 October.
   - `sites_run.py` imports `QWEN_SYSTEM` from `phase4/gold_exam.py` (which loads `phase4/gold_set.py`) and `render` from `phase4/qwen_examples.py`.
   - The template step uses `Page` and the line-reading functions (`_line_text`, `repeated_lines`, `box_holding_lines`, `BULLET`, `_fn`, `_name`, `_t`) of `phase4/qwen_tools.py`, through `sites_run.py`, `line_rows.py`, `title_heads.py` and `working_set.py`.
   - The "DEAD CODE" notes committed in the old repository (`3dae1e99f`) are therefore wrong for `qwen_tools.py`.
   - Work: move the page reader into a file of its own; split the template run out of `sites_run.py`; then delete `gold_exam.py`, `gold_set.py`, `qwen_examples.py`, `qwen_tools.py` and the model run from `recipe-pipeline` (PO deletion go).
   - Check: the template compare on the 3,000 pages and the sample compare show 0 differences.
   - **Build, 28 Dec. Work done:** not started. The baseline trace shows that no step opened `gold_exam.py`, `gold_set.py`, `qwen_examples.py`, `qwen_tools.py` or `sites_run.py` (`docs/results/v0.1-trace-vs-inventory.csv`). **Backlog:** #652
6. **No old files.** Old versions and unreached files are removed from v0.1. Git history keeps them. Each removal needs a PO deletion go.
   - **Build, 28 Dec. Adapted:** `phase5/loader_v2.py` is not deleted (PO, 28 December). `phase5/loader.py`, the October program, stays until the files that use it are moved. **Work done:** the test `phase5/test_loader_v2.py` was deleted (PO go, 28 December). Replaced files that are still on disk are listed in `docs/results/v0.1-removed-files.csv`. **Backlog:** #652
7. **Same results.** Every stored recipe and every ingredient line is the same as in v0.
   - **Build, 28 Dec. Adapted:** the full check must give the same 5 differences as v0, not 0 (PO, 25 December). **Work done:** loader, capture and leftover pass: 0 differences on the sample (`docs/results/v0.1-check-loader.csv`, `docs/results/v0.1-check-capture.csv`, `docs/results/v0.1-check-leftover.csv`). **Backlog:** #661, #674

Open PO choice: may steps share helper files? The words "independent" and "single" allow two readings:

- **A. Shared helpers allowed.** Code used by several steps, such as reading the masters (`phase5/masters_io.py`) or the folder paths, stays in one helper file. Each helper has one version, is imported plainly and is never patched.
- **B. Fully self-contained.** Each step file carries every helper it uses. The same code then sits in several files, and a fix has to be made in each of them.
- PO: what is best practice? 
- **Build, 28 Dec. Adapted:** A was chosen (PO, 25 December): shared helpers, one version of each, imported plainly, never patched. **Work done:** applied since. **Backlog:** #656

### 14.3 Work, in order

1. **Baseline.** Commit v0 as it is. Run every pipeline command on the 29,225-page sample with the current code, with the file trace on (`TRACE_FILES`, `tools/trace/`).
   - The trace lists every file that is read.
   - The outputs are kept as the baseline: recipes, line JSON, review lists and push list.
   - **Build, 28 Dec. Adapted:** commands that download, push, learn or apply were not run (PO, 25 December). The push list is the ready list of the sample. The review lists are saved as sample copies. **Work done:** done on 28 December. Sample, template sample and download sample give the same results with and without the trace; the full check with v0 is recorded. Files: `docs/results/v0.1-baseline-run.csv`, `docs/results/v0.1-command-traces.csv`, `docs/results/v0.1-full-check-v0-totals.csv`. The outputs are kept in `work/v0.1-baseline`, on this computer only. **Backlog:** #663, #673, #674
2. **Merge one family at a time, in run order.** The order is loader, capture body, leftover pass, line JSON writer, raw flag, then the shared `phase5` files. For each family:
   - delete the leftover versions that nothing loads (PO deletion go);
   - where versions in use are identical, keep one file under the name without a version;
   - where versions in use differ, keep each differing behaviour under its own name in the one file, for the caller that uses it today (14.1);
   - put the code a patch installs in place of the code it replaces;
   - drop code that nothing calls.
   - The detailed plan, file by file and function by function, is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-23DEC2026.md`.
   - Nothing else changes, not even a known defect. Known defects are v1 work.
   - **Build, 28 Dec. Adapted:** each step goes straight into its new folder, is tested and compared, and only then comes the next (PO, 28 December). Code that programs write into the recipe data as text, such as `phase5/loader_v2.py`, stays as it is, because changing it would change stored rows. **Backlog:** #652, #660. **Work done, per step:**
     - ✅ **Loader**, `recipes/loader.py`. Sample: 0 differences in recipes, ready list and review lists. Tests: 1,443 passed, 9 skipped (`docs/results/v0.1-tests-loader.csv`). New test: `tests/test_recipes_loader.py`.
     - ✅ **Capture**, `recipes/capture.py`: the capture, its start file and `helpers_ship_v15.py` in one file. Sample: 0 differences in 28,311 recipes and 299,616 lines. Tests: 1,420 passed, 9 skipped (`docs/results/v0.1-tests-capture.csv`). `tests/test_recipes_capture.py` holds all earlier checks. Six names that nothing used were dropped (`docs/results/v0.1-dropped-functions.csv`). The older capture files wait for a deletion go.
     - ✅ **Leftover pass**, `recipes/leftover.py`: the existing code of `ingredient-cleanup/capture-v3/leftover_pass_v15.py`, with the same rules. Compared as parsed code, only the folder path, the imports, one argument nothing used and two error texts differ. Sample: 0 differences in 28,311 recipes and 299,616 lines, in the ready list and in the review lists (`docs/results/v0.1-check-leftover.csv`, `docs/results/v0.1-check-leftover-reverse.csv`, `docs/results/v0.1-check-leftover-ready.csv`, `docs/results/v0.1-check-leftover-review.csv`). Tests: 1,421 passed, 9 skipped (`docs/results/v0.1-tests-leftover.csv`). `tests/test_recipes_leftover.py` holds all 37 earlier checks. The old file and its test stay on disk.
     - ✅ **Review lists**, `recipes/build_to_classify.py` (TIES, TO-CLASSIFY, LEFTOVERS, UNCLEAR) and `recipes/write_headings_csv.py` (HEADINGS): new files with the existing code. Compared as parsed code, only the paths, the imports and the program's own name in the `review` column differ. The old programs are unchanged and stay on disk (PO, 28 December). Sample: 0 differences in 28,311 recipes and 299,616 lines, in the ready list and in the five review lists (`docs/results/v0.1-check-review-files.csv`, `docs/results/v0.1-check-review-files-reverse.csv`, `docs/results/v0.1-check-review-files-ready.csv`, `docs/results/v0.1-check-review-files-review.csv`). Tests: 1,432 passed, 9 skipped (`docs/results/v0.1-tests-review-files.csv`). `tests/test_recipes_build_to_classify.py` holds all 33 earlier checks; `tests/test_recipes_write_headings_csv.py` is new, because the headings program had no test.
     - ✅ **Line writer**, `recipes/ingredient_json_write.py`: a new file with the existing code. Compared as parsed code, only message texts and the program's own name differ. The earlier program is unchanged and stays on disk. Sample: 0 differences in 28,311 recipes and 299,616 lines, in the ready list and in the review lists (`docs/results/v0.1-check-line-writer.csv`, `docs/results/v0.1-check-line-writer-reverse.csv`, `docs/results/v0.1-check-line-writer-ready.csv`, `docs/results/v0.1-check-line-writer-review.csv`). Tests: 1,535 passed, 9 skipped (`docs/results/v0.1-tests-line-writer.csv`). `tests/test_recipes_ingredient_json_write.py` holds every earlier check; the values of the earlier writers v4, v7 and v13 are fixed values in `tests/fixtures/ingredient_json_write_values.json`. ‼️ The amount reader it uses still takes plural endings off food words: REMOVE IN v1 (#687).
     - **Replaced files moved to `old/` by the PO, 28 December,** with their subfolders: twelve from `ingredient-cleanup/capture-v3/`, three from `phase5/`. Then 33 more: 15 from `phase5/`, two from `ingredient-cleanup/capture-v3/`, `pipeline/raw_flag.py`, and all 15 programs of the two raw flag folders. Still in `ingredient-cleanup/capture-v3/`, because tests use them: `optional_align_report_v3_12.py`, `run_step6_v15.sh`, `test_optional_align_e2e_v15.py`.
     - ✅ **Raw flag**, `recipes/raw_flag.py`: `pipeline/raw_flag.py` and the part of the two raw flag folders that runs, in one file, with the same rules. The one-time measuring code of those folders is not taken over (`docs/results/v0.1-dropped-functions.csv`); the missing answer file (#654) belonged to it. Sample: 0 differences in 28,311 recipes and 299,616 lines, in the raw flags, the ready list and the review lists (`docs/results/v0.1-check-raw-flag.csv`, `docs/results/v0.1-check-raw-flag-reverse.csv`, `docs/results/v0.1-check-raw-flag-ready.csv`, `docs/results/v0.1-check-raw-flag-review.csv`). Tests: 1,472 passed, 9 skipped (`docs/results/v0.1-tests-raw-flag.csv`). `tests/test_recipes_raw_flag.py` is new, because the raw flag had no test. ‼️ Its search for a food word in the method and in the title also takes plural endings off: REMOVE IN v1 (#687).
     - **Shared helpers:** not started. One version of each; where versions differ, each behaviour is kept for the step that uses it today, and shown to the PO as a list for v1.
     - **Templates:** not started. Includes taking the local-model code out.
     - **Download:** not started. A live download is not run (PO, 25 December), so this move is covered by tests and the download sample only.
3. **Check each family before the next.**
   - The step's own tests pass.
   - `tools/code_compare.py` runs the merged code and the v0 code on the sample.
   - `tools/compare_records.py --by-key` then shows 0 differences in every product column and every ingredient-line key.
   - **Build, 28 Dec. Adapted:** the option `--by-key` does not exist; `tools/compare_records.py` compares by key anyway. The check is `pipeline records --dry` on the sample against the saved baseline, not `tools/code_compare.py`. The compare is run in both directions, because it passes when a recipe is missing on one side. **Work done:** done for loader, capture and leftover pass, in both directions, with the ready list and the review lists (`docs/results/v0.1-check-capture.csv`, `docs/results/v0.1-check-capture-reverse.csv`, `docs/results/v0.1-check-capture-ready.csv`, `docs/results/v0.1-check-capture-review.csv`). **Backlog:** #657, #659
4. **Check the layout.** `tools/chain_inventory.py` shows no family with more than one reached file and 0 patches in reached files. The trace shows that no old version file is opened.
   - **Build, 28 Dec. Work done:** not started. For loader, capture and leftover pass the trace shows that no replaced file is opened.
5. **Full check.**
   - `tools/full_check.py` rebuilds all pushable recipes with v0.1 and compares them with the stored v0 recipes: 0 differences.
   - The same holds for the push list (`tools/compare_push.py`), the raw flag (`tools/raw_flag_compare.py`), the review lists (`tools/review_lists_compare.py`) and the template step on the 3,000 pages of `template-v15-vs-v0-3000.csv`.
   - **Build, 28 Dec. Adapted:** the bar is the same 5 differences as v0. Push list and raw flag are compared between v0 and v0.1 on this computer, not with Supabase (PO, 25 December). The review lists are compared with `tools/review_copies.py`. **Work done:** not started for v0.1. The run with v0 is done: 912,691 recipes, 5 differ (`docs/results/v0.1-full-check-v0-differences.csv`). **Backlog:** #661, #674
6. **Clean up.**
   - Tests that import old versions import the single file instead.
   - `docs/port/used-files.csv` is written again. `README.md` names the file of each step.
   - The old files are removed, with the PO deletion go.
   - **Build, 28 Dec. Adapted:** no test case is removed. Files that no step uses are listed for the PO before anything is deleted. **Work done:** part done: the tests of loader, capture and leftover pass use the new files (`docs/results/v0.1-tests-rewritten.csv`). **Backlog:** #652, #648
7. **Map of every file and function, for human review (PO, 23 December).** "v0.1 is going to require COMPREHENSIVE product / human facing annotation … of EVERY SINGLE file use - and specific function / code use within each file - for human review."
   - **Scope:** every tracked file of `recipe-pipeline` after the merge: code, data files read by the pipeline, and config.
   - **Per file:**
     - what it is for, in product words: which recipe or app result it decides;
     - which pipeline command uses it, and at which step;
     - what it reads (files, databases, tables) and what it writes;
     - which files it imports, and which files import it.
   - **Per function** within each code file:
     - what it does, in plain words;
     - which recipe fields or line keys it sets or changes, if any;
     - which functions call it.
     - Any PO ruling it carries is named with its date, for example "PO 20 Dec 12:32: a stored amount is never copied".
   - **Per data file:** what it holds, who maintains it (the PO or a program), and which functions read it.
   - **How it is produced:**
     - A script, a new `tools/code_map.py`, writes the facts that can be counted from the code: files, functions, calls, imports, file and database access. It reads the files only.
     - The plain-word descriptions are written by reading each function. They are not guessed from names.
     - Every description cites the file and line it describes.
   - **Form:** the PO's to set. A proposal: one markdown file per pipeline step, in run order, plus one index file, under `docs/code-map/`. The counted facts also go in a CSV that a check compares with the code, so the map cannot go stale silently.
   - **When:** after the merge, so that only the final files are described, not the leftover versions and parallel copies that v0.1 removes. The inventory files of 14.1 already describe the chains.
   - **Build, 28 Dec. Adapted:** a map of the flow was made before the clean-up: `docs/flow-map/`, one file per step, with charts and real example lines (PO, 23 to 28 December). The map of files and functions still comes after the moves. `docs/code-map/` remains a proposal. **Work done:** the code map is not started. **Backlog:** #664, #666, #669
8. **Record.** Commit, then a local tag `v0.1` (the PO pushes). Record the results in this document.
   - **Build, 28 Dec. Adapted:** the record goes into this repository; the PO names the file when it is reached (PO, 26 December). **Work done:** not started.

### 14.4 Acceptance

- The map covers every tracked file and every function. A check lists any file or function in the code that is missing from the map, or in the map but gone from the code: 0 rows.
- The PO has reviewed the map.
- **Build, 28 Dec. Work done:** the code map is not started. The flow map check shows 0 rows (`docs/flow-map/check.csv`). **Backlog:** #669

- `version-families.csv` has no family with more than one reached file.
- `runtime-patches.csv` has 0 rows for reached files.
- The sample compare and the full compare show 0 differences in every product column and every ingredient-line key. The counts of ready, held and pushable recipes are the same as in v0.
- The template compare on the 3,000 pages is the same as in v0.
- The test suite gives the same result as before v0.1. The counts before and after are recorded.
- Every tracked Python file is reached by a pipeline command, or is a test, or is a review script outside the pipeline folders (#652).
- **Build, 28 Dec. Adapted:** the full compare must show the same 5 differences as v0, not 0. The 99 stored recipes are outside it. **Work done:** not reached. State: loader, capture and leftover pass have one file each; the tests pass; the sample shows 0 differences. **Backlog:** #661, #674, #652

Runs: steps 1, 3 and 5 write v0 work folders and v0's own databases. They need a PO ok to run.

**Build, 28 Dec. Adapted:** v0.1 runs do not write to the databases of recipes; they write work folders, and the capture rewrites `NON-LATIN.csv`, which is put back. **Work done:** the go for the baseline and for the loader, capture and leftover checks was given and used on 28 December. Every later run needs its own go. **Backlog:** #644

## 15. v0.2: the backlog and its flow move to recipe-pipeline (PO, 23 December 2026)

Goal: `recipe-global-database` becomes a real archive. Nothing is committed there any more, and the PO can archive it on GitHub (read-only).

**Build, 28 Dec. Work done:** not started; it follows v0.1. **Backlog:** #684

### 15.1 Why it is needed (checked 23 December)

- The backlog issues live in the GitHub repository `virtualaura/recipe-global-database`. GitHub makes the issues of an archived repository read-only, so the backlog could no longer be changed.
- `tools/backlog_sync.py` (903 lines) names that repository in one place: line 36, `OWNER, NAME = 'virtualaura', 'recipe-global-database'`.
- Every backlog change rewrites the cache `backlog-issues/BACKLOG.csv` and `backlog-github.json`, which are committed in the old repository.
- The board is a GitHub project owned by the user `virtualaura`, not by the repository. It can be linked to more than one repository.
- `backlog-issues/` is 247 MB, mostly CSV evidence, with 15 item folders and the docs folder.
- The cache holds about 620 items: about 450 in Backlog, 53 in Need PO Feedback, and about 100 closed in some form (Done, Done - Agent, Closed - Superseded, Abandoned). This count is from a rough read of the cache. `backlog_sync.py counts` gives the exact one.
- **Build, 28 Dec. Adapted:** the cache holds 650 items on 28 December. One stream has reached GitHub's limit of 100 items per parent, so new items of this work need another stream. **Work done:** none. **Backlog:** #684, #591

### 15.2 Target

1. The backlog issues that still apply to the pipeline are issues of `virtualaura/recipe-pipeline`, on the same board.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
2. `backlog_sync.py` and the agent guide (`backlog-issues/CC-backlog-AGENT-GUIDE-v2-05DEC2026.md`) live in `recipe-pipeline`, pointed at `recipe-pipeline`. The cache is committed there.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
3. Only the item folders and docs of moved items are copied. Every other file stays in the archive.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
4. A committed file maps every old issue number to its new one, because documents and commits cite `#number`.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
5. Issues that are not moved stay closed in the archive, readable.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
6. `recipe-pipeline/CLAUDE.md` names the new place of the backlog and its tool.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684

### 15.3 Work, in order

1. **Sort the items.** CC proposes, per item, move or leave, with a reason, in a file the PO can open: `docs/results/backlog-move-proposal.csv` in `recipe-pipeline`. The PO marks it.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
2. **Copy the tool.** Copy `backlog_sync.py`, its tests and the guide into `recipe-pipeline`, and change the repository name. Commit.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
3. **Test on one issue.** Move one marked issue with `gh issue transfer`. Check its new number, comments, label, and board column and fields. Whether board fields survive a transfer is not yet checked; this test settles it.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
4. **Move the marked issues.** Write the number map file `docs/results/backlog-number-map.csv` (old number, new number, title). Run `pull` in `recipe-pipeline`, and compare the cache with the old cache field by field for the moved items.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
5. **Copy the item folders and docs** of the moved items into `recipe-pipeline/backlog-issues/`. Files over 1 MB follow the `.gitignore` rule of 23 December.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
6. **Update references.** Change the `#number` citations in the docs that move, using the map. In the old repository, only the review v3 doc gets a pointer to the map.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684
7. **Close out.** The leftover issues in the old repository are closed with a comment that points to the map. The PO archives `recipe-global-database` on GitHub.
   - **Build, 28 Dec. Work done:** not started. **Backlog:** #684

### 15.4 Acceptance

- Every marked item is open in `recipe-pipeline` with its comments, label, column and fields. The cache comparison shows 0 differences in those fields.
- `backlog_sync.py` in `recipe-pipeline` runs `pull`, `create`, `edit`, `move` and `comment` against `recipe-pipeline`. Its tests pass.
- The number map covers every moved item.
- No backlog command writes to `recipe-global-database`. After the move, its working tree has no new changes.
- **Build, 28 Dec. Work done:** not started. **Backlog:** #684

### 15.5 Goes needed

- Moving issues to another repository is outside the standing go for `backlog_sync.py`, which covers changes to backlog issues only. Steps 3, 4 and 7 each need a PO go.
- Archiving `recipe-global-database` on GitHub is the PO's step.
- **Build, 28 Dec. Work done:** none of the goes was asked. **Backlog:** #684
