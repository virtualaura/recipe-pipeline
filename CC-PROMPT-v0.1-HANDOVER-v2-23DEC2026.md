# v0.1 handover, v2: one standalone file per pipeline step

Written 23 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. This file is the working plan for v0.1: what to build, how to test it, where the PO validates, and how to carry it out. This v2 file replaces the first handover, `CC-PROMPT-v0.1-HANDOVER-23DEC2026.md` (23DEC). Point 11 of that first file is the first Cursor review. Point 13 of this file is the Cursor review of v2. Point 14 is the Cursor re-review after this finalization. Point 15 is the Cursor architecture and claim review of 25 December. Point 16 records the PO reading of 25 December: one current file per step, and no load of an older version of that step. Point 17 records the PO decisions of 25 December from the walkthrough of the open choices. Section 12 lists where each review point went.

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

Start state known on 25 December (finalization chat, `git status -sb`, `test -d` and `ls`):
- `git status -sb`: `main...origin/main [ahead 9]`; `CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` (23DEC) modified; `CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md` untracked. Phase 0 runs `git status -sb` again, records what it shows, and does not commit or revert any change without asking.
- The memory folder `/Users/laura/.claude/projects/-Users-laura-GitHub-mini2025-recipe-pipeline/memory` exists and is empty (`test -d` and `ls`, 25 December). On 23 December it did not exist. Missing and empty are not the same check.
- `.claude/` does not exist in this repository (`test -d`), so the guard hook of the old repository does not apply. Protected actions are held by `CLAUDE.md` (23DEC) and the permission prompts only.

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

What "one file per step" means here, so that it can be checked. PO, 25 December: the chain to avoid is a current step that loads an older version of itself, such as v3_15 loading v3_14 and v3_13. A current step may load helper files that are not an older version of that step.
- **A step** is one program that a pipeline command starts, or one stage a command calls: load, capture, leftover pass, review files, line writer, raw flag, push, template learn, template apply, download, download check, refresh. Each step has one current file, without a version. That file does not import an older version of the same step.
- **A helper** is a module used by more than one step: reading the masters, folder paths, helper lists, line reading, page reading. A step may import a helper. PO, 25 December: decision 1A. Each helper is one file, one version, imported plainly, never patched.
- After v0.1, leftover pass may still import the current capture file and current helpers. Review files may still be two current scripts. Push, template learn and apply, and download may still start more than one current file. Those loads are allowed when none of them is an older version of the same step.
- Capture is today an entry file of 16 lines (`ingredient-cleanup/capture-v3/CC__capture_v3_15.py` (14DEC)) plus a body of 2,173 lines (`CC__capture_body_v3_15.py` (15DEC), `wc -l`, 23 December). The entry is folded into the body, so capture becomes one file.
- The raw flag is today `pipeline/raw_flag.py` (21DEC) plus 15 files in two dated folders, all reached (`git ls-files` and `docs/results/version-chains.csv` (23DEC)): 13 named `is_raw_v*` and `is_raw_final.py` (18DEC) in `is-raw-cleanup-16DEC2026/`, and `is_raw_full.py` (25NOV) in `is-raw-cleanup-24NOV2026/`. The functions the raw flag actually calls move into the raw flag step file; functions shared with the template step become helpers.
- A step file can still hold two behaviours of one operation where two callers use different versions today (phase 2.6). Both are named by what they do, and the PO decides in v1 which one wins.

### 3.2 Acceptance

v0.1 is accepted when all of the following hold. Each line names the command that measures it.

1. **Layout:** `tools/chain_inventory.py` (23DEC), after the phase 0 fix, shows no family with more than one reached file, and `docs/results/runtime-patches.csv` (23DEC) has 0 rows for reached files. The open-file trace (phase 0, step 3) shows that no old version file is opened in any traced run.
2. **Recipes on the sample:** `tools/compare_records.py` (21DEC) shows 0 differences between the phase 1 baseline and v0.1 on the 29,225-address sample (28,311 recipes in the 22 December compare, `docs/results/v15-code-vs-v0-29225-counts.csv` (22DEC)), in every product column and every ingredient-line key. The product columns include `is_raw`, so this covers the raw flag.
3. **Ready, held, pushable:** `tools/ready_counts.py` (26DEC) (new, phase 0) gives the same counts and the same lists of ready and held recipes, with reasons, for the baseline and v0.1. The list of ready recipes is the push list.
4. **All recipes:** `tools/full_check.py` (21DEC) with v0.1 gives the same `differences.csv` as with v0 in phase 1. If the v0 run shows 0 differences against stored recipes, this is the spec's "0 differences".
5. **Template step:** `tools/jsonl_compare.py` (22DEC) shows 0 differences on the 3,000 template sample pages, baseline and v0.1 both run with `/usr/bin/python3`, the interpreter production uses.
6. **Download check:** `tools/jsonl_compare.py` (22DEC) shows 0 differences on the 3,000 download check pages, baseline and v0.1 both run with `venv/bin/python`.
7. **Review lists:** the five sample review-list copies of the phase 1 baseline match the v0.1 copies after each family and at the end. The live files in `input/masters/not-main/` are not rewritten by these compares.
8. **Tests:** the test suite gives the same result as the phase 0 measurement. No test case is removed. Counts before and after are recorded.
9. **Files:** every tracked Python file is reached by a pipeline command, or is a test, or is a review tool under `tools/`, or is a data script kept beside the data it writes (`tools/unreached_files.py`, phase 4: 0 rows of other kinds).
10. **No local-model code:** no traced run opens `gold_exam` (09OCT), `gold_set` (08OCT), `qwen_examples` (09OCT), `qwen_tools` (09OCT) or the model run of `sites_run.py` (11OCT).
11. **Maps:** the file and function map (phase 8) covers every tracked file and every function; its check shows 0 rows missing either way. The flow map (phase 0a, refreshed in phase 8) has a check with 0 rows. The PO has reviewed both.

### 3.3 Changes from spec section 14, for PO acceptance

The PO decided the changes below on 25 December. Changes 1 and 9: follow best practice and keep the spec test rule. Change 10: the chain to avoid is a current step loading an older version of itself; a current step may load helper files that are not an older version of that step. Changes 2 to 8 and 11 to 13: the walkthrough decisions in point 17.

1. **Test count (decided, PO 25 December):** spec 14.4 holds. The test suite gives the same result as before. No test case is removed. A test that loads a file about to be deleted is rewritten so that it still runs the current code on the same inputs and checks the expected result, without loading the deleted file.
2. **Compare command (decided, PO 25 December):** spec 14.3 step 3 names `tools/compare_records.py --by-key`. The tool has no such option (`--help`); it already compares by key. Commands here drop the flag. Adding the flag would not change the product check.
3. **Push list and raw flag compares (decided, PO 25 December):** local v0-versus-v0.1 checks. Supabase is not the reference. The push list is the ready and held lists from `ready`. The raw flag is `is_raw` on the recipe compare. `tools/compare_push.py` (21DEC) and `tools/raw_flag_compare.py` (21DEC) are not used as the v0.1 bar.
4. **Full check (decided, PO 25 December):** run the full check with v0 in phase 1, then compare v0.1 with that v0 result. If stored rows already differ from a fresh v0 rebuild, the acceptance is "the same differences as v0".
5. **Baseline commands (decided, PO 25 December):** skip the live commands for the v0.1 baseline: download, `pipeline po`, `refresh --hours`, push, `pipeline templates learn` and `pipeline templates apply`. Status and dry modes of the other commands still run. The skipped commands are traced through their tests.
6. **Flow map added (decided, PO 25 December):** a pipeline flow map for PO review (phase 0a), built before the cleanup, in addition to the file and function map of spec 14.3 step 7.
7. **Family check (decided, PO 25 December):** follow best practice. After each family, run `pipeline records --dry` and compare with the saved baseline, including recipes, lines, raw flag, ready lists and review-list copies. `tools/code_compare.py` (22DEC) is not the recipe check, because it skips the raw flag.
8. **Capture file name (decided, PO 25 December):** fold the 16-line entry file into the body and name the result `capture.py`.
9. **Tests that import old versions (decided, PO 25 December):** spec 14.3 step 6 holds. A test that imports an old version is rewritten to import the single remaining file of that step, or, if that old file has no remaining single file, to check the current behaviour on the same inputs. No such test is removed.
10. **"One file per step" (decided, PO 25 December):** spec 14.2 item 2 holds: no file imports an older version of its own step. The PO sentence "SINGLE files, not chains of loaded files" means that chain: a current step must not load v3_14, v3_13 or any other older version of itself. A current step may load helper files that are not an older version of that step (3.1). Leftover pass, review files, template learn and apply, push, and download may still load or start more than one current file. Parallel current versions of one helper, such as `ingredient_lines_v2` (25NOV) in the load step and `ingredient_lines_v15` (14DEC) in the writer, remain v0.1 work: phase 2.6 keeps each differing behaviour for the caller that uses it today.
11. **Data scripts (decided, PO 25 December):** a data script that writes a file the pipeline reads may stay beside that data. Acceptance 9 allows that fourth kind. Phase 4 names every such file. The known example is `input/masters/not-main/promote_classified_15DEC2026.py` (21DEC).
12. **Unused data files (decided, PO 25 December):** this plan removes Python files only and leaves unused data files to #652.
13. **Review lists in the baseline (decided, PO 25 December):** follow best practice. Phase 1 saves sample copies of the five review lists. The live files in `input/masters/not-main/` stay unchanged. The lists are compared after each family and at the end. The sample copies are the sample's worklists, not the full PO files now on disk.

## 4. Decisions needed from the PO, and when they block

1. **Shared helper files (decided, PO 25 December: A).** Code used by several steps stays in one helper file, with one version, imported plainly and never patched. Phase 2.6 and phase 3 keep one helper file.
2. **Folder layout (decided, PO 25 December: the lane proposal).** Spec 14.2 item 1 asks whether the inherited directories can go. Accepted:
   - lane folders replace the dated and phase folders: `recipes/` (today `phase5/`, `ingredient-cleanup/capture-v3/`, `is-raw-cleanup-16DEC2026/`, `is-raw-cleanup-24NOV2026/`), `templates/` (today `phase4/`, `phase4/cc-templates/`, `phase4/cc-headless/`), `download/` (today `crawl/`, `fetch/`, `discovery/`, `phase3/`);
   - `pipeline/` (commands), `common/`, `tools/` (review and check tools, not pipeline), `tests/` stay;
   - data folders (`state/`, `mirror/`, `input/`, `reports/`, `work/`) do not move.
   - The exact old-path to new-path list is written by `tools/layout_plan.py` into `docs/results/v0.1-layout-plan.csv` from the open-file trace, and the PO approves that list before any move. Folders with reached files today, by count of `version-chains.csv` (23DEC) (23 December): `phase5` 72, `pipeline` 25, `phase4` 22, `is-raw-cleanup-16DEC2026` 14, `phase4/cc-headless` 10, `common/` 9, `phase3` 9, `crawl` 8, `phase4/cc-templates` 8, `fetch` 6, `ingredient-cleanup/capture-v3` 6, `discovery` 3, `is-raw-cleanup-24NOV2026` 1, `phase4/tests/count-ingredients-lines` 1.
3. **Run go for the line trace of the flow map (blocks phase 0a).** `tools/flow_map_lines.py` (26DEC) reads `state/phase5.db` to choose the example lines; then the coverage pass runs on every English line, and `pipeline records --dry` runs on the example recipes, with the call trace on. It writes `work/flow-map/` and `docs/flow-map/`, and, like every capture run, rewrites `input/masters/helper-files/NON-LATIN.csv`. `phase5/lines.py` (25NOV) `load_phrases` runs `CREATE TABLE IF NOT EXISTS phrase_memory` on `state/phase4.db`; the table exists (read-only query, Cursor review), so nothing changes.
4. **Run go for the baseline (blocks phase 1).** It writes `work/v0.1-baseline`, `work/`, `NON-LATIN.csv` and the `phrase_memory` statement as above:
   - `pipeline records --dry` on the 29,225 sample with the open-file trace, then the same run without the trace (to show the trace changes nothing);
   - template extraction on 3,000 pages, with `/usr/bin/python3`, traced;
   - the download check on 3,000 saved pages, with `venv/bin/python`, traced;
   - `tools/full_check.py` (21DEC) with v0, without `--merge`;
   - the five sample review-list copies under `work/v0.1-baseline/review-masters/`, without writing `input/masters/`;
   - every other pipeline command in its dry or status mode, traced, and the test suite, traced.
5. **Run goes for the compares of phase 2 (block phase 2).** `CLAUDE.md` (23DEC) says each protected action needs its own PO go, and a sample run is one. As the rule stands, each run below is asked for on its own:
   - one `pipeline records --dry` run on the sample, traced, after each family and each separately checked part of 2.6 and 2.7, into `work/v0.1-check-<family>`. Same writes as decision 4, `NON-LATIN.csv` included. A family that is done again needs a new run;
   - the template compare on 3,000 pages, for each family the template step opens, for the amount functions of 2.6, and in 2.7;
   - the download check compare on 3,000 pages, in 2.8.
   - **Standing go: not decided, PO 25 December.** The PO said this depends on the plan and on what the documentation will show. Until that is answered, each run needs its own go.
6. **Deletion go for the leftover version files (blocks phase 2).** The list is in 5.1, completed by phase 0.
7. **Deletion go for the local-model files (blocks the end of phase 2.7).** The list is in phase 2.7.
8. **Deletion go for unreached files (blocks phase 4).** The list is `docs/results/v0.1-unreached-files.csv`.
9. **Run go for phase 6 (blocks phase 6).** It covers the five runs of that phase:
   - `tools/full_check.py` (21DEC) with v0.1, without `--merge`: writes `work/v0.1-full` and one work folder per round;
   - the sample run and ready counts;
   - the review lists: sample copies compared with the phase 1 baseline copies;
   - the download check compare and the template compare, 3,000 pages each.
   - The full check, the sample run and `tools/code_compare.py` (22DEC) each run the capture, so each rewrites `input/masters/helper-files/NON-LATIN.csv`. The `phrase_memory` statement of decision 3 also runs.
10. **Where v0.1 results are recorded (decided, PO 25 December).** In this repository. The file is named in phase 9.
11. **Where the baseline is kept (decided, PO 25 December).** In `work/v0.1-baseline`. `work/` is not cleared until v0.1 is accepted.
12. **Run goes for the lane checks of phase 3 (block phase 3).** After each lane is moved: one `pipeline records --dry` run on the sample with ready counts, and the template compare or the download check compare for that lane. Same writes as decision 4, `NON-LATIN.csv` included. The rule of decision 5 applies here too: each run needs its own go until a standing go is decided.
13. **Run go for the traced sample of phase 5 (blocks phase 5).** One `pipeline records --dry --trace` run on the first 3,500 addresses. Same writes as decision 4, `NON-LATIN.csv` included.
14. **Run go for the second line trace (blocks phase 8 step 4).** The phase 0a run again, on the same lines, with the final code. Same writes as decision 3, `NON-LATIN.csv` included.

## 5. What is there today (measured 23 December)

