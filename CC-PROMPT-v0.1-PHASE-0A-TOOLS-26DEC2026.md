# Claude Code prompt: change the phase 0a flow-map tools

Written 26 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. The source of the work is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md` ("the build plan"), phase 0a. The handover `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` stays the source of the decisions and reviews.

Kind of work: tool changes and fixture tests only. No phase 0a run, no flow-map documents, no later phase, no corpus command, no deletion of pipeline files, no push.

## 0. How this chat starts

1. CC reads, in this order:
   - this file;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md`, fully, including phase 0a and point 12;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`, including points 13 to 17 and the phase 0a text;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-PHASE-0-26DEC2026.md`, section 9, for the tools phase 0 wrote;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`;
   - `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, section 14. Section 13 is read only to keep v1 work out of v0.1.
2. CC records the start state with `git status -sb`, `git log --oneline -5` and `git rev-parse HEAD`. CC writes only what those commands show. Uncommitted files are reported, not committed or reverted, unless this prompt names them as writes of this chat.
3. CC re-runs a check before relying on it. A sentence in the build plan, the handover, the phase 0 report, or this prompt is not evidence.
4. CC changes the tools named in section 4, with fixture tests. CC does not write the flow map.
5. This chat does not start the phase 0a run or any later phase.

## 1. Roles

- **CC** changes the tools. CC does not invent a PO acceptance. CC does not treat a recommendation as a PO answer.
- **The PO** reviews the flow map after the later run. This chat stops at the tools.
- Writing tools and running their fixture tests needs no go. Running a tool on `state/phase5.db`, or running `pipeline records`, needs the phase 0a run go. That go is not given in this chat.

## 2. Rules for this work

- Global rules: no first person, no anthropomorphism, passive or third-person form, terseness.
- Protected actions stay as `CLAUDE.md` (23DEC) lists them. Each needs its own PO go. This chat needs none of those actions, except writes this prompt names: `tools/`, `tests/`, `pipeline/records.py` (26DEC), and fixture files under a temporary folder.
- Do not run `pipeline records`, `tools/full_check.py` (26DEC), `tools/extract_sample.py` (21DEC), `tools/gate_sample.py` (26DEC), or any other corpus command.
- Do not run `tools/flow_map_lines.py` (26DEC) on `state/phase5.db`. Do not open `state/phase5.db`.
- Do not write `docs/flow-map/00-pipeline.md`, the step files, or `examples.md`. Those wait for the phase 0a run.
- Do not delete pipeline files. Do not edit `input/masters/`. Do not change code in `recipe-global-database`.
- Do not start the search-results side tool. That work is a separate plan.
- No new `_vN`, `_new`, `_old` or `_copy` file. No test case is removed. The existing files are changed.
- Documents are named by full path. They are written in paragraphs with sub-points, never as text in tables.
- Every claim names its check. An inference is labelled as one, with the test that would settle it. The test is run before reporting, where it can be, and where it needs no protected action.
- Every count quoted to the PO comes from a saved script that writes a CSV, or from a read-only command named in the same sentence.
- After any markdown edit: `venv/bin/python tools/date_stamp_doc.py` on that file. Then remove any date that landed on a function name or on the pipeline command po.
- Commit locally after the tool changes, by named path, with the commit message in section 4. Do not push. Do not commit unrelated untracked prompt files unless the PO asks.
- Every point found and not done gets a backlog item before the turn ends. Chat cites `#number`. Agents never set Next or Done. Backlog writes run from `/Users/laura/GitHub-mini2025/recipe-global-database`: `python3 -I tools/backlog_sync.py`. Pull first. No duplicate.
- Chat: 150 words by default, 300 at most. No tables. One plain line before each tool call.

## 3. What the tools do today, each to be re-checked

These readings come from a source read on 26 December. CC re-reads the files. If a reading differs, CC writes the new reading and does not guess.

