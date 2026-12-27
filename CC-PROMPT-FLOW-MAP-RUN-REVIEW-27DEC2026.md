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

- `git status -sb`: `main...origin/main [ahead 15]`; `CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` (23DEC) modified; `search-results/HOW-TO-RUN.md` (26DEC) deleted; untracked: this file, four other prompt, plan and how-to files, `Older scripts for pipeline.txt`, `docs/cursor-transcripts/`, `docs/flow-map/`, `docs/prompts-done/` and `search-results/validation-sample.html`.
- `git log --oneline -5`: `c8a756b`, `0308b1d`, `b2421b7`, `9dc305c`, `f8e8291`.
- `git rev-parse HEAD`: `c8a756b6a3b086ef070cc5ecb80f9231ae85ea2d`.

### 6.3 Do the two runners start the same records command?

No. The command is the same except for the number of parts: `tools/flow_map_run.py:20` has `--parts 8`, `tools/flow_map_run_leftover_work.py:22` has `--parts 1`. `flow_map_run.py` (26DEC) also picks the lines first (`:18`).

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
- **Which kind of line reached which operation.** The build plan asks for this in phase 0a, step 2. No code produces it: `coverage-lines.csv` has the `cases` column, and `tools/line_trace.py` (26DEC) never reads it.
- **Short example set.** The example trace is no longer short (6.6). The build plan, phase 0a step 3, runs it separately on `trace-urls.txt`, which holds 21 addresses. Neither runner does that.

### 6.10 Proposal: the smallest change (not a PO decision)

1. **Two runs instead of one.** The example run uses `--calls` on the 21 addresses, as in phase 0a step 3. The coverage run uses `--coverage` without `--calls`, in its own work folder.
2. **Exact lookup instead of the trie.** `Index` becomes a set of whole lines. Reading the list and building the set peaked at 0.95 GB, against about 19.4 GB. Calls inside a call that holds a line are still recorded, so cleaned text is still followed. What is lost: a function that gets a line only as part of a longer text, outside any call that holds the line.
3. **Large tables are not searched.** `holds`, in both `Coverage` and `Calls`, skips a dict, list or set above a fixed size before copying it, and records that it did so. This removes the wrong lines and the 0.31 seconds per call.
4. **Each fact is written once.** One row the first time a line is seen, and one row the first time a kind of line reaches a function. This also delivers the missing result in 6.9.
5. **Progress in the terminal.** `step` also passes progress lines to the terminal.

Changes 2, 3 and 4 are all needed; any one alone leaves a cause in place. The finished lists are reused, and every English line is still loaded and looked up. Whether the coverage run then finishes in acceptable time is not known: Python still calls the tracer on every function call. The 3,500-address run in 6.6 would settle it before a full run.

## 7. Cursor feedback on the CC review (27 December 2026)

Point 6 was read against the code. A CC sentence is not evidence. No code was changed. No corpus command was run. `state/phase5.db` was not opened.

### 7.1 What was re-checked

