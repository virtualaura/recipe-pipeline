# v0.1 handover, v2: one standalone file per pipeline step

Written 23 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. This file is the working plan for v0.1: what to build, how to test it, where the PO validates, and how to carry it out. It replaces `CC-PROMPT-v0.1-HANDOVER-23DEC2026.md` (23DEC), whose section 11 holds the Cursor review of 23 December. Every point of that plan is kept here, and every point of the review is answered in the place it concerns. Section 12 lists where each review point went.

Kind of work: a behaviour-preserving refactoring of legacy code, checked against a golden master (a saved baseline of today's results), with dead-code removal, consolidation of parallel versions, and business-rule extraction for PO review.

**Dates after file names (ddMON).** Each date is the last change of that file's code:

- the last commit in this repository after the copy of 21 December that modified the file;
- otherwise, the last commit in `recipe-global-database` before 22 December (the code v0 copied).

A commit that only added a copied file does not count. Files the plan will create have no date. Stamped by `tools/date_stamp_doc.py` (23DEC); run it again after editing this file.

## 0. How to start

1. Read, in this order:
   - this file;
   - `CLAUDE.md` (23DEC) in this repository. It is a draft under PO review: `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC);
   - the global rules in `~/.claude/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, section 14 (the v0.1 spec), section 13 (v1, which comes after) and section 15 (v0.2, the backlog move). Where this plan and spec section 14 differ, the spec is the PO text until the PO accepts the change; section 3.3 lists every such change.
2. Check the start state (phase 0). Do not start any run, deletion or push without the go named in that phase.
3. Work one phase at a time. At the end of each phase:
   - commit locally;
   - record the result in the place the PO names (decision 10);
   - tell the PO in chat, in at most 150 words, what was done and what the next phase needs.

Start state known on 23 December (Cursor review, `git status -sb`):
- `main` is ahead of `origin/main`, and `CLAUDE.md` (23DEC) had an uncommitted PO wording change. Phase 0 records the state as found and does not commit or revert PO edits without asking.
- The memory folder `/Users/laura/.claude/projects/-Users-laura-GitHub-mini2025-recipe-pipeline/memory` does not exist; it is not merely empty.
- `.claude/` does not exist in this repository, so the guard hook of the old repository does not apply. Protected actions are held by `CLAUDE.md` (23DEC) and the permission prompts only.

## 1. Rules for this work

- **Global rules:** no first person, no anthropomorphism, passive or third-person form, terseness.
- **Protected actions, each needing its own PO go** (as `CLAUDE.md` (23DEC) lists them):
  - `git push`, remotes, history rewrites;
  - network fetches;
  - Supabase writes;
  - runs of pipeline commands or checks on corpus data (`pipeline records`, sample runs, `tools/full_check.py` (21DEC), the line trace);
  - deletions;
  - stopping processes not started in the session;
  - hand edits of `input/masters/`. Programs write there only in a run that has its go: the capture rewrites `input/masters/helper-files/NON-LATIN.csv` on every run.
- **Without a go:** read-only checks, tests, and building tools (writing code). Running a new tool on corpus data needs the go of its phase.
- **No change of results in v0.1.** Every recipe, every ingredient line, the raw flag, the ready and held status, the review lists, the download check and the template output stay identical. A known defect is not fixed in v0.1, even when the fix is obvious; it goes to v1 and the backlog.
- **No new version files.** No file gets a `_vN` name, and no `_new`, `_old` or `_copy` either.
- **Evidence:**
  - every count comes from a saved script that writes a CSV;
  - files over 1 MB stay out of git (`.gitignore` (23DEC));
  - every claim names its check;
  - an inference is labelled as one, with the test that would settle it.
- **Commits:** local, by named path, after each build and after each run's result. Commit messages end with the attribution line of the session.
- **Chat:** one plain line before each tool call says what runs and why. Asks go at the end of the message, in a paragraph of their own.
- **Backlog:** every point found and not done gets an item before the turn ends. The tool still runs from `recipe-global-database` until v0.2 moves it: `python3 -I tools/backlog_sync.py create …`, guide `backlog-issues/CC-backlog-AGENT-GUIDE-v2-05DEC2026.md`.

## 2. Background

- `recipe-pipeline` (v0) is a copy, made on 21 December 2026, of the pipeline in `recipe-global-database` (v15 code), with only folder paths changed. Spec section 12.3 records that v0 gives the same sample results as v15 on 29,225 addresses. That was a v15-versus-v0 check; no v0.1 baseline exists yet.
- GitHub `virtualaura/recipe-pipeline`, `main`:
  - Run results over 1 MB were removed from the history on 23 December; the old history is in `/Users/laura/GitHub-mini2025/recipe-pipeline-before-history-clean-23DEC2026.bundle` (the bundle exists, Cursor review).
  - The latest commits are local and not pushed. Read `git log` and `git status -sb` at the start.
- `recipe-global-database` is frozen: it is read for history and rulings, and no code is changed there.
- Product rulings that touch this work:
  - a line's food is what the page prints (as printed is the default);
  - master foods come only from `input/masters/`;
  - amounts come from the printed line only (PO 20 December 12:32 and earlier). That is #653, a v1 change, not a v0.1 change.
- Backlog items linked to v0.1 (all in Backlog, per `/Users/laura/GitHub-mini2025/recipe-global-database/backlog-issues/BACKLOG.csv`):
  - #652: prune unused files. Spec 14.2 item 6 and 14.4 bring unreached Python files into v0.1 (phase 4); #652 keeps unused data files;
  - #653: amounts from the printed line (v1);
  - #654: copy the raw flag answer key into v0;
  - #650, #651, #641: v1.

## 3. Goal and acceptance

### 3.1 Goal

Each pipeline step is one file, without a version in its name, that a reader can follow top to bottom. No code of the dropped local-model approach is loaded, no leftover version files remain, no file patches another at run time, and every tracked Python file is used by the pipeline, is a test, or is a review tool outside the pipeline folders.

What "one file per step" means here, so that it can be checked:
- **A step** is one program that a pipeline command starts, or one stage a command calls: load, capture, leftover pass, review files, line writer, raw flag, push, template learn, template apply, download, download check, refresh. Each step has one entry file, without a version.
- **A helper** is a module used by more than one step: reading the masters, folder paths, helper lists, line reading, page reading. Under decision 1A (recommended), each helper is one file, one version, imported plainly, never patched. Under 1B, each step file carries its own copy.
- Capture is today an entry file of 16 lines (`ingredient-cleanup/capture-v3/CC__capture_v3_15.py` (14DEC)) plus a body of 2,173 lines (`CC__capture_body_v3_15.py` (15DEC), `wc -l`, 23 December). The entry is folded into the body, so capture becomes one file.
- The raw flag is today `pipeline/raw_flag.py` (21DEC) plus about 15 `is_raw_*` files in two dated folders, all reached (`docs/results/version-chains.csv` (23DEC)). The functions the raw flag actually calls move into the raw flag step file; functions shared with the template step become helpers.
- A step file can still hold two behaviours of one operation where two callers use different versions today (phase 2.6). Both are named by what they do, and the PO decides in v1 which one wins.

### 3.2 Acceptance

v0.1 is accepted when all of the following hold. Each line names the command that measures it.

1. **Layout:** `tools/chain_inventory.py` (23DEC), after the phase 0 fix, shows no family with more than one reached file, and `docs/results/runtime-patches.csv` (23DEC) has 0 rows for reached files. The open-file trace (phase 0, step 3) shows that no old version file is opened in any traced run.
2. **Recipes on the sample:** `tools/compare_records.py` (21DEC) shows 0 differences between the phase 1 baseline and v0.1 on the 29,225-address sample (28,311 recipes in the 22 December compare, `docs/results/v15-code-vs-v0-29225-counts.csv` (22DEC)), in every product column and every ingredient-line key. The product columns include `is_raw`, so this covers the raw flag.
3. **Ready, held, pushable:** `tools/ready_counts.py` (new, phase 0) gives the same counts and the same lists of ready and held recipes, with reasons, for the baseline and v0.1. The list of ready recipes is the push list.
4. **All recipes:** `tools/full_check.py` (21DEC) with v0.1 gives the same `differences.csv` as with v0 in phase 1. If the v0 run shows 0 differences against stored recipes, this is the spec's "0 differences".
5. **Template step:** `tools/jsonl_compare.py` (22DEC) shows 0 differences on the 3,000 template sample pages, baseline and v0.1 both run with `/usr/bin/python3`, the interpreter production uses.
6. **Download check:** `tools/jsonl_compare.py` (22DEC) shows 0 differences on the 3,000 download check pages.
7. **Review lists:** `tools/review_lists_compare.py` (22DEC), after a `tools/code_compare.py` (22DEC) run of the start clone against the final code, shows 0 differences.
8. **Tests:** the test suite gives the same result as the phase 0 measurement, minus the test cases removed with the leftover files, each listed in `docs/results/v0.1-tests-removed.csv` (PO, 23 December, in chat). Counts before and after are recorded.
9. **Files:** every tracked Python file is reached by a pipeline command, or is a test, or is a review tool under `tools/` (`tools/unreached_files.py`, phase 4: 0 rows of other kinds).
10. **No local-model code:** no traced run opens `gold_exam` (09OCT), `gold_set` (08OCT), `qwen_examples` (09OCT), `qwen_tools` (09OCT) or the model run of `sites_run.py` (11OCT).
11. **Maps:** the file and function map (phase 8) covers every tracked file and every function; its check shows 0 rows missing either way. The flow map (phase 0a, refreshed in phase 8) has a check with 0 rows. The PO has reviewed both.

### 3.3 Changes from spec section 14, for PO acceptance

Each change below is proposed by this plan. Until the PO accepts it, the spec sentence holds.

1. **Tests:** spec 14.4 says the test suite gives the same result as before. This plan removes the test cases that only compare the current code with deleted versions. The PO asked on 23 December why those are needed, and accepted the update in chat.
2. **Compare command:** spec 14.3 step 3 names `tools/compare_records.py --by-key`. The tool has no such option (`--help`, Cursor review); it already compares by key. Commands here drop the flag.
3. **Push list and raw flag compares:** spec 14.3 step 5 names `tools/compare_push.py` (21DEC) and `tools/raw_flag_compare.py` (21DEC). `compare_push.py` (21DEC) compares a Postgres database with a recipe database; it is not a local push-list compare. `raw_flag_compare.py` (21DEC) compares with an old `phase5.db` path. Neither is a v0.1-versus-v0 check. They are replaced by `tools/ready_counts.py` (push list, ready, held) and by the `is_raw` column in `tools/compare_records.py` (21DEC) (raw flag).
4. **Full check:** spec 14.3 step 5 compares v0.1 with the stored v0 recipes. This plan also runs the full check with v0 in phase 1. If stored rows already differ from a fresh v0 rebuild, the acceptance is "the same differences as v0", and the PO sees the v0 differences before the build starts.
5. **Baseline commands:** spec 14.3 step 1 runs every pipeline command on the sample. Commands that fetch from the network or write to Supabase (download, `po` (05DEC), `refresh --hours`, push) are not run. They are traced in their dry or status modes where they have one, and through their tests under the open-file trace. Each command and how it is traced is listed in `docs/results/v0.1-command-traces.csv`.
6. **Flow map added:** a pipeline flow map for PO review (phase 0a), built before the merge, in addition to the file and function map of spec 14.3 step 7.

## 4. Decisions needed from the PO, and when they block

1. **Shared helper files (blocks phase 2.6 and phase 3).** Spec 14.2 asks what best practice is.
   - **A.** Code used by several steps stays in one helper file, with one version, imported plainly and never patched.
   - **B.** Every step file carries its own copy of each helper it uses.
   - **Recommendation: A.** Best practice is one copy of shared code. Copies drift apart, and a fix must be made in each copy. The parallel versions this work removes are that failure: copies of the same reader that changed separately. The plan is written for A. Under B, phase 3 copies each helper into its callers, and the file map lists the copies.
2. **Folder layout (blocks phase 3).** Spec 14.2 item 1 asks whether the inherited directories can go. Proposal:
   - lane folders replace the dated and phase folders: `recipes/` (today `phase5/`, `ingredient-cleanup/capture-v3/`, `is-raw-cleanup-16DEC2026/`, `is-raw-cleanup-24NOV2026/`), `templates/` (today `phase4/`, `phase4/cc-templates/`, `phase4/cc-headless/`), `download/` (today `crawl/`, `fetch/`, `discovery/`, `phase3/`);
   - `pipeline/` (commands), `common/`, `tools/` (review and check tools, not pipeline), `tests/` stay;
   - data folders (`state/`, `mirror/`, `input/`, `reports/`, `work/`) do not move.
   - The exact old-path to new-path list is written by `tools/layout_plan.py` into `docs/results/v0.1-layout-plan.csv` from the open-file trace, and the PO approves that list before any move. Folders with reached files today, by count of `version-chains.csv` (23DEC) (23 December): `phase5` 72, `pipeline` 25, `phase4` 22, `is-raw-cleanup-16DEC2026` 14, `phase4/cc-headless` 10, `common` (20OCT) 9, `phase3` 9, `crawl` 8, `phase4/cc-templates` 8, `fetch` 6, `ingredient-cleanup/capture-v3` 6, `discovery` 3, `is-raw-cleanup-24NOV2026` 1, `phase4/tests/count-ingredients-lines` 1.
3. **Run go for the line trace of the flow map (blocks phase 0a).** `pipeline records --dry` on the recipes of about 30 chosen lines, with the call trace on. It writes `work/flow-map/` and `docs/flow-map/`, and, like every capture run, rewrites `input/masters/helper-files/NON-LATIN.csv`. `phase5/lines.py` (25NOV) `load_phrases` runs `CREATE TABLE IF NOT EXISTS phrase_memory` on `state/phase4.db`; the table exists (read-only query, Cursor review), so nothing changes.
4. **Run go for the baseline (blocks phase 1).** It writes the baseline folder (decision 11), `work/`, `NON-LATIN.csv` and the `phrase_memory` statement as above:
   - `pipeline records --dry` on the 29,225 sample with the open-file trace, then the same run without the trace (to show the trace changes nothing);
   - template extraction on 3,000 pages and the download check on 3,000 saved pages, with `/usr/bin/python3`, traced;
   - `tools/full_check.py` (21DEC) with v0, without `--merge`;
   - every other pipeline command in its dry or status mode, traced, and the test suite, traced.
5. **Standing run go for the sample compares of phase 2 (blocks phase 2).** One `pipeline records --dry` run on the sample after each family, into `work/v0.1-check-<family>`. Same writes as decision 4.
6. **Deletion go for the leftover version files (blocks phase 2).** The list is in 5.1, completed by phase 0.
7. **Deletion go for the local-model files (blocks the end of phase 2.7).** The list is in phase 2.7.
8. **Deletion go for unreached files (blocks phase 4).** The list is `docs/results/v0.1-unreached-files.csv`.
9. **Run go for the full check (blocks phase 6).**
10. **Where v0.1 results are recorded.** The default is section 14 of the review doc in `recipe-global-database`. That repository is meant to be frozen, so the PO may name a file in this repository instead.
11. **Where the baseline is kept.** It must survive until v0.1 is accepted; `work/` is ignored by git and can be cleared. Proposal: `/Users/laura/GitHub-mini2025/recipe-pipeline-v0.1-baseline/`, outside the repository, with a committed manifest `docs/results/v0.1-baseline-manifest.csv` (file, size, sha256).

## 5. What is there today (measured 23 December)

Scripts (read-only, they parse files): `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC). Results in `docs/results/`: `version-chains.csv` (23DEC), `version-families.csv` (23DEC), `runtime-patches.csv` (23DEC), `chain-functions.csv` (23DEC), `chain-takes.csv` (23DEC), `chain-function-diffs.csv` (23DEC). The Cursor review recounted the headline figures from these files and found them right: 384 tracked Python files, 23 families with more than one file, 44 reached files in those families with 12,728 lines, 38 patches, 29 differing functions and 60 identical ones.

"Reached" means reachable from the pipeline commands. The count starts from `docs/port/used-files.csv` (21DEC) (`tools/used_files.py` (21DEC)). It follows imports, and script names written in strings other than docstrings. It is a reading of the code. It has one known error, found by the Cursor review: `from phase5.line_optional_v15 import line_optional` marks `phase5/line_optional.py` (11DEC) as reached because the imported function has the same name as a module. `tools/chain_inventory.py` (23DEC) adds an imported name as a module whenever it matches a module name. Phase 0 fixes that, and the open-file trace of phase 1 confirms the result. Every "who loads it" claim below is checked against `chain-takes.csv` (23DEC), which records names taken and the file that defines them.

Line counts are the inventory's (`src.count("\n") + 1`), one more than `wc -l` for each file.

### 5.1 Leftover versions that nothing loads (26 files, 10,506 lines, plus one pending)

- `ingredient-cleanup/capture-v3/CC__capture_body_v3_8.py` (06DEC) (1,464 lines), `ingredient-cleanup/capture-v3/CC__capture_body_v3_12.py` (11DEC) (1,729), `ingredient-cleanup/capture-v3/CC__capture_body_v3_14a.py` (13DEC) (1,889), `ingredient-cleanup/capture-v3/CC__capture_body_v3_14c.py` (13DEC) (2,044)
- `ingredient-cleanup/capture-v3/helpers_ship.py` (14DEC) (45)
- `phase5/ingredient_json_write_v4.py` (13DEC) (501), `phase5/ingredient_json_write_v5.py` (14DEC) (79), `phase5/ingredient_json_write_v6.py` (14DEC) (56), `phase5/ingredient_json_write_v7.py` (14DEC) (77), `phase5/ingredient_json_write_v8.py` (14DEC) (39), `phase5/ingredient_json_write_v9.py` (14DEC) (39), `phase5/ingredient_json_write_v11.py` (14DEC) (47), `phase5/ingredient_json_write_v12.py` (14DEC) (66), `phase5/ingredient_json_write_v13.py` (11DEC) (307)
- `phase5/ingredient_lines_v3.py` (06DEC) (798)
- `phase5/item_amounts_v3.py` (06DEC) (55), `phase5/item_amounts_v4.py` (07DEC) (58)
- `phase5/line_optional_v14.py` (12DEC) (54)
- `phase5/line_rules_v3.py` (14DEC) (98)
- `phase5/line_state_v14.py` (12DEC) (55)
- `phase5/lines_v14.py` (13DEC) (432)
- `phase5/masters_io_v14.py` (12DEC) (227)
- `phase5/optional_line_key.py` (11DEC) (42)
- `phase5/paths_v14.py` (12DEC) (10)
- `recipe-language/lexicon.py` (26NOV) (137), `recipe-language/lexicon_v14.py` (12DEC) (158). Neither is reached. Two language operations exist (Cursor review, read of `pipeline/records.py` (21DEC)): `reviewed_languages` in `pipeline/records.py` (21DEC) copies a reviewed non-English label from `state/phase5.db`, and `phase5.recipe_language.label_for`, called from the loader, labels a new recipe. `recipe-language/lexicon.py` (26NOV) is imported by `recipe-language/recipe_language_id.py` (22NOV), which is also not reached. Before deleting, the phase 1 trace must show that neither operation opens a lexicon file.
- **Pending:** `phase5/line_optional.py` (11DEC). Capture and writer take `line_optional` (11DEC) from `phase5/line_optional_v15.py` (14DEC) (`git grep`, 23 December: `CC__capture_body_v3_15.py` (15DEC) line 103, `ingredient_json_write_v15.py` (19DEC) line 46). The unversioned module is imported only by `phase5/test_ingredient_json_write_v15.py` (21DEC) and the leftover `phase5/ingredient_json_write_v13.py` (11DEC) (Cursor review). If the fixed inventory and the trace agree, it joins this list.

Tests load some of them. Those test cases check that the current code gives the same results as an older version. v0.1 is accepted by comparing v0.1 with v0 on real recipes, so those cases are removed with the files (phase 2):

- `phase5/test_ingredient_json_write_v15.py` (21DEC) imports `ingredient_json_write_v4` (13DEC), `ingredient_json_write_v7` (14DEC), `ingredient_json_write_v13` (11DEC), `ingredient_lines_v3` (06DEC), `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC), `lexicon_v14` (12DEC) and `line_optional` (11DEC), and names `CC__capture_body_v3_8` (06DEC) and `CC__capture_body_v3_12` (11DEC).
- `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC) loads `CC__capture_body_v3_12` (11DEC) and `CC__capture_body_v3_14c` (13DEC) and imports `line_rules_v3` (14DEC). It names `CC__capture_body_v3_14a` (13DEC) and `masters_io_v14` (12DEC) only in its docstring (Cursor review).

### 5.2 Several versions of one step in use at the same time

This is the main problem: a recipe line is read by different versions of the same code in different steps of one run. Callers come from the imports column of `version-chains.csv` (23DEC), checked against `chain-takes.csv` (23DEC).

- **`phase5/loader`** (`phase5/loader.py` (14DEC), `phase5/loader_v2.py` (26NOV)):
  - `phase5/loader_v2.py` (26NOV) is the load step of `pipeline records`;
  - `phase5/loader.py` (14DEC) is loaded by `push_supabase.py` (19DEC), `push_loop.py` (22OCT), `catalogue_loop.py` (18DEC), `archive_push_ledger.py` (18DEC), `export.py` (18DEC), `cleanup_dry_run.py` (11NOV), `cleanup_transform.py` (11NOV), `holdout_match.py` (20OCT), `ingredient_lines.py` (14DEC), `rule_score.py` (22OCT), `food_po_rulings.py` (25NOV), `food_search.py` (25NOV), `word_classes.py` (21OCT), `word_decisions.py` (20OCT) and `pile_counts.py` (10NOV). The exact list (no wildcards) is written to `docs/results/v0.1-loader-importers.csv` in phase 2.1 by `git grep`.
  - 3 functions differ: `main`, `read_pages`, `context`. 10 are the same.
- **`phase5/ingredient_lines`** (`phase5/ingredient_lines.py` (14DEC), `phase5/ingredient_lines_v2.py` (25NOV), `phase5/ingredient_lines_v4.py` (14DEC), `phase5/ingredient_lines_v15.py` (14DEC)):
  - `phase5/ingredient_lines_v2.py` (25NOV) is used by `phase5/loader_v2.py` (26NOV);
  - `phase5/ingredient_lines_v15.py` (14DEC) by `phase5/ingredient_json_write_v15.py` (19DEC) and `phase5/item_amounts_v15.py` (14DEC);
  - `phase5/ingredient_lines_v4.py` (14DEC) by `phase5/helper_lists.py` (12DEC), inside `apply_amount_reader` and `restore_amount_reader` only, not at module top (Cursor review);
  - the unversioned file by `phase5/loader.py` (14DEC), `rule_score.py` (22OCT), `holdout_match.py` (20OCT), `food_counts.py` (20OCT), `s2_phrases.py` (04SEP) and `word_decisions.py` (20OCT).
  - 14 functions differ: `_b7_reading`, `_extract_core`, `_likely_typo_phrase`, `_units`, `amount_shape`, `count_compound`, `count_ending`, `extract`, `line_amount`, `one_food_reading`, `or_alternatives`, `scan_fallback`, `scan_list`, `uncovered`. 14 are the same.
- **`phase5/lines`** (`phase5/lines.py` (25NOV), `phase5/lines_v3.py` (06DEC), `phase5/lines_v4.py` (14DEC), `phase5/lines_v15.py` (14DEC)):
  - `phase5/lines_v15.py` (14DEC) is used by the `_v15` (14DEC) set;
  - `phase5/lines_v3.py` (06DEC) and `phase5/lines_v4.py` (14DEC) by `phase5/helper_lists.py` (12DEC), `phase5/ingredient_lines_v4.py` (14DEC), `phase5/rule_score_v4.py` (07DEC) and `phase5/word_sets_v4.py` (07DEC);
  - the unversioned file by the loader set and 12 more files.
  - 6 functions differ: `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods`, `approved_foods`. 8 are the same.
- **`phase5/line_rules`** (`phase5/line_rules.py` (20OCT), `phase5/line_rules_v2.py` (22NOV), `phase5/line_rules_v15.py` (14DEC)): `phase5/line_rules_v2.py` (22NOV) is used by `phase5/loader_v2.py` (26NOV), `phase5/line_rules_v15.py` (14DEC) by the writer. 2 functions differ (`apply` (08NOV), `catalogue`), 1 is the same.
- **`phase5/phrase_scan`** (`phase5/phrase_scan.py` (21DEC), `phase5/phrase_scan_v3.py` (06DEC), `phase5/phrase_scan_v15.py` (14DEC)): 1 function differs (`index`), 6 are the same.
- **`phase5/rule_score`** (`phase5/rule_score.py` (22OCT), `phase5/rule_score_v4.py` (07DEC), `phase5/rule_score_v15.py` (14DEC)): 1 function differs (`foods_on_line`), 6 are the same.
- **Families whose versions have identical functions**, in `chain-function-diffs.csv` (23DEC). Module-level values (constants, file paths) are not compared by `tools/chain_functions.py` (23DEC) and can still differ; phase 2.6 adds that check.
  - `brand_split` (11NOV): `phase5/brand_split.py` (11NOV) for `accepted_foods.py` (11NOV), `phase5/brand_split_v15.py` (14DEC) for the capture;
  - `foodname`;
  - `line_heading` (06DEC) (`phase5/line_heading_v3.py` (06DEC), `phase5/line_heading.py` (06DEC), `phase5/line_heading_v15.py` (14DEC));
  - `quantities` (25NOV) (`phase5/quantities.py` (25NOV), `phase5/quantities_v15.py` (14DEC));
  - `word_sets` (`phase5/word_sets_v4.py` (07DEC), `phase5/word_sets_v15.py` (14DEC)).
  - `line_optional` (11DEC) is not a family in use: see 5.1, pending.
- **`phase4/cc-headless/cc_loop`** (`phase4/cc-headless/cc_loop.py` (03NOV), `phase4/cc-headless/cc_loop_v2.py` (07DEC)): `phase4/cc-headless/cc_loop_v2.py` (07DEC) takes 10 names from `phase4/cc-headless/cc_loop.py` (03NOV) and replaces `cc_loop.candidates`. 2 functions differ (`main`, `candidates`). `pipeline/templates.py` (13DEC) starts `phase4/cc-headless/cc_loop_v2.py` (07DEC) by path with `/usr/bin/python3`.
- **`phase5/raw_clean`:** `phase5/raw_clean.py` (19DEC) imports `phase5/raw_clean_v15.py` (19DEC), and both are reached.
- **Single files that still carry a version in their name**, reached (`version-chains.csv` (23DEC)): `fetch/overnight_capture_v2.py` (05DEC) (download lane, started from `pipeline/plain.py` (08DEC)) and the `is-raw-cleanup-16DEC2026/is_raw_v*` files of the raw flag.

### 5.3 Run-time patches in reached files (38)

From `runtime-patches.csv` (23DEC), confirmed by the Cursor review:

- **`phase5/helper_lists.py` (12DEC), 28:**
  - `apply_amount_reader` installs `UNITS`, `LINE`, `split`, `PLUS_MID`, `UNIT_WORD` and `split_line` into `ingredient_lines_v4` (14DEC), `lines_v3` (06DEC), `lines_v4` (14DEC) and `rule_score_v4` (07DEC);
  - `apply_keep_in_food` installs `KEEP_IN_FOOD`, `KEEP_IN_FOOD_PHRASES` and `qualifier_table` into `ingredient_lines_v4` (14DEC);
  - `apply_word_lists` installs `WORDS` into `quantities` (25NOV);
  - each has a `restore_*` function.
  - Their only callers are the leftover writer versions `phase5/ingredient_json_write_v8.py` (14DEC), `phase5/ingredient_json_write_v9.py` (14DEC) and `phase5/ingredient_json_write_v11.py` (14DEC) (`git grep`, 23 December); no test calls them. `compile_line`, which imports `phase5.lines_v3`, is called only inside `apply_amount_reader`. So the v4 set loads only when those functions run. That today's runs never call them is an inference; the call trace of phase 1 settles it. `test_v14_amount_path_imports_no_old_amount_module` in `phase5/test_ingredient_json_write_v15.py` (21DEC) shows it for the writer's amount path only.
- **`pipeline/templates_probe.py` (08DEC), 4:** sets `ROOT` and `STATE` in `cc_loop` (03NOV) and `remeasure_loop` (22OCT).
- **`pipeline/raw_flag.py` (21DEC), 2:** sets `BIG` and `OUT` in `is_raw_v4_score` (18DEC).
- **`phase5/holdout_match.py` (20OCT), 2:** sets `ROOT` and `index` in `phrase_scan` (21DEC).
- **`phase4/cc-headless/fix_round.py` (21OCT), 1:** sets `cc_loop.FIX_SINCE`.
- **`phase4/cc-headless/cc_loop_v2.py` (07DEC), 1:** replaces `cc_loop.candidates`.

### 5.4 Local-model code still loaded

- `phase4/working_set.py` (10OCT) imports `phase4/sites_run.py` (11OCT) and uses `QWEN_PAGES`, `apply_template`, `learn_order`, `norm`, `prior_templates`, `recipe_path`, `sig`, `sig_hits` and `text_of` from it.
- `phase4/sites_run.py` (11OCT) imports `QWEN_SYSTEM` from `phase4/gold_exam.py` (09OCT) (which loads `phase4/gold_set.py` (08OCT)) and `render` from `phase4/qwen_examples.py` (09OCT). Both are used in `sites_run.main` (line 811, read on 23 December), the overnight model run.
- `phase4/qwen_tools.py` (09OCT) holds `Page` and the line readers `_t`, `_line_text`, `_name`, `box_holding_lines` and `repeated_lines`, plus `_fn` and `TOOLS` (tool descriptions for the model). `phase4/sites_run.py` (11OCT), `phase4/line_rows.py` (10OCT), `phase4/title_heads.py` (09OCT) and `phase4/working_set.py` (10OCT) import them. `phase4/title_heads.py` (09OCT) imports `_fn` and builds `TOOL`; it also loads `phase4/compare.py` (07OCT). `phase4/qwen_tools.py` (09OCT) imports `title_heads` (09OCT) inside `Page.run`.
- Whether the template extract path actually runs these files is not shown (Cursor review): `tools/extract_sample.py` (21DEC) calls `domain_run.work`; `domain_run.py` (03NOV) uses `apply` (08NOV) and `checks` (08NOV); `checks.py` (08NOV) imports from `phase4.extract_all`; `extract_all.py` (25NOV) imports `phase4.working_set`; `working_set.py` (10OCT) imports `qwen_tools` (09OCT) and `title_heads` (09OCT) inside functions. The traced template run of phase 1 settles it.
- The "DEAD CODE" notes committed in the old repository for `qwen_tools.py` (09OCT), `compare.py` (07OCT) and `title_heads.py` (09OCT) are wrong for v0 if the trace shows the template path opening those files.

## 6. Tools and commands

All commands run from `/Users/laura/GitHub-mini2025/recipe-pipeline`. Interpreters (Cursor review, 23 December):
- `venv/bin/python` is Python 3.13.7: tests, `pipeline` commands, records, tools.
- `/usr/bin/python3` is Python 3.9.6: template learn and apply (`pipeline/templates.py` (13DEC) `PY`), `pipeline/templates_probe.py` (08DEC). These keep `/usr/bin/python3` in v0.1; spec 12.3 records that template output differs between 3.9 and 3.13 on 7 and 10 of 3,000 addresses, so changing the interpreter would change results.
- `pipeline/records.py` (21DEC) starts each step with `sys.executable`, and capture, leftover pass and line writer with `-I`.

### 6.1 Tests

- Full suite (the 22 December command): `venv/bin/python -m pytest -q tests pipeline phase4/cc-templates phase4/cc-headless --import-mode=importlib phase5 -p no:cacheprovider`.
  - 22 December: 1,277 passed, 9 skipped (`docs/results/test-log-22DEC2026.txt` (22DEC)).
  - 23 December, Cursor: 1 failed, 1,276 passed, 9 skipped. The failure is `tests/test_fetch.py::test_live_t2_render_and_screenshot`: Playwright's Chromium was missing under the Cursor sandbox `PLAYWRIGHT_BROWSERS_PATH`. This is an environment failure, labelled as such until phase 0 reruns the suite in the Claude Code terminal.
- The capture tests are not in that command. Run each as `venv/bin/python -I <file>`: `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC), `ingredient-cleanup/capture-v3/test_leftover_pass_v15.py` (21DEC), `ingredient-cleanup/capture-v3/test_build_to_classify_v15.py` (14DEC), `ingredient-cleanup/capture-v3/test_optional_align_e2e_v15.py` (14DEC). Each printed `fails 0` on 23 December (Cursor review); they print no pytest count.

