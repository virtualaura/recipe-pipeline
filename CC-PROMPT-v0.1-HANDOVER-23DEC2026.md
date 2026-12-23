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

## 11. Cursor review (23 December 2026)

This review was asked for before any v0.1 build. Every statement below names the check that produced it. A point that was not run is named as not run. An inference is labelled as one.

The question put to the review: whether this plan is the correct approach to a true standalone, streamlined pipeline, as a behaviour-preserving refactoring of legacy code, checked against a golden master, with business rules extracted for PO review, and with dead-code removal, consolidation, golden-master testing and business-rule extraction.

### 11.1 Verdict

The class of work is the right one for keeping today's recipe results: freeze behaviour, remove unused copies, keep every differing behaviour that a current caller still uses, and compare against a saved baseline. That is not yet a plan that can be carried out as written, and it is not yet a plan that produces a true standalone, streamlined pipeline.

Three facts block the build.

- The golden-master commands in this file do not match the tools on disk. `tools/compare_records.py` (21DEC) has no `--by-key` option (`venv/bin/python tools/compare_records.py --help`, 23 December). The planned compare command would exit on argparse.
- The file trace named for phase 1 does not list files opened. `tools/trace/sitecustomize.py` (21DEC) records a path only when it is missing or outside this repository. `tools/trace_report.py` (21DEC) prints missing or outside paths. Capture, leftover pass and the line writer are started with `python -I` in `pipeline/records.py` (21DEC), and `-I` ignores `PYTHONPATH`, so `tools/trace/sitecustomize.py` (21DEC) is not loaded in those three steps.
- The inventory that this plan treats as "what is loaded" counts a function name as a module when the two strings match. `tools/chain_inventory.py` (23DEC) adds `a.name` when that name is a tracked module stem. `from phase5.line_optional_v15 import line_optional` therefore marks `phase5/line_optional.py` (11DEC) as reached. `docs/results/chain-takes.csv` (23DEC) shows the capture and the writer take the function `line_optional` from `phase5/line_optional_v15.py` (14DEC). The unversioned file's own docstring says it is not wired into capture, leftover pass or writer. This plan then treats that false reach as a family that must be merged.

Until those three are corrected, a later "0 differences" or "0 leftover files" result would not prove what this plan says it proves.

### 11.2 What the plan gets right

- v0.1 is specified as a layout change with no result change. That matches `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md` section 14, and it matches the rule that a known defect is not fixed in v0.1.
- Keeping each differing behaviour for the caller that uses it today is required if results must stay the same. Choosing one version for every caller would be a v1 decision. Phase 4 states that.
- A sample compare after each family, then a full check, is the right shape of golden-master testing, once the compare tools and the baseline are real.
- A flow map built from code and from a traced run, for PO review of operations and order, is the right place to extract business rules. The spec's later annotation of every file and function is a separate, larger product.
- Leftover version files that nothing loads can be removed after a deletion go, if "nothing loads" is shown by a real open-file trace and by reading the tests.
- Shared helpers as one imported file (decision 1A) keeps one copy of masters reading and folder paths. Copying every helper into every step (1B) would duplicate code. The spec asked what is best practice. This plan leaves that as an open PO choice and does not answer it.

### 11.3 Start state checked on 23 December

