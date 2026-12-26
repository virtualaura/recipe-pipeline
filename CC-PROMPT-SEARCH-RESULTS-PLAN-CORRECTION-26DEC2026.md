# Claude Code prompt: correct the search-results build plan after the Cursor review

Written 26 December 2026 for a new Claude Code chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline`. This prompt is the instruction for correcting the plan text. The side tool is not built in this chat.

The file CC edits is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md`. Point 11 of that file is the Cursor review of 26 December. Point 11 stays. PO feedback blocks are never removed.

Kind of work: plan-text correction only. No extractor, no check script, no tests, no CSV write, no thumbnail extract, no deletion, no network fetch, no pipeline command, no corpus run.

## 0. How this chat starts

1. CC reads, in this order:
   - this file;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md`, including point 11;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/CLAUDE.md`;
   - `/Users/laura/GitHub-mini2025/recipe-pipeline/docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`.
2. CC records the start state with `git status -sb` and `git log --oneline -5`. CC writes only what those commands show.
3. CC re-runs every check named in section 3 of this file before writing the matching plan sentence. A sentence in the plan or in point 11 is not evidence. If the check no longer matches the defect, CC writes the new reading and does not guess.
4. CC edits parts 1 to 10 of the build plan. CC does not edit point 11. CC does not start the build. CC does not invent a PO go.
5. After the edit: `venv/bin/python tools/date_stamp_doc.py CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md`. Then remove any date that landed on a function name.
6. A later Cursor chat re-reviews the corrected plan. That review is not this chat.

## 1. Roles

- **CC** corrects the plan text. CC does not start the build. CC does not treat a recommendation as a PO answer. CC does not remove point 11.
- **The PO** gives the two goes when the corrected plan is accepted. Until those goes exist as PO text, the build does not start.
- **Cursor** re-reviews after CC writes. Cursor does not treat CC's sentence as evidence.

## 2. Rules for this work