### 6.2 Recipe steps on the sample

- Command: `venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline --parts 8`.
  - `--dry` stops before the merge, so nothing is written to `state/phase5.db`.
  - `--keep` keeps the part folders.
  - Writes outside `work/`: capture rewrites `input/masters/helper-files/NON-LATIN.csv` (`CC__capture_body_v3_15.py` (15DEC) lines 2111 to 2116); `phase5/lines.py` (25NOV) `load_phrases` opens `state/phase4.db` for writing and runs `CREATE TABLE IF NOT EXISTS phrase_memory` (the table exists, so nothing changes; its docstring says it never writes). Both are noted, not changed, in v0.1. Making `load_phrases` read-only is v1.
- Steps per part (`pipeline/records.py` (21DEC)): load (`phase5.loader_v2`, which labels languages with `phase5.recipe_language.label_for`), reviewed languages (`reviewed_languages`), capture (`CC__capture_v3_15.py` (14DEC)), leftover pass (`leftover_pass_v15.py` (14DEC)), line writer (`ingredient_json_write_v15.py` (19DEC): a dry run with its checks, then the write), raw flag (`pipeline/raw_flag.py` (21DEC), which writes `is_raw` into the part's `recipes` table).
- Size and time: 28,311 recipes from the 29,225 addresses in the 22 December compare (`docs/results/v15-code-vs-v0-29225-counts.csv` (22DEC)). The run time is measured in phase 1; no current figure exists.

### 6.3 Compares and checks

- **Recipes and lines:** `venv/bin/python tools/compare_records.py work/v0.1-baseline work/v0.1-check-<NAME> --out docs/results/v0.1-check-<NAME>.csv`. It compares every product column except `id`, `date_added`, `updated_at`, `validated_at`, `valued_at` and `ingredients` (its `SKIP`), and every ingredient-line key. `is_raw` is compared. It exits with 1 when anything differs. It has no `--by-key` option.
- **Ready, held, pushable:** `venv/bin/python tools/ready_counts.py WORK OUT.csv` (new, phase 0). For each part database it calls `phase5.push_supabase.ready`, which is read-only on its database. It writes the ready recipes (the push list) and the held recipes with their reason. Compared with `tools/compare_records.py` (21DEC)-style exact match: same rows.
- **Both code versions in one go:** `tools/code_compare.py OTHER_ROOT URLS WORK NAME`. It skips the raw flag (its docstring), so it is used only for the review lists, never as the recipe compare. `OTHER_ROOT` is a clone at the v0.1 start commit, made by `tools/v15_code_copy.py` (22DEC)'s method: `git clone --no-local . ../recipe-pipeline-v0.1-start`, `git -C ../recipe-pipeline-v0.1-start checkout <start commit>`, then links named `state`, `mirror`, `input`, `venv`, `reports` and `tools` pointing at this repository, as `tools/v15_code_copy.py` (22DEC) makes them. Without the links the clone cannot read this repository's databases and pages.
- **Review lists:** `tools/review_lists_compare.py WORK OTHER_ROOT NAME`, after `tools/code_compare.py` (22DEC) has filled `WORK/other` and `WORK/here`. It writes into copies of the masters inside `WORK`, never into `input/masters/`.
- **Template step:** `/usr/bin/python3 tools/extract_sample.py docs/results/template-sample-3000-addresses.txt OUT.jsonl`, before and after, then `venv/bin/python tools/jsonl_compare.py NAME BEFORE.jsonl AFTER.jsonl`.
- **Download check:** `tools/gate_sample.py docs/results/gate-sample-3000-pages.txt OUT.jsonl`, before and after, then `tools/jsonl_compare.py` (22DEC).
- **Full check:** `venv/bin/python tools/full_check.py OUT_DIR --parts 8`, without `--merge`. It rebuilds every pushable recipe and compares it with `state/phase5.db`, writing `OUT_DIR/differences.csv` and `OUT_DIR/rounds.csv`. It removes each round's work folder.
- **Open-file trace (new, phase 0):** `tools/trace/run_traced.py` and `pipeline records --trace DIR`. The existing `tools/trace/sitecustomize.py` (21DEC) and `tools/trace_report.py` (21DEC) list only missing paths and paths outside this repository, and `-I` ignores `PYTHONPATH`, so they cannot show which files a step opens. They stay for their own purpose.
- **Layout:** `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC) (read-only).

## 7. Work plan

Each phase lists what changes, file by file and function by function, then the test, then the PO validation, then the commit. A phase starts only when the one before it is accepted. The order of phase 2 follows spec 14.3 step 2: one family at a time, in run order.

### 7.0 Phase 0: start state and tools (no go needed)

1. **Start state.** `git status -sb` and `git log --oneline -5`. Record the start commit, the branch state and any uncommitted file in `docs/results/v0.1-start.csv`. Uncommitted PO edits are reported, not committed or reverted.
2. **Inventory fix.** In `tools/chain_inventory.py` (23DEC), count an imported name as a module only for `from PACKAGE import NAME` where `PACKAGE/NAME.py` exists, never for a name taken from a module (`from phase5.line_optional_v15 import line_optional`). Rerun `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC). Expected, as an inference: `phase5/line_optional.py` (11DEC) becomes unreached, giving 27 leftover files; other counts may move. Record the new counts and every change from section 5 in `docs/results/v0.1-inventory-fix.csv`.
3. **Open-file trace.**
   - Write `tools/trace/run_traced.py DIR SCRIPT|-m MODULE ARGS`. It installs `sys.addaudithook` for the `open`, `import`, `sqlite3.connect`, `subprocess.Popen` and `os.remove` events, writes one file per process into `DIR`, then runs the target with `runpy`. It keeps the `-I` behaviour: the script's folder first on `sys.path`, no user site folder. It works in Python 3.9 and 3.13 (audit hooks exist since 3.8).
   - Add `--trace DIR` to `pipeline/records.py` (21DEC): when given, `step()` starts each program through `tools/trace/run_traced.py`; without it, the commands are exactly as today.
   - Add a call mode, `run_traced.py --calls LINES.csv`, for phase 0a: `sys.setprofile` limited to files of this repository, recording a call only when one of its arguments holds the text of a chosen line.
   - Write `tools/trace/trace_files.py DIR OUT.csv`: one row per file opened or module imported, with the process and step that opened it.
   - Unit test both on a small fixture script.