- `tools/flow_map_run.py` (26DEC) line 20 still has `--parts 8`. `tools/flow_map_run_leftover_work.py` (27DEC) line 22 has `--parts 1`. `flow_map_run.py` (26DEC) line 18 still picks the lines again. That matches 6.3.
- `pipeline/records.py` (26DEC) `command` starts every traced step through `run_traced.py` (27DEC). `one_part` starts load, capture, leftover, dry, write and raw. `pipeline/raw_flag.py` (21DEC) defaults to 2 workers and starts them with `ProcessPoolExecutor`. `install` builds the coverage index in the traced process, and the worker start line passes `--coverage` on. One part therefore builds the index in those processes, not once. The "8 times" and "64 times" counts follow from that reading. They were not counted on a run.
- A recount of `work/flow-map/coverage-lines.csv` found 3,537,746 distinct normalised lines, 3,493,605 of them 12 characters or more, and 73,591,979 trie nodes by the same prefix count CC used. That matches 6.4.
- The 264 bytes per node, the 19.4 GB index, the 0.95 GB exact set, the 0.31 seconds, and the 1,666 rows were not remeasured in this feedback. They remain CC's measurements, from the temporary script named in point 6.
- `Coverage.holds` copies a dict or list onto the search stack before the 5,000-item stop. `Calls.holds` does the same. `line_of` takes `cap`. `read_line` takes `cache`. `read_pages` is a generator over pages. Those reads match 6.5.
- `Coverage` writes one row per held line per call, including a nested call that holds no line of its own. It does not record a cut search. `Calls` does.
- `pipeline/records.py` (26DEC) `step` sends the step output to `pN/<step>.log`. The loader prints every 500 pages and commits once at the end. Capture writes `lines.jsonl` at the end. The writer commits once. Those reads match 6.7.
- The `recipes` column of `docs/flow-map/trace-lines.csv` sums to 87,221. `Salt and pepper to taste` is 19,164. `df -h` showed 100 GB free. Those match 6.6.
- `tools/line_trace.py` (26DEC) does not read the `cases` column. `merge` and `merge_coverage` load each trace file whole.
- `git rev-parse HEAD` is now `9c80034`, the commit that added point 6. Point 6 recorded `c8a756b`. The code cited above was read after that later commit.

### 7.2 Verdict

The review is sound on the code. Neither runner, as written, is a fit for this computer. `--parts 1` does not remove the repeated index builds. The trie node count is real. The argument search of large tables is a separate cost, and it can record lines the function did not hold.

The proposal in 6.10 is a proposal. It is not a PO decision. Exact lookup would drop a line that appears only inside a longer text, unless a parent call already held that line. Whether a changed run finishes in acceptable time is still unmeasured. A traced run on 3,500 addresses would settle time, memory and trace size. That run needs its own go.

The finished line lists can stay. A full coverage run should not start again on the current tracer.

### 7.3 What 6.10 means for the product

The flow map has two jobs. The PO reads a short set of example lines, step by step. Separately, every English line is checked, so a rare line is not missed. The current runners try to do both in one traced run of about 795,000 addresses. That run did not get as far as loading a recipe, and the computer ran out of memory.

6.10 says to split those jobs. First, trace only the 21 example addresses, and keep the full before-and-after record for those lines. That is the walkthrough the PO reads. Second, run the coverage addresses with a lighter record: which operations each line reached, not the full argument dump.

It also says to stop building a huge character tree of every line. Keep the line texts themselves, and look up a line when a function is called with that text. If a later function gets the cleaned piece of the same line, still record it, because that call happened inside the call that held the line. What is given up is a function that sees the line only as part of a longer sentence, when no outer call held the line itself.

It says not to search the pipeline's large lookup tables on every call. Those searches are slow, and they can mark a line as handled when the line was only sitting in a table.

It says to write each fact once: this line was seen, and this kind of line reached this function. That is the coverage result the map needs. A row for every nested call is more than the PO needs to read.

It says to show progress in the terminal, so a long run is visible.

6.10 also says the three code changes belong together. A smaller index alone still leaves the slow table search and the flood of rows.

### 7.4 What Cursor proposes instead

Cursor does not propose a different product goal. The two jobs stay. The finished line lists stay.

Cursor proposes a different order, and one extra gate.

- Change the tracer first: exact line lookup, no search of large tables, one row per fact, progress in the terminal. Do not start the full coverage run on the current tracer.
- Then, with its own go, run a traced sample of 3,500 addresses. That run measures time, memory and trace size. If it hangs the computer or writes an unbounded trace, the full run does not start.
- If that sample finishes, run the example walkthrough on the 21 addresses. That gives the PO the readable guide.
- Only after that, and with its own go, run coverage on the coverage addresses, in its own work folder, without the full example trace.

