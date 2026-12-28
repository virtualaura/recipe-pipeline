# Cursor prompt: finalize the v0.1 handover v2 before any build

Written 23 December 2026 for a new Cursor chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. Cursor is the controller of all work in that chat. Claude Code (CC) writes the plan text. The build does not start in this chat.

The file to finalize is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`. Its point 13 is the Cursor review of 23 December. Point 13.12 lists what must be corrected before build. This prompt turns that list into ordered work.

Kind of work: plan-text correction only. No pipeline code change, no deletion, no corpus run, no phase 0 tool build.

## 0. How this chat starts

1. Cursor reads, in this order:
   - this file;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`, including point 13;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`;
   - `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, section 14.
2. Cursor records the start state with `git status -sb` and `git log --oneline -5`. The v2 file may already be modified: point 13 was written on 23 December and was not committed in that review.
3. Cursor gives CC the paste text in section 10 of this file. CC edits only the v2 handover, then stamps dates.
4. Cursor re-reads every changed claim against the code and the checks named in this file. A claim that was not re-checked is not accepted.
5. If any correction in section 4 of this file is missing or wrong, Cursor returns that item to CC. The loop stops only when section 6 of this file holds.
6. Cursor writes the re-review as point 14 of the v2 handover. Point 13 stays. PO feedback blocks are never removed.
7. This chat does not start phase 0, does not write the new tools, and does not run `pipeline records`, `tools/full_check.py` (21DEC), extract, gate, or any other corpus command.

## 1. Roles

- **Cursor** controls the work. Cursor reads the files, names the next correction, checks CC's edit against the source, and writes point 14. Cursor does not treat CC's sentence as evidence.
- **CC** edits the v2 handover. CC does not start the build. CC does not invent a PO acceptance. CC does not remove point 13.
- **The PO** answers the open decisions in section 7 of this file. Until those answers exist as PO text, the spec sentences hold, and later phases that those decisions block do not start.

## 2. Rules for this work