4. **Ready counts.** Write `tools/ready_counts.py` (6.3). Read `phase5.push_supabase.ready` first and record which columns it reads. If it reads only columns that `tools/compare_records.py` (21DEC) compares, equal columns in the full check imply equal ready status; state that in the tool's docstring as a reading of the code.
5. **Compare commands.** Run `--help` of `tools/compare_records.py` (21DEC), `tools/full_check.py` (21DEC), `tools/code_compare.py` (22DEC), `tools/review_lists_compare.py` (22DEC), `tools/extract_sample.py` (21DEC), `tools/gate_sample.py` (22DEC) and `tools/jsonl_compare.py` (22DEC), and correct any command in this plan that does not match.
6. **Tests.** Run the full suite and the four capture tests in the Claude Code terminal. Save the output to `docs/results/v0.1-tests-before.txt`. This measurement is the test baseline. A failure is listed by name with its cause; an environment failure (a missing browser) is not a reason to stop, a code failure is.
7. **Address files.** `docs/results/sample-29225-addresses.txt` (22DEC), `docs/results/template-sample-3000-addresses.txt` (22DEC) and `docs/results/gate-sample-3000-pages.txt` (22DEC) exist, with 29,225, 3,000 and 3,000 non-empty lines (Cursor review).
8. **Flow-map tools.** Write `tools/flow_map_lines.py` and `tools/line_trace.py` (phase 0a), with unit tests on fixtures. They do not run on corpus data in this phase.
9. Commit: "v0.1 phase 0: start state, inventory fix, open-file trace, ready counts".