Scripts (read-only, they parse files): `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC). Results in `docs/results/`: `version-chains.csv` (23DEC), `version-families.csv` (23DEC), `runtime-patches.csv` (23DEC), `chain-functions.csv` (23DEC), `chain-takes.csv` (23DEC), `chain-function-diffs.csv` (23DEC). The Cursor review recounted the headline figures from these files and found them right: 384 tracked Python files, 23 families with more than one file, 44 reached files in those families with 12,728 lines, 38 patches, 29 differing functions and 60 identical ones.

"Reached" means reachable from the pipeline commands. The count starts from `docs/port/used-files.csv` (21DEC) (`tools/used_files.py` (21DEC)). It follows imports, and script names written in strings other than docstrings. It is a reading of the code. It has a known error: `tools/chain_inventory.py` (23DEC) adds an imported name as a module whenever it matches a module stem. Three cases are known (Cursor reviews; re-read on 24 December, finalization chat):
- `from phase5.line_optional_v15 import line_optional` marks `phase5/line_optional.py` (11DEC) as reached, although the imported name is a function. This is a false reached file.
- `phase3/s2_phrases.py` (04SEP) line 32, `from phase3.s2_food_match import ingredient_lines, load_foods`, takes a function. `docs/results/version-chains.csv` (23DEC) still lists the stem `ingredient_lines` (14DEC) among that file's imports. `phase5/ingredient_lines.py` (14DEC) is reached from `phase5/loader.py` (14DEC) anyway (`docs/port/used-files.csv` (21DEC)), so this adds a false caller, not a false reached file.
- `is-raw-cleanup-24NOV2026/is_raw_full.py` (25NOV) line 73, `from phase4.extract_all import raw_flag`, takes a function. `version-chains.csv` (23DEC) lists the stem `raw_flag` (21DEC) among that file's imports, matching `pipeline/raw_flag.py` (21DEC). That file is a start file in `docs/port/used-files.csv` (21DEC), so this adds a false caller, not a false reached file.

Other matches of the same kind may exist. Phase 0 fixes the inventory, and the open-file trace of phase 1 confirms the result. Until then, `docs/results/*.csv` from the inventory are not final. The caller lists later in this file come from source imports: the import statements in the tracked Python files (read on 25 December, finalization chat), not the imports column of `version-chains.csv` (23DEC). `chain-takes.csv` (23DEC) is not the check for a stem match: `tools/chain_functions.py` (23DEC) writes rows only for reached files in families with more than one file and for reached files that patch another module, so `phase3/s2_phrases.py` (04SEP) and `is-raw-cleanup-24NOV2026/is_raw_full.py` (25NOV) have no row in it.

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
- **Pending:** `phase5/line_optional.py` (11DEC). Capture and writer take the function line_optional from `phase5/line_optional_v15.py` (14DEC) (`git grep`, 23 December: `CC__capture_body_v3_15.py` (15DEC) line 103, `ingredient_json_write_v15.py` (19DEC) line 46). `git grep -n "from phase5.line_optional import"` (23 December, finalization chat) finds four importers of the unversioned module:
  - `phase5/test_ingredient_json_write_v15.py` (21DEC) line 14;
  - the leftover `phase5/ingredient_json_write_v13.py` (11DEC) line 36;
  - the leftover `ingredient-cleanup/capture-v3/CC__capture_body_v3_12.py` (11DEC) line 52;
  - `ingredient-cleanup/capture-v3/optional_align_report_v3_12.py` (11DEC) line 25, which is not on the deletion list above.

  Before `phase5/line_optional.py` (11DEC) is deleted, each of those four files is read, the align report included. If the fixed inventory and the trace agree, `phase5/line_optional.py` (11DEC) joins this list.

Tests load some of them. Those test cases check that the current code gives the same results as an older version. The recipe compare against v0 is the proof that product results stay the same. The PO decided on 25 December that these tests are rewritten and kept, not removed (3.3 changes 1 and 9):

- `phase5/test_ingredient_json_write_v15.py` (21DEC), read on 23 December (finalization chat). Only modules that are not the v15 copies are listed.
  - Imports at the top of the file, run whenever the file is collected: `phase5/ingredient_json_write_v4.py` (13DEC) (line 9), `phase5/ingredient_json_write_v7.py` (14DEC) (line 10), `phase5/ingredient_json_write_v13.py` (11DEC) (line 11), `phase5/line_optional.py` (11DEC) (line 14).
  - Imports inside test functions, loaded only when that test runs: `phase5/ingredient_json_write_v4.py` (13DEC) (line 84); `CC__capture_body_v3_8` (06DEC) (lines 270 and 289, `from CC__capture_body_v3_8 import load_masters`); `phase5/ingredient_lines_v3.py` (06DEC) (line 375); `lines_v3` (06DEC), `ingredient_lines_v4` (14DEC), `quantities` (25NOV), `phrase_scan_v3` (06DEC), `rule_score_v4` (07DEC), `word_sets_v4` (07DEC) and `lines_v4` (14DEC) (lines 385 and 386); `ingredient_lines_v4` (14DEC) again (line 504).
  - Names in strings, docstrings or comments. A module named here may also be imported in the lists above.
    - line 192, assertion string: `CC__capture_body_v3_8` (06DEC) (the check that the writer source does not name it);
    - line 194, assertion strings: `lines_v3` (06DEC), `ingredient_lines_v4` (14DEC), `item_amounts_v4` (07DEC), `quantities` (25NOV), `line_rules_v3` (14DEC), `line_optional` (11DEC);
    - line 257, docstring: `CC__capture_body_v3_8` (06DEC);
    - line 313, the `V14_LIVE` list: `recipe-language/lexicon_v14.py` (12DEC);
    - line 360, docstring: `lines_v3` (06DEC), `ingredient_lines_v4` (14DEC);
    - lines 364 to 366, string of the subprocess code: `lines_v3` (06DEC), `lines_v4` (14DEC), `ingredient_lines_v4` (14DEC), `rule_score_v4` (07DEC), `word_sets_v4` (07DEC), `phrase_scan_v3` (06DEC), `item_amounts_v4` (07DEC), `quantities` (25NOV), `line_rules_v3` (14DEC);
    - line 370, comment: `ingredient_lines_v3` (06DEC);
    - line 394, comment: `lines_v4` (14DEC);
    - line 511, comment: `CC__capture_body_v3_12` (11DEC).

    Of these, `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC), `recipe-language/lexicon_v14.py` (12DEC) and `CC__capture_body_v3_12` (11DEC) are not imported anywhere in the test.
- `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC) loads `CC__capture_body_v3_12` (11DEC) and `CC__capture_body_v3_14c` (13DEC) and imports `line_rules_v3` (14DEC). It names `CC__capture_body_v3_14a` (13DEC) and `masters_io_v14` (12DEC) only in its docstring (Cursor review).
- `ingredient-cleanup/capture-v3/test_optional_align_e2e_v15.py` (14DEC) loads `ingredient-cleanup/capture-v3/optional_align_report_v3_12.py` (11DEC) from its file path (line 92) and runs its `main`. That report imports `phase5/line_optional.py` (11DEC) (line 25) and the leftover `phase5/optional_line_key.py` (11DEC) (line 26). Read of both files, 24 December (finalization chat). Phase 2 reads this test before `phase5/line_optional.py` (11DEC) or `phase5/optional_line_key.py` (11DEC) is deleted.

### 5.2 Several versions of one step in use at the same time

This is the main problem: a recipe line is read by different versions of the same code in different steps of one run. Callers come from source imports: the import statements in the tracked Python files, read on 25 December (finalization chat). The lists name the callers that `version-chains.csv` (23DEC) marks as reached; tests, leftover files and other unreached files are named only where an entry says so.

- **`phase5/loader`** (`phase5/loader.py` (14DEC), `phase5/loader_v2.py` (26NOV)):
  - `phase5/loader_v2.py` (26NOV) is the load step of `pipeline records`;
  - `phase5/loader.py` (14DEC) is loaded by `push_supabase.py` (19DEC), `push_loop.py` (22OCT), `catalogue_loop.py` (18DEC), `archive_push_ledger.py` (18DEC), `export.py` (18DEC), `cleanup_dry_run.py` (11NOV), `cleanup_transform.py` (11NOV), `holdout_match.py` (20OCT), `ingredient_lines.py` (14DEC), `rule_score.py` (22OCT), `food_po_rulings.py` (25NOV), `food_search.py` (25NOV), `word_classes.py` (21OCT), `word_decisions.py` (20OCT) and `pile_counts.py` (10NOV). The exact list (no wildcards) is written to `docs/results/v0.1-loader-importers.csv` in phase 2.1 by `git grep`.
  - 3 functions differ: `main`, `read_pages`, `context`. 10 are the same.
- **`phase5/ingredient_lines`** (`phase5/ingredient_lines.py` (14DEC), `phase5/ingredient_lines_v2.py` (25NOV), `phase5/ingredient_lines_v4.py` (14DEC), `phase5/ingredient_lines_v15.py` (14DEC)):
  - `phase5/ingredient_lines_v2.py` (25NOV) is used by `phase5/loader_v2.py` (26NOV);
  - `phase5/ingredient_lines_v15.py` (14DEC) by `phase5/ingredient_json_write_v15.py` (19DEC) and `phase5/item_amounts_v15.py` (14DEC);
  - `phase5/ingredient_lines_v4.py` (14DEC) by `phase5/helper_lists.py` (12DEC), inside `apply_amount_reader` and `restore_amount_reader` only, not at module top (Cursor review);
  - the unversioned file by `phase5/loader.py` (14DEC) (line 38), `phase5/rule_score.py` (22OCT) (line 26), `phase5/holdout_match.py` (20OCT) (line 30), `phase5/food_counts.py` (20OCT) (line 21, inside a function) and `phase5/word_decisions.py` (20OCT) (line 28). Source: `git grep` of imports of `phase5.ingredient_lines`, 24 December (finalization chat). `phase3/s2_phrases.py` (04SEP) is not a caller: its line 32 takes the function ingredient_lines from `phase3.s2_food_match`.
  - 14 functions differ: `_b7_reading`, `_extract_core`, `_likely_typo_phrase`, `_units`, `amount_shape`, `count_compound`, `count_ending`, `extract`, `line_amount`, `one_food_reading`, `or_alternatives`, `scan_fallback`, `scan_list`, `uncovered`. 14 are the same.
- **`phase5/lines`** (`phase5/lines.py` (25NOV), `phase5/lines_v3.py` (06DEC), `phase5/lines_v4.py` (14DEC), `phase5/lines_v15.py` (14DEC)):
  - `phase5/lines_v15.py` (14DEC) is used by the `_v15` (14DEC) set;
  - `phase5/lines_v3.py` (06DEC) by 14 files. Source: `git grep -nw lines_v3 -- '*.py'`, import statements only, 25 December (finalization chat). Line numbers are the first import in each file:
    - marked as reached:
      - `phase5/helper_lists.py` (12DEC) line 192, inside functions only;
      - `phase5/ingredient_lines_v4.py` (14DEC) line 34;
      - `phase5/line_optional.py` (11DEC) line 14, a false reach (section 5) and pending in 5.1;
      - `phase5/lines_v4.py` (14DEC) lines 18 (star import) and 19;
      - `phase5/rule_score_v4.py` (07DEC) line 18;
      - `phase5/word_sets_v4.py` (07DEC) line 18;
    - leftovers, on the deletion list in 5.1:
      - `phase5/ingredient_json_write_v4.py` (13DEC) line 59;
      - `phase5/ingredient_json_write_v5.py` (14DEC) line 59, inside a function;
      - `phase5/ingredient_json_write_v6.py` (14DEC) line 36, inside a function;
      - `phase5/ingredient_json_write_v7.py` (14DEC) line 64, inside a function;
      - `phase5/ingredient_json_write_v12.py` (14DEC) line 36, inside a function;
      - `phase5/ingredient_lines_v3.py` (06DEC) line 24;
      - `phase5/line_rules_v3.py` (14DEC) line 40, inside a function;
    - test: `phase5/test_ingredient_json_write_v15.py` (21DEC) line 385, inside a test;
  - `phase5/lines_v4.py` (14DEC) by 3 files (`git grep -nw lines_v4 -- '*.py'`, import statements only, same day): `phase5/helper_lists.py` (12DEC) line 208, inside `apply_amount_reader` and `restore_amount_reader` only; the leftover `phase5/ingredient_json_write_v7.py` (14DEC) line 64, inside a function; and `phase5/test_ingredient_json_write_v15.py` (21DEC) line 386, inside a test. `phase5/ingredient_lines_v4.py` (14DEC), `phase5/rule_score_v4.py` (07DEC) and `phase5/word_sets_v4.py` (07DEC) do not import it;
  - the unversioned file `phase5/lines.py` (25NOV) by 14 files. Sources, 24 December (finalization chat): `git grep` of `from phase5.lines import` finds 12 files: the first 11 below and `tools/phrases_vs_masters.py` (22DEC), at its line 64. `git grep` of `from phase5 import lines` finds that tool's earlier import, line 36; its other hit, `phase5/test_ingredient_json_write_v15.py` (21DEC) line 436, imports `lines_v15` (14DEC), not `phase5.lines`. A wider search, `git grep -nE "from phase5 import"` filtered to lines that name `lines` as a whole word after a space, comma or bracket, also finds the two leftover writers, where `lines` is not the first name imported: `phase5/ingredient_json_write_v12.py` (14DEC) line 36 and the multi-line block starting at `phase5/ingredient_json_write_v5.py` (14DEC) line 59. Line numbers are the first import of `phase5.lines` in each file:
    - `phase5/food_counts.py` (20OCT) line 14;
    - `phase5/holdout_match.py` (20OCT) line 31;
    - `phase5/ingredient_lines.py` (14DEC) line 22;
    - `phase5/ingredient_lines_v2.py` (25NOV) line 24;
    - `phase5/ingredients_reshape.py` (25NOV) line 34;
    - `phase5/line_rules.py` (20OCT) line 33, inside a function;
    - `phase5/line_rules_v2.py` (22NOV) line 36, inside a function;
    - `phase5/loader.py` (14DEC) line 34;
    - `phase5/loader_v2.py` (26NOV) line 219, inside a function;
    - `phase5/rule_score.py` (22OCT) line 28;
    - `phase5/word_decisions.py` (20OCT) line 29;
    - `tools/phrases_vs_masters.py` (22DEC) line 36, inside a function;
    - the leftover `phase5/ingredient_json_write_v5.py` (14DEC) line 59, inside a function, on the deletion list in 5.1;
    - the leftover `phase5/ingredient_json_write_v12.py` (14DEC) line 36, inside a function, on the deletion list in 5.1.

    Stem collision: `phase4/lines.py` (18NOV) and `phase5/lines.py` (25NOV) share the stem `lines`, so the imports column of `docs/results/version-chains.csv` (23DEC) mixes their callers. `phase4/extract_all.py` (25NOV), `phase4/cc-templates/checks.py` (08NOV), `phase4/colon_test.py` (25SEP), `phase4/ld_mismatch.py` (18NOV) and `phase4/cc-headless/regate.py` (20OCT) import `phase4.lines` (`git grep` of `from phase4.lines import`, same day). They are not callers of `phase5/lines.py` (25NOV).
  - 6 functions differ: `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods`, `approved_foods`. 8 are the same.
- **`phase5/line_rules`** (`phase5/line_rules.py` (20OCT), `phase5/line_rules_v2.py` (22NOV), `phase5/line_rules_v15.py` (14DEC)): `phase5/line_rules_v2.py` (22NOV) is used by `phase5/loader_v2.py` (26NOV), `phase5/line_rules_v15.py` (14DEC) by the writer. 2 functions differ (apply and catalogue), 1 is the same.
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
- `venv/bin/python` is Python 3.13.7: tests, `pipeline` commands, records, the download check, tools.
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
- **Ready, held, pushable:** `venv/bin/python tools/ready_counts.py WORK TARGET OUT.csv` (new, phase 0). For each part database under `WORK` it calls `phase5.push_supabase.ready(db, target)`; the signature is `ready(db, target, domains=None)`, and it is read-only on its database. It writes the ready recipes (the push list) and the held recipes with their reason, by address. Compared with `tools/compare_records.py` (21DEC)-style exact match: same rows.
  - `TARGET` is the push target as `target_of` in `phase5/push_supabase.py` (19DEC) writes it: host and database, no user or password. The same value is used on both sides of every compare.
  - `tools/ready_compare.py` (21DEC) (`ORIGINAL_PHASE5_DB TARGET OUT_FOLDER`) already calls `ready(db, target)`, on one original database and on `state/phase5.db`. A new tool is still required: the baseline and each v0.1 check are part databases under a work folder, and `tools/ready_compare.py` (21DEC) always takes `state/phase5.db` as one side. It also matches recipes by id, and the load step can give a rebuilt recipe a new id (`phase5/loader_v2.py` (26NOV) line 296).
- **Both code versions in one go:** `tools/code_compare.py OTHER_ROOT URLS WORK NAME`. It skips the raw flag (its docstring), so it is used only for the review lists, never as the recipe compare. `OTHER_ROOT` is a clone of this repository at the v0.1 start commit, made with the commands below. They are this plan's own method (run on 25 December into a temporary folder: the six links resolve, and `state/phase5.db` and `input/masters` are readable through them). `tools/v15_code_copy.py` (22DEC) does something else: it copies the committed code of `recipe-global-database` with `git archive` and edits its paths. Only the six link names are the same.
  - `git clone --no-local --no-checkout . ../recipe-pipeline-v0.1-start`
  - `git -C ../recipe-pipeline-v0.1-start sparse-checkout set --no-cone '/*' '!/state/' '!/mirror/' '!/input/' '!/venv/' '!/reports/' '!/tools/'`
  - `git -C ../recipe-pipeline-v0.1-start checkout --detach <start commit>`
  - `for n in state mirror input venv reports tools; do ln -s "$PWD/$n" "../recipe-pipeline-v0.1-start/$n"; done`
  - The second command is needed because `input/`, `reports/` and `tools/` hold tracked files: a plain checkout creates those folders, and each link would then land inside its folder instead of replacing it. Without the links the clone cannot read this repository's databases and pages.
  - `tools/code_compare.py` (22DEC) runs the capture on both sides with the real masters folder, so it rewrites `NON-LATIN.csv`.
- **Review lists:** `tools/review_lists_compare.py WORK OTHER_ROOT NAME`, after `tools/code_compare.py` (22DEC) has filled `WORK/other` and `WORK/here`. It writes into copies of the masters inside `WORK`, never into `input/masters/`.
- **Template step:** `/usr/bin/python3 tools/extract_sample.py docs/results/template-sample-3000-addresses.txt OUT.jsonl`, before and after, then `venv/bin/python tools/jsonl_compare.py NAME BEFORE.jsonl AFTER.jsonl`.
- **Download check:** `venv/bin/python tools/gate_sample.py docs/results/gate-sample-3000-pages.txt OUT.jsonl`, before and after, then `venv/bin/python tools/jsonl_compare.py NAME BEFORE.jsonl AFTER.jsonl`. `tools/gate_sample.py` (22DEC) is a test tool that no download runs. It calls `gate_verdict` of `crawl/recipe_gate.py` (04NOV), the function the download itself uses (`crawl/a6_fetch.py` (14DEC) line 50), and the `pipeline` commands run with `venv/bin/python`. Both sides of every download-check compare use it.
- **Full check:** `venv/bin/python tools/full_check.py OUT_DIR --parts 8`, without `--merge`. It rebuilds every pushable recipe and compares it with `state/phase5.db`, writing `OUT_DIR/differences.csv` (rows added after each round), `OUT_DIR/round-{k}.json` (the counts of each finished round) and, after the last round, `OUT_DIR/totals.csv`. It removes each round's work folder. Before each round it stops if less than 12 GB is free on the disk (lines 37 to 39); the same command, started again, continues with the rounds not yet finished. A stopped run has no `totals.csv` and is not a complete check.
- **Open-file trace (new, phase 0):** `tools/trace/run_traced.py` (26DEC) and `pipeline records --trace DIR`. The existing `tools/trace/sitecustomize.py` (21DEC) and `tools/trace_report.py` (21DEC) list only missing paths and paths outside this repository, and `-I` ignores `PYTHONPATH`, so they cannot show which files a step opens. They stay for their own purpose.
- **Layout:** `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC) (read-only).

## 7. Work plan

Each phase lists what changes, file by file and function by function, then the test, then the PO validation, then the commit. A phase starts only when the one before it is accepted. The order of phase 2 follows spec 14.3 step 2: one family at a time, in run order.

### 7.0 Phase 0: start state and tools (no go needed)

1. **Start state.** `git status -sb` and `git log --oneline -5`. Record the start commit, the branch state and any uncommitted file in `docs/results/v0.1-start.csv` (26DEC). Uncommitted PO edits are reported, not committed or reverted.
2. **Inventory fix.** In `tools/chain_inventory.py` (23DEC), count an imported name as a module only for `from PACKAGE import NAME` where `PACKAGE/NAME.py` exists, never for a name taken from a module (`from phase5.line_optional_v15 import line_optional`). Rerun `tools/chain_inventory.py` (23DEC) and `tools/chain_functions.py` (23DEC). Expected, as an inference: `phase5/line_optional.py` (11DEC) becomes unreached, giving 27 leftover files; other counts may move. Record the new counts and every change from section 5 in `docs/results/v0.1-inventory-fix.csv` (26DEC). Then re-read every "reached" and "who loads it" claim in this file against the new CSVs, the three known false matches of section 5 included. The current CSVs are not final until that re-read is done.
3. **Open-file trace.**
   - Write `tools/trace/run_traced.py DIR SCRIPT|-m MODULE ARGS`. It installs `sys.addaudithook` for the `open`, `import`, `sqlite3.connect`, `subprocess.Popen` and `os.remove` events, writes one file per process into `DIR`, then runs the target with `runpy`. It works in Python 3.9 and 3.13 (audit hooks exist since 3.8).
   - The tracer matches `-I` for the steps that `pipeline/records.py` (21DEC) starts with it: capture, leftover pass and line writer. `python -I` ignores `PYTHONPATH` and every other `PYTHON*` variable, implies `-E` and `-s` (no user site folder), and leaves the script's folder off `sys.path` (test script run with both interpreters, 25 December; the step files add their own folder themselves). For these steps `step()` starts `python -I tools/trace/run_traced.py …`, and the tracer adds nothing to `sys.path` for the target. For a target started without `-I`, the tracer is started without `-I` and puts the target's folder first on `sys.path`, as Python does. The unit test compares `sys.flags` and `sys.path` of a traced and an untraced run, in both modes.
   - Add `--trace DIR` to `pipeline/records.py` (21DEC): when given, `step()` starts each program through `tools/trace/run_traced.py` (26DEC); without it, the commands are exactly as today.
   - Add a call mode for phase 0a, `tools/trace/run_traced.py DIR --calls LINES.csv SCRIPT|-m MODULE ARGS`, and `--calls LINES.csv` on `pipeline records`, used with `--trace DIR`, which passes it to every step. Both paths are made absolute first, because capture and leftover pass run in their own folder. The mode uses `sys.setprofile` limited to files of this repository, recording a call only when one of its arguments holds the text of a chosen line.
   - Write `tools/trace/trace_files.py DIR OUT.csv`: one row per file opened or module imported, with the process and step that opened it.
   - Unit test both on a small fixture script.
4. **Ready counts.** Write `tools/ready_counts.py` (26DEC) (6.3), with the target argument. Its docstring names what `phase5.push_supabase.ready` reads (read of the function and of `non_latin`, 25 December, finalization chat):
   - `recipes`: `id`, `domain`, `url`, `recipe_name`, `ingredients`, `language`, `lines_total`, `lines_heading` and `lines_approved`; `non_latin` also reads every other column, for letters of a non-Latin script;
   - `recipe_processing`: `recipe_id`, which joins it to `recipes`, so a recipe without a row there is neither ready nor held; the unread count in `template_fields`, which holds a recipe only when the database has no `lines_total` column; and every column, through `non_latin`;
   - `pushed` and `push_dead`, when those tables exist: an address listed there for the target is skipped.

   `tools/compare_records.py` (21DEC) reads `recipes` only and does not open `recipe_processing`. The ready and held lists are therefore always compared with `tools/ready_counts.py` (26DEC), never taken from a recipe compare.
5. **Compare commands.** Check that each command in this plan matches its tool (all seven run with `--help` on 25 December, finalization chat).
   - `--help` works for three; run it: `venv/bin/python tools/compare_records.py --help`, `venv/bin/python tools/full_check.py --help`, `venv/bin/python tools/code_compare.py --help`.
   - Four take positional arguments only and stop with an error on `--help`. Read the docstring at the top of each file and compare it with the command:
     - `venv/bin/python tools/review_lists_compare.py WORK OTHER_ROOT NAME`;
     - `/usr/bin/python3 tools/extract_sample.py URLS OUT.jsonl`;
     - `venv/bin/python tools/gate_sample.py PAGES OUT.jsonl`;
     - `venv/bin/python tools/jsonl_compare.py NAME A.jsonl B.jsonl`.
   - Correct any command in this plan that does not match. The tools are not changed.
6. **Tests.** Run the full suite and the four capture tests in the Claude Code terminal. Save the output to `docs/results/v0.1-tests-before.txt` (26DEC). This measurement is the test baseline. A failure is listed by name with its cause; an environment failure (a missing browser) is not a reason to stop, a code failure is.
7. **Address files.** `docs/results/sample-29225-addresses.txt` (22DEC), `docs/results/template-sample-3000-addresses.txt` (22DEC) and `docs/results/gate-sample-3000-pages.txt` (22DEC) exist, with 29,225, 3,000 and 3,000 non-empty lines (Cursor review).
8. **Flow-map tools.** Write `tools/flow_map_lines.py` (26DEC) and `tools/line_trace.py` (26DEC) (phase 0a), with unit tests on fixtures. They do not run on corpus data in this phase.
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

1. **Lines to trace: `tools/flow_map_lines.py` (26DEC)** (read-only on `state/phase5.db`) writes `docs/flow-map/trace-lines.csv` and `docs/flow-map/trace-urls.txt`. PO, 26 December: every English line is checked for coverage, including rare lines. The written guide uses a short example set only. The earlier pick of about 30 frequent lines, each found in more than one recipe, is not used. The tool reads every English recipe. For each case it takes the matching line found in the fewest recipes, then the matching line found in the most recipes. A line found in one recipe is allowed. Those example lines are the walkthrough set. At least one line for each case:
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
   - a line with non-Latin text.

   The PO may add lines; the script takes extra lines from a file the PO names.
2. **Traced runs (go of decision 3).** The coverage pass runs `pipeline records --dry` on every English recipe address of the coverage lines, with the trace on. The walkthrough run uses the example addresses in `docs/flow-map/trace-urls.txt`: `venv/bin/python -m pipeline records --urls docs/flow-map/trace-urls.txt --dry --keep --work work/flow-map --parts 1 --trace work/flow-map/trace --calls docs/flow-map/trace-lines.csv`. `--trace` and `--calls` are added in phase 0 step 3. This follows the program boundaries of `pipeline/records.py` (21DEC): each step is its own process, and each process writes its own trace. The tools on disk do not yet do the full-line coverage pass; they are changed before the run.
   - `tools/trace_lines.py` (22DEC) already runs the same steps on named addresses, with a copy of `input/masters`, so it does not write the real `NON-LATIN.csv`. It is not used here: it records what the capture and leftover pass wrote for each line, not the function calls, and it skips the selection and grouping of addresses that `pipeline records` does first. The flow map shows the command as it runs.
   - The price is that this run rewrites `input/masters/helper-files/NON-LATIN.csv`. Decision 3 names that write.
3. **Calls: `tools/line_trace.py` (26DEC)** merges the process traces into `docs/flow-map/trace-calls.csv`: one row per call per line, with the step, the order, the file, the function, and the line text or line fields before and after the call. A function that leaves the line unchanged is listed as "checked, no change".
4. **Whole pipeline: `docs/flow-map/00-pipeline.md`.** One Mermaid flowchart from the pipeline commands to their steps, files and data:
   - what each step reads and writes: databases, `input/masters/`, helper files, work folders;
   - where a recipe can stop: held (with the reasons of `push_supabase.ready`), skipped, not pushable;
   - each node's text is a plain sentence, with the file in brackets.
5. **One file per step:** `docs/flow-map/01-load.md`, `02-capture.md`, `03-leftover.md`, `04-line-writer.md`, `05-raw-flag.md`, `06-push.md`, `07-templates.md`, and `08-shared-helpers.md` for helpers that several steps call (`phase5/helper_lists.py` (12DEC), masters reading). Each line-step file has one short path for each kind of line the code treats differently. One chart for the whole step is not enough. Each path has:
   - a Mermaid flowchart of the operations on that kind of line, in run order, built from the trace. Decisions are diamonds ("Does the line hold ' or '?"). Each node gives the effect in plain words, and the function and file in brackets;
   - below it, the business rules in run order. Each rule gets:
     - one sentence of what happens to the line;
     - its position in the order;
     - the file, function and line number;
     - the PO ruling it carries, with its date, as named in the code's comments and docstrings. Where the code names none but a ruling in part B of `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC) matches by reading, it is given as "matched by reading, not named in the code". Otherwise "no ruling found". Part B is the only list of rulings used, unless the PO names another file;
     - one traced example, the line before and after;
   - known order effects, each with a traced example: an operation whose result depends on an earlier one, such as the "or" split and the comma handling.
6. **Walk-throughs: `docs/flow-map/examples.md`.** Each example line, step by step: the text and fields after every operation that changed it, ending with the stored ingredient fields. Written as nested lists, not tables. The full-line coverage pass is not copied into this file.
7. **Check (part of `tools/line_trace.py` (26DEC)).** Every function in `trace-calls.csv` must appear in a step file or in `08-shared-helpers.md`. Every function named in a step file must exist in the code. The result goes to `docs/flow-map/check.csv`, which must have 0 rows. `coverage` lists every operation in the line-step files that the full-line coverage pass did not reach.
8. Commit: "v0.1 phase 0a: pipeline flow map".

PO validation: the PO reads `00-pipeline.md`, the step files and `examples.md`, and marks any operation whose effect or order is wrong for the product. Each mark goes to the backlog as a v1 item, and none is dropped.

### 7.1 Phase 1: baseline (needs the run go, decision 4)

1. **Recipes, traced:** `venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline --parts 8 --trace work/v0.1-trace/records`.
2. **Recipes, untraced:** the same run into `work/v0.1-baseline-untraced` without `--trace`, then `tools/compare_records.py` (21DEC) between the two: 0 differences, which shows the trace changes nothing.
3. **Ready counts:** `venv/bin/python tools/ready_counts.py work/v0.1-baseline TARGET docs/results/v0.1-baseline-ready.csv`.
4. **Template step:** `/usr/bin/python3 tools/trace/run_traced.py work/v0.1-trace/template tools/extract_sample.py docs/results/template-sample-3000-addresses.txt <baseline>/template.jsonl`.
5. **Download check:** `venv/bin/python tools/trace/run_traced.py work/v0.1-trace/gate tools/gate_sample.py docs/results/gate-sample-3000-pages.txt <baseline>/gate.jsonl`.
6. **Review lists:** copy `input/masters/` to `work/v0.1-baseline/review-masters/`. From the leftover output of the kept dry sample run, run `ingredient-cleanup/capture-v3/build_to_classify_v15.py` (14DEC) and `ingredient-cleanup/capture-v3/write_headings_csv_v15.py` (14DEC), the two scripts that `pipeline/records.py` (21DEC) `review_files` starts, with `--masters work/v0.1-baseline/review-masters/`. Do not write `input/masters/`. `write_headings_csv_v15.py` (14DEC) reads one recipe database for URLs (`--db`, default `state/phase5.db`). A dry sample run does not write `state/phase5.db`. Each part keeps `pN/load/recipes.db`. How those part databases are given to one HEADINGS write is not yet named. The sample copies are the sample's worklists, not the full PO files now on disk. The records help says `--review-files` is for a run on all recipes; this step writes copies only.
7. **Full check with v0:** `tools/full_check.py <baseline>/full --parts 8`, without `--merge`. Its `differences.csv` is the full-check baseline. If it is not empty, report the count and the columns affected to the PO before phase 2 (section 3.3, change 4).
8. **Other commands:** each pipeline command not run above, in its dry or status mode, traced: `pipeline status`, `pipeline settings` (show only), `pipeline templates status` (see below), `pipeline refresh status`, `pipeline migrate --dry-run`, `pipeline refresh migrate-done --dry-run`, `pipeline refresh drop-tail --dry-run`, `pipeline refresh drop-tld --dry-run`, `pipeline legacy-hygiene` (dry unless `--apply`), `pipeline harvest-redirects` (dry unless `--apply`). One row per command in `docs/results/v0.1-command-traces.csv`: command, mode, traced or not, reason.
   - `pipeline templates status` starts `pipeline/templates_probe.py` (08DEC) as a separate program with `/usr/bin/python3` (`pipeline/templates_cmd.py` (13DEC) line 58), which the trace of the command does not follow. The probe is therefore also traced on its own: `/usr/bin/python3 tools/trace/run_traced.py work/v0.1-trace/templates-status pipeline/templates_probe.py`.
   - Not run, because they fetch or write to Supabase: `pipeline run` (download), `pipeline po`, `pipeline refresh --hours` (its `--dry-run` still fetches sitemaps), the push.
   - Not run, because they write template files, state and databases and make git commits (read of the four files, 25 December). Both only read `state/phase4.db`:
     - `pipeline templates learn` starts model sessions. `phase4/cc-headless/cc_loop.py` (03NOV) writes `phase4/cc-templates/templates/DOMAIN.json`, `phase4/cc-headless/loop/state.json` (11DEC) and work files under `loop/`. It starts `phase4/cc-templates/kit.py` (20OCT) and `phase4/cc-templates/domain_run.py` (03NOV), which write `state/cc-templates.db`;
     - `pipeline templates apply` starts `phase4/cc-headless/remeasure_loop.py` (22OCT), which writes `loop/remeasure-state.json` and starts `phase4/cc-templates/domain_run.py` (03NOV), which writes `state/cc-templates.db` and a CSV per site under `reports/phase4/cc-templates/`.
   - Not run: `pipeline po --list`. Its help says "list only; open nothing". By reading `cmd_po` in `pipeline/__main__.py` (09DEC), it lists the sites, writes `reports/phase4/pipeline-needs-po.csv` and returns before the browser step. That it fetches nothing has not been tested by a run.
   - The code of the commands not run is traced through their tests.
9. **Tests, traced:** the full suite under `tools/trace/run_traced.py work/v0.1-trace/tests -m pytest …`.
10. **Files opened:** `tools/trace/trace_files.py` (26DEC) on every trace folder, into `docs/results/v0.1-trace-files.csv`. Compare with "reached" in `version-chains.csv` (23DEC):
   - a file opened but not counted as reached is added to the plan;
   - a reached file never opened is marked "not opened in any traced run". It is not deleted on that ground alone, because untraced commands may use it;
   - `apply_amount_reader`, `apply_keep_in_food`, `apply_word_lists`: called or not (from the import events of `phase5/lines_v3.py` (06DEC) and `phase5/ingredient_lines_v4.py` (14DEC));
   - the lexicon files, `phase5/line_optional.py` (11DEC) and the local-model files: opened or not.
11. **Keep:** leave the baseline outputs in `work/v0.1-baseline`, including the review-list copies. Do not clear `work/` until v0.1 is accepted.
12. **Record** `docs/results/v0.1-baseline-run.csv`: the commit, the address files, the interpreter of each run, the counts of recipes, lines, ready, held and pushable, and the time of each run.
13. Commit: "v0.1 phase 1: baseline".

PO validation: none. This is engineering evidence; the counts are reported in chat.

### 7.2 Phase 2: one family at a time, in run order (needs decisions 5 and 6)

For every family, in this order, the same five steps (spec 14.3 step 2):
- delete the leftover versions that nothing loads (go of decision 6);
- where versions in use are identical, keep one file under the name without a version;
- where versions in use differ, keep each differing behaviour under its own name in the one file, for the caller that uses it today;
- put the code a patch installs in place of the code it replaces;
- drop code that nothing calls: a function with no caller in the code (`chain-functions.csv` (23DEC), `chain-takes.csv` (23DEC)) and none in any trace. Each dropped function is listed in `docs/results/v0.1-dropped-functions.csv`.

Check after every family (spec 14.3 step 3):
- the tests, with the same result as phase 0;
- the sample run (decision 5) into `work/v0.1-check-<family>`, then `tools/compare_records.py` (21DEC) against the baseline: 0 differences;
- `tools/ready_counts.py` (26DEC): the same rows as the baseline;
- the five review-list copies, written from that sample run into copies of the masters, compared with the phase 1 baseline copies: 0 differences. The live files in `input/masters/not-main/` are not rewritten;
- the template compare for families the template step opens (from the phase 1 trace);
- the trace of the sample run: no deleted or merged file is opened.

One commit per family, or per function group in large families. On any difference: revert the commit, record the difference in the backlog, and do the family again.

**Test cases that import leftover versions**, handled in the family that deletes the file. Before the file is deleted, read each case and rewrite it. No case is removed.
- a case that only checks "the current code equals version N" is rewritten to run the current code on the same inputs and to check the expected result, without loading the deleted file;
- a case that also checks a behaviour of the current code is kept, and the old-version import is replaced by the single remaining file, or by the same behaviour check if that old file has no remaining single file;
- every rewritten case is listed in `docs/results/v0.1-tests-rewritten.csv`: file, test name, what it now checks.

The cases are in `phase5/test_ingredient_json_write_v15.py` (21DEC) (the uses of `ingredient_json_write_v4` (13DEC), `ingredient_json_write_v7` (14DEC), `ingredient_json_write_v13` (11DEC) as `W13v13`, `ingredient_lines_v3` (06DEC), `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC), `lexicon_v14` (12DEC) and `line_optional` (11DEC); line 192 checks that `CC__capture_body_v3_8` (06DEC) is not named, and that check stays) and in `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC) (the loads of `CC__capture_body_v3_12` (11DEC) and `CC__capture_body_v3_14c` (13DEC), and the import of `line_rules_v3` (14DEC)).

#### 2.1 Loader (`phase5/loader.py` (14DEC), `phase5/loader_v2.py` (26NOV))

- `main`, `read_pages` and `context` differ. `phase5/loader_v2.py` (26NOV) is the load step; `phase5/loader.py` (14DEC) serves the push and others.
- List the names each importer takes from `phase5/loader.py` (14DEC) (`git grep -n "from phase5.loader import\|from phase5 import loader\|loader\."`) into `docs/results/v0.1-loader-importers.csv`.
- The one file `phase5/loader.py` (14DEC) keeps the load step's `main` and `read_pages`, the other versions of `main`, `read_pages` and `context` under names that say what they do, and what the importers take. `pipeline/records.py` (21DEC) then calls `phase5.loader`. Delete `phase5/loader_v2.py` (26NOV).
- The loader's readers (`ingredient_lines_v2` (25NOV), `line_rules_v2` (22NOV), the unversioned `lines`, `phrase_scan` (21DEC), `rule_score` (22OCT), `line_heading` (06DEC), `foodname`) are merged in 2.6.

#### 2.2 Capture (`ingredient-cleanup/capture-v3/`)

- Delete `CC__capture_body_v3_8.py` (06DEC), `CC__capture_body_v3_12.py` (11DEC), `CC__capture_body_v3_14a.py` (13DEC), `CC__capture_body_v3_14c.py` (13DEC) and `helpers_ship.py` (14DEC), after rewriting every test case that loads one of them, directly or through another file. No test case is removed.
- Fold `CC__capture_v3_15.py` (14DEC) (16 lines) into `CC__capture_body_v3_15.py` (15DEC), and rename the result `capture.py`. Change `pipeline/records.py` (21DEC) (line 126), the review-files step (line 204), the writer's import (`from CC__capture_body_v3_15 import run_key, TOK, T30_KEYS, SALT_O23`, `phase5/ingredient_json_write_v15.py` (19DEC) line 48) and the tests.
- Capture imports the function line_optional from `phase5/line_optional_v15.py` (14DEC), `brand_split_v15` (14DEC), `line_heading_v15` (14DEC) and `raw_clean_v15` (19DEC); those are repointed in 2.6.

#### 2.3 Leftover pass and review files

- `leftover_pass_v15.py` (14DEC), `build_to_classify_v15.py` (14DEC), `write_headings_csv_v15.py` (14DEC) and `helpers_ship_v15.py` (14DEC) drop `_v15` (14DEC). Change `pipeline/records.py` (21DEC) (lines 127 and 204) and the tests.

#### 2.4 Line writer (`phase5/ingredient_json_write_v15.py` (19DEC))

- Delete `phase5/ingredient_json_write_v4.py` (13DEC), `_v5` (14DEC), `_v6` (14DEC), `_v7` (14DEC), `_v8` (14DEC), `_v9` (14DEC), `_v11` (14DEC), `_v12` (14DEC) and `_v13` (11DEC), after rewriting every test case that loads one of them, directly or through another file. No test case is removed.
- Rename `phase5/ingredient_json_write_v15.py` (19DEC) to `phase5/ingredient_json_write.py`. Change `pipeline/records.py` (21DEC) (line 128) and the tests.
- Delete the other leftovers whose family is the writer's: `phase5/item_amounts_v3.py` (06DEC), `phase5/item_amounts_v4.py` (07DEC), `phase5/line_state_v14.py` (12DEC), `phase5/masters_io_v14.py` (12DEC), `phase5/paths_v14.py` (12DEC), `phase5/optional_line_key.py` (11DEC), `phase5/line_optional_v14.py` (12DEC), `phase5/lines_v14.py` (13DEC), `phase5/ingredient_lines_v3.py` (06DEC), `phase5/line_rules_v3.py` (14DEC), and `phase5/line_optional.py` (11DEC) if phase 0 and phase 1 confirmed it. Before any of these files is deleted, every test case that loads it, directly or through another file, is rewritten. No test case is removed.

#### 2.5 Raw flag (`pipeline/raw_flag.py` (21DEC))

- `pipeline/raw_flag.py` (21DEC) sets `is_raw_v4_score.BIG` and `is_raw_v4_score.OUT`. Pass them as arguments to the function it calls in `is-raw-cleanup-16DEC2026/is_raw_v4_score.py` (18DEC).
- Move the functions the raw flag calls (from the phase 1 trace and `chain-takes.csv` (23DEC): `is_raw_final.step`, `is_raw_v4_score` (18DEC), `is_raw_v5_cascade` (18DEC), `is_raw_v4_extract.SKIP_CLASS` and `classes`, `is_raw_v4_methods.work`, and what they call) into `pipeline/raw_flag.py` (21DEC). Functions that the template step also calls (`is_raw_v2_measure.method_for` reads the template method) become a helper without a version in its name, in the folder of decision 2.
- The raw flag of every sample recipe stays identical (`is_raw` in `tools/compare_records.py` (21DEC)).
- Recheck `is-raw-cleanup-24NOV2026/is_raw_full.py` (25NOV) (reached) the same way.

#### 2.6 Shared recipe helpers (`phase5/`), decision 1 applies

Order inside 2.6, each a sub-step with its own check:

1. **`phase5/helper_lists.py` (12DEC) patches:** delete `apply_amount_reader`, `restore_amount_reader`, `apply_keep_in_food`, `restore_keep_in_food`, `apply_word_lists`, `restore_word_lists`, `compile_line` if nothing else calls it, and the module state they keep (`_WORD_LIST_ORIG` and the like). Their only callers were the writer versions deleted in 2.4. The phase 1 trace must show they were not called; if it shows they were, stop and report. This comes first, because the `WORDS` patch must be gone before `quantities` (25NOV) is merged.
2. **Module values:** add a fourth result file to `tools/chain_functions.py` (23DEC), `docs/results/chain-module-values.csv` (26DEC): constants, file paths and imported modules of each version, compared.
3. **Identical families** (functions the same; module values compared first; a differing value is kept under its own name and passed by the caller):
   - **`phase5/brand_split.py` (11NOV):** keep it. Repoint the capture, which imports `brand_split_v15` (14DEC). Delete `phase5/brand_split_v15.py` (14DEC).
   - **`phase5/foodname.py` (20OCT):** repoint `phase5/ingredient_lines_v15.py` (14DEC) and `phase5/lines_v15.py` (14DEC). Delete `phase5/foodname_v15.py` (14DEC).
   - **`phase5/line_heading.py` (06DEC):** repoint the capture and `phase5/ingredient_lines_v15.py` (14DEC) (which use `_v15` (14DEC)) and `phase5/ingredient_lines_v4.py` (14DEC) (which uses `_v3` (06DEC)). Delete `phase5/line_heading_v3.py` (06DEC) only after every remaining importer is gone or repointed. Those importers include the old capture bodies `CC__capture_body_v3_8.py` (06DEC), `CC__capture_body_v3_12.py` (11DEC), `CC__capture_body_v3_14a.py` (13DEC) and `CC__capture_body_v3_14c.py` (13DEC), and `phase5/ingredient_lines_v3.py` (06DEC). The capture test loads `CC__capture_body_v3_12.py` (11DEC) and `CC__capture_body_v3_14c.py` (13DEC); those cases are rewritten before those bodies are deleted. Then delete `phase5/line_heading_v15.py` (14DEC).
   - **`phase5/quantities.py` (25NOV):** repoint the writer, which uses `phase5/quantities_v15.py` (14DEC). Delete `phase5/quantities_v15.py` (14DEC).
   - **`phase5/word_sets.py`:** there is no unversioned file. Rename `phase5/word_sets_v15.py` (14DEC) to `phase5/word_sets.py`, repoint `phase5/ingredient_lines_v15.py` (14DEC) and `phase5/rule_score_v15.py` (14DEC), and handle `phase5/word_sets_v4.py` (07DEC) with its `_v4` (07DEC) users in step 4.
   - **`phase5/line_optional.py` (11DEC):** rename `phase5/line_optional_v15.py` (14DEC) to `phase5/line_optional.py` (11DEC) only after the old `phase5/line_optional.py` (11DEC) is deleted, and repoint capture and writer. If the old file remains, the v15 file keeps its name.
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
   - **`line_rules` (20OCT)** (`phase5/line_rules.py` (20OCT), `phase5/line_rules_v2.py` (22NOV), `phase5/line_rules_v15.py` (14DEC)): the functions apply and catalogue differ. Callers:
     - `phase5/line_rules_v2.py` (22NOV): `phase5/loader.py` (14DEC) (after 2.1);
     - `phase5/line_rules_v15.py` (14DEC): the writer;
     - unversioned: `food_po_rulings.py` (25NOV), `food_search.py` (25NOV), `holdout_match.py` (20OCT), `loader.py` (14DEC), `rule_score.py` (22OCT), `word_classes.py` (21OCT), `word_decisions.py` (20OCT).
   - **`lines`** (`phase5/lines.py` (25NOV), `phase5/lines_v3.py` (06DEC), `phase5/lines_v4.py` (14DEC), `phase5/lines_v15.py` (14DEC)): `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods` and `approved_foods` differ.
     - `phase5/lines_v4.py` (14DEC) is a star import of `phase5/lines_v3.py` (06DEC) plus 1 function, so the two are handled together.
     - Users left after 2.4 and step 1, from source imports (`git grep -nw` of each module name, import statements only, 25 December, finalization chat):
       - `phase5/lines_v3.py` (06DEC): `phase5/ingredient_lines_v4.py` (14DEC), `phase5/rule_score_v4.py` (07DEC), `phase5/word_sets_v4.py` (07DEC), `phase5/lines_v4.py` (14DEC), and `phase5/line_optional.py` (11DEC) (line 14) while that file remains. 2.4 deletes it only if phase 0 and phase 1 confirmed it. `compile_line` in `phase5/helper_lists.py` (12DEC) (line 192) is a further user if step 1 keeps it;
       - `phase5/lines_v4.py` (14DEC): no pipeline file. Its only users outside the tests are the functions deleted in step 1 and the writer v7 deleted in 2.4;
       - `phase5/test_ingredient_json_write_v15.py` (21DEC) imports files of the v4 set inside two tests (lines 385 and 504). Both cases are rewritten by the phase 2 test rule before any file of the set is deleted. No test case is removed.
     - The v4 set is `phase5/ingredient_lines_v4.py` (14DEC), `phase5/lines_v3.py` (06DEC), `phase5/lines_v4.py` (14DEC), `phase5/rule_score_v4.py` (07DEC), `phase5/word_sets_v4.py` (07DEC), `phase5/phrase_scan_v3.py` (06DEC) and `phase5/line_heading_v3.py` (06DEC). It goes as leftover files, with the deletion go, instead of being merged, only if the phase 1 trace shows none of the seven opened by a pipeline step, and no remaining file outside the set imports one of them. While the `phase5/line_optional.py` (11DEC) that imports `phase5.lines_v3` remains, `phase5/lines_v3.py` (06DEC) stays.
     - `load_phrases` opens `state/phase4.db` for writing. v0.1 keeps that behaviour and records it.
   - **`ingredient_lines` (14DEC)** (`phase5/ingredient_lines.py` (14DEC), `phase5/ingredient_lines_v2.py` (25NOV), `phase5/ingredient_lines_v4.py` (14DEC), `phase5/ingredient_lines_v15.py` (14DEC)): 14 functions differ (5.2). This is the largest family. One commit per two or three functions, each with its own sample compare. `extract`, `line_amount`, `_units` and `amount_shape` decide amounts; they come first, and each also gets the template compare.
5. **Remaining `_v15` (14DEC) files:** `phase5/paths_v15.py` (14DEC), `phase5/masters_io_v15.py` (14DEC), `phase5/line_state_v15.py` (15DEC), `phase5/item_amounts_v15.py` (14DEC), `phase5/optional_line_key_v15.py` (14DEC) and `phase5/raw_clean_v15.py` (19DEC) drop `_v15` (14DEC) only after the unversioned file of that name is gone. `phase5/optional_line_key.py` (11DEC) is still imported by the align report that the end-to-end test loads; that test is rewritten before the old file is deleted. If an unversioned file remains, the v15 file keeps its name. `phase5/raw_clean.py` (19DEC) imports `phase5/raw_clean_v15.py` (19DEC); merge the two.
6. **Shared helpers under decision 1A:** `phase5/helper_lists.py` (12DEC), `phase5/masters_io.py`, `phase5/paths.py`, and the optional-line key file (the names after step 5) stay single files.

PO validation at the end of 2.6: the PO reads `docs/flow-map/differing-behaviours.md`. For each place where two steps treat a line differently, it shows both results on a real line. It is the list of v1 decisions (which behaviour wins), and none of them is decided in v0.1.

#### 2.7 Template lane (`phase4/`)

1. **`phase4/cc-headless/cc_loop_v2.py` (07DEC):** it replaces `cc_loop.candidates` and differs in `main` and `candidates`. Merge it into `phase4/cc-headless/cc_loop.py` (03NOV), with the v2 behaviour selected by an argument. In `pipeline/templates.py` (13DEC), `LEARN` points to `phase4/cc-headless/cc_loop.py` (03NOV) with that argument; `PY` stays `/usr/bin/python3`. Repoint `pipeline/templates_probe.py` (08DEC), and delete `phase4/cc-headless/cc_loop_v2.py` (07DEC).
2. **`pipeline/templates_probe.py` (08DEC):** it sets `cc_loop.ROOT`, `cc_loop.STATE`, `remeasure_loop.ROOT` and `remeasure_loop.STATE`. Give the functions it calls `root` and `state` arguments instead, and pass them.
3. **`phase4/cc-headless/fix_round.py` (21OCT):** it sets `cc_loop.FIX_SINCE`. Make it an argument.
4. **Page reader:** create `phase4/page_reader.py` with `Page`, `_t`, `_line_text`, `_name`, `box_holding_lines`, `repeated_lines` and `BULLET`, moved from `phase4/qwen_tools.py` (09OCT) unchanged. Repoint `phase4/sites_run.py` (11OCT), `phase4/line_rows.py` (10OCT), `phase4/title_heads.py` (09OCT) and `phase4/working_set.py` (10OCT).
   - `_fn` and `TOOLS` are tool descriptions for the model. `phase4/title_heads.py` (09OCT) imports `_fn` and builds `TOOL`; `phase4/sites_run.py` (11OCT) imports `TOOLS` and `_fn`. The phase 1 template trace shows whether the template path calls them. If it does, they move with the page reader. If not, they go with the model run.
5. **Template run out of `sites_run.py` (11OCT):** create `phase4/templates_apply.py` with what `phase4/working_set.py` (10OCT) takes from `phase4/sites_run.py` (11OCT): `QWEN_PAGES` (renamed to what it holds, a page count), `apply_template`, `learn_order`, `norm`, `prior_templates`, `recipe_path`, `sig`, `sig_hits`, `text_of`, and the functions they call. Repoint `phase4/working_set.py` (10OCT) and the other importers.
6. `sites_run.main` and its prompt (`QWEN_SYSTEM`, `render`) stay in `phase4/sites_run.py` (11OCT), which then no pipeline command loads: confirm with `tools/chain_inventory.py` (23DEC) and the trace.
7. **Delete**, with the PO deletion go (decision 7): `phase4/sites_run.py` (11OCT), `phase4/gold_exam.py` (09OCT), `phase4/gold_set.py` (08OCT), `phase4/qwen_examples.py` (09OCT) and `phase4/qwen_tools.py` (09OCT). No tracked test imports those files (`git grep`, 25 December). The docstring of `phase4/qwen_examples.py` (09OCT) names `phase4/tests/test_qwen_examples_lines.py`; that path does not exist (`ls`, 25 December). No test file is deleted with them. `phase4/title_heads.py` (09OCT), `phase4/line_rows.py` (10OCT) and `phase4/compare.py` (07OCT) go only if the template trace shows them unused.
8. Check: the full test suite, the template compare on 3,000 pages with `/usr/bin/python3` (0 differences), and the sample compare.

#### 2.8 Download lane

- Rename `fetch/overnight_capture_v2.py` (05DEC) to a name without a version. `git grep -n overnight_capture_v2`, 25 December (finalization chat), finds the files below, besides the plan documents. The rename changes every live path, process check and start list, not only the import. The grep is run again before the rename.
  - Code that uses the name when it runs:
    - `pipeline/plain.py` (08DEC): line 29 (the import), lines 144 and 145 (the pattern that finds a running download, so that two do not write at once);
    - `pipeline/run.py` (08DEC): line 601 (error message);
    - `fetch/overnight_capture_v2.py` (05DEC) itself: lines 328 and 399 (log lines);
    - `tools/used_files.py` (21DEC): line 14 (`START` list);
    - `pipeline/__main__.py` (09DEC): line 299 (help text).
  - Comments and docstrings: `pipeline/plain.py` (08DEC) lines 3, 10 and 161; `pipeline/run.py` (08DEC) lines 19, 33, 59, 90 and 538; `pipeline/register.py` (09DEC) lines 4 and 28; `pipeline/fetch.py` (05DEC) line 24; `pipeline/upload.py` (08DEC) lines 4 and 28; `fetch/overnight_capture_v2.py` (05DEC) lines 12 and 15.
  - Tests: `pipeline/tests/test_pipeline_ship5.py` (08DEC) lines 33, 275, 279, 281, 292, 294 and 500; `pipeline/tests/test_pipeline_ship5b.py` (08DEC) line 29; `pipeline/tests/test_pipeline_ship5e.py` (13DEC) line 145; `pipeline/tests/test_pipeline_ship5f.py` (13DEC) line 153; `pipeline/tests/test_pipeline_ship5g.py` (13DEC) line 375. Several are lists of files that must not change; each is read before it is edited.
  - Guide: `pipeline/README.md` (14DEC), 18 lines (38, 59, 66, 76, 81, 91, 97, 202, 614, 672, 676, 847, 855, 857, 896, 908, 933 and 939). Lines that give a command are changed; lines that record past work keep the old name.
  - Written by programs, or a record of the copy: `docs/port/used-files.csv` (21DEC) and `docs/results/version-chains.csv` (23DEC) are written again by their tools; `docs/port/db-access.csv` (21DEC), `docs/port/manifest.csv` (22DEC) and `docs/port/missing-files.csv` (21DEC) record the copy of 21 December and are not edited.
- Check: the tests and the download check compare on 3,000 pages with `venv/bin/python` (0 differences).

### 7.3 Phase 3: folder layout (needs decisions 1, 2 and 12)

1. Write `tools/layout_plan.py`, which writes `docs/results/v0.1-layout-plan.csv` (old path, new path, reason) from the phase 1 trace and decision 2. The PO approves the list.
2. Move the files with `git mv`, one lane per commit. Change imports, script paths in `pipeline/`, the `sys.path` lines of scripts, and the tests.
3. Check after each lane (go of decision 12): the tests, the sample compare, ready counts, and for that lane the template compare (`/usr/bin/python3`) or the download check compare (`venv/bin/python`).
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

### 7.5 Phase 5: layout check (needs the run go, decision 13)

1. `tools/chain_inventory.py` (23DEC): no family with more than one reached file, 0 patches in reached files.
2. A short traced sample run (the first 3,500 addresses, one part) with `--trace`: no deleted or old version file is opened.
3. Record `docs/results/v0.1-layout-check.csv`, and commit.

### 7.6 Phase 6: full check (needs the run go, decision 9)

1. `tools/full_check.py work/v0.1-full --parts 8`, without `--merge`: its `differences.csv` equals the phase 1 v0 full check (empty, if the v0 run was empty).
2. The sample run with v0.1, then `tools/compare_records.py` (21DEC) and `tools/ready_counts.py` (26DEC) against the baseline: 0 differences, same rows.
3. The review lists: write the five sample review-list copies from the v0.1 sample run, and compare them with the phase 1 baseline copies: 0 differences. The live files in `input/masters/not-main/` are not rewritten.
4. The download check compare on 3,000 pages, with `venv/bin/python`: 0 differences.
5. The template compare on 3,000 pages, with `/usr/bin/python3`: 0 differences.
6. The tests: the phase 0 result. No test case is removed.
7. Record `docs/results/v0.1-full-check.csv`, and commit.

PO validation: none. The results are reported in chat.

### 7.7 Phase 7: clean up

1. Correct the `START` list in `tools/used_files.py` (21DEC), then run it to write `docs/port/used-files.csv` (21DEC) again.
   - `phase5/build_to_classify_v15.py` is in the list and does not exist (`ls`, 25 December). Remove it. The real file, `ingredient-cleanup/capture-v3/build_to_classify_v15.py` (14DEC), is already in the list.
   - Change every entry that v0.1 renamed or moved, for example the `_v15` files, `phase4/cc-headless/cc_loop_v2.py` (07DEC) and `fetch/overnight_capture_v2.py` (05DEC).
   - The program skips an entry that does not exist without saying so. Before the run, check that every entry exists.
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
4. **Flow map refreshed (needs the run go, decision 14):** run the phase 0a trace again on the same lines with the final code. The traced line results must equal those of phase 0a. Update the diagrams and rule lists in `docs/flow-map/` with the new file and function names; its check shows 0 rows. Each flow-map node links to its function in `docs/code-map/`.
5. Commit. The PO reviews both maps. Marks are acted on as in any PO review: none is dropped, and open ones are listed.

### 7.9 Phase 9: record and close

1. Record v0.1 in this repository, in a file named when this phase starts: what ran, the results, the deviations (section 3.3), the v1 decision list.
2. Make a local tag `v0.1`. The PO pushes.
3. Update the backlog: #652 (unreached Python files done; unused data files remain), #654.
4. Report in chat.

## 8. Where the PO validates

The PO validates product content only. Compares, baselines and test counts are engineering evidence: they are reported in chat and recorded, and the PO is not asked to read them.

- **Phase 0a, the flow map:** does each operation, and the order of operations, do what the product needs? Marks become v1 backlog items; v0.1 ships today's behaviour.
- **Phase 1, only if the v0 full check shows differences:** the stored recipes already differ from a fresh v0 rebuild; the PO already accepted "the same differences as v0" as the full-check bar, and still sees the v0 differences before phase 2.
- **Phase 1 and after each family, the sample review-list copies:** the PO can open those five lists and mark them.
- **Phase 2.6, the differing behaviours:** two steps treat the same line differently; real example lines show both results. This is the input for v1 decisions.
- **Phase 3, the layout list** (decision 2) and **phase 4, the unreached-file list** (decision 8).
- **Phase 8, the file and function map and the refreshed flow map.**
- **Goes:** the run goes (decisions 3, 4, 5, 9, 12, 13 and 14) and the deletion goes (decisions 6, 7 and 8).
- **Section 3.3:** the changes from spec section 14. The walkthrough of 25 December decided those changes, except the standing phase 2 go.

## 9. Risks and how they are handled

- **A merge changes a result.** The sample compare after every family catches it, and the full check at the end catches what the sample misses. On any difference: revert the commit, record the difference in the backlog, and do the family again.
- **A file loaded under a built name is missed by the inventory.** The open-file trace lists every file actually opened, in every traced run.
- **The trace itself changes a result.** Phase 1 runs the sample with and without the trace and compares them.
- **Untraced commands** (download, push, template learn and apply) may use files no traced run opens. Such files are not deleted on the trace alone; their tests run under the trace, and the code reading stays the evidence for them.
- **A rewritten test case loses a behaviour check.** Each case that loads a file about to be deleted is read and rewritten before that deletion. The rewritten case still checks the current code. No case is removed.
- **The sample does not cover a behaviour.** It is kept anyway; nothing is merged because the sample shows no difference.
- **Stored recipes already differ from a fresh v0 rebuild.** The v0 full check in phase 1 shows it before any change.
- **Interpreter differences.** Template runs use `/usr/bin/python3`, and download-check runs use `venv/bin/python`, on both sides of every compare.
- **The baseline is lost.** It is copied to the place of decision 11 with a committed manifest.
- **Concurrent PO edits** to this file, the review doc or `CLAUDE.md` (23DEC). Read before each edit, use targeted edits, and commit right away.
- **Disk:** check free space with `df -h` before phases 1 and 6. The full check writes large part folders, and `tools/full_check.py` (21DEC) stops before a round when less than 12 GB is free (lines 37 to 39).

## 10. Paste text for the new chat

```
Start the v0.1 build in /Users/laura/GitHub-mini2025/recipe-pipeline. Plan: CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md in the repo root. Read it fully first.

Condition: the plan must hold points 14, 15, 16 and 17. Point 17 lists the PO decisions of 25 December and the gaps that remain. If any of those points is missing, stop, report that, and start nothing.

Then read CLAUDE.md, docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md, and the spec: /Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md section 14.

Do phase 0 only: start state, inventory fix, open-file trace, ready counts, compare commands, test baseline, flow-map tools. Phase 0 needs no run go. Report, then stop.

A later phase starts only when the PO has answered the remaining open decisions and given the goes that the phase names (section 4). A recommendation or a proposal in the plan is not a PO answer. Section 3.3 records the PO decisions of 25 December. The standing phase 2 go is still open.
```

## 11. Changes from v1 of this plan

- Phase order follows spec 14.3 step 2 (one family at a time, in run order: loader, capture, leftover pass, line writer, raw flag, shared helpers), plus the template and download lanes. v1 grouped by kind of change and put the loader last.
- Phase 0 builds the missing tools before any run: inventory fix, open-file trace, ready counts, compare commands checked.
- The baseline adds an untraced repeat run, a v0 full check, traces of every command in dry or status mode, a traced test run, and a durable copy.
- New phases: folder layout (3), unreached files (4), layout check (5). The file and function map returns to the full spec scope under `docs/code-map/` (8).
- The goal defines step and helper; capture becomes one file; the raw flag becomes one step file.
- New decisions: folder layout, run goes for the compares of phases 2, 3, 5 and 8, deletion go for unreached files, where the baseline is kept. Decision 1 now carries a recommendation.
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
  - no command for ready, held, pushable → `tools/ready_counts.py` (26DEC);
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
- **11.9, business rules:** line selection script → `tools/flow_map_lines.py` (26DEC); rulings beyond code comments → phase 0a step 5; helpers in the check → `08-shared-helpers.md`; review, not correction → phase 0a; whole-repository annotation → phase 8.
- **11.10, standalone pipeline:** the backlog moves in v0.2 (spec section 15); folder layout, unreached files, raw-flag files, template learn path → decision 2, phases 3, 4, 2.5 and 2.7.
- **11.11, corrections before build:** each one is covered by the entries above.

## 13. Cursor review of this v2 plan (23 December 2026)

This review was asked for before any v0.1 build. Every statement below names the check that produced it. A point that was not run is named as not run. An inference is labelled as one, with the test that would settle it. No v0.1 code change, deletion, or corpus run was made for this review.

The question put to the review: whether this v2 plan is a complete, checkable plan for a behaviour-preserving refactor of the v0 pipeline, with dead-code removal, consolidation, golden-master testing and business-rule extraction, and whether it answers the Cursor review of 23 December in `CC-PROMPT-v0.1-HANDOVER-23DEC2026.md` (23DEC).

### 13.1 Verdict

The class of work is still the right one: freeze today's results, remove unused copies, keep every differing behaviour that a current caller still uses, and compare against a saved baseline. This v2 file is a better plan than the first handover. It drops the `--by-key` flag, names a new open-file trace, plans an inventory fix, names the `NON-LATIN.csv` write, adds layout and unreached-file phases, and lists six proposed changes from spec section 14.

It is not yet a plan that can be carried out as written. Several commands still do not match the tools on disk. The new tools it names do not exist. Several "who loads it" claims are still taken from the inventory that this same file says is wrong. Corpus runs in later phases have no named go. The PO decisions the spec asked for are still open. Until those are corrected, a later "0 differences" result would not prove what this file says it proves.

The three blockers of the first review are answered on paper. They are not answered on disk. Phase 0 is the place this file puts that work. Phase 0 as written still fails at the `--help` step, and the ready-count tool as specified cannot call `ready`.

### 13.2 What this plan gets right

- v0.1 is still specified as a layout change with no result change. That matches `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md` section 14, and it matches the rule that a known defect is not fixed in v0.1.
- Keeping each differing behaviour for the caller that uses it today is required if results must stay the same. Choosing one version for every caller would be a v1 decision. Phase 2.6 states that, and it refuses to merge merely because the sample shows no difference.
- A sample compare after each family, then a full check, is the right shape of golden-master testing, once the compare tools, the ready-count tool and the baseline are real.
- A flow map built from code and from a traced run, for PO review of operations and order, is the right place to extract business rules. The spec's later annotation of every file and function is planned as phase 8, under `docs/code-map/`.
- Shared helpers as one imported file (decision 1A) is recommended, with a reason. The spec asked what is best practice. This file answers it and still leaves the choice to the PO.
- Folder layout is proposed, with a PO-approved path list before any move. The spec asked whether the inherited directories can go.
- Unreached Python files are brought into v0.1 (phase 4). Unused data files stay with #652.
- Capture is planned as one file. The raw-flag functions are planned to move into the raw-flag step file. Versioned single files `fetch/overnight_capture_v2.py` (05DEC) and the `is_raw_v*` files are named for rename or fold.
- The quantities merge is placed after removal of the `WORDS` patch. That order was reversed in the first plan.
- Template runs are named with `/usr/bin/python3`. Spec 12.3 records that template output differs between 3.9 and 3.13.
- `--dry` is no longer described as writing nothing. Capture's `NON-LATIN.csv` write and `load_phrases` on `state/phase4.db` are named.
- The 13-minute sample-run figure of the first plan is gone. This file says the run time is measured in phase 1.
- Spec section 14 is named as the PO text until the PO accepts each listed change.

### 13.3 Start state checked on 23 December, this review

- `git status -sb`: `main` is ahead of `origin/main` by 9 commits. HEAD is `6011b13` (`git status -sb` and `git log -1`, this review). At the first check of this review the working tree was clean. After this review was written, the same command shows this file modified. This file's section 0 says `CLAUDE.md` (23DEC) had an uncommitted PO wording change. That sentence was true of the first Cursor review. Commit `6011b13` is that wording change. Phase 0 still asks for `git status` and `git log` and to record the state as found. The "known start state" paragraph is stale.
- The history bundle `/Users/laura/GitHub-mini2025/recipe-pipeline-before-history-clean-23DEC2026.bundle` exists (`test -f`).
- `.claude` does not exist in this repository. The memory folder `/Users/laura/.claude/projects/-Users-laura-GitHub-mini2025-recipe-pipeline/memory` does not exist (`test -d`). This file says both. `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC) still says the new memory folder is empty. Missing and empty are not the same check.
- `venv/bin/python` is Python 3.13.7. `/usr/bin/python3` is Python 3.9.6. `pipeline/templates.py` (13DEC) `PY` is `/usr/bin/python3`. `pipeline/templates_cmd.py` (13DEC) starts `pipeline/templates_probe.py` (08DEC) with that same `PY`. This file names both interpreters. That matches the code.
- Address files: `docs/results/sample-29225-addresses.txt` (22DEC) has 29,225 non-empty lines; `docs/results/template-sample-3000-addresses.txt` (22DEC) has 3,000; `docs/results/gate-sample-3000-pages.txt` (22DEC) has 3,000, and its first line is a URL, a tab, and a `mirror/new/...` path (line count, this review). `tools/gate_sample.py` (22DEC) splits each line on a tab. This file's phase 0 step 7 matches those counts.
- `docs/results/v15-code-vs-v0-29225-counts.csv` (22DEC): 29,225 addresses asked, 28,311 recipes made on both sides. This file's acceptance speaks of the 29,225-address sample and 28,311 recipes. That matches the file. Spec 12.3 records the same 28,311.
- Inventory CSVs, recounted from the files on disk: 384 tracked Python rows in `docs/results/version-chains.csv` (23DEC); 23 families with more than one file; 44 reached files in those families, 12,728 lines; leftover files in those families with reached = no: 26 files, 10,506 lines; 38 patches in reached files; `docs/results/chain-function-diffs.csv` (23DEC) has 29 names that differ and 60 that are the same. Those headline counts match this file and the spec. The 26 leftover paths match the list in 5.1. Unreached rows: 190. Unreached rows whose path is a test by the name rule used here (`tests/`, `/test`, or file name starting with `test_`): 87. Unreached non-test: 103. That matches the 103 in phase 4. The name rule is a reading of paths, not a run of a saved unreached-file script. `tools/unreached_files.py` does not exist.
- Reached-file counts by folder, from `docs/results/version-chains.csv` (23DEC): `phase5` 72, `pipeline` 25, `phase4` 22, `is-raw-cleanup-16DEC2026` 14, `phase4/cc-headless` 10, `common` (20OCT) 9, `phase3` 9, `crawl` 8, `phase4/cc-templates` 8, `fetch` 6, `ingredient-cleanup/capture-v3` 6, `discovery` 3, `is-raw-cleanup-24NOV2026` 1, `phase4/tests/count-ingredients-lines` 1. Those match decision 2.
- `docs/results/runtime-patches.csv` (23DEC): 28 reached patches in `phase5/helper_lists.py` (12DEC), 4 in `pipeline/templates_probe.py` (08DEC), 2 in `pipeline/raw_flag.py` (21DEC), 2 in `phase5/holdout_match.py` (20OCT), 1 in `phase4/cc-headless/fix_round.py` (21OCT), 1 in `phase4/cc-headless/cc_loop_v2.py` (07DEC). That matches 5.3. Read of the source: `pipeline/raw_flag.py` (21DEC) line 41 sets `score.BIG` and `score.OUT`; `phase4/cc-headless/cc_loop_v2.py` (07DEC) line 114 sets `cl.candidates`; `phase5/holdout_match.py` (20OCT) lines 41 and 43 set `phrase_scan.ROOT` and `phrase_scan.index`; `phase4/cc-headless/fix_round.py` (21OCT) line 49 sets `L.FIX_SINCE`; `pipeline/templates_probe.py` (08DEC) lines 32 to 34 set `ROOT` and `STATE`.
- `git grep` of `apply_amount_reader`, `apply_keep_in_food` and `apply_word_lists`: the only callers in pipeline files are `phase5/ingredient_json_write_v8.py` (14DEC), `_v9.py` (14DEC) and `_v11.py` (14DEC). No test file calls them. `compile_line(` is found in `phase5/helper_lists.py` (12DEC) itself. `apply_amount_reader` imports the v4 modules inside the function. The inference that today's runs never call them is still an inference until a real call trace exists. `phase5/test_ingredient_json_write_v15.py` (21DEC) `test_v14_amount_path_imports_no_old_amount_module` asserts that the writer amount path does not load `lines_v3` (06DEC), `ingredient_lines_v4` (14DEC) and the other v3/v4 modules. That test is evidence for the writer amount path only.
- `phase5/lines.py` (25NOV) `load_phrases` opens `state/phase4.db` (`DB = ROOT / "state" / "phase4.db"`) and runs `CREATE TABLE IF NOT EXISTS phrase_memory`. A read-only query of `state/phase4.db` found table `phrase_memory`. The docstring of `phase5/lines.py` (25NOV) says it never writes `phrase_memory`. The code writes. This file notes the write.
- `CC__capture_body_v3_15.py` (15DEC) lines 2111 to 2116 rewrite `NON-LATIN.csv` in the run folder and, if the helper folder exists, in `input/masters/helper-files/`. This file names that write. `wc -l`: `CC__capture_v3_15.py` (14DEC) 16 lines, `CC__capture_body_v3_15.py` (15DEC) 2,173 lines. This file's 3.1 matches `wc -l`. The inventory line counts are one higher, as section 5 says.
- `pipeline/records.py` (21DEC) steps per part are load (`phase5.loader_v2`), `reviewed_languages`, capture, leftover pass, line writer, raw flag. Capture, leftover pass and the line writer are started with `-I`. `reviewed_languages` copies a reviewed non-English label from live `state/phase5.db`. `phase5.loader_v2` calls `phase5.recipe_language.label_for`. `phase5/recipe_language.py` (25NOV) imports `phase3.recipe_lang`, not `recipe-language/lexicon.py` (26NOV). `docs/results/version-chains.csv` (23DEC) marks both lexicon files and `recipe-language/recipe_language_id.py` (22NOV) as not reached. This file's caution before deleting the lexicon files is right.
- `phase5/loader_v2.py` (26NOV) writes `recipes`, `recipe_processing` and `load_skip` into the part database. `phase5.push_supabase.ready` joins `recipes` to `recipe_processing`. A dry sample part database can therefore be passed to `ready` for the content holds. Whether a dry part database has `pushed` or `push_dead` was not queried: no v0.1 part folder exists. `ready` skips a URL only when those tables exist.
- Capture tests, run in this review as `venv/bin/python -I` on each of the four files: each printed `fails 0`. Those scripts do not print a pytest passed count. `input/masters/helper-files/NON-LATIN.csv` mtime stayed 22 December 17:28 after those tests (`stat`).
- Full pytest command named in 6.1, rerun in this review with `all` permissions: 1 failed, 1,276 passed, 9 skipped, in 141.12s. The failure is `tests/test_fetch.py::test_live_t2_render_and_screenshot`: Playwright looked for Chromium under `PLAYWRIGHT_BROWSERS_PATH`, which in this session was `/var/folders/.../cursor-sandbox-cache/.../playwright/chromium_headless_shell-1228/...`, and the executable was missing. `docs/results/test-log-22DEC2026.txt` (22DEC) records 1,277 passed and 9 skipped. This file labels the 23 December Cursor failure as an environment failure until phase 0 reruns the suite in the Claude Code terminal. That label is still required. The 1,277 figure is not a current measured baseline.
- Backlog cache `/Users/laura/GitHub-mini2025/recipe-global-database/backlog-issues/BACKLOG.csv`: #641, #650, #651, #652, #653, #654, #655 and #656 exist and are in Backlog. Titles of #641, #650, #651, #652, #653 and #654 match the subjects named in this file. Spec section 13 lists #641, #650 and #651 as v1 work. #655 is the first-plan blockers and this v2 file. #656 is the open PO decisions. After this review, `python3 -I tools/backlog_sync.py pull` refreshed the cache, and a comment was posted on #655 and on #656.
- No `docs/results/v0.1-*` file exists. No `work/v0.1-baseline` folder exists. No `docs/flow-map/` or `docs/code-map/` folder exists. Spec 12.3's v15-versus-v0 check is not a v0.1 baseline.
- `phase5/masters_io.py`, `phase5/paths.py` and `phase5/word_sets.py` do not exist (`ls`). This file plans to create those names in phase 2.6 by dropping `_v15`. That is a plan, not a claim that the files exist today.
- `git ls-files` of the two raw-flag folders: 14 Python files in `is-raw-cleanup-16DEC2026/` and 1 in `is-raw-cleanup-24NOV2026/`. All 15 are reached in `docs/results/version-chains.csv` (23DEC). This file says "about 15 `is_raw_*` files in two dated folders, all reached". The count 15 is exact. One of the 15 is `is_raw_final.py` (18DEC), whose name is not `is_raw_*`.
- `README.md` (21DEC) still says the pipeline was "copied without a change in behaviour". Phase 7 plans to remove that sentence. `pipeline/README.md` (14DEC) lines 744, 780 and 819 still `cd` to `recipe-global-database`. Phase 7 names those lines. Read of those lines: true.

### 13.4 Claims in this file that the checks do not support

- Opening sentence: "Every point of that plan is kept here, and every point of the review is answered in the place it concerns." The first plan's `--by-key` command, `TRACE_FILES` as the open-file list, 1,277 as the test baseline, and capture as two files are not kept. Several review points are mapped in section 12 and are not yet true of the tools or of the remaining claims below. A mapping is not a correction.
- Section 0 start state: `CLAUDE.md` (23DEC) uncommitted. False of the tree at this review, as 13.3 says.
- 5.1 pending: the unversioned `phase5/line_optional.py` (11DEC) "is imported only by `phase5/test_ingredient_json_write_v15.py` (21DEC) and the leftover `phase5/ingredient_json_write_v13.py` (11DEC)". `git grep` of `from phase5.line_optional import` also finds `ingredient-cleanup/capture-v3/CC__capture_body_v3_12.py` (11DEC) line 52 and `ingredient-cleanup/capture-v3/optional_align_report_v3_12.py` (11DEC) line 25. Capture v3_15 line 103 and writer v15 line 46 import the function from `phase5.line_optional_v15`. `docs/results/chain-takes.csv` (23DEC) records those two v15 takes. `docs/results/version-chains.csv` (23DEC) still marks `phase5/line_optional.py` (11DEC) reached. `docs/results/version-families.csv` (23DEC) still lists `phase5/line_optional` as a family with 2 reached files. The unversioned file's own docstring says it is not wired into capture, leftover pass or writer. The leftover capture body and the leftover align report are extra importers the plan does not name. Deleting `line_optional.py` (11DEC) still requires those two files, or their imports, to be handled. The leftover capture body is already on the deletion list. The align report is not.
- 5.1 writer test: the test "imports `ingredient_json_write_v4` (13DEC), `ingredient_json_write_v7` (14DEC), `ingredient_json_write_v13` (11DEC), `ingredient_lines_v3` (06DEC), `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC), `lexicon_v14` (12DEC) and `line_optional` (11DEC), and names `CC__capture_body_v3_8` (06DEC) and `CC__capture_body_v3_12` (11DEC)". Read of `phase5/test_ingredient_json_write_v15.py` (21DEC): it imports `ingredient_json_write_v4` (13DEC), `_v7` (14DEC), `_v13` (11DEC), `line_optional` (11DEC), and, inside tests, `ingredient_lines_v3` (06DEC) and `CC__capture_body_v3_8` (06DEC) (`from CC__capture_body_v3_8 import load_masters`). `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC) and `lexicon_v14` (12DEC) appear as strings in assertions and in the `V14_LIVE` list, not as imports. `CC__capture_body_v3_12` (11DEC) appears in a comment. `CC__capture_body_v3_8` (06DEC) is imported, not only named. The later phase 2 paragraph is closer: it speaks of "uses" and of line 192's check that the writer source does not name `CC__capture_body_v3_8` (06DEC). The 5.1 import list is still wrong.
- 5.2 `ingredient_lines` (14DEC) unversioned callers: "the unversioned file by `phase5/loader.py` (14DEC), `rule_score.py` (22OCT), `holdout_match.py` (20OCT), `food_counts.py` (20OCT), `s2_phrases.py` (04SEP) and `word_decisions.py` (20OCT)". `git grep` of imports of `phase5.ingredient_lines` finds `loader.py` (14DEC), `food_counts.py` (20OCT), `holdout_match.py` (20OCT), `rule_score.py` (22OCT) and `word_decisions.py` (20OCT). `phase3/s2_phrases.py` (04SEP) line 32 is `from phase3.s2_food_match import ingredient_lines, load_foods`. That is a function of `phase3.s2_food_match`, not the module `phase5.ingredient_lines`. `docs/results/version-chains.csv` (23DEC) lists `ingredient_lines` (14DEC) among the imports of `phase3/s2_phrases.py` (04SEP). That is the same inventory error as `line_optional` (11DEC): an imported name that matches a module stem. This file says every "who loads it" claim is checked against `chain-takes.csv` (23DEC). For `s2_phrases` (04SEP) that check was not done, or it was done and the false caller was kept. `chain-takes.csv` (23DEC) has no row for `phase3/s2_phrases.py` (04SEP) in the search of this review.
- 5.2 `lines` unversioned: "the unversioned file by the loader set and 12 more files". "Loader set" and "12 more" are not defined. `docs/results/version-chains.csv` (23DEC) lists many files whose imports column contains `lines`, including `phase4/extract_all.py` (25NOV), `phase4/cc-templates/checks.py` (08NOV), `phase4/colon_test.py` (25SEP) and `phase4/ld_mismatch.py` (18NOV). Those four import `phase4.lines`, not `phase5.lines` (read of those files). The inventory stem `lines` matches both `phase4/lines.py` (18NOV) and `phase5/lines.py` (25NOV). A caller list taken from that column is not a list of users of `phase5/lines.py` (25NOV). This file does not say that.
- 5.2 line_rules function name apply is stamped (08NOV). `tools/date_stamp_doc.py` (23DEC) dates a backtick name that is a tracked module stem. `phase4/cc-templates/apply.py` (08NOV) exists, so the function name apply received that file's date. The same happened to the checks function or module stem, to the pipeline command po, and to template apply in phase 1 step 7. Those dates are not dates of the functions or of the po command.
- 6.3 full check: writes `OUT_DIR/differences.csv` and `OUT_DIR/rounds.csv`. The docstring of `tools/full_check.py` (21DEC) says `rounds.csv`. The code writes `OUT_DIR/round-{k}.json` and, at the end, `OUT_DIR/totals.csv`. `git grep rounds.csv` finds only the docstring and this plan. A compare of `rounds.csv` would look for a file the tool does not write.
- 6.3 ready counts: `tools/ready_counts.py WORK OUT.csv` calls `phase5.push_supabase.ready`, "which is read-only on its database". Read of `ready`: the signature is `ready(db, target, domains=None)`. `tools/ready_compare.py` (21DEC) already calls `p.ready(old, sys.argv[2])` and `p.ready(new, sys.argv[2])`, so it takes a target. This plan's new command has no target. `ready` reads `recipes`, `recipe_processing` (`template_fields` unread), `language`, `lines_total`, `lines_heading`, `lines_approved`, and, when those tables exist, `pushed` and `push_dead` for that target. `tools/compare_records.py` (21DEC) compares `recipes` columns and ingredient-line keys. It does not open `recipe_processing`. Phase 0 step 4 says: if `ready` reads only columns that `compare_records` (21DEC) compares, equal columns imply equal ready status. That condition is false. Equal recipe columns do not imply equal ready lists, because `ready` also reads `recipe_processing.template_fields`. This file does not name `tools/ready_compare.py` (21DEC), which already writes ready counts and held reasons for `state/phase5.db` against an original database.
- 6.3 start clone: "made by `tools/v15_code_copy.py` (22DEC)'s method: `git clone --no-local`". `tools/v15_code_copy.py` (22DEC) does not clone this repository. It `git archive`s `recipe-global-database` HEAD, applies path edits, and links `state`, `mirror`, `input`, `venv`, `reports` and `tools`. The six link names in this file match that script. The clone commands are a different method. `tools/code_compare.py` (22DEC) accepts a fresh clone or an older commit of this repository. The links are still required for a clone to read this repository's databases and pages. That part is right.
- 6.3 open-file trace: the existing `tools/trace/sitecustomize.py` (21DEC) and `tools/trace_report.py` (21DEC) list only missing paths and paths outside this repository. Read of both files: true. `-I` ignores `PYTHONPATH`. Capture starts with `-I` in `pipeline/records.py` (21DEC). This file is right that the existing trace cannot show which files a step opens. The replacement tools `tools/trace/run_traced.py` (26DEC) and `tools/trace/trace_files.py` (26DEC) do not exist (`ls tools/trace/`).
- Phase 0 step 3: `run_traced.py` (26DEC) "keeps the `-I` behaviour: the script's folder first on `sys.path`, no user site folder". `python -I` also ignores `PYTHONPATH` and other `PYTHON*` environment variables, and implies `-E` and `-s`. This file names two parts of `-I` and not the rest. Whether the new tool will match `-I` cannot be checked: the tool does not exist.
- Phase 0 step 3: audit hook for the `import` event. A one-line import under a hook in this review raised the `import` event on Python 3.9.6 and on 3.13.7. That shows the event exists. It does not show that a future tracer will record module files.
- Phase 0 step 5: run `--help` of `tools/compare_records.py` (21DEC), `tools/full_check.py` (21DEC), `tools/code_compare.py` (22DEC), `tools/review_lists_compare.py` (22DEC), `tools/extract_sample.py` (21DEC), `tools/gate_sample.py` (22DEC) and `tools/jsonl_compare.py` (22DEC). This review ran those seven. `compare_records.py --help`, `full_check.py --help` and `code_compare.py --help` exit 0. `review_lists_compare.py --help` raises `IndexError`. `extract_sample.py --help` raises `FileNotFoundError` for a file named `--help`. `gate_sample.py --help` does the same. `jsonl_compare.py --help` raises `IndexError`. Those four scripts have no argparse. Phase 0 step 5 as written fails. The planned commands in 6.3 for those four tools are positional and match the docstrings. The `--help` check does not.
- Phase 0a step 2 command: `pipeline records --urls docs/flow-map/trace-urls.txt --dry --keep --work work/flow-map --trace work/flow-map/trace`. Phase 0 step 3 puts the call mode on `run_traced.py --calls LINES.csv`. The phase 0a command does not pass `--calls`. Without that, the call trace the flow map needs is not in the command that is written down.
- Phase 0a step 5: rulings register "SSOT G.0 in `recipe-global-database`". There is more than one G.0. `MIRROR-BACKFILL-phase4-SSOT.md` has "G.0 PO rulings register". `CONSOLIDATION-SB-PUSH-phase5-SSOT.md` also has a G.0. `backlog-issues/586-clean-start/E-phase1-3-ssots.md` records that the blueprint G.0 is a different text, and that memory and old `CLAUDE.md` (23DEC) say "SSOT G.0" for the mirror-backfill register. This repository's `CLAUDE.md` (23DEC) says product rulings live in part B of `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC) until the PO decides where they live. This file names part B and "SSOT G.0". It does not name which G.0 file.
- 3.2 item 8 and 3.3 change 1: the PO asked on 23 December why old-version tests are needed, and accepted the update in chat. Search of this repository's markdown, of this Cursor chat's user messages, and of the missing pipeline memory folder found no PO sentence accepting that change. Commit `8cf2299` is authored `virtualaura` and records the plan change. An agent commit is not a PO chat acceptance. Until a PO text is cited, spec 14.4 still says the test suite gives the same result as before.
- 2.8: rename `fetch/overnight_capture_v2.py` (05DEC) and change `pipeline/plain.py` (08DEC) and any other caller. `git grep overnight_capture_v2` finds `pipeline/plain.py` (08DEC), `pipeline/run.py` (08DEC), `pipeline/register.py` (09DEC), `pipeline/fetch.py` (05DEC), `pipeline/upload.py` (08DEC), `tools/used_files.py` (21DEC), and several tests. `pipeline/plain.py` (08DEC) imports the module. The other pipeline files name it in comments, process checks, or start lists. A rename that changes only `pipeline/plain.py` (08DEC) would leave those names. This file says `git grep` any other caller. That instruction is right. The download-lane paragraph does not list the other files the grep finds.
- Phase 1 step 7: `pipeline templates learn` and apply "write `state/phase4.db`". Read of `phase4/cc-headless/cc_loop.py` (03NOV): it reads `state/phase4.db` and writes `phase4/cc-templates/templates/DOMAIN.json` and `loop/state.json`. `cc_loop.py` (03NOV) line 91 says `kit.py` (20OCT) writes `state/cc-templates.db`. `phase4/cc-templates/domain_run.py` (03NOV) writes `state/cc-templates.db` and is read-only on `phase4.db`. `remeasure_loop.py` (22OCT) reads `state/phase4.db` and writes `remeasure-state.json` and reports. The reason given for not running learn and apply is not shown. Not running them is still required: they write template files, loop state, and `state/cc-templates.db`, and learn starts model sessions. The named database is the wrong one.
- Phase 1 step 7 lists dry or status commands and omits `pipeline po --list`. `pipeline/__main__.py` (09DEC) po has `--list`, help "list only; open nothing". Whether `--list` fetches was not run. The omission is a gap in the command list, not a shown fetch.
- Phase 1 step 7 traces `pipeline templates status`. Production starts `pipeline/templates_probe.py` (08DEC) with `/usr/bin/python3` (`pipeline/templates_cmd.py` (13DEC) line 58). This file does not name the interpreter for that traced status command.
- Decision 5 is a standing run go for every phase 2 sample compare. `CLAUDE.md` (23DEC) says each protected action needs its own PO go, and it lists `pipeline records` and sample runs. A standing go is a change of that rule. It is not listed in 3.3, which lists spec changes only.
- Phase 3 step 3 runs the sample compare, ready counts, and the template or download check after each lane. Section 4 names no run go for phase 3. Decision 5 is written for phase 2 only.
- Phase 5 step 2 is a traced sample run of the first 3,500 addresses. That is a corpus run. Section 4 names no go for phase 5. Section 8 lists run goes 3, 4, 5 and 9 only.
- Phase 8 step 4 runs the phase 0a trace again on the same lines with the final code. That is a corpus run. Section 4 names no go for phase 8.
- Phase 2.7 step 8 and phase 2.8 run the template compare and the download check. Decision 5 is one `pipeline records --dry` run after each family. It does not name the 3,000-page template or gate runs.
- Phase 6 decision 9 is "Run go for the full check". Phase 6 steps 2 to 5 also run the sample compare, ready counts, review lists, download check and template compare. Those writes are not in decision 9. `tools/full_check.py` (21DEC) runs the records steps, including capture, so it also rewrites `NON-LATIN.csv`. Decision 4 names that write for the phase 1 full check. Decision 9 does not.
- Decision 4 lists the baseline writes. It includes `tools/full_check.py` (21DEC) with v0. `full_check` (21DEC) uses `pipeline.records.one_part`, which starts capture. The `NON-LATIN.csv` write is named. `full_check` (21DEC) also writes `work/full-{k}` and removes it. That work folder is inside the named `work/` write.
- 6.2 command uses `--keep`, `--work`, `--parts`, `--urls`, `--dry`. Those flags exist on `pipeline records` (read of `add_argument`). `--trace` does not exist today. This file plans to add it.
- `tools/compare_records.py` (21DEC) `SKIP` is `id`, `date_added`, `updated_at`, `validated_at`, `valued_at` and `ingredients`. `is_raw` is not in `SKIP`. A read-only `PRAGMA table_info(recipes)` of `state/phase5.db` lists `is_raw`. This file's claim that the sample compare covers the raw flag is true of that tool. `tools/code_compare.py` (22DEC) skips the raw-flag step (docstring and code). This file uses `code_compare` (22DEC) only for the review lists. That matches the tool.
- Spec 14.3 step 3: each family is checked with `tools/code_compare.py` (22DEC) and then `tools/compare_records.py --by-key`. This file checks each family with a `pipeline records --dry` run and `compare_records` (21DEC), and uses `code_compare` (22DEC) only for review lists. That is a change from the spec. It is not in 3.3. 3.3 change 2 drops `--by-key`. It does not say that `code_compare` (22DEC) is no longer the family check.
- Spec 14.2 item 1 example names `ingredient-cleanup/capture-v3/capture_body.py`. This file names `capture.py`. That is a name change from the spec example. It is not in 3.3.
- Spec 14.3 step 6: tests that import old versions import the single file instead. This file removes some of those cases and keeps others without the old import. 3.3 change 1 covers the count. It does not quote the spec sentence that the remaining tests import the single file.
- Spec 14.4: every tracked Python file is reached by a pipeline command, or is a test, or is a review script outside the pipeline folders. This file's acceptance 9 adds "or is a review tool under `tools/`". Spec 14.2 item 6 and #652 also speak of review scripts. Phase 4 also keeps a "data script" where the data lives. Acceptance 9 does not name that third kind. A data script kept in `input/masters/not-main/` would fail acceptance 9 as written, or acceptance 9 would have to be read as allowing it. The file does not say which.
- `tools/trace_lines.py` (22DEC) already runs the records steps on named URLs, with a copy of `input/masters`, so capture does not write the real masters. This file's phase 0a uses `pipeline records --dry` and names the `NON-LATIN.csv` write. It does not name the existing tool that already avoids that write. Using the existing tool would still be a corpus run and would still need a go. The omission is of an existing path, not a claim that the path does not exist.
- `tools/date_stamp_doc.py` (23DEC) is named as the stamper. After this review's edit, it must be run again, and function names that match module stems must be corrected, as the first review already found.
- Decision 4: template extraction on 3,000 pages and the download check on 3,000 saved pages, "with `/usr/bin/python3`". Phase 1 step 4 starts the template extract with `/usr/bin/python3`. Phase 1 step 5 starts the download check with `venv/bin/python`. 6.3 names `/usr/bin/python3` for the template step and names no interpreter for the download check. Spec 12.3's 3.9 versus 3.13 figures are template figures, not download-check figures. The download-check interpreter still has to be the same on both sides of the compare. This file does not keep one interpreter for that check.
- 5.1 lists the tests that load leftover versions. `ingredient-cleanup/capture-v3/test_optional_align_e2e_v15.py` (14DEC) loads `optional_align_report_v3_12.py` (11DEC) (read of that test, line 92). That report imports unversioned `phase5.line_optional` (line 25) and leftover `phase5.optional_line_key` (line 26). The capture-test list in 6.1 includes the e2e test. The leftover-test paragraph in 5.1 does not name it. Deleting `line_optional.py` (11DEC) or `optional_align_report_v3_12.py` (11DEC) without reading that test would break a capture test that phase 0 still runs.
- 6.3 and phase 1 step 6 name `tools/full_check.py` (21DEC). The code stops a round when free disk is under 12 GB (read of `full_check.py` (21DEC), lines 37 to 39). Section 9 says to check free space with `df -h` before phases 1 and 6. It does not name that 12 GB stop.
- `tools/used_files.py` (21DEC) start list includes `phase5/build_to_classify_v15.py`. That path does not exist (`ls`). The start loop keeps a start file only when it is in the tracked set (`if f in S`). The live review-files script is `ingredient-cleanup/capture-v3/build_to_classify_v15.py` (14DEC), which `pipeline/records.py` (21DEC) starts. This plan's 2.3 names `build_to_classify_v15.py` (14DEC) without a folder. The missing `phase5/` path is a used-files start-list defect, not a claim this plan makes. Phase 7 reruns `used_files.py` (21DEC). That rerun will still skip the missing start path unless the start list is corrected.

### 13.5 Spec section 14 items this plan still does not carry, or carries only as a proposal

The spec is `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md` section 14. This file says that where the two differ, the spec is the PO text until the PO accepts the change. Section 3.3 lists six proposed changes. The PO has not accepted them in any text found by this review. #656 holds those decisions.

- Spec 14.2 item 1: one file per step, and the PO question whether inherited directories can go. This file defines a step as one entry file, allows helpers, and proposes lane folders. Those are proposals. Decision 1 and decision 2 are still open. Until the PO answers, the spec sentences hold.
- Spec 14.2 item 1 examples keep a capture body file name. This file folds the entry into the body and names `capture.py`. Unaccepted name change, as 13.4 says.
- Spec 14.2: "SINGLE files, not chains of loaded files." After this plan, leftover pass is still `leftover_pass`, `build_to_classify`, `write_headings_csv` and `helpers_ship` (14DEC) (phase 2.3 drops `_v15` (14DEC) only). Review files are still two scripts started from `pipeline/records.py` (21DEC) line 204. Template extract is still `domain_run` (03NOV), the apply module, `checks` (08NOV), `working_set` (10OCT), and the planned `templates_apply` and `page_reader`. Push is still `push_supabase` (19DEC), `push_loop` (22OCT) and other files. Download is still `plain.py` (08DEC) plus `overnight_capture_v2` (05DEC) and other fetch files. This file's definition of a step as one entry file is a reading of the spec. It is not the spec sentence "not chains of loaded files". The PO has not accepted that reading.
- Spec 14.2 item 4: the one file of a step is annotated for human review. Phase 8 plans that annotation after the merge. That matches the spec's "when: after the merge".
- Spec 14.2 item 6 and 14.4: old versions and unreached files are removed. Phase 4 plans that for Python files. Data files stay with #652. Spec 14.2 item 6 says old versions and unreached files. It does not limit itself to Python. #652's title includes unused data files. This file follows #652 for data. That split is a reading. It is not a PO ruling found in this review.
- Spec 14.3 step 1: run every pipeline command on the 29,225-page sample, with the file trace on, and keep recipes, line JSON, review lists and push list. This file does not run download, po, `refresh --hours`, push, or template learn and apply. 3.3 change 5 records that. Review lists are not produced in the phase 1 baseline steps. They appear in phase 6, after `code_compare` (22DEC). The push list is `ready_counts` (26DEC) on the sample work folder, not the spec's `compare_push` (21DEC).
- Spec 14.3 step 2: merge one family at a time in run order, starting with the loader. This file's phase 2 order is loader, capture, leftover pass, line writer, raw flag, shared helpers, then template and download. That matches the spec order for the recipe path.
- Spec 14.3 step 3: `code_compare` (22DEC) then `compare_records --by-key`. Not carried as written, as 13.4 says.
- Spec 14.3 step 5: full check against stored v0 recipes, 0 differences; push list; raw flag; review lists; template step. This file adds a v0 full-check baseline and allows "the same differences as v0" (3.3 change 4). Raw flag is the `is_raw` column of `compare_records` (21DEC). Push list is `ready_counts` (26DEC). Those replacements are 3.3 change 3. They are not accepted yet. `compare_push.py` (21DEC) compares Postgres with a recipe database. `raw_flag_compare.py` (21DEC) compares v0 `state/phase5.db` with an old `phase5.db` path. This file's reading of those two tools matches their docstrings.
- Spec 14.3 step 7 and 14.4: map of every tracked file and every function, PO review, check 0 rows. Phase 8 plans that. `tools/code_map.py` does not exist.
- Spec 14.4: sample compare and full compare 0 differences; ready, held and pushable counts the same; template compare the same; test suite the same result; every tracked Python file reached, or a test, or a review script outside the pipeline folders. This file's acceptance list is longer. The test sentence and the full-check bar are proposed changes. Ready counts have no working command yet.
- Spec 14.2 open choice: shared helpers, and what is best practice. Decision 1 recommends A. The PO has not chosen.
- Spec runs: steps 1, 3 and 5 need a PO ok. This file names goes for the line trace, the baseline, phase 2 sample compares, and the full check. It does not name goes for every later corpus run, as 13.4 says.

### 13.6 Dead-code removal, as planned

- The 26 leftover family files are a real unused-copy set according to `docs/results/version-chains.csv` (23DEC), with the lexicon caution already in this file. Tests still load some of them. Phase 2 reads those tests before deletion. That part is sound, once "opened" can be measured by a real open-file trace.
- `phase5/line_optional.py` (11DEC) is treated as pending. The source check in 13.4 says current capture and writer do not import that module. Extra leftover importers exist. If a real trace agrees that no live step opens it, it belongs with the leftovers. The writer test, the leftover writer v13, the leftover capture body v3_12, and `optional_align_report_v3_12.py` (11DEC) must be handled before deletion.
- The inventory fix in phase 0 is the right repair for the false reach. The expected result, 27 leftover files, is labelled as an inference. Other false name matches exist: `phase3/s2_phrases.py` (04SEP) and the stem `ingredient_lines` (14DEC); `is-raw-cleanup-24NOV2026/is_raw_full.py` (25NOV) imports `raw_flag` (21DEC) from `phase4.extract_all` (`from phase4.extract_all import raw_flag`), and `pipeline/raw_flag.py` (21DEC) is a tracked stem. `pipeline/raw_flag.py` (21DEC) is already reached from `docs/port/used-files.csv` (21DEC) start files, so that second match does not by itself add a false reached file. The `s2_phrases` (04SEP) match does put a false caller into this plan. Phase 0 step 2's expected change names only `line_optional.py` (11DEC). The test that would settle the other false matches is a rerun of the fixed inventory and a re-read of every "reached" and "who loads it" claim.
- Local-model files: `sites_run.py` (11OCT) imports `gold_exam` (09OCT) and `qwen_examples` (09OCT). `gold_exam.py` (09OCT) imports `gold_set` (08OCT). `sites_run.py` (11OCT) line 811 uses `QWEN_SYSTEM` and `render`. Those import statements exist. `docs/results/version-chains.csv` (23DEC) marks `gold_exam` (09OCT), `gold_set` (08OCT), `qwen_examples` (09OCT), `qwen_tools` (09OCT), `sites_run` (11OCT), `title_heads` (09OCT), `line_rows` (10OCT) and `phase4/compare.py` (07OCT) as reached. `tools/extract_sample.py` (21DEC) calls `domain_run.work`. `domain_run.py` (03NOV) imports the apply module and `checks` (08NOV). `checks.py` (08NOV) imports from `phase4.extract_all`. `extract_all.py` (25NOV) imports `ROOT` and `mirror_dir` from `phase4.working_set`. `working_set.py` (10OCT) imports `sites_run` (11OCT), `qwen_tools` (09OCT) and `title_heads` (09OCT) inside functions, not at module top (read of the top of `working_set.py` (10OCT) and of the import lines). No traced template run was made in this review. The claim that the current template extract path opens the local-model files is still not shown. Phase 1 step 4 is the right settle.
- The "DEAD CODE" notes exist in `/Users/laura/GitHub-mini2025/recipe-global-database/phase4/qwen_tools.py`, `compare.py` (07OCT) and `title_heads.py` (09OCT). Whether those notes are wrong for v0 still depends on the template trace.
- Unreached files outside the 26 are planned for phase 4. The 103 figure matches the recount in 13.3. The new tool does not exist. Examples named in phase 4 (`recipe-language/recipe_language_id.py` (22NOV), `phase4/cc-templates/backfill.py` (13OCT), `phase5/u0096_checks.py` (19DEC), `ingredient-cleanup/CC-shared-cleanup-v14/headings_caught_v14a.py` (13DEC)) were not re-opened one by one in this review beyond the inventory row for `recipe_language_id.py` (22NOV), which is reached = no.
- Versioned names that are the only file of their step are planned for rename or fold: capture, leftover, writer, `overnight_capture_v2` (05DEC), raw-flag files. That answers the first review's omission, on paper.

### 13.7 Consolidation, as planned

- Identical families can become one file if module-level values match. Phase 2.6 step 2 adds `chain-module-values.csv` (26DEC). `tools/chain_functions.py` (23DEC) today compares function syntax trees only. Constants and paths are not in `docs/results/chain-function-diffs.csv` (23DEC). The added check is required before any identical-family merge.
- Differing families cannot be collapsed to one behaviour without a result change. Phase 2.6 keeps both behaviours. That is consolidation of files, not of product rules. The PO list of differing behaviours is the v1 input.
- After phase 2.6, one file can still hold two readings of `split` or `extract`. A reader going top to bottom sees both. The goal "read top to bottom to see what the step does" is only partly met while both behaviours remain. This file says a step file can still hold two behaviours, and the PO decides in v1 which one wins. That is honest. It is not the spec's "SINGLE files".
- Run-time patches: removing `apply_*` is safe only if a call trace shows they are unused. Replacing `score.BIG` and `score.OUT` with arguments is a real patch removal. `cc_loop_v2.py` (07DEC) replacing `cc_loop.candidates` is a real patch. Merging that into `cc_loop.py` (03NOV) is consolidation. Template learn still starts `cc_loop_v2.py` (07DEC) by path from `pipeline/templates.py` (13DEC) `LEARN`. Phase 2.7 changes `LEARN` and keeps `PY` as `/usr/bin/python3`. That answers the first review, on paper.
- `phase5/raw_clean.py` (19DEC) imports `phase5/raw_clean_v15.py` (19DEC) and re-exports it. Both are reached. Phase 2.6 step 5 merges them. That matches the source.
- `phase5/lines_v4.py` (14DEC) is a star import of `phase5/lines_v3.py` (06DEC) plus its own `split`. This file's 2.6 statement matches that read.
- Capture becomes one file in phase 2.2. Records still starts capture, leftover and writer as separate programs. Consolidation of versions is not the same as one program per step. This file's definition of a step allows separate programs. Spec 14.2 asked for single files, not chains.
- Shared helpers under 1A stay single files. Under 1B they are copied. Decision 1 still blocks phase 2.6 and phase 3.
- `phase5/holdout_match.py` (20OCT) is reached in `docs/results/version-chains.csv` (23DEC). Phase 2.6 says: first check whether a pipeline command reaches it or only a review tool does. The inventory already marks it reached. The remaining question is whether a pipeline command uses it at run time. The trace can settle that. The inventory mark alone does not.

### 13.8 Golden-master testing, as planned

- A golden master for this work is today's v0 behaviour on a frozen address list, saved before any edit, then compared after each edit. Phase 1 is that baseline. It has not been run. No baseline folder exists.
- The sample compare command in 6.3 matches `tools/compare_records.py --help`: positional A and B, `--out`, `--skip`. There is no `--by-key`. The tool already compares by URL and then by line keys. Dropping the flag is right.
- `tools/code_compare.py` (22DEC) skips the raw flag. This file does not use it as the recipe compare. The records command in 6.2 runs the raw flag. That answers the first review, if the family checks really use `pipeline records` and not `code_compare` (22DEC). Spec 14.3 step 3 still names `code_compare` (22DEC). Unaccepted change, as 13.5 says.
- The full check compares with stored `state/phase5.db`. This file adds a v0 full check in phase 1 and, if that run is not empty, asks the PO to accept "the same differences as v0". That answers the first review's stored-row point, as a proposal. The v0 full check was not run here: that run needs a PO go.
- `full_check` (21DEC) writes `totals.csv` and `round-N.json`, not `rounds.csv`, as 13.4 says. Acceptance 4 names `differences.csv`. That file is written. The extra `rounds.csv` name in 6.3 is wrong.
- Review lists, template extract and download check are separate goldens. Template compare on 3,000 pages with `/usr/bin/python3` is in the plan. Spec 12.3 records 7 of 3,000 template addresses differing under Python 3.9 and 10 under 3.13, in the v15-versus-v0 rerun. A v0.1 template golden must be v0 against v0.1 under one interpreter. This file says that.
- The baseline lives under `work/`, which `.gitignore` (23DEC) excludes (`/work/`). Decision 11 proposes a durable copy outside the repository and a committed manifest. That answers the first review, as a proposal. The PO has not named the place.
- Phase 0 step 6 measures the test baseline in the Claude Code terminal and does not stop for a missing browser. That answers the first review's 1,277 stop. The measurement has not been made in that terminal. This review's rerun is 1 failed, 1,276 passed, 9 skipped, same Playwright path failure as the first review.
- Sample coverage: 29,225 addresses is a large sample, not all recipes. Phase 2.6 correctly refuses to merge behaviours merely because the sample shows no difference. The full check is the wider net, and it is a stored-row compare, with the phase 1 v0 baseline as the proposed bar.
- Ready, held and pushable counts now have a named tool. The tool does not exist. The specified call does not match `ready(db, target)`. `ready` reads tables that `compare_records` (21DEC) does not compare. Acceptance 3 cannot be measured until that tool is written against the real `ready` signature and against the part-database schema.
- Phase 1 runs the sample with and without the trace and compares them. That is the right check that the trace changes nothing. The trace tool does not exist.
- Untraced commands may use files no traced run opens. This file does not delete on the trace alone. That is right. Tracing those commands through their tests is a substitute. It is not the spec's run of every command on the sample. 3.3 change 5 records that.

### 13.9 Business-rule extraction, as planned

- Phase 0a asks for every operation, its order, and the business rule it carries, from code and from a traced run. That is the right extraction for PO review.
- Line choice now has a named script, `tools/flow_map_lines.py` (26DEC), writing a CSV. The script does not exist. Project rules say every count quoted to the PO comes from a saved script that writes a CSV. The plan now names that script.
- The rule text is taken from comments and docstrings that name a PO ruling, or from a ruling matched by reading, or else "no ruling found". Part B of the memory review is named. "SSOT G.0" is not a single file, as 13.4 says. A rule that the code carries without a "PO" comment can still be listed as matched by reading. That is more complete than the first plan. It is still a reading, and this file labels it as one.
- The phase 0a check requires every traced function to appear in a step file or in `08-shared-helpers.md`. The helper file answers the first review's missing-helper point. The check has not been built.
- Phase 0a marks that the PO makes become v1 backlog items and are not fixed in v0.1. That matches "no result change". This file states that the review is a review, not a correction.
- Phase 2.6's differing-behaviour list is a second extraction: two current behaviours for one operation. That is the right PO input for v1.
- Spec 14.3 step 7 asks for annotation of every file and function after the merge. Phase 8 plans that full scope, including callers, imports, reads and writes, and data-file maintainers. `tools/code_map.py` does not exist. The first review's shorter index is no longer the plan.
- Phase 0a step 1 reads `state/phase5.db`. `CLAUDE.md` (23DEC) lists checks on corpus data as protected. This file's section 1 says read-only checks run without a go. Phase 0a starts only after decision 3. If the PO gives that go for the line trace, the stored-recipe read is inside that go. The file does not say whether the line-selection read may run before the go.
- The phase 0a traced command does not pass `--calls`, as 13.4 says. Without the call mode, the flow map cannot be built from calls.

### 13.10 Whether this yields a true standalone, streamlined pipeline

A standalone pipeline, in the sense of this repository doing the work without the old tree, is not the v0.1 target in this file. Backlog work still runs from `recipe-global-database` until v0.2. Rulings still live in the review doc and in G.0 files in that repository. This file still tells the new chat to read the spec there. Decision 10 notes that the default record place is section 14 of the review doc in the frozen repository.

A streamlined pipeline, in the sense of one current file per step, no version chains, no run-time patches, no unused copies, and a readable layout, is planned more fully than in the first handover, and is still not fully specified against the spec sentence.

- Version chains of the recipe path are the main clean-up. That part is the core of the plan.
- Inherited directories are proposed to go, after a PO-approved path list. The PO has not approved a layout.
- Unreached Python files are planned for phase 4. The tool does not exist. Unused data files stay.
- Raw-flag code is planned to move into the raw-flag step file. The dated folders remain until that work and the layout move.
- Template learn is planned to start `cc_loop.py` (03NOV) with an argument, still under `/usr/bin/python3`.
- After a successful v0.1 as written, a reader would still meet helper files, a leftover-pass chain, a template-extract chain, a push chain, and a download chain, unless the PO reads "one file per step" as one entry file. This file defines it that way. The spec asked for single files, not chains.

The approach of behaviour-preserving refactoring is the correct approach for not changing recipes. This v2 file is the correct kind of plan for that approach. It is not yet a checked executable plan, and it is not yet a PO-accepted reading of spec section 14.

### 13.11 Whether the first review's corrections are actually done

The first review's section 11.11 listed corrections before build. This file maps each first-review point in section 12. Mapping is not the same as a correction that can be run.

- Open-file trace: planned, not built. The existing trace still cannot list opened files. `-I` still drops `PYTHONPATH`.
- Compare commands: `--by-key` is dropped. `compare_records` (21DEC) command matches `--help`. Four other tools have no `--help`, and phase 0 step 5 still requires `--help`. `full_check` (21DEC) output names are wrong. Ready counts have no target and no tool.
- Inventory false reach of `line_optional.py` (11DEC): planned fix, not made. Other false name matches are not named. The `s2_phrases` (04SEP) caller claim is still false.
- Test baseline: phase 0 will remeasure. 1,277 is no longer the stop figure. The Claude Code terminal measurement has not been made.
- Baseline writes: `NON-LATIN.csv` and `phrase_memory` are named for the line trace and the baseline. Later corpus runs do not all name those writes or a go.
- Spec acceptance: 3.3 lists six changes. Other spec differences are not listed, as 13.5 says. Decisions 1 and 2 are still open.
- Quantities after the `WORDS` patch: done in the plan order.
- Durable golden master: proposed, not decided.
- Phase 0a tracer across processes: planned with `--trace` on `pipeline records`. The written command omits `--calls`. `NON-LATIN.csv` is named in the go.

### 13.12 What must be corrected in this plan before build

- Build the phase 0 tools before any claim that the blockers are gone: inventory fix, open-file trace that records files actually opened, including steps started with `-I`, and a ready-count tool that calls `ready(db, target)` and records every table and column `ready` reads.
- Correct phase 0 step 5 so it does not require `--help` from scripts that have no argparse. Check those four commands by reading the docstrings and a dry argument list, or add `--help`.
- Correct 6.3: `full_check` (21DEC) writes `differences.csv`, `round-N.json` and `totals.csv`.
- Correct 5.1: name every importer of unversioned `line_optional.py` (11DEC). Correct the writer-test import list. Correct 5.2: `s2_phrases.py` (04SEP) does not import `phase5.ingredient_lines`. Re-read every "who loads it" claim against source imports, not against the inventory stem match. Name the `phase4.lines` / `phase5.lines` stem collision.
- After the inventory fix, re-read every reached claim. Do not treat the current CSVs as final.
- Name a go for every corpus run: phase 3 lane checks, phase 5 traced sample, phase 8 retrace, phase 2.7 and 2.8 template and gate compares, and the extra phase 6 compares. Either keep "each go" as `CLAUDE.md` (23DEC) states, or record a PO change of that rule. Decision 5 as a standing go is such a change.
- Put `--calls` on the phase 0a traced command, or write the call-mode command in full.
- Cite the PO text that accepts removal of old-version tests, or leave spec 14.4 as the test rule. Do not treat an agent commit as PO acceptance.
- Name which G.0 file is the rulings register, or use only part B until the PO names the place.
- List every remaining spec difference in 3.3, including `code_compare` (22DEC) as the family check, the capture file name, leftover-pass and template chains, and acceptance 9's data-script kind.
- Correct the learn and apply write: they write template files, loop state and `state/cc-templates.db`. They read `state/phase4.db`.
- Name `tools/ready_compare.py` (21DEC) and `tools/trace_lines.py` (22DEC) as existing tools, and say why a new tool is required, or reuse them.
- Refresh section 0 to the tree as found: clean, ahead 9, HEAD `6011b13`. Do not describe the PO's work beyond `git status`.
- Run `tools/date_stamp_doc.py` (23DEC) after editing, and remove dates that landed on function names and on the po command.
- Name one interpreter for the download-check baseline and the later download-check compare. Decision 4 and phase 1 step 5 currently disagree.
- Add `test_optional_align_e2e_v15.py` (14DEC) and `optional_align_report_v3_12.py` (11DEC) to the leftover-test list, and read them before deleting `line_optional.py` (11DEC).
- Name the `full_check` (21DEC) 12 GB stop next to the disk check.
- Correct the `used_files.py` (21DEC) start list before phase 7 reruns it, or record that the missing `phase5/build_to_classify_v15.py` path is skipped.

Until those corrections are in this file, and until the PO answers decisions 1, 2, 10 and 11 and the 3.3 changes, the build should not start. Phase 0 as written cannot complete its own `--help` step.

No v0.1 code change, deletion, or corpus run was made for this review.

## 14. Cursor re-review after the finalization (25 December 2026)

Point 13 is unchanged. This point records the checks named for the finalization, each with the command or read and the result. No v0.1 code was written. No phase 0 tool was written. No corpus command was run. No file was deleted.

### 14.1 Checks

- `git status -sb`: `main...origin/main [ahead 9]`; this file modified; `CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md` untracked. `git log --oneline -5`: HEAD `6011b13`, then `ba51091`, `8cf2299`, `7947293`, `9bd56c4`. Section 0 matches that status. The memory folder exists and is empty (`test -d` and `ls`, 25 December). `.claude/` does not exist (`test -d`).
- `git grep -n "from phase5.line_optional import" -- '*.py'`: four importers, matching 5.1: `phase5/test_ingredient_json_write_v15.py` (21DEC) line 14, leftover `phase5/ingredient_json_write_v13.py` (11DEC) line 36, leftover `ingredient-cleanup/capture-v3/CC__capture_body_v3_12.py` (11DEC) line 52, and `ingredient-cleanup/capture-v3/optional_align_report_v3_12.py` (11DEC) line 25.
- Read of `phase5/test_ingredient_json_write_v15.py` (21DEC): top-level imports of `ingredient_json_write_v4` (13DEC) (line 9), `_v7` (14DEC) (line 10), `_v13` (11DEC) (line 11) and `line_optional` (11DEC) (line 14). Inside tests: `ingredient_json_write_v4` (13DEC) (line 84); `CC__capture_body_v3_8` (06DEC) (lines 270 and 289); `ingredient_lines_v3` (06DEC) (line 375); `lines_v3` (06DEC), `ingredient_lines_v4` (14DEC), `quantities` (25NOV), `phrase_scan_v3` (06DEC), `rule_score_v4` (07DEC), `word_sets_v4` (07DEC) and `lines_v4` (14DEC) (lines 385 and 386); `ingredient_lines_v4` (14DEC) again (line 504). The string, docstring and comment list in 5.1 matches lines 192, 194, 257, 313, 360, 364 to 366, 370, 394 and 511. `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC), `lexicon_v14` (12DEC) and `CC__capture_body_v3_12` (11DEC) are named there and are not imported.
- Read of `ingredient-cleanup/capture-v3/test_optional_align_e2e_v15.py` (14DEC) line 92 and of `optional_align_report_v3_12.py` (11DEC) lines 25 and 26: the e2e test loads the align report; the report imports unversioned `phase5.line_optional` and leftover `phase5.optional_line_key`. 5.1 names both.
- Read of `phase3/s2_phrases.py` (04SEP) line 32: `from phase3.s2_food_match import ingredient_lines, load_foods`. That is a function. `git grep -n "from phase5.ingredient_lines import" -- '*.py'` finds `phase5/loader.py` (14DEC) line 38, `phase5/rule_score.py` (22OCT) line 26, `phase5/holdout_match.py` (20OCT) line 30, `phase5/food_counts.py` (20OCT) line 21 and `phase5/word_decisions.py` (20OCT) line 28. Section 5.2 names those five and says `s2_phrases.py` (04SEP) is not a caller.
- `git grep -n "from phase5.lines import\|from phase5 import lines" -- '*.py'` and `git grep -n "from phase4.lines import" -- '*.py'`: the 14 callers of `phase5/lines.py` (25NOV) named in 5.2 match the source, including `tools/phrases_vs_masters.py` (22DEC) lines 36 and 64, leftover `phase5/ingredient_json_write_v5.py` (14DEC) line 59 and leftover `phase5/ingredient_json_write_v12.py` (14DEC) line 36. `phase5/test_ingredient_json_write_v15.py` (21DEC) line 436 imports `lines_v15` (14DEC), not `phase5.lines`. The five `phase4.lines` importers named in 5.2 match. The stem collision is named.
- Read of `tools/full_check.py` (21DEC): lines 37 to 39 stop a round when free space is under 12 GB; line 53 appends `differences.csv`; line 58 writes `round-{k}.json`; line 63 writes `totals.csv`. The docstring still says `rounds.csv`. Section 6.3 and section 9 name the files the code writes and the 12 GB stop. The docstring defect is #657.
- Read of `phase5/push_supabase.py` (19DEC) `ready`: signature `ready(db, target, domains=None)` at line 171. It reads `recipes` and `recipe_processing`, and `pushed` and `push_dead` when those tables exist. `non_latin` reads every column of `recipes` and `recipe_processing`. Phase 0 step 4 matches that read. `phase5/loader_v2.py` (26NOV) line 296 can give a rebuilt recipe a new id.
- `venv/bin/python tools/compare_records.py --help`, `tools/full_check.py --help` and `tools/code_compare.py --help`: exit 0.
- `venv/bin/python tools/review_lists_compare.py --help`, `tools/extract_sample.py --help`, `tools/gate_sample.py --help` and `tools/jsonl_compare.py --help`: exit 1. Each treats `--help` as a positional path or name and stops. Phase 0 step 5 reads those four docstrings. The failure is not a plan command.
- `ls` of `tools/ready_counts.py` (26DEC), `tools/trace/run_traced.py` (26DEC), `tools/trace/trace_files.py` (26DEC), `tools/unreached_files.py`, `tools/layout_plan.py`, `tools/flow_map_lines.py` (26DEC), `tools/line_trace.py` (26DEC) and `tools/code_map.py`: none exists. This finalization did not write them.
- `ls phase5/build_to_classify_v15.py`: does not exist. `ls ingredient-cleanup/capture-v3/build_to_classify_v15.py`: exists. Phase 7 step 1 records that.
- Read of decision 4, section 6.3 and phase 1 step 5: the download check uses `venv/bin/python` on both sides. Acceptance 6, phase 2.8, phase 3 and phase 6 use the same interpreter. Template runs use `/usr/bin/python3`.
- Read of phase 0a step 2: the traced command is `venv/bin/python -m pipeline records --urls docs/flow-map/trace-urls.txt --dry --keep --work work/flow-map --parts 1 --trace work/flow-map/trace --calls docs/flow-map/trace-lines.csv`. `--trace` and `--calls` are added in phase 0 step 3.
- Read of section 3.3: every spec difference named in point 13.5 is listed. Changes 1 and 9 are decided: the PO said on 25 December to keep the spec test rule, and no test case is removed. Each other open change says the spec sentence holds until the PO accepts it. Shared helpers and folder layout stay in section 4, decisions 1 and 2.
- Search of this file for "accepted the update in chat": the sentence remains only in point 13, as the 23 December finding that no PO acceptance was found. The plan body does not claim that acceptance.
- Search of this file for `rounds.csv`: the name remains in point 13, as the 23 December finding. Section 6.3 names `differences.csv`, `round-{k}.json` and `totals.csv`.
- Search of this file for `s2_phrases` (04SEP) as a caller of `phase5.ingredient_lines`: the plan body says it is not a caller. Point 13 still records the old claim as a finding.
- Search of the function name apply and of the command po: line 300 dates `apply` (08NOV). `git ls-files` finds one `apply.py` (08NOV), `phase4/cc-templates/apply.py` (08NOV). Read of `phase4/cc-templates/domain_run.py` (03NOV) line 33: `import apply as ap`. The old-repository date of that file before 22 December is 08Nov. That stamp is the module date. `pipeline po` has no date stamp.
- `git grep -n overnight_capture_v2` of Python files finds the files listed in 2.8. The rename list matches that grep.

### 14.2 Verdict

The section 6 checks pass. The plan text can be carried out for phase 0. Phase 0 needs no run go. It still needs this finalized plan, and it writes the tools that do not exist yet.

A later phase starts only when the PO has answered the decisions and given the goes that the phase names. Open: shared helpers (decision 1), folder layout (decision 2), the open changes in section 3.3, where results are recorded (decision 10), where the baseline is kept (decision 11), whether one standing phase 2 run go is allowed, and each run go and deletion go when that phase is reached. A recommendation or a proposal is not a PO answer.

The build did not start.

## 15. Cursor architecture and claim review (25 December 2026)

This review was asked for before any v0.1 build or further prompt work. The questions put to it: whether this plan is the correct approach to a true standalone, streamlined pipeline; whether that approach is best practice for this MVP; whether the architecture is the right one; and whether it can be improved in a reasonable way that is not a rewrite for its own sake. The plan states its kind of work as a behaviour-preserving refactoring of legacy code, checked against a golden master, with dead-code removal, consolidation, and business-rule extraction for PO review.

Every statement below names the check that produced it. A point that was not run is named as not run. An inference is labelled as one, with the test that would settle it. No v0.1 code change, deletion, or corpus run was made for this review. Points 13 and 14 stay. This point does not treat those earlier reviews as evidence.

### 15.1 Verdict

The class of work is the correct one for the v0.1 spec. `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md` section 14.2 item 7 requires the same stored recipes and ingredient lines as v0. Section 14.1 says a merge can keep results unchanged only if each differing behaviour stays for the caller that uses it today. Section 14.3 requires a baseline, one family at a time, a compare after each family, a full check, and a map after the merge. A behaviour-preserving refactor, a saved baseline, unused-copy removal, and PO review of rules are what that spec asks for. They are also the usual method for a legacy pipeline whose results must not change.

That class of work is not yet the PO sentence that section 14 carries: "we need standalone, independent, SINGLE files, not chains of loaded files." This plan reads a step as one entry file that may import helpers and other files (3.1). Section 3.3 change 10 lists leftover pass, review files, template learn and apply, push, and download as steps that still load or start more than one file. Until the PO accepts that reading, spec 14.2 holds. A successful run of this plan as written would not, by itself, produce the SINGLE-file pipeline of that PO sentence.

For this MVP, best practice is the method the spec already chose: freeze today's results, change layout only, and prove sameness against a saved baseline. Spec 12.3 records that one Python version is best practice, and that v0 keeps two so that template results stay the same. Changing the template interpreter in v0.1 would be a result change. Decision 1 recommends shared helpers as one imported file. That recommendation is still a proposal. The PO has not chosen A or B.

The architecture of the phases is the right shape for a no-result-change cleanup: tools first, then a flow map, then a baseline, then one family at a time, then layout, then unreached files, then a full check, then maps. It is not yet a checked executable architecture on disk. The phase 0 tools do not exist. The v0.1 baseline does not exist. The inventory CSVs are not final. Several golden-master outputs named by the spec are deferred or replaced, and those replacements are still open in section 3.3.

Reasonable improvements exist. They are coverage and acceptance gaps, not a second refactor. They are listed in 15.9. Until those gaps and the open PO decisions are settled, a later "0 differences" result would not prove every bar the spec currently holds.

Point 14 said the plan text can be carried out for phase 0. The section 6 command and path checks of that re-review were re-run in this review and still match. This point does not reverse those command checks. It finds architecture, coverage, and count gaps that the finalization checks did not ask.

### 15.2 Checks run in this review

- `git status -sb`: `main...origin/main [ahead 9]`; this file modified; `CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md` untracked. `git log --oneline -5`: HEAD `6011b13`, then `ba51091`, `8cf2299`, `7947293`, `9bd56c4`. Section 0 matches that status.
- `test -d` and `ls` of `/Users/laura/.claude/projects/-Users-laura-GitHub-mini2025-recipe-pipeline/memory`: the folder exists and is empty. `test -d .claude`: missing. `test -f` of `/Users/laura/GitHub-mini2025/recipe-pipeline-before-history-clean-23DEC2026.bundle`: exists.
- `venv/bin/python --version`: Python 3.13.7. `/usr/bin/python3 --version`: Python 3.9.6.
- `ls` of `tools/ready_counts.py` (26DEC), `tools/trace/run_traced.py` (26DEC), `tools/trace/trace_files.py` (26DEC), `tools/unreached_files.py`, `tools/layout_plan.py`, `tools/flow_map_lines.py` (26DEC), `tools/line_trace.py` (26DEC), `tools/code_map.py`: none exists. `ls` of `docs/flow-map`, `docs/code-map`, `work/v0.1-baseline`: none exists. `docs/results/v0.1-*`: no file.
- `git ls-files '*.py'`: 386 files. `docs/results/version-chains.csv` (23DEC): 384 rows. The two tracked Python files absent from that CSV are `tools/chain_functions.py` (23DEC) and `tools/date_stamp_doc.py` (23DEC).
- Recount of the 23 December inventory CSVs, without rerunning `tools/chain_inventory.py` (23DEC): 384 rows; 194 reached; 190 unreached; 23 families with more than one file; 44 reached files in those families, 12,728 lines; leftover files in those families with reached = no: 26 files, 10,506 lines; 38 patches in reached files; `docs/results/chain-function-diffs.csv` (23DEC): 29 names differ and 60 are the same. Unreached rows whose path is a test by the name rule `tests/`, `/test`, or file name starting with `test_`: 87. Unreached non-test: 103. Reached-file counts by folder match decision 2. `phase5/line_optional.py` (11DEC) is still marked reached. `phase3/s2_phrases.py` (04SEP) still lists the stem `ingredient_lines` (14DEC). `is-raw-cleanup-24NOV2026/is_raw_full.py` (25NOV) still lists the stem `raw_flag` (21DEC). Both lexicon files and `recipe-language/recipe_language_id.py` (22NOV) are marked not reached.
- Read of `tools/chain_inventory.py` (23DEC) lines 57 to 59: an imported name is added as a module when it matches a module stem. The phase 0 inventory fix has not been made.
- `git grep -n "from phase5.line_optional import" -- '*.py'`: four importers, matching 5.1.
- Read of `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py` (15DEC) line 103 and `phase5/ingredient_json_write_v15.py` (19DEC) line 46: both import the function line_optional from `phase5.line_optional_v15` (14DEC). Spec 14.1 says the capture imports both `line_optional.py` (11DEC) and `line_optional_v15.py` (14DEC). That spec sentence does not match the current capture import.
- Read of `phase5/test_ingredient_json_write_v15.py` (21DEC) lines 9 to 14: top-level imports of writer v4, v7, v13 and unversioned `phase5/line_optional.py` (11DEC). The 5.1 import lists were not re-read line by line in this review beyond those top-level lines and the earlier finalization lists.
- Read of `ingredient-cleanup/capture-v3/test_optional_align_e2e_v15.py` (14DEC) line 92 and of `optional_align_report_v3_12.py` (11DEC) lines 25 and 26: the e2e test loads the align report; the report imports unversioned `phase5.line_optional` and leftover `phase5.optional_line_key`.
- Read of `ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py` (19DEC): line 318 imports `line_rules_v3` (14DEC); line 592 loads `CC__capture_body_v3_12.py` (11DEC); line 894 loads `CC__capture_body_v3_14c.py` (13DEC). The docstring names `CC__capture_body_v3_14a` (13DEC) and `masters_io_v14` (12DEC).
- Read of `phase3/s2_phrases.py` (04SEP) line 32: `from phase3.s2_food_match import ingredient_lines, load_foods`.
- `git grep` of imports of `phase5.ingredient_lines`, `phase5.lines`, `phase5 import lines`, and `phase4.lines`: the 5.2 caller lists match, including leftover writers v5 and v12, which import `lines` inside `from phase5 import (...)`.
- `git grep` of `from phase5.loader import` and `from phase5 import loader`: the 15 pipeline files named in 5.2 match. `phase5/test_loader_v2.py` (25NOV) also imports `loader` (14DEC). Section 5.2 says tests are named only where an entry says so.
- `git grep -n overnight_capture_v2` of Python files: the files listed in 2.8 match.
- `wc -l`: `CC__capture_v3_15.py` (14DEC) 16 lines; `CC__capture_body_v3_15.py` (15DEC) 2,173 lines. Read of the 16-line entry: it imports `main` from the body.
- `git ls-files` of the two raw-flag folders: 14 Python files in `is-raw-cleanup-16DEC2026/` and 1 in `is-raw-cleanup-24NOV2026/`. One of the 15 is `is_raw_final.py` (18DEC).
- Read of `tools/full_check.py` (21DEC): lines 37 to 39 stop a round when free space is under 12 GB; line 29 takes pushable addresses; line 53 appends `differences.csv`; line 58 writes `round-{k}.json`; line 63 writes `totals.csv`. The docstring still says `rounds.csv`.
- `venv/bin/python tools/compare_records.py --help`, `tools/full_check.py --help` and `tools/code_compare.py --help`: exit 0. `compare_records.py --help` shows `a`, `b`, `--out` and `--skip`. It has no `--by-key`. The docstring of `tools/compare_records.py` (21DEC) still says `[--by-key]`.
- `venv/bin/python tools/review_lists_compare.py --help`, `tools/extract_sample.py --help`, `tools/gate_sample.py --help` and `tools/jsonl_compare.py --help`: exit 1.
- Read of `phase5/push_supabase.py` (19DEC) `ready`: signature `ready(db, target, domains=None)` at line 171. It joins `recipes` to `recipe_processing`. `git grep recipe_processing` in `tools/compare_records.py` (21DEC): no hit. `SKIP` is `id`, `date_added`, `updated_at`, `validated_at`, `valued_at` and `ingredients`. A read-only `PRAGMA table_info(recipes)` of `state/phase5.db` lists `is_raw`.
- Read of `tools/ready_compare.py` (21DEC): it calls `ready` on one original database and on `state/phase5.db`, and matches by id. Read of `phase5/loader_v2.py` (26NOV) line 296: a rebuilt recipe can receive a new id. The loader docstring says it writes `recipes`, `recipe_processing` and `load_skip`.
- Read of `tools/compare_push.py` (21DEC) and `tools/raw_flag_compare.py` (21DEC): the first compares Postgres with a recipe database; the second compares an old `phase5.db` path with `state/phase5.db`. Section 3.3 change 3 matches those docstrings.
- Read of `tools/code_compare.py` (22DEC): the docstring and the `raw` step skip the raw flag.
- Read of `pipeline/records.py` (21DEC): load is `phase5.loader_v2`; capture, leftover pass and the line writer start with `-I`; `step()` uses `sys.executable`; `--dry` returns before the merge; `review_files` runs only after a merge when `--review-files` is set. `venv/bin/python -m pipeline records --help` names `--review-files` and says it rewrites the five masters lists, for a run on all recipes. The phase 1 baseline command is `--dry --keep`. That command does not write the review lists.
- Read of `pipeline/refresh.py` (14DEC): docstring line 8: `--dry-run` fetches the sitemaps and writes nothing. Phase 1 step 7 matches.
- Read of `pipeline/__main__.py` (09DEC) `cmd_po`: `--list` writes the list through `po.write_list` and returns. `pipeline/po.py` (05DEC) `LIST_CSV` is `S.REPORTS / "pipeline-needs-po.csv"`. `pipeline/states.py` (06DEC) `REPORTS` is `reports/phase4`. Whether `--list` fetches was not run.
- Read of `pipeline/templates.py` (13DEC): `PY` is `/usr/bin/python3`; `LEARN` is `cc_loop_v2.py` (07DEC). Read of `pipeline/templates_cmd.py` (13DEC) line 58: status starts the probe with that `PY`.
- Read of `phase5/lines.py` (25NOV): `load_phrases` opens `state/phase4.db` and runs `CREATE TABLE IF NOT EXISTS phrase_memory`. A read-only query found table `phrase_memory`. The docstring says it never writes `phrase_memory`. The code writes.
- Read of `CC__capture_body_v3_15.py` (15DEC) lines 2111 to 2116: capture rewrites `NON-LATIN.csv` in the run folder and, if the helper folder exists, in the masters helper folder.
- Read of `ingredient-cleanup/capture-v3/leftover_pass_v15.py` (14DEC) lines 96 to 101: leftover pass imports the capture body, `optional_line_key_v15` (14DEC), `helper_lists` (12DEC) and `line_state_v15` (15DEC). Read of capture body line 102: capture imports `helpers_ship_v15` (14DEC). After phase 2.3 drops `_v15` (14DEC), leftover pass still loads those files. Review files are still two scripts started from `pipeline/records.py` (21DEC) line 203.
- Read of `phase5/ingredient_json_write_v15.py` (19DEC) lines 34 to 47: the writer imports `helper_lists` (12DEC), `masters_io_v15` (14DEC), and other v15 modules. One writer file still loads helpers.
- Read of `phase5/push_supabase.py` (19DEC) lines 41 to 47: push imports `export` (18DEC), `loader` (14DEC), `line_state_v15` (15DEC) and `word_decisions` (20OCT). `phase5/push_loop.py` (22OCT) imports `push_supabase` (19DEC) and `loader` (14DEC).
- Read of `phase5/raw_clean.py` (19DEC): it re-exports `raw_clean_v15` (19DEC). Read of `phase5/lines_v4.py` (14DEC): star import of `lines_v3` (06DEC) plus its own `split`.
- Read of `pipeline/raw_flag.py` (21DEC) line 41: it sets `score.BIG` and `score.OUT`. It calls `is_raw_final.step`. Read of `is-raw-cleanup-16DEC2026/is_raw_final.py` (18DEC): `step` does not open `key2.csv`; `main` does. `ls is-raw-cleanup-16DEC2026/review-v4/llm/key2.csv`: missing. That missing file is #654. This review did not run the raw flag.
- `git grep` of `apply_amount_reader`, `apply_keep_in_food` and `apply_word_lists`: pipeline callers are leftover writers v8, v9 and v11. `compile_line` in `phase5/helper_lists.py` (12DEC) imports `lines_v3` (06DEC).
- Read of `phase4/working_set.py` (10OCT): `sites_run` (11OCT), `qwen_tools` (09OCT) and `title_heads` (09OCT) are imported inside functions. Read of `phase4/sites_run.py` (11OCT) lines 54, 57 and 811: it imports `QWEN_SYSTEM` and `render` and uses them in `main`. Read of `tools/extract_sample.py` (21DEC): it calls `domain_run.work`. Read of `phase4/cc-templates/domain_run.py` (03NOV): it imports `apply` (08NOV) and `checks` (08NOV). Read of `checks.py` (08NOV): it imports from `phase4.extract_all`. Read of `extract_all.py` (25NOV): it imports `phase4.working_set`. No traced template run was made. Whether the template extract path opens the local-model files is still not shown.
- Read of `tools/trace/sitecustomize.py` (21DEC) and `tools/trace_report.py` (21DEC): they list missing paths and paths outside this repository. Read of `tools/trace_lines.py` (22DEC): it copies masters and runs the records steps on named addresses. Read of `tools/v15_code_copy.py` (22DEC): it `git archive`s `recipe-global-database` and links six data folders.
- Read of `tools/gate_sample.py` (22DEC): it calls `gate_verdict`. The docstring names `tools/gate_compare.py`. `ls tools/gate_compare.py`: missing. #657 holds that docstring. Read of `crawl/a6_fetch.py` (14DEC) line 50: the download imports `gate_verdict`.
- Read of `tools/used_files.py` (21DEC) `START`: it includes `phase5/build_to_classify_v15.py`. `ls` of that path: missing. `ls ingredient-cleanup/capture-v3/build_to_classify_v15.py`: exists.
- Address files: 29,225, 3,000 and 3,000 non-empty lines. `docs/results/v15-code-vs-v0-29225-counts.csv` (22DEC): 29,225 addresses asked, 28,311 recipes made on both sides. `docs/results/test-log-22DEC2026.txt` (22DEC): 1,277 passed, 9 skipped.
- `.gitignore` (23DEC): `/work/` is ignored. Result files over 1 MB are named in that file.
- `README.md` (21DEC) still says the pipeline was copied without a change in behaviour. `pipeline/README.md` (14DEC) lines 744, 780 and 819 still `cd` to `recipe-global-database`.
- `ls phase5/masters_io.py`, `phase5/paths.py`, `phase5/word_sets.py`: none exists.
- `venv/bin/python -m pipeline --help`: commands migrate, po, run, settings, templates, refresh, records, status, legacy-hygiene, harvest-redirects. Phase 1 step 7 lists dry or status modes of those commands, and records, templates extract, and the download check, as named there.
- Spec 12.3 and the 22 December notes in the options review: template step 7 of 3,000 differ under Python 3.9 and 10 under 3.13. Download check 0 differ. Review lists same rows. Those figures are v15-versus-v0, not a v0.1 baseline.
- Backlog cache after `python3 -I tools/backlog_sync.py pull` from `recipe-global-database`: #641, #650, #651, #652, #653, #654, #655, #656 and #657 exist and are in Backlog.
- Search of the 25 December user messages in the finalization chat: the PO sentence found is "follow besst practice and amend the plan accordingly", after a chat about the spec test rule. That sentence does not contain the words "keep the spec test rule". Section 3.3 says the PO said on 25 December to follow best practice and keep the spec test rule. The plan sentence is not a verbatim quote of the user sentence. The preceding assistant text had named keeping the spec test rule as the proposed best practice. Whether the user sentence accepts that reading is not settled by the user sentence alone.

### 15.3 Checks not run in this review

- The full pytest command and the four capture tests. Phase 0 step 6 is the planned measurement. The 23 December Cursor rerun is not a current baseline.
- Any `pipeline records` run, `tools/full_check.py` (21DEC), template extract, download check, or other corpus command.
- The start-clone commands in 6.3. Point 14 recorded a 25 December run into a temporary folder. This review did not repeat that run.
- The `-I` `sys.path` test named in phase 0 step 3.
- A query of a dry part database for `pushed` or `push_dead`. No v0.1 part folder exists.
- A count of stored recipes that are not pushable. `tools/full_check.py` (21DEC) rebuilds pushable addresses. Spec 14.2 item 7 says every stored recipe. The size of the gap was not measured.
- Whether the 30 traced lines of phase 0a cover every operation the flow map claims. The line-selection script does not exist.
- `tools/chain_inventory.py` (23DEC) was not rerun: it writes `docs/results/*.csv`.

### 15.4 Claims that the checks support

- Kind of work in the opening: behaviour-preserving refactor, golden master, dead-code removal, consolidation, business-rule extraction. That matches spec 14.2 item 7, spec 14.3, and spec 14.1's last paragraph.
- No result change in v0.1, and known defects left to v1. Spec 14.3 step 2 says nothing else changes, not even a known defect.
- Start state in section 0 matches `git status -sb`, `test -d` and `ls` of this review.
- Interpreters, `-I` on capture, leftover pass and line writer, and `sys.executable` in `records.step` match the code.
- Capture 16 plus 2,173 lines, and the fold into one capture file, match `wc -l` and the entry file.
- The 26 leftover paths and 10,506 lines match the 23 December CSV. The lexicon caution matches: both lexicon files are unreached, and `phase5/recipe_language.py` (25NOV) imports `phase3.recipe_lang`.
- The four importers of unversioned `line_optional.py` (11DEC), the writer-test leftover loads, and the align-report loads match the source.
- `s2_phrases.py` (04SEP) is not a caller of `phase5.ingredient_lines`. The `phase5.lines` and `phase4.lines` lists match. The stem collision is real.
- Headline inventory figures in section 5 match a recount of the 23 December CSVs. Those CSVs are not a count of today's 386 tracked Python files.
- `full_check` (21DEC) output names, the 12 GB stop, and the pushable address list match the code. Acceptance 4 names `differences.csv`, which the code writes.
- `ready(db, target, domains=None)` matches. `compare_records` (21DEC) does not open `recipe_processing`. Equal recipe columns do not imply equal ready lists.
- `compare_push.py` (21DEC) and `raw_flag_compare.py` (21DEC) are not v0.1-versus-v0 checks. The plan's reading matches the docstrings.
- `code_compare.py` (22DEC) skips the raw flag. Using it only for review lists matches that tool.
- `--dry` does not merge. Capture still writes `NON-LATIN.csv`. `load_phrases` still writes `phrase_memory`.
- Download-check interpreter `venv/bin/python` and template interpreter `/usr/bin/python3` are now the same in decision 4, 6.3, phase 1 and later compares.
- Phase 0a step 2 now passes `--calls`.
- Goes for phases 2, 3, 5, 6 and 8 are named. Decision 5 keeps each run go unless the PO accepts a standing go.
- Spec differences listed in 3.3 match the spec sentences named there. Changes 2 to 8 and 10 to 13 still say the spec holds until the PO accepts them.
- `pipeline po --list` writes a CSV and returns before the Chrome step, by reading `cmd_po`. The fetch claim is still untested by a run.
- Learn and apply write template files, loop state and `state/cc-templates.db`, and read `state/phase4.db`. The plan's reason for not running them matches that read.
- `refresh --hours --dry-run` fetches sitemaps. The plan's reason for not running it matches the docstring.
- Phase 7 names the missing `phase5/build_to_classify_v15.py` start path.
- The phase 0 tools, the baseline, the flow map and the code map do not exist. The plan does not claim they exist.

### 15.5 Claims that the checks do not support, or that are incomplete

- Section 5: "384 tracked Python files". That figure matches `docs/results/version-chains.csv` (23DEC). `git ls-files '*.py'` on 25 December found 386. The two extra files are `tools/chain_functions.py` (23DEC) and `tools/date_stamp_doc.py` (23DEC). Section 5 dates the 384 figure to 23 December and says the CSVs are not final. A reader of the current tree who takes 384 as today's count would be wrong. Phase 0 step 2 reruns the inventory. The plan does not name today's 386.
- Section 3.3: "the PO said on 25 December to follow best practice and keep the spec test rule." The user sentence found is "follow besst practice and amend the plan accordingly". The plan sentence adds "keep the spec test rule". That addition is not in the user sentence. Changes 1 and 9 now match spec 14.4 and spec 14.3 step 6. Whether the PO accepted those spec sentences by that user line is not shown by the user line alone.
- Opening: "one standalone file per pipeline step". Spec 14.2 and the PO sentence ask for SINGLE files, not chains. The plan's own 3.1 and 3.3 change 10 say several steps still load more than one file. The title states the spec target. The body states a weaker reading. Both cannot be the acceptance bar at once. Until the PO accepts change 10, the spec sentence holds.
- Acceptance 2 covers the 29,225-address sample. Acceptance 4 covers the full check of pushable recipes. Spec 14.2 item 7 says every stored recipe and every ingredient line is the same as in v0. Spec 14.3 step 5 says the full check rebuilds all pushable recipes. The spec itself has two bars. The plan follows the full-check tool. It does not say what happens to stored recipes that are not pushable. The count of those recipes was not measured.
- Acceptance 7 and spec 14.3 step 1 keep the review lists. Phase 1 does not write them. `pipeline records --dry` returns before `review_files`. `--review-files` is for a run on all recipes, after a merge. Section 3.3 change 13 records the deferral. Until the PO accepts it, spec 14.3 step 1 holds. A family check that compares only recipes and ready lists can miss a review-list change. Phase 2's family check does not include the review lists. Whether leftover output is fully represented in the recipe columns that `compare_records` (21DEC) reads is not shown: that tool reads `recipes` only.
- Phase 0a step 5 lists flow-map files for load, capture, leftover, line writer, raw flag, push, templates and shared helpers. Section 3.1 also names review files, template learn, template apply, download, download check and refresh as steps. The per-step flow-map list omits review files, download, download check and refresh. Phase 0a traces ingredient lines through `pipeline records`. That trace does not run download, refresh, or the review-file scripts. Business-rule extraction for those steps is not in the written file list. Phase 8 maps every file and function. That later map is not the phase 0a rule list.
- Phase 0a step 1 chooses about 30 English lines. No check in this plan measures whether those lines cover every operation the map claims. The script does not exist. Coverage is unmeasured. Later on 26 December this pick was dropped: every English line is checked for coverage, and the written guide uses a short example set.
- Download-lane acceptance is the download check on 3,000 saved pages, plus tests. `tools/gate_sample.py` (22DEC) is a test tool that no download runs. The plan says that. A rename of `fetch/overnight_capture_v2.py` (05DEC) is not checked by a download run. Section 3.3 change 5 records that download is not run. Until the PO accepts it, spec 14.3 step 1 holds.
- Phase 5 traces the first 3,500 addresses. That is not the 29,225-address sample and not the full check. The plan uses it as a layout check that no old file is opened. It is not a second golden master of all sample recipes.
- `tools/compare_records.py` (21DEC) `--help` has no `--by-key`. The plan is right to drop the flag. The tool docstring still names `[--by-key]`. A reader of the docstring would look for a flag the code does not have. #657 does not name this docstring.
- Spec 14.1 still says the capture imports both optional-line files, and that leftover versions are about 10,700 lines. Current capture imports only `line_optional_v15` (14DEC). The CSV leftover count is 10,506. This plan does not repeat those two spec figures as current facts. The spec text is stale on those two points. This review does not edit the spec.
- Point 14 says the plan text can be carried out for phase 0. Section 10 paste text starts a later chat only after point 14. The PO of this review said build and prompt work will not proceed before this review. The paste text does not name point 15.

### 15.6 Omissions

- Today's tracked Python count, 386, against the inventory CSV count, 384.
- Flow-map files for review files, download, download check and refresh, or a sentence that those steps are outside the 30-line map.
- Review-list compare after each family, or a shown proof that the recipe compare covers leftover review output. That proof was not found: `compare_records` (21DEC) reads `recipes` only, and `--dry` does not write the review lists.
- A bar for stored recipes that the full check does not rebuild, if spec 14.2 item 7 is read as every stored recipe.
- The stale `[--by-key]` docstring of `tools/compare_records.py` (21DEC).
- Point 15 in the section 10 paste text.
- A measured coverage check for the 30 traced lines.
- A query of dry part databases for `pushed` and `push_dead`. The plan already says `ready` skips a URL only when those tables exist. Whether a dry part database has them is still unqueried, because no part folder exists.

### 15.7 The four parts of the stated kind of work

Dead-code removal, as planned:
- The 26 leftover family files are unused copies according to the 23 December CSV, with the lexicon caution already in the plan. Tests still load some of them. Phase 2 rewrites those tests and keeps them. That matches spec 14.3 step 6 and spec 14.4, as the plan now writes them.
- `phase5/line_optional.py` (11DEC) remains pending. Current capture and writer import the v15 function. Extra leftover importers exist. Deletion still needs the four importers, the align report, and the e2e test.
- Local-model files are still marked reached in the CSV. The template extract path to those files is still not shown. Phase 1 step 4 is the settle.
- Unreached Python files are planned for phase 4. The 103 figure matches the 23 December CSV recount. `tools/unreached_files.py` does not exist. Unused data files stay with #652. Spec 14.2 item 6 does not limit removal to Python. Section 3.3 change 12 records that. Until the PO accepts it, the spec holds.
- Versioned names that are the only file of their step are planned for rename or fold: capture, leftover, writer, `overnight_capture_v2` (05DEC), raw-flag files.

Consolidation, as planned:
- Identical families can become one file only after module values are compared. Phase 2.6 step 2 adds that check. `tools/chain_functions.py` (23DEC) today compares function trees only.
- Differing families cannot collapse to one behaviour without a result change. Spec 14.1 requires keeping each differing behaviour. Phase 2.6 does that. After the merge, one file can still hold two readings of `split` or `extract`. The goal "read top to bottom" is only partly met while both behaviours remain. The plan says that, and leaves the choice to v1.
- Run-time patches: removing `apply_*` is safe only if a call trace shows they are unused. That trace does not exist. Replacing `score.BIG` and `score.OUT` with arguments is a real patch removal. Merging `cc_loop_v2` (07DEC) into `cc_loop` (03NOV) is consolidation.
- Capture becomes one file. Records still starts capture, leftover and writer as separate programs. Consolidation of versions is not the same as one program per step.
- Shared helpers under 1A stay single files. Decision 1 still blocks phase 2.6 and phase 3.
- After phase 2 as written, leftover pass still imports the capture body and helper files. Push still imports `loader` (14DEC) and other files. Template extract still loads `domain_run` (03NOV), `apply` (08NOV), `checks` (08NOV) and `working_set` (10OCT). Download still starts more than one file. Those chains are named in 3.3 change 10.

Golden-master testing, as planned:
- A golden master for this work is today's v0 behaviour on a frozen address list, saved before any edit, then compared after each edit. Phase 1 is that baseline. It has not been run. No baseline folder exists. Spec 12.3's v15-versus-v0 check is not a v0.1 baseline.
- The sample compare command matches `compare_records --help`. The tool compares by URL and then by line keys. `is_raw` is compared.
- The full check compares rebuilt pushable recipes with stored `state/phase5.db`. Phase 1 adds a v0 full check. If that run is not empty, the plan asks the PO to accept "the same differences as v0". That is 3.3 change 4. The v0 full check was not run here.
- Review lists, template extract and download check are separate goldens. Template compare uses `/usr/bin/python3`. Download check uses `venv/bin/python`. Both sides of each compare use one interpreter. That matches the plan as now written.
- Ready, held and pushable counts need `tools/ready_counts.py` (26DEC). The tool does not exist. The specified call now matches `ready(db, target)`.
- Untraced commands may use files no traced run opens. The plan does not delete on the trace alone. Tracing those commands through their tests is a substitute. It is not the spec's run of every command on the sample. 3.3 change 5 records that.
- The sample is 29,225 addresses, not all recipes. Phase 2.6 refuses to merge behaviours merely because the sample shows no difference. That is required if results must stay the same.
- Review lists are not in the phase 1 baseline. Family checks do not compare them. Phase 6 compares them from the start clone and the final code. That is a later golden master, not the spec's baseline keep.

Business-rule extraction, as planned:
- Phase 0a asks for every operation, its order, and the business rule it carries, from code and from a traced run. That is the right extraction for PO review of the recipe path.
- The rule text comes from comments and docstrings that name a PO ruling, or from part B of `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC) matched by reading, or else "no ruling found". Part B is still a proposal until the PO marks it. `CLAUDE.md` (23DEC) says part B holds until the PO decides where rulings live.
- Phase 0a marks become v1 backlog items. v0.1 still ships today's behaviour. That matches "no result change".
- Phase 2.6's differing-behaviour list is a second extraction: two current behaviours for one operation. That is the right PO input for v1.
- Spec 14.3 step 7 asks for annotation of every file and function after the merge. Phase 8 plans that. `tools/code_map.py` does not exist.
- The 30-line recipe trace does not extract download, refresh, or review-file rules, as 15.5 says.

### 15.8 Standalone, streamlined, MVP, architecture

A standalone pipeline, in the sense of this repository doing the work without the old tree, is not the v0.1 target in this file. Backlog work still runs from `recipe-global-database` until v0.2. Spec section 15 is that later move. This file still tells the new chat to read the spec in the frozen repository. Decision 10 notes that the default record place is section 14 of that review doc.

A standalone pipeline, in the PO sentence of 23 December, is SINGLE files, not chains of loaded files. This plan does not deliver that sentence unless the PO accepts 3.3 change 10. After a successful v0.1 as written, a reader would still meet helper files, a leftover-pass chain, a template-extract chain, a push chain, and a download chain.

A streamlined pipeline, in the sense of one current file per recipe-path family, no version chains of those families, no run-time patches, and unused copies removed, is what phases 2 and 4 plan. That is the core cleanup. Inherited directories go only after the PO approves a path list. Decision 2 is still open.

For this MVP, the right architecture is the spec's: no result change, one family at a time, golden master, PO review of maps. Adding a product fix, a single Python version, or a collapse of two behaviours would leave that MVP. Spec 12.3 and spec 14.3 step 2 already refuse those changes in this version.

The architecture can be improved without a second refactor, by closing the coverage and acceptance gaps in 15.9. Those improvements keep the same kind of work.

### 15.9 Reasonable improvements

These are gaps found by the checks above. They are not a proposal to rewrite the pipeline.

- Settle 3.3 change 10 before treating the title "one standalone file per pipeline step" as the acceptance bar. Either the PO accepts the entry-file reading, or later phases fold the remaining chains the spec named. Folding those chains is extra work. It is not required for a same-result cleanup. It is required if the PO sentence "SINGLE files, not chains" still holds.
- Put the review lists into the baseline, or keep 3.3 change 13 as an open PO choice. Spec 14.3 step 1 currently holds. Add a review-list compare to the family check, or show that a recipe compare covers leftover review output. That proof is not in the current tools: `compare_records` (21DEC) reads `recipes` only, and `--dry` does not write the lists.
- Name the two spec bars for "same results": every stored recipe in 14.2 item 7, and all pushable recipes in 14.3 step 5. Measure how many stored recipes the full check does not rebuild. That count was not made in this review.
- Add flow-map files for every step 3.1 names, or write that download, refresh and review-file rules are outside the 30-line map and wait for phase 8.
- In phase 0, rerun the inventory and replace the 384 figure with the new tracked count. Name that today's `git ls-files '*.py'` is 386.
- Correct the `compare_records.py` (21DEC) docstring so it no longer names `[--by-key]`. That is a tool-text defect, like #657. It is not a plan-command defect.
- Keep two interpreters in v0.1. Spec 12.3 records that a change would change template results.
- Keep both differing behaviours in v0.1. Spec 14.1 requires that.
- Do not treat the 22 December v15-versus-v0 files as the v0.1 golden master. The v0.1 baseline has not been run.
- Update the section 10 paste text so a later chat also requires this point 15, if the PO keeps the gate that build and prompt work wait for this review.

### 15.10 What must happen before build or prompt work

- This point 15 is now in the file. The PO asked that build and prompt work wait for this review.
- Phase 0 still writes tools that do not exist. Point 14's command checks still hold. Phase 0 still needs no run go.
- Later phases still wait for the open PO decisions: shared helpers, folder layout, the open 3.3 changes, where results are recorded, where the baseline is kept, whether one standing phase 2 run go is allowed, and each run go and deletion go.
- The coverage gaps in 15.5 and 15.6 are not closed by this review. Closing them is plan-text work, or a PO choice where the spec and the plan differ.
- No v0.1 code change, deletion, or corpus run was made for this review.

### 15.11 Open PO decisions after this review

- Shared helpers A or B. Decision 1 recommends A. This decides whether phase 2.6 keeps one helper file or copies helpers into callers.
- Folder layout. Decision 2 proposes lane folders. This decides whether phase 3 may move files, after a path list is approved.
- The open 3.3 changes, including "one file per step" as one entry file, review lists deferred to phase 6, commands not run on the sample, and the full-check bar.
- Where v0.1 results are recorded. Decision 10.
- Where the baseline is kept. Decision 11.
- Whether a standing phase 2 run go is allowed, or each sample run needs its own go.
- Whether the 25 December user sentence "follow besst practice and amend the plan accordingly" is the acceptance of spec 14.4 and spec 14.3 step 6. The plan already writes those spec sentences as decided. The user sentence does not quote them.
- The run goes and deletion goes, when those phases are reached.

The build did not start.

## 16. PO reading of "one file per step" (25 December 2026)

PO, 25 December, in this chat: "what we were trying to avoid was the v3_15 that loade from v3_14 and v3_13 and etc. not a v3_15 that loads external files not core to the v3_15 file itself". Asked whether that reading should be written into this handover, the PO answered "yes".

That reading is now in 3.1 and in 3.3 change 10. Points 13, 14 and 15 stay as written. They record the earlier reviews, when this reading was still open.

Checks of the current capture, made before this point was written:
- `ingredient-cleanup/capture-v3/CC__capture_v3_15.py` (14DEC) line 13 imports `main` from `CC__capture_body_v3_15` (15DEC). It does not import `CC__capture_body_v3_14c` (13DEC), `_v3_14a` (13DEC), `_v3_12` (11DEC) or `_v3_8` (06DEC).
- `CC__capture_body_v3_15.py` (15DEC) lines 93 to 106 import current helpers: `line_heading_v15` (14DEC), `brand_split_v15` (14DEC), `raw_clean_v15` (19DEC), `helper_lists` (12DEC), `helpers_ship_v15` (14DEC), `line_optional_v15` (14DEC), `optional_line_key_v15` (14DEC), `masters_io_v15` (14DEC) and `line_state_v15` (15DEC).
- `ingredient-cleanup/capture-v3/leftover_pass_v15.py` (14DEC) line 96 imports the current capture body. Lines 98 to 101 import current helpers.
- `phase5/loader_v2.py` (26NOV) line 51 imports `ingredient_lines_v2` (25NOV). `phase5/ingredient_json_write_v15.py` (19DEC) line 110 imports `ingredient_lines_v15` (14DEC). Those are two current versions of one helper in one records run. Phase 2.6 still merges that family, and keeps each differing behaviour.

Decision 1, shared helpers A or B, stays open. This reading allows a step to load a helper. It does not choose whether that helper is one shared file or a copy in each step.

The build did not start.

## 17. PO decisions of 25 December, walkthrough

Point 16 left decision 1 open. Later on 25 December the PO walked the open choices and decided them, except the standing phase 2 go.

Decided:
- Shared helpers: A, one helper file.
- Folder layout: the lane proposal. The path list is still approved before any move.
- Drop `--by-key`. The tool has no such option and already compares by key.
- Push list and raw flag: local v0-versus-v0.1 checks. Supabase is not the reference.
- Full check: run with v0 first, then compare. If stored rows already differ, the bar is the same differences as v0.
- Baseline: skip the live commands.
- Flow map before the cleanup.
- Family check: saved baseline, then `pipeline records --dry`.
- Capture file: `capture.py`.
- Data scripts may stay beside the data they write.
- Unused data files stay with #652.
- Review lists: save sample copies in the baseline, leave the live PO files unchanged, compare after each family.
- Results recorded in this repository.
- Baseline kept in `work/v0.1-baseline`. `work/` is not cleared until v0.1 is accepted.

Not decided:
- Standing go for the phase 2 sample compares. The PO said this depends on the plan and on what the documentation will show. Until then, each run needs its own go.
- Each run go and deletion go, when that phase is reached.

PO, 26 December: wait until after the baseline before deciding the standing go. After phase 1 the PO is asked again. Until that later answer, each run needs its own go.

PO, 26 December: keep the 99 stored recipes that the full check does not rebuild, unused through v0.1. Do not rebuild them and do not remove them in v0.1. After the pushable list is settled, decide whether to re-ingest them. #661.

PO, 26 December: wait for the layout path-list CSV, then approve or change it. No file moves before that approval.

PO, 26 December: wait for the unreached-file CSV, then approve or change it. No unreached-file deletion before that approval.

PO, 26 December: name the v0.1 results file in phase 9, not before. A decision that needs data not yet written is not asked now.

PO, 26 December: phase 0a chooses lines for coverage, including rare lines. The earlier pick of about 30 frequent lines, each found in more than one recipe, is not used.

Phase 0a, as discussed on 26 December: every English line is checked so a rare line is not missed. Only a short set of example lines is written up. Different kinds of line take different paths. The pipeline overview stays one chart. The tools must be changed for the full-line coverage pass before the run.

This handover is the source for a later build plan. It is not yet that build plan. Phase 0 tools do not exist. The phase 1 review-list step names the two review-file scripts and the masters copy; how the eight part databases of a dry sample run are given to one HEADINGS write is not yet named. The flow-map file list in phase 0a still omits review files, download, download check and refresh. Section 5 still quotes 384 tracked Python files from 23 December; `git ls-files '*.py'` on 25 December found 386. The standing go is open. Section 10 paste text now names points 14 to 17.

The build did not start.
