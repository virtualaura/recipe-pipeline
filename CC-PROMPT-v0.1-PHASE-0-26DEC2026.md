# Claude Code prompt: build v0.1 phase 0

Written 26 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. The source of the work is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md` ("the build plan"). Point 12 of that file is the Cursor review of 26 December. The handover `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` stays the source of the decisions and reviews.

Kind of work: phase 0 only. Start state, test baseline, docstring text, inventory fix, module values, and the phase 0 tools with fixture tests. No phase 0a, no later phase, no corpus command, no deletion of pipeline files, no push.

## 0. How this chat starts

1. CC reads, in this order:
   - this file;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md`, fully, including point 12;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`, including points 13 to 17;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`;
   - `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, section 14. Section 13 is read only to keep v1 work out of v0.1.
2. CC records the start state with `git status -sb`, `git log --oneline -5` and `git rev-parse HEAD`. CC writes only what those commands show. Uncommitted files are reported, not committed or reverted, unless this prompt names them as phase 0 writes.
3. CC re-runs a check before relying on it. A sentence in the build plan, the handover, or point 12 is not evidence.
4. CC does phase 0 as the build plan orders it, with the readings in section 3 of this prompt.
5. This chat does not start phase 0a or any later phase.

## 1. Roles

- **CC** builds phase 0. CC does not invent a PO acceptance. CC does not treat a recommendation as a PO answer.
- **The PO** is walking the remaining open decisions in another chat. Until those answers exist as PO text, each later run go and deletion go stays open. The standing go for the phase 2 sample compares was answered on 26 December: wait until after the baseline. After phase 1 the PO is asked again.
- Phase 0 needs no run go. Writing tools and running their fixture tests needs no go. Running a new tool on corpus data needs the go of its phase, except the read-only stored-recipe query named in phase 0.

## 2. Rules for this work

- Global rules: no first person, no anthropomorphism, passive or third-person form, terseness.
- Protected actions stay as `CLAUDE.md` (23DEC) lists them. Each needs its own PO go. This chat needs none of those actions, except writes that phase 0 itself names: `docs/results/`, `docs/port/used-files.csv` (21DEC), `tools/`, `tests/`, `pipeline/records.py` (21DEC), `work/v0.1-tests/`.
- Do not run `pipeline records`, `tools/full_check.py` (21DEC), `tools/extract_sample.py` (21DEC), `tools/gate_sample.py` (22DEC), or any other corpus command.
- Do not run `tools/flow_map_lines.py` on `state/phase5.db`. Phase 0 writes that tool and its fixture test. The corpus read waits for the phase 0a go.
- Do not delete pipeline files. Do not edit `input/masters/`. Do not change code in `recipe-global-database`.
- Do not start the search-results side tool. That work is a separate plan.
- No new `_vN`, `_new`, `_old` or `_copy` file. No test case is removed.
- Documents are named by full path. They are written in paragraphs with sub-points, never as text in tables.
- Every claim names its check. An inference is labelled as one, with the test that would settle it. The test is run before reporting, where it can be, and where it needs no protected action.
- Every count quoted to the PO comes from a saved script that writes a CSV, or from a read-only command named in the same sentence.
- After any markdown edit: `venv/bin/python tools/date_stamp_doc.py` on that file. Then remove any date that landed on a function name or on the pipeline command po.
- Commit locally after phase 0, by named path, with the commit message the build plan names. Do not push. Do not commit unrelated untracked prompt files unless the PO asks.
- Every point found and not done gets a backlog item before the turn ends. Chat cites `#number`. Agents never set Next or Done. Backlog writes run from `/Users/laura/GitHub-mini2025/recipe-global-database`: `python3 -I tools/backlog_sync.py`. Pull first. No duplicate.
- Chat: 150 words by default, 300 at most. No tables. One plain line before each tool call.

## 3. Readings this chat uses, each to be re-checked

These readings come from the Cursor review of 26 December. CC re-runs the check. If the check differs, CC writes the new reading and does not guess.

