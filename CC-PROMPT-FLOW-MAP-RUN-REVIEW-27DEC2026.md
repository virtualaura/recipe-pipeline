# Claude Code prompt: review the phase 0a run scripts for efficiency and architecture

Written 27 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`.

Kind of work: a review only. Read the code. Do not change it. Do not run `pipeline records`, `tools/flow_map_run.py` (26DEC), `tools/flow_map_run_leftover_work.py` (27DEC), or any other corpus command. Do not open `state/phase5.db`. Do not delete files. Do not push.

## 0. How this chat starts

1. Read, in this order:
   - this file;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/flow_map_run.py`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/flow_map_run_leftover_work.py`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/trace/run_traced.py`, especially `Index`, `Coverage`, `read_lines` and `install`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/flow_map_lines.py`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/tools/line_trace.py`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/pipeline/records.py`, the `--trace`, `--calls` and `--coverage` path;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md`, phase 0a;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`.
2. Record the start state with `git status -sb`, `git log --oneline -5` and `git rev-parse HEAD`. Write only what those commands show.
3. Re-read the code before relying on a sentence in this prompt. A sentence here is not evidence.

## 1. Goals the run must serve

The phase 0a flow map is a guide the PO can read. It shows what happens to a recipe line, in what order, and which rule each step carries. v0.1 does not change pipeline results.

Two jobs stay separate. Every English line is checked, so a rare line is not missed. Only a short set of example lines is written up. The example lines keep full call rows. The coverage lines keep compact rows: line, file, function.

The run must finish on this computer without hanging it. Progress must be visible in the terminal while the work runs. Results must be written as the work proceeds, not only at the end. The coverage matcher must look a text up in an index. It must not scan every coverage line for every text. A short line still has to be the whole text.

## 2. What happened on 27 December, to be re-checked, not assumed

These are observations from the run chat. CC re-checks any figure it quotes.

- The line pick finished. `docs/flow-map/trace-lines.csv` holds the example lines. `work/flow-map/coverage-lines.csv` holds the distinct English lines. `work/flow-map/coverage-counts.csv` recorded 894,176 English recipes and 3,537,746 distinct lines. `work/flow-map/coverage-urls.txt` holds 795,312 addresses.
- `tools/flow_map_run_leftover_work.py` (27DEC) then started `pipeline records --dry` on those addresses, with `--parts 8`, `--calls` and `--coverage`.
- After more than four hours, no part had created its `load` folder. Each load trace still held only the two start rows. `phase5.loader_v2` creates the `load` folder at the start of `main`. `run_traced.py` (27DEC) calls `install` before the target runs.
- One sampled loader process had a physical footprint of about 22.5 GB. Swap was nearly full. The computer hung.
- The run was stopped. The empty part folders and traces were removed. The line lists were kept.
- After that stop, `run_traced.py` (27DEC) was changed so fail-link outputs are not copied onto every trie node, and so index progress is printed. `flow_map_run_leftover_work.py` (27DEC) was changed to `--parts 1`. `flow_map_run.py` (26DEC) still uses `--parts 8`.

## 3. What the review must answer

Review `tools/flow_map_run.py` (26DEC) for efficiency and architecture, given the goals in section 1. The script itself is a short runner. The cost sits in the commands it starts. Read those commands. Do not review the runner alone.

Answer each point with the file and the function or line that decides it.

- Does `flow_map_run.py` (26DEC) still start 8 parts, each building its own coverage index? Does that match the leftover script?
- Is the coverage index a sound architecture for 3,537,746 lines, or does the Python trie still cost more memory than this computer can hold?
- Does the coverage trace write one row per call per held line, including nested calls? What does that imply for disk and time, if a measured row is about 111 to 206 bytes?
- Where does the run print progress, and where does it stay silent?
- Where does it write as it goes, and where does a long step write nothing until it ends?
- Can the finished line lists be reused, or does `flow_map_run.py` (26DEC) always pick the lines again?
- Does the architecture still meet the two jobs: every English line checked, and a short example set written up?
- What is the smallest change that would let the run finish without hanging the computer, while still checking every English line?

Do not treat a recommendation as a PO decision. Do not invent a run time. If a cost was not measured, say so, and name the measurement that would settle it.

## 4. What CC tells the PO at the end

- The start-state commands and what they showed.
- Whether `flow_map_run.py` (26DEC) and `flow_map_run_leftover_work.py` (27DEC) start the same records command.
- The architecture and efficiency findings, each with the file and line.
- What can be kept from the finished line lists.
- The smallest change that would make a later run able to finish, labelled as a proposal.
- That no code was changed and no corpus command was run.

## 5. Prompt to start the CC chat

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-FLOW-MAP-RUN-REVIEW-27DEC2026.md fully, then the files its section 0 names, in that order.

Review tools/flow_map_run.py for efficiency and architecture, given the phase 0a goals. The runner is short; the cost is in the commands it starts. Read those too, including tools/trace/run_traced.py.

Do not change code. Do not run pipeline records, flow_map_run.py, flow_map_run_leftover_work.py, or any other corpus command. Do not open state/phase5.db. Do not delete files. Do not push.

Re-read the code before relying on a sentence in the prompt. Report the findings, then stop.
```