PO validation: none. Report the counts in chat.

### 7.0a Phase 0a: pipeline flow map for PO review (needs the run go, decision 3)

Purpose: show the PO how a recipe moves through the pipeline, written for a product reader, not an engineer. It shows:
- every operation done to a page, a recipe and an ingredient line;
- the order of those operations;
- the business rule each operation carries.

The order matters for the product. For example, the "and"/"or" split sometimes captures text after a comma. v0.1 does not change the flow, so the map is built on v0 now and refreshed with the new file names in phase 8.

What the PO's review means: the map shows what the code does today. A mark that an effect or an order is wrong becomes a v1 backlog item. v0.1 still ships today's behaviour, because it changes no result. The review is a review, not a correction.

Everything in the map comes from the code and from a traced run, never from memory or from older documents. Output goes in `docs/flow-map/`.

1. **Lines to trace: `tools/flow_map_lines.py`** (read-only on `state/phase5.db`) writes `docs/flow-map/trace-lines.csv` and `docs/flow-map/trace-urls.txt`. About 30 English lines from stored recipes, each found in more than one recipe, with the recipe address. At least one line for each case:
   - comma;
   - "and"; "or";
   - "and" or "or" after a comma;
   - brackets;
   - amount ranges;
   - "to taste" or no amount;
   - headings;
   - optional lines;
   - brand names;
   - a plural;
   - a qualifier word (for example "frozen" or "chopped");
   - a food found on more than one master list;
   - a non-Latin line (skipped).

   The PO may add lines; the script takes extra lines from a file the PO names.