- `tools/flow_map_lines.py` (26DEC) reads every English recipe in a database and writes `docs/flow-map/trace-lines.csv` and `docs/flow-map/trace-urls.txt`. For each case it takes the matching line found in the fewest recipes, then the matching line found in the most recipes. A line found in one recipe is allowed. It does not write a list of every English line.
- `tools/trace/run_traced.py --calls LINES.csv` records a function call when an argument holds the text of a line in column `line` of that file. `holds` looks through the chosen lines for each text. With a few dozen lines that is enough. With every English line it would scan the whole list for each text. That scan is not used for the coverage pass.
- `pipeline records --calls CSV` passes that file to every step. `--calls` needs `--trace`. Without those flags, each step starts as before.
- `tools/line_trace.py merge` writes `docs/flow-map/trace-calls.csv` from a traced run. `check` compares that file with the map. `coverage` lists every function named in map files 01 to 05 and 08 that no line in `trace-calls.csv` reached. It does not read a full-line coverage pass.
- The build plan says every English line is checked, and only a short example set is written up. The tools on disk do not yet do that coverage pass.

## 4. Tool changes, in order

The existing files are changed. No second copy of a tool is added.

1. Re-read the four files named in section 3, and `tests/test_flow_map_tools.py` (26DEC), `tests/test_run_traced.py` (26DEC) and `tests/test_records_trace.py` (26DEC). Write what they do today, from that read.
2. Change `tools/flow_map_lines.py` (26DEC).
   - Keep the example-line pick as it is: rare line and common line per case, `--extra`, `--per-case`, `trace-lines.csv` and `trace-urls.txt`. Those lines stay the walkthrough set.
   - Add `--coverage`. With that flag, also write every distinct English printed line of the database that was read. One row per distinct line: the line, the recipe count, one address, the food, and the cases that line matches, in the same case order the tool already uses. A line that matches no case is still written, with an empty case field.
   - The full line list and the full address list are expected to be large. Write them under the output folder as `coverage-lines.csv` and `coverage-urls.txt`. `coverage-lines.csv` has a column `line`, so the tracer can read it. Also write `coverage-counts.csv` with the English recipe count, the distinct line count, the lines found in one recipe, and the line count of each case. Counts quoted later come from that CSV.
   - Without `--coverage`, the tool writes only the example files, as today.
   - The fixture test uses a temporary database. It does not open `state/phase5.db`.
3. Change `tools/trace/run_traced.py` (26DEC) and `pipeline/records.py` (26DEC).
   - Keep `--calls LINES.csv` as today: full call rows for the example lines, with arguments before and after.
   - Add `--coverage CSV`. It needs `--trace`. It records a compact row when a call holds a line of that file: step, line, file, function. It does not write the argument dump. A call inside such a call is recorded for the same line, so a function that receives already cleaned text is not missed.
   - The coverage matcher looks up a text in an index of the coverage lines. It does not scan every coverage line for every text. A short line still has to be the whole text, as today.
   - `--calls` and `--coverage` may be given together. The example lines keep the full rows. The coverage lines keep the compact rows.
   - Without `--trace`, `--calls` and `--coverage`, each step starts exactly as today.
   - `pipeline records --coverage CSV` passes that file to every step, the same way `--calls` is passed.
4. Change `tools/line_trace.py` (26DEC).
   - Keep `merge`, `check` and the example-line `coverage` path for a run that has only example lines.
   - Add `merge-coverage DIR`. It writes `coverage-calls.csv`: one compact row per line, file and function, from the coverage trace.
   - Change `coverage` so that, when `coverage-calls.csv` exists, it lists every function named in map files 01 to 05 and 08 that no coverage line reached. When that file is absent, it keeps today's reading of `trace-calls.csv`.
   - `coverage` also writes `coverage-counts.csv`: functions named in those map files, functions reached, functions not reached, and coverage lines that reached at least one function.