- `git status -sb`: `main` is ahead of `origin/main` by 7 commits. `CLAUDE.md` (23DEC) has an uncommitted wording change. HEAD is `8cf2299`. This file's start-state step asks for `git status` and `git log`; it does not say that the tree is already dirty.
- The history bundle `/Users/laura/GitHub-mini2025/recipe-pipeline-before-history-clean-23DEC2026.bundle` exists.
- `.claude` does not exist in this repository. The memory folder `/Users/laura/.claude/projects/-Users-laura-GitHub-mini2025-recipe-pipeline/memory` does not exist. This file says the memory folder is empty. Missing and empty are not the same check.
- `venv/bin/python` is Python 3.13.7. `/usr/bin/python3` is Python 3.9.6. `pipeline/templates.py` (13DEC) starts learn with `/usr/bin/python3`. This file says all commands run with `venv/bin/python` (Python 3.13). That is false for template learn and for `pipeline/templates_probe.py` (08DEC), whose own docstring says it is run with `/usr/bin/python3`.
- Address files: `docs/results/sample-29225-addresses.txt` (22DEC) has 29,225 non-empty lines; the template and gate sample files have 3,000 each (`wc`-style line count, 23 December).
- `docs/results/v15-code-vs-v0-29225-counts.csv` (22DEC): 29,225 addresses asked, 28,311 recipes made on both sides. This file's acceptance speaks of a sample compare on 29,225 pages. The earlier compare counted recipes, not pages.
- Inventory CSVs, recounted from the files on disk: 384 tracked Python rows in `docs/results/version-chains.csv` (23DEC); 23 families with more than one file; 44 reached files in those families, 12,728 lines; 38 patches in reached files; `docs/results/chain-function-diffs.csv` (23DEC) has 29 names that differ and 60 that are the same. Those headline counts match this file and the spec.
- Leftover files in families with reached = no: 26 files, 10,506 lines in `docs/results/version-chains.csv` (23DEC). This file says "about 10,700 lines". The 26 paths match the list in 5.1.
- Line counts in 5.1 match `docs/results/version-chains.csv` (23DEC). `tools/chain_inventory.py` (23DEC) writes `src.count("\n") + 1`. A newline-count of the same files is 1 lower for each leftover file checked. The plan cites the inventory figures without saying so.
- `docs/results/runtime-patches.csv` (23DEC): 28 reached patches in `phase5/helper_lists.py` (12DEC), 4 in `pipeline/templates_probe.py` (08DEC), 2 in `pipeline/raw_flag.py` (21DEC), 2 in `phase5/holdout_match.py` (20OCT), 1 in `phase4/cc-headless/fix_round.py` (21OCT), 1 in `phase4/cc-headless/cc_loop_v2.py` (07DEC). That matches 5.3.
- `git grep` of `apply_amount_reader`, `apply_keep_in_food` and `apply_word_lists`: the only callers in pipeline files are `phase5/ingredient_json_write_v8.py` (14DEC), `_v9.py` (14DEC) and `_v11.py` (14DEC). No test file calls them. The inference that today's runs never call them is still an inference until a real call trace exists. `phase5/test_ingredient_json_write_v15.py` (21DEC) `test_v14_amount_path_imports_no_old_amount_module` asserts that the writer amount path does not load `lines_v3` (06DEC), `ingredient_lines_v4` (14DEC) and the other v3/v4 modules. That test is evidence for the writer amount path only, not for a full `pipeline records` run.
- `phase5/helper_lists.py` (12DEC) imports the v4 modules inside `apply_amount_reader` and `restore_amount_reader`, not at module top. `compile_line` imports `phase5.lines_v3`. `git grep` finds `compile_line(` only in `helper_lists.py` (12DEC) itself, inside `apply_amount_reader`. So the v4 chain is loaded when those apply functions run, not merely because `helper_lists` (12DEC) is imported. Whether a records run calls them is not shown by a trace in this review, because the existing trace tool cannot show it.
- `phase5/lines.py` (25NOV) `load_phrases` opens `state/phase4.db` for writing and runs `CREATE TABLE IF NOT EXISTS phrase_memory`. A read-only query of `state/phase4.db` found table `phrase_memory`. The docstring of `phase5/lines.py` (25NOV) says it never writes `phrase_memory`. The code writes. This file notes the write. Decision 2 says the baseline runs write only `work/` and the files the loader opens. That omits `input/masters/helper-files/NON-LATIN.csv`, which `CC__capture_body_v3_15.py` (15DEC) rewrites on every capture run (lines 2111 to 2116). `CLAUDE.md` (23DEC) already names that write.
- `pipeline/records.py` (21DEC) steps per part are load (`phase5.loader_v2`), reviewed languages, capture, leftover pass, line writer, raw flag. "Reviewed languages" is `reviewed_languages`, which copies a non-English label from live `state/phase5.db`. Language of a new recipe is `phase5.recipe_language.label_for`, called from the loader. `recipe-language/lexicon.py` (26NOV) is imported by `recipe-language/recipe_language_id.py` (22NOV). `docs/results/version-chains.csv` (23DEC) marks both lexicon files and `recipe_language_id.py` (22NOV) as not reached. This file's caution before deleting the lexicon files is right. Its phrase "the languages step of `pipeline records`" does not name which of those two language operations it means.
- Capture tests, run on 23 December as `venv/bin/python -I` on each of the four files: each printed `fails 0`. Those scripts do not print a pytest passed count.
- Full pytest command named in 6.1, rerun on 23 December outside the sandbox: 1 failed, 1,276 passed, 9 skipped. The failure is `tests/test_fetch.py::test_live_t2_render_and_screenshot`: Playwright looked for Chromium under `PLAYWRIGHT_BROWSERS_PATH`, which in this session was a Cursor sandbox cache path, and the executable was missing. `docs/results/test-log-22DEC2026.txt` (22DEC) records 1,277 passed and 9 skipped. Phase 0 says: if the counts differ from 1,277 and 9, report it and stop. On today's rerun they differ. The 1,277 figure is not a current measured baseline until that test is rerun in the environment the PO uses.
- Backlog cache `/Users/laura/GitHub-mini2025/recipe-global-database/backlog-issues/BACKLOG.csv`: #641, #650, #651, #652, #653 and #654 exist and are in Backlog. Titles match the subjects named in this file.
- Spec 12.3 records that v0 gave the same sample results as v15 on 29,225 addresses. That is a v15-versus-v0 check, not a v0.1 baseline. No v0.1 baseline folder exists yet.

