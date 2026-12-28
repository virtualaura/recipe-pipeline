# Cursor prompt: CC writes the v0.1 build plan

Written 25 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. The source of the work is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`. Point 17 of that file says the handover is the source for a later build plan, and that it is not yet that build plan. This prompt is the instruction for writing that plan.

Kind of work: plan writing only. No pipeline code change, no deletion, no corpus run, no phase 0 tool build, no start of the v0.1 build.

The file CC writes is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md`.

## 0. How this chat starts

1. CC reads, in this order:
   - this file;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`, including points 13 to 17;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`;
   - `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, section 14, and section 13 only to keep v1 work out of v0.1.
2. CC records the start state with `git status -sb` and `git log --oneline -5`. On 25 December, after this prompt was written, `git status -sb` showed `main...origin/main [ahead 9]`, the handover modified, `CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md` untracked, and this prompt file untracked. CC runs the command again and writes only what it shows.
3. CC re-runs every check named in section 4 of this file before writing the matching plan sentence. A handover sentence is not evidence. A claim that was not re-checked is not written as fact.
4. CC writes the build plan. CC does not rewrite the handover, except to add a later review point if the PO asks for one. PO feedback blocks in the handover stay.
5. This chat does not start phase 0, does not write the new tools, and does not run `pipeline records`, `tools/full_check.py` (21DEC), extract, gate, or any other corpus command.

## 1. Roles

- **CC** writes the build plan. CC does not start the build. CC does not invent a PO acceptance. CC does not treat a recommendation, an agent commit, or a missing chat sentence as a PO answer.
- **The PO** answers the remaining open decisions. Until those answers exist as PO text, each run go and each deletion go is asked when that phase is reached. The standing phase 2 go stays open.
- A later Cursor chat reviews the build plan after CC writes it. That review does not start the build.

## 2. Rules for this work

- Global rules: no first person, no anthropomorphism, passive or third-person form, terseness.
- Protected actions stay as `CLAUDE.md` (23DEC) lists them. Each needs its own PO go. This chat needs none of those actions.
- Without a go: read-only checks, tests that only read, and writing the build-plan document.
- `recipe-global-database` is frozen. It is read. No code is changed there. Backlog writes still run from that repository: `python3 -I tools/backlog_sync.py`, guide `backlog-issues/CC-backlog-AGENT-GUIDE-v2-05DEC2026.md`. Comment IDs in that tool are the cache `id` values (`INV-0899` for #655, `INV-0900` for #656, `INV-0902` for #658), not the issue numbers.
- Documents are named by full path. They are written in paragraphs with sub-points, never as text in tables. A `|` inside a markdown table cell is escaped. The build plan itself uses no tables.
- Every claim names its check. An inference is labelled as one, with the test that would settle it. The test is run before reporting, where it can be, and where it needs no protected action. To the degree possible, do not infer. 
- After writing the build plan: `venv/bin/python tools/date_stamp_doc.py CC-v0.1-BUILD-PLAN-25DEC2026.md`. Then remove any date that landed on a function name or on the pipeline command po. `tools/date_stamp_doc.py` (23DEC) dates a backtick name that is a tracked module stem. `phase4/cc-templates/apply.py` (08NOV) makes the function name apply receive that file's date. The same happens to the checks module stem and to po.
- Commit only when the PO asks. This prompt does not ask for a commit.
- Every point found and not done gets a backlog item before the turn ends. Chat cites `#number`. Agents never set Next or Done.
- Chat: 150 words by default, 300 at most. Include product focus / impact, and best practice for any decision points. No tables. No document section references in chat. One plain line before each tool call.

## 3. What "comprehensive build plan" means

The build plan is the file a later build chat can carry out, one phase at a time, without inventing a command, a path, a go, or a check.

It is comprehensive when all of the following hold.

- Every PO decision of 25 December, as recorded in handover point 17 and in handover sections 3.1, 3.2, 3.3 and 4, is written as a decided rule. A decided point is not asked again.
- Every remaining open decision is listed as open, with what it decides and what the action does. The standing phase 2 go is one of those. Each run go and each deletion go is another, asked when that phase is reached.
- Every phase from 0 to 9 has: the files it writes or changes; the exact commands; the interpreter; the writes, including `input/masters/helper-files/NON-LATIN.csv` and `work/`; the go it needs; the check that must show 0 differences or the named bar; the commit message; and the PO validation, if any.
- Every new tool the plan names has: the path, the arguments, what it reads, what it writes, whether it needs a go to run, and the unit test on a fixture. On 25 December `ls` showed that `tools/ready_counts.py`, `tools/trace/run_traced.py`, `tools/trace/trace_files.py`, `tools/unreached_files.py`, `tools/layout_plan.py`, `tools/flow_map_lines.py`, `tools/line_trace.py` and `tools/code_map.py` did not exist. The plan does not claim they exist.
- Every gap in section 4 of this file is closed in the plan text, or left as an open PO question with the check that showed it.
- Acceptance matches handover section 3.2, including the local push-list and raw-flag checks, the v0 full check as the full-check bar, and the sample review-list copies.
- The four parts of the stated kind of work are each planned: dead-code removal, consolidation, golden-master testing, and business-rule extraction.
- A later build chat can start at phase 0 from the paste text in the build plan, and stop after phase 0 until the later goes exist.