2. **Traced run.** `pipeline records --urls docs/flow-map/trace-urls.txt --dry --keep --work work/flow-map --trace work/flow-map/trace`, with the call mode of `tools/trace/run_traced.py`. This follows the program boundaries of `pipeline/records.py` (21DEC): each step is its own process, and each process writes its own trace.
3. **Calls: `tools/line_trace.py`** merges the process traces into `docs/flow-map/trace-calls.csv`: one row per call per line, with the step, the order, the file, the function, and the line text or line fields before and after the call. A function that leaves the line unchanged is listed as "checked, no change".
4. **Whole pipeline: `docs/flow-map/00-pipeline.md`.** One Mermaid flowchart from the pipeline commands to their steps, files and data:
   - what each step reads and writes: databases, `input/masters/`, helper files, work folders;
   - where a recipe can stop: held (with the reasons of `push_supabase.ready`), skipped, not pushable;
   - each node's text is a plain sentence, with the file in brackets.
5. **One file per step:** `docs/flow-map/01-load.md`, `02-capture.md`, `03-leftover.md`, `04-line-writer.md`, `05-raw-flag.md`, `06-push.md`, `07-templates.md`, and `08-shared-helpers.md` for helpers that several steps call (`phase5/helper_lists.py` (12DEC), masters reading). Each has:
   - a Mermaid flowchart of the operations on one ingredient line, in run order, built from `trace-calls.csv`. Decisions are diamonds ("Does the line hold ' or '?"). Each node gives the effect in plain words, and the function and file in brackets;
   - below it, the business rules in run order. Each rule gets:
     - one sentence of what happens to the line;
     - its position in the order;
     - the file, function and line number;
     - the PO ruling it carries, with its date, as named in the code's comments and docstrings. Where the code names none but a ruling in the rulings register (SSOT G.0 in `recipe-global-database`, and part B of `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC)) matches by reading, it is given as "matched by reading, not named in the code". Otherwise "no ruling found";
     - one traced example, the line before and after;
   - known order effects, each with a traced example: an operation whose result depends on an earlier one, such as the "or" split and the comma handling.
6. **Walk-throughs: `docs/flow-map/examples.md`.** Each traced line, step by step: the text and fields after every operation that changed it, ending with the stored ingredient fields. Written as nested lists, not tables.
7. **Check (part of `tools/line_trace.py`).** Every function in `trace-calls.csv` must appear in a step file or in `08-shared-helpers.md`. Every function named in a step file must exist in the code. The result goes to `docs/flow-map/check.csv`, which must have 0 rows.
8. Commit: "v0.1 phase 0a: pipeline flow map".

PO validation: the PO reads `00-pipeline.md`, the step files and `examples.md`, and marks any operation whose effect or order is wrong for the product. Each mark goes to the backlog as a v1 item, and none is dropped.

### 7.1 Phase 1: baseline (needs the run go, decision 4)

1. **Recipes, traced:** `venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline --parts 8 --trace work/v0.1-trace/records`.
2. **Recipes, untraced:** the same run into `work/v0.1-baseline-untraced` without `--trace`, then `tools/compare_records.py` (21DEC) between the two: 0 differences, which shows the trace changes nothing.
3. **Ready counts:** `tools/ready_counts.py work/v0.1-baseline docs/results/v0.1-baseline-ready.csv`.
4. **Template step:** `/usr/bin/python3 tools/trace/run_traced.py work/v0.1-trace/template tools/extract_sample.py docs/results/template-sample-3000-addresses.txt <baseline>/template.jsonl`.
5. **Download check:** `venv/bin/python tools/trace/run_traced.py work/v0.1-trace/gate tools/gate_sample.py docs/results/gate-sample-3000-pages.txt <baseline>/gate.jsonl`.
6. **Full check with v0:** `tools/full_check.py <baseline>/full --parts 8`, without `--merge`. Its `differences.csv` is the full-check baseline. If it is not empty, report the count and the columns affected to the PO before phase 2 (section 3.3, change 4).
7. **Other commands:** each pipeline command not run above, in its dry or status mode, traced: `pipeline status`, `pipeline settings` (show only), `pipeline templates status`, `pipeline refresh status`, `pipeline migrate --dry-run`, `pipeline refresh migrate-done --dry-run`, `pipeline refresh drop-tail --dry-run`, `pipeline refresh drop-tld --dry-run`, `pipeline legacy-hygiene` (dry unless `--apply`), `pipeline harvest-redirects` (dry unless `--apply`). Not run, because they fetch or write to Supabase: `pipeline run` (download), `pipeline po`, `pipeline refresh --hours` (its `--dry-run` still fetches sitemaps), the push, `pipeline templates learn` and `apply` (08NOV) (they write `state/phase4.db`). Their code is traced through their tests. One row per command in `docs/results/v0.1-command-traces.csv`: command, mode, traced or not, reason.
8. **Tests, traced:** the full suite under `tools/trace/run_traced.py work/v0.1-trace/tests -m pytest …`.
9. **Files opened:** `tools/trace/trace_files.py` on every trace folder, into `docs/results/v0.1-trace-files.csv`. Compare with "reached" in `version-chains.csv` (23DEC):
   - a file opened but not counted as reached is added to the plan;
   - a reached file never opened is marked "not opened in any traced run". It is not deleted on that ground alone, because untraced commands may use it;
   - `apply_amount_reader`, `apply_keep_in_food`, `apply_word_lists`: called or not (from the import events of `phase5/lines_v3.py` (06DEC) and `phase5/ingredient_lines_v4.py` (14DEC));
   - the lexicon files, `phase5/line_optional.py` (11DEC) and the local-model files: opened or not.
10. **Durable copy:** copy the baseline outputs (part databases, ready counts, template and gate output, full-check differences) to the place of decision 11, and write `docs/results/v0.1-baseline-manifest.csv`.
11. **Record** `docs/results/v0.1-baseline-run.csv`: the commit, the address files, the interpreter of each run, the counts of recipes, lines, ready, held and pushable, and the time of each run.
12. Commit: "v0.1 phase 1: baseline".

PO validation: none. This is engineering evidence; the counts are reported in chat.

### 7.2 Phase 2: one family at a time, in run order (needs decisions 5 and 6)

For every family, in this order, the same five steps (spec 14.3 step 2):
- delete the leftover versions that nothing loads (go of decision 6);
- where versions in use are identical, keep one file under the name without a version;
- where versions in use differ, keep each differing behaviour under its own name in the one file, for the caller that uses it today;
- put the code a patch installs in place of the code it replaces;
- drop code that nothing calls: a function with no caller in the code (`chain-functions.csv` (23DEC), `chain-takes.csv` (23DEC)) and none in any trace. Each dropped function is listed in `docs/results/v0.1-dropped-functions.csv`.

Check after every family (spec 14.3 step 3):
- the tests, with the same result as phase 0 minus the cases removed so far;
- the sample run (decision 5) into `work/v0.1-check-<family>`, then `tools/compare_records.py` (21DEC) against the baseline: 0 differences;
- `tools/ready_counts.py`: the same rows as the baseline;
- the template compare for families the template step opens (from the phase 1 trace);
- the trace of the sample run: no deleted or merged file is opened.

One commit per family, or per function group in large families. On any difference: revert the commit, record the difference in the backlog, and do the family again.

**Test cases that import leftover versions**, handled in the family that deletes the file. Before removing, read each case:
- a case that only checks "the current code equals version N" is removed;
- a case that also checks a behaviour of the current code is kept, without the old-version import;
- every removed case is listed in `docs/results/v0.1-tests-removed.csv`: file, test name, what it checked.

The cases are in `phase5/test_ingredient_json_write_v15.py` (21DEC) (the uses of `ingredient_json_write_v4` (13DEC), `ingredient_json_write_v7` (14DEC), `ingredient_json_write_v13` (11DEC) as `W13v13`, `ingredient_lines_v3` (06DEC), `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC), `lexicon_v14` (12DEC) and `line_optional` (11DEC); line 192 checks that `CC__capture_body_v3_8` (06DEC) is not named, and that check stays) and in `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC) (the loads of `CC__capture_body_v3_12` (11DEC) and `CC__capture_body_v3_14c` (13DEC), and the import of `line_rules_v3` (14DEC)).

#### 2.1 Loader (`phase5/loader.py` (14DEC), `phase5/loader_v2.py` (26NOV))