- Global rules: no first person, no anthropomorphism, passive or third-person form, terseness.
- Protected actions stay as `CLAUDE.md` (23DEC) lists them. Each needs its own PO go. This chat needs none of those actions.
- Without a go: read-only checks, tests, and edits to the v2 handover.
- `recipe-global-database` is frozen. It is read. No code is changed there. Backlog writes still run from that repository: `python3 -I tools/backlog_sync.py`, guide `backlog-issues/CC-backlog-AGENT-GUIDE-v2-05DEC2026.md`. Comment IDs in that tool are the cache `id` values (`INV-0899` for #655, `INV-0900` for #656), not the issue numbers.
- Documents are named by full path. They are written in paragraphs with sub-points, never as text in tables.
- Every claim names its check. An inference is labelled as one, with the test that would settle it.
- Chat: 150 words by default, 300 at most. No tables. No document section references in chat. One plain line before each tool call.
- After every edit of the v2 handover: `venv/bin/python tools/date_stamp_doc.py CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`. Then remove any date that landed on a function name or on the pipeline command po. `tools/date_stamp_doc.py` (23DEC) dates a backtick name that is a tracked module stem. `phase4/cc-templates/apply.py` (08NOV) makes the function name apply receive that file's date. The same happens to the checks module stem and to po.
- Commit only when the PO asks. This prompt does not ask for a commit.
- Every point found and not done gets a backlog item before the turn ends. Chat cites `#number`. Agents never set Next or Done.

## 3. What "finalized" means

The v2 handover is finalized when all of the following hold.

- Every item in section 4 of this file is done in the v2 text, and Cursor has re-checked each one.
- Point 13 is still in the file, unchanged except for date stamps if a later stamp run touches it.
- Point 14 is a Cursor re-review of the finalized text. It names the check for each remaining claim.
- Open PO decisions stay listed as open. The plan does not treat a recommendation, an agent commit, or a missing chat sentence as a PO answer.
- The paste text in the v2 handover starts a later build chat only after Cursor's point 14 says the plan text can be carried out, and only for the phases whose goes and decisions are already answered.
- No v0.1 code, tool, deletion, or corpus run was made in this finalization chat.

Phase 0 of the build is a later chat. It is not this chat.

## 4. Corrections CC must make in the v2 handover

Each item names the place in the v2 file, the defect, the check that showed it, and the edit. CC re-runs the check before writing the new sentence. If the check no longer matches the defect, CC stops and reports the new reading. CC does not guess.

### 4.1 Opening claims and start state

- Opening sentence: "Every point of that plan is kept here, and every point of the review is answered in the place it concerns." Point 13.4 says this is false. Replace it with a sentence that says the v2 file replaces the first handover, that point 11 of the first file is the first review, that point 13 is the v2 review, and that point 14 will be the re-review after this finalization.
- Section 0 start state: it says `CLAUDE.md` (23DEC) had an uncommitted PO wording change. At the v2 review, `git status -sb` showed `main` ahead of `origin/main` by 9, HEAD `6011b13`, and that wording already committed. After this finalization the v2 file itself may still be uncommitted. CC runs `git status -sb` at the moment of the edit and writes only what that command shows. CC does not describe the PO's work beyond `git status`.
- Section 0 still says the memory folder does not exist and `.claude/` does not exist. CC re-runs `test -d` on both paths and keeps or corrects those two sentences from that check.

### 4.2 Who loads which file

- 5.1 pending: the unversioned `phase5/line_optional.py` (11DEC) is not imported only by the writer test and leftover writer v13. Check: `git grep -n "from phase5.line_optional import"`. On 23 December that grep also found `ingredient-cleanup/capture-v3/CC__capture_body_v3_12.py` (11DEC) line 52 and `ingredient-cleanup/capture-v3/optional_align_report_v3_12.py` (11DEC) line 25. Capture v3_15 line 103 and writer v15 line 46 import the function from `phase5.line_optional_v15`. CC writes every importer the grep finds. The align report is added to the files that must be read before `line_optional.py` (11DEC) is deleted.
- 5.1 writer test: the import list is wrong. Check: read `phase5/test_ingredient_json_write_v15.py` (21DEC). On 23 December it imported `ingredient_json_write_v4` (13DEC), `_v7` (14DEC), `_v13` (11DEC), `line_optional` (11DEC), and, inside tests, `ingredient_lines_v3` (06DEC) and `CC__capture_body_v3_8` (06DEC). `item_amounts_v4` (07DEC), `line_rules_v3` (14DEC) and `lexicon_v14` (12DEC) appeared as strings, not as imports. `CC__capture_body_v3_12` (11DEC) appeared in a comment. CC writes imports, loads, and string names as three separate lists.
- 5.1 leftover tests: add `ingredient-cleanup/capture-v3/test_optional_align_e2e_v15.py` (14DEC). Check: that test line 92 loads `optional_align_report_v3_12.py` (11DEC). That report imports `phase5.line_optional` and leftover `phase5.optional_line_key`. Phase 2 must read that test before those files are deleted.
- 5.2 `ingredient_lines` (14DEC) unversioned callers: remove `s2_phrases.py` (04SEP). Check: `phase3/s2_phrases.py` (04SEP) line 32 is `from phase3.s2_food_match import ingredient_lines, load_foods`. That is a function of `phase3.s2_food_match`, not the module `phase5.ingredient_lines`.
- 5.2 `lines` unversioned callers: replace "the loader set and 12 more files" with an exact list from source imports of `phase5.lines`, not from the inventory imports column. Check: `git grep` of `from phase5.lines import` and `from phase5 import lines`. Name the stem collision: `phase4/lines.py` (18NOV) and `phase5/lines.py` (25NOV) share the stem `lines`. `phase4/extract_all.py` (25NOV), `phase4/cc-templates/checks.py` (08NOV), `phase4/colon_test.py` (25SEP) and `phase4/ld_mismatch.py` (18NOV) import `phase4.lines`.
- Section 5: keep the sentence that the inventory has a known false reach. Add the other false name matches found on 23 December: `s2_phrases` (04SEP) and the stem `ingredient_lines` (14DEC); `is_raw_full.py` (25NOV) imports `raw_flag` (21DEC) from `phase4.extract_all`, and `pipeline/raw_flag.py` (21DEC) is a tracked stem. Phase 0 step 2 must say: after the inventory fix, re-read every "reached" and "who loads it" claim. The current CSVs are not final.
- 5.2 and later: write function names without a date stamp. The line_rules function apply is not `phase4/cc-templates/apply.py` (08NOV).

Pseudo-code for the caller lists:

```
for each family named in 5.2:
    grep source imports of that module, not version-chains.csv imports
    write the exact file list
    if a name in version-chains.csv is a function or a shared stem:
        say so, and do not list that file as a caller
```

### 4.3 Tools and commands

- 6.3 full check: the code writes `differences.csv`, `round-{k}.json` and `totals.csv`. Check: read `tools/full_check.py` (21DEC). The docstring says `rounds.csv`. The code does not write that file. `git grep rounds.csv` on 23 December found only the docstring and the plan. Replace `rounds.csv` with the three names the code writes. Name the 12 GB free-space stop in 6.3 and in section 9. Check: `full_check.py` (21DEC) lines 37 to 39.
- 6.3 ready counts: `ready` is `ready(db, target, domains=None)`. Check: read `phase5/push_supabase.py` (19DEC). The planned command `tools/ready_counts.py WORK OUT.csv` has no target. Add the target argument. Name `tools/ready_compare.py` (21DEC), which already calls `ready(db, target)` on `state/phase5.db`. Say why a new tool is still required: the baseline lives in part databases under a work folder, and `ready_compare.py` (21DEC) compares one original database with `state/phase5.db`. Phase 0 step 4 must say: `ready` reads `recipes`, `recipe_processing`, and, when those tables exist, `pushed` and `push_dead`. `compare_records` (21DEC) does not open `recipe_processing`. Equal recipe columns do not imply equal ready lists. The "if it reads only columns that compare_records compares" sentence is false and is removed.
- 6.3 start clone: `tools/v15_code_copy.py` (22DEC) does not `git clone` this repository. Check: read that script. It `git archive`s `recipe-global-database` HEAD, applies path edits, and links `state`, `mirror`, `input`, `venv`, `reports` and `tools`. Keep the six link names. Stop calling the clone "that script's method". Write the clone commands as the plan's own method, with those links.
- 6.3 download check: name the interpreter. Decision 4 says the download check runs with `/usr/bin/python3`. Phase 1 step 5 uses `venv/bin/python`. Pick one interpreter, write it in decision 4, 6.3, phase 1 step 5, and every later download-check compare. Spec 12.3's 3.9 versus 3.13 figures are template figures. They do not decide the download-check interpreter. The same interpreter must be used on both sides of the compare.
- 6.3 template step: keep `/usr/bin/python3`. That matches `pipeline/templates.py` (13DEC) `PY` and spec 12.3.
- Phase 0 step 3: `python -I` ignores `PYTHONPATH` and other `PYTHON*` variables, and implies `-E` and `-s`. Name those parts. The new tracer must match `-I` for capture, leftover pass and the line writer.
- Phase 0 step 5: `--help` works for `compare_records.py` (21DEC), `full_check.py` (21DEC) and `code_compare.py` (22DEC). It fails for `review_lists_compare.py` (22DEC), `extract_sample.py` (21DEC), `gate_sample.py` (22DEC) and `jsonl_compare.py` (22DEC). Check: run those seven `--help` commands. Replace the four failing `--help` checks with a read of each script's docstring and a written positional command. Do not add argparse in this finalization chat: that would be a tool change, and this chat edits the plan only. A later build chat may add `--help` if the finalized plan says so.
- Phase 0a step 2: the written command has `--trace` and does not pass `--calls`. Write the call-mode command in full, including `docs/flow-map/trace-lines.csv` or the lines file the call mode needs. Name `tools/trace_lines.py` (22DEC), which already runs the records steps on named URLs with a copy of `input/masters`. Say why phase 0a still uses `pipeline records --dry`: the flow map must follow the same program boundaries as a records run. The masters copy in `trace_lines.py` (22DEC) is the path that avoids writing the real `NON-LATIN.csv`. If the plan keeps `pipeline records --dry`, the go must keep naming that write.
- Phase 1 step 7: `pipeline templates learn` and apply do not write `state/phase4.db`. Check: `cc_loop.py` (03NOV) reads `state/phase4.db` and writes template JSON and `loop/state.json`; `kit.py` (20OCT) writes `state/cc-templates.db`; `domain_run.py` (03NOV) writes `state/cc-templates.db` and is read-only on `phase4.db`; `remeasure_loop.py` (22OCT) reads `state/phase4.db`. Correct the reason. Keep the decision not to run learn and apply: they write those other files, and learn starts model sessions.
- Phase 1 step 7: add `pipeline po --list` to the dry or status list only after a read of `pipeline/__main__.py` (09DEC) shows what `--list` does. On 23 December the help said "list only; open nothing". Whether it fetches was not run. If that is still unread, list the command as not run, with that reason.
- Phase 1 step 7: `pipeline templates status` starts `pipeline/templates_probe.py` (08DEC) with `/usr/bin/python3`. Name that interpreter on the traced status command.
- 2.8: `git grep overnight_capture_v2` finds more than `pipeline/plain.py` (08DEC). On 23 December it also found `pipeline/run.py` (08DEC), `pipeline/register.py` (09DEC), `pipeline/fetch.py` (05DEC), `pipeline/upload.py` (08DEC), `tools/used_files.py` (21DEC), and tests. List every hit. A rename changes every live path and every start list, not only `plain.py` (08DEC).

### 4.4 Goes, decisions, and spec differences

- `CLAUDE.md` (23DEC) says each protected action needs its own PO go. Decision 5 is a standing go for every phase 2 sample compare. Either name one go per sample run, or add a proposed change of the `CLAUDE.md` (23DEC) rule to the PO decision list. Do not leave a standing go that contradicts `CLAUDE.md` (23DEC) without saying so.
- Name a go for every corpus run the plan still contains: phase 3 lane checks, phase 5 traced sample, phase 8 retrace, phase 2.7 and 2.8 template and gate compares, and phase 6 steps 2 to 5. Decision 9 as written covers only the full check. `full_check` (21DEC) also rewrites `NON-LATIN.csv`. Name that write on decision 9.
- 3.2 item 8 and 3.3 change 1: remove "The PO asked on 23 December why those are needed, and accepted the update in chat." Point 13.4 found no PO sentence. Keep the test-count change as a proposal. Until the PO accepts it, spec 14.4 holds: the test suite gives the same result as before.
- 3.3: add every remaining spec difference that point 13.5 named:
  - spec 14.3 step 3 uses `code_compare.py` (22DEC) and then `compare_records --by-key`. The v2 family check uses `pipeline records --dry` and `compare_records` (21DEC), and uses `code_compare` (22DEC) only for review lists;
  - spec 14.2 item 1 example names `capture_body.py`. The plan names `capture.py`;
  - spec 14.3 step 6 says tests that import old versions import the single file instead. The plan removes some of those cases;
  - spec 14.2 says single files, not chains. The plan defines a step as one entry file and still leaves leftover-pass, review-file, template, push and download chains;
  - acceptance 9 does not name the phase 4 "data script" kind.
- Until the PO accepts each 3.3 item, the spec sentence holds. Write that next to each item.
- Phase 0a step 5: "SSOT G.0" is not one file. `MIRROR-BACKFILL-phase4-SSOT.md` has a G.0 rulings register. `CONSOLIDATION-SB-PUSH-phase5-SSOT.md` also has a G.0. The blueprint G.0 is a different text. `CLAUDE.md` (23DEC) says product rulings live in part B of `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC) until the PO decides where they live. Use part B only, unless the PO names another file. Do not write "SSOT G.0" as if it were one path.

### 4.5 Later phases that the plan text must make executable

- Phase 7: `tools/used_files.py` (21DEC) start list includes `phase5/build_to_classify_v15.py`. That path does not exist. The live script is `ingredient-cleanup/capture-v3/build_to_classify_v15.py` (14DEC). Phase 7 must correct the start list before `used_files.py` (21DEC) is rerun, or record that the missing path is skipped. Check: `ls phase5/build_to_classify_v15.py` and read `tools/used_files.py` (21DEC) `START`.
- Section 5 line counts: keep the sentence that inventory counts are `src.count("\n") + 1`. Do not mix those figures with `wc -l` without saying which check produced the number.
- 3.1 raw flag: "about 15 `is_raw_*` files". On 23 December `git ls-files` found 14 Python files in `is-raw-cleanup-16DEC2026/` and 1 in `is-raw-cleanup-24NOV2026/`. One of the 15 is `is_raw_final.py` (18DEC). Write 15 files, and name `is_raw_final.py` (18DEC) separately from the `is_raw_v*` names.
- Paste text in the v2 handover section 10: replace it with paste text that starts a later build chat only after point 14 exists. The current paste text starts phase 0 at once. That is too early while point 13.12 is still open.

### 4.6 What CC must not change

- Point 13 stays.
- Spec section 14 stays the PO text until the PO accepts a 3.3 change.
- Decision 1 recommendation A may stay as a recommendation. It is not a PO choice until the PO chooses.
- Decision 2 layout stays a proposal until the PO approves a path list.
- No new `_vN` file. No pipeline code edit. No inventory rerun in this chat: `tools/chain_inventory.py` (23DEC) writes `docs/results/*.csv`. That rerun belongs to phase 0 of the build.

## 5. Cursor control loop

Cursor runs this loop. CC does not declare the plan finalized.

```
read v2 handover, including point 13
record git status -sb

for each item in section 4 of this prompt:
    Cursor names the item, the file place, and the check
    CC re-runs the check
    CC edits only that place in the v2 handover
    CC runs tools/date_stamp_doc.py on the v2 handover
    CC removes dates that landed on function names or on the command po
    Cursor re-runs the same check
    if the new sentence does not match the check:
        return the item to CC
    else:
        mark the item done in Cursor's own notes, not by deleting point 13

when every section 4 item is done:
    Cursor reads the whole v2 handover again
    Cursor re-runs the checks in section 6
    Cursor writes point 14
    Cursor does not start the build
```

CC works one item at a time, or one small group of items that share one check. A single rewrite of the whole v2 file is refused: a whole-file rewrite hides which claim changed.

## 6. Checks Cursor runs before writing point 14

Cursor runs these checks after CC's last edit. Each result is written into point 14.

- `git status -sb` and `git log --oneline -5`.
- `git grep -n "from phase5.line_optional import"`.
- Read of `phase5/test_ingredient_json_write_v15.py` (21DEC) import lines and of the string lists the plan now cites.
- Read of `phase3/s2_phrases.py` (04SEP) line 32.
- `git grep` of imports of `phase5.lines` and of `phase4.lines`.
- Read of `tools/full_check.py` (21DEC) for output file names and the 12 GB stop.
- Read of `phase5.push_supabase.ready` signature and of the tables it opens.
- `venv/bin/python tools/compare_records.py --help`, `tools/full_check.py --help`, `tools/code_compare.py --help`.
- `venv/bin/python tools/review_lists_compare.py --help`, `tools/extract_sample.py --help`, `tools/gate_sample.py --help`, `tools/jsonl_compare.py --help`. Record the failure. Do not treat a failure as a plan command.
- `ls` of `tools/ready_counts.py`, `tools/trace/run_traced.py`, `tools/trace/trace_files.py`, `tools/unreached_files.py`, `tools/layout_plan.py`, `tools/flow_map_lines.py`, `tools/line_trace.py`, `tools/code_map.py`. On 23 December none of those existed. After this finalization chat they must still be absent: this chat does not build them.
- `ls phase5/build_to_classify_v15.py` and `ls ingredient-cleanup/capture-v3/build_to_classify_v15.py`.
- Read of decision 4, 6.3, and phase 1 step 5: one download-check interpreter.
- Read of phase 0a step 2: the call-mode command is complete.
- Read of 3.3: every spec difference named in point 13.5 is listed, and each says the spec holds until the PO accepts it.
- Search of the v2 handover for "accepted the update in chat". That sentence must be gone unless a PO text is cited by path.
- Search of the v2 handover for `rounds.csv`. That name must be gone, or it must say the docstring is wrong and the code writes other files.
- Search of the v2 handover for `s2_phrases` (04SEP) as a caller of `phase5.ingredient_lines`. That claim must be gone.
- Search of the function name apply and of the command po for a false date stamp.

Point 14 states, for each check, the command or read, and the result. If any check fails, point 14 says the plan is not finalized, and the build still does not start.

## 7. PO decisions that stay open

These are not decided by this finalization. Cursor lists them at the end of the chat, as short plain lines. Each line says what it decides and what the action does. A decided point is never asked again. Search the v2 file, point 13, `CLAUDE.md` (23DEC), and #656 before asking.

- Shared helpers A or B. Decision 1 recommends A. This decides whether phase 2.6 keeps one helper file or copies helpers into callers.
- Folder layout. Decision 2 proposes lane folders. This decides whether phase 3 may move files, after a path list is approved.
- The 3.3 changes, including the test-count rule, `code_compare` (22DEC) as the family check, the capture file name, and the reading of "one file per step".
- Where v0.1 results are recorded. Decision 10.
- Where the baseline is kept. Decision 11.
- Whether a standing phase 2 run go is allowed, or each sample run needs its own go.
- The run goes and deletion goes, when those phases are reached. They are not asked in this finalization chat unless the PO asks to start the build in the same breath.

Phase 0 of a later build chat needs no run go. It still needs a finalized plan. Phase 0a needs the line-trace run go.

## 8. What Cursor tells the PO at the end

- Whether point 14 says the plan text can be carried out.
- The path of the v2 handover.
- That the build did not start.
- The open PO decisions from section 7, as short plain lines.
- The backlog numbers of items commented or created in the chat.

If point 14 says the plan is not finalized, Cursor names the failed checks and does not offer a build start.

## 9. Backlog

- #655 holds the v0.1 start blockers and the v2 plan. After point 14, comment #655 with the re-review result. The tool id is `INV-0899`.
- #656 holds the open PO decisions. After point 14, comment #656 if the open list changed. The tool id is `INV-0900`.
- A new defect found while finalizing, and not done in the chat, gets its own item. Pull first: `python3 -I tools/backlog_sync.py pull` from `/Users/laura/GitHub-mini2025/recipe-global-database`. Grep the cache. No duplicate.

## 10. Paste text for CC

```
Finalize the v0.1 plan text only. Do not start the build. Do not write pipeline tools. Do not run pipeline records, full_check, extract_sample, gate_sample, or any corpus command. Do not delete files.

Controller: Cursor, in this chat. Plan to edit: /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md. Instructions: /Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md. Read both fully, then CLAUDE.md and docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md. Spec: /Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md section 14.

Work one correction at a time from the finalization prompt. Re-run the named check before each edit. Keep point 13. After each edit, run venv/bin/python tools/date_stamp_doc.py on the v2 file and remove dates that landed on function names or on the command po. Do not invent a PO acceptance. Do not treat decision 1A or the proposed layout as decided.

When Cursor asks for the next item, do that item only. Stop when Cursor writes point 14.
```

## 11. Paste text for the new Cursor chat

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md fully, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md including point 13. Cursor controls the work. CC finalizes the v2 plan text only. Do not start the v0.1 build. Do not write the phase 0 tools. After the corrections, Cursor re-checks every claim and writes point 14. Open PO decisions stay open until the PO answers them.
```
