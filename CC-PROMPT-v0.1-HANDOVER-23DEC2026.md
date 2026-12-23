# v0.1 handover: one standalone file per pipeline step

Written 23 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. This file is the working plan for v0.1: what to build, how to test it, where the PO validates, and how to carry it out. It is based on checks run on 23 December. Every count names the script and the result file it comes from.

**Dates after file names (ddMON).** Each date is the last change of that file's code:

- the last commit in this repository after the copy of 21 December that modified the file;
- otherwise, the last commit in `recipe-global-database` before 22 December (the code v0 copied).

A commit that only added a copied file does not count. Files the plan will create have no date. Stamped by `tools/date_stamp_doc.py` (23DEC); run it again after editing this file.

## 0. How to start

1. Read, in this order:
   - this file;
   - `CLAUDE.md` (23DEC) in this repository. It is a draft under PO review: `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC);
   - the global rules in `~/.claude/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, section 14 (the v0.1 spec), section 13 (v1, which comes after) and section 15 (v0.2, the backlog move).
2. Check the start state (phase 0 below). Do not start any run, deletion or push without the go named in that phase.
3. Work one phase at a time. At the end of each phase:
   - commit locally;
   - record the result in section 14 of the review doc, or in the file the PO names for v0.1 records;
   - tell the PO in chat, in at most 150 words, what was done and what the next phase needs.

This chat starts with an empty memory folder, and the guard hook of the old repository does not exist here. Protected actions are held by `CLAUDE.md` (23DEC) and the permission prompts only.

## 1. Rules for this work

- **Global rules:** no first person, no anthropomorphism, passive or third-person form, terseness.
- **Protected actions, each needing its own PO go:**
  - `git push`, remotes, history rewrites;
  - network fetches;
  - Supabase writes;
  - runs of pipeline commands on corpus data;
  - deletions;
  - stopping processes not started in the session;
  - hand edits of `input/masters/`.
- **Without a go:** read-only checks, tests and scripts that only read.
- **No change of results in v0.1.** Every recipe, every ingredient line, the raw flag, the review lists and the template output must stay identical. A known defect is not fixed in v0.1, even when the fix is obvious; it goes to v1 and the backlog.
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

- `recipe-pipeline` (v0) is a copy, made on 21 December 2026, of the pipeline in `recipe-global-database` (v15 code), with only folder paths changed. Proof that v0 gives the same results as v15 is in section 12.3 of the review doc.
- GitHub `virtualaura/recipe-pipeline`, `main`:
  - Run results over 1 MB were removed from the history on 23 December; the old history is in `/Users/laura/GitHub-mini2025/recipe-pipeline-before-history-clean-23DEC2026.bundle`.
  - The latest commits are local and not pushed. Read `git log` and `git status -sb` at the start.
- `recipe-global-database` is frozen: it is read for history and rulings, and no code is changed there.
- Product rulings that touch this work:
  - a line's food is what the page prints (as printed is the default);
  - master foods come only from `input/masters/`;
  - amounts come from the printed line only (PO 20 December 12:32 and earlier). That is #653, a v1 change, not a v0.1 change.
- Backlog items linked to v0.1:
  - #652: prune unused files;
  - #653: amounts from the printed line (v1);
  - #654: copy the raw flag answer key into v0;
  - #650, #651, #641: v1.

## 3. Goal and acceptance

Goal: each pipeline step is one file, without a version in its name. That file can be read top to bottom to see what the step does. No code of the dropped local-model approach is loaded, and no leftover version files remain.

v0.1 is accepted when all of the following hold:

1. `tools/chain_inventory.py` (23DEC) shows no family with more than one reached file, and `docs/results/runtime-patches.csv` (23DEC) has 0 rows for reached files.
2. The sample compare on 29,225 pages and the full check of all pushable recipes show 0 differences in every product column and every ingredient-line key. The counts of ready, held and pushable recipes are unchanged.
3. The template compare on 3,000 pages, the download check compare on 3,000 pages and the review-list compare show 0 differences.
4. The test suite passes. Its count is the phase 0 count minus the test cases removed with the leftover files (phase 2), each listed in `docs/results/v0.1-tests-removed.csv`. The baseline is 1277 passed and 9 skipped (`docs/results/test-log-22DEC2026.txt` (22DEC)).
5. The pipeline flow map (phase 0a, brought up to date in phase 10) exists, and the PO has reviewed it. Its check shows 0 functions run by the pipeline that are missing from the map, and 0 map entries that point to code that no longer exists.
6. No file of the local-model approach is loaded: `gold_exam` (09OCT), `gold_set` (08OCT), `qwen_examples` (09OCT), `qwen_tools` (09OCT), and the model run in `sites_run.py` (11OCT).

## 4. Decisions needed from the PO, and when they block

1. **Shared helper files (blocks phases 4 to 6).**
   - **A.** Code used by several steps stays in one helper file, with one version, imported plainly and never patched.
   - **B.** Every step file carries its own copy of each helper it uses.
   - The plan below is written for A. Under B, phase 6 copies each helper into its callers instead of keeping it, and the file index of phase 10 lists the copies.
2. **Run go for the baseline (blocks phase 1).** Three runs: one `pipeline records --dry` run on the 29,225 sample, one template extraction on 3,000 pages, and one download check on 3,000 saved pages. They write only `work/`, and the files the loader opens (see 6.2).
3. **Deletion go for the leftover version files (blocks phase 2).** The list is in 5.1.
4. **Deletion go for the local-model files (blocks the end of phase 7).** The list is in 7.7.
5. **Run go for the full check (blocks phase 8).**
6. **Run go for the line trace of the flow map (blocks phase 0a).** About 30 recipe lines, read from stored pages and run through the pipeline steps in memory. Only `docs/flow-map/` is written. The PO may add lines to the list.
7. **Where v0.1 results are recorded.** The default is section 14 of the review doc in `recipe-global-database`. That repository is meant to be frozen, so the PO may name a file in this repository instead.