## 6. Findings (CC review, 27 December 2026)

No code was changed and no corpus command was run. `state/phase5.db` was not opened. Nothing was deleted or pushed.

Measured figures come from `/private/tmp/claude-501/s/963877405332/scratchpad/measure_trace_cost.py`, which writes `measure_trace_cost.csv` in the same folder. It reads `work/flow-map/coverage-lines.csv` and synthetic data only. That folder is temporary; neither file is in the repository. Points marked "inference" were not measured on a pipeline run.

### 6.1 Verdict

Neither runner can be expected to finish on this computer, and `--parts 1` does not fix that. There are three separate causes: the index is too large, the tracer searches the pipeline's large lookup tables on every call, and the rows written are too many. Each one needs its own change (6.10).

### 6.2 Start state

- `git status -sb`: `main...origin/main [ahead 15]`; `CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` modified; `search-results/HOW-TO-RUN.md` deleted; untracked: this file, four other prompt, plan and how-to files, `Older scripts for pipeline.txt`, `docs/cursor-transcripts/`, `docs/flow-map/`, `docs/prompts-done/` and `search-results/validation-sample.html`.
- `git log --oneline -5`: `c8a756b`, `0308b1d`, `b2421b7`, `9dc305c`, `f8e8291`.
- `git rev-parse HEAD`: `c8a756b6a3b086ef070cc5ecb80f9231ae85ea2d`.

### 6.3 Do the two runners start the same records command?

No. The command is the same except for the number of parts: `tools/flow_map_run.py:20` has `--parts 8`, `tools/flow_map_run_leftover_work.py:22` has `--parts 1`. `flow_map_run.py` also picks the lines first (`:18`).

The leftover script says one part means "the coverage index is built once" (`tools/flow_map_run_leftover_work.py:8`). The code does not do that.

- `pipeline/records.py:84` (`command`) starts every step through the tracer, and `tools/trace/run_traced.py:417` (`install`) builds the index in every traced process.
- One part has six steps: load, capture, leftover, dry, write, raw (`pipeline/records.py:132`, `one_part`). The raw step also starts two workers (`pipeline/raw_flag.py:33` and `:69`), and each worker gets the index too (`tools/trace/run_traced.py:406`).
- So one part builds the index 8 times, and 8 parts build it 64 times. In the raw step, 3 copies are in memory together for each part.

### 6.4 Is the index sound for 3,537,746 lines?

No. `Index` (`tools/trace/run_traced.py:253`) keeps one Python dict and one list for every node.

- All lines together need 73,591,979 nodes (exact count).
- A node takes about 264 bytes, measured on samples of 25,000, 50,000 and 100,000 lines. That gives about 19.4 GB for one index, before the pipeline's own data. The per-node figure is extrapolated from the samples.
- The computer has 51.5 GB. Eight parts need about 155 GB. One part needs about 58 GB in the raw step, so the leftover script would still run out of memory there.
- The 27 December change removed the copied result lists. The nodes themselves remain. `find` (`:305` to `:312`) now also walks the whole chain of fail links for every character.
- `self.short` (`:259`) is built and never used.

### 6.5 The larger cost: the tracer searches whole lookup tables

This point is not in section 2. For every traced call, `Coverage.holds` (`tools/trace/run_traced.py:325`) searches every argument. The limit of 5,000 items (`:318`) stops the search, but `todo.extend` (`:336` to `:342`) has already copied the full table by then.

Several functions called per line or per page receive a very large table:

- `line_of(stored, cap, ...)`, `phase5/ingredient_json_write_v15.py:311`: `cap` holds every captured line. It is called for each recipe line, in both the dry and the write step.
- `read_line(..., known, cache)`, `phase5/loader_v2.py:208`: `cache` grows to every distinct line read.
- `read_pages(pages, ctx, ids, seen)`, `phase5/loader_v2.py:225`: this function hands back one page at a time, and Python reports a new call each time it resumes. All four tables are searched again for every page.

Measured on a synthetic table of 3,537,746 lines, one such call took 0.31 seconds. With at least one `line_of` call per distinct line, that is about 12 days for this one function in one step. This is multiplication, not a measured run time.

`Calls.holds` (`:167`) copies tables the same way, so `--calls` alone has this cost on a large run.