5. Extend the fixture tests. No existing test case is removed.
   - `tests/test_flow_map_tools.py` (26DEC): `--coverage` writes every distinct English line of the fixture, including a line found once and a line that matches no case. The example pick is unchanged. Italian lines are not written.
   - `tests/test_run_traced.py` (26DEC): `--coverage` records a compact row for a coverage line that is not an example line. A function that receives already cleaned text is recorded. `--calls` still writes the full example rows. The tracer tests also run with `/usr/bin/python3`.
   - `tests/test_records_trace.py` (26DEC): without the flags, the command list equals today's. With `--coverage`, the coverage file is passed to every step.
   - `tests/test_flow_map_tools.py` (26DEC): `coverage` reads `coverage-calls.csv` when that file exists. A function reached only by a rare coverage line is not listed as missed. A function reached by no coverage line is listed.
6. Run the fixture tests of those four files. Bar: every existing test of those files has the same result; the new tests pass. Do not run the full suite unless a changed file is imported by other tests. If `pipeline/records.py` (26DEC) changed, also run `tests/test_records_trace.py` (26DEC) and any other test that imports `pipeline.records`.
7. Commit by named path: "v0.1 phase 0a tools: full-line coverage pass". PO validation: none. The chat reports the test result and stops.

The later phase 0a run, after its go, is named here so the tools write the files that run will need. This chat does not run it:

```
venv/bin/python tools/flow_map_lines.py --coverage
venv/bin/python -m pipeline records --urls work/flow-map/coverage-urls.txt --dry --keep --work work/flow-map --parts 8 --trace work/flow-map/trace --calls docs/flow-map/trace-lines.csv --coverage work/flow-map/coverage-lines.csv
venv/bin/python tools/line_trace.py merge work/flow-map/trace
venv/bin/python tools/line_trace.py merge-coverage work/flow-map/trace
venv/bin/python tools/line_trace.py coverage
```

If `flow_map_lines.py --coverage` writes the full lists under `docs/flow-map/` by default, the later run uses those paths instead, and files over 1 MB are listed in `.gitignore` (23DEC). The fixture tests do not depend on which of those two folders the default is. CC writes the default it chose, and why, in the report.

## 5. What this chat must not do

- Do not start the phase 0a run or any later phase.
- Do not write the flow-map documents.
- Do not run corpus commands, network fetches, Supabase writes, or deletions.
- Do not open `state/phase5.db`.
- Do not invent a phase 0a run go.
- Do not add a new `_vN` file.
- Do not rewrite the handover or the build plan, except that a default path this chat chooses may be reported in chat.

## 6. What CC tells the PO at the end

- That the tool changes were done, or the step that stopped them.
- The start-state commands and what they showed.
- The test result of the named test files, by name of any failure.
- The default folder of the full coverage lists.
- That the phase 0a run still waits for its go.
- The backlog numbers of items commented or created in the chat.

## 7. Backlog

- #658 holds the plan gaps, including the phase 0a tool gap commented on 26 December. After the tools change, comment #658 with the test result and whether the full-line coverage pass is in the tools. The tool id is `INV-0902`.
- A new defect found in this chat, and not done, gets its own item.

## 8. Prompt to start the CC chat

Paste this as the first message of a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`.

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-PHASE-0A-TOOLS-26DEC2026.md fully, then the files its section 0 names, in that order.

Change the phase 0a flow-map tools only. Writing the tools and running their fixture tests needs no go. Do not run pipeline records, full_check, extract_sample, gate_sample or any other corpus command. Do not open state/phase5.db. Do not write the flow-map documents. Do not delete files. Do not push.

Re-run a check before relying on it. A sentence in the plan, the handover, the phase 0 report or this prompt is not evidence. No new _vN file. No test case is removed.

Keep the example-line pick. Add a coverage list of every English line. Add a compact coverage trace that can hold every English line without scanning the whole list for each text. Make line_trace.py coverage read that pass. Fixture tests only.

Report the test result, then stop. The phase 0a run waits for its go.
```