- `main`, `read_pages` and `context` differ. `phase5/loader_v2.py` (26NOV) is the load step; `phase5/loader.py` (14DEC) serves the push and others.
- List the names each importer takes from `phase5/loader.py` (14DEC) (`git grep -n "from phase5.loader import\|from phase5 import loader\|loader\."`) into `docs/results/v0.1-loader-importers.csv`.
- The one file `phase5/loader.py` (14DEC) keeps the load step's `main` and `read_pages`, the other versions of `main`, `read_pages` and `context` under names that say what they do, and what the importers take. `pipeline/records.py` (21DEC) then calls `phase5.loader`. Delete `phase5/loader_v2.py` (26NOV).
- The loader's readers (`ingredient_lines_v2` (25NOV), `line_rules_v2` (22NOV), the unversioned `lines`, `phrase_scan` (21DEC), `rule_score` (22OCT), `line_heading` (06DEC), `foodname`) are merged in 2.6.

#### 2.2 Capture (`ingredient-cleanup/capture-v3/`)

- Delete `CC__capture_body_v3_8.py` (06DEC), `CC__capture_body_v3_12.py` (11DEC), `CC__capture_body_v3_14a.py` (13DEC), `CC__capture_body_v3_14c.py` (13DEC) and `helpers_ship.py` (14DEC), after removing the test cases above.
- Fold `CC__capture_v3_15.py` (14DEC) (16 lines) into `CC__capture_body_v3_15.py` (15DEC), and rename the result `capture.py`. Change `pipeline/records.py` (21DEC) (line 126), the review-files step (line 204), the writer's import (`from CC__capture_body_v3_15 import run_key, TOK, T30_KEYS, SALT_O23`, `phase5/ingredient_json_write_v15.py` (19DEC) line 48) and the tests.
- Capture imports `line_optional` (11DEC) from `phase5/line_optional_v15.py` (14DEC), `brand_split_v15` (14DEC), `line_heading_v15` (14DEC) and `raw_clean_v15` (19DEC); those are repointed in 2.6.

#### 2.3 Leftover pass and review files

- `leftover_pass_v15.py` (14DEC), `build_to_classify_v15.py` (14DEC), `write_headings_csv_v15.py` (14DEC) and `helpers_ship_v15.py` (14DEC) drop `_v15` (14DEC). Change `pipeline/records.py` (21DEC) (lines 127 and 204) and the tests.

#### 2.4 Line writer (`phase5/ingredient_json_write_v15.py` (19DEC))

- Delete `phase5/ingredient_json_write_v4.py` (13DEC), `_v5` (14DEC), `_v6` (14DEC), `_v7` (14DEC), `_v8` (14DEC), `_v9` (14DEC), `_v11` (14DEC), `_v12` (14DEC) and `_v13` (11DEC), after removing the test cases above.
- Rename `phase5/ingredient_json_write_v15.py` (19DEC) to `phase5/ingredient_json_write.py`. Change `pipeline/records.py` (21DEC) (line 128) and the tests.
- Delete the other leftovers whose family is the writer's: `phase5/item_amounts_v3.py` (06DEC), `phase5/item_amounts_v4.py` (07DEC), `phase5/line_state_v14.py` (12DEC), `phase5/masters_io_v14.py` (12DEC), `phase5/paths_v14.py` (12DEC), `phase5/optional_line_key.py` (11DEC), `phase5/line_optional_v14.py` (12DEC), `phase5/lines_v14.py` (13DEC), `phase5/ingredient_lines_v3.py` (06DEC), `phase5/line_rules_v3.py` (14DEC), and `phase5/line_optional.py` (11DEC) if phase 0 and phase 1 confirmed it.

#### 2.5 Raw flag (`pipeline/raw_flag.py` (21DEC))

- `pipeline/raw_flag.py` (21DEC) sets `is_raw_v4_score.BIG` and `is_raw_v4_score.OUT`. Pass them as arguments to the function it calls in `is-raw-cleanup-16DEC2026/is_raw_v4_score.py` (18DEC).
- Move the functions the raw flag calls (from the phase 1 trace and `chain-takes.csv` (23DEC): `is_raw_final.step`, `is_raw_v4_score` (18DEC), `is_raw_v5_cascade` (18DEC), `is_raw_v4_extract.SKIP_CLASS` and `classes`, `is_raw_v4_methods.work`, and what they call) into `pipeline/raw_flag.py` (21DEC). Functions that the template step also calls (`is_raw_v2_measure.method_for` reads the template method) become a helper without a version in its name, in the folder of decision 2.
- The raw flag of every sample recipe stays identical (`is_raw` in `tools/compare_records.py` (21DEC)).
- Recheck `is-raw-cleanup-24NOV2026/is_raw_full.py` (25NOV) (reached) the same way.

#### 2.6 Shared recipe helpers (`phase5/`), decision 1 applies

Order inside 2.6, each a sub-step with its own check:

1. **`phase5/helper_lists.py` (12DEC) patches:** delete `apply_amount_reader`, `restore_amount_reader`, `apply_keep_in_food`, `restore_keep_in_food`, `apply_word_lists`, `restore_word_lists`, `compile_line` if nothing else calls it, and the module state they keep (`_WORD_LIST_ORIG` and the like). Their only callers were the writer versions deleted in 2.4. The phase 1 trace must show they were not called; if it shows they were, stop and report. This comes first, because the `WORDS` patch must be gone before `quantities` (25NOV) is merged.
2. **Module values:** add a fourth result file to `tools/chain_functions.py` (23DEC), `docs/results/chain-module-values.csv`: constants, file paths and imported modules of each version, compared.
3. **Identical families** (functions the same; module values compared first; a differing value is kept under its own name and passed by the caller):
   - **`phase5/brand_split.py` (11NOV):** keep it. Repoint the capture, which imports `brand_split_v15` (14DEC). Delete `phase5/brand_split_v15.py` (14DEC).
   - **`phase5/foodname.py` (20OCT):** repoint `phase5/ingredient_lines_v15.py` (14DEC) and `phase5/lines_v15.py` (14DEC). Delete `phase5/foodname_v15.py` (14DEC).
   - **`phase5/line_heading.py` (06DEC):** repoint the capture and `phase5/ingredient_lines_v15.py` (14DEC) (which use `_v15` (14DEC)) and `phase5/ingredient_lines_v4.py` (14DEC) (which uses `_v3` (06DEC)). Delete `phase5/line_heading_v3.py` (06DEC) and `phase5/line_heading_v15.py` (14DEC).
   - **`phase5/quantities.py` (25NOV):** repoint the writer, which uses `phase5/quantities_v15.py` (14DEC). Delete `phase5/quantities_v15.py` (14DEC).
   - **`phase5/word_sets.py`:** there is no unversioned file. Rename `phase5/word_sets_v15.py` (14DEC) to `phase5/word_sets.py`, repoint `phase5/ingredient_lines_v15.py` (14DEC) and `phase5/rule_score_v15.py` (14DEC), and handle `phase5/word_sets_v4.py` (07DEC) with its `_v4` (07DEC) users in step 4.
   - **`phase5/line_optional.py` (11DEC):** if not deleted in 2.4, rename `phase5/line_optional_v15.py` (14DEC) to `phase5/line_optional.py` (11DEC) after the deletion, and repoint capture and writer.
4. **Families whose versions differ.** Today's results must not change, so every differing behaviour is kept for the caller that uses it today. Order, from the fewest differences: `phrase_scan` (21DEC), `rule_score` (22OCT), `line_rules` (20OCT), `lines`, `ingredient_lines` (14DEC). For each family:
   1. Read each differing function in every version. Write one row per function into `docs/results/v0.1-differing-functions.csv`:
      - family, function;
      - the versions and their callers;
      - what differs, in one plain sentence for a product reader (what happens to a recipe line), not in code terms;
      - an example line where the results differ, if one is found in the baseline, with the result of each version; otherwise "no difference seen in the sample";
      - the flow-map step where the function runs (phase 0a).

      The same content goes into `docs/flow-map/differing-behaviours.md` as nested lists, for the PO.
   2. If the sample shows no line where the versions give different results, the behaviours are not merged on that ground alone. A difference may show outside the sample. Keep both, and record the fact for the v1 decision.
   3. Build the one file:
      - one copy of each identical function;
      - each differing function once per behaviour, named by what it does differently, never by a version number. For example, if `split` of `phase5/lines.py` (25NOV) and `phase5/lines_v15.py` (14DEC) differ only in the unit list they read, the one function takes the unit list as an argument, and each caller passes its own;
      - prefer an argument over a second function wherever the difference is a value: a word list, a pattern or a file.
   4. Repoint every caller, and delete the version files.

   Family details:
   - **`phrase_scan` (21DEC)** (`phase5/phrase_scan.py` (21DEC), `phase5/phrase_scan_v3.py` (06DEC), `phase5/phrase_scan_v15.py` (14DEC)): `index` differs in 3 versions. Callers:
     - unversioned: `holdout_match.py` (20OCT), `ingredient_lines.py` (14DEC), `ingredient_lines_v2.py` (25NOV), `line_rules.py` (20OCT), `line_rules_v2.py` (22NOV), `rule_score.py` (22OCT), `word_classes.py` (21OCT), `word_decisions.py` (20OCT);
     - `phase5/phrase_scan_v3.py` (06DEC): `ingredient_lines_v4.py` (14DEC), `rule_score_v4.py` (07DEC);
     - `phase5/phrase_scan_v15.py` (14DEC): `ingredient_lines_v15.py` (14DEC), `line_rules_v15.py` (14DEC), `rule_score_v15.py` (14DEC).
     - `phase5/holdout_match.py` (20OCT) patches `phrase_scan.ROOT` and `phrase_scan.index`. First check whether a pipeline command reaches it or only a review tool does. If only a tool, it moves to `tools/` in phase 4. Otherwise pass the root and the index function as arguments.
   - **`rule_score` (22OCT)** (`phase5/rule_score.py` (22OCT), `phase5/rule_score_v4.py` (07DEC), `phase5/rule_score_v15.py` (14DEC)): `foods_on_line` differs. Callers:
     - unversioned: `ingredient_lines.py` (14DEC), `ingredient_lines_v2.py` (25NOV), `word_classes.py` (21OCT);
     - `phase5/rule_score_v4.py` (07DEC): `helper_lists.py` (12DEC) (inside the deleted `apply_*` only), `ingredient_lines_v4.py` (14DEC);
     - `phase5/rule_score_v15.py` (14DEC): `ingredient_lines_v15.py` (14DEC).
   - **`line_rules` (20OCT)** (`phase5/line_rules.py` (20OCT), `phase5/line_rules_v2.py` (22NOV), `phase5/line_rules_v15.py` (14DEC)): `apply` (08NOV) and `catalogue` differ. Callers:
     - `phase5/line_rules_v2.py` (22NOV): `phase5/loader.py` (14DEC) (after 2.1);
     - `phase5/line_rules_v15.py` (14DEC): the writer;
     - unversioned: `food_po_rulings.py` (25NOV), `food_search.py` (25NOV), `holdout_match.py` (20OCT), `loader.py` (14DEC), `rule_score.py` (22OCT), `word_classes.py` (21OCT), `word_decisions.py` (20OCT).
   - **`lines`** (`phase5/lines.py` (25NOV), `phase5/lines_v3.py` (06DEC), `phase5/lines_v4.py` (14DEC), `phase5/lines_v15.py` (14DEC)): `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods` and `approved_foods` differ.
     - `phase5/lines_v4.py` (14DEC) is a star import of `phase5/lines_v3.py` (06DEC) plus 1 function, so the two are handled together.
     - After step 1, the `_v3` (06DEC) and `_v4` users are `phase5/ingredient_lines_v4.py` (14DEC), `phase5/rule_score_v4.py` (07DEC) and `phase5/word_sets_v4.py` (07DEC). If the phase 1 trace shows none of these opened, the whole v4 set (`phase5/ingredient_lines_v4.py` (14DEC), `phase5/lines_v3.py` (06DEC), `phase5/lines_v4.py` (14DEC), `phase5/rule_score_v4.py` (07DEC), `phase5/word_sets_v4.py` (07DEC), `phase5/phrase_scan_v3.py` (06DEC), `phase5/line_heading_v3.py` (06DEC)) goes as leftover files, with the deletion go, instead of being merged.
     - `load_phrases` opens `state/phase4.db` for writing. v0.1 keeps that behaviour and records it.
   - **`ingredient_lines` (14DEC)** (`phase5/ingredient_lines.py` (14DEC), `phase5/ingredient_lines_v2.py` (25NOV), `phase5/ingredient_lines_v4.py` (14DEC), `phase5/ingredient_lines_v15.py` (14DEC)): 14 functions differ (5.2). This is the largest family. One commit per two or three functions, each with its own sample compare. `extract`, `line_amount`, `_units` and `amount_shape` decide amounts; they come first, and each also gets the template compare.