- Global rules: no first person, no anthropomorphism, passive or third-person form, terseness.
- Protected actions stay as `CLAUDE.md` (23DEC) lists them. Reading the saved Web Archives and the inspect CSVs needs no go.
- `recipe-global-database` is frozen. Backlog writes still run from that repository: `python3 -I tools/backlog_sync.py`. Comment IDs are the cache `id` values (`INV-0906` for #662), not the issue numbers.
- Documents are named by full path. They are written in paragraphs with sub-points, never as text in tables.
- Every claim names its check. An inference is labelled as one, with the test that would settle it.
- Every count quoted to the PO comes from a saved script that writes a CSV. If CC quotes a new count, CC reruns `venv/bin/python -I tools/search_results_inspect.py` or another saved script, and names the CSV.
- Commit only when the PO asks. This prompt does not ask for a commit.
- Every point found and not done gets a backlog item before the turn ends. Chat cites `#number`. Agents never set Next or Done.
- Chat: 150 words by default, 300 at most. No tables. One plain line before each tool call.
- The three PO decisions of 26 December stay decided: merge the three address parts; ignore the Web Archives and thumbnails; keep non-English rows in the CSV. A decided point is not asked again.
- The two goes stay open. CC does not write them as given.

## 3. Corrections CC must make

Each item names the defect, the check, and the edit. CC re-runs the check.

### 3.1 Blocking gaps from point 11.3

- **Title after merge.** Part 6 chooses a title over all links to one address, heading first. After the three merges, several addresses become one row. Check: read `work/search-results-inspect/links.csv` and group rows by source file and cleaned URL. On 26 December that grouping gave 548 groups, of which 8 held more than one title. On the chicken page the main address has heading "Pan Seared Chicken Mushroom Recipe" and the section links have other link text. CC writes the merge title rule in part 6: which title a merged row keeps, in which order. CC adds fixture tests in part 7 for a page-section merge and for a YouTube time-stamp merge.
- **Chapter labels.** Part 6 says labels of the form "From 45 seconds, …" are used last. Check: read `tools/search_results_inspect.py`. On 26 December the aria-label sort preferred a label containing ", Video, watch on " and otherwise the longest label. It did not put chapter labels last. CC writes one rule. The extractor follows that written rule. The inspect script is the pre-merge count source. The plan does not treat inspect behaviour as the rule when the two differ.
- **Query spelling.** Part 6 folds a no-break space to a space. Check: read the inspect script and `pages.csv`. On 26 December the inspect query for both curry tofu saves was `curry tofu` followed by U+00A0. CC writes that the CSV query uses the folded spelling. The inspect CSV is not the CSV the PO opens.
- **`--sample`.** Part 9 writes `search-results/validation-sample.html` with `tools/search_results_check.py --sample`. Part 7 does not name that command. CC adds the command, what it reads, and what it writes.
- **Acceptance 420.** Part 3 ties "no picture is lost" to 420. That number is the inspect count for the 11 files of 26 December (`merges.csv`, all three merges, 420 rows with a picture). CC writes that acceptance uses the inspect count of the folder being checked, after the three merges. 420 may stay as today's figure, labelled as today's figure.

The goes in point 11.3 stay open. CC leaves them open in part 4 and in the paste text.

### 3.2 Plan-text gaps from point 11.4

CC also corrects these, because they are stale or missing plan text.

- Part 1 start state: `git status -sb` and `git log --oneline -5` at the moment of the edit. On the Cursor review, `main` was ahead by 10 and HEAD was `1e487f0`. CC writes only what the commands show now.
- `work/search-results-inspect/` is not in git. CC writes that a later chat reruns the inspect script when those CSVs are absent.
- Part 4 still says "Recommended" under the three answered decisions. CC removes those recommendation sentences. The PO answers stay.
- Part 5: the inspect field "wrapped addresses not kept as links" is 1 on the broccoli save. Check: re-read `data-sb` on that file. On 26 December the value was `https://`, not a recipe address. CC writes that reading, or the new reading if the check differs.
- Part 6 names cut titles. Check: `links.csv` holds YouTube headings that glue the channel and the date onto the title. CC writes what the CSV title cell holds in that case, from a re-read of the markup, or leaves it as a named known limit.
- Part 7: say whether `search-results/validation-sample.html` is committed. Files shown to the PO hold English recipes only. The CSV stays as decided.
- Thumbnail names: part 6 allows `.jpg`, `.webp` and `.png`. `sizes.csv` has GIF only at 1 by 1. CC writes what happens if a later save holds a GIF thumbnail of 60 pixels or more.
- The second-run `find` line in part 3 uses `-o` without grouping. CC writes a `find` command whose grouping is unambiguous.
- Part 1 says `tools/search_results_inspect.py` holds the measured method. After this correction, the plan method is part 6. CC writes that inspect remains the count source, and that the extractor follows part 6.

### 3.3 What CC does not change

- The side-tool scope, Web Archive input, kept addresses, CSV columns, one CSV for the folder, no rank, no fetch, no stats.
- The three PO decisions.
- Point 11.
- `.gitignore` lines already added.
- No new `_vN` file. No extractor code.

## 4. What "corrected" means

The plan is corrected when all of the following hold.

- Every item in section 3 of this file is done in parts 1 to 10, or left with the new reading and the check that showed it.
- Point 11 is still in the file, unchanged.
- The two goes are still open.
- A later build chat can follow part 6 without choosing between the plan and the inspect script.
- No extractor, check script, test, CSV or thumbnail was written in this chat.

## 5. What this chat reports

Chat names the plan path, the checks run, any remaining open point, and that the two goes are still needed. 150 words by default, 300 at most. A later Cursor re-review is the next step, not the build.

## 6. Report of the correction (26 December 2026)

Parts 1 to 10 of `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md` are corrected. The two goes are still open. Nothing was committed.

### 6.1 Checks run

- `git status -sb` and `git log --oneline -5`: `main`, 10 commits ahead of `origin/main`, HEAD `1e487f0`.
- `venv/bin/python -I tools/search_results_inspect.py`, run again on the 11 saves: 595 rows before merging, 548 after all three merges, 420 of them with a picture (`work/search-results-inspect/merges.csv`).
- `links.csv` grouped by source file and cleaned URL: 548 groups, 8 with more than one title. This matches section 3.1.
- Read of the inspect script and `pages.csv`: no chapter-label rule, and the no-break space is kept in both "curry tofu" queries. Both match section 3.1.
- `data-sb` on the broccoli save: the one wrapped address is `https://`, with nothing after it.
- Markup of the headings on the 11 saves: title, site, channel and date are separate pieces of text in the glued headings.
- `sizes.csv`: GIF only at 1 by 1.
- The new `find` command, on a scratch folder with one file of each kind: it lists the CSV and the thumbnail only.
- Checksum of point 11 before and after the edit: the same.

The title rule was tried on the 11 saves with a throwaway script, which is not saved. The build chat's fixture tests are the lasting check.

### 6.2 Blocking gaps (section 3.1)

- **Title after merge:** part 6 now chooses one title per merged row, over all its links, in five written steps with the heading first. All 8 rows with several titles have a heading. Part 7 has a test for a section merge and one for a time-stamp merge.
- **Chapter labels:** they are step 5, used only when nothing else gives a title. No row of today's saves needs it.
- **Query spelling:** the CSV holds "curry tofu" without the no-break space. The plan says the inspect CSV differs.
- **`--sample`:** part 7 names the command, what it reads and what it writes.
- **Acceptance 420:** the check uses the inspect count of the folder being checked, after comparing file names and sizes. 420 is labelled as today's figure.

### 6.3 Plan-text gaps (section 3.2)

- **Start state:** rewritten from the commands above.
- **Inspect CSVs:** part 1 says they are not in git, and that the script is run again when they are absent.
- **"Recommended":** removed from the three answered decisions.
- **Wrapped address:** part 5 names the 1 and its value.
- **Glued headings:** the CSV holds the title only, taken from the first piece of the heading.
- **Validation sample file:** not committed, because it shows thumbnails that are not in git.
- **GIF:** a GIF of 60 pixels or more is written as `.gif`.
- **`find`:** the two conditions are grouped.
- **Method source:** the extractor follows part 6; the inspect script supplies counts only.

### 6.4 Changes beyond section 3

These followed from the corrections and are for the Cursor re-review.

- **Build step 3:** the inspect script stays unchanged and is not imported. The earlier text moved its code into the extractor. The picture count would then have come from the extractor's own code, and the two would no longer differ as section 3.1 requires.
- **Leaving out non-English sample rows:** the build chat lists their URLs in `work/search-results-sample-leave-out.txt`, which `--sample` reads. The earlier text named no way to replace a row.
- **Sample size:** "up to 40 rows" instead of 40, as the number of card pictures in English after the merges was not counted.
- **Address merges:** part 6 says which part of the address is removed and that the rest stays as it is.

### 6.5 Still open

- The PO go to write the extractor, the check script and the tests.
- The PO go to run the extractor on `search-results/`.
- The Cursor re-review of the corrected plan, which comes before the build.