## 5. What is there today (measured 23 December)

Scripts (read-only, they parse files): `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC). Results in `docs/results/`: `version-chains.csv` (23DEC), `version-families.csv` (23DEC), `runtime-patches.csv` (23DEC), `chain-functions.csv` (23DEC), `chain-takes.csv` (23DEC), `chain-function-diffs.csv` (23DEC).

"Reached" means reachable from the pipeline commands. The count starts from `docs/port/used-files.csv` (21DEC) (`tools/used_files.py` (21DEC)). It follows imports, and script names written in strings other than docstrings. It is a reading of the code, and the traced run in phase 1 confirms it.

### 5.1 Leftover versions that nothing loads (26 files, about 10,700 lines)

- `ingredient-cleanup/capture-v3/CC__capture_body_v3_8.py` (06DEC) (1,464 lines), `CC__capture_body_v3_12.py` (11DEC) (1,729), `CC__capture_body_v3_14a.py` (13DEC) (1,889), `CC__capture_body_v3_14c.py` (13DEC) (2,044)
- `ingredient-cleanup/capture-v3/helpers_ship.py` (14DEC) (45)
- `phase5/ingredient_json_write_v4.py` (13DEC) (501), `_v5.py` (14DEC) (79), `_v6.py` (14DEC) (56), `_v7.py` (14DEC) (77), `_v8.py` (14DEC) (39), `_v9.py` (14DEC) (39), `_v11.py` (14DEC) (47), `_v12.py` (14DEC) (66), `_v13.py` (11DEC) (307)
- `phase5/ingredient_lines_v3.py` (06DEC) (798)
- `phase5/item_amounts_v3.py` (06DEC) (55), `phase5/item_amounts_v4.py` (07DEC) (58)
- `phase5/line_optional_v14.py` (12DEC) (54)
- `phase5/line_rules_v3.py` (14DEC) (98)
- `phase5/line_state_v14.py` (12DEC) (55)
- `phase5/lines_v14.py` (13DEC) (432)
- `phase5/masters_io_v14.py` (12DEC) (227)
- `phase5/optional_line_key.py` (11DEC) (42)
- `phase5/paths_v14.py` (12DEC) (10)
- `recipe-language/lexicon.py` (26NOV) (137), `recipe-language/lexicon_v14.py` (12DEC) (158). Neither is reached. Before deleting, confirm which file the languages step of `pipeline records` uses: phase 1's trace shows it.

Tests import some of them. Those test cases check that the current code gives the same results as an older version. v0.1 is accepted by comparing v0.1 with v0 on real recipes, so those cases are removed with the files (phase 2):

- `phase5/test_ingredient_json_write_v15.py` (21DEC) imports `ingredient_json_write_v4` (13DEC), `_v7` (14DEC), `_v13` (11DEC), `ingredient_lines_v3` (06DEC), `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC), `lexicon_v14` (12DEC), and names `CC__capture_body_v3_8` (06DEC) and `_v3_12` (11DEC).
- `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC) imports `CC__capture_body_v3_12` (11DEC), `_v3_14a` (13DEC), `_v3_14c` (13DEC), `line_rules_v3` (14DEC) and `masters_io_v14` (12DEC).

### 5.2 Several versions of one step in use at the same time

This is the main problem: a recipe line is read by different versions of the same code in different steps of one run. "Who loads it" comes from the imports column of `version-chains.csv` (23DEC).

- `phase5/loader` (`loader.py` (14DEC), `loader_v2.py` (26NOV)):
  - `loader_v2.py` (26NOV) is the load step of `pipeline records`;
  - `loader.py` (14DEC) is loaded by `push_supabase.py` (19DEC), `push_loop.py` (22OCT), `catalogue_loop.py` (18DEC), `archive_push_ledger.py` (18DEC), `export.py` (18DEC), `cleanup_*`, `holdout_match.py` (20OCT), `ingredient_lines.py` (14DEC), `rule_score.py` (22OCT), `food_*`, `word_*` and `pile_counts.py` (10NOV).
  - 3 functions differ: `main`, `read_pages`, `context`. 10 are the same.
- `phase5/ingredient_lines` (`ingredient_lines.py` (14DEC), `_v2` (25NOV), `_v4` (14DEC), `_v15` (14DEC)):
  - `_v2` (25NOV) is used by `loader_v2.py` (26NOV);
  - `_v15` (14DEC) by `ingredient_json_write_v15.py` (19DEC) and `item_amounts_v15.py` (14DEC);
  - `_v4` (14DEC) by `helper_lists.py` (12DEC);
  - the unversioned file by `loader.py` (14DEC), `rule_score.py` (22OCT), `holdout_match.py` (20OCT), `food_counts.py` (20OCT), `s2_phrases.py` (04SEP) and `word_decisions.py` (20OCT).
  - 14 functions differ: `_b7_reading`, `_extract_core`, `_likely_typo_phrase`, `_units`, `amount_shape`, `count_compound`, `count_ending`, `extract`, `line_amount`, `one_food_reading`, `or_alternatives`, `scan_fallback`, `scan_list`, `uncovered`. 14 are the same.
- `phase5/lines` (`lines.py`, `_v3` (06DEC), `_v4` (14DEC), `_v15` (14DEC)):
  - `_v15` (14DEC) is used by the `_v15` (14DEC) set;
  - `_v3` (06DEC) and `_v4` (14DEC) by `helper_lists.py` (12DEC), `ingredient_lines_v4.py` (14DEC), `rule_score_v4.py` (07DEC) and `word_sets_v4.py` (07DEC);
  - the unversioned file by the loader set and 12 more files.
  - 6 functions differ: `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods`, `approved_foods`. 8 are the same.
- `phase5/line_rules` (`line_rules.py` (20OCT), `_v2` (22NOV), `_v15` (14DEC)): `_v2` (22NOV) is used by `loader_v2.py` (26NOV), `_v15` (14DEC) by the writer. 2 functions differ (`apply` (08NOV), `catalogue`), 1 is the same.
- `phase5/phrase_scan` (`phrase_scan.py` (21DEC), `_v3` (06DEC), `_v15` (14DEC)): 1 function differs (`index`), 6 are the same.
- `phase5/rule_score` (`rule_score.py` (22OCT), `_v4` (07DEC), `_v15` (14DEC)): 1 function differs (`foods_on_line`), 6 are the same.
- Families whose versions have identical functions, in `chain-function-diffs.csv` (23DEC):
  - `brand_split` (11NOV): `brand_split.py` (11NOV) for `accepted_foods.py` (11NOV), `_v15` (14DEC) for the capture;
  - `foodname`;
  - `line_heading` (06DEC) (`_v3` (06DEC), unversioned, `_v15` (14DEC));
  - `line_optional` (11DEC): the capture and the writer import both `line_optional.py` (11DEC) and `_v15` (14DEC);
  - `quantities` (25NOV);
  - `word_sets` (`word_sets_v4.py` (07DEC), `word_sets_v15.py` (14DEC)).
  - Their module-level values (constants, file paths) can still differ; phase 3 checks them.
- `phase4/cc-headless/cc_loop` (`cc_loop.py` (03NOV), `cc_loop_v2.py` (07DEC)): `cc_loop_v2.py` (07DEC) takes 10 names from `cc_loop.py` (03NOV) and replaces `cc_loop.candidates`. 2 functions differ (`main`, `candidates`).
- `phase5/raw_clean`: `raw_clean.py` (19DEC) imports `raw_clean_v15.py` (19DEC), and both are reached.

### 5.3 Run-time patches in reached files (38)

From `runtime-patches.csv` (23DEC):

- `phase5/helper_lists.py` (12DEC) **(12DEC) (28):**
  - `apply_amount_reader` installs `UNITS`, `LINE`, `split`, `PLUS_MID`, `UNIT_WORD` and `split_line` into `ingredient_lines_v4` (14DEC), `lines_v3` (06DEC), `lines_v4` (14DEC) and `rule_score_v4` (07DEC);
  - `apply_keep_in_food` installs `KEEP_IN_FOOD`, `KEEP_IN_FOOD_PHRASES` and `qualifier_table` into `ingredient_lines_v4` (14DEC);
  - `apply_word_lists` installs `WORDS` into `quantities` (25NOV);
  - each has a `restore_*` function.
  - Their only callers are the leftover writer versions `ingredient_json_write_v8.py` (14DEC), `ingredient_json_write_v9.py` (14DEC) and `ingredient_json_write_v11.py` (14DEC) (`git grep`, 23 December). So in today's runs these functions are most likely never called. That is an inference: the phase 1 trace settles it.
- `pipeline/templates_probe.py` (08DEC) **(08DEC) (4):** sets `ROOT` and `STATE` in `cc_loop` (03NOV) and `remeasure_loop` (22OCT).
- `pipeline/raw_flag.py` (21DEC) **(21DEC) (2):** sets `BIG` and `OUT` in `is_raw_v4_score` (18DEC).
- `phase5/holdout_match.py` (20OCT) **(20OCT) (2):** sets `ROOT` and `index` in `phrase_scan` (21DEC).
- `phase4/cc-headless/fix_round.py` (21OCT) **(21OCT) (1):** sets `cc_loop.FIX_SINCE`.
- `phase4/cc-headless/cc_loop_v2.py` (07DEC) **(07DEC) (1):** replaces `cc_loop.candidates`.

### 5.4 Local-model code still loaded

- `phase4/working_set.py` (10OCT) imports `phase4/sites_run.py` (11OCT) and uses `QWEN_PAGES`, `apply_template`, `learn_order`, `norm`, `prior_templates`, `recipe_path`, `sig`, `sig_hits` and `text_of` from it.
- `sites_run.py` (11OCT) imports `QWEN_SYSTEM` from `phase4/gold_exam.py` (09OCT) (which loads `phase4/gold_set.py` (08OCT)) and `render` from `phase4/qwen_examples.py` (09OCT). Both are used in `sites_run.main` (line 811), the overnight model run.
- `phase4/qwen_tools.py` (09OCT) holds `Page` and the line readers `_t`, `_line_text`, `_name`, `box_holding_lines` and `repeated_lines`, plus `_fn` and `TOOLS` (tool descriptions for the model). The template step uses them through `sites_run.py` (11OCT), `line_rows.py` (10OCT), `title_heads.py` (09OCT) and `working_set.py` (10OCT); `title_heads.py` (09OCT) also loads `phase4/compare.py` (07OCT).
- The "DEAD CODE" notes committed in the old repository for `qwen_tools.py` (09OCT), `compare.py` (07OCT) and `title_heads.py` (09OCT) are wrong for v0: the template step uses those files.

## 6. Tools and commands

All commands run from `/Users/laura/GitHub-mini2025/recipe-pipeline` with `venv/bin/python` (Python 3.13).

### 6.1 Tests

- Full suite (the 22 December command): `venv/bin/python -m pytest -q tests pipeline phase4/cc-templates phase4/cc-headless --import-mode=importlib phase5 -p no:cacheprovider`. The baseline is 1277 passed, 9 skipped.
- The tests of `ingredient-cleanup/capture-v3/` are not in that command. Run them as their files say (`test_CC__capture_v3_15.py` (19DEC), `test_leftover_pass_v15.py` (21DEC), `test_build_to_classify_v15.py` (14DEC), `test_optional_align_e2e_v15.py` (14DEC)), and record their counts in phase 0.

### 6.2 Recipe steps on the sample

- Command: `venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline --parts 8`.
  - `--dry` stops before the merge, so nothing is written to `state/phase5.db`.
  - `--keep` keeps the part folders.
- Steps per part (`pipeline/records.py` (21DEC)): `phase5.loader_v2`, reviewed languages, `CC__capture_v3_15.py` (14DEC), `leftover_pass_v15.py` (14DEC), `ingredient_json_write_v15.py` (19DEC), and the raw flag `pipeline/raw_flag.py` (21DEC).
- Known write outside `work/`: `phase5/lines.py` (25NOV) `load_phrases` opens `state/phase4.db` for writing and runs `CREATE TABLE IF NOT EXISTS phrase_memory`. The table exists, so nothing changes. That is noted, not fixed, in v0.1: making it read-only is in the v1 first step.
- How long it takes: the 21 December sample runs of 28,567 recipes took about 13 minutes each with 8 parts. That is read from the file times in the old scratch folder, so it is an estimate.

### 6.3 Compares

- **Recipes and lines:** `venv/bin/python tools/compare_records.py work/v0.1-baseline work/v0.1-check-<NAME> --by-key --out docs/results/v0.1-check-<NAME>.csv`. It exits with 1 when anything differs.
- **Both code versions in one go:** `tools/code_compare.py OTHER_ROOT URLS WORK NAME`. `OTHER_ROOT` can be a clone of this repository at the v0.1 start commit: `git clone --no-local . ../recipe-pipeline-v0.1-start && git -C ../recipe-pipeline-v0.1-start checkout <start commit>`. The data folders must be links, as `tools/v15_code_copy.py` (22DEC) makes them.
- **Review lists:** `tools/review_lists_compare.py WORK OTHER_ROOT NAME`. It writes into copies of the masters inside `WORK`, never into `input/masters/`.
- **Template step:** `tools/extract_sample.py docs/results/template-sample-3000-addresses.txt OUT.jsonl`, run before and after, then `tools/jsonl_compare.py NAME BEFORE.jsonl AFTER.jsonl`.
- **Download check:** `tools/gate_sample.py docs/results/gate-sample-3000-pages.txt OUT.jsonl`, before and after, then `tools/jsonl_compare.py` (22DEC).
- **Full check:** `tools/full_check.py OUT_DIR --parts 8`, without `--merge`. It rebuilds every pushable recipe and compares it with `state/phase5.db`.
- **File trace:** add `TRACE_FILES=DIR PYTHONPATH=tools/trace` to a command; `tools/trace_report.py DIR` then lists the files looked for.
- **Layout:** `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC) (read-only).