The handover stays the source of the decisions and of the reviews. The build plan does not copy points 13 to 17. It cites them by path. Where a handover sentence is stale against a later decision or against the code, the build plan writes the current reading and names the check.

## 4. Gaps and stale sentences the build plan must settle

Each item names the defect, the check, and what the plan must write. CC re-runs the check. If the check no longer matches the defect, CC writes the new reading and does not guess.

### 4.1 Review-list copies from a dry sample run

- Handover phase 1 step 6 copies `input/masters/` to `work/v0.1-baseline/review-masters/` and starts `ingredient-cleanup/capture-v3/build_to_classify_v15.py` (14DEC) and `ingredient-cleanup/capture-v3/write_headings_csv_v15.py` (14DEC). Check: read `pipeline/records.py` (21DEC) `review_files` and `cmd`. On 25 December, `cmd` with `--dry` returned before `review_files`. `review_files` concatenates leftover output of every part, then starts those two scripts with `--masters`.
- `write_headings_csv_v15.py` (14DEC) takes one `--db`, default `state/phase5.db`. A dry run does not write `state/phase5.db`. Each part keeps `pN/load/recipes.db`. Check: read `write_headings_csv_v15.py` (14DEC) `main`, and `pipeline/records.py` (21DEC) `one_part`.
- The build plan names the exact HEADINGS write for an eight-part dry sample: which leftover folder, which `--masters`, which `--db` or which merge of the part databases, and a saved script if the two review-file scripts cannot take eight databases. The live files in `input/masters/not-main/` stay unchanged. The sample copies are the sample's worklists, not the full PO files now on disk.
- The same write is named for every later family check and for phase 6.

### 4.2 Flow map coverage

- Handover phase 0a step 5 lists `docs/flow-map/01-load.md`, `02-capture.md`, `03-leftover.md`, `04-line-writer.md`, `05-raw-flag.md`, `06-push.md`, `07-templates.md` and `08-shared-helpers.md`. Handover section 3.1 also names review files, template learn, template apply, download, download check and refresh as steps. Check: read those two places.
- The build plan either adds a flow-map file for every step 3.1 names, or writes that download, refresh and review-file rules are outside the 30-line recipe trace and names where those rules are extracted. Phase 8 maps every file and function. That later map is not the phase 0a rule list.
- Phase 0a step 1 chooses about 30 English lines. The build plan names a coverage check: every operation the map claims is shown on at least one traced line, or the missing operation is listed. The script does not exist yet. The check is written as a command the later build will run.

### 4.3 Counts, tools and docstrings

- Handover section 5 quotes 384 tracked Python files from 23 December. Check: `git ls-files '*.py'`. On 25 December that count was 386. The two extra files named in point 15 are `tools/chain_functions.py` (23DEC) and `tools/date_stamp_doc.py` (23DEC). The build plan names today's count from the check CC runs, and says phase 0 reruns the inventory after the false-reach fix.
- `tools/compare_records.py` (21DEC) line 1 still names `[--by-key]`. Check: read that line, then `venv/bin/python tools/compare_records.py --help`. The plan drops the flag, as the PO decided. Correcting the docstring is a tool-text edit for the build, listed with #657. This plan-writing chat does not edit the tool.
- `tools/full_check.py` (21DEC) writes `differences.csv`, `round-{k}.json` and `totals.csv`. Check: read the tool. The plan uses those names.
- `phase5.push_supabase.ready` is `ready(db, target, domains=None)`. Check: read the function. `tools/ready_counts.py` takes the target. Equal recipe columns do not imply equal ready lists, because `ready` also reads `recipe_processing`.

### 4.4 Stale handover sentences after the 25 December decisions

CC searches the handover for sentences that still treat a decided point as open, or that still name a replaced method. Each such sentence is listed in the build plan as stale, with the current rule.

Known on 25 December, to be re-read:

- Handover section 9 still says the baseline is copied to the place of decision 11 with a committed manifest. Decision 11 now keeps the baseline in `work/v0.1-baseline`. `work/` is not cleared until v0.1 is accepted.
- Handover decision 9 still says the full check, the sample run and `tools/code_compare.py` (22DEC) each rewrite `NON-LATIN.csv`. Phase 6 step 3 now writes sample review-list copies and does not use `code_compare.py` (22DEC) as that check. The plan names the writes of the commands phase 6 actually runs.
- Handover points 13, 14 and 15 still say several PO decisions are open. Those points stay as historical reviews. Point 17 and sections 3.3 and 4 hold the decisions.
- Handover section 6 still says `tools/code_compare.py` (22DEC) is used only for the review lists. The 25 December family check compares sample review-list copies with the baseline copies. The plan writes that method, and says whether `code_compare.py` (22DEC) is still used at all.

### 4.5 Spec bars the plan must name

- Spec 14.2 item 7 says every stored recipe and every ingredient line is the same as in v0. Spec 14.3 step 5 says the full check rebuilds all pushable recipes. The PO accepted the full-check bar as the v0 full-check result, then the same differences as v0. The build plan names both spec sentences, names the accepted bar, and measures how many stored recipes the full check does not rebuild. That count is a read-only query of `state/phase5.db` against the pushable list. If the query needs no write, it is run in this plan-writing chat and the count is written into the plan. If it cannot be run, the plan names the query and leaves the count for phase 0.
- Download-lane acceptance is the download check on 3,000 saved pages, plus tests. A rename of `fetch/overnight_capture_v2.py` (05DEC) is not checked by a live download. The PO skipped live download for the baseline. The plan keeps that skip and names the check that remains.
- Phase 5 traces the first 3,500 addresses. That is a layout check that no old file is opened. It is not a second golden master of the 29,225-address sample.

### 4.6 Ready lists on dry part databases

- `ready` skips a URL only when `pushed` and `push_dead` exist. Check: read `ready`. Whether a dry part database has those tables is still unqueried, because no part folder exists. The build plan names the query phase 1 will run on the first part database, and what `ready_counts.py` does if the tables are absent.

### 4.7 Results file and layout path list

- Decision 10 records v0.1 results in this repository. The file is named when phase 9 starts. The build plan may propose a path. It does not treat a proposed path as a PO choice.
- Decision 2 accepted the lane folders. The exact old-path to new-path list is still approved by the PO before any move. The build plan keeps that approval as a phase 3 gate.

## 5. What the build plan must contain

CC writes these parts, in this order. Each part is paragraphs with sub-points.

1. **Start.** How a later build chat starts. The files it reads. The start-state commands. The condition that phase 0 may start, and that later phases wait for their goes.
2. **Rules.** Protected actions, evidence, no result change, no new `_vN` file, one current file per step, helpers as one shared file, data scripts beside their data, unused data files left to #652.
3. **Goal and acceptance.** The 25 December reading of one file per step. The eleven acceptance lines of the handover, each with the command that measures it. The decided changes from spec section 14.
4. **Open decisions and goes.** Standing phase 2 go. Each run go and deletion go, with the writes of that run. Layout path-list approval. Unreached-file list approval.
5. **What is there today.** Counts from checks CC runs in this chat, not from memory. Known inventory errors. Missing tools. Address files. Interpreters: `/usr/bin/python3` for the template step, `venv/bin/python` for records, tests and the download check.
6. **Tools and commands.** Every existing tool the plan uses, with the command that matches the tool. Every new tool, with arguments, reads, writes, and fixture tests. The open-file trace matching `-I` for capture, leftover pass and the line writer.
7. **Phases 0 to 9.** File by file and function by function, as the handover already orders them, brought up to the 25 December decisions. After each family: tests, sample compare, ready counts, review-list copies, template compare where the template step opens that family, and the trace that no deleted or merged file is opened. On any difference: revert, backlog, redo.
8. **PO validation.** Product content only: flow map, v0 full-check differences if any, sample review-list copies, differing behaviours, layout list, unreached-file list, final maps, and the goes.
9. **Risks.** Result change, missed files, trace side effects, untraced commands, rewritten tests, sample coverage, stored-recipe drift, interpreters, baseline kept in `work/`, disk space, concurrent PO edits.
10. **Paste text** for the later build chat. It starts phase 0 only. It names this build plan by full path. It does not start a later phase without the go that phase names.
11. **Backlog.** Items this plan-writing chat creates or comments, cited by `#number`.

The plan names every script it will save, with how to run it. A count quoted to the PO comes from a saved script that writes a CSV, or from a read-only command named in the same sentence.

## 6. What CC must not do