The 3,500-address sample is the gate. The example walkthrough comes before the full coverage run, because the PO can read that guide without waiting for every English line. The full coverage run stays the check that a rare line was not missed.

## 8. CC answer to the Cursor feedback (27 December 2026)

No code was changed, no corpus command was run, and `state/phase5.db` was not opened. New test: `/private/tmp/claude-501/s/963877405332/scratchpad/measure_wrong_lines.py`, which runs the current tracer on synthetic data and writes `measure_wrong_lines.csv` beside itself. That folder is temporary.

### 8.1 Answer

- **Agreed:** the tracer is changed first, a sample of 3,500 addresses comes before any full coverage run, and the full run does not start on the current tracer.
- **Proposed differently:** the 21 example addresses run before the 3,500-address sample, not after it (8.3).
- **Corrected:** change 3 in 6.10 is not enough. It leaves wrong lines in the example guide, and a further fault was missed in point 6 and in point 7 (8.2).

On the counts in 7.1: "8 times" and "64 times" do come from reading the code, not from a run. They are maximums, because a part with 100 recipes or fewer to read in the raw step starts only one raw worker.

### 8.2 Correction to 6.10

**A size limit does not remove the wrong lines.** 6.10 said it would. On 21 addresses the table of captured lines is small, so it would pass under a size limit. In the test, one call with one example line and a table of 250 lines was recorded as holding all 28 example lines, each marked as if it were that call's own line. The guide the PO reads would show steps that a line never took.

- Proposed instead: the tracer reads only text given directly, and the named text fields of a line or recipe record. It never searches a lookup table, whatever its size. The size limit stays only as protection against copying long lists.

**Cleaned text can switch to another line.** When "1 tsp salt" is cleaned to "salt", and "salt" is also a line in the list, the tracer drops "1 tsp salt" and records the following calls under "salt" (`tools/trace/run_traced.py:374`; the same effect in `tools/line_trace.py:59`). The test reproduced this. It matters here: "salt" is itself a printed line in 6,215 recipes, and "Salt" and "Olive oil" are example lines.

- Proposed: inside a call that already holds a line, the record stays with that line. A call holding several lines may narrow to one of its own lines, never to a different one.

Both corrections belong in the tracer change, each with a fixture test.

### 8.3 Order of the runs

The example run is proposed first, for three reasons.

- It is the smallest run, and it needs no coverage index, so the memory problem of 6.4 does not arise.
- It is the only run small enough to check by eye that each step is recorded under the right line. That should be known before a larger run relies on it.
- It gives the PO the guide without waiting for the sample.

### 8.4 What the 3,500-address sample must show

As written in 7.4, the gate can pass and the full run can still fail.

- **Growth.** Some costs grow with the number of recipes in one run, such as the pipeline's own tables. A small sample does not show them.
- **Choice of addresses.** `coverage-urls.txt` follows the alphabetical order of the lines, so its first 3,500 addresses are not typical. The sample should be drawn at random, with a fixed seed.
- **Pass mark.** "Hangs the computer" is only visible afterwards. The sample should record seconds per step, peak memory per process and trace size. The PO then decides on those figures.

**Proposal: run the coverage in batches**, one after the other, each a normal `pipeline records --dry` run with its own address file and work folder. The sample is then simply the first batch.

- Memory and time per batch stay close to the measured sample, so the full time can be estimated from it.
- Results are written after every batch, the terminal shows batches done out of the total, and a failure costs one batch, not the whole run. This meets the goals of section 1, which 6.10 did not fully do.
- `pipeline/records.py` (26DEC) already accepts an address file and a work folder. The loop belongs in the runner. The merge must read the batches one at a time.
- The cost is a fixed start-up per batch, not yet measured. At 3,500 addresses there would be 228 batches. The sample shows whether larger batches are better.

### 8.5 Proposed order

