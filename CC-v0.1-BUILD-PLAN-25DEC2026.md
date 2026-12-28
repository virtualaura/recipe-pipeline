# v0.1 build plan: one current file per pipeline step

**28 December: the build file is now `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PIPELINE-BUILD-28DEC2026.md`.** This plan keeps the commands and bars of v0.1 (section 6).

Written 25 and 26 December 2026, from `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` ("the handover") and its points 13 to 17. The handover stays the source of the decisions and reviews. Where this plan and the handover differ, this plan holds the current reading and names the check.

The build has not started. No tool named here as new exists. No corpus command was run to write this plan.

How to read a check: "read of X" is a source read; "test" is a run on a throwaway fixture; "query" is a read-only query of a database in `state/`. All were made on 25 December in the plan-writing chat, unless a sentence says otherwise.

## 1. Start

A later build chat starts in `/Users/laura/GitHub-mini2025/recipe-pipeline` and reads, in this order:

- this file;
- the handover, with points 13 to 17;
- `CLAUDE.md` (23DEC) and `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC);
- `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md` ("the spec"), section 14. Section 13 is read only to keep v1 work out.

Start-state commands:

```
git status -sb
git log --oneline -5
git rev-parse HEAD
```

State on 25 December, from those commands: `main...origin/main [ahead 9]`, HEAD `6011b13`; the handover modified; `CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md` and `CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md` untracked. This file is a further untracked file. The build chat records what it finds and does not commit or revert those files without asking.

Phase 0 can start from this plan and needs no run go. Every later phase waits for the go it names. A phase starts only when the one before it is accepted.

## 2. Rules

- **No result change.** Recipes, ingredient lines, the raw flag, ready and held lists, review lists, template output and download-check output stay the same. A known defect goes to the backlog, not into v0.1.
- **Two differing behaviours are never collapsed into one.** Each stays for the caller that uses it today. The PO chooses in v1.
- **One current file per step.** A step file imports no older version of itself. It may import helpers (PO, 25 December).
- **Shared helpers are one file each**, one version, imported plainly, never patched (PO, 25 December, choice A).
- **No new version files.** No `_vN`, `_new`, `_old` or `_copy` name.
- **Data scripts may stay beside the data they write.** Unused data files stay with #652 (PO, 25 December).
- **Protected actions** are those of `CLAUDE.md` (23DEC). Each needs its own PO go: pushes, network fetches, Supabase writes, corpus runs, deletions, stopping processes not started in the session, hand edits of `input/masters/`.
- `recipe-global-database` **is frozen.** Only backlog commands run from there.
- **Evidence.** Every claim names its check. Counts come from a saved script that writes a CSV. What code happens to do is not presented as a product rule.
- **Result files over 1 MB stay out of git.** Full lists go in `work/`; only counts and differences go in `docs/results/`.
- **No test case is removed** (PO, 25 December). A test that loads a file about to be deleted is rewritten first.
- **Commits** are local, by named path, after each build and each run's result. Messages end with the attribution line given by the session.
- **A point found and not done** gets a backlog item before the turn ends.

## 3. Goal and acceptance

### 3.1 Goal

Each step has one current file without a version in its name. No file loads an older version of its own step, no file patches another at run time, no code of the dropped local-model approach is loaded, and no leftover version file remains.

The steps are: load, capture, leftover pass, review files, line writer, raw flag, push, template learn, template apply, download, download check, refresh. Leftover pass, review files, push, the template steps and download may still load or start more than one current file.

### 3.2 Acceptance, with the command that measures each line

The commands are written in full in section 6.

1. **Layout.** `tools/chain_inventory.py` (23DEC), after its fix, shows no family with more than one reached file and 0 patches in reached files. `tools/trace/trace_files.py --removed` shows 0 opened files from the removed list, in every traced run.
2. **Recipes on the sample.** `tools/compare_records.py` (21DEC), run in both directions, shows 0 differences and no "not in B" count, on the 29,225 addresses. `is_raw` is one of the compared columns.
3. **Ready, held, skipped.** `tools/ready_counts.py compare` shows 0 rows. The ready list is the push list.
4. **Full check.** `differences.csv` and `totals.csv` of v0.1 equal those of v0 (6.4).
5. **Template step.** `tools/jsonl_compare.py` (22DEC) shows 0 differences on 3,000 addresses, both sides with `/usr/bin/python3`.
6. **Download check.** `tools/jsonl_compare.py` (22DEC) shows 0 differences on 3,000 saved pages, both sides with `venv/bin/python`.
7. **Review lists.** `tools/review_copies.py compare` shows 0 differences for the five sample copies. The live files in `input/masters/not-main/` are not written.
8. **Tests.** Every test of the phase 0 result has the same result at the end. New and rewritten tests are listed by name.
9. **Files.** `tools/unreached_files.py` shows 0 tracked Python files that are none of: reached by a command, a test, a review tool under `tools/`, a data script beside its data.
10. **No local-model code.** No traced run opens `gold_exam.py` (09OCT), `gold_set.py` (08OCT), `qwen_examples.py` (09OCT), `qwen_tools.py` (09OCT), or the model run of `sites_run.py` (11OCT).
11. **Maps.** The code map check and the flow map check each show 0 rows, and the PO has reviewed both maps.

### 3.3 The two spec bars for "same results"

- Spec 14.2 item 7: "Every stored recipe and every ingredient line is the same as in v0."
- Spec 14.3 step 5: the full check "rebuilds all pushable recipes".
- **Accepted bar (PO, 25 December):** the full check runs with v0 first. v0.1 must then give the same differences as v0.
- **What the full check does not rebuild: 99 stored recipes, all English.** Query of `state/phase5.db` against the address list the full check builds (`rec.groups` on the pushable list):
  - 914,569 recipes are stored; the full check asks for 946,571 recipe addresses.
  - Of the 99, 94 have no row in the pushable list and 5 are marked not pushable there.
  - 32,101 asked addresses have no stored recipe. How many of them the loader skips is not known until the v0 full check runs.
- v0.1 writes nothing to `state/phase5.db`, because every run uses `--dry` or runs the full check without `--merge`. The 99 rows therefore stay as stored. Whether v0.1 would rebuild them the same is not measured.
- **PO, 26 December:** keep the 99 stored and unused through v0.1. Do not rebuild them and do not remove them in v0.1. After the pushable list is settled, decide whether to re-ingest them. #661 holds that later decision.
- Phase 0 saves this query as `tools/stored_not_rebuilt.py` (26DEC), so that the count has a script and a CSV.

### 3.4 Decided changes from spec section 14

All decided by the PO on 25 December; recorded in handover 3.3, 4 and point 17. None is asked again.

- The spec test rule holds: same result, no test removed, old imports replaced by the single remaining file.
- `--by-key` is dropped: that flag does not exist on `tools/compare_records.py` (21DEC), which already compares by key.
- Push list and raw flag are local v0-against-v0.1 checks. Supabase is not the reference.
- Full check: the same differences as v0.
- The live commands are skipped for the baseline: download, `pipeline po`, `refresh --hours`, push, template learn, template apply.
- A flow map is made before the cleanup.
- The family check is `pipeline records --dry` against the saved baseline.
- The capture file is named `capture.py`.
- "One file per step" means no load of an older version of the same step.
- Data scripts stay beside their data; unused data files stay with #652.
- Review lists are saved as sample copies in the baseline and compared after each family.
- Folder layout: the lane proposal, with the path list approved before any move.
- Results are recorded in this repository. The baseline stays in `work/v0.1-baseline`, and `work/` is not cleared until v0.1 is accepted.

## 4. Open decisions and goes

The standing go for the phase 2 sample compares was answered on 26 December: wait until after the baseline. Until that later answer, each run needs its own go. Each other go is asked when its phase is reached.

- **Standing go for the phase 2 sample compares (PO, 26 December: wait until after the baseline).** After phase 1 has measured run time and disk use, the PO is asked again: one go for the about 18 to 20 sample runs, or one go per run. Until that later answer, each run needs its own go.
- **Run go, phase 0a.** The coverage pass over every English line, the traced run of the example recipes, and the read of `state/phase5.db` that picks those lines. Writes: `work/flow-map/`, `docs/flow-map/`, `input/masters/helper-files/NON-LATIN.csv`.
- **Run go, phase 1.** The baseline. Writes: `work/v0.1-baseline`, `work/v0.1-baseline-untraced`, `work/v0.1-trace`, `work/full-N` (removed by the full check itself), `NON-LATIN.csv`, and these files in `reports/phase4/`:
  - `pipeline-refresh-drop-tail.csv` and `pipeline-refresh-drop-tld.csv`. Neither exists in this repository today (`ls`). The first is the list of sites that a real `drop-tld` keeps (read of `pipeline/drop_tld.py` (14DEC)), so creating it has an effect after the trace. Any other file written by a dry mode is listed from the trace.
- **Deletion go, leftover version files** (before phase 2). The list is in phase 2, completed by phase 0.
- **Run goes, phase 2.** One sample run per family or sub-step, the 3,000-address template compare where named, the 3,000-page download check in 2.8. Same writes as the baseline sample run, into `work/v0.1-check-NAME`.
- **Deletion go, local-model files** (end of 2.7).
- **Approval of the layout path list** (before any move in phase 3). PO, 26 December: wait for the path-list CSV, then approve or change it.
- **Run goes, phase 3.** After each lane: one sample run, and the template or download-check compare of that lane.
- **Approval of the unreached-file list, with its deletion go** (phase 4). PO, 26 December: wait for the unreached-file CSV, then approve or change it.
- **Run go, phase 5.** One traced run on the first 3,500 addresses.
- **Run go, phase 6.** Full check, sample run, template compare, download check.
- **Run go, phase 8.** The phase 0a trace again, with the final code.
- **Name of the results file** (phase 9). PO, 26 December: wait until phase 9. `docs/v0.1-RESULTS.md` remains a proposal, not a PO choice.

Every run that includes capture rewrites `input/masters/helper-files/NON-LATIN.csv` (read of `CC__capture_body_v3_15.py` (15DEC), end of its main function). `load_phrases` in `phase5/lines.py` (25NOV) also runs `CREATE TABLE IF NOT EXISTS phrase_memory` on `state/phase4.db`; the table exists (query), so nothing changes.

## 5. What is there today

### 5.1 Counts

- Tracked Python files: 386 (`git ls-files '*.py' | wc -l`). `docs/results/version-chains.csv` (23DEC) has 384 rows. The two missing from it are `tools/chain_functions.py` (23DEC) and `tools/date_stamp_doc.py` (23DEC). Phase 0 reruns the inventory after its fix.
- From the 23 December inventory files, recounted: 194 reached and 190 unreached files; 23 families with more than one file; 44 reached files in them (12,728 lines); 26 leftover files (10,506 lines); 38 patches in reached files; 29 differing and 60 same-code functions.
- Unreached and not a test: 103, of which 62 are already under `tools/`.
- Address files, non-empty lines: `docs/results/sample-29225-addresses.txt` (22DEC) 29,225; `docs/results/template-sample-3000-addresses.txt` (22DEC) 3,000; `docs/results/gate-sample-3000-pages.txt` (22DEC) 3,000.
- Recipes made from the sample on 22 December: 28,311 (`docs/results/v15-code-vs-v0-29225-counts.csv` (22DEC)). That was v15 against v0. It is not the v0.1 baseline.
- Free disk: 193 GB (`df -h`).

### 5.2 Interpreters

- `venv/bin/python`, 3.13.7: `pipeline` commands, records, tests, the download check, the tools.
- `/usr/bin/python3`, 3.9.6: the template step and `pipeline/templates_probe.py` (08DEC). Spec 12.3 records that template output differs between the two versions, so v0.1 keeps both.
- Capture, leftover pass, line writer and the two review-file scripts are started with `-I` (read of `pipeline/records.py` (21DEC)).

### 5.3 Missing tools

`ls` finds none of these: `tools/ready_counts.py` (26DEC), `tools/trace/run_traced.py` (26DEC), `tools/trace/trace_files.py` (26DEC), `tools/unreached_files.py`, `tools/layout_plan.py`, `tools/flow_map_lines.py` (26DEC), `tools/line_trace.py` (26DEC), `tools/code_map.py`. `docs/flow-map/`, `docs/code-map/` and `work/v0.1-baseline` do not exist either.

### 5.4 Findings of this chat that change the handover's method

- **A trace set only in the main process misses pool workers.** Test, on both interpreters, with and without `-I`: an audit hook in the parent recorded nothing from `ProcessPoolExecutor` workers, because both interpreters start workers as fresh processes. `tools/extract_sample.py` (21DEC), `tools/gate_sample.py` (22DEC) and `pipeline/raw_flag.py` (21DEC) do their work in such pools. With the handover's trace, the template and local-model files would look unopened, and could be deleted by mistake. The same test with the hook added to `multiprocessing.spawn.get_command_line` recorded the workers in every case, including `-m` targets.
- `tools/compare_records.py` (26DEC) **(21DEC) can pass when a recipe is missing.** Test: a two-recipe database against a one-recipe database exits 0 and prints "not in B: 1"; the reverse direction prints nothing about the missing recipe. The exit code alone is not the bar. Both directions are run and the printed counts are read.
- **The same gap affects the full check.** A rebuilt recipe with no stored row is counted in `totals.csv` and not listed in `differences.csv`. Both files are compared.
- **No tool compares** `recipe_processing`, although the push exports it (read of `phase5/export.py` (18DEC)). `tools/ready_counts.py` (26DEC) adds that compare.
- **"Same code" is not "same behaviour".** Of the 60 same-code functions, 28 read a module-level name whose definition or import differs between versions (parse of the files listed in `docs/results/chain-function-diffs.csv` (23DEC)). Example: `_number` in `phase5/quantities.py` (25NOV) and `phase5/quantities_v15.py` (14DEC) reads different `FRAC` and `WORDS` definitions. The module-value compare is therefore built in phase 0, not in 2.6.
- **The start list of** `tools/used_files.py` (26DEC) **(21DEC) must follow every rename.** It skips a missing entry without a message. No pipeline file outside the tests names the push programs (`git grep` in `pipeline/`), so they count as reached only through that list. If the list is corrected only in phase 7, as the handover says, moved push files would appear as dead code in phase 4.
- **One loader file conflicts with an existing test.** `test_import_does_not_load_the_old_flow` in `phase5/test_loader_v2.py` (25NOV) asserts that the load step does not load `phase5.loader`. Phase 2.1 says how it is rewritten.
- **File names are written into data.** The loader stores "loader_v2 (line_rules_v2, ingredient_lines_v2)" and "phase5/loader_v2.py" in `recipe_processing`. The review-list scripts write their own file name, the date and the run folder into the `review` column. Phase 2 and 6.3 handle both.
- **Pinned-file tests do not run here.** The seven old commits they compare with are missing from this repository (`git cat-file -e`), and those tests skip when git cannot find the commit. They do not block a rename.

### 5.5 Known inventory errors

`tools/chain_inventory.py` (23DEC) lines 57 to 59 count an imported name as a module when it matches a file name. Known cases: `phase5/line_optional.py` (11DEC) (false reached file), `phase3/s2_phrases.py` (04SEP) and `is-raw-cleanup-24NOV2026/is_raw_full.py` (25NOV) (false callers). The caller lists in phase 2 come from parsing the import statements, not from the inventory's imports column.

### 5.6 Stale handover sentences, with the current rule

- Section 9, "copied to the place of decision 11 with a committed manifest": the baseline stays in `work/v0.1-baseline`.
- Section 6.3, `tools/code_compare.py` (22DEC) and `tools/review_lists_compare.py` (22DEC) for the review lists, and the start clone: **none of the three is used in v0.1.** The review-list check is `tools/review_copies.py` (26DEC) on the kept sample folders.
- Decision 9, which names `tools/code_compare.py` (22DEC) as a writer of `NON-LATIN.csv`: phase 6 runs the full check and the sample run; those two write it.
- Section 6.3, ready target "as `target_of` writes it": a fixed text is used (6.2). No connection string is needed.
- Section 5, 384 files: 386 today.
- Phase 0a step 5, eight flow-map files: twelve files now (phase 0a).
- Phase 1 step 6, "not yet named": named in 6.3.
- Phase 2.6 step 2, module values: moved to phase 0.
- Phase 3 step 4, "the old folders are empty afterwards": not so. `phase4/cc-headless/loop` holds 15 ignored run files that `git mv` leaves behind (`git status --ignored`).
- Phase 7 step 1, start list: moved to each rename.
- Section 11, "a durable copy" and "decision 1 now carries a recommendation": both are decided, as in 3.4.
- Points 13, 14 and 15 call several decisions open. They are historical reviews. Point 17 holds the decisions.

## 6. Tools and commands

### 6.1 Existing tools

`--help` was run for the first three; the others were read, because they take positional arguments only.

```
venv/bin/python tools/compare_records.py A B --out OUT.csv
venv/bin/python tools/full_check.py OUT_DIR --parts 8
venv/bin/python tools/chain_inventory.py
venv/bin/python tools/chain_functions.py
venv/bin/python tools/used_files.py
/usr/bin/python3 tools/extract_sample.py URLS OUT.jsonl
venv/bin/python tools/gate_sample.py PAGES OUT.jsonl
venv/bin/python tools/jsonl_compare.py NAME A.jsonl B.jsonl
```

- `tools/full_check.py` (21DEC) writes `differences.csv` (no header row), one `round-{k}.json` per round, and `totals.csv` after the last round. It stops before a round when less than 12 GB is free; the same command continues from there. A run without `totals.csv` is not complete.
- `tools/jsonl_compare.py` (22DEC) writes `docs/results/NAME.csv`.
- The docstrings of `tools/compare_records.py` (21DEC) (line 1 names a `--by-key` flag that does not exist), `tools/full_check.py` (21DEC) (`rounds.csv`) and `tools/gate_sample.py` (22DEC) (`tools/gate_compare.py`) are wrong. Phase 0 corrects the text only (#657).

Test commands. The groups do not depend on each other and run side by side:

```
venv/bin/python -m pytest -q tests --import-mode=importlib -p no:cacheprovider --junitxml=work/v0.1-tests/STAGE-shared.xml
venv/bin/python -m pytest -q pipeline --import-mode=importlib -p no:cacheprovider --junitxml=work/v0.1-tests/STAGE-pipeline.xml
venv/bin/python -m pytest -q phase4/cc-templates phase4/cc-headless --import-mode=importlib -p no:cacheprovider --junitxml=work/v0.1-tests/STAGE-templates.xml
venv/bin/python -m pytest -q phase5 --import-mode=importlib -p no:cacheprovider --junitxml=work/v0.1-tests/STAGE-phase5.xml
venv/bin/python -I ingredient-cleanup/capture-v3/test_CC__capture_v3_15.py
venv/bin/python -I ingredient-cleanup/capture-v3/test_leftover_pass_v15.py
venv/bin/python -I ingredient-cleanup/capture-v3/test_build_to_classify_v15.py
venv/bin/python -I ingredient-cleanup/capture-v3/test_optional_align_e2e_v15.py
```

The 22 December log records 1,277 passed and 9 skipped for the single full command. The suite was not run for this plan. Phase 0 runs the single full command of handover 6.1 once, to confirm that the four groups give the same tests and results. The capture tests print `fails 0`, not a pytest count. After a rename or move, the new paths are used.

### 6.2 New tools

Each is written in phase 0 unless a phase is named. Writing them and running their fixture tests needs no go. Running them on corpus data needs the go of the phase. Tests are in `tests/`, under the name given.

- `tools/trace/run_traced.py DIR [--calls LINES.csv] [--coverage CSV] [-I] SCRIPT | -m MODULE ARGS`
  - Reads: the target. Writes: one file per process in `DIR`.
  - Records the audit events `open`, `import`, `sqlite3.connect`, `subprocess.Popen` and `os.remove`, then runs the target with `runpy`. Works on 3.9 and 3.13.
  - Adds the hook to pool workers through `multiprocessing.spawn.get_command_line` (5.4). This happens only in a traced run; pipeline code is not changed.
  - Matches the target's own start: with `-I`, the tracer itself is started with `-I` and adds nothing to `sys.path`; without it, `sys.path[0]` is the script's folder, or the working folder for `-m`.
  - `--calls` (full rows) and `--coverage` (each fact once) follow an ingredient line from the place where a step first receives it, named in `ENTRIES`, until that function returns. Every call made in between belongs to that line, also when it receives already cleaned text.
  - Another program started by the target is recorded by name, and is not traced.
  - Test, `tests/test_run_traced.py` (26DEC): `sys.flags` and `sys.path` equal in traced and untraced runs, in both modes and on both interpreters; a module imported only in a pool worker is recorded; a call on derived text is recorded.
- `tools/trace/trace_files.py DIR OUT.csv [--removed docs/results/v0.1-removed-files.csv]`
  - Writes one row per file opened or imported, with process and step. With `--removed`, exits 1 when a listed file was opened.
  - Test, `tests/test_trace_files.py` (26DEC): a fixture trace with and without a removed file.
- `--trace DIR` **and** `--calls LINES.csv` **on** `pipeline records` (change to `pipeline/records.py` (21DEC))
  - `step()` starts each program through `run_traced.py` (26DEC). Without the flag, the commands are exactly as today.
  - The signatures `step(name, cmd, part, cwd)` and `one_part(part, unclear)` stay, because `tools/full_check.py` (21DEC), `tools/code_compare.py` (22DEC) and `tools/review_lists_compare.py` (22DEC) use or replace them.
  - Test, `tests/test_records_trace.py` (26DEC): the command list without the flag equals today's.
- `tools/ready_counts.py write WORK OUT.csv` and `tools/ready_counts.py compare A.csv B.csv OUT.csv`
  - `write` calls `ready(db, target)` of `phase5/push_supabase.py` (19DEC) on each `WORK/p*/load/recipes.db`, opened read-only. One row per address: ready, held with reason, or skipped with the reason in `load_skip`; and a hash of its `recipe_processing` row without `recipe_id` and `processed_at`.
  - The target is the fixed text `v0.1-local`. By source read, the loader creates `recipes`, `recipe_processing` and `load_skip`, and the writer adds `stage7_before_image` and `stage7_runs`. Neither creates `pushed` or `push_dead`, so no address is skipped by target. If a part does hold one of those two tables, the tool stops and names it.
  - Equal recipe columns do not imply equal ready lists, because `ready` also reads `recipe_processing`.
  - `compare` (07OCT) writes the rows that differ and exits 1 when there are any.
  - Test, `tests/test_ready_counts.py` (26DEC): a ready, a held and a skipped address; a part with `pushed`; a changed processing row.
- `tools/review_copies.py write WORK MASTERS OUT [--trace DIR]` and `tools/review_copies.py compare A B OUT.csv` (6.3)
- `tools/stored_not_rebuilt.py OUT.csv`: the query of 3.3. Read-only. Test, `tests/test_stored_not_rebuilt.py` (26DEC): a small list and database.
- `tools/chain_functions.py` (26DEC) **(23DEC), extended**: a further result, `docs/results/chain-module-values.csv` (26DEC). One row per module-level constant, path or import that differs between versions of a family, and the functions that read it. Test, `tests/test_chain_tools.py` (26DEC): two fixture versions with equal functions and one different constant. The same test file covers the inventory fix.
- `tools/flow_map_lines.py [--extra FILE]`: reads every English recipe in `state/phase5.db`; writes `docs/flow-map/trace-lines.csv` and `docs/flow-map/trace-urls.txt`. For each case it takes a rare line and a common line. Before the phase 0a run it is extended so the coverage pass can name every English line. Test, `tests/test_flow_map_tools.py` (26DEC).
- `tools/line_trace.py merge DIR`, `check` and `coverage`: phase 0a. Before the run, `coverage` is extended to read the full-line coverage pass, not only the example lines. Same test file.
- `tools/layout_plan.py` (phase 3): writes `docs/results/v0.1-layout-plan.csv`. Test, `tests/test_layout_plan.py`: a name collision and an ignored file are reported.
- `tools/unreached_files.py` (phase 4): writes `docs/results/v0.1-unreached-files.csv`. Test, `tests/test_unreached_files.py`: one file of each kind.
- `tools/code_map.py write` and `check` (phase 8): writes `docs/code-map/code-map.csv`. Test, `tests/test_code_map.py`: a missing and an extra function are reported.

### 6.3 Review-list copies from an eight-part dry run

Checks: read of `pipeline/records.py` (21DEC) (`cmd`, `review_files`, `one_part`), of `write_headings_csv_v15.py` (14DEC) and of `build_to_classify_v15.py` (14DEC).

- `pipeline records --dry` returns before `review_files`. `review_files(parts, masters, db)` already takes a masters folder and one database, joins the leftover output of all parts into `WORK/leftover-all`, and starts both scripts.
- `write_headings_csv_v15.py` (14DEC) takes one `--db` and reads only `url`, `language` and `ingredients` from it. It uses them for the example addresses and the LAST-ROW mark.
- **The write.** `tools/review_copies.py write`:
  1. makes a new copy of `MASTERS` at `OUT`, and stops if `OUT` exists;
  2. builds one small database, `WORK/review-recipes.db`, with those three columns from every `WORK/p*/load/recipes.db`, ordered by address, so that the first three example addresses are always the same;
  3. calls `review_files(parts, masters=OUT, db=WORK/review-recipes.db)`.
- `state/phase5.db` is not used as `--db`: it is the same on both sides, so a change in v0.1 lines would not show in LAST-ROW or the example addresses, and the examples would come from recipes outside the sample.
- **Same starting copy.** The scripts carry notes, review marks and examples over from the lists already in the masters folder. Every write therefore starts from the copy taken in phase 1, `work/v0.1-baseline/masters-start`, never from the live folder.
- **The compare.** The five lists, row by row and in order. In the `review` column, the default stamps written by the two scripts are read as equal: date, run folder and script name. PO text in that column is compared as it is.
- The live files in `input/masters/not-main/` are not written. The copies are the sample's worklists, not the full PO files.
- Test, `tests/test_review_copies.py` (26DEC): two parts; a heading that is last only in the second part; a carried PO note; a renamed script that gives 0 differences; the live folder unchanged by hash.

### 6.4 Compare blocks

**Sample check**, used after each family, after each layout lane and in phase 6. `NAME` is new for every run, because the command stops when the part folders exist.

```
venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-check-NAME --parts 8 --trace work/v0.1-trace/NAME
venv/bin/python tools/compare_records.py work/v0.1-baseline work/v0.1-check-NAME --out docs/results/v0.1-check-NAME.csv
venv/bin/python tools/compare_records.py work/v0.1-check-NAME work/v0.1-baseline --out docs/results/v0.1-check-NAME-reverse.csv
venv/bin/python tools/ready_counts.py write work/v0.1-check-NAME work/v0.1-check-NAME/ready.csv
venv/bin/python tools/ready_counts.py compare work/v0.1-baseline/ready.csv work/v0.1-check-NAME/ready.csv docs/results/v0.1-check-NAME-ready.csv
venv/bin/python tools/review_copies.py write work/v0.1-check-NAME work/v0.1-baseline/masters-start work/v0.1-check-NAME/review-masters --trace work/v0.1-trace/NAME-review
venv/bin/python tools/review_copies.py compare work/v0.1-baseline/review-masters work/v0.1-check-NAME/review-masters docs/results/v0.1-check-NAME-review.csv
venv/bin/python tools/trace/trace_files.py work/v0.1-trace/NAME work/v0.1-trace/NAME.csv --removed docs/results/v0.1-removed-files.csv
venv/bin/python tools/trace/trace_files.py work/v0.1-trace/NAME-review work/v0.1-trace/NAME-review.csv --removed docs/results/v0.1-removed-files.csv
```

After the first command has finished, the compares are independent and can run side by side.

Bar: both record compares show 0 differences and no "not in B" count; the other compares show 0 rows; no removed file is opened.

**Input check**, before each sample check. The runs read the live masters, so a PO edit during the build changes results without any code fault.

```
shasum -a 256 input/masters/*.csv input/masters/mapped/*.csv input/masters/helper-files/*.csv input/masters/not-main/UNCLEAR.csv | grep -v NON-LATIN > work/v0.1-check-NAME-inputs.txt
stat -f '%N %z %m' state/*.db reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv reports/phase5/url-variants-18OCT2026.csv >> work/v0.1-check-NAME-inputs.txt
diff work/v0.1-baseline-inputs.txt work/v0.1-check-NAME-inputs.txt
```

If an input changed, the run does not start. The changed file is reported and the PO is asked whether the baseline is made again.

**Template compare:**

```
/usr/bin/python3 tools/trace/run_traced.py work/v0.1-trace/NAME-template tools/extract_sample.py docs/results/template-sample-3000-addresses.txt work/v0.1-check-NAME-template.jsonl
venv/bin/python tools/jsonl_compare.py v0.1-check-NAME-template work/v0.1-baseline/template.jsonl work/v0.1-check-NAME-template.jsonl
```

**Download-check compare:**

```
venv/bin/python tools/trace/run_traced.py work/v0.1-trace/NAME-gate tools/gate_sample.py docs/results/gate-sample-3000-pages.txt work/v0.1-check-NAME-gate.jsonl
venv/bin/python tools/jsonl_compare.py v0.1-check-NAME-gate work/v0.1-baseline/gate.jsonl work/v0.1-check-NAME-gate.jsonl
```

**Full-check compare:**

```
diff work/v0.1-baseline/full/totals.csv work/v0.1-full/totals.csv
diff <(sort work/v0.1-baseline/full/differences.csv) <(sort work/v0.1-full/differences.csv)
```

**On any difference:** the family's commit is reverted, the difference goes to the backlog, and the family is done again under a new `NAME`, with a new run go unless a standing go exists.

## 7. Phases

### ✅ Phase 0: start state and tools

- Go: none. Interpreter: `venv/bin/python`; the tracer tests also run with `/usr/bin/python3`.
- Writes: `docs/results/`, `docs/port/used-files.csv` (21DEC), `tools/`, `tests/`, `pipeline/records.py` (21DEC), `work/v0.1-tests/`.

1. Record the start state in `docs/results/v0.1-start.csv` (26DEC).
2. Run the tests before any code change (6.1). Save the result per test, and the output in `docs/results/v0.1-tests-before.txt` (26DEC). A missing browser is an environment failure and does not stop the phase; a code failure does.
3. Correct the docstrings of #657. No behaviour changes.
4. Correct the start list of `tools/used_files.py` (21DEC): remove `phase5/build_to_classify_v15.py`, which does not exist. Make the program stop when an entry is missing. Run it.
5. Fix `tools/chain_inventory.py` (23DEC): `from PACKAGE import NAME` counts as a module only when `PACKAGE/NAME.py` exists. Extend `tools/chain_functions.py` (23DEC) with the module values. Run both.
   - Expected, as an inference: `phase5/line_optional.py` (11DEC) becomes unreached, giving 27 leftover files. The rerun settles it.
   - Changes go in `docs/results/v0.1-inventory-fix.csv` (26DEC). Every "reached" claim in this plan is read again against the new files.
6. Write the phase 0 tools of 6.2 with their tests.
7. Run `tools/stored_not_rebuilt.py docs/results/v0.1-stored-not-rebuilt.csv`. Expected: 99.
8. Run the tests again. Bar: every test of step 2 has the same result; the new tests pass.

Commit: "v0.1 phase 0: start state, inventory fix, module values, open-file trace, ready counts, review-list copies". PO validation: none. The chat reports the counts and stops.

### Phase 0a: flow map

- Go: run go, phase 0a. Interpreter: `venv/bin/python`.
- Writes: those named in section 4.
- Purpose: a guide the PO can read. It shows what happens to a recipe line, in what order, and which rule each step carries. It is not a sample of the corpus and not the same-result check. v0.1 does not change the flow. A PO mark becomes a v1 item.

Two jobs stay separate. Every English line is checked, so a rare line is not missed. Only a short set of example lines is written up, so the guide stays readable. Different kinds of line take different paths. One chart per step is not enough for that.

The tools for both jobs were built and tested on fixtures on 27 December. The design is in `CC-PROMPT-FLOW-MAP-RUN-REVIEW-27DEC2026.md`, section 9. No corpus run was made with them.

One script starts the runs, `tools/flow_map_run.py` (27DEC). Each command needs its own run go. It does not write the flow-map documents.

- `venv/bin/python tools/flow_map_run.py pick`: the line lists. Already written on 26 December; it stops when they exist.
- `venv/bin/python tools/flow_map_run.py examples`: the example run of step 3, in `work/flow-map/examples`.
- `venv/bin/python tools/flow_map_run.py coverage --batches 1`: the first coverage batch, 3,500 addresses, in `work/flow-map/coverage`. Without `--batches`, all batches; finished ones are skipped. The step files of every batch after the first are removed when it is finished.

`examples` and `coverage` put `NON-LATIN.csv` back as it was before the run.

1. Choose the example lines for the written guide. `tools/flow_map_lines.py` (26DEC) reads every English recipe. For each case it takes the matching line found in the fewest recipes, then the matching line found in the most recipes. A line found in one recipe is allowed. Cases: comma; "and"; "or"; either after a comma; brackets; amount range; no amount or "to taste"; heading; optional; brand; plural; qualifier word; a food on more than one master list; a line with non-Latin text. The PO may add lines through `--extra`. These lines are the walkthrough set, not the coverage set.
2. Check every English line for coverage. The coverage pass records which operations ran, on which kind of line, including lines found once. It writes counts and the operations reached. It does not write a step-by-step story for every line. The addresses of every English recipe of those lines are the coverage run. The example addresses from step 1 are the walkthrough run. Both runs are `pipeline records --dry` with the trace on, unless the changed tool can do the coverage pass in one run. Each run rewrites `NON-LATIN.csv`.
3. Run the example trace. The command also writes the ready counts and merges the trace:

```
venv/bin/python tools/flow_map_run.py examples
```

   Then read `docs/flow-map/trace-no-line.csv`: a function there that does work on a single line means that a place is missing in `ENTRIES` of `tools/trace/run_traced.py`.

4. Write `docs/flow-map/00-pipeline.md`: one Mermaid chart from commands to steps, data and stopping points. This overview stays one chart.
5. Write one file for every step named in 3.1:
   - from the line trace: `04-load.md` (with the language step), `05-capture.md`, `06-leftover.md`, `07-line-writer.md`, `08-raw-flag.md`, `12-shared-helpers.md`;
   - from code reading, with traced or saved examples: `10-push.md` (examples from `ready.csv`), `09-review-files.md`;
   - from code reading only, labelled "read from the code, not traced": `03-templates.md` (learn and apply), `01-download.md`, `02-download-check.md`, `11-refresh.md`. These do not act on one ingredient line, and their commands are skipped or run only in phase 1. Examples for template apply and the download check are added from the phase 1 output.
6. In each line-step file, write one short path for each kind of line the code treats differently, using the cases in step 1. A heading, an "or" line, a comma line, an optional line and a line with no amount are not drawn as one shared path. Each rule has: one plain sentence; its place in the order; file, function and line; the PO ruling named in the code, or one from part B of the memory review "matched by reading", or "no ruling found"; one example where there is one. Effects of order, such as the "or" split and the comma, are shown with a traced example line.
7. Write `docs/flow-map/examples.md`: each example line, step by step, as nested lists. The coverage pass is not copied into this file.
   - `venv/bin/python tools/flow_map_examples.py` (27DEC) writes it from the example trace. Reads only.
   - `venv/bin/python tools/flow_map_control_characters.py` (27DEC) reads the example lines that start with the control character U+0002 with and without it, and writes `docs/flow-map/control-characters.csv`.
   - `venv/bin/python tools/flow_map_commas.py` reads one real line for each way the capture treats a comma, and writes `docs/flow-map/comma-cases.csv`. Reads only.
   - `venv/bin/python tools/template_jsonld_use.py` counts the site templates that take a field from JSON-LD, and writes `docs/flow-map/template-jsonld-use.csv`. Reads only.
   - `venv/bin/python tools/comma_tails.py` lists the text after the first comma of every English ingredient line, one row per different text, with and/or lines included (PO 28 December). It reads `state/phase5.db` and writes `docs/results/comma-tails.csv`, `comma-tails-starts.csv` (both on disk only) and `comma-tails-totals.csv`.
   - `venv/bin/python tools/since_move.py` counts what differs between the databases of `recipe-global-database` and this repository since the copy of 21 December, and writes `docs/results/since-move-counts.csv`. Reads only.
8. Run the checks:

```
venv/bin/python tools/line_trace.py check
venv/bin/python tools/line_trace.py coverage
venv/bin/python tools/date_stamp_doc.py --refs docs/flow-map/*.md
```

- `check` writes `docs/flow-map/check.csv`: a traced function missing from the map, or a mapped function missing from the code. Bar: 0 rows.
- `date_stamp_doc.py --refs` (27DEC) writes or renews the date after every file named in the maps, also after `path/file.py:function:line` and in the charts. Run it after every change of a map or of `examples.md`.
- `coverage` writes `docs/flow-map/coverage.csv`: every operation in files 04 to 08 and 12 that the full-line coverage pass did not reach. An operation that no line reached stays listed as "not shown on a line".

Commit: "v0.1 phase 0a: pipeline flow map". PO validation: the maps and examples. A mark on an effect or an order becomes a v1 backlog item. v0.1 still ships today's behaviour.

### ✅ Phase 1: baseline

- Go: run go, phase 1. Before the start: `df -h`, and a clean code tree for `pipeline/`, `phase*/`, `crawl/`, `fetch/`, `common/` and the capture and raw-flag folders.
- Interpreters: as in 5.2.
- Every corpus command of this phase runs under the guard: `venv/bin/python tools/guarded_run.py LOG.csv -- COMMAND`. It stops the command when less than 12% of memory is available, swap has grown by more than 12 GB, or less than 25 GB of disk is free.

1. Save the inputs: the two commands of the input check, into `work/v0.1-baseline-inputs.txt`; and `cp -cR input/masters work/v0.1-baseline/masters-start` after creating `work/v0.1-baseline`.
2. Sample run, traced; the same run untraced; compare in both directions. Bar: 0 differences, which shows that the trace changes nothing.

```
venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline --parts 8 --trace work/v0.1-trace/records
venv/bin/python -m pipeline records --urls docs/results/sample-29225-addresses.txt --dry --keep --work work/v0.1-baseline-untraced --parts 8
```

3. Query the tables of the first part, to confirm the source read of 6.2:

```
venv/bin/python -c "import sqlite3; c=sqlite3.connect('file:work/v0.1-baseline/p0/load/recipes.db?mode=ro',uri=True); print([t for (t,) in c.execute('SELECT name FROM sqlite_master')])"
```

4. Write the ready list to `work/v0.1-baseline/ready.csv` and the review copies to `work/v0.1-baseline/review-masters`. Write both for the untraced run as well, and compare. Bar: 0 rows.
5. Template sample into `work/v0.1-baseline/template.jsonl` and download-check sample into `work/v0.1-baseline/gate.jsonl`, both traced. Each is run a second time untraced and compared. Bar: 0 differences.
6. Full check with v0: `venv/bin/python tools/full_check.py work/v0.1-baseline/full --parts 8`. If `differences.csv` is not empty, the count and the columns are reported to the PO before phase 2.
7. Other commands in status or dry mode, each through `tools/trace/run_traced.py work/v0.1-trace/COMMAND -m pipeline …`:
   - `status`; `settings` (08DEC) without flags; `templates status`; `refresh status`; `migrate --dry-run`; `refresh migrate-done --dry-run`; `legacy-hygiene`; `harvest-redirects`;
   - `refresh drop-tail --dry-run`, then `refresh drop-tld --dry-run`, in that order, because the second refuses to run without the CSV of the first;
   - `/usr/bin/python3 tools/trace/run_traced.py work/v0.1-trace/templates-probe pipeline/templates_probe.py`, because `templates status` starts it as another program.
   - One row per command in `docs/results/v0.1-command-traces.csv`, with the files it wrote.
   - Not run: the live commands of 3.4, and `po --list`. By source read, `po --list` writes a CSV and returns before the browser step; no run has confirmed it.
8. The test groups, traced, for the code of the skipped commands.
9. Collect every opened file in `docs/results/v0.1-trace-files.csv` and compare with the inventory:
   - opened but not counted as reached: added to this plan;
   - reached but never opened: marked, not deleted on that ground;
   - answered from the trace: whether the seven files of the v4 set, `phase5/line_optional.py` (11DEC), the two lexicon files and each local-model file are opened, and whether the three patch functions of `phase5/helper_lists.py` (12DEC) are called.
10. Record commit, counts, interpreters, run times and `du -sh` of each work folder in `docs/results/v0.1-baseline-run.csv`. If the size of about 20 kept check folders does not fit on the disk, the PO is asked before phase 2, because `work/` is not cleared before acceptance.

**Result, 28 December.** Counts: `docs/results/v0.1-baseline-run.csv`.

- Sample, template sample and download-check sample: 0 differences with and without the trace (`docs/results/v0.1-baseline-trace-check*.csv`).
- Full check with v0: 912,691 recipes compared, 5 differ from the stored ones (`docs/results/v0.1-full-check-v0-differences.csv`, `-totals.csv`). Every v0.1 full check must give the same 5.
- Commands: `venv/bin/python tools/command_traces.py`. 10 of 11 ran; `legacy-hygiene` stops on a missing table (#673). Result: `docs/results/v0.1-command-traces.csv`.
- Tests: 1,420 passed, 9 skipped. The template group is started without `--import-mode=importlib`, as in `tools/run_tests.sh`; with it, three test files cannot be loaded.
- Files: `venv/bin/python tools/trace_vs_inventory.py` compares the opened files with the inventory (`docs/results/v0.1-trace-vs-inventory.csv`).
  - No pipeline step opened the seven v4 files, `phase5/line_optional.py`, the two lexicon files, or the local-model files `gold_exam.py`, `gold_set.py`, `qwen_examples.py`, `qwen_tools.py` and `sites_run.py`.
  - Commands that were not run (download, push, template learning, a live refresh) are not in the trace; their files are marked as not opened by a step.

Commit: "v0.1 phase 1: baseline". PO validation: the v0 full-check differences, if any, and the sample review-list copies.

### Phase 2: one family at a time

**PO, 28 December: file by file migration into the new folders. No path list.** Each step's running code goes straight into its lane folder (`recipes/`, `templates/`, `download/`), is tested, and is compared with the baseline. Nothing new is written in the old folders. This replaces the separate move of phase 3. Old files are deleted with their own go.

- Goes: deletion go for the leftover files; a run go for each sample check, unless a standing go is given.
- For every family, in this order:
  1. List the importers of each file to be deleted or renamed, by parsing imports. Rewrite the tests that load it, and list them in `docs/results/v0.1-tests-rewritten.csv`.
  2. Delete the leftovers. Keep one file where the versions are the same in code **and** in module values. Where they differ, keep each behaviour under a name that says what it does, for the caller that uses it today. Prefer an argument where the difference is only a value.
  3. Put patched code in place of what it replaces. Drop a function only when no code and no trace calls it, and list it in `docs/results/v0.1-dropped-functions.csv`.
  4. Add removed and renamed paths to `docs/results/v0.1-removed-files.csv`. Update the start list of `tools/used_files.py` (21DEC), and rerun it with the inventory.
  5. Run the tests, then the sample check. Run the template compare where the phase 1 template trace opened a file of that family.
- One commit per family or sub-step: "v0.1 phase 2.N: FAMILY".
- Text that programs store in recipe data stays as it is, even where it names an old file. Changing it would change stored rows. #660 records it for v1.

#### ✅ 2.1 Loader: `recipes/loader.py` (28 December)

- **Done.** The running load step is in `recipes/loader.py`; `pipeline records` starts it. Tests: `tests/test_recipes_loader.py`.
- **Result.** Sample compared with the baseline: 0 differences in recipes, ready list and review lists (`docs/results/v0.1-check-loader*.csv`). Tests: 1,443 passed, 9 skipped, 0 changed (`docs/results/v0.1-tests-loader.csv`).
- `phase5/loader_v2.py` is opened by no step of the run (`docs/results/v0.1-removed-files.csv`). PO, 28 December: it is not deleted. Its test `phase5/test_loader_v2.py` was deleted that day.
- `phase5/loader.py` is the October flow. It is not migrated. It stays until the files that take names from it are migrated.
- The points below are the plan of 25 December, replaced by the above.

- Files: `phase5/loader.py` (14DEC) and `phase5/loader_v2.py` (26NOV). Result: `phase5/loader.py` (14DEC).
- `phase5/loader_v2.py` (26NOV) is the load step. From the old file, 15 files take names: `OUT`, `PUSHABLE`, `RECIPES`, `PROCESSING`, `JSON_COLS`, `SAMPLE`, `is_heading`, `line_food_keys`, `naming`, `variants` and `load_urls`. The list is written to `docs/results/v0.1-loader-importers.csv`.
- `main`, `read_pages` and `context` differ. `load_urls`, used by `phase5/catalogue_loop.py` (18DEC), calls the old `context` and writes to `state/phase5.db`. Both sets stay: the load step keeps the plain names, and the older set is named for reading straight into the stored recipes.
- The column lists are compared by value first. A test comment says the older one has further columns, and the push export uses it. If they differ, both stay under their own names.
- Imports used only by the older set go inside its functions, so that the load step does not load the old food reader. `test_import_does_not_load_the_old_flow` is rewritten to check exactly that for the remaining modules of its list. It no longer names `phase5.loader`, which becomes the load step itself.
- Change `pipeline/records.py` (21DEC) (three imports of `variants`, and the load command); tests `phase5/test_loader_v2.py` (25NOV), `pipeline/tests/test_records_dropped.py` (21DEC), `pipeline/tests/test_records_new.py` (21DEC) and the file list in `pipeline/tests/test_pipeline_ship4.py` (07DEC); tools `tools/check_rebuild.py` (21DEC), `tools/phrases_vs_masters.py` (22DEC) and `tools/recipes_old_vs_v0.py` (22DEC).
- Delete `phase5/loader_v2.py` (26NOV).

#### ✅ 2.2 Capture: `recipes/capture.py` (28 December)

- **Done.** `recipes/capture.py` holds the capture, its 16-line start file and `helpers_ship_v15.py` in one file. `pipeline records`, the leftover pass, `build_to_classify_v15.py`, the line writer, the tools and the tests use it.
- **Result.** Sample compared with the baseline: 0 differences in recipes, ready list and review lists (`docs/results/v0.1-check-capture*.csv`). Tests: 1,420 passed, 9 skipped (`docs/results/v0.1-tests-capture.csv`).
- Tests: `tests/test_recipes_capture.py` holds every check of `test_CC__capture_v3_15.py`. Comparisons with older versions are now fixed values. Rewritten tests: `docs/results/v0.1-tests-rewritten.csv`.
- Six names that nothing used were dropped: `docs/results/v0.1-dropped-functions.csv`.
- The three old files are opened by no step of the run (`docs/results/v0.1-removed-files.csv`). They stay on disk until a deletion go, with the older versions below.
- The points below are the plan of 25 December.

- In `ingredient-cleanup/capture-v3/`, delete `CC__capture_body_v3_8.py` (06DEC), `CC__capture_body_v3_12.py` (11DEC), `CC__capture_body_v3_14a.py` (13DEC), `CC__capture_body_v3_14c.py` (13DEC) and `helpers_ship.py` (14DEC).
- Tests to rewrite first: `test_CC__capture_v3_15.py` (19DEC) (loads 3_12 at line 592 and 3_14c at line 894) and `phase5/test_ingredient_json_write_v15.py` (21DEC) (takes `load_masters` from 3_8 at lines 270 and 289).
- Fold the 16-line entry `CC__capture_v3_15.py` (14DEC) into `CC__capture_body_v3_15.py` (15DEC). Name the result `capture.py`. No tracked file has that name today.
- Repoint `pipeline/records.py` (21DEC), the leftover pass, `build_to_classify_v15.py` (14DEC), the line writer and the tests.

#### 2.3 Leftover pass and review files

- Drop `_v15` (14DEC) from `leftover_pass_v15.py` (14DEC), `build_to_classify_v15.py` (14DEC), `write_headings_csv_v15.py` (14DEC), `helpers_ship_v15.py` (14DEC) and their tests.
- `run_step6_v15.sh` (19DEC), which the handover does not name, starts the same programs by their old names. It is read; then it is either updated and renamed, or listed for phase 4.

#### 2.4 Line writer

- In `phase5/`, delete `ingredient_json_write_v4.py` (13DEC), `_v5` (14DEC), `_v6` (14DEC), `_v7` (14DEC), `_v8` (14DEC), `_v9` (14DEC), `_v11` (14DEC), `_v12` (14DEC) and `_v13` (11DEC); also `item_amounts_v3.py` (06DEC), `item_amounts_v4.py` (07DEC), `line_state_v14.py` (12DEC), `masters_io_v14.py` (12DEC), `paths_v14.py` (12DEC), `line_optional_v14.py` (12DEC), `lines_v14.py` (13DEC), `ingredient_lines_v3.py` (06DEC), `line_rules_v3.py` (14DEC) and `optional_line_key.py` (11DEC); and `line_optional.py` (11DEC) if phases 0 and 1 confirm that no step opens it.
- Tests to rewrite first: `phase5/test_ingredient_json_write_v15.py` (21DEC) (writers v4, v7 and v13, `line_optional` (11DEC) and `ingredient_lines_v3` (06DEC)); `test_CC__capture_v3_15.py` (19DEC) (line 318, `line_rules_v3` (14DEC)); and `test_optional_align_e2e_v15.py` (14DEC), which runs `optional_align_report_v3_12.py` (11DEC). That report imports `line_optional` (11DEC) and `optional_line_key` (11DEC); it is repointed to the current helpers, not deleted here.
- `ingredient-cleanup/CC-shared-cleanup-v14/headings_caught_v14a.py` (13DEC) also imports `optional_line_key` (11DEC) (line 21). The handover does not name this caller. It is repointed to the current file until phase 4 decides on it.
- Rename `ingredient_json_write_v15.py` (19DEC) to `ingredient_json_write.py`. Repoint `pipeline/records.py` (21DEC) and the tests.
- `recipe-language/lexicon.py` (26NOV) and `recipe-language/lexicon_v14.py` (12DEC) are deleted only if the phase 1 trace shows that neither language operation opens them, and after `recipe-language/recipe_language_id.py` (22NOV), which imports the first, is dealt with.

#### 2.5 Raw flag

- `pipeline/raw_flag.py` (21DEC) sets `BIG` and `OUT` in `is_raw_v4_score.py` (18DEC). They become arguments.
- Move into `pipeline/raw_flag.py` (21DEC) what it calls, and what those functions call: `step` of `is_raw_final.py` (18DEC), `is_raw_v4_score.py` (18DEC), `is_raw_v5_cascade.py` (18DEC), `SKIP_CLASS` and `classes` of `is_raw_v4_extract.py` (17DEC), `work` of `is_raw_v4_methods.py` (16DEC), `method_for` of `is_raw_v2_measure.py` (16DEC), and `method_of` and `p4` of `is-raw-cleanup-24NOV2026/is_raw_full.py` (25NOV).
- `step` exists in both `is_raw_final.py` (18DEC) and `is_raw_v5_cascade.py` (18DEC). Each gets a name that says what it decides.
- The page-reading function runs in pool workers. It stays a top-level function of the file, so that a worker can load it.
- `tools/raw_title_rule.py` (21DEC) takes `alt` from `is_raw_v4_words.py` (17DEC) and is repointed.
- Files the raw flag does not need afterwards go to the phase 4 list.

#### 2.6 Shared helpers

Each numbered sub-step has its own sample check and commit.

1. **Patches in** `phase5/helper_lists.py` (12DEC) **(12DEC).** Delete the three `apply_`* functions, their `restore_*` partners, `compile_line` and the state they keep. Their only callers are the writers v8, v9 and v11, deleted in 2.4. If the phase 1 trace shows a call, the work stops and is reported.
2. **Same-code families.** `docs/results/chain-module-values.csv` (26DEC) is read first. A differing value is passed by the caller.
   - `brand_split.py` (11NOV): repoint the capture; delete `brand_split_v15.py` (14DEC).
   - `foodname.py`: repoint `ingredient_lines_v15.py` (14DEC) and `lines_v15.py` (14DEC); delete `foodname_v15.py` (14DEC).
   - `line_heading.py` (06DEC): repoint the capture, `ingredient_lines_v15.py` (14DEC) and `ingredient_lines_v4.py` (14DEC); delete `line_heading_v15.py` (14DEC) and `line_heading_v3.py` (06DEC).
   - `quantities.py` (25NOV): `FRAC` and `WORDS` differ, so both word lists are kept: one for the writer, one for `ingredients_reshape.py` (25NOV). Delete `quantities_v15.py` (14DEC).
   - `word_sets.py`: rename from `word_sets_v15.py` (14DEC); `word_sets_v4.py` (07DEC) goes with the v4 set.
   - `line_optional.py` (11DEC): rename from `line_optional_v15.py` (14DEC), only after the old file is gone.
3. **The v4 set**: `ingredient_lines_v4.py` (14DEC), `lines_v3.py` (06DEC), `lines_v4.py` (14DEC), `rule_score_v4.py` (07DEC), `word_sets_v4.py` (07DEC), `phrase_scan_v3.py` (06DEC) and `line_heading_v3.py` (06DEC). Deleted as leftovers only if the trace shows none opened by a pipeline step and no remaining file imports one. Otherwise merged like the rest. Test lines 385, 386 and 504 of the writer test are rewritten first.
4. **Differing families**, one at a time, in this order. Callers, by parse of the imports:
   - `phrase_scan` (21DEC) **(21DEC)**: `index` differs. Unversioned: `holdout_match.py` (20OCT), `ingredient_lines.py` (14DEC), `ingredient_lines_v2.py` (25NOV), `line_rules.py` (20OCT), `line_rules_v2.py` (22NOV), `rule_score.py` (22OCT), `word_classes.py` (21OCT), `word_decisions.py` (20OCT). v15: `ingredient_lines_v15.py` (14DEC), `line_rules_v15.py` (14DEC), `rule_score_v15.py` (14DEC). `holdout_match.py` (20OCT) patches `ROOT` and `index`; they become arguments. It is imported by `rule_score.py` (22OCT) and `word_classes.py` (21OCT), so it is not only a review tool.
   - `rule_score` (22OCT) **(22OCT)**: `foods_on_line` differs. Unversioned: `ingredient_lines.py` (14DEC), `ingredient_lines_v2.py` (25NOV), `word_classes.py` (21OCT). v15: `ingredient_lines_v15.py` (14DEC).
   - `line_rules` (20OCT) **(20OCT)**: the functions apply and catalogue differ. v2: the load step. v15: the writer. Unversioned: `food_po_rulings.py` (25NOV), `food_search.py` (25NOV), `holdout_match.py` (20OCT), `loader.py` (14DEC), `rule_score.py` (22OCT), `word_classes.py` (21OCT), `word_decisions.py` (20OCT).
   - `lines`: `split`, `load_phrases`, `lookup_clean`, `strip_brand`, `app_foods` and `approved_foods` differ. `phase4/lines.py` (18NOV) is another module with the same file name and is not part of this family. The `phrase_memory` statement stays.
   - `ingredient_lines` (14DEC) **(14DEC)**: 14 functions differ (handover 5.2). One commit per two or three functions. `extract`, `line_amount`, `_units` and `amount_shape` come first.
   - For each differing function, one row in `docs/results/v0.1-differing-functions.csv` and one entry in `docs/flow-map/differing-behaviours.md`: what happens to a recipe line in each version, its callers, and an example line, or "no difference seen in the sample". A difference not seen in the sample is still kept.
5. **Remaining** `_v15` (14DEC) **(14DEC) names**: `paths`, `masters_io`, `line_state`, `item_amounts`, `optional_line_key` (11DEC) and `raw_clean` (19DEC) drop the suffix. `raw_clean.py` (19DEC) and `raw_clean_v15.py` (19DEC) are merged. `phase5/push_supabase.py` (19DEC) imports `line_state_v15` (15DEC) and is repointed.

PO validation after 2.6: `docs/flow-map/differing-behaviours.md`. It is the list of v1 choices. None is made in v0.1.

#### 2.7 Template lane

1. Merge `cc_loop_v2.py` (07DEC) into `phase4/cc-headless/cc_loop.py` (03NOV). Its `candidates` becomes an argument, not a patch. `LEARN` in `pipeline/templates.py` (13DEC) points to the merged file; `PY` stays `/usr/bin/python3`. Repoint `pipeline/templates_probe.py` (08DEC) and the tests.
2. `pipeline/templates_probe.py` (08DEC) sets `ROOT` and `STATE` in two modules, and `fix_round.py` (21OCT) sets `FIX_SINCE`. They become arguments.
3. Create `phase4/page_reader.py` from the page-reading part of `qwen_tools.py` (09OCT): `Page`, `_t`, `_line_text`, `_name`, `box_holding_lines`, `repeated_lines` and `BULLET`. `_fn` and `TOOLS` move with it only if the template trace shows them in use.
4. Create `phase4/templates_apply.py` with what `working_set.py` (10OCT) takes from `sites_run.py` (11OCT), and what that needs. By source read this includes `VALIDATE`, `REP` and `SKIP_SITES`, which the handover's list omits.
5. With the deletion go, delete `sites_run.py` (11OCT), `gold_exam.py` (09OCT), `gold_set.py` (08OCT), `qwen_examples.py` (09OCT) and `qwen_tools.py` (09OCT). `title_heads.py` (09OCT), `line_rows.py` (10OCT) and `compare.py` (07OCT) go only if the trace, with pool workers, shows them unused.
6. Check: tests, template compare, sample check.

#### 2.8 Download lane

- Rename `fetch/overnight_capture_v2.py` (05DEC). The new name says what it does and is listed in the commit.
- Change what runs: the import and the running-process pattern in `pipeline/plain.py` (08DEC), which stops two downloads from writing at once; the message in `pipeline/run.py` (08DEC); the log lines of the file itself; the start list of `tools/used_files.py` (21DEC); the help text in `pipeline/__main__.py` (09DEC).
- The process pattern matches the old and the new name until v0.1 is accepted, so that a download started from an older copy is still seen.
- Comments, tests and `pipeline/README.md` (14DEC) follow handover 2.8, after a new `git grep -n overnight_capture_v2`.
- Check: tests and the download-check compare. A live download is not run (PO, 25 December), so the rename itself is covered by the tests only.

### Phase 3: folder layout

- Gate: the PO approves the path list. PO, 26 December: wait for the path-list CSV, then approve or change it. Goes: a run go per lane.

1. Write `tools/layout_plan.py`. The list holds every tracked file in the folders to be moved, not only Python, and:
   - **name collisions.** Today there is one, `README.md` (21DEC) in `phase4/cc-headless` and `phase4/cc-templates` (`git ls-files`);
   - **ignored files that** `git mv` **leaves behind**, such as the 15 run files in `phase4/cc-headless/loop`. They are moved by a plain move and listed;
   - **folders the lane proposal does not name**: `recipe-language/` (8 Python files), `phase4/tests/count-ingredients-lines` (1 reached file), `ingredient-cleanup/CC-shared-cleanup-v14`;
   - **places that hold a folder name as text**: `.gitignore` (23DEC), imports, script paths, `sys.path` lines, the folder lists in `tools/used_files.py` (21DEC), and the path texts stored in recipe data, which stay as they are.
2. After approval, move one lane at a time: `recipes/`, `templates/`, `download/`. Data folders do not move.
3. After each lane: update the start list and folder list of `tools/used_files.py` (21DEC), rerun the inventory, then tests and sample check; plus the template compare for `templates/` and the download-check compare for `download/`.
4. The template code hash stored for each run is made from four files read by name (read of `phase4/cc-templates/domain_run.py` (03NOV)). Those four stay together in one folder.

Commit per lane: "v0.1 phase 3: LANE folder". PO validation: the path list.

### Phase 4: unreached files

- Go: approval of the list, with its deletion go. PO, 26 December: wait for the unreached-file CSV, then approve or change it.

1. Rerun `tools/used_files.py` (21DEC) and the inventory. Check that the push programs are still reached.
2. Write and run `tools/unreached_files.py`. Each file is a review tool (moves to `tools/`), a data script (stays, and is named, such as `input/masters/not-main/promote_classified_15DEC2026.py` (21DEC)), or dead code. Shell scripts are listed as well.
3. After approval: move, delete, run the tests and the tool again. Bar: 0 rows of other kinds.

Commit: "v0.1 phase 4: unreached files". PO validation: the list.

### Phase 5: layout check

- Go: run go, phase 5. This checks that no old file is opened. It is not a second baseline.

```
head -3500 docs/results/sample-29225-addresses.txt > work/v0.1-layout-urls.txt
venv/bin/python -m pipeline records --urls work/v0.1-layout-urls.txt --dry --keep --work work/v0.1-layout --parts 1 --trace work/v0.1-trace/layout
venv/bin/python tools/trace/trace_files.py work/v0.1-trace/layout work/v0.1-trace/layout.csv --removed docs/results/v0.1-removed-files.csv
venv/bin/python tools/chain_inventory.py
```

Bar: no removed file opened; no family with more than one reached file; 0 patches in reached files. Recorded in `docs/results/v0.1-layout-check.csv`. Commit: "v0.1 phase 5: layout check". PO validation: none.

### Phase 6: full check

- Go: run go, phase 6. Before the start: `df -h` and the input check.
- Writes: `work/v0.1-full`, `work/full-N`, `work/v0.1-check-final`, `NON-LATIN.csv`.

1. `venv/bin/python tools/full_check.py work/v0.1-full --parts 8`, then the full-check compare. Bar: both files equal to v0.
2. The sample check, the template compare and the download-check compare, with `NAME` = `final`. Bar: as in 6.4.
3. The tests. Bar: the phase 0 result.
4. Record in `docs/results/v0.1-full-check.csv`.

The full check and the sample run do not run at the same time, because both use eight parts and write `NON-LATIN.csv`. Commit: "v0.1 phase 6: full check". PO validation: none.

### Phase 7: clean up

- Go: none. Writes: `docs/port/used-files.csv` (21DEC), `README.md` (21DEC), `pipeline/README.md` (14DEC).

1. Confirm that every start-list entry exists, and rerun `tools/used_files.py` (21DEC).
2. `README.md` (21DEC): remove "copied without a change in behaviour"; name the file of each step and helper.
3. `pipeline/README.md` (14DEC): correct the `cd` lines 744, 780 and 819, which still name `recipe-global-database`.

Check: the tests. Commit: "v0.1 phase 7: clean up". PO validation: none.

### Phase 8: maps

- Go: none for steps 1 to 3; run go, phase 8, for step 4.

1. `tools/code_map.py write`: every tracked file, every function, every data file read, with callers, imports, reads and writes.
2. `docs/code-map/`: one file per step in run order, plus `INDEX.md`. Per file: what it decides for the product, and which command uses it. Per function: what it does in plain words, written by reading it, with file and line; the line keys it sets; its PO ruling with date. Per data file: what it holds, who maintains it, who reads it.
3. `tools/code_map.py check`. Bar: 0 rows.
4. Run the phase 0a coverage pass and the example-line trace again, into `work/flow-map-final`. The results per example line equal those of phase 0a. Update names in `docs/flow-map/`. Bar: `tools/line_trace.py check` shows 0 rows.

Commit: "v0.1 phase 8: code map and flow map". PO validation: both maps.

### Phase 9: record and close

1. Record what ran, the results, the decided changes and the v1 choices, in the file the PO names. PO, 26 December: the file is named in this phase, not before.
2. Make the local tag `v0.1`. The PO pushes.
3. Comment #652, #654, #655, #656, #657 and #658 with the evidence.

Go: none. Commit: "v0.1 phase 9: record". PO validation: acceptance of v0.1. Only after it may `work/` be cleared, with a deletion go.

## 8. PO validation

Product content only. Compares and test counts are reported in chat.

- Phase 0a: the flow map. Does each operation, and the order, do what the product needs?
- Phase 1: the v0 full-check differences, if any; the sample review-list copies.
- Phase 2.6: differing behaviours, on real lines.
- Phase 3: the path list.
- Phase 4: the unreached-file list.
- Phase 8: the final maps.
- The goes and open decisions of section 4.

## 9. Risks

- **A merge changes a result.** Caught by the sample check after each family, then by the full check. The commit is reverted.
- **A file is wrongly taken for unused.** The trace covers pool workers. A file is never deleted on the trace alone.
- **The trace changes a result.** Traced and untraced runs are compared in phase 1.
- **Skipped commands** (download, push, learn, apply) may open files no run shows. Their evidence is their tests and code reading.
- **A rewritten test loses a check.** Each rewritten test is listed with what it now checks. No test is removed.
- **The sample misses a behaviour.** Differing behaviours are kept even when the sample shows no difference.
- **Stored recipes already differ from a v0 rebuild.** The v0 full check shows it before any change. 99 stored recipes are outside that check (3.3).
- **Interpreters.** Each compare uses one interpreter on both sides.
- **Masters or databases change during the build.** The input check stops the run before a false difference appears.
- **The baseline is kept only in** `work/`, which is outside git. `work/` is not cleared, and no copy exists elsewhere. If it is lost, phase 1 is run again from the start commit.
- **Disk.** The size of a kept sample run is not known; phase 1 measures it. The full check stops below 12 GB.
- **Concurrent PO edits** to documents. A file is read again before each edit.

## 10. Paste text for the build chat

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md fully, then the files its section 1 names, in that order.

Do phase 0 only. It needs no run go. Do not run pipeline records, full_check, extract_sample, gate_sample or any other corpus command. Do not delete files. Do not push.

Re-run a check before relying on it. A sentence in the plan or the handover is not evidence. No new _vN file. No test case is removed.

Report the counts and the test result, then stop. Phase 0a and every later phase start only with the go that phase names. The standing go for the phase 2 sample compares was answered on 26 December: wait until after the baseline. After phase 1 the PO is asked again.
```