5. **Remaining `_v15` (14DEC) files:** `phase5/paths_v15.py` (14DEC), `phase5/masters_io_v15.py` (14DEC), `phase5/line_state_v15.py` (15DEC), `phase5/item_amounts_v15.py` (14DEC), `phase5/optional_line_key_v15.py` (14DEC) and `phase5/raw_clean_v15.py` (19DEC) drop `_v15` (14DEC). Their unversioned leftovers were deleted in 2.4. `phase5/raw_clean.py` (19DEC) imports `phase5/raw_clean_v15.py` (19DEC); merge the two.
6. **Shared helpers under decision 1A:** `phase5/helper_lists.py` (12DEC), `phase5/masters_io.py`, `phase5/paths.py`, `phase5/optional_line_key.py` (11DEC) (the names after step 5) stay single files. Under 1B they are copied into each caller.

PO validation at the end of 2.6: the PO reads `docs/flow-map/differing-behaviours.md`. For each place where two steps treat a line differently, it shows both results on a real line. It is the list of v1 decisions (which behaviour wins), and none of them is decided in v0.1.

#### 2.7 Template lane (`phase4/`)

1. **`phase4/cc-headless/cc_loop_v2.py` (07DEC):** it replaces `cc_loop.candidates` and differs in `main` and `candidates`. Merge it into `phase4/cc-headless/cc_loop.py` (03NOV), with the v2 behaviour selected by an argument. In `pipeline/templates.py` (13DEC), `LEARN` points to `phase4/cc-headless/cc_loop.py` (03NOV) with that argument; `PY` stays `/usr/bin/python3`. Repoint `pipeline/templates_probe.py` (08DEC), and delete `phase4/cc-headless/cc_loop_v2.py` (07DEC).
2. **`pipeline/templates_probe.py` (08DEC):** it sets `cc_loop.ROOT`, `cc_loop.STATE`, `remeasure_loop.ROOT` and `remeasure_loop.STATE`. Give the functions it calls `root` and `state` arguments instead, and pass them.
3. **`phase4/cc-headless/fix_round.py` (21OCT):** it sets `cc_loop.FIX_SINCE`. Make it an argument.
4. **Page reader:** create `phase4/page_reader.py` with `Page`, `_t`, `_line_text`, `_name`, `box_holding_lines`, `repeated_lines` and `BULLET`, moved from `phase4/qwen_tools.py` (09OCT) unchanged. Repoint `phase4/sites_run.py` (11OCT), `phase4/line_rows.py` (10OCT), `phase4/title_heads.py` (09OCT) and `phase4/working_set.py` (10OCT).
   - `_fn` and `TOOLS` are tool descriptions for the model. `phase4/title_heads.py` (09OCT) imports `_fn` and builds `TOOL`; `phase4/sites_run.py` (11OCT) imports `TOOLS` and `_fn`. The phase 1 template trace shows whether the template path calls them. If it does, they move with the page reader. If not, they go with the model run.
5. **Template run out of `sites_run.py` (11OCT):** create `phase4/templates_apply.py` with what `phase4/working_set.py` (10OCT) takes from `phase4/sites_run.py` (11OCT): `QWEN_PAGES` (renamed to what it holds, a page count), `apply_template`, `learn_order`, `norm`, `prior_templates`, `recipe_path`, `sig`, `sig_hits`, `text_of`, and the functions they call. Repoint `phase4/working_set.py` (10OCT) and the other importers.
6. `sites_run.main` and its prompt (`QWEN_SYSTEM`, `render`) stay in `phase4/sites_run.py` (11OCT), which then no pipeline command loads: confirm with `tools/chain_inventory.py` (23DEC) and the trace.
7. **Delete**, with the PO deletion go (decision 7): `phase4/sites_run.py` (11OCT), `phase4/gold_exam.py` (09OCT), `phase4/gold_set.py` (08OCT), `phase4/qwen_examples.py` (09OCT), `phase4/qwen_tools.py` (09OCT), and their tests. `phase4/title_heads.py` (09OCT), `phase4/line_rows.py` (10OCT) and `phase4/compare.py` (07OCT) go only if the template trace shows them unused.
8. Check: the full test suite, the template compare on 3,000 pages with `/usr/bin/python3` (0 differences), and the sample compare.

#### 2.8 Download lane

- Rename `fetch/overnight_capture_v2.py` (05DEC) to a name without a version. Change `pipeline/plain.py` (08DEC) and any other caller (`git grep overnight_capture_v2`).
- Check: the tests and the download check compare on 3,000 pages.

### 7.3 Phase 3: folder layout (needs decisions 1 and 2)

1. Write `tools/layout_plan.py`, which writes `docs/results/v0.1-layout-plan.csv` (old path, new path, reason) from the phase 1 trace and decision 2. The PO approves the list.
2. Move the files with `git mv`, one lane per commit. Change imports, script paths in `pipeline/`, the `sys.path` lines of scripts, and the tests.
3. Check after each lane: the tests, the sample compare, ready counts, and the template or download check compare for that lane.
4. The old folders are empty afterwards and are removed with the moves.

### 7.4 Phase 4: unreached files (needs the deletion go, decision 8)