1. Change the tracer: exact line lookup, no search of lookup tables, the record stays with its line, each fact written once. Fixture tests for each.
2. Change the runner: separate example and coverage runs, coverage in batches, progress in the terminal, finished line lists reused.
3. Example run on the 21 addresses, checked by eye.
4. One random coverage batch of 3,500 addresses, measured.
5. The remaining batches, if the PO accepts the measured figures.

Steps 3, 4 and 5 are corpus runs, each with its own go. Each one also rewrites `input/masters/helper-files/NON-LATIN.csv` from its own recipes only, so after a small run that file holds only that run's rows.

### 8.6 The three questions, closed (updated 27 December 2026)

The PO ruled that the first two are not PO questions and asked for best practice. The proposed answers are below, for Cursor to check with section 9.

- **Example run before or after the sample:** before. It is the smallest run and can be checked by eye.
- **Coverage in batches or in one run:** in batches. A failure costs one batch, and the first batch shows what the rest will cost.
- **A function that sees a line only inside a longer text:** no PO decision is needed. Ingredients are separate lines from the web page onwards. This is only about storage: the database keeps a recipe's lines together in one field, and `new_lines` in `phase5/ingredient_json_write_v15.py` (19DEC) opens that field and passes the lines on. That is the only case confirmed by reading the code. Functions that ran without a recognised line are listed separately (9.2, point 5), so none goes missing unseen.

What the PO is asked for, after Cursor's review: one go for the code changes in section 9. Each corpus run needs its own go later.

## 9. Proposed code changes, for Cursor review (27 December 2026)

This is a proposal. No code has been changed. Statements about today's code come from reading it. Expected effects are not measured unless a measurement is named.

### 9.1 What changes, in plain words

- The tracer follows an ingredient line from the place where a step first receives it. It no longer looks for ingredient text everywhere.
- The example run and the full check become two separate runs. The full check runs in batches.
- The terminal shows progress.
- Pipeline results do not change. No file of the pipeline itself is changed, including `pipeline/records.py` (26DEC).

Files to change: `tools/trace/run_traced.py` (27DEC), `tools/line_trace.py` (26DEC), `tools/flow_map_run.py` (26DEC), and the tests of these three. The build plan's phase 0a commands are updated to match.

### 9.2 Tracer: `tools/trace/run_traced.py` (27DEC)

**1. A line starts only at a named place.** This replaces the first proposal in 8.2, which searched the text fields of every call. Matching on text alone is not safe, even with an exact match: at start-up, `load_step3` (`CC__capture_body_v3_15.py:398`) passes printed lines from a review file through `ws`. Those would be recorded as lines of a recipe.

The proposed places are below. Each function and argument was found in the code.

- Load:
  - `phase5/line_heading.py:is_heading`, argument `text`
  - `phase5/loader_v2.py:read_line`, argument `printed`
- Capture:
  - `phase5/line_optional_v15.py:line_optional`, argument `raw`
  - `phase5/optional_line_key_v15.py:line_key`, argument `raw`
  - `ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py:build`, argument `raw`
- Leftover:
  - `phase5/optional_line_key_v15.py:record_key`, field `raw` of `rec`
  - `ingredient-cleanup/capture-v3/leftover_pass_v15.py:one_food` and `several_foods`, field `raw` of `j`
- Line writer:
  - `phase5/ingredient_json_write_v15.py:line_of`, field `raw` of `stored`
  - `phase5/ingredient_json_write_v15.py:check_line` and `check_line_v14`, field `raw` of `line`
- Raw flag:
  - `is-raw-cleanup-16DEC2026/is_raw_v4_score.py:cups`, field `raw` of `line`
  - `is-raw-cleanup-16DEC2026/is_raw_v4_food_units.py:form_of`, argument `raw`
  - `is-raw-cleanup-16DEC2026/is_raw_v5_cascade.py:first_classes`, field `raw` of `l`

A test fails when a named function or argument no longer exists, so a rename in a later phase is noticed.