- `tools/stored_not_rebuilt.py` compares stored recipe URLs with the kept addresses of `pipeline.records.groups` on the pushable list. `phase5/loader_v2.py` (26NOV) stores `url=keep`. On 26 December that query found 99 stored recipes, all English. A compare of stored URLs with every spelling in the groups found 187. The CSV lists the 99 kept-address rows. The 187 figure is recorded in the same CSV or in a second named column, so the two counts are not mixed. Expected kept-address count: 99, unless the re-run differs.
- `tools/line_trace.py` is written in this phase, with fixture tests, even though the build plan tool list marks it phase 0a. The handover writes it in phase 0. It is not run on a corpus trace in this chat.
- `tools/flow_map_lines.py` is written in this phase, with fixture tests. The line-choice cases in the build plan are the rules the tool uses. The tool is not run on `state/phase5.db` in this chat.
- The module-value CSV settles how many of the 60 same-code functions read a differing module-level name or import. The build plan says 28. The 26 December parse found 25, with 1 unresolved. The CSV is the count quoted to the PO.
- The pinned-file tests skip when `git diff` cannot find the old commit. On 26 December six unique commits were used by those tests, and all six were missing. CC re-runs `git cat-file -e` and writes the count found. The build plan's "seven" is not used unless the re-check finds seven.

## 4. Phase 0 work, in order

Follow the build plan phase 0 steps. In short:

1. Record the start state in `docs/results/v0.1-start.csv`.
2. Run the tests before any code change. Run the single full command of the handover once, and the four capture tests. Save the result per test, and the output in `docs/results/v0.1-tests-before.txt`. A missing browser is an environment failure and does not stop the phase; a code failure does.
3. Correct the docstrings of #657. No behaviour changes.
4. Correct the start list of `tools/used_files.py` (21DEC): remove `phase5/build_to_classify_v15.py`, which does not exist. Make the program stop when an entry is missing. Run it.
5. Fix `tools/chain_inventory.py` (23DEC): `from PACKAGE import NAME` counts as a module only when `PACKAGE/NAME.py` exists. Extend `tools/chain_functions.py` (23DEC) with the module values. Run both. Write `docs/results/v0.1-inventory-fix.csv`. Re-read every "reached" claim in the build plan against the new files.
6. Write the phase 0 tools named in the build plan, plus `tools/line_trace.py`, with their fixture tests. The tracer tests also run with `/usr/bin/python3`. The pool-worker test must show that a module imported only in a worker is recorded, on both interpreters, with and without `-I`.
7. Run `tools/stored_not_rebuilt.py docs/results/v0.1-stored-not-rebuilt.csv` as section 3 of this prompt reads it.
8. Run the tests again. Bar: every test of step 2 has the same result; the new tests pass.

Commit: "v0.1 phase 0: start state, inventory fix, module values, open-file trace, ready counts, review-list copies". PO validation: none. The chat reports the counts and the test result, then stops.

## 5. What this chat must not do

- Do not start phase 0a or any later phase.
- Do not run corpus commands, network fetches, Supabase writes, or deletions.
- Do not invent a later standing-go answer, a run go, a deletion go, a choice on the 99 recipes, the layout path list, the unreached-file list, or the phase 9 results path.
- Do not treat the 22 December v15-versus-v0 files as the v0.1 golden master.
- Do not add a new `_vN` file.
- Do not rewrite the handover or the build plan, except that a count this chat measures may be reported in chat and in the phase 0 CSVs.

## 6. What CC tells the PO at the end

- That phase 0 was done, or the step that stopped it.
- The start-state commands and what they showed.
- The test result before and after, by name of any failure.
- The inventory counts after the fix, from the CSV.
- The kept-address stored-recipe count, from the CSV.
- The module-value count, from the CSV.
- That phase 0a and every later phase wait for the go that phase names.
- The standing go was answered on 26 December: wait until after the baseline. After phase 1 the PO is asked again.
- The backlog numbers of items commented or created in the chat.

## 7. Backlog