1. Write `tools/unreached_files.py`. It writes `docs/results/v0.1-unreached-files.csv`: every tracked Python file that is not reached and is not a test (103 on 23 December, Cursor's count of `version-chains.csv` (23DEC), before the inventory fix), with its kind:
   - **review tool:** run by hand to check or report; moves to `tools/` (spec 14.4: "a review script outside the pipeline folders");
   - **dead code:** no command, no tool and no test uses it, and no trace opened it; deleted with the go;
   - **data script:** writes a data file the pipeline reads (for example `input/masters/not-main/promote_classified_15DEC2026.py` (21DEC)); kept where the data lives, and named in the map.
   - Examples named by the Cursor review: `recipe-language/recipe_language_id.py` (22NOV), `phase4/cc-templates/backfill.py` (13OCT), `phase5/u0096_checks.py` (19DEC), `ingredient-cleanup/CC-shared-cleanup-v14/headings_caught_v14a.py` (13DEC).
2. The PO approves the list (the deletion go). Move the review tools, delete the dead code.
3. Unused data files stay with #652.
4. Check: the tests; `tools/unreached_files.py` shows 0 rows other than tests and tools.

### 7.5 Phase 5: layout check

1. `tools/chain_inventory.py` (23DEC): no family with more than one reached file, 0 patches in reached files.
2. A short traced sample run (the first 3,500 addresses, one part) with `--trace`: no deleted or old version file is opened.
3. Record `docs/results/v0.1-layout-check.csv`, and commit.

### 7.6 Phase 6: full check (needs the run go, decision 9)

1. `tools/full_check.py work/v0.1-full --parts 8`, without `--merge`: its `differences.csv` equals the phase 1 v0 full check (empty, if the v0 run was empty).
2. The sample run with v0.1, then `tools/compare_records.py` (21DEC) and `tools/ready_counts.py` against the baseline: 0 differences, same rows.
3. The review lists: `tools/code_compare.py` (22DEC) with the start clone (6.3) on the sample, then `tools/review_lists_compare.py` (22DEC): 0 differences.
4. The download check compare on 3,000 pages: 0 differences.
5. The template compare on 3,000 pages, with `/usr/bin/python3`: 0 differences.
6. The tests: the phase 0 result minus the cases in `docs/results/v0.1-tests-removed.csv`.
7. Record `docs/results/v0.1-full-check.csv`, and commit.

PO validation: none. The results are reported in chat.

### 7.7 Phase 7: clean up

1. Run `tools/used_files.py` (21DEC) to write `docs/port/used-files.csv` (21DEC) again.
2. Update `README.md` (21DEC):
   - remove "copied without a change in behaviour";
   - name the file of each pipeline step and each helper;
   - change the old `cd /Users/laura/GitHub-mini2025/recipe-global-database` lines in `pipeline/README.md` (14DEC) (lines 744, 780 and 819 on 23 December).
3. Commit.

### 7.8 Phase 8: file and function map, and the flow map refreshed

The file and function map is spec 14.3 step 7. It comes after the merge, so it describes only the final files.

1. **`tools/code_map.py`** (read-only) writes `docs/code-map/code-map.csv`, the facts that can be counted from the code:
   - every tracked file: kind (code, data, config, test, tool), the pipeline command and step that use it, the files it imports and the files that import it, the files and tables it reads and writes;
   - every function: file, line, the functions that call it, the names it reads from other modules;
   - every data file read by the pipeline: what it holds, who maintains it (the PO or a program, and which), the functions that read it.
2. **The markdown map, `docs/code-map/`:** one file per pipeline step in run order, plus `docs/code-map/INDEX.md`. Form proposed in spec 14.3 step 7; the PO may set another.
   - Per file: what it is for, in product words (which recipe or app result it decides); which command and step use it; what it reads and writes; imports in both directions.
   - Per function: what it does, in plain words, written by reading it and citing file and line; which recipe fields or line keys it sets or changes; which functions call it; any PO ruling it carries, with its date (for example "PO 20 Dec 12:32: a stored amount is never copied").
   - Per data file: what it holds, who maintains it, which functions read it.
3. **Check** (part of `tools/code_map.py`): any file or function in the code missing from the map, or in the map but gone from the code: 0 rows (spec 14.4).
4. **Flow map refreshed:** run the phase 0a trace again on the same lines with the final code. The traced line results must equal those of phase 0a. Update the diagrams and rule lists in `docs/flow-map/` with the new file and function names; its check shows 0 rows. Each flow-map node links to its function in `docs/code-map/`.
5. Commit. The PO reviews both maps. Marks are acted on as in any PO review: none is dropped, and open ones are listed.

### 7.9 Phase 9: record and close

1. Record v0.1 in the place of decision 10: what ran, the results, the deviations (section 3.3), the v1 decision list.
2. Make a local tag `v0.1`. The PO pushes.
3. Update the backlog: #652 (unreached Python files done; unused data files remain), #654.
4. Report in chat.

## 8. Where the PO validates

The PO validates product content only. Compares, baselines and test counts are engineering evidence: they are reported in chat and recorded, and the PO is not asked to read them.

- **Phase 0a, the flow map:** does each operation, and the order of operations, do what the product needs? Marks become v1 backlog items; v0.1 ships today's behaviour.
- **Phase 1, only if the v0 full check shows differences:** the stored recipes already differ from a fresh v0 rebuild; the PO accepts "the same differences as v0" as the full-check bar.
- **Phase 2.6, the differing behaviours:** two steps treat the same line differently; real example lines show both results. This is the input for v1 decisions.
- **Phase 3, the layout list** (decision 2) and **phase 4, the unreached-file list** (decision 8).
- **Phase 8, the file and function map and the refreshed flow map.**
- **Goes:** the run goes (decisions 3, 4, 5 and 9) and the deletion goes (decisions 6, 7 and 8).
- **Section 3.3:** the changes from spec section 14.

## 9. Risks and how they are handled

- **A merge changes a result.** The sample compare after every family catches it, and the full check at the end catches what the sample misses. On any difference: revert the commit, record the difference in the backlog, and do the family again.
- **A file loaded under a built name is missed by the inventory.** The open-file trace lists every file actually opened, in every traced run.
- **The trace itself changes a result.** Phase 1 runs the sample with and without the trace and compares them.
- **Untraced commands** (download, push, template learn and apply) may use files no traced run opens. Such files are not deleted on the trace alone; their tests run under the trace, and the code reading stays the evidence for them.
- **A removed test case also checked a behaviour of the current code.** Each case is read before removal; such a case is kept without its old-version import.
- **The sample does not cover a behaviour.** It is kept anyway; nothing is merged because the sample shows no difference.
- **Stored recipes already differ from a fresh v0 rebuild.** The v0 full check in phase 1 shows it before any change.
- **Interpreter differences.** Template runs use `/usr/bin/python3` on both sides of every compare.
- **The baseline is lost.** It is copied to the place of decision 11 with a committed manifest.
- **Concurrent PO edits** to this file, the review doc or `CLAUDE.md` (23DEC). Read before each edit, use targeted edits, and commit right away.
- **Disk:** check free space with `df -h` before phases 1 and 6. The full check writes large part folders.

## 10. Paste text for the new chat

```
Start v0.1 in /Users/laura/GitHub-mini2025/recipe-pipeline. Plan: CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md in the repo root (read it fully first), then CLAUDE.md (draft) and docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md. Spec: /Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md section 14. Do phase 0 now (no go needed): start state, inventory fix, open-file trace, ready counts, test baseline. Then phase 0a, the pipeline flow map for PO review (needs the line trace run go). Open PO decisions: shared helpers A or B (A recommended); folder layout; run goes for the line trace and the baseline; where v0.1 results and the baseline are kept; the changes from spec section 14.
```

## 11. Changes from v1 of this plan

- Phase order follows spec 14.3 step 2 (one family at a time, in run order: loader, capture, leftover pass, line writer, raw flag, shared helpers), plus the template and download lanes. v1 grouped by kind of change and put the loader last.
- Phase 0 builds the missing tools before any run: inventory fix, open-file trace, ready counts, compare commands checked.
- The baseline adds an untraced repeat run, a v0 full check, traces of every command in dry or status mode, a traced test run, and a durable copy.
- New phases: folder layout (3), unreached files (4), layout check (5). The file and function map returns to the full spec scope under `docs/code-map/` (8).
- The goal defines step and helper; capture becomes one file; the raw flag becomes one step file.
- New decisions: folder layout, standing go for the phase 2 sample compares, deletion go for unreached files, where the baseline is kept. Decision 1 now carries a recommendation.
- Section 3.3 lists the changes from spec section 14 for PO acceptance.

## 12. Where each point of the Cursor review went

The review is section 11 of `CC-PROMPT-v0.1-HANDOVER-23DEC2026.md` (23DEC).

- **11.1, the three blockers:**
  - `--by-key` → commands without the flag, 6.3, 3.3 change 2;
  - the trace does not list opened files and `-I` drops `PYTHONPATH` → new open-file trace, phase 0 step 3, 6.3;
  - false reach of `phase5/line_optional.py` (11DEC) → inventory fix, phase 0 step 2, 5.1 pending, 2.4, 2.6.
- **11.2:** decision 1 now answers best practice (A).
- **11.3:**
  - dirty tree and missing memory folder → section 0;
  - interpreters → 6, 2.7, phase 1 step 4;
  - 28,311 recipes, not pages → 3.2, 6.2;
  - 10,506 lines and the line-count method → 5, 5.1;
  - `apply_*` callers and `compile_line` → 5.3, 2.6 step 1;
  - `NON-LATIN.csv` and `phrase_memory` writes → 1, 4, 6.2;
  - the two language operations → 5.1, 6.2;
  - capture test output → 6.1;
  - test baseline → 6.1, phase 0 step 6.
- **11.4:**
  - callers checked against `chain-takes.csv` (23DEC) → 5;
  - capture test docstring names → 5.1;
  - loader importer wildcards → 5.2, 2.1;
  - template path not shown → 5.4, phase 1 step 4, 2.7 steps 4 and 7;
  - `--dry` still writes → 6.2;
  - 13-minute figure dropped → 6.2;
  - `code_compare.py` (22DEC) skips the raw flag → 6.3;
  - review-list compare needs `code_compare.py` (22DEC) first → 6.3, phase 6 step 3;
  - clone links → 6.3;
  - decisions 2 and 6 writes → decisions 3 and 4;
  - line trace across processes → phase 0a step 2;
  - languages named → 6.2;
  - phase 2 trace confirmation → phase 1 step 9;
  - `line_optional` (11DEC) in phase 3 → 2.6;
  - `quantities` (25NOV) before the `WORDS` patch removal → 2.6 step 1 first;
  - non-existent `masters_io.py` and `paths.py` → 2.6 steps 5 and 6;
  - `overnight_capture_v2.py` (05DEC) and `is_raw_v*` names → 2.5, 2.8;
  - `_fn` and `TOOLS` → 2.7 step 4;
  - test-count sentences made one rule → 3.2 item 8, 2, 6 step 6;
  - full check against stored rows → phase 1 step 6, 3.3 change 4;
  - no command for ready, held, pushable → `tools/ready_counts.py`;
  - "one file per step" not built → 3.1;
  - Python 3.13 for all commands → 6.
- **11.5, spec items:**
  - inherited directories → decision 2, phase 3;
  - annotation → phase 8;
  - unreached files → phase 4, acceptance 9;
  - every command on the sample → phase 1 step 7, 3.3 change 5;
  - family order → phase 2;
  - push-list and raw-flag compares → 3.3 change 3;
  - full map scope → phase 8, acceptance 11;
  - test sentence → 3.3 change 1;
  - every-file acceptance → 3.2 item 9;
  - best practice → decision 1.
- **11.6, dead code:** the v4 set as leftovers if never opened → 2.6 step 4; local-model files after the template trace → 2.7 step 7; unreached files → phase 4; versioned single files → 2.5, 2.8.
- **11.7, consolidation:** module values → 2.6 step 2; two behaviours in one file → 3.1; template learn path and interpreter → 2.7 step 1; step and helper defined → 3.1; capture as one file → 2.2.
- **11.8, golden master:** baseline not run → phase 1; durable copy → decision 11; interpreter → 6; test baseline → phase 0 step 6; sample coverage → phase 2.6 step 4.2.
- **11.9, business rules:** line selection script → `tools/flow_map_lines.py`; rulings beyond code comments → phase 0a step 5; helpers in the check → `08-shared-helpers.md`; review, not correction → phase 0a; whole-repository annotation → phase 8.
- **11.10, standalone pipeline:** the backlog moves in v0.2 (spec section 15); folder layout, unreached files, raw-flag files, template learn path → decision 2, phases 3, 4, 2.5 and 2.7.
- **11.11, corrections before build:** each one is covered by the entries above.