## 11. Backlog

- #655: the start blockers. Commented with this plan's path; phase 0 can start from it.
- #656: PO decisions. The open list is section 4.
- #657: tool docstrings. Corrected in phase 0 step 3.
- #658: the point 15 gaps. Closed in this plan's text: the 386 count, the review-list copies, the flow-map files, the traced-line coverage check, the stored recipes outside the full check, and the paste text. Still to be confirmed by a run: the tables of a dry part database (phase 1 step 3).
- #659, new: the record compare exits 0 when a recipe is missing from one side. v0.1 works around it (6.4).
- #660, new: stored recipe rows name program files that v0.1 renames. The text stays in v0.1.
- #661: 99 stored recipes are not in the list of recipes that are rebuilt. PO, 26 December: keep stored and unused through v0.1; decide re-ingest after the pushable list is settled.

Gaps this plan cannot close, with the check that leaves each open:

- whether the template path opens the local-model files: phase 1 step 5, traced with pool workers;
- whether the v4 set and `phase5/line_optional.py` (11DEC) are opened: phase 1 step 9;
- whether a dry part database holds `pushed` or `push_dead`: phase 1 step 3;
- whether v0 rebuilds the stored recipes without differences: phase 1 step 6;
- the size and time of a sample run: phase 1 step 10;
- whether every English line reaches every operation the map claims: phase 0a step 8, after the tools are changed for the full-line coverage pass.