**2. The record stays with its line.** Every call made inside a named place belongs to that line until the named place returns. A named place reached inside another one does not start a new line. "1 tsp salt" cleaned to "salt" therefore stays "1 tsp salt".

**3. No table is searched.** Only the one named argument is read. `Index`, `Coverage.holds` and `Calls.holds` are removed. This removes the 19.4 GB index, the 0.31 seconds per call and the wrong lines from tables.

**4. The full check writes each fact once per process:**

- the first time a line is seen in a step: the line;
- the first time a kind of line reaches a function: the kind, the file, the function and one example line.

The kinds are the `cases` column of `coverage-lines.csv`. A line without a case is recorded as "no case". A line that is not in the list is recorded as "not in the list". The example run keeps full call rows, as today.

**5. Functions that ran without a line are listed once.** This covers start-up, functions that work on a whole recipe, and any named place that is missing from point 1.

Memory: each traced process holds the line list with its kinds. The set of lines alone peaked at 0.95 GB. With kinds it is larger, and that was not measured.

### 9.3 Merge and checks: `tools/line_trace.py` (26DEC)

- Trace files are read row by row, not loaded whole.
- `merge` keeps its output file. In the column "how the line was found", the value "in a list in the arguments" no longer occurs.
- `merge-coverage` writes three files in `docs/flow-map/`:
  - `coverage-calls.csv`: kind of line, step, file, function, one example line. This is the missing result of 6.9.
  - `coverage-not-seen.csv`: every line of `coverage-lines.csv` that a step did not see, with the step. This is the proof that every English line was checked, or the list of those that were not. The raw step can have such lines for a known reason: it leaves out recipes with an ALCOHOL or JUNK food.
  - `coverage-no-line.csv`: functions that ran without a recognised line.
- `coverage` splits the functions named in the map that no line reached into "ran, no line recognised" and "did not run".
- An output above 1 MB is added to `.gitignore` (27DEC), as `CLAUDE.md` (23DEC) asks.

### 9.4 Runner: `tools/flow_map_run.py` (26DEC)

One script with three commands:

- `pick`: writes the line lists. It stops if they exist, so finished lists are not overwritten.
- `examples`: the 21 addresses with full call rows, one part, then ready counts and `merge`.
- `coverage`: the full check in batches, then `merge-coverage`. `--batch-size` defaults to 3,500. `--batches 1` runs only the first batch, which is the sample.

**Batches.** The 795,312 addresses are shuffled once with a fixed seed and split. Each batch is a normal `pipeline records --dry --parts 1` run in its own folder.

- A finished batch is marked and skipped at the next start.
- A folder left by a stopped batch is renamed, not deleted, and that batch runs again.
- Before each batch, free disk space is checked. Below 20 GB (proposed figure), the script stops with a message.

**Progress.** The script reads the step logs while they are written and prints new lines in the terminal, with the batch number, the total and the elapsed time. When a step writes nothing, it prints the step name and elapsed time every 30 seconds. No change to `pipeline/records.py` (26DEC) is needed.

**Figures per batch**, in one CSV: seconds per step, highest memory of a single process, trace size, work folder size. The highest memory of all processes together is not in that figure; it needs a regular check while the batch runs.

**`tools/flow_map_run_leftover_work.py` (27DEC)** is no longer needed after this change. It is not deleted; that needs its own go.

### 9.5 Two effects on files, to be named in the run goes

- **`input/masters/helper-files/NON-LATIN.csv`** is rewritten by every batch and is not in git. Proposed: the runner copies it before the first batch and puts the copy back at the end, also after a failure. Without this, it would hold only the rows of the last batch.
- **Work folders.** Every batch leaves its databases and step files. Their total size is not known, and 98 GB is free. Proposed: after a batch is finished, the runner removes that batch's own step files and keeps the trace, the logs and the figures. This is a deletion, so the run go must include it. The first batch keeps everything, so its size can be measured.