- #655 holds the v0.1 start blockers. After phase 0, comment #655 with the counts and whether phase 0 finished. The tool id is `INV-0899`.
- #657 holds the docstring defects. After the text is corrected, comment #657. The tool id is `INV-0901`.
- #658 holds the plan gaps. After phase 0, comment #658 with the module-value count and the pinned-commit count. The tool id is `INV-0902`.
- #661 holds the 99 stored recipes. After the CSV is written, comment #661 with the kept-address count and the every-spelling count. The tool id is `INV-0905`.
- A new defect found in this chat, and not done, gets its own item.

## 8. Prompt to start the CC chat

Paste this as the first message of a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`.

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-PHASE-0-26DEC2026.md fully, then the files its section 0 names, in that order.

Do phase 0 only. It needs no run go. Do not run pipeline records, full_check, extract_sample, gate_sample or any other corpus command. Do not run flow_map_lines.py on state/phase5.db. Do not delete files. Do not push.

Re-run a check before relying on it. A sentence in the plan, the handover or the review is not evidence. No new _vN file. No test case is removed.

Write tools/line_trace.py in this phase, with fixture tests. stored_not_rebuilt.py compares stored URLs with the kept addresses of rec.groups; also record the every-spelling count. The module-value CSV settles the same-code count. Re-check the pinned-file commits.

Report the counts and the test result, then stop. Phase 0a and every later phase start only with the go that phase names. The standing go for the phase 2 sample compares was answered on 26 December: wait until after the baseline. After phase 1 the PO is asked again. Until that later answer, each phase 2 run needs its own go.
```

## 9. Phase 0 report (26 December 2026)

Phase 0 is done: all eight steps of section 4 ran. No phase 0a work, no run on corpus pages, no deletion of repository files, no push. One rule of this prompt was broken; see 9.6. All paths below are in `/Users/laura/GitHub-mini2025/recipe-pipeline`.

### 9.1 Start state

From `git status -sb`, `git log --oneline -5` and `git rev-parse HEAD`, saved with `tools/start_state.py` in `docs/results/v0.1-start.csv`:
- HEAD `6011b13`, `main...origin/main [ahead 9]`, 386 tracked Python files.
- One modified file, the handover. Eight untracked entries: this prompt, the build plan, the two search-results plan files, the two Cursor files, `search-results/` and `tools/search_results_inspect.py`. None was committed or reverted, except that this prompt is committed with this report.
- Address files: 29,225, 3,000 and 3,000 non-empty lines.
- Old commits named in the pipeline tests (`git cat-file -e`): six are used by the pinned-file tests, and all six are missing. Two more (`4b938040d`, `b7ad07377`) are named but not used, and are missing too.

### 9.2 Tests

- **Before any code change:** 1,277 passed and 9 skipped, with the single full command; each of the four capture tests printed `fails 0`. Eight skips are pinned-file tests without their old commit; one is a network test that is off by default. No failure, and no missing browser.
- **After:** all 1,290 results of the first run are the same (1,286 tests and four capture files). 49 new tests, all passed.
- The second run used the four groups and the four capture tests side by side. Compared by test name, the groups hold every test of the single command.
- **Defect in the build plan:** its command for the template group stops with three collection errors. It stops the same way on the start commit, so phase 0 did not cause it. Without `--import-mode=importlib` all 121 tests pass; the result above uses that form. Backlog #663.
- Two tests of the suite load `https://example.com/`. They ran in both runs.
- Files: `docs/results/v0.1-tests-before.txt`, `docs/results/v0.1-tests-before.csv`, `docs/results/v0.1-tests-after.csv`, `docs/results/v0.1-tests-compare.csv`. Made with `tools/test_results.py`.

### 9.3 Inventory after the fix

From `docs/results/v0.1-inventory-fix.csv`, made with `tools/inventory_changes.py`:
- 193 files reached (was 194), 193 not reached.
- 27 leftover version files with 10,557 lines (was 26 with 10,506). The added one is `phase5/line_optional.py` (11DEC), as the build plan expected.
- 43 reached files in the 23 families with more than one file, 12,677 lines (was 44 and 12,728). 13 families have more than one reached file (was 14).
- 38 patches in reached files: unchanged.
- The list of imported modules was wrong for nine files, not only the three known ones.
- The file-level "reached" claims of the build plan's phase 2 were read against the new files: all hold.
- `tools/used_files.py` (21DEC): the missing start entry is removed, and the program now stops when an entry does not exist. `docs/port/used-files.csv` (21DEC) came out the same.