- Do not start the v0.1 build.
- Do not write the phase 0 tools.
- Do not run corpus commands, network fetches, Supabase writes, or deletions.
- Do not edit `input/masters/`.
- Do not change code in `recipe-global-database`.
- Do not invent a PO answer for the standing go, a run go, a deletion go, the layout path list, or the phase 9 results path.
- Do not collapse two differing behaviours into one. Spec 14.1 and handover phase 2.6 keep each behaviour for the caller that uses it today.
- Do not treat the 22 December v15-versus-v0 files as the v0.1 golden master. The v0.1 baseline has not been run.
- Do not add a new `_vN` file.
- Do not rewrite the handover in this chat.
- Do not present what code happens to do as a product rule.

## 7. Checks CC runs while writing the plan

Each result is named in the build plan, with the command or the read.

- `git status -sb` and `git log --oneline -5`.
- `git ls-files '*.py' | wc -l`.
- `ls` of the eight missing tools named in section 3.
- `ls` of `docs/results/sample-29225-addresses.txt` (22DEC), `docs/results/template-sample-3000-addresses.txt` (22DEC) and `docs/results/gate-sample-3000-pages.txt` (22DEC), and a count of non-empty lines.
- `venv/bin/python tools/compare_records.py --help`, `venv/bin/python tools/full_check.py --help`, `venv/bin/python tools/code_compare.py --help`.
- Read of `tools/compare_records.py` (21DEC) line 1.
- Read of `pipeline/records.py` (21DEC) `review_files`, `cmd`, and `one_part`.
- Read of `ingredient-cleanup/capture-v3/write_headings_csv_v15.py` (14DEC) `main` and of `build_to_classify_v15.py` (14DEC) usage.
- Read of `tools/full_check.py` (21DEC) for output names and the 12 GB stop.
- Read of `phase5.push_supabase.ready`.
- Read of handover sections 3, 4, 6, 7, 9 and point 17, against the 25 December decisions.
- Search of the build plan for `[--by-key]` as a command to run. That command must not appear, except as a sentence that the flag does not exist.
- Search of the function name apply and of the command po for a false date stamp.

## 8. What CC tells the PO at the end

- The path of the build plan.
- That the build did not start.
- The remaining open decisions, as short plain lines. Each says what it decides and what the action does. A pending go is stated once.
- The backlog numbers of items commented or created in the chat.
- Any gap that the plan could not close, with the check that left it open.

## 9. Backlog

- #655 holds the v0.1 start blockers. After the plan is written, comment #655 with the plan path and whether phase 0 can start from that plan. The tool id is `INV-0899`.
- #656 holds the PO decisions. After the plan is written, comment #656 if the open list changed. The tool id is `INV-0900`. The standing go remains open unless the PO answers it.
- #657 holds the docstring defects. The `compare_records.py` (21DEC) `[--by-key]` line stays on that item until the build corrects it. The tool id is `INV-0901`.
- #658 holds the point 15 plan gaps. After the plan is written, comment #658 with which gaps the plan closed and which remain. The tool id is `INV-0902`.
- A new defect found while writing the plan, and not done in the chat, gets its own item. Pull first: `python3 -I tools/backlog_sync.py pull` from `/Users/laura/GitHub-mini2025/recipe-global-database`. Grep the cache. No duplicate.

## 10. Prompt to start the CC chat

Paste this as the first message of a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`.

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md fully, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md including points 13 to 17, then CLAUDE.md and docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md. Spec: /Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md section 14.

Write /Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md only. Do not start the v0.1 build. Do not write pipeline tools. Do not run pipeline records, full_check, extract_sample, gate_sample, or any corpus command. Do not delete files. Do not edit the handover.

Re-run the named check before each plan sentence. Keep every PO decision of 25 December. Leave the standing phase 2 go open. Close the gaps named in the build-plan prompt, or list each one that stays open with its check. After writing, run venv/bin/python tools/date_stamp_doc.py on the build plan and remove dates that landed on function names or on the command po. Do not invent a PO acceptance.

Stop when the build plan is written, the checks are named, and the PO report is given.
```

## 11. Prompt to start the Cursor chat

Paste this as the first message of a new Cursor chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`, after CC has written the build plan.

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md fully, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md including points 13 to 17. If the build plan is missing, stop and report that.

Review the build plan against the code, the handover decisions of 25 December, and the checks named in the build-plan prompt. Re-run every check. A CC sentence is not evidence. Do not start the v0.1 build. Do not write pipeline tools. Do not run corpus commands. Do not edit the build plan unless the PO asks for a correction.

Report whether a later build chat can carry out phase 0 from the plan, which gaps remain, and the open PO decisions as short plain lines. Each open line says what it decides and what the action does.
```