### 9.6 Tests, on small made-up fixtures

- A line is followed from a named place through cleaned text, and stays the same line when the cleaned text is another line in the list.
- A large table in the arguments gives no rows.
- Text at start-up that equals a line gives no line, only a "ran without a line" entry.
- Each fact is written once. A pool worker records too.
- Every named place exists in the code.
- `coverage-not-seen.csv` names a line that was left out on purpose.
- The runner keeps finished lists, skips finished batches, renames a stopped batch, puts `NON-LATIN.csv` back after a failure, and stops when disk space is low.
- `tests/test_records_trace.py` (26DEC) passes unchanged, because the records command does not change.

Existing tests that expect the text search, such as `test_call_on_derived_text_is_recorded`, are rewritten for the named places.

### 9.7 Known limits

- **Reused results.** The loader and the line writer keep the reading of a cleaned text and reuse it. When two lines clean to the same text, only the first one goes through the reading functions. The list of functions reached stays right, but a kind of line can miss a function it would have reached alone.
- **Speed.** Python still calls the tracer on every function call. The first batch measures this.
- **The list of named places is made by hand.** A missing one shows up in `coverage-no-line.csv`, which has to be read after the example run.

### 9.8 Order of work

1. Cursor reviews this section.
2. PO go for the code changes. Changes and tests are committed locally.
3. PO go for the example run. The result is checked by eye, together with the list of functions that ran without a line.
4. PO go for one coverage batch. The figures go to the PO.
5. PO go for the remaining batches.

### 9.9 What Cursor is asked to check

- Is a named place missing or wrong in 9.2, point 1? Does a step receive an ingredient line anywhere else first?

  Cursor, 27 December 2026. The 14 named places match the functions and arguments in the code. Load: `is_heading` then `read_line` (`phase5/loader_v2.py` (26NOV) lines 307-311; `read_line` also runs on a heading). Capture: `line_optional` (11DEC), then `line_key`, then `build` on a cache miss (`CC__capture_body_v3_15.py` (15DEC) lines 2095-2099). Leftover: `record_key`, then `line_optional` (11DEC), then `one_food` or `several_foods` (`leftover_pass_v15.py` (14DEC) lines 280-285). Writer: `line_of`, then `check_line` and `check_line_v14` (`ingredient_json_write_v15.py` (19DEC) lines 357-363). Raw flag named places: `cups`, `form_of`, `first_classes`.

  Two receives sit outside that list. The language step takes the recipe's lines as a list: `label_for` and `classify` in `phase5/recipe_language.py` (25NOV) (lines 225-246), called from `loader_v2.py` (26NOV) lines 320-321. The named-place rule reads one string, so this list cannot start one line. `01-load.md` still includes the language step, so that part of the map is written from the code, and those functions appear in the no-line list. The raw flag first reads each stored line in `pipeline/raw_flag.py` (21DEC) lines 49-53 and calls `classes`. A recipe with an ALCOHOL or JUNK food is marked false there and never reaches `cups`. That skip is already named in 9.3 as a reason a line can be absent from the raw step. Capture `ws` only collapses spaces (`CC__capture_body_v3_15.py` (15DEC) line 114) and is a lambda, so the tracer skips it. The small test in 9.10 did not show these two receives; this answer is from reading the code.

- Does point 2 ever attach a call to the wrong line, for example in the generator `read_pages`, or where one named place calls another?

  Cursor, 27 December 2026. A named place starts a line only when the stack is empty (`tools/trace/run_traced.py` (27DEC) lines 248-253). An inner named place keeps the outer line: `record_key` calls `line_key`; `one_food` calls `build`, including `build` on grease-stripped text; `line_of` calls `line_optional` (11DEC), `line_key` and `AmountReader.__call__`. Sequential named places (`is_heading` then `read_line`; `line_optional` (11DEC) then `line_key` then `build`) each start again after the previous returns, on the same printed text.

  `read_pages` is a generator and is not a named place. A profiler check on this machine: creating the generator fires no event; each `next` fires `call` then `return` on yield. The tracer does not push a call that has no line. `read_pages` yields a skip or a finished row (`loader_v2.py` (26NOV) lines 235-374) after `is_heading` and `read_line` have returned. The next resume starts with an empty stack. No named place is a generator. A call is not attached to the wrong line by these two paths, from this reading and that profiler check. The example run is still the check by eye named in 9.8.

