# Claude Code prompt: build the search-results side tool

Written 26 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. This prompt starts the build. Cursor does not write the tool in this chat.

The plan is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md`. Point 12 of that file is the Cursor re-review: the plan text may be used to build. Point 11 is the earlier review and stays in the file.

Backlog item: #662. Comment ID for `tools/backlog_sync.py`: `INV-0906`.

## PO goes, 26 December 2026

The PO wrote, in the Cursor chat of 26 December: "yes, ok to write the tool, and to run it on the saved Google pages."

- Go to write the tool: yes. That covers the extractor, the check script and the tests.
- Go to run it on the saved Google pages: yes. The run writes the CSV and the thumbnails into `/Users/laura/GitHub-mini2025/recipe-pipeline/search-results/`. It does not change the saved pages. It is not a network fetch and not a pipeline run.

## 0. How this chat starts

1. CC reads, in this order:
   - this file;
   - the build plan, including points 11 and 12;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`.
2. CC records the start state with `git status -sb`, `git log --oneline -5` and `ls -la search-results`.
3. CC follows part 8 of the plan, in order.
4. CC writes the two goes into part 4 of the plan, quoting the PO sentence above. Points 11 and 12 stay. PO feedback blocks are never removed.

## 1. Rules

- Global rules: no first person, no anthropomorphism, passive or third-person form, terseness.
- No network. No pipeline command. No deletion. Unused thumbnails are listed, not deleted.
- The inspect script `tools/search_results_inspect.py` stays unchanged and is not imported by the extractor or the check script.
- The extractor follows part 6 of the plan. Where the inspect script differs, part 6 holds.
- Every count given to the PO comes from the CSV the run writes, or from a saved script that writes a CSV.
- Files shown to the PO hold English recipes only. The CSV keeps every row, including non-English rows.
- Commit only when the PO asks. This prompt does not ask for a commit.
- Every point found and not done gets a backlog item before the turn ends. Chat cites `#number`. Agents never set Next or Done.
- Chat: 150 words by default, 300 at most. Plain words. One plain line before each tool call.
- `recipe-global-database` is frozen, except backlog writes from that repository.

## 2. What CC builds

As named in part 7 of the plan:

- `tools/search_results.py`
- `tools/search_results_check.py`, including `--sample`
- `tests/test_search_results.py`

Then the run on `search-results/`, the check, the second-run compare, and the validation sample.

## 3. What this chat reports

Chat names the files written, the check results, the CSV counts split into rows with and without a thumbnail, and the two files the PO should open: `search-results/search-results.csv` and `search-results/validation-sample.html`. If a check fails, CC fixes the rule, adds a test, and runs again. Rows are never edited by hand.

## 4. Cursor review of the build (26 December 2026)

This review was asked for after CC reported the build. Every statement below names the check that produced it. A CC sentence is not evidence. The saved pages were not rewritten. Nothing was committed.

### 4.1 Verdict

The tool is built and was run. Five of the six acceptance checks pass. The sixth fails because the CSV has 423 rows with a thumbnail and the inspect count is 420.

**Best practice for the open point: keep the 3 extra pictures.** The check should fail when a picture the inspect found is missing. It should not fail when the tool found more real pictures than the inspect counted. Removing a real thumbnail to match an older count would throw away a picture Google showed.

The PO still needs to open the CSV and the validation sample. That look is separate from this count question.

### 4.2 Checks re-run on 26 December

- `venv/bin/python -I tools/search_results_check.py`: five checks ok; `FAIL no picture is lost: 423 rows with a thumbnail, inspect count 420`. Exit 1.
- Read of `search-results/search-results.csv`: 548 rows, 423 with a thumbnail, 125 without, 0 empty titles. Curry query is `curry tofu`.
- `work/search-results-inspect/merges.csv`: 548 rows after all three merges, 420 with a picture.
- Compare of the CSV with `links.csv`, grouped by source file and cleaned URL: 3 CSV rows have a thumbnail where inspect marked every unmerged address `none`. No inspect picture is missing from the CSV.
  - broccoli, `https://www.youtube.com/watch?v=418keXdanOg`, title "Beef and Broccoli Stir Fry – This Easy Dinner Recipe Is So ...", file `thumbnails/7ad2119830bbf92c.jpg`. The picture shows beef and broccoli.
  - first curry tofu save, `https://www.youtube.com/watch?v=cdTEGuOPCU0`, title "Easy Coconut Lime Tofu Curry Recipe", file `thumbnails/12ce855fe48f8f5c.jpg`. The picture shows coconut lime tofu curry.
  - second curry tofu save, same address, same title, same picture file.
- Read of the broccoli save: the main YouTube link for `418keXdanOg` holds an `img`. Inspect still recorded picture `none` for that address (`links.csv`). The extractor kept the picture. Why inspect missed it was not fully traced.
- `venv/bin/python -m pytest -q tests/test_search_results.py`: 47 passed.
- `sh tools/run_tests.sh` in this review: shared tests 655 passed, 1 failed. The failure is `tests/test_fetch.py::test_live_t2_render_and_screenshot`, Playwright browser missing in this environment. That failure is not from the search-results tool. CC's claim that the full suite passed was not reproduced here.
- `ls`: `tools/search_results.py`, `tools/search_results_check.py` and `tests/test_search_results.py` exist. Neither tool imports the other. The inspect script is not imported.
- Read of `search-results/validation-sample.html`: 40 rows. Sample rows 25, 34 and 37 are Instagram addresses whose titles are caption text. That matches CC's known limit.
- `git status -sb`: the new tool files, the plan, the prompts and `search-results/` are untracked or modified as found. Nothing from this review was committed.
- `BACKLOG.csv`: #662 is in Need PO Feedback.

### 4.3 What should change if the PO says yes

- Keep the 423 thumbnails.
- Change `tools/search_results_check.py` so "no picture is lost" fails only when the CSV has fewer rows with a thumbnail than the inspect count, or when a named thumbnail is missing or not a real picture. Extra real pictures pass.
- Add a test for that rule.
- Rerun the check. It should then exit 0 on today's folder.

If the PO says no, the 3 pictures would be dropped so the count equals 420. That is the worse choice: the pictures are on disk and match the titles.

### 4.4 Other findings

- Instagram titles that are captions are a known limit. They do not fail the acceptance checks. A later title rule could shorten them. That is not this open point.
- The validation sample is for the PO to judge whether each picture belongs to its title.
- Point 11 and point 12 of the plan stay as written.

### 4.5 Open PO questions

- May the thumbnail check fail only when there are fewer pictures than the inspect count? Best practice: yes.
- After opening the CSV and the sample: are the rows, titles and pictures right?