### 11.4 Claims in this file that the checks do not support

- "Who loads it" in 5.2 is taken from `docs/results/version-chains.csv` (23DEC). For the `line_optional` family, that file is wrong, as 11.1 says. `docs/results/chain-takes.csv` (23DEC) is the better source for names taken, and this plan does not use it for that claim.
- 5.1: `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC) "imports" `CC__capture_body_v3_14a` (13DEC) and `masters_io_v14` (12DEC). Those two names appear in the file's docstring. The load calls in that file are `CC__capture_body_v3_15.py` (15DEC), `CC__capture_body_v3_12.py` (11DEC) and `CC__capture_body_v3_14c.py` (13DEC). `line_rules_v3` (14DEC) is imported.
- 5.2: the capture and the writer import both `line_optional.py` (11DEC) and `line_optional_v15.py` (14DEC). Both import the function `line_optional` from `line_optional_v15.py` (14DEC). The unversioned module is imported by `phase5/test_ingredient_json_write_v15.py` (21DEC) and by leftover writer `phase5/ingredient_json_write_v13.py` (11DEC).
- 5.2 loader users: `cleanup_*`, `food_*` and `word_*` are wildcards. A grep of `from phase5.loader import` and `from phase5 import loader` finds `cleanup_dry_run.py` (11NOV), `cleanup_transform.py` (11NOV), `food_po_rulings.py` (25NOV), `food_search.py` (25NOV), `word_classes.py` (21OCT) and `word_decisions.py` (20OCT). `cleanup_write.py` (11NOV) and `food_counts.py` (20OCT) are not in that grep. The wildcard overstates the set.
- 5.4: the template step uses `qwen_tools` (09OCT) through `sites_run.py` (11OCT), `line_rows.py` (10OCT), `title_heads.py` (09OCT) and `working_set.py` (10OCT). Those import statements exist. `tools/extract_sample.py` (21DEC) calls `domain_run.work`. `domain_run.py` (03NOV) uses the modules `apply` and `checks`. `checks.py` (08NOV) imports names from `phase4.extract_all`. `extract_all.py` (25NOV) imports `phase4.working_set`. `working_set.py` (10OCT) imports `qwen_tools` (09OCT) and `title_heads` (09OCT) inside functions, not at module top. `phase4/cc-templates/*.py` has no match for `qwen_tools` (09OCT), `title_heads` (09OCT), `sites_run` (11OCT) or `line_rows` (10OCT). No traced template run is cited. The claim that the current template extract path loads those files is not shown.
- 5.4: `sites_run.py` (11OCT) line 811 uses `QWEN_SYSTEM` and `render`. Read of that line: true.
- 5.4: the "DEAD CODE" notes in the old repository are wrong for v0 because the template step uses those files. The notes exist in `/Users/laura/GitHub-mini2025/recipe-global-database/phase4/qwen_tools.py`, `compare.py` (07OCT) and `title_heads.py` (09OCT). Whether the current template path uses them is the unshown point above. `phase4/compare.py` (07OCT) in v0 is imported by `title_heads.py` (09OCT). `qwen_tools.py` (09OCT) imports `title_heads` (09OCT) inside `Page.run` for the `headings` tool.
- 6.2: `--dry` stops before the merge, so nothing is written to `state/phase5.db`. True for the merge. The same run still writes part folders, and capture still rewrites `NON-LATIN.csv`.
- 6.2: the 21 December sample runs of 28,567 recipes took about 13 minutes. Spec 12.3 withdrew 28,567 and replaced it with 28,311 recipes for the 29,225-address sample. The 13-minute figure is labelled as an estimate from old scratch-folder times. Those folder times were not re-read in this review.
- 6.3: `TRACE_FILES` lists the files looked for. The code lists missing or outside paths only.
- 6.3: `tools/compare_records.py ... --by-key`. The option is in the tool's docstring and not in argparse.
- 6.3: `tools/code_compare.py` (22DEC) runs both code versions. Its docstring and code skip the raw-flag step. A v0.1 compare that used only this tool would not compare the raw flag.
- 6.3: `tools/review_lists_compare.py WORK OTHER_ROOT NAME` writes into copies of the masters. True. It also requires `WORK/other` and `WORK/here` from a `tools/code_compare.py` (22DEC) run. Phase 8 names the review-list compare and does not name that prior run.
- 6.3: a start clone is made with `git clone --no-local` and checkout. `tools/v15_code_copy.py` (22DEC) makes `state`, `mirror`, `input`, `venv`, `reports` and `tools` links. The clone command in this file does not. Without those links the clone does not read this repository's databases and pages.
- Decision 2: the three baseline runs write only `work/` and the files the loader opens. False for capture's `NON-LATIN.csv` write, and incomplete for `load_phrases`.
- Decision 6 and phase 0a: the line trace writes only `docs/flow-map/`. Not shown. An in-memory run of capture can still rewrite `NON-LATIN.csv` unless the new tool redirects that write. `pipeline/records.py` (21DEC) runs the steps as separate programs, so `sys.setprofile` in one process does not see the capture, leftover or writer process.
- Phase 0a step 1 lists the per-line steps as load, languages, capture, leftover, writer, raw flag. It does not say whether "languages" is `label_for` inside the loader or `reviewed_languages` in `records.py` (21DEC).
- Phase 2: delete the 26 files after confirming from the trace that none was opened. The named trace cannot confirm that.
- Phase 3: `phase5/line_optional.py` (11DEC): the capture and the writer import both versions. False, as above. Phase 3 would merge a file that current capture and writer do not import.
- Phase 3 `quantities` (25NOV): the `WORDS` patch must be gone before the merge, and that removal is placed in phase 5. Phase 3 comes first. The order in this file contradicts itself.
- Phase 6: under decision 1A the shared helpers stay as `helper_lists.py` (12DEC), `masters_io.py`, `paths.py` and `optional_line_key.py` (11DEC). There is no `phase5/masters_io.py` or `phase5/paths.py` today. `phase5/optional_line_key.py` (11DEC) is the leftover unversioned file, reached = no. The reached files are the `_v15` (14DEC) copies.
- Phase 6 rename list does not include `fetch/overnight_capture_v2.py` (05DEC) or the `is-raw-cleanup-16DEC2026/is_raw_v*.py` files, which `docs/results/version-chains.csv` (23DEC) marks reached and whose names still carry versions. After phase 6 as written, those names remain.
- Phase 7: `_fn` and `TOOLS` go with the model run if only `main` uses them. `phase4/title_heads.py` (09OCT) imports `_fn` and builds `TOOL`. `phase4/sites_run.py` (11OCT) imports `TOOLS` and `_fn`. Whether the template path calls them is not shown.
- Phase 8: the tests have the same counts as phase 0, with rewritten tests listed. Acceptance 4 says the count is phase 0 minus removed cases. Those two sentences are not the same rule.
- Phase 8 full check compares rebuilt recipes with `state/phase5.db`. That is a compare with stored rows, not with a v0 rebuild baseline. Whether a fresh run of today's code still matches stored rows was not run in this review: that run needs a PO go.
- Acceptance 2: ready, held and pushable counts stay unchanged. No command in this plan writes those counts. `tools/compare_records.py` (21DEC) compares product columns and line keys. It does not print ready, held or pushable. `tools/full_check.py` (21DEC) does not either.
- Acceptance 4: baseline 1,277 passed and 9 skipped. Not reproduced on 23 December, as 11.3 says.
- Goal in section 3: each pipeline step is one file, readable top to bottom. Capture is planned as `capture.py` plus `capture_body.py`. The raw flag stays a set of `is_raw_*` files. Template apply stays `domain_run.py` (03NOV), `apply.py` (08NOV), `checks.py` (08NOV) and the loop files. "One file per step" is not what the later phases build for those steps.
- Section 6: all commands use Python 3.13. False for the template loops, as 11.3 says.

### 11.5 Spec section 14 items this plan does not carry

The spec is `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md` section 14. This file is named there as the detailed plan. Where the two differ, the spec is the PO text until the PO changes it.

- Spec 14.2 item 1 records a PO question: can the inherited directories be removed, and can this be a truly clean, well organized pipeline? This plan does not answer that question and does not plan a folder layout. Directories such as `ingredient-cleanup/capture-v3/`, `is-raw-cleanup-16DEC2026/` and `is-raw-cleanup-24NOV2026/` stay.
- Spec 14.2 item 4: the one file of a step is annotated for human review. The goal in this file's section 3 asks for a file that can be read top to bottom. Annotation of every function is only partly in phase 10.
- Spec 14.2 item 6: old versions and unreached files are removed from v0.1. This plan removes the 26 leftover family files and, later, the named local-model files. A count of `docs/results/version-chains.csv` (23DEC) on 23 December found 103 tracked Python files that are not reached and are not tests. Many of those are tools. Others are not: `recipe-language/recipe_language_id.py` (22NOV), `phase4/cc-templates/backfill.py` (13OCT), `phase5/u0096_checks.py` (19DEC), `ingredient-cleanup/CC-shared-cleanup-v14/headings_caught_v14a.py` (13DEC), and others. This plan leaves unreached files to #652.
- Spec 14.3 step 1: run every pipeline command on the 29,225-page sample, with the file trace on. This plan runs `pipeline records --dry`, one template extract and one download check. It does not run refresh, download, register, template apply, the push list, or push.
- Spec 14.3 step 2: merge one family at a time in run order, starting with the loader. This plan deletes leftovers first, then identical families, then differing families from the fewest differences, with the loader last. Loader last is argued in this file. It is not the spec order.
- Spec 14.3 step 5: the full check includes the push list (`tools/compare_push.py` (21DEC)) and the raw flag (`tools/raw_flag_compare.py` (21DEC)). This plan omits both. `tools/compare_push.py` (21DEC) compares a Postgres database in `SUPABASE_DB_URL` with a recipe database. It is not a local push-list compare. `tools/raw_flag_compare.py` (21DEC) compares v0 `state/phase5.db` with an old `phase5.db` path given on the command line. Neither tool, as written, is a v0.1-versus-v0 golden master. The spec named them. This plan dropped them and did not name a replacement that counts ready, held and pushable recipes.
- Spec 14.3 step 7: a map of every tracked file and every function, with callers, reads and writes, data-file maintainers, and PO rulings with dates, proposed under `docs/code-map/`. This plan's phase 10 writes `docs/flow-map/files.csv` and `files.md`. The listed fields omit callers, imports and importers, and the data-file maintainer. The flow map in phase 0a covers operations on a line. It is not the every-file map the PO asked for.
- Spec 14.4: the map covers every tracked file and every function. This file's acceptance 5 covers functions run by the pipeline and map entries that point to missing code. Those are different checks.
- Spec 14.4: the test suite gives the same result as before v0.1. This plan allows the count to fall by the removed old-version cases. That may be necessary. It is a change from the spec sentence.
- Spec 14.4: every tracked Python file is reached by a pipeline command, or is a test, or is a review script outside the pipeline folders. This file's acceptance list does not include that sentence.
- Spec 14.2 open choice: may steps share helper files, and what is best practice? This plan records A and B and writes the later phases for A. It does not answer best practice.

### 11.6 Dead-code removal, as planned

- The 26 leftover family files are a real unused-copy set according to `docs/results/version-chains.csv` (23DEC), with the lexicon caution already in this file. Tests still load some of them. Phase 2 reads those tests before deletion. That part is sound, once "opened" can be measured.
- `phase5/line_optional.py` (11DEC) is treated as reached. The source check in 11.4 says current capture and writer do not import that module. If a real trace agrees, that file belongs with the leftovers, and the writer test that imports it must be pointed at the kept module.
- Local-model files: `sites_run.py` (11OCT) imports `gold_exam` (09OCT) and `qwen_examples` (09OCT). `gold_exam.py` (09OCT) imports `gold_set.py` (08OCT). Those four can be unused by the CSS template path. That is not shown by a run. `qwen_tools.py` (09OCT), `title_heads.py` (09OCT), `line_rows.py` (10OCT) and `compare.py` (07OCT) need a runtime check before deletion. Phase 7 moves page-reader functions out of `qwen_tools.py` (09OCT) before deleting it. That is the right order if those functions are used.
- Unreached files outside the 26, and unused data files named in #652, stay. Dead-code removal in this plan is partial against spec 14.2 item 6 and spec 14.4.
- Versioned names that are the only file of their step (`CC__capture_v3_15.py` (14DEC), `is_raw_v4_score.py` (18DEC), `overnight_capture_v2.py` (05DEC)) are not dead code. Some are renamed in phase 6. The raw-flag files and `overnight_capture_v2.py` (05DEC) are not.

### 11.7 Consolidation, as planned

- Identical families can become one file if module-level values match. Phase 3 adds that check. `tools/chain_functions.py` (23DEC) today compares function syntax trees only. Constants and paths are not in `docs/results/chain-function-diffs.csv` (23DEC). Phase 3 is right to add `chain-module-values.csv` before any identical-family merge.
- Differing families cannot be collapsed to one behaviour without a result change. Phase 4 keeps both behaviours. That is consolidation of files, not of product rules. The PO list of differing behaviours is the v1 input. That matches a behaviour-preserving refactor.
- After phase 4, one file can still hold two readings of `split` or `extract`. A reader going top to bottom sees both. The goal "read top to bottom to see what the step does" is only partly met while both behaviours remain.
- Run-time patches: removing `apply_*` is safe only if a call trace shows they are unused. Replacing `score.BIG` and `score.OUT` in `pipeline/raw_flag.py` (21DEC) with arguments is a real patch removal. `cc_loop_v2.py` (07DEC) replacing `cc_loop.candidates` is a real patch. Merging that into `cc_loop.py` (03NOV) is consolidation. Template learn still starts `cc_loop_v2.py` (07DEC) by path from `pipeline/templates.py` (13DEC). Phase 5 says `learn_cmd` will pass an argument. That path and the `/usr/bin/python3` start must both be changed, or the old file name remains in the command.
- Shared helpers: `helper_lists.py` (12DEC) is used by capture, leftover, writer and others. It is not a pipeline step. Keeping it as one helper is compatible with one file per step only if "step" and "helper" are defined. This plan does not define that list beyond four names, two of which do not exist as unversioned files today.
- Capture remains an entry file plus a body file. Records still starts capture, leftover and writer as separate programs. Consolidation of versions is not the same as one program per step.

### 11.8 Golden-master testing, as planned

- A golden master for this work is today's v0 behaviour on a frozen address list, saved before any edit, then compared after each edit. Phase 1 is that baseline. It has not been run.
- The sample compare must use a tool that accepts the command line. Today's `tools/compare_records.py` (21DEC) does not accept `--by-key`. The tool already compares every product column except a skip set, and every ingredient-line key. The flag is unnecessary if the command is written without it. As written, the command fails.
- `tools/code_compare.py` (22DEC) skips the raw flag. Acceptance requires the raw flag to stay identical. The records command in 6.2 does run the raw flag. Phase compares must use that path, or `code_compare.py` (22DEC) must be changed. This plan does not say which.
- The full check compares with stored `state/phase5.db`. If stored rows already differ from a fresh v0 rebuild, phase 8 fails even when v0.1 matches v0. A v0 full rebuild baseline was not made. Spec 12.3's stored-versus-rebuild figures are from earlier runs, not from a 23 December full check. That full check was not run here.
- Review lists, template extract and download check are separate goldens. Template compare on 3,000 pages is in the plan. Spec 12.3 records that 7 of 3,000 template addresses differed between v15 and v0 under Python 3.9, and 10 under 3.13. A v0.1 template golden must be v0 against v0.1 under one interpreter. This file says commands use 3.13. Template learn and apply in production use `/usr/bin/python3` 3.9.6. The extract sample tool uses the interpreter that starts it. The plan does not say which interpreter the 3,000-page template baseline uses.
- The baseline lives under `work/`, which `.gitignore` (23DEC) excludes. If `work/` is removed, the golden master is gone. This file says `work/` stays out of git. It does not say where a durable copy of the baseline is kept.
- Phase 0 stops if tests are not 1,277 and 9. Today's count is not that. The golden master for tests is not established.
- Sample coverage: 29,225 addresses is a large sample, not all recipes. Phase 4 correctly refuses to merge behaviours merely because the sample shows no difference. The full check is the wider net, and it is a stored-row compare, as above.
- Ready, held and pushable counts are acceptance figures with no measuring command in this plan.

### 11.9 Business-rule extraction, as planned

- Phase 0a asks for every operation, its order, and the business rule it carries, from code and from a traced run. That is the right extraction for PO review.
- The rule text is taken from comments and docstrings that name a PO ruling, or else "no ruling named in the code". Product rulings listed in `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC) part B are not the source. A rule that the code carries without a "PO" comment will be listed as unnamed. That is honest about the code. It is not a complete rulings extract.
- About 30 lines are to be chosen with no script named. Project rules say every count quoted to the PO comes from a saved script that writes a CSV. Line choice is not a count, but the traced examples the PO will read have no saved selection script.
- The phase 0a check requires every traced function to appear in a step file. Helper functions in `helper_lists.py` (12DEC) and masters files will appear in a line trace if those functions run. The step-file list in phase 0a has no helper file. The check as written can fail even when the map is otherwise right. That is an inference about the check; the check has not been built.
- Phase 0a marks that the PO makes become v1 backlog items and are not fixed in v0.1. That matches "no result change". It also means the flow map can show an order the PO marks as wrong, and v0.1 still ships that order. The PO needs that stated as the acceptance meaning of the map: review, not correction.
- Phase 4's differing-behaviour list is a second extraction: two current behaviours for one operation. That is the right PO input for v1. It is not a decision in v0.1.
- Spec 14.3 step 7 asks for annotation of every file and function after the merge. Phase 10 is a shorter index. Business-rule extraction for the whole repository, as the PO asked on 23 December, is not fully planned.

### 11.10 Whether this yields a true standalone, streamlined pipeline

A standalone pipeline, in the sense of this repository doing the work without the old tree, is not the v0.1 target in this file. Backlog work still runs from `recipe-global-database` until v0.2. Rulings still live in the review doc in that repository. This file still tells the new chat to read the spec there.

A streamlined pipeline, in the sense of one current file per step, no version chains, no run-time patches, no unused copies, and a readable layout, is only partly planned.

- Version chains of the recipe path are the main clean-up. That part is the core of the plan.
- Inherited directories stay. The PO asked about them in the spec. Unanswered.
- Unreached files stay, except the leftover family files and the named local-model files.
- Raw-flag code stays a dated folder of versioned files.
- Template learn still uses `cc_loop_v2.py` (07DEC) until phase 5, and production still uses `/usr/bin/python3`.
- After a successful v0.1 as written, a reader would still meet versioned raw-flag files, two capture files, helper files, and a large `tools/` and `phase4/` remainder.

The approach of behaviour-preserving refactoring is the correct approach for not changing recipes. It is not, by itself, the approach that finishes a standalone streamlined pipeline. The missing PO answers are the folder layout, helper sharing, and where rulings live. The missing engineering pieces are a true open-file trace, a working compare command, a measured test baseline, a durable golden master, and the spec acceptance lines this file dropped.

### 11.11 What must be corrected in this plan before build

- Replace the phase 1 trace with a tool that records Python files and data files actually opened, including steps started with `-I`.
- Write compare commands that the tools accept. Name how the raw flag, review lists, template extract, download check, and ready / held / pushable counts are measured.
- Correct the inventory false reach of `phase5/line_optional.py` (11DEC), and re-read every "reached" claim that rests on `tools/chain_inventory.py` (23DEC) alone.
- Re-measure the test baseline in the environment phase 0 will use. Do not treat 1,277 as current until that rerun matches.
- Record every write of the baseline runs, including `NON-LATIN.csv` and `phrase_memory`.
- Align acceptance with spec 14.4, or record a PO change of the spec. The inherited-directory question and the helper best-practice question need PO answers before phases that rename folders or copy helpers.
- Put the quantities merge after the `WORDS` patch removal, or remove that patch first.
- Define the durable place of the golden-master outputs.
- Build the phase 0a tracer so that it follows the same program boundaries as `pipeline/records.py` (21DEC), and so that it cannot write `input/masters/` unless that write is named in the go.

No v0.1 code change, deletion, or corpus run was made for this review.