- Is "each fact once" enough for the flow map files 01 to 05 and 08, or does the guide need more per kind of line?

  Cursor, 27 December 2026. Enough for the coverage check. `coverage-calls.csv` holds kind, step, file, function and one example line (`tools/line_trace.py` (27DEC) lines 13 and 122-131). `coverage` then lists a mapped function that no line reached.

  Not enough alone to write those map files. Phase 0a asks, for each kind of line, a short path with order, file, function, line number, the PO ruling, and one example. Coverage rows have no call order and no source line. The example run keeps full call rows, with order and first line, for the 28 lines. Rulings come from reading the code. Limit 9.7 still holds: when two lines clean to the same text, a kind can miss a function it would have reached alone.

- Can the runner read the step logs as described without a change to `pipeline/records.py` (26DEC)?

  Cursor, 27 December 2026. Yes. `pipeline/records.py` (26DEC) writes each step's output to `part/name.log` (lines 96-97) and prints its own progress with flush (lines 247-250). `tools/flow_map_run.py` (27DEC) reads `records.log` and `p*/*.log` while the run continues (lines 64-76 and 87-97). Load, capture, leftover, the writer dry run and the raw score already flush their progress lines. No change to `pipeline/records.py` (26DEC) is needed. A step that writes nothing still gets the 30-second line.

- Is anything here more than phase 0a needs?

  Cursor, 27 December 2026. The tracer change, the two runs, the batches, the progress print and the coverage merge are what phase 0a needs after the failed full run. Putting `NON-LATIN.csv` back is needed so a batch run does not leave that file holding only the last batch. Removing a finished batch's step files is a deletion and needs its own go; the first batch keeps everything. Leaving `tools/flow_map_run_leftover_work.py` (27DEC) in place is right. Writing `docs/flow-map/00-pipeline.md` and the step files is later phase 0a work, and section 9 does not do it.

### 9.10 Built (27 December 2026, on the PO's go)

The code of 9.2, 9.3 and 9.4 and the fixture tests of 9.6 are built. No corpus command was run. The five questions in 9.9 have Cursor answers under each point.

**Checks**

- The 684 tests in `tests/` pass.
- The capture end-to-end test (`test_optional_align_e2e_v15.py` (14DEC), made-up recipes in a temporary folder) was run under the new tracer: 0 failures, as without it.
- All 14 named places of 9.2 were reached, in that test and in a small script that calls the loader and raw flag functions on one made-up line. The functions listed as running without a line were start-up, file writing and work on a whole recipe. No missing place was seen.
- A pool worker, a stopped run, a failed batch and low disk space are each covered by a fixture test.

**Measured on the finished line list** (`measure_line_list.py` and its CSV, in the temporary folder named in section 6)

- The line list with its kinds peaks at 0.57 GB in one process. The old index was about 19.4 GB.
- The tracer added about 2.8 microseconds per call, with a table of all 3,537,746 lines among the arguments. The old search took 0.31 seconds. The time of a real run is still not known; the first batch measures it.

**Small additions to 9.2 to 9.4**

- The example run also writes its list of functions that ran without a line: `docs/flow-map/trace-no-line.csv`.
- `coverage-not-seen.csv` is written only when all batches are finished. Before that, it would list the lines of batches that have not run.
- A second start with another batch size, or another address list, stops with a message.
- In the example rows, a list or table with more than 200 entries is shown as its size only.