## 7. Work plan

Each phase lists what changes, file by file and function by function, then the test, then the PO validation, then the commit. A phase starts only when the one before it is accepted.

### 7.0 Phase 0: start state (no go needed)

1. `git status -sb` and `git log --oneline -5`. Record the start commit in `docs/results/v0.1-start.csv`: commit, date, branch state.
2. Run the full test suite and the capture-v3 tests. Save the output to `docs/results/v0.1-tests-before.txt`. If the counts differ from 1277 passed and 9 skipped, report it and stop.
3. Run `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC) again. Confirm the counts of section 5: 44 reached files in families, 26 leftover files, 38 patches, 29 differing functions.
4. Check that `docs/results/sample-29225-addresses.txt` (22DEC), `template-sample-3000-addresses.txt` (22DEC) and `gate-sample-3000-pages.txt` (22DEC) exist.
5. Commit: "v0.1 phase 0: start state".

PO validation: none. Report the counts in chat.

### 7.0a Phase 0a: pipeline flow map for PO review (needs the run go, decision 6)

Purpose: show the PO how a recipe moves through the pipeline, written for a product reader, not an engineer. It shows:
- every operation done to a page, a recipe and an ingredient line;
- the order of those operations;
- the business rule each operation carries.

The order matters for the product. For example, the "and"/"or" split sometimes captures text after a comma. v0.1 does not change the flow, so the map is built on v0 now and brought up to date with new file names in phase 10.

Everything in the map comes from the code and from a traced run, never from memory or from older documents. Output goes in `docs/flow-map/`.

1. **Line trace tool: `tools/line_trace.py`** (new, writes only `docs/flow-map/`).
   - It runs the per-line steps in memory for a given list of lines, in the order `pipeline/records.py` (21DEC) runs them: load and line split (`phase5/loader_v2.py` (26NOV)), languages, capture (`CC__capture_v3_15.py` (14DEC) and `CC__capture_body_v3_15.py` (15DEC)), leftover pass (`leftover_pass_v15.py` (14DEC)), line writer (`ingredient_json_write_v15.py` (19DEC)), raw flag (`pipeline/raw_flag.py` (21DEC)).
   - It records every function call inside those steps (`sys.setprofile`, limited to files of this repository). For each call it saves the order, the file, the function, and the line text or line fields before and after the call. A function that leaves the line unchanged is listed as "checked, no change".
   - Output: `docs/flow-map/trace-calls.csv`, one row per call per line.
2. **Lines to trace: `docs/flow-map/trace-lines.csv`**, about 30 English lines from stored recipes, each found in more than one recipe. At least one line for each case:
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

   The PO may add lines. Each line gets its recipe address.
3. **Whole pipeline: `docs/flow-map/00-pipeline.md`.** One Mermaid flowchart from the pipeline commands to their steps, files and data:
   - what each step reads and writes: databases, `input/masters/`, helper files, work folders;
   - where a recipe can stop: held, skipped, not pushable;
   - each node's text is a plain sentence, with the file in brackets.
4. **One file per step: `docs/flow-map/01-load.md`, `02-capture.md`, `03-leftover.md`, `04-line-writer.md`, `05-raw-flag.md`, `06-push.md`, `07-templates.md`.** Each has:
   - a Mermaid flowchart of the operations on one ingredient line, in run order, built from `trace-calls.csv`. Decisions are diamonds ("Does the line hold ' or '?"). Each node gives the effect in plain words, and the function and file in brackets;
   - below it, the business rules in run order. Each rule gets:
     - one sentence of what happens to the line;
     - its position in the order;
     - the file, function and line number;
     - the PO ruling it carries, with its date, as named in the code's comments and docstrings, or "no ruling named in the code";
     - one traced example, the line before and after;
   - known order effects, each with a traced example: an operation whose result depends on an earlier one, such as the "or" split and the comma handling.
5. **Walk-throughs: `docs/flow-map/examples.md`.** Each traced line, step by step: the text and fields after every operation that changed it, ending with the stored ingredient fields. Written as nested lists, not tables.
6. **Check (part of `tools/line_trace.py`).** Every function that appears in `trace-calls.csv` must appear in a step file. Every function named in a step file must exist in the code. The result is written to `docs/flow-map/check.csv`, which must have 0 rows.
7. Commit: "v0.1 phase 0a: pipeline flow map".

PO validation: the PO reads `00-pipeline.md`, the step files and `examples.md`, and marks any operation whose effect or order is wrong for the product. Each mark goes to the backlog as a v1 item, and none is dropped. v0.1 changes no results, so no mark is fixed in v0.1.

### 7.1 Phase 1: baseline (needs the run go, decision 2)

1. Run the recipe steps on the sample with the file trace on: `TRACE_FILES=work/v0.1-trace PYTHONPATH=tools/trace venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline --parts 8`.
2. Run `tools/trace_report.py work/v0.1-trace`, and write the list of Python files and data files actually opened to `docs/results/v0.1-trace-files.csv`. Compare it with "reached" in `version-chains.csv` (23DEC):
   - a file opened but not counted as reached is added to the plan;
   - a reached file never opened is marked "not opened in the sample". It is not deleted on that ground alone, because other commands may use it.
3. Template step baseline: `tools/extract_sample.py docs/results/template-sample-3000-addresses.txt work/v0.1-baseline/template.jsonl`.
4. Download check baseline: `tools/gate_sample.py docs/results/gate-sample-3000-pages.txt work/v0.1-baseline/gate.jsonl`.
5. Record `docs/results/v0.1-baseline-run.csv`: the commit, the address files, the counts of recipes, lines, ready, held and pushable, and the time taken.
6. Commit: "v0.1 phase 1: baseline". `work/` stays out of git.

PO validation: none. This is engineering evidence; the counts are reported in chat.

### 7.2 Phase 2: leftover versions out (needs the deletion go, decision 3)

1. Remove the test cases that import leftover versions. Before removing, read each case:
   - A case that only checks "the current code equals version N" is removed.
   - A case that also checks a behaviour of the current code is kept, without the old-version import.
   - Every removed case is listed in `docs/results/v0.1-tests-removed.csv`: file, test name, what it checked.

   The cases are in:
   - `phase5/test_ingredient_json_write_v15.py` (21DEC): the uses of `ingredient_json_write_v4` (13DEC), `_v7` (14DEC), `_v13` (11DEC) (`W13v13`), `ingredient_lines_v3` (06DEC), `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC) and `lexicon_v14` (12DEC). Line 192 checks that `CC__capture_body_v3_8` (06DEC) is not named; that check stays.
   - `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC): the uses of `CC__capture_body_v3_12` (11DEC), `_v3_14a` (13DEC), `_v3_14c` (13DEC), `line_rules_v3` (14DEC) and `masters_io_v14` (12DEC).
2. Run the tests: the phase 0 count minus the removed cases.
3. Delete the 26 files of 5.1 with `git rm`, after confirming from the trace that none was opened. The two `lexicon` (26NOV) files go only if the trace shows another file serving the languages step.
4. Run the tests again; `tools/chain_inventory.py` (23DEC) then shows 0 leftover files.
5. Run the recipe steps on the sample into `work/v0.1-check-phase2`, then `tools/compare_records.py` (21DEC): 0 differences.
6. Commit: "v0.1 phase 2: leftover versions removed (26 files)".

PO validation: none beyond the deletion go (decision 3). The compare result is reported in chat.

### 7.3 Phase 3: families with identical versions

For each family below:

1. Compare module-level values (constants, file paths, imported modules) between the versions. The comparison is added to `tools/chain_functions.py` (23DEC) as a fourth result file, `chain-module-values.csv`.
2. If all are the same, keep one file under the name without a version and repoint every importer.
3. If a value differs, keep each value under its own name in the one file, and pass it from the caller.

Families:

- `phase5/brand_split.py` (11NOV) **(11NOV):** keep the unversioned file. Repoint `CC__capture_body_v3_15.py` (15DEC), which imports `brand_split_v15` (14DEC). Delete `brand_split_v15.py` (14DEC).
- `phase5/foodname.py` (20OCT) **(20OCT):** repoint `ingredient_lines_v15.py` (14DEC) and `lines_v15.py` (14DEC). Delete `foodname_v15.py` (14DEC).
- `phase5/line_heading.py` (06DEC) **(06DEC):**
  - repoint `CC__capture_body_v3_15.py` (15DEC) and `ingredient_lines_v15.py` (14DEC), which use `_v15` (14DEC);
  - repoint `ingredient_lines_v4.py` (14DEC), which uses `_v3` (06DEC);
  - delete `line_heading_v3.py` (06DEC) and `line_heading_v15.py` (14DEC).
- `phase5/line_optional.py` (11DEC) **(11DEC):** the capture and the writer import both versions. Repoint both to the one file, and delete `line_optional_v15.py` (14DEC).
- `phase5/quantities.py` (25NOV) **(25NOV):** repoint `ingredient_json_write_v15.py` (19DEC), which uses `_v15` (14DEC). Delete `quantities_v15.py` (14DEC). Before that, the `WORDS` patch of `helper_lists.apply_word_lists` must be gone (phase 5).
- `phase5/word_sets.py`**:** there is no unversioned file today. Rename `word_sets_v15.py` (14DEC) to `word_sets.py`, repoint `ingredient_lines_v15.py` (14DEC) and `rule_score_v15.py` (14DEC), and handle `word_sets_v4.py` (07DEC) in phase 4 together with its `_v4` (07DEC) users.

Test after each family: the tests, then the sample compare into `work/v0.1-check-<family>` with 0 differences. Commit per family.

PO validation: none per family. Report a summary at the end of the phase.

### 7.4 Phase 4: families whose versions differ (decision 1 applies)

The rule: today's results must not change, so every differing behaviour is kept for the caller that uses it today. Each pair goes into a "v1 decision" list for the PO: which behaviour should win.

Order, from the fewest differences, so that each step is small: `phrase_scan` (21DEC), `rule_score` (22OCT), `line_rules` (20OCT), `lines`, `ingredient_lines` (14DEC), then `loader` (14DEC) last, because the loader uses all of them.

For each family:

1. Read each differing function in every version. Write one row per function into `docs/results/v0.1-differing-functions.csv`:
   - family, function;
   - the versions and their callers;
   - what differs, in one plain sentence for a product reader (what happens to a recipe line), not in code terms;
   - an example line where the results differ, if one is found in the baseline, with the result of each version; otherwise "no difference seen in the sample";
   - the flow-map step where the function runs (phase 0a).
   The same content also goes into `docs/flow-map/differing-behaviours.md` as nested lists, for the PO.
2. If the sample shows no line where the versions give different results, the behaviours are not merged on that ground alone. A difference may show outside the sample. Keep both, and record the fact for the v1 decision.
3. Build the one file:
   - one copy of each identical function;
   - each differing function once per behaviour, named by what it does differently, never by a version number. For example, if `split` of `lines.py` and `lines_v15.py` (14DEC) differ only in the unit list they read, the one function takes the unit list as an argument, and each caller passes its own.
   - Prefer an argument over a second function wherever the difference is a value: a word list, a pattern or a file.
4. Repoint every caller, and delete the version files.
5. Test: the tests, then the sample compare (0 differences), and the template compare for families the template step loads.

Family details:

- `phrase_scan` (21DEC) **(21DEC) (**`phrase_scan.py` (21DEC) **(21DEC),** `_v3` (06DEC) **(06DEC),** `_v15` (14DEC) **(14DEC)):** `index` differs in 3 versions. Callers:
  - unversioned: `holdout_match.py` (20OCT), `ingredient_lines.py` (14DEC), `ingredient_lines_v2.py` (25NOV), `line_rules.py` (20OCT), `line_rules_v2.py` (22NOV), `rule_score.py` (22OCT), `word_classes.py` (21OCT), `word_decisions.py` (20OCT);
  - `_v3` (06DEC): `ingredient_lines_v4.py` (14DEC), `rule_score_v4.py` (07DEC);
  - `_v15` (14DEC): `ingredient_lines_v15.py` (14DEC), `line_rules_v15.py` (14DEC), `rule_score_v15.py` (14DEC).
  - `holdout_match.py` (20OCT) also patches `phrase_scan.ROOT` and `phrase_scan.index` (phase 5).
- `rule_score` (22OCT) **(22OCT) (**`rule_score.py` (22OCT) **(22OCT),** `_v4` (07DEC) **(07DEC),** `_v15` (14DEC) **(14DEC)):** `foods_on_line` differs. Callers:
  - unversioned: `ingredient_lines.py` (14DEC), `ingredient_lines_v2.py` (25NOV), `word_classes.py` (21OCT);
  - `_v4` (07DEC): `helper_lists.py` (12DEC), `ingredient_lines_v4.py` (14DEC);
  - `_v15` (14DEC): `ingredient_lines_v15.py` (14DEC).
- `line_rules` (20OCT) **(20OCT) (**`line_rules.py` (20OCT) **(20OCT),** `_v2` (22NOV) **(22NOV),** `_v15` (14DEC) **(14DEC)):** `apply` (08NOV) and `catalogue` differ. Callers:
  - `_v2` (22NOV): `loader_v2.py` (26NOV);
  - `_v15` (14DEC): `ingredient_json_write_v15.py` (19DEC);
  - unversioned: `food_po_rulings.py` (25NOV), `food_search.py` (25NOV), `holdout_match.py` (20OCT), `loader.py` (14DEC), `rule_score.py` (22OCT), `word_classes.py` (21OCT), `word_decisions.py` (20OCT).
- `lines` **(**`phase5/lines.py` (25NOV) **(25NOV),** `phase5/lines_v3.py` (06DEC) **(06DEC),** `phase5/lines_v4.py` (14DEC) **(14DEC),** `phase5/lines_v15.py` (14DEC) **(14DEC)):** `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods` and `approved_foods` differ.
  - `lines_v4.py` (14DEC) is a star import of `lines_v3.py` (06DEC) plus 1 function, so the two are handled together.
  - Note: `load_phrases` opens `state/phase4.db` for writing. v0.1 keeps that behaviour and records it; making it read-only is v1.
- `ingredient_lines` (14DEC) **(14DEC) (**`ingredient_lines.py` (14DEC) **(14DEC),** `_v2` (25NOV) **(25NOV),** `_v4` (14DEC) **(14DEC),** `_v15` (14DEC) **(14DEC)):** 14 functions differ (5.2). This is the largest family. Split it into one commit per two or three functions, each with its own sample compare.
  - `extract`, `line_amount`, `_units` and `amount_shape` decide amounts. They come first, and each gets the template compare too.
  - `ingredient_lines_v4.py` (14DEC) is used only through `helper_lists.py` (12DEC). If phase 5 removes the `apply_*` functions and the trace shows `_v4` (14DEC) is never opened, `_v4` (14DEC) goes as a leftover file instead of being merged.
- `loader` (14DEC) **(14DEC) (**`loader.py` (14DEC) **(14DEC),** `loader_v2.py` (26NOV) **(26NOV)):** `main`, `read_pages` and `context` differ.
  - `loader_v2.py` (26NOV) is the load step of `pipeline records`.
  - `loader.py` (14DEC) is imported by `push_supabase.py` (19DEC), `push_loop.py` (22OCT), `catalogue_loop.py` (18DEC) and others. Before the merge, list the names each importer takes from `loader.py` (14DEC) (`git grep -n "from phase5.loader import\|loader\."`), and record them in `docs/results/v0.1-loader-importers.csv`.
  - The one file `phase5/loader.py` (14DEC) keeps the load step's `main` and `read_pages`, plus whatever the push and the other importers take. `pipeline/records.py` (21DEC) then calls `phase5.loader`.

PO validation at the end of phase 4: the PO reads `docs/flow-map/differing-behaviours.md`. For each place where two steps treat a line differently, it shows both results on a real line. It is the list of v1 decisions (which behaviour wins), and none of them is decided in v0.1.

### 7.5 Phase 5: run-time patches out

- `phase5/helper_lists.py` (12DEC) **(12DEC):** delete `apply_amount_reader`, `restore_amount_reader`, `apply_keep_in_food`, `restore_keep_in_food`, `apply_word_lists` and `restore_word_lists`, together with the module state they keep (`_WORD_LIST_ORIG` and the like). Their only callers were the leftover writer versions deleted in phase 2. The trace of phase 1 must show they were not called in the baseline. If it shows they were, stop and report.
- `pipeline/templates_probe.py` (08DEC) **(08DEC):** it sets `cc_loop.ROOT`, `cc_loop.STATE`, `remeasure_loop.ROOT` and `remeasure_loop.STATE`. Give the functions it calls `root` and `state` arguments instead, and pass them.
- `pipeline/raw_flag.py` (21DEC) **(21DEC):** it sets `is_raw_v4_score.BIG` and `is_raw_v4_score.OUT`. Pass them as arguments to the function it calls in `is-raw-cleanup-16DEC2026/is_raw_v4_score.py` (18DEC). The raw flag of every sample recipe must stay identical.
- `phase5/holdout_match.py` (20OCT) **(20OCT):** it sets `phrase_scan.ROOT` and `phrase_scan.index`. Pass the root and the index function as arguments. Check first whether `holdout_match.py` (20OCT) is reached by a pipeline command at all, or only by a review tool. If only by a tool, it moves out with the review scripts (#652).
- `phase4/cc-headless/fix_round.py` (21OCT) **(21OCT):** it sets `cc_loop.FIX_SINCE`. Make it an argument.
- `phase4/cc-headless/cc_loop_v2.py` (07DEC) **(07DEC):** it replaces `cc_loop.candidates` and differs in `main` and `candidates`. Merge it into `cc_loop.py` (03NOV), with the v2 behaviour selected by an argument that `pipeline templates learn` passes (`pipeline/templates.py` (13DEC), `learn_cmd`). Repoint `templates_probe.py` (08DEC), and delete `cc_loop_v2.py` (07DEC).

Test: the tests, then the sample compare, the template compare, and `tools/chain_inventory.py` (23DEC) with 0 patches in reached files. Commit per file.

### 7.6 Phase 6: names without versions, and the shared helpers

After phases 3 to 5, rename the remaining single files to names without versions. Change every import, every script path in `pipeline/records.py` (21DEC), and the tests:

- `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py` (15DEC) becomes `capture_body.py`.
  - The writer imports it by module name (`from CC__capture_body_v3_15 import run_key, TOK, T30_KEYS, SALT_O23`, `ingredient_json_write_v15.py` (19DEC) line 48), and the tests do too.
- `CC__capture_v3_15.py` (14DEC) becomes `capture.py`.
- `leftover_pass_v15.py` (14DEC), `build_to_classify_v15.py` (14DEC), `write_headings_csv_v15.py` (14DEC) and `helpers_ship_v15.py` (14DEC) drop `_v15` (14DEC).
- `phase5/ingredient_json_write_v15.py` (19DEC) becomes `ingredient_json_write.py`.
- `phase5/paths_v15.py` (14DEC), `masters_io_v15.py` (14DEC), `line_state_v15.py` (15DEC), `item_amounts_v15.py` (14DEC), `optional_line_key_v15.py` (14DEC) and `raw_clean_v15.py` (19DEC) drop `_v15` (14DEC).
  - `raw_clean.py` (19DEC) imports `raw_clean_v15.py` (19DEC); merge the two.
- `phase5/loader_v2.py` (26NOV) becomes `loader.py` (14DEC) (phase 4).
- The test files named `test_*_v15.py` lose the suffix.

Under decision 1A, the shared helpers stay as single files: `helper_lists.py` (12DEC), `masters_io.py`, `paths.py` and `optional_line_key.py` (11DEC). Under 1B, they are copied into each caller.

Test: the full test suite, the capture tests, the sample compare and the template compare. Commit: "v0.1 phase 6: file names without versions".

### 7.7 Phase 7: local-model code out

1. Create `phase4/page_reader.py` with `Page`, `_t`, `_line_text`, `_name`, `box_holding_lines`, `repeated_lines` and `BULLET`, moved from `qwen_tools.py` (09OCT) unchanged. Repoint `sites_run.py` (11OCT), `line_rows.py` (10OCT), `title_heads.py` (09OCT) and `working_set.py` (10OCT).
   - `_fn` and `TOOLS` are tool descriptions for the model. Check whether the template path calls them (`sites_run.py` (11OCT) imports `TOOLS` and `_fn`). If only `main` uses them, they go with the model run.
2. Create `phase4/templates_apply.py` with what `working_set.py` (10OCT) takes from `sites_run.py` (11OCT): `QWEN_PAGES` (renamed to what it holds, a page count), `apply_template`, `learn_order`, `norm`, `prior_templates`, `recipe_path`, `sig`, `sig_hits`, `text_of`, and the functions they call. Repoint `working_set.py` (10OCT) and the other importers of `sites_run.py` (11OCT).
3. `sites_run.main` and its prompt use (`QWEN_SYSTEM`, `render`) stay in `sites_run.py` (11OCT). That file is then loaded by no pipeline command: confirm with `tools/chain_inventory.py` (23DEC).
4. Delete, with the PO deletion go (decision 4): `phase4/sites_run.py` (11OCT), `phase4/gold_exam.py` (09OCT), `phase4/gold_set.py` (08OCT), `phase4/qwen_examples.py` (09OCT), `phase4/qwen_tools.py` (09OCT), and their tests.
5. Test: the full test suite, then the template compare on 3,000 pages (0 differences), then the sample compare.
6. Commit per step.

### 7.8 Phase 8: full check (needs the run go, decision 5)

1. `tools/full_check.py work/v0.1-full --parts 8`, without `--merge`: 0 differences against `state/phase5.db`.
2. The review-list compare (`tools/review_lists_compare.py` (22DEC)) between the start clone and the final code: 0 differences.
3. The download check compare on 3,000 pages: 0 differences.
4. The template compare on 3,000 pages: 0 differences.
5. The tests: the same counts as phase 0, with the rewritten tests listed.
6. Record `docs/results/v0.1-full-check.csv`, and commit.

PO validation: none. The results of the four compares are reported in chat.

### 7.9 Phase 9: clean up

1. Run `tools/used_files.py` (21DEC) to write `docs/port/used-files.csv` (21DEC) again.
2. Update `README.md` (21DEC):
   - remove "copied without a change in behaviour";
   - name the file of each pipeline step;
   - change the old `cd /Users/laura/GitHub-mini2025/recipe-global-database` lines in `pipeline/README.md` (14DEC) (lines 744, 780 and 819 on 23 December).
3. `tools/chain_inventory.py` (23DEC): no family with more than one reached file, 0 patches.
4. Commit.

### 7.10 Phase 10: flow map brought up to date, and the file index

1. Run `tools/line_trace.py` again on the same lines with the final code. The traced results must equal those of phase 0a: the recipe lines did not change. Only the file and function names in the map change.
2. Update the diagrams and the rule lists in `docs/flow-map/` with the new file names. The check must show 0 rows.
3. Write `tools/code_map.py` (read-only). It writes `docs/flow-map/files.csv` and `docs/flow-map/files.md`:
   - every tracked file: kind (code, data, config, test), which step of the flow map uses it, files and tables read and written;
   - every function: its file and line, what it does in plain words (from reading it), the recipe fields or line keys it sets, and its place in the flow map;
   - files that no pipeline step uses are listed separately, as candidates for #652.
4. Commit. The PO reviews the updated map. Marks are acted on as in phase 0a.

### 7.11 Phase 11: record and close

1. Record v0.1 in the place the PO named (decision 7): what ran, the results, the deviations, the v1 decision list.
2. Make a local tag `v0.1`. The PO pushes.
3. Update the backlog: #652, with the parts done and the rest; #654.
4. Report in chat.

## 8. Where the PO validates

The PO validates product content only. Compares, baselines and test counts are engineering evidence: they are reported in chat and recorded, and the PO is not asked to read them.

- **Phase 0a, the flow map:** does each operation, and the order of operations, do what the product needs? Marks become v1 backlog items.
- **Phase 4, the differing behaviours:** two steps treat the same line differently; real example lines show both results. This is the input for v1 decisions.
- **Phase 10, the updated flow map and file index.**
- **Goes:** the run goes (decisions 2, 5 and 6) and the deletion goes (decisions 3 and 4).

## 9. Risks and how they are handled

- **A merge changes a result.** The sample compare after every family catches it, and the full check at the end catches what the sample misses. On any difference: revert the commit, record the difference in the backlog, and do the family again.
- **A file loaded under a built name is missed by the inventory.** The trace of phase 1 lists every file actually opened.
- **A removed test case also checked a behaviour of the current code.** Each case is read before removal; such a case is kept without its old-version import (phase 2, step 1).
- **The sample does not cover a behaviour.** It is kept anyway (phase 4, step 2); nothing is merged because the sample shows no difference.
- **Concurrent PO edits** to the review doc or `CLAUDE.md` (23DEC). Read before each edit, use targeted edits, and commit right away.
- **Disk:** check free space with `df -h` before phases 1 and 8. The full check writes large part folders.

## 10. Paste text for the new chat

```
Start v0.1 in /Users/laura/GitHub-mini2025/recipe-pipeline. Plan: CC-PROMPT-v0.1-HANDOVER-23DEC2026.md in the repo root (read it fully first), then CLAUDE.md (draft) and docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md. Spec: /Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md section 14. Do phase 0 now (no go needed), then phase 0a, the pipeline flow map for PO review (needs the line trace run go). Open PO decisions: shared helpers A or B; run go for the phase 0a line trace; run go for the phase 1 baseline; where v0.1 results are recorded.
```