## 12. Cursor review of this build plan (26 December 2026)

This review was asked for after the build plan was written. Every statement below names the check that produced it. A CC sentence is not evidence. No v0.1 build was started. No pipeline tool was written. No corpus command was run. The plan body above was not corrected.

### 12.1 Verdict

A later build chat can carry out phase 0 from this plan. Phase 0 needs no run go. The paste text starts phase 0 only. The phase 0 tools named here still do not exist (`ls`, 26 December). Later phases wait for the goes this plan names.

The 25 December decisions in handover point 17 are written as decided rules. The standing phase 2 go is left open. Each run go and each deletion go is asked when that phase is reached.

### 12.2 Checks re-run on 26 December

- `git status -sb`: `main...origin/main [ahead 9]`; the handover modified; this file, `CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md` and `CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md` untracked. HEAD `6011b13` (`git rev-parse HEAD`).
- `git ls-files '*.py' | wc -l`: 386. `docs/results/version-chains.csv` (23DEC): 384 rows. The two files absent from that CSV are `tools/chain_functions.py` (23DEC) and `tools/date_stamp_doc.py` (23DEC).
- Recount of the 23 December inventory CSVs: 194 reached, 190 unreached, 23 families with more than one file, 44 reached files in those families, 12,728 lines, 26 leftover files, 10,506 lines, 38 patches in reached files, 29 differing and 60 same-code functions. Unreached non-test: 103, of which 62 are under `tools/`. `phase5/line_optional.py` (11DEC) is still marked reached.
- Address files, non-empty lines: 29,225, 3,000 and 3,000.
- `ls` of the eight new tools named in the build-plan prompt, and of `tools/review_copies.py` (26DEC) and `tools/stored_not_rebuilt.py` (26DEC): none exists. `docs/flow-map/`, `docs/code-map/` and `work/v0.1-baseline` do not exist.
- `venv/bin/python tools/compare_records.py --help`, `tools/full_check.py --help` and `tools/code_compare.py --help`: exit 0. `compare_records.py --help` has no `--by-key`. Line 1 of `tools/compare_records.py` (21DEC) still names `[--by-key]`. This plan does not use that flag as a command.
- Read of `pipeline/records.py` (21DEC): `cmd` with `--dry` returns before `review_files`. `review_files` joins leftover output of every part, then starts `build_to_classify_v15.py` (14DEC) and `write_headings_csv_v15.py` (14DEC) with `--masters`. `one_part` keeps `pN/load/recipes.db`. `write_headings_csv_v15.py` (14DEC) takes one `--db`, default `state/phase5.db`, and reads `url`, `language` and `ingredients`.
- Read of `tools/full_check.py` (21DEC): writes `differences.csv`, `round-{k}.json` and `totals.csv`; stops below 12 GB. The docstring still says `rounds.csv`. `tools/gate_sample.py` (22DEC) still names `tools/gate_compare.py`.
- Read of `phase5.push_supabase.ready`: `ready(db, target, domains=None)`. It skips a URL only when `pushed` or `push_dead` exists.
- Interpreters: `venv/bin/python` 3.13.7; `/usr/bin/python3` 3.9.6.
- `df -h`: 194 GB free. The plan's 193 GB is the 25 December figure.
- Search of this plan for a false date on the function name apply and on the command po: none.
- Fixture test of `tools/compare_records.py` (21DEC): a two-recipe database against a one-recipe database exits 0 and prints `not in B: 1`; the reverse direction prints no missing-recipe count and exits 0.
- Fixture test of a parent audit hook: on 3.13 and 3.9, with and without `-I`, the parent recorded no open of a file written only in a `ProcessPoolExecutor` worker. Wrapping `multiprocessing.spawn.get_command_line` so the child installs a hook recorded that worker file in every of those four starts.
- Read-only query of `state/phase5.db` against `rec.groups` on the pushable list: 914,569 stored recipes; 946,571 group keys; 99 stored URLs not in those keys, all English; of the 99, 94 have no pushable-list row and 5 are marked not pushable; 32,101 group keys have no stored recipe. `phase5/loader_v2.py` (26NOV) stores `url=keep`. A compare of stored URLs with every spelling in the groups gives 187, not 99. The 99 is the count of stored recipes whose kept address the full check does not rebuild.
- Read of `phase5/loader_v2.py` (26NOV): `recipe_processing` stores `loader_v2 (line_rules_v2, ingredient_lines_v2)` and `phase5/loader_v2.py` (26NOV). The loader creates `recipes`, `recipe_processing` and `load_skip`, not `pushed` or `push_dead`.
- Read of `CC__capture_body_v3_15.py` (15DEC): capture rewrites `input/masters/helper-files/NON-LATIN.csv`. Read-only query of `state/phase4.db`: table `phrase_memory` exists.
- `git cat-file -e`: the six commits used by the pinned-file `git diff` tests (`eb69a2a80`, `b7368cce0`, `c6e36f50e`, `73dc52c66`, `e47b6e430`, `9687562c7`) are missing. Those tests skip when `git diff` fails. The plan says seven old commits.
- A parse of the 60 same-code functions, counting a module-level name or import whose definition differs: 25 functions, 1 unresolved. The plan's 28 was not reproduced by that parse. The example holds: `_number` in `phase5/quantities.py` (25NOV) and `phase5/quantities_v15.py` (14DEC) is same code and reads different `FRAC` and `WORDS` (read of both files; `docs/results/chain-function-diffs.csv` (23DEC)).
- `git grep` of `push_supabase` (19DEC) and `push_loop` (22OCT) in `pipeline/`: no hit. `tools/used_files.py` (21DEC) start list still names missing `phase5/build_to_classify_v15.py`.
- `find` of `phase4/cc-headless/loop`: 20 files, 5 tracked, so 15 ignored. `git ls-files`: `README.md` (21DEC) exists in both `phase4/cc-headless` and `phase4/cc-templates`. `recipe-language/`: 8 Python files. No tracked `capture.py`.
- Read of `pipeline/content_floor.py` (14DEC) `drop_tail`: dry-run writes `reports/phase4/pipeline-refresh-drop-tail.csv`. `ls`: that file and `pipeline-refresh-drop-tld.csv` are absent. Read of `pipeline/drop_tld.py` (14DEC): drop-tld refuses when the drop-tail CSV is missing.
- Handover sections 3, 4, 6, 7, 9 and point 17, re-read against this plan: the stale sentences the plan lists are still in the handover. Point 17 holds the 25 December decisions.