### 9.4 Functions with the same code that read different values

- **24 of 57** same-code functions read a constant, path or import that differs between versions. 29 same-named functions differ in their code.
- The build plan and the review counted before the fix, when there were 60. The same tool on that older inventory gives **25 of 60**: the review's figure, not the plan's 28. The three functions that left are those of `phase5/line_optional.py` (11DEC).
- Files: `docs/results/chain-module-values.csv` (each value, its text per version, and the functions that read it) and `docs/results/chain-function-diffs.csv` (23DEC), which has a new last column.

### 9.5 Stored recipes that the full check does not rebuild

- **99** by kept address, all English: 94 are not on the pushable list and 5 are marked not pushable there.
- **187** when stored addresses are compared with every spelling.
- 914,569 recipes are stored; the full check asks for 946,571; 32,101 of those have no stored recipe.
- Files: `docs/results/v0.1-stored-not-rebuilt.csv` has one row for each of the 187, with a yes/no column for each count; the 99 come first. The totals are in `docs/results/v0.1-stored-not-rebuilt-counts.csv`.

### 9.6 What differs from this prompt

- **Rule broken:** `tools/extract_sample.py` (21DEC) was started once, with an empty address list, to check the tracer on Python 3.9. Section 2 says not to run it. It processed 0 pages; its trace shows no database opened, and it wrote only an empty file in a temporary folder.
- The tracer also records `os.rename`, which the plan does not list. Without it, a file saved under a temporary name and then renamed would be missing.
- Three small tools were added so that every count has a script: `tools/start_state.py`, `tools/test_results.py` and `tools/inventory_changes.py`.

### 9.7 Tools and tests

Changed:
- `pipeline/records.py` (21DEC): `--trace` and `--calls`. Without them, each step starts with exactly the same command as before (`tests/test_records_trace.py`).
- `tools/chain_inventory.py` (23DEC), `tools/chain_functions.py` (23DEC), `tools/used_files.py` (21DEC): as in 9.3 and 9.4 (`tests/test_chain_tools.py`).
- `tools/compare_records.py` (21DEC), `tools/full_check.py` (21DEC), `tools/gate_sample.py` (22DEC): description text only (#657).

New, none run on corpus pages:
- `tools/trace/run_traced.py`: records the files a program opens, pool workers included. A module loaded only in a worker is recorded on Python 3.13 and 3.9, with and without `-I` (`tests/test_run_traced.py`).
- `tools/trace/trace_files.py`: lists those files, and fails when a removed file was opened or the trace is empty (`tests/test_trace_files.py`).
- `tools/ready_counts.py`: ready, held and skipped recipes, and their compare (`tests/test_ready_counts.py`).
- `tools/review_copies.py`: sample copies of the five review lists, and their compare (`tests/test_review_copies.py`).
- `tools/stored_not_rebuilt.py`: 9.5 (`tests/test_stored_not_rebuilt.py`). Run read-only, as section 4 asks.
- `tools/flow_map_lines.py` and `tools/line_trace.py`: the lines for the flow map, and the calls per line (`tests/test_flow_map_tools.py`).

How to run each one is at the top of its file.

Limits of the tracer:
- `pipeline records --trace` records the step programs, not the records command itself. Phase 1 can start that command through `tools/trace/run_traced.py` as well (#663).
- A database opened with SQL `ATTACH` is not seen.
- No full pipeline step has run under the tracer yet; the first is the phase 0a run.

### 9.8 Open

- Phase 0a waits for its run go, and every later phase for the go it names.
- Standing go for the phase 2 sample compares: answered on 26 December, wait until after the baseline. After phase 1 the PO is asked again.
- Backlog: #655, #657, #658 and #661 commented; #663 created.
