# v0.1 handover: one standalone file per pipeline step

Written 23 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. This file is the working plan for v0.1: what to build, how to test it, where the PO validates, and how to carry it out. It is based on checks run on 23 December. Every count names the script and the result file it comes from.

## 0. How to start

1. Read, in this order:
   - this file;
   - `CLAUDE.md` in this repository. It is a draft under PO review: `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`;
   - the global rules in `~/.claude/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, section 14 (the v0.1 spec), section 13 (v1, which comes after) and section 15 (v0.2, the backlog move).
2. Check the start state (phase 0 below). Do not start any run, deletion or push without the go named in that phase.
3. Work one phase at a time. At the end of each phase:
   - commit locally;
   - record the result in section 14 of the review doc, or in the file the PO names for v0.1 records;
   - tell the PO in chat, in at most 150 words, what was done and what the next phase needs.

This chat starts with an empty memory folder, and the guard hook of the old repository does not exist here. Protected actions are held by `CLAUDE.md` and the permission prompts only.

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
  - files over 1 MB stay out of git (`.gitignore`);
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
  - amounts come from the printed line only (PO 20 December 12:32). That is #653, a v1 change, not a v0.1 change.
- Backlog items linked to v0.1:
  - #652: prune unused files;
  - #653: amounts from the printed line (v1);
  - #654: copy the raw flag answer key into v0;
  - #650, #651, #641: v1.

## 3. Goal and acceptance

Goal: each pipeline step is one file, without a version in its name. That file can be read top to bottom to see what the step does. No code of the dropped local-model approach is loaded, and no leftover version files remain.

v0.1 is accepted when all of the following hold:
1. `tools/chain_inventory.py` shows no family with more than one reached file, and `docs/results/runtime-patches.csv` has 0 rows for reached files.
2. The sample compare on 29,225 pages and the full check of all pushable recipes show 0 differences in every product column and every ingredient-line key. The counts of ready, held and pushable recipes are unchanged.
3. The template compare on 3,000 pages, the download check compare on 3,000 pages and the review-list compare show 0 differences.
4. The test suite gives the same counts as before v0.1, after the tests that compared against deleted versions are rewritten. The baseline is 1277 passed and 9 skipped (`docs/results/test-log-22DEC2026.txt`).
5. The file map exists, covers every tracked file and function (a check shows 0 rows missing), and the PO has reviewed it.
6. No file of the local-model approach is loaded: `gold_exam`, `gold_set`, `qwen_examples`, `qwen_tools`, and the model run in `sites_run.py`.

## 4. Decisions needed from the PO, and when they block

1. **Shared helper files (blocks phases 4 to 6).**
   - **A.** Code used by several steps stays in one helper file, with one version, imported plainly and never patched.
   - **B.** Every step file carries its own copy of each helper it uses.
   - The plan below is written for A. Under B, phase 6 copies each helper into its callers instead of keeping it, and the file map lists the copies.
2. **Run go for the baseline (blocks phase 1).** Three runs: one `pipeline records --dry` run on the 29,225 sample, one template extraction on 3,000 pages, and one download check on 3,000 saved pages. They write only `work/`, and the files the loader opens (see 6.2).
3. **Deletion go for the leftover version files (blocks phase 2).** The list is in 5.1.
4. **Deletion go for the local-model files (blocks the end of phase 7).** The list is in 7.7.
5. **Run go for the full check (blocks phase 8).**
6. **The form of the file map (blocks phase 10).** The proposal: one markdown file per pipeline step, in run order, plus an index, under `docs/code-map/`.
7. **Where v0.1 results are recorded.** The default is section 14 of the review doc in `recipe-global-database`. That repository is meant to be frozen, so the PO may name a file in this repository instead.

## 5. What is there today (measured 23 December)

Scripts (read-only, they parse files): `tools/chain_inventory.py` and `tools/chain_functions.py`. Results in `docs/results/`: `version-chains.csv`, `version-families.csv`, `runtime-patches.csv`, `chain-functions.csv`, `chain-takes.csv`, `chain-function-diffs.csv`.

"Reached" means reachable from the pipeline commands. The count starts from `docs/port/used-files.csv` (`tools/used_files.py`). It follows imports, and script names written in strings other than docstrings. It is a reading of the code, and the traced run in phase 1 confirms it.

### 5.1 Leftover versions that nothing loads (26 files, about 10,700 lines)

- `ingredient-cleanup/capture-v3/CC__capture_body_v3_8.py` (1,464 lines), `CC__capture_body_v3_12.py` (1,729), `CC__capture_body_v3_14a.py` (1,889), `CC__capture_body_v3_14c.py` (2,044)
- `ingredient-cleanup/capture-v3/helpers_ship.py` (45)
- `phase5/ingredient_json_write_v4.py` (501), `_v5.py` (79), `_v6.py` (56), `_v7.py` (77), `_v8.py` (39), `_v9.py` (39), `_v11.py` (47), `_v12.py` (66), `_v13.py` (307)
- `phase5/ingredient_lines_v3.py` (798)
- `phase5/item_amounts_v3.py` (55), `phase5/item_amounts_v4.py` (58)
- `phase5/line_optional_v14.py` (54)
- `phase5/line_rules_v3.py` (98)
- `phase5/line_state_v14.py` (55)
- `phase5/lines_v14.py` (432)
- `phase5/masters_io_v14.py` (227)
- `phase5/optional_line_key.py` (42)
- `phase5/paths_v14.py` (10)
- `recipe-language/lexicon.py` (137), `recipe-language/lexicon_v14.py` (158). Neither is reached. Before deleting, confirm which file the languages step of `pipeline records` uses: phase 1's trace shows it.

Tests import some of them. Those tests compare the current code with an older version, and they must be rewritten before the files go:
- `phase5/test_ingredient_json_write_v15.py` imports `ingredient_json_write_v4`, `_v7`, `_v13`, `ingredient_lines_v3`, `item_amounts_v4`, `line_rules_v3`, `lexicon_v14`, and names `CC__capture_body_v3_8` and `_v3_12`.
- `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` imports `CC__capture_body_v3_12`, `_v3_14a`, `_v3_14c`, `line_rules_v3` and `masters_io_v14`.

### 5.2 Several versions of one step in use at the same time

This is the main problem: a recipe line is read by different versions of the same code in different steps of one run. "Who loads it" comes from the imports column of `version-chains.csv`.
- `phase5/loader` (`loader.py`, `loader_v2.py`):
  - `loader_v2.py` is the load step of `pipeline records`;
  - `loader.py` is loaded by `push_supabase.py`, `push_loop.py`, `catalogue_loop.py`, `archive_push_ledger.py`, `export.py`, `cleanup_*`, `holdout_match.py`, `ingredient_lines.py`, `rule_score.py`, `food_*`, `word_*` and `pile_counts.py`.
  - 3 functions differ: `main`, `read_pages`, `context`. 10 are the same.
- `phase5/ingredient_lines` (`ingredient_lines.py`, `_v2`, `_v4`, `_v15`):
  - `_v2` is used by `loader_v2.py`;
  - `_v15` by `ingredient_json_write_v15.py` and `item_amounts_v15.py`;
  - `_v4` by `helper_lists.py`;
  - the unversioned file by `loader.py`, `rule_score.py`, `holdout_match.py`, `food_counts.py`, `s2_phrases.py` and `word_decisions.py`.
  - 14 functions differ: `_b7_reading`, `_extract_core`, `_likely_typo_phrase`, `_units`, `amount_shape`, `count_compound`, `count_ending`, `extract`, `line_amount`, `one_food_reading`, `or_alternatives`, `scan_fallback`, `scan_list`, `uncovered`. 14 are the same.
- `phase5/lines` (`lines.py`, `_v3`, `_v4`, `_v15`):
  - `_v15` is used by the `_v15` set;
  - `_v3` and `_v4` by `helper_lists.py`, `ingredient_lines_v4.py`, `rule_score_v4.py` and `word_sets_v4.py`;
  - the unversioned file by the loader set and 12 more files.
  - 6 functions differ: `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods`, `approved_foods`. 8 are the same.
- `phase5/line_rules` (`line_rules.py`, `_v2`, `_v15`): `_v2` is used by `loader_v2.py`, `_v15` by the writer. 2 functions differ (`apply`, `catalogue`), 1 is the same.
- `phase5/phrase_scan` (`phrase_scan.py`, `_v3`, `_v15`): 1 function differs (`index`), 6 are the same.
- `phase5/rule_score` (`rule_score.py`, `_v4`, `_v15`): 1 function differs (`foods_on_line`), 6 are the same.
- Families whose versions have identical functions, in `chain-function-diffs.csv`:
  - `brand_split`: `brand_split.py` for `accepted_foods.py`, `_v15` for the capture;
  - `foodname`;
  - `line_heading` (`_v3`, unversioned, `_v15`);
  - `line_optional`: the capture and the writer import both `line_optional.py` and `_v15`;
  - `quantities`;
  - `word_sets` (`_v4`, `_v15`).
  - Their module-level values (constants, file paths) can still differ; phase 3 checks them.
- `phase4/cc-headless/cc_loop` (`cc_loop.py`, `cc_loop_v2.py`): `cc_loop_v2.py` takes 10 names from `cc_loop.py` and replaces `cc_loop.candidates`. 2 functions differ (`main`, `candidates`).
- `phase5/raw_clean`: `raw_clean.py` imports `raw_clean_v15.py`, and both are reached.

### 5.3 Run-time patches in reached files (38)

From `runtime-patches.csv`:
- **`phase5/helper_lists.py` (28):**
  - `apply_amount_reader` installs `UNITS`, `LINE`, `split`, `PLUS_MID`, `UNIT_WORD` and `split_line` into `ingredient_lines_v4`, `lines_v3`, `lines_v4` and `rule_score_v4`;
  - `apply_keep_in_food` installs `KEEP_IN_FOOD`, `KEEP_IN_FOOD_PHRASES` and `qualifier_table` into `ingredient_lines_v4`;
  - `apply_word_lists` installs `WORDS` into `quantities`;
  - each has a `restore_*` function.
  - Their only callers are the leftover writer versions `_v8`, `_v9` and `_v11` (`git grep`, 23 December). So in today's runs these functions are most likely never called. That is an inference: the phase 1 trace settles it.
- **`pipeline/templates_probe.py` (4):** sets `ROOT` and `STATE` in `cc_loop` and `remeasure_loop`.
- **`pipeline/raw_flag.py` (2):** sets `BIG` and `OUT` in `is_raw_v4_score`.
- **`phase5/holdout_match.py` (2):** sets `ROOT` and `index` in `phrase_scan`.
- **`phase4/cc-headless/fix_round.py` (1):** sets `cc_loop.FIX_SINCE`.
- **`phase4/cc-headless/cc_loop_v2.py` (1):** replaces `cc_loop.candidates`.

### 5.4 Local-model code still loaded

- `phase4/working_set.py` imports `phase4/sites_run.py` and uses `QWEN_PAGES`, `apply_template`, `learn_order`, `norm`, `prior_templates`, `recipe_path`, `sig`, `sig_hits` and `text_of` from it.
- `sites_run.py` imports `QWEN_SYSTEM` from `phase4/gold_exam.py` (which loads `phase4/gold_set.py`) and `render` from `phase4/qwen_examples.py`. Both are used in `sites_run.main` (line 811), the overnight model run.
- `phase4/qwen_tools.py` holds `Page` and the line readers `_t`, `_line_text`, `_name`, `box_holding_lines` and `repeated_lines`, plus `_fn` and `TOOLS` (tool descriptions for the model). The template step uses them through `sites_run.py`, `line_rows.py`, `title_heads.py` and `working_set.py`; `title_heads.py` also loads `phase4/compare.py`.
- The "DEAD CODE" notes committed in the old repository for `qwen_tools.py`, `compare.py` and `title_heads.py` are wrong for v0: the template step uses those files.

## 6. Tools and commands

All commands run from `/Users/laura/GitHub-mini2025/recipe-pipeline` with `venv/bin/python` (Python 3.13).

### 6.1 Tests

- Full suite (the 22 December command): `venv/bin/python -m pytest -q tests pipeline phase4/cc-templates phase4/cc-headless --import-mode=importlib phase5 -p no:cacheprovider`. The baseline is 1277 passed, 9 skipped.
- The tests of `ingredient-cleanup/capture-v3/` are not in that command. Run them as their files say (`test_CC__capture_v3_15.py`, `test_leftover_pass_v15.py`, `test_build_to_classify_v15.py`, `test_optional_align_e2e_v15.py`), and record their counts in phase 0.

### 6.2 Recipe steps on the sample

- Command: `venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline --parts 8`.
  - `--dry` stops before the merge, so nothing is written to `state/phase5.db`.
  - `--keep` keeps the part folders.
- Steps per part (`pipeline/records.py`): `phase5.loader_v2`, reviewed languages, `CC__capture_v3_15.py`, `leftover_pass_v15.py`, `ingredient_json_write_v15.py`, and the raw flag `pipeline/raw_flag.py`.
- Known write outside `work/`: `phase5/lines.py` `load_phrases` opens `state/phase4.db` for writing and runs `CREATE TABLE IF NOT EXISTS phrase_memory`. The table exists, so nothing changes. That is noted, not fixed, in v0.1: making it read-only is in the v1 first step.
- How long it takes: the 21 December sample runs of 28,567 recipes took about 13 minutes each with 8 parts. That is read from the file times in the old scratch folder, so it is an estimate.

### 6.3 Compares

- **Recipes and lines:** `venv/bin/python tools/compare_records.py work/v0.1-baseline work/v0.1-check-<NAME> --by-key --out docs/results/v0.1-check-<NAME>.csv`. It exits with 1 when anything differs.
- **Both code versions in one go:** `tools/code_compare.py OTHER_ROOT URLS WORK NAME`. `OTHER_ROOT` can be a clone of this repository at the v0.1 start commit: `git clone --no-local . ../recipe-pipeline-v0.1-start && git -C ../recipe-pipeline-v0.1-start checkout <start commit>`. The data folders must be links, as `tools/v15_code_copy.py` makes them.
- **Review lists:** `tools/review_lists_compare.py WORK OTHER_ROOT NAME`. It writes into copies of the masters inside `WORK`, never into `input/masters/`.
- **Template step:** `tools/extract_sample.py docs/results/template-sample-3000-addresses.txt OUT.jsonl`, run before and after, then `tools/jsonl_compare.py NAME BEFORE.jsonl AFTER.jsonl`.
- **Download check:** `tools/gate_sample.py docs/results/gate-sample-3000-pages.txt OUT.jsonl`, before and after, then `tools/jsonl_compare.py`.
- **Full check:** `tools/full_check.py OUT_DIR --parts 8`, without `--merge`. It rebuilds every pushable recipe and compares it with `state/phase5.db`.
- **File trace:** add `TRACE_FILES=DIR PYTHONPATH=tools/trace` to a command; `tools/trace_report.py DIR` then lists the files looked for.
- **Layout:** `tools/chain_inventory.py` and `tools/chain_functions.py` (read-only).

## 7. Work plan

Each phase lists what changes, file by file and function by function, then the test, then the PO validation, then the commit. A phase starts only when the one before it is accepted.

### 7.0 Phase 0: start state (no go needed)

1. `git status -sb` and `git log --oneline -5`. Record the start commit in `docs/results/v0.1-start.csv`: commit, date, branch state.
2. Run the full test suite and the capture-v3 tests. Save the output to `docs/results/v0.1-tests-before.txt`. If the counts differ from 1277 passed and 9 skipped, report it and stop.
3. Run `tools/chain_inventory.py` and `tools/chain_functions.py` again. Confirm the counts of section 5: 44 reached files in families, 26 leftover files, 38 patches, 29 differing functions.
4. Check that `docs/results/sample-29225-addresses.txt`, `template-sample-3000-addresses.txt` and `gate-sample-3000-pages.txt` exist.
5. Commit: "v0.1 phase 0: start state".

PO validation: none. Report the counts in chat.

### 7.1 Phase 1: baseline (needs the run go, decision 2)

1. Run the recipe steps on the sample with the file trace on: `TRACE_FILES=work/v0.1-trace PYTHONPATH=tools/trace venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline --parts 8`.
2. Run `tools/trace_report.py work/v0.1-trace`, and write the list of Python files and data files actually opened to `docs/results/v0.1-trace-files.csv`. Compare it with "reached" in `version-chains.csv`:
   - a file opened but not counted as reached is added to the plan;
   - a reached file never opened is marked "not opened in the sample". It is not deleted on that ground alone, because other commands may use it.
3. Template step baseline: `tools/extract_sample.py docs/results/template-sample-3000-addresses.txt work/v0.1-baseline/template.jsonl`.
4. Download check baseline: `tools/gate_sample.py docs/results/gate-sample-3000-pages.txt work/v0.1-baseline/gate.jsonl`.
5. Record `docs/results/v0.1-baseline-run.csv`: the commit, the address files, the counts of recipes, lines, ready, held and pushable, and the time taken.
6. Commit: "v0.1 phase 1: baseline". `work/` stays out of git.

PO validation: the PO reads `v0.1-baseline-run.csv` and `v0.1-trace-files.csv`.

### 7.2 Phase 2: leftover versions out (needs the deletion go, decision 3)

1. Rewrite the tests that compare with leftover versions. A test of the form "the current code equals version N" becomes "the current code gives this stored expected value". The value comes from running the leftover version once, before it is deleted.
   - `phase5/test_ingredient_json_write_v15.py`: replace the uses of `ingredient_json_write_v4`, `_v7`, `_v13` (`W13v13`), `ingredient_lines_v3`, `item_amounts_v4`, `line_rules_v3` and `lexicon_v14`. Line 192 checks that `CC__capture_body_v3_8` is not named; that check stays, with the name in the test.
   - `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py`: replace the uses of `CC__capture_body_v3_12`, `_v3_14a`, `_v3_14c`, `line_rules_v3` and `masters_io_v14`.
   - Save the expected values in `tests/fixtures/v0.1/` as small JSON files, and commit them.
2. Run the tests: the same counts as phase 0.
3. Delete the 26 files of 5.1 with `git rm`, after confirming from the trace that none was opened. The two `lexicon` files go only if the trace shows another file serving the languages step.
4. Run the tests again; `tools/chain_inventory.py` then shows 0 leftover files.
5. Run the recipe steps on the sample into `work/v0.1-check-phase2`, then `tools/compare_records.py`: 0 differences.
6. Commit: "v0.1 phase 2: leftover versions removed (26 files)".

PO validation: the PO reads the compare result file.

### 7.3 Phase 3: families with identical versions

For each family below:
1. Compare module-level values (constants, file paths, imported modules) between the versions. The comparison is added to `tools/chain_functions.py` as a fourth result file, `chain-module-values.csv`.
2. If all are the same, keep one file under the name without a version and repoint every importer.
3. If a value differs, keep each value under its own name in the one file, and pass it from the caller.

Families:
- **`phase5/brand_split.py`:** keep the unversioned file. Repoint `CC__capture_body_v3_15.py`, which imports `brand_split_v15`. Delete `brand_split_v15.py`.
- **`phase5/foodname.py`:** repoint `ingredient_lines_v15.py` and `lines_v15.py`. Delete `foodname_v15.py`.
- **`phase5/line_heading.py`:**
  - repoint `CC__capture_body_v3_15.py` and `ingredient_lines_v15.py`, which use `_v15`;
  - repoint `ingredient_lines_v4.py`, which uses `_v3`;
  - delete `line_heading_v3.py` and `line_heading_v15.py`.
- **`phase5/line_optional.py`:** the capture and the writer import both versions. Repoint both to the one file, and delete `line_optional_v15.py`.
- **`phase5/quantities.py`:** repoint `ingredient_json_write_v15.py`, which uses `_v15`. Delete `quantities_v15.py`. Before that, the `WORDS` patch of `helper_lists.apply_word_lists` must be gone (phase 5).
- **`phase5/word_sets.py`:** there is no unversioned file today. Rename `word_sets_v15.py` to `word_sets.py`, repoint `ingredient_lines_v15.py` and `rule_score_v15.py`, and handle `word_sets_v4.py` in phase 4 together with its `_v4` users.

Test after each family: the tests, then the sample compare into `work/v0.1-check-<family>` with 0 differences. Commit per family.

PO validation: none per family. Report a summary at the end of the phase.

### 7.4 Phase 4: families whose versions differ (decision 1 applies)

The rule: today's results must not change, so every differing behaviour is kept for the caller that uses it today. Each pair goes into a "v1 decision" list for the PO: which behaviour should win.

Order, from the fewest differences, so that each step is small: `phrase_scan`, `rule_score`, `line_rules`, `lines`, `ingredient_lines`, then `loader` last, because the loader uses all of them.

For each family:
1. Read each differing function in every version. Write one row per function into `docs/results/v0.1-differing-functions.csv`:
   - family, function;
   - the versions and their callers;
   - what differs, in one plain sentence;
   - an example line where the results differ, if one is found in the baseline; otherwise "no difference seen in the sample".
2. If the sample shows no line where the versions give different results, the behaviours are not merged on that ground alone. A difference may show outside the sample. Keep both, and record the fact for the v1 decision.
3. Build the one file:
   - one copy of each identical function;
   - each differing function once per behaviour, named by what it does differently, never by a version number. For example, if `split` of `lines.py` and `lines_v15.py` differ only in the unit list they read, the one function takes the unit list as an argument, and each caller passes its own.
   - Prefer an argument over a second function wherever the difference is a value: a word list, a pattern or a file.
4. Repoint every caller, and delete the version files.
5. Test: the tests, then the sample compare (0 differences), and the template compare for families the template step loads.

Family details:
- **`phrase_scan` (`phrase_scan.py`, `_v3`, `_v15`):** `index` differs in 3 versions. Callers:
  - unversioned: `holdout_match.py`, `ingredient_lines.py`, `ingredient_lines_v2.py`, `line_rules.py`, `line_rules_v2.py`, `rule_score.py`, `word_classes.py`, `word_decisions.py`;
  - `_v3`: `ingredient_lines_v4.py`, `rule_score_v4.py`;
  - `_v15`: `ingredient_lines_v15.py`, `line_rules_v15.py`, `rule_score_v15.py`.
  - `holdout_match.py` also patches `phrase_scan.ROOT` and `phrase_scan.index` (phase 5).
- **`rule_score` (`rule_score.py`, `_v4`, `_v15`):** `foods_on_line` differs. Callers:
  - unversioned: `ingredient_lines.py`, `ingredient_lines_v2.py`, `word_classes.py`;
  - `_v4`: `helper_lists.py`, `ingredient_lines_v4.py`;
  - `_v15`: `ingredient_lines_v15.py`.
- **`line_rules` (`line_rules.py`, `_v2`, `_v15`):** `apply` and `catalogue` differ. Callers:
  - `_v2`: `loader_v2.py`;
  - `_v15`: `ingredient_json_write_v15.py`;
  - unversioned: `food_po_rulings.py`, `food_search.py`, `holdout_match.py`, `loader.py`, `rule_score.py`, `word_classes.py`, `word_decisions.py`.
- **`lines` (`lines.py`, `_v3`, `_v4`, `_v15`):** `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods` and `approved_foods` differ.
  - `lines_v4.py` is a star import of `lines_v3.py` plus 1 function, so the two are handled together.
  - Note: `load_phrases` opens `state/phase4.db` for writing. v0.1 keeps that behaviour and records it; making it read-only is v1.
- **`ingredient_lines` (`ingredient_lines.py`, `_v2`, `_v4`, `_v15`):** 14 functions differ (5.2). This is the largest family. Split it into one commit per two or three functions, each with its own sample compare.
  - `extract`, `line_amount`, `_units` and `amount_shape` decide amounts. They come first, and each gets the template compare too.
  - `ingredient_lines_v4.py` is used only through `helper_lists.py`. If phase 5 removes the `apply_*` functions and the trace shows `_v4` is never opened, `_v4` goes as a leftover file instead of being merged.
- **`loader` (`loader.py`, `loader_v2.py`):** `main`, `read_pages` and `context` differ.
  - `loader_v2.py` is the load step of `pipeline records`.
  - `loader.py` is imported by `push_supabase.py`, `push_loop.py`, `catalogue_loop.py` and others. Before the merge, list the names each importer takes from `loader.py` (`git grep -n "from phase5.loader import\|loader\."`), and record them in `docs/results/v0.1-loader-importers.csv`.
  - The one file `phase5/loader.py` keeps the load step's `main` and `read_pages`, plus whatever the push and the other importers take. `pipeline/records.py` then calls `phase5.loader`.

PO validation at the end of phase 4: the PO reads `v0.1-differing-functions.csv`. It is the list of v1 decisions (which behaviour wins), and none of them is decided in v0.1.

### 7.5 Phase 5: run-time patches out

- **`phase5/helper_lists.py`:** delete `apply_amount_reader`, `restore_amount_reader`, `apply_keep_in_food`, `restore_keep_in_food`, `apply_word_lists` and `restore_word_lists`, together with the module state they keep (`_WORD_LIST_ORIG` and the like). Their only callers were the leftover writer versions deleted in phase 2. The trace of phase 1 must show they were not called in the baseline. If it shows they were, stop and report.
- **`pipeline/templates_probe.py`:** it sets `cc_loop.ROOT`, `cc_loop.STATE`, `remeasure_loop.ROOT` and `remeasure_loop.STATE`. Give the functions it calls `root` and `state` arguments instead, and pass them.
- **`pipeline/raw_flag.py`:** it sets `is_raw_v4_score.BIG` and `is_raw_v4_score.OUT`. Pass them as arguments to the function it calls in `is-raw-cleanup-16DEC2026/is_raw_v4_score.py`. The raw flag of every sample recipe must stay identical.
- **`phase5/holdout_match.py`:** it sets `phrase_scan.ROOT` and `phrase_scan.index`. Pass the root and the index function as arguments. Check first whether `holdout_match.py` is reached by a pipeline command at all, or only by a review tool. If only by a tool, it moves out with the review scripts (#652).
- **`phase4/cc-headless/fix_round.py`:** it sets `cc_loop.FIX_SINCE`. Make it an argument.
- **`phase4/cc-headless/cc_loop_v2.py`:** it replaces `cc_loop.candidates` and differs in `main` and `candidates`. Merge it into `cc_loop.py`, with the v2 behaviour selected by an argument that `pipeline templates learn` passes (`pipeline/templates.py`, `learn_cmd`). Repoint `templates_probe.py`, and delete `cc_loop_v2.py`.

Test: the tests, then the sample compare, the template compare, and `tools/chain_inventory.py` with 0 patches in reached files. Commit per file.

### 7.6 Phase 6: names without versions, and the shared helpers

After phases 3 to 5, rename the remaining single files to names without versions. Change every import, every script path in `pipeline/records.py`, and the tests:
- `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py` becomes `capture_body.py`.
  - The writer imports it by module name (`from CC__capture_body_v3_15 import run_key, TOK, T30_KEYS, SALT_O23`, `ingredient_json_write_v15.py` line 48), and the tests do too.
- `CC__capture_v3_15.py` becomes `capture.py`.
- `leftover_pass_v15.py`, `build_to_classify_v15.py`, `write_headings_csv_v15.py` and `helpers_ship_v15.py` drop `_v15`.
- `phase5/ingredient_json_write_v15.py` becomes `ingredient_json_write.py`.
- `phase5/paths_v15.py`, `masters_io_v15.py`, `line_state_v15.py`, `item_amounts_v15.py`, `optional_line_key_v15.py` and `raw_clean_v15.py` drop `_v15`.
  - `raw_clean.py` imports `raw_clean_v15.py`; merge the two.
- `phase5/loader_v2.py` becomes `loader.py` (phase 4).
- The test files named `test_*_v15.py` lose the suffix.

Under decision 1A, the shared helpers stay as single files: `helper_lists.py`, `masters_io.py`, `paths.py` and `optional_line_key.py`. Under 1B, they are copied into each caller.

Test: the full test suite, the capture tests, the sample compare and the template compare. Commit: "v0.1 phase 6: file names without versions".

### 7.7 Phase 7: local-model code out

1. Create `phase4/page_reader.py` with `Page`, `_t`, `_line_text`, `_name`, `box_holding_lines`, `repeated_lines` and `BULLET`, moved from `qwen_tools.py` unchanged. Repoint `sites_run.py`, `line_rows.py`, `title_heads.py` and `working_set.py`.
   - `_fn` and `TOOLS` are tool descriptions for the model. Check whether the template path calls them (`sites_run.py` imports `TOOLS` and `_fn`). If only `main` uses them, they go with the model run.
2. Create `phase4/templates_apply.py` with what `working_set.py` takes from `sites_run.py`: `QWEN_PAGES` (renamed to what it holds, a page count), `apply_template`, `learn_order`, `norm`, `prior_templates`, `recipe_path`, `sig`, `sig_hits`, `text_of`, and the functions they call. Repoint `working_set.py` and the other importers of `sites_run.py`.
3. `sites_run.main` and its prompt use (`QWEN_SYSTEM`, `render`) stay in `sites_run.py`. That file is then loaded by no pipeline command: confirm with `tools/chain_inventory.py`.
4. Delete, with the PO deletion go (decision 4): `phase4/sites_run.py`, `phase4/gold_exam.py`, `phase4/gold_set.py`, `phase4/qwen_examples.py`, `phase4/qwen_tools.py`, and their tests.
5. Test: the full test suite, then the template compare on 3,000 pages (0 differences), then the sample compare.
6. Commit per step.

### 7.8 Phase 8: full check (needs the run go, decision 5)

1. `tools/full_check.py work/v0.1-full --parts 8`, without `--merge`: 0 differences against `state/phase5.db`.
2. The review-list compare (`tools/review_lists_compare.py`) between the start clone and the final code: 0 differences.
3. The download check compare on 3,000 pages: 0 differences.
4. The template compare on 3,000 pages: 0 differences.
5. The tests: the same counts as phase 0, with the rewritten tests listed.
6. Record `docs/results/v0.1-full-check.csv`, and commit.

PO validation: the PO reads the four compare files.

### 7.9 Phase 9: clean up

1. Run `tools/used_files.py` to write `docs/port/used-files.csv` again.
2. Update `README.md`:
   - remove "copied without a change in behaviour";
   - name the file of each pipeline step;
   - change the old `cd /Users/laura/GitHub-mini2025/recipe-global-database` lines in `pipeline/README.md` (lines 744, 780 and 819 on 23 December).
3. `tools/chain_inventory.py`: no family with more than one reached file, 0 patches.
4. Commit.

### 7.10 Phase 10: file map for PO review (decision 6)

1. Write `tools/code_map.py`. It is read-only, and writes `docs/code-map/code-map.csv` with:
   - every tracked file: kind (code, data, config, test), which pipeline command and step reach it, imports in both directions, files and tables read and written;
   - every function: file, line, callers, the names it reads from other modules.
2. Write the markdown map, one file per step in run order, plus `docs/code-map/INDEX.md`. Each function gets:
   - what it does in plain words, written by reading it and citing file and line;
   - which recipe fields or line keys it sets;
   - any PO ruling it carries, with its date, as the code's comments and docstrings name it.
3. Write a check (part of `tools/code_map.py`) that lists any function or file in the code missing from the map, or in the map but gone from the code: 0 rows.
4. Commit. The PO reviews the map. Marks are acted on as in any PO review: none is dropped, and open ones are listed.

### 7.11 Phase 11: record and close

1. Record v0.1 in the place the PO named (decision 7): what ran, the results, the deviations, the v1 decision list.
2. Make a local tag `v0.1`. The PO pushes.
3. Update the backlog: #652, with the parts done and the rest; #654.
4. Report in chat.

## 8. Where the PO validates

- After phase 1: the baseline record and the trace list.
- After phase 2: the deletion list was approved by the go, and the compare result.
- After phase 4: the list of differing functions, which is the input for v1 decisions.
- After phase 7: the deletion go for the local-model files, and the template compare.
- After phase 8: the four full compares.
- After phase 10: the file map.

## 9. Risks and how they are handled

- **A merge changes a result.** The sample compare after every family catches it, and the full check at the end catches what the sample misses. On any difference: revert the commit, record the difference in the backlog, and do the family again.
- **A file loaded under a built name is missed by the inventory.** The trace of phase 1 lists every file actually opened.
- **Tests that compared with old versions lose coverage.** The expected values are saved from the old versions before deletion (phase 2, step 1).
- **The sample does not cover a behaviour.** It is kept anyway (phase 4, step 2); nothing is merged because the sample shows no difference.
- **Concurrent PO edits** to the review doc or `CLAUDE.md`. Read before each edit, use targeted edits, and commit right away.
- **Disk:** check free space with `df -h` before phases 1 and 8. The full check writes large part folders.

## 10. Paste text for the new chat

```
Start v0.1 in /Users/laura/GitHub-mini2025/recipe-pipeline. Plan: CC-PROMPT-v0.1-HANDOVER-23DEC2026.md in the repo root (read it fully first), then CLAUDE.md (draft) and docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md. Spec: /Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md section 14. Do phase 0 now (no go needed). Open PO decisions: shared helpers A or B; run go for the phase 1 baseline; where v0.1 results are recorded.
```