The search also gives wrong results. In the test, one call with one real line recorded 1,666 other lines, found in the table. A nested call that held no line recorded the same 1,666 (`:374`). `coverage-calls.csv` would therefore name lines that never went through the function. `Coverage` does not report when a search is cut short; `Calls` does (`:237`).

### 6.6 Rows, disk and time

Yes, one row is written per call per held line, including nested calls (`tools/trace/run_traced.py:374` to `:376`), with no removal of repeats. Repeats are removed only in the merge.

- A row for `read_line` averages 125 bytes over all lines, inside the 111 to 206 range of section 3.
- One function reached once by every line writes 0.44 GB. 100 GB was free on the disk (`df -h`).
- With 1,666 wrong lines per call, `line_of` alone would write about 740 GB if it were called once per distinct line (inference from the synthetic table).
- `--calls` runs over the same 795,312 addresses. The 28 example lines occur in recipes 87,221 times in total (sum of the `recipes` column of `docs/flow-map/trace-lines.csv`), for example "Salt and pepper to taste" in 19,164. The run would write full call rows for each occurrence it loads, not for one example.
- `merge` and `merge_coverage` (`tools/line_trace.py:50` and `:92`) load each whole trace file into memory. Both kinds of row are in the same files, so each merge also loads the other's rows.

The run time was not measured. A traced run on 3,500 addresses would settle seconds per step, peak memory and trace size. It needs its own go.

### 6.7 Progress and writing as it goes

**Progress.** The terminal shows the runner's step start and end, the number of addresses, and one line when a part is finished. `pipeline/records.py:97` (`step`) sends everything else to `work/flow-map/pN/<step>.log`, including the index progress added on 27 December. With one part, the terminal is silent from the start of loading to the end of the raw step.

- In the logs: the loader prints every 500 pages, capture and the dry step every 50,000 recipes, leftover every 500,000 lines.
- Silent until they end, even in the logs: the write step and the raw step, apart from index messages.
- Silent until they end, in the terminal: the line pick, ready counts and both merges.

**Writing.** Trace rows are written at once (`tools/trace/run_traced.py:75`). These write their result only at the end:

- the loader, which commits once (`phase5/loader_v2.py:478`);
- capture, for `lines.jsonl` (`CC__capture_body_v3_15.py:2106`);
- the write step, in one transaction (`phase5/ingredient_json_write_v15.py:524`);
- the line pick, ready counts and both merges.

No step can resume. After a failure, both runners refuse to start while `p0` or `trace` exists, and all steps start again.

### 6.8 Can the finished line lists be reused?

Yes, through the leftover script only. `tools/flow_map_run.py:18` always picks again and overwrites the lists. To keep: `docs/flow-map/trace-lines.csv`, `docs/flow-map/trace-urls.txt`, and `coverage-lines.csv`, `coverage-urls.txt` and `coverage-counts.csv` in `work/flow-map/`. They stay valid while `state/phase5.db` and the master lists are unchanged.

### 6.9 Are the two jobs still met?

Only by intent.

- **Every English line checked.** The address list is built to hold every distinct line (`tools/flow_map_lines.py:150`). The result would not be reliable, because of the wrong lines in 6.5.
- **Which kind of line reached which operation.** The build plan asks for this in phase 0a, step 2. No code produces it: `coverage-lines.csv` has the `cases` column, and `tools/line_trace.py` never reads it.
- **Short example set.** The example trace is no longer short (6.6). The build plan, phase 0a step 3, runs it separately on `trace-urls.txt`, which holds 21 addresses. Neither runner does that.

### 6.10 Proposal: the smallest change (not a PO decision)

1. **Two runs instead of one.** The example run uses `--calls` on the 21 addresses, as in phase 0a step 3. The coverage run uses `--coverage` without `--calls`, in its own work folder.
2. **Exact lookup instead of the trie.** `Index` becomes a set of whole lines. Reading the list and building the set peaked at 0.95 GB, against about 19.4 GB. Calls inside a call that holds a line are still recorded, so cleaned text is still followed. What is lost: a function that gets a line only as part of a longer text, outside any call that holds the line.
3. **Large tables are not searched.** `holds`, in both `Coverage` and `Calls`, skips a dict, list or set above a fixed size before copying it, and records that it did so. This removes the wrong lines and the 0.31 seconds per call.
4. **Each fact is written once.** One row the first time a line is seen, and one row the first time a kind of line reaches a function. This also delivers the missing result in 6.9.
5. **Progress in the terminal.** `step` also passes progress lines to the terminal.

Changes 2, 3 and 4 are all needed; any one alone leaves a cause in place. The finished lists are reused, and every English line is still loaded and looked up. Whether the coverage run then finishes in acceptable time is not known: Python still calls the tracer on every function call. The 3,500-address run in 6.6 would settle it before a full run.