### 12.3 Gaps that remain for phase 0

- `tools/stored_not_rebuilt.py` (26DEC) is specified as "the query of 3.3". The 99 matches stored URLs against group keys, not against every spelling. The plan does not write that distinction. A builder who compares stored URLs with every spelling gets 187.
- `tools/flow_map_lines.py` (26DEC) is named with its reads and writes. The line-choice cases sit in phase 0a. `tools/line_trace.py` (26DEC) is marked phase 0a in the tool list; handover phase 0 writes it with the other tools. Phase 0 can still finish if that tool is written before phase 0a.
- The plan says 28 of 60 same-code functions read a differing module-level name. This review's parse found 25, with 1 unresolved. The phase 0 module-value CSV settles the count.
- The plan says seven pinned-file commits are missing. Six unique commits are used by those `git diff` tests, and all six are missing.

These gaps do not stop phase 0 from starting. They are plan-text gaps for the phase 0 chat to settle by the named checks, or for a later correction if the PO asks.

### 12.4 Gaps that only a later run can settle

The plan already lists these. They stay open: whether the template path opens the local-model files; whether the v4 set and `phase5/line_optional.py` (11DEC) are opened; whether a dry part database holds `pushed` or `push_dead`; whether v0 rebuilds the stored recipes without differences; the size and time of a sample run; whether the traced lines cover every operation.

### 12.5 Open PO decisions

PO, 26 December: a decision that needs data not yet written is not asked now. The points below are either already deferred to that data, or are a go asked when the phase is reached.

- Standing go for the phase 2 sample compares: decided 26 December, wait until after the baseline. After phase 1 the PO is asked again.
- The 99 stored recipes: decided 26 December, keep stored and unused through v0.1. After the pushable list is settled, decide re-ingest. #661.
- Folder path list: decided 26 December, wait for the path-list CSV, then approve or change it. Approval lets files move in phase 3.
- Unreached-file list: decided 26 December, wait for the CSV, then approve or change it. Approval, with its deletion go, lets dead code be deleted in phase 4.
- Results file name: decided 26 December, wait until phase 9. `docs/v0.1-RESULTS.md` remains a proposal.
- Phase 0a, discussed 26 December: every English line is checked for coverage. The written guide uses a short example set. Each kind of line gets its own path. The overview stays one chart. The tools are changed for that coverage pass before the phase 0a run go.
- Each run go and each deletion go is asked when its phase is reached. Those goes are not asked now.

The build did not start. Nothing was committed.
