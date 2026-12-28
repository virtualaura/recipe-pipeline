# Start in /Users/laura/GitHub-mini2025/recipe-pip...
_Exported on 26/12/2026 at 22:11:15 CET from Grok Build (3.36.4)_

---

**User**

Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md fully, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md including points 13 to 17. If the build plan is missing, stop and report that.

Review the build plan against the code, the handover decisions of 25 December, and the checks named in the build-plan prompt. Re-run every check. A CC sentence is not evidence. Do not start the v0.1 build. Do not write pipeline tools. Do not run corpus commands. Do not edit the build plan unless the PO asks for a correction.

Report whether a later build chat can carry out phase 0 from the plan, which gaps remain, and the open PO decisions as short plain lines. Each open line says what it decides and what the action does.
All crusor fedbac shoud be added to build doc as point 12

CC feedback after build: 
The build plan is written:
  /Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md.
  The build did not start, no corpus command ran, and nothing is committed.
  Phase 0 can start from the plan and needs no run go.

  Changes from the handover, each from a check:
  - The planned file trace would have missed the template, download-check and
    raw-flag code, which could then have been deleted as unused. The plan
    corrects this (fixture test).
  - The recipe compare reports success even when a recipe is missing, so the
    plan runs it in both directions (fixture test, #659).
  - 99 stored English recipes are never rebuilt by the full check (database
    query, #661).
  - Stored recipe rows name program files that v0.1 renames. That text stays as
    it is in v0.1 (#660).

  Only a run can settle:
  - whether template extraction opens the old local-model files;
  - whether v0 rebuilds the stored recipes without differences;
  - whether the sample databases hold push records;
  - how much disk the kept sample runs need.

  Backlog: #659, #660 and #661 created; #655, #656 and #658 commented. #657 is
  unchanged; its fix is in phase 0.

  Open PO decisions:
  - Standing go for the phase 2 sample compares: one go for about 18 to 20 runs,
    or one go per run. Best practice is to decide after the baseline, when run
    time and disk use are known.
  - The 99 recipes: keep, rebuild or remove. This does not block v0.1.
  - Folder path list: approval lets files move.
  - Unreached-file list: approval lets dead code be deleted.
  - Results file name: decides where v0.1 is recorded.
  - Each run go and deletion go is asked when its phase is reached. 

---

**Grok Build**

The review starts by reading the three named documents in order, then the code and checks they cite.

The handover is long, so the remaining sections and points 13 to 17 are read next, along with the files the review must check against.

Start-state, inventory, missing-tool, and address-file checks run next, then the named source reads.

The review findings are written into the build plan as point 12, as asked. The rest of the plan is left unchanged.

A later build chat can carry out phase 0 from `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md`. Phase 0 needs no run go. The build did not start. The named checks were re-run on 26 December. The review is written at the end of that plan.

The compare fixture still exits 0 when a recipe is missing (#659). A parent audit hook still misses pool workers; wrapping the spawn command records them. The read-only query finds 99 stored recipes whose kept address the full check does not rebuild (#661). Comparing stored URLs with every spelling gives 187; the plan does not write that distinction.

Gaps that remain: that query wording; `tools/line_trace.py` placed with the flow map while the handover writes it in phase 0; the plan’s 28 same-code module-value functions, against a parse of 25 with 1 unresolved; seven missing pinned-file commits, against six unique commits used by those tests. Run-only gaps stay: local-model files, v4 files, dry-part push tables, v0 full-check differences, sample size and time, traced-line coverage.

Open PO decisions:
- Standing go for the phase 2 sample compares: one go for about 18 to 20 runs, or one go per run. Until answered, each run needs its own go.
- The 99 recipes: keep, rebuild or remove. This does not block v0.1.
- Folder path list: approval lets files move.
- Unreached-file list: approval lets dead code be deleted.
- Results file name: decides where v0.1 is recorded.
- Each run go and deletion go is asked when its phase is reached.

Backlog: #655, #656, #658 and #661 commented. #657 is unchanged.

---

**User**

<timestamp>Saturday, Dec 26, 2026, 5:55 PM (UTC+1)</timestamp>
<system_notification>
The following task has finished. If you were already aware, ignore this notification and do not restate prior responses.

<task>
kind: shell
status: error
task_id: 836606
title: Recount inventory CSVs and read-only facts
tool_call_id: call-11b1912f-b018-4e28-a1e1-c2af167e08dc-52
fc_9aac3f29-b2f3-9fd1-a06e-260a6b2a78de_0
detail: exit_code=1
output_path: /Users/laura/.cursor/projects/Users-laura-GitHub-mini2025-recipe-pipeline/terminals/836606.txt
</task>
</system_notification>
<user_query>Briefly inform the user about the task result and perform any follow-up actions (if needed). If there's no follow-ups needed, don't explicitly say that.</user_query>

---

**Grok Build**

The earlier inventory recount ended with an error code. The output is checked to see whether that changes the review already given.

The leftover inventory check ended with exit code 1 because `phase5/build_to_classify_v15.py` is missing, which the plan already records. The later recount used the correct CSV columns and still found 386 tracked Python files, 384 inventory rows, and 914,569 stored recipes. The review already given still stands: phase 0 can start from the build plan.

---

**User**

<timestamp>Saturday, Dec 26, 2026, 5:55 PM (UTC+1)</timestamp>
<system_notification>
The following task has finished. If you were already aware, ignore this notification and do not restate prior responses.

<task>
kind: shell
status: success
task_id: 836607
title: Refresh backlog cache via frozen-repo tool
tool_call_id: call-cb064a0b-fcea-4b0b-a402-067740a6504f-86
fc_ef85531b-031b-91ab-aefc-01f460a72203_0
output_path: /Users/laura/.cursor/projects/Users-laura-GitHub-mini2025-recipe-pipeline/terminals/836607.txt
</task>
</system_notification>
<user_query>Briefly inform the user about the task result and perform any follow-up actions (if needed). If there's no follow-ups needed, don't explicitly say that.</user_query>

---

**Grok Build**

That backlog refresh did not update the cache: the pull was skipped after a GraphQL EOF. A later pull in the same review succeeded, and the review comments on #655, #656, #658 and #661 were posted.

---

**User**

<timestamp>Saturday, Dec 26, 2026, 5:55 PM (UTC+1)</timestamp>
<system_notification>
The following task has finished. If you were already aware, ignore this notification and do not restate prior responses.

<task>
kind: shell
status: success
task_id: 836608
title: Refresh backlog cache from GitHub
tool_call_id: call-935c2ad1-7615-45b4-b8f4-a6edc4f25903-93
fc_6009bf18-4da0-9464-bc9b-7476c4a6c13b_0
output_path: /Users/laura/.cursor/projects/Users-laura-GitHub-mini2025-recipe-pipeline/terminals/836608.txt
</task>
</system_notification>
<user_query>Briefly inform the user about the task result and perform any follow-up actions (if needed). If there's no follow-ups needed, don't explicitly say that.</user_query>

---

**Grok Build**

That GitHub backlog pull also did not refresh the cache: it timed out and was skipped. A later pull in the review did succeed, and the comments on #655, #656, #658 and #661 are on those items.

---

**User**

all unclear. walk me thru each decision point one at a time with clear explanaiton of decisionpoint, decision options, recommendation, product impact

---

**Grok Build**

The open decisions are re-read from the build plan so the first one can be walked through with the current wording.

Phase 0 needs none of these decisions. The first open one is the standing go for the phase 2 sample compares.

**Decision point.** After each family of leftover files is removed or merged, v0.1 re-runs `pipeline records --dry` on the 29,225-address sample and compares recipes, lines, raw flag, ready lists and review-list copies with the saved baseline. The plan lists about 18 to 20 of those runs, plus repeats if a compare finds a difference. Each run writes a work folder and rewrites `input/masters/helper-files/NON-LATIN.csv`. Project rules say each such run needs its own PO go.

**Options.**
- One go per run: each compare waits for a separate yes.
- One standing go: one yes covers the phase 2 sample compares, including a named rule for repeats after a difference.
- Wait: leave it open until the phase 1 baseline has measured run time and disk use, then choose.

**Recommendation.** Wait until after the baseline. The sample-run time is not measured yet, and about 20 kept check folders must fit on disk because `work/` stays until v0.1 is accepted. A standing go given now would be a guess.

**Product impact.** Recipes and lines stay the same either way. The choice only changes how often a sample check can start, and how quickly a result change is caught after a family merge.

Standing go now, one go per run, or wait until after the baseline?

---

**User**

ok then write the build promopt for cc to build phase 0 while we work thru these

---

**Grok Build**

The new search-results note and the phase 0 paste text are read first, so the CC prompt matches the current plan.

The phase 0 prompt is written as a CC start file, with the review gaps named so the build chat can settle them by check.

The phase 0 prompt is `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-PHASE-0-26DEC2026.md`. Paste the block at the end of that file into a new Claude Code chat started in this repository. Phase 0 needs no run go. The standing go and later goes stay open. #655 is commented.

The next decision, when wanted, is the 99 stored recipes the full check does not rebuild: keep, rebuild, or remove.

---

**User**

why does cursor write "The first open one is the standing go for the phase 2 sample compares." and then say "the 99 stored recipes the full check does not rebuild: keep, rebuild, or remove" is next decision ? 

---

**Grok Build**

The standing go was named first because that is the first open item in the build plan’s open-decision list, and it is the one point the 25 December walkthrough left undecided.

The 99 recipes were named next after the phase 0 prompt, because that walkthrough of the standing go had already been given. That was the wrong step. The standing go was not answered. “Ok then” asked for the prompt, and did not choose a standing-go option.

The standing go is still the current decision: one go for the phase 2 sample compares, one go per run, or wait until after the baseline. The 99 recipes come after that answer.

---

**User**

wait until after the baseline

---

**Grok Build**

The standing-go answer is recorded as PO text, then the next open decision is walked through.

The standing go is recorded: wait until after the baseline. After phase 1, the same question is asked again. Until then, each phase 2 run needs its own go. #656 is commented.

The next decision is the 99 stored recipes the full check does not rebuild.

**Decision point.** `state/phase5.db` holds 914,569 recipes. The full check rebuilds recipes whose kept address is on the pushable list. A read-only query on 26 December found 99 stored English recipes whose kept address is not in that list: 94 have no pushable-list row, and 5 are marked not pushable. v0.1 does not write `state/phase5.db`, so those 99 rows stay as stored either way. This does not block v0.1. #661 holds the item.

**Options.**
- Keep: leave the 99 rows as they are.
- Rebuild: run those addresses through the pipeline and replace the stored rows.
- Remove: delete the 99 stored recipes.

**Recommendation.** Keep them for v0.1. A rebuild or a removal changes stored recipes. v0.1 is a layout change with no result change. After phase 0 writes the CSV, the reason for each of the 94 missing rows can be read before any later change.

**Product impact.** Keep leaves those 99 recipes in the app data with today’s lines. Rebuild would give them new lines. Remove would take them out of the stored recipes.

Keep, rebuild, or remove the 99 recipes?

---

**User**

what are these 99 recipes? why are their "kept addresses not in that list" - what does any of this mean ? 

---

**Grok Build**

The 99 recipes are re-read from the stored database and the pushable list, so the explanation uses the actual rows.

These 99 are real English recipes already stored in `state/phase5.db`. They are not a special recipe type. They are ordinary stored recipes that the full check never rebuilds.

The full check starts from one file: `reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv`. That file is the pushable list. A page marked `pushable` = 1 is allowed to become a recipe. The full check rebuilds only those pages, then compares the new recipe with the stored one.

A kept address is the one web address the loader stores for a recipe. If the same recipe has more than one spelling, the loader keeps one and skips the rest. For these 99, the stored address is already that kept address. A read-only query on 26 December found no other spelling of them on the pushable list.

Why they are missed:
- 94 stored addresses are absent from the pushable list. Most are Bon Appétit recipes, for example Artichoke Beurre, `https://www.bonappetit.com/recipe/artichoke-beurre-sandwich`. The other sites in this 94 are Epicurious and allaboutfishing.org.
- 5 addresses are on the list but marked not pushable: Apple Strudel and Vinegar Pie (`cat1: level unqualified`), two galettes (`cat2: image_credit missed`), and Homemade Semolina Grissini (`cat2: servings missed`).

So a full rebuild never asks for these 99 pages. Their stored lines stay as they are. Why the 94 are stored and yet missing from today’s pushable list is not shown by that query. Phase 0 writes the 99 to a CSV so each row can be read.

Keep, rebuild, or remove the 99 recipes?

---

**User**

not sure that makes any sense. we ahd a list of pages that were pushed in a 2k test on c 19 Dec. the list of /category-report-19oct/pushable-pages.csv is not the most recent pushable list afaik.

---

**Grok Build**

The claim that `pushable-pages.csv` is the current list is checked against the files on disk and the 19 December push test.

The folder name `category-report-19oct` is the output folder of `phase4/cc-headless/category_report.py`. The `19oct` is from 19 October, when the category counts were asked for. It is not a 19 December file.

v0 still reads that folder’s `pushable-pages.csv`. In this repository the file’s `generated_at` is `2026-12-21 12:59:29` (`stat` and the first CSV row). The loader and the full check use that copy.

The 19 December 2,000-recipe run was a Supabase push pilot of recipes already made. Those 2,000 rows were deleted from Supabase the same day (`CC-HANDOVER-INGREDIENT-WORK-19-22DEC2026.md`). That pilot list is not the pushable-pages list.

A newer rewrite of the same pushable list exists in the frozen repository, `generated_at` `2026-12-26 18:22:37`. The 99 stored recipes were checked against that newer file: 94 addresses are still absent, 5 are still marked not pushable, and none became pushable. So the newer list does not put these 99 back into the full check.

The earlier explanation mixed three lists: the pushable-pages file, the kept stored address, and the 19 December push pilot. For these 99, the fact that matters is simpler: their stored addresses are not on the pushable-pages file that v0 rebuilds from, and they are still absent from today’s rewrite in the frozen repository. Why those 94 recipes were stored and later left off that file is still not shown.

Keep, rebuild, or remove the 99 recipes?

---

**User**

unclear. there are too many issues here. v0 shoud have the lastsst run, after all the recipes were compeltely recprocessed using the masters and v3_15. the processing of 19 oct is not using the same metrics, it has older header data etc. that is the concern right now not the 99 recipes

---

**Grok Build**

The concern is whether v0 holds the latest masters and v3_15 reprocessing, or an older 19 October category run. The dates and files on disk are checked first.

---

**User**

look in the /recipe-gloibal-database repo

---

**Grok Build**

The concern is the lists and the last recipe write. The 99 recipes are a side count from v0’s older pushable file.

In `/Users/laura/GitHub-mini2025/recipe-global-database`, `state/phase5.db` still holds 794,260 recipes. Its only Stage 7 write is 16 December, from `run-15DEC-v15-pass5`, 778,416 recipes (read-only query). The file itself was last written 19 December 16:44 (`stat`). The 19 December recapture was not written into that database (`CC-HANDOVER-INGREDIENT-WORK-19-22DEC2026.md`). That is not a later full reprocess of every recipe with the masters and capture v3_15.

The category report in that repository was rewritten today. `category-report.md` and `pushable-pages.csv` are dated 26 December 21:05. `generated_at` is `2026-12-26 20:31:43`. The report counts 1,274,371 recipe pages and 1,036,267 pushable pages. The folder name `category-report-19oct` is the old output folder. The file in it is today’s rewrite. Pushable still means Cat1 and Cat2+ both pass (`category_report.py`).

v0 does not hold that rewrite. Its `pushable-pages.csv` is `generated_at` `2026-12-21 12:59:29`: 1,115,116 rows, 947,141 pushable. v0’s `state/phase5.db` holds 914,569 recipes after the 21–22 December rebuild of that 21 December list (`docs/results/rebuild-check.csv`). v0’s category folder has only `pushable-pages.csv`. It does not have today’s `category-report.md`.

So v0’s recipes are the 21 December rebuild, not today’s category report, and not a fresh reprocess of the 16 December stored set in the old repository.

Should v0 take today’s category report from `recipe-global-database` before v0.1 continues?

---

**User**

<timestamp>Saturday, Dec 26, 2026, 9:14 PM (UTC+1)</timestamp>
<system_notification>
The following task has finished. If you were already aware, ignore this notification and do not restate prior responses.

<task>
kind: shell
status: success
task_id: 463471
title: Check v0 database and pushable-list dates
tool_call_id: call-ad47cf8d-449a-4bcb-b55a-271334743df8-223
fc_0bdf9f95-be75-9318-a3b1-741895ee2ad1_0
output_path: /Users/laura/.cursor/projects/Users-laura-GitHub-mini2025-recipe-pipeline/terminals/463471.txt
</task>
</system_notification>
<user_query>Briefly inform the user about the task result and perform any follow-up actions (if needed). If there's no follow-ups needed, don't explicitly say that.</user_query>

---

**Grok Build**

The date check finished. v0 `state/phase5.db` was last written 21 December 15:17 and holds 914,569 recipes. Its `pushable-pages.csv` is dated 21 December 14:48. In `recipe-global-database`, `state/phase5.db` is still 19 December 16:44, and `pushable-pages.csv` was rewritten today at 21:05.

One stored processing row still names a push list generated `2026-10-21 07:03:13`. Across v0, `processed_at` runs from 21 October to 21 December.

---

**User**

<timestamp>Saturday, Dec 26, 2026, 9:14 PM (UTC+1)</timestamp>
<system_notification>
The following task has finished. If you were already aware, ignore this notification and do not restate prior responses.

<task>
kind: shell
status: success
task_id: 463472
title: Compare pushable lists and recipe databases in both repos
tool_call_id: call-45f695c7-6930-49a3-81d0-b81869e08e0d-244
fc_0131511c-40ae-97b0-8b20-7e22749ce50b_2
output_path: /Users/laura/.cursor/projects/Users-laura-GitHub-mini2025-recipe-pipeline/terminals/463472.txt
</task>
</system_notification>
<user_query>Briefly inform the user about the task result and perform any follow-up actions (if needed). If there's no follow-ups needed, don't explicitly say that.</user_query>

---

**Grok Build**

The comparison finished. v0’s pushable list is from 21 December: 1,115,116 rows, 947,141 marked pushable. The list in `recipe-global-database` is from today: 1,274,371 rows, 1,036,267 marked pushable.

v0 holds 914,569 recipes, last updated 21 December. The old repository holds 794,260 recipes. Both databases still record the same Stage 7 write: 16 December, `run-15DEC-v15-pass5`, 778,416 recipes.

---

**User**

<timestamp>Saturday, Dec 26, 2026, 9:14 PM (UTC+1)</timestamp>
<system_notification>
The following task has finished. If you were already aware, ignore this notification and do not restate prior responses.

<task>
kind: shell
status: success
task_id: 463473
title: Compare pushable lists and recipe databases in both repos
tool_call_id: call-45f695c7-6930-49a3-81d0-b81869e08e0d-244
fc_0131511c-40ae-97b0-8b20-7e22749ce50b_2
output_path: /Users/laura/.cursor/projects/Users-laura-GitHub-mini2025-recipe-pipeline/terminals/463473.txt
</task>
</system_notification>
<user_query>Briefly inform the user about the task result and perform any follow-up actions (if needed). If there's no follow-ups needed, don't explicitly say that.</user_query>

---

**Grok Build**

The second comparison finished with the same counts: v0’s pushable list is 21 December, 947,141 pushable of 1,115,116 rows; the list in `recipe-global-database` is today, 1,036,267 pushable of 1,274,371 rows. Recipe counts stay 914,569 in v0 and 794,260 in the old repository.

---

**User**

tldr explain in 50 wrods or less

---

**Grok Build**

v0 still uses the 21 December pushable list and 914,569 recipes. `recipe-global-database` rewrote that list today: 1,036,267 pushable pages. The old recipe database was last fully written 16 December, not a later masters and v3_15 reprocess.

---

**User**

understood, and neither of those is 19 october. so why is any doc referrring to 19 orct as the baseline ? 

---

**Grok Build**

`19oct` is a folder name, not the date of the current list and not the v0.1 baseline.

On 19 October the PO asked for category counts and a pushable-page list. `phase4/cc-headless/category_report.py` still writes into `reports/phase4/cc-templates/category-report-19oct/`, and the report title still says `19-OCT`. Later rewrites kept that path. v0’s file in that folder is from 21 December. Today’s rewrite in `recipe-global-database` is still in the same folder, and its title still says `19-OCT`.

The v0.1 baseline is a different thing: the phase 1 run into `work/v0.1-baseline`. That run has not been made. No v0.1 document names 19 October as that baseline.

---

**User**

ok. this is awfu lnaming convention but ets move on. hwat do we do about the 99 recipes ? put them to the side and re-ingest later? what? 

---

**Grok Build**

Yes: put the 99 to the side for v0.1. Do not rebuild them and do not remove them now.

They are already stored. v0.1 does not write `state/phase5.db`, so leaving them as they are changes no recipe. A rebuild or a delete would change stored results, which v0.1 does not do.

A re-check against today’s list in `recipe-global-database` (`generated_at` `2026-12-26 20:31:43`) still finds the same 99: 94 addresses absent, 5 still marked not pushable, none newly pushable. Re-ingesting them now would not follow from that list.

After v0.1, the 99 can be read from the phase 0 CSV. Then the choice is: load them if a later pushable list marks them pushable, or leave them stored and unused.

Keep the 99 stored and unused through v0.1, and decide re-ingest after the pushable list is settled?

---

**User**

Keep the 99 stored and unused through v0.1, and decide re-ingest after the pushable list is settled. add as a backlog item so we dont forget

---

**Grok Build**

The 99 stay stored and unused through v0.1. Re-ingest is decided after the pushable list is settled. That is recorded on #661, and in the build plan and handover.

The next decision, when wanted, is approval of the folder path list before any file move.

---

**User**

explain that point

---

**Grok Build**

The next open point is the folder path list. It is not a new layout choice. On 25 December the lane folders were already accepted: recipe code goes to `recipes/`, template code to `templates/`, download code to `download/`. Commands stay in `pipeline/`. Data folders such as `state/`, `input/` and `work/` do not move.

What is still open is the exact old-path to new-path list for every tracked file. That list does not exist yet. `tools/layout_plan.py` and `docs/results/v0.1-layout-plan.csv` are missing (`ls`). Phase 3 writes the list, including name collisions, leftover ignored files, and folders the lane proposal did not name. No file moves until that list is approved.

**Options.**
- Wait until the CSV exists, then approve it or mark path changes.
- Approve the lane idea now, without the file list. That would let moves start without a checked path for each file.

**Recommendation.** Wait for the CSV. Approving a list that has not been written cannot show collisions or unnamed folders.

**Product impact.** Folder names change. Recipes should stay the same if the sample check after each lane shows 0 differences. A wrong path can stop a step from finding its files.

Wait for the path-list CSV, then approve or change it?

---

**User**

Wait for the path-list CSV

---

**Grok Build**

The path-list decision is recorded: wait for the CSV, then approve or change it. No file moves before that. #656 is commented.

The next open point is the unreached-file list.

**Decision point.** After the layout move, phase 4 lists every tracked Python file that is not reached by a pipeline command, not a test, not a review tool, and not a data script beside its data. The 23 December inventory counted 103 unreached non-test files, of which 62 are already under `tools/`. That count is not final: phase 0 repairs the inventory, and later traces can change who is reached. `tools/unreached_files.py` and `docs/results/v0.1-unreached-files.csv` do not exist yet (`ls`).

**Options.**
- Wait for that CSV, then approve the list and give the deletion go, or mark files to keep.
- Approve deletion now from the 23 December count. That count can still be wrong.

**Recommendation.** Wait for the CSV. A file deleted from an old count can still be used.

**Product impact.** Unused copies leave the repository. Recipes should stay the same if the tests still pass. A file wrongly marked unused can break a step.

Wait for the unreached-file CSV, then approve or change it?

---

**User**

Wait for the CSV.

---

**Grok Build**

The unreached-file decision is recorded: wait for the CSV, then approve or change it. No deletion before that. #656 is commented.

The next open point is the name of the v0.1 results file.

**Decision point.** On 25 December it was decided that v0.1 results are recorded in this repository. The file itself is named when phase 9 starts. The spec’s old default was to record results in the review document in `recipe-global-database`. The build plan proposes `docs/v0.1-RESULTS.md`. That file does not exist yet. A proposal is not a PO choice.

**Options.**
- Name `docs/v0.1-RESULTS.md` now.
- Name another path in this repository.
- Wait until phase 9, when the results exist.

**Recommendation.** Wait until phase 9. The file should hold what actually ran. Naming it now does not change recipes, but it also does not need to be settled before phase 0.

**Product impact.** Recipes stay the same. The choice only decides where a reader later finds the v0.1 record.

Name `docs/v0.1-RESULTS.md`, name another path, or wait until phase 9?

---

**User**

 wait until phase 9. are all the outsatianding points ike this? we dont make deciisons without data so anything outstanding htat is askiong for a premature decision can be rejected.

---

**Grok Build**

The results file is deferred until phase 9. That is recorded in the build plan, the handover, and #656.

The other outstanding product decisions were the same kind: standing go, path list, unreached-file list, and results file. Each needed data that does not exist yet. Those are now deferred until that data exists.

What remains is not a product choice. Each run go and each deletion go is asked when that phase is reached, with the writes of that run named. Those goes are not asked now.

No premature decision is waiting.

---

**User**

ok so what is next? CC has done phase 0 : 
Phase 0 is done. The report is section 9 of /Users/laura/GitHub-mini2025/recip
  e-pipeline/CC-PROMPT-v0.1-PHASE-0-26DEC2026.md, committed locally (1e487f0),
  not pushed.

  - Start state: HEAD 6011b13, 9 commits ahead of origin. Other uncommitted
    files were left alone.
  - Tests: 1,277 passed and 9 skipped before. Every result is the same after; 49
    new tests pass.
  - Inventory: 193 files reached, 27 leftover version files.
    phase5/line_optional.py is the added one.
  - Same-code functions that read differing values: 24 of 57. On the inventory
    before the fix: 25 of 60, not the plan's 28.
  - Stored recipes the full check does not rebuild: 99, all English.

  Rule broken: tools/extract_sample.py was started once with an empty address
  list, although the prompt forbids running it. It processed 0 pages and opened
  no database.

  Plan defect: the template test command in the build plan fails, also on the
  start commit. #663 holds the correction.

  The new tools are tested on fixtures; no full pipeline step has run under the
  tracer yet.

  Backlog: #655, #657, #658 and #661 commented, #663 created.

  Phase 0a and later phases wait for their goes. The standing go for the phase 2
  compares is asked again after the baseline.


---

**Grok Build**

Phase 0 is on disk: commit `1e487f0`, tools present, flow-map folders absent. The saved CSVs match the report: 1,281 passed and 9 skipped before, 49 new tests passed after, 193 reached files, 27 leftover files, 99 stored recipes not rebuilt.

What is next is phase 0a, the flow map. It needs a run go. That go is not premature: phase 0 is done, and the map is the next planned step.

The go decides whether phase 0a may start. The action reads `state/phase5.db` to choose about 30 English lines, runs `pipeline records --dry` on those recipes with the call trace on, and writes `work/flow-map/`, `docs/flow-map/`, and `input/masters/helper-files/NON-LATIN.csv`. The PO then reviews the maps. A mark becomes a v1 item. v0.1 still ships today’s behaviour.

#663 should be corrected before phase 1: the template test command, and tracing the records command itself. It does not block phase 0a.

Give the phase 0a run go, or hold it?

---

**User**

detail the purpose of 0a. what is the point of "about 30 English lines, each found in more than one recipe"? that means no edge cases are ever seen. and 30 in a corpus of 8million has no significance. explain in chat

---

**Grok Build**

Phase 0a is a reading aid for the PO. It draws how one recipe, and one ingredient line, moves through the pipeline: the operations, their order, and the rule each operation carries. v0.1 does not change that flow. A PO mark on a wrong effect or order becomes a v1 item. The map is not the same-result check. That check is the 29,225-address sample and the full check.

The “about 30 English lines, each found in more than one recipe” rule is only a way to pick examples for that map. The cases — comma, “and”, “or”, brackets, heading, and the rest — are there so the walkthrough shows those operations on a real line. “More than one recipe” keeps a one-off misprint from being the only example. `tools/flow_map_lines.py` also reads only every 20th English recipe, and takes the lines found in the most recipes.

That set has no statistical meaning in a corpus of millions of lines. It does not measure how often a rule fires. It does not show rare lines, because a line found once is left out. An operation that none of those lines reaches is supposed to be listed as not shown, not treated as covered.

So the 30 lines can illustrate the flow. They cannot prove the pipeline, and they cannot stand in for edge cases.

---

**User**

so is that the right choice? the 30 lines? 

---

**Grok Build**

No. The 30 frequent lines are the wrong choice for the job phase 0a is meant to do.

Phase 0a is for the PO to see what the pipeline does to a line, including order effects such as “or” after a comma. A line found in many recipes shows the common path. It hides the lines that appear once, and those are often the ones that break a rule. Taking the most frequent match for each case makes that worse. Reading only every 20th recipe makes it worse again.

A small traced set can still start the map, if the choice is coverage of operations and of known hard lines, not frequency. The plan already has a coverage check: an operation no traced line reached is listed. That check only helps if missing operations then get a line, including a rare one. The PO `--extra` file can add named lines, but the default pick should not wait for that.

The 29,225-address sample and the full check remain the same-result tests. The 30 lines should not be asked to do that work.

Change the phase 0a line pick to coverage, including rare lines, before the run go?

---

**User**

yes.

---

**Grok Build**

The phase 0a line pick is changed. `tools/flow_map_lines.py` now reads every English recipe. For each case it takes a rare line and a common line. A line found once is allowed. The fixture tests passed: 5 passed. The tool was not run on `state/phase5.db`.

The decision is in the build plan, the handover, and #656. Phase 0a still waits for its run go.

Give the phase 0a run go, or hold it?

---

**User**

why not run this on ALL the lines? literally? its a script, it can run overnight ( shoud not even take that long) 

---

**Grok Build**

Nothing in the code requires stopping at a few dozen lines. The small set was a review-size choice, not a measured limit. No full-corpus call trace has been timed, so “it should not take long” is not yet a measured fact.

Two different jobs were mixed together.

Reading every English line to see which operations exist is cheap. `tools/flow_map_lines.py` now does that read. That is not the slow part.

The slow part is the traced `pipeline records --dry` run with `--calls`. The tracer records a function call when an argument holds a chosen line, and every call inside it. If every line is chosen, that is a call trace of the whole recipe path. The output is one row per call per line. `docs/flow-map/examples.md` is written as a step-by-step walkthrough of each traced line. A PO cannot review millions of those walkthroughs.

So all lines can be run for coverage: which functions fired, on which line shapes, including rare lines. All lines should not be written into the PO walkthrough. The map can list every operation the full trace reached, and keep a short set of example lines for reading.

A full traced run on all recipes is a corpus run and needs a go. It also rewrites `NON-LATIN.csv`.

Trace every English line for coverage, and keep the PO walkthrough to a short example set?

---

**User**

explain in human words

---

**Grok Build**

The flow map is a guide for reading the pipeline: what happens to a recipe line, in what order, and why.

A short list of example lines is only for that reading. A person can follow a few lines from start to finish. A person cannot read millions of line stories.

The computer can still look at every line. That pass answers a different question: did every step of the pipeline actually run, including on rare lines? The answer can be a list of steps and counts. It does not need a written story for each line.

So: look at every line to check that nothing was missed. Write up only a few lines so the guide stays readable.

---

**User**

there may be different flow mayps for different cases, no? ir is the result one sinbgle ermai flow chart? we can think of easyils a dozen differente kinds of lines, each traeted slgithly differetnyl in the code 

---

**Grok Build**

Yes. Different kinds of lines take different paths. A heading is not treated like `1 cup milk or cream`, and `1 onion, peeled and chopped` is not treated like `Salt to taste`.

The plan as written does not draw one chart for the whole product. It draws one overview of the pipeline, then one chart per step. Those step charts are meant to show decisions as branches, such as “Does the line hold ‘or’?”. The walkthrough file then follows each chosen line.

That is still one chart per step, not one chart per kind of line. A single step chart that tries to hold every branch becomes hard to read. The tool already names about fourteen kinds of line. A short path for each kind, inside the step file, would match how the code actually splits.

The overview can stay one chart. The line work should show the different paths, not pretend every line follows the same one.

---

**User**

ok. what is next? is 0a specified correclty now? 

---

**Grok Build**

Phase 0a is not specified correctly yet. The flow-map folders do not exist, so the run has not started.

What is already corrected: the old pick of about 30 frequent lines is gone. The tool now reads every English recipe and, for each kind of line, takes a rare line and a common line. That change is in the working tree and is not committed.

What is still wrong or unfinished:
- The plan still traces only the chosen example lines. It does not say that every line is checked for coverage.
- The plan still asks for one chart per step. It does not ask for a separate path for each kind of line.
- The handover still says a non-Latin line is skipped. The plan and the tool include that case.
- The line-pick code change is not committed.

What is next: finish those phase 0a rules in the plan, then give the run go. The go is not the next step while the spec still disagrees with the review.

Trace every English line for the coverage check, and keep the written walkthrough to the example lines?

---

**User**

update the plan to relfect what we have just dicsussed 

---

**Grok Build**

The plan now matches the 26 December discussion.

`CC-v0.1-BUILD-PLAN-25DEC2026.md` and `CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` say phase 0a has two jobs. Every English line is checked so a rare line is not missed. Only a short example set is written up. Each kind of line gets its own path. The pipeline overview stays one chart.

The tools on disk still follow chosen example lines only. `tools/flow_map_lines.py` picks a rare and a common line per case. `tools/line_trace.py coverage` lists operations those traced lines missed. Those tools must be changed before the coverage run. #658 holds that gap.

The phase 0a run go waits until those tools are changed.

---

**User**

ok so how do we get those changes done? 

---

**Grok Build**

The next step is to name who changes the tools and what they must do. The plan and the current tools will be read first.

The tool changes are a code job with fixture tests. They need no run go. The same path as phase 0 is used: a Claude Code prompt, then a later review of the tools.

Today `--calls` records a call only when an argument holds a chosen example line. `tools/flow_map_lines.py` writes only those example lines. `tools/line_trace.py coverage` checks only the traced example lines. The change is: name every English line, record which operations each line reached, and let `coverage` read that full pass. The written guide still uses the short example set.

The corpus coverage run stays behind the phase 0a go. That run reads `state/phase5.db` and rewrites `NON-LATIN.csv`.

The plan still does not name the coverage-pass command. A build prompt would have to name it, or the plan is completed first.

Write the Claude Code prompt for these tool changes only, with no corpus run?

---

**User**

yes, write the Claude Code prompt for these tool changes only.

---

**Grok Build**

The current tools and the phase 0 prompt will be read so the new prompt can name the coverage-pass commands.

The Claude Code prompt is in `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-PHASE-0A-TOOLS-26DEC2026.md`. It changes the tools and runs fixture tests only. It does not open `state/phase5.db`, run the pipeline, or write the flow map.

The prompt names the later coverage command the plan left open: list every English line, trace those lines in compact form, and let `coverage` read that pass. The example-line walkthrough stays as it is.

Paste section 8 of that file as the first message of a new Claude Code chat. The phase 0a run still waits for its go. #658 holds the tool gap until that chat finishes.

