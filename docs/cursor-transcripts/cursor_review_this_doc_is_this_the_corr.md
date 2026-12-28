# review this doc. is this the correct approach to...
_Exported on 26/12/2026 at 22:11:38 CET from Grok Build (3.36.4)_

---

**User**

review this doc. is this the correct approach to getting a true standalone, streamlined pipeline? is the approach described best practice here for our MVP? is this, genereally, the right architecture? can it be improved, in any reasonable way (and not just to refactor, just because we could). this plan is meant to be a behaviour-preserving refactoring of legacy code, checked against a golden master, with business rules extracted for PO review. The refactor includes dead code removal, consolidation, golden master testing, and business rules extraction. 

valdiate every assertion, ensure no omissions (to the degree possible), check all claims, do not infer, do not assume. 

return exhaustive critical Cursor feedback as point 15 in doc. the build / prompt work will not proceed before this review. @CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md 

---

**Grok Build**

I'll read the handover document first, then check every claim against the code and related plan files before writing point 15.

The handover file is large, so it will be read in sections. Next I will check whether points 13 and 14 already exist, then verify claims against the code.

Point 14 already exists. Next I will read spec section 14 and re-check the plan’s remaining claims against the code, without treating earlier reviews as evidence.

I will record the current git state and re-run the source checks the plan still depends on, including tools, callers, and spec differences.

The source checks are done. Point 15 will be written into the handover, then the date stamper will run.

The opening already names point 15. The review body is still missing, so it will be appended next.

The new backlog item was created. The required comments on the existing items were blocked, so those same comment commands will be retried for approval.

Point 15 is in `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`. The build did not start.

The kind of work is right for this MVP: freeze today’s results, compare against a saved baseline, remove unused copies, and extract rules for PO review. That matches spec section 14. It is not yet the 23 December PO sentence: SINGLE files, not chains. The plan still reads a step as one entry file, and leftover pass, push, templates and download still load more than one file.

Golden-master coverage is incomplete against the spec still in force. `pipeline records --dry` does not write the review lists. Family checks do not compare them. The full check rebuilds pushable recipes only. Today’s tree has 386 tracked Python files; the inventory CSV still has 384.

Shared helpers A or B: this decides whether phase 2.6 keeps one helper file or copies helpers into callers.
Folder layout: this decides whether phase 3 may move files, after a path list is approved.
Open spec changes, including SINGLE files versus one entry file, and review lists deferred to phase 6.
Where v0.1 results are recorded, and where the baseline is kept.
Whether one standing phase 2 run go is allowed.
Whether “follow best practice and amend the plan accordingly” accepts the spec test rule. The plan already treats that as decided. The user sentence does not quote it.

Gaps: #658. Related: #655, #656, #657.

---

**User**

is the PO's desire for SINGLE files, not chains. and the sentence "to follow best practice and keep the spec test rule." the best appraoch for this work? 

---

**Grok Build**

The two PO sentences will be checked against the spec, the current chains, and the test rule before answering whether they are the best approach.

Yes for both, with one limit on SINGLE files.

SINGLE files is the right cleanup for the problem the spec measured: several versions of the same step in one run, leftover copies, and run-time patches. Spec 14.2 also says no file imports an older version of its own step. That part is best practice.

The 23 December sentence is wider: “SINGLE files, not chains of loaded files.” Best practice is not one file that imports nothing. The spec itself asks whether steps may share helpers. One helper file, one version, imported plainly, is the better reading. Copies drift. Today leftover pass still imports the capture body, the writer still imports helper files, and `pipeline records` still starts capture, leftover pass and the writer as separate programs. Folding those remaining loads is extra layout work. It is required only if that wider sentence still holds. It is not required to keep recipes the same.

Keeping the spec test rule is best practice for this refactor. Spec 14.4 says the test suite gives the same result as before. Spec 14.3 says a test that imports an old version imports the single file instead. The 25 December user line was “follow besst practice and amend the plan accordingly,” after that rule was named as best practice. One writer test still builds a line with the current writer and with writer v13. After v13 is deleted, that test must be rewritten, not removed. The v0.1 baseline has not been run, so the recipe compare cannot yet replace those tests.

Does “SINGLE files, not chains” still mean no loaded files, or one entry file plus shared helpers?

---

**User**

what we were trying to avoid was the v3_15 that loade from v3_14 and v3_13 and etc. not a v3_15 that loads external files not core to the v3_15 file itself

---

**Grok Build**

The clarification will be checked against the current capture, leftover pass, and writer imports, to separate version chains from ordinary helper loads.

That reading matches the spec sentence “No chains. No file imports an older version of its own step,” and it matches the current capture.

`CC__capture_v3_15.py` imports only `CC__capture_body_v3_15`. The body imports current helpers: `helper_lists`, `helpers_ship_v15`, `line_optional_v15`, `masters_io_v15`, and the other `_v15` modules. It does not import `CC__capture_body_v3_14c`, `_v3_14a`, `_v3_12` or `_v3_8`. Those older bodies are still on disk. The capture test still loads `_v3_12` and `_v3_14c`.

Leftover pass imports the current capture body, not an older capture. The writer docstring says the v4 to v12 functions were copied in. It still imports current helper files.

The remaining version problem is parallel current copies of the same helper: the load step uses `ingredient_lines_v2` and unversioned `lines`, while capture and the writer use the `_v15` copies. That is still two versions of one helper in one run.

The handover still treats leftover pass, review files, push and download as remaining chains because they load more than one file. Under this reading, those loads are allowed when they are current helpers, not older versions of the same step.

Write this reading into the handover, so “one file per step” means one current file per step, with no load of an older version of itself?

---

**User**

yes

---

**Grok Build**

The handover will be updated so “one file per step” means one current file, with no load of an older version of itself. First I will find every sentence that still treats helper loads as forbidden chains.

The plan body will record the PO reading. Points 13 to 15 stay as written.

The handover now uses that reading. One current file per step. No load of an older version of itself. Helper files may still be loaded.

That text is in `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`, in the goal, in the decided spec change, and in point 16. Points 13 to 15 stay as the earlier reviews.

Current capture already matches it: `CC__capture_v3_15.py` loads only the v3_15 body, and that body loads current helpers. The load step still uses `ingredient_lines_v2`, and the writer still uses `ingredient_lines_v15`. Phase 2.6 still merges that family.

Shared helpers A or B is still open. This reading allows a helper load. It does not choose one shared file or a copy in each step.

The build did not start. Nothing was committed. Related: #656, #658.

---

**User**

wgat are outstaniing decisions that need to be made before we can write the build plan? 

---

**Grok Build**

The current handover and the open-decision backlog will be read, so the list is only what is still unanswered.

A build plan can be written now if it follows the spec wherever a choice is still open. These decisions change what that plan is allowed to do.

Already decided: keep the spec test rule, and “one file per step” means one current file, with no load of an older version of itself. Helper loads are allowed.

Still open, from `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`:

Shared helpers A or B. This decides whether phase 2.6 keeps one helper file or copies helpers into callers. The plan recommends A.

Folder layout. This decides whether phase 3 may move files, after a path list is approved.

The open spec changes: drop `--by-key`; replace the push-list and raw-flag compares; allow “the same differences as v0” on the full check; skip network, push, learn and apply on the baseline; add a flow map before the merge; use `pipeline records --dry` as the family check; name capture `capture.py`; keep data scripts; leave unused data files to #652; write review lists in phase 6 rather than in the baseline.

Where v0.1 results are recorded. The default is the frozen review doc.

Where the baseline is kept. The proposal is a folder outside the repository, with a committed manifest.

Whether one standing phase 2 run go is allowed. Until that is accepted, each sample run needs its own go.

Run goes and deletion goes can wait until the phase that needs them. Phase 0 needs no run go.

#656 holds this list.

---

**User**

walk me thru these decisions so we can decide them now

---

**Grok Build**

Each open choice will be restated from the current handover, with what it decides and what happens if it stays unanswered.

Already decided: keep the spec test rule, and one current file per step with helper loads allowed.

Shared helpers. A keeps one helper file, imported by every step that needs it. B copies each helper into every step. The plan recommends A: one copy, one fix. This blocks phase 2.6.

Folder layout. The proposal replaces dated folders with `recipes/`, `templates/` and `download/`. `pipeline/`, `common/`, `tools/` and `tests/` stay. No move happens until a path list is approved. This blocks phase 3.

`--by-key`. The spec names that flag. `compare_records.py --help` has no such option. The tool already compares by key. The plan drops the flag.

Push list and raw flag. The spec names `compare_push.py` and `raw_flag_compare.py`. Those tools do not compare v0.1 with v0. The plan uses `ready_counts.py` and the `is_raw` column.

Full check. The spec wants 0 differences against stored recipes. The plan first runs the full check with v0. If stored rows already differ, the bar becomes “the same differences as v0”.

Baseline commands. The spec runs every pipeline command on the sample. The plan skips download, `pipeline po`, `refresh --hours`, push, learn and apply, because those fetch, write Supabase, or write template files.

Flow map. The spec asks for one map after the merge. The plan adds a flow map before the merge, for PO review of order and rules.

Family check. The spec uses `code_compare.py`, then `compare_records`. `code_compare.py` skips the raw flag. The plan uses `pipeline records --dry` against the saved baseline.

Capture name. The spec example is `capture_body.py`. The plan folds the 16-line entry into the body and names the result `capture.py`.

Data scripts. The spec allows a pipeline file, a test, or a review script. The plan also keeps a script that writes a data file the pipeline reads.

Unused data files. The spec removes old and unreached files. The plan removes Python only and leaves unused data files to #652.

Review lists. The spec keeps them in the baseline. The plan writes them in phase 6, from the start clone and the final code.

Results record. Default is section 14 of the frozen review doc. A file in this repository can be named instead.

Baseline place. `work/` can be cleared. The proposal is `/Users/laura/GitHub-mini2025/recipe-pipeline-v0.1-baseline/`, with a committed manifest.

Standing go. `CLAUDE.md` requires a go for each sample run. The plan proposes one standing go for the phase 2 compares.

Shared helpers: A or B?
Folder layout: accept the lane proposal, or keep the current folders?
Accept each open spec change above, or keep the spec sentence?
Results: frozen review doc, or a file in this repository?
Baseline: the proposed outside folder, or another place?
Standing phase 2 go: yes, or each run asked on its own?

---

**User**

1. agreed, keep one helper file. 2. OK for file structure. 3. --by-key unlcear. 4. Push list and raw flag. unclear. 5. yes agreed - run check then check versus v0. 6. why skip? skip for now? 7. The spec asks for one map after the merge. - what is "the merge" ? 8. unclear-. what is family check. 9. unclear. why is name change needed and / or important? 10. unclear what is impact of data scripts point? 11. ok The plan removes Python only and leaves unused data files to #652. 12. unclear - review lists. what does this mean? 13. same for results record and all the rest. walk me thru thes unclear points one at a time with a much better contextuatl, prodiuct facing explanation

---

**Grok Build**

The first unclear point is `--by-key`. The compare tool will be re-read so the explanation matches what it actually does to recipes and lines.

Recorded: one helper file; the proposed folder layout; full check with v0 first, then compare; unused data files stay with #652.

Point 3 is only the name of the recipe compare command.

After each cleanup step, v0.1 is run on the same sample addresses as the saved v0 baseline. The check asks a product question: did any recipe change, and did any ingredient line change?

`tools/compare_records.py` answers that. It finds each recipe by its address. It then compares the product fields, including the raw flag. For the ingredient list, it matches lines by the printed text, then compares the keys on that line: food, amount, unit, and the rest. If a line is only on one side, or a key differs, the check fails and writes those rows to a CSV.

The spec wrote that command as `tools/compare_records.py --by-key`. `--help` today shows only the two folders, `--out` and `--skip`. There is no `--by-key` option. The first line of the tool still mentions `[--by-key]`, but the code does not accept it. A command with that flag would stop before any recipe was compared.

Dropping the flag does not change the product check. The same recipes and the same line keys are still compared. Keeping the spec wording as written would make the planned command fail.

Drop `--by-key` from the planned commands, or keep the spec command as written?

---

**User**

why woudl the spec propose --by-key? is there a reason we should add this? if not then drop

---

**Grok Build**

The spec’s `--by-key` wording will be checked against the compare tool’s history and current code, to see whether that flag ever existed or would change the recipe check.

The spec used `--by-key` to name the product check, not a real option on the tool.

Spec 14.3 asks for 0 differences in every product column and every ingredient-line key. Spec 14.4 says the same. On 21 December, earlier compares already reported line differences “by key”: food, amount, class, helper text. The spec command then wrote that idea as `tools/compare_records.py --by-key`.

The tool never had that flag. It is not in `recipe-global-database`. In this repository, the first copy already had `[--by-key]` in the docstring, and argparse already accepted only the two folders, `--out` and `--skip`. The first handover copied the spec command. That command would stop before any recipe was compared.

The tool already does the product check. It finds each recipe by address. It compares the product fields, including the raw flag. It matches ingredient lines by the printed text, then compares the keys on that line. A missing flag does not skip that work.

Adding `--by-key` would only make the spec command run. It would not compare anything the tool does not already compare. There is no second compare mode behind that name.

`--by-key` is dropped from the planned commands. Next unclear point is the push list and the raw flag.

---

**User**

ok now explain the push list and raw flag

---

**Grok Build**

The push-list and raw-flag checks will be read from the spec and the tools, so the explanation matches what each compare actually measures.

Two product results must stay the same after the cleanup: which recipes may go to the app, and which recipes are labelled raw.

The push list is the set of recipes that pass the push test. `phase5.push_supabase.ready` holds a recipe when the ingredient list is empty, a name or food is empty after the non-Latin strip, the language is not English, the line counts are missing, headings are over 0.30 of the lines, or not every line is approved. A recipe that is not held, and is not already pushed, is ready. That ready list is the push list. Spec 14.4 also asks that the counts of ready, held and pushable recipes stay the same as in v0.

The raw flag is the `is_raw` field on the recipe. The records run sets it after the line JSON is written. The app uses it to mark a raw recipe.

The spec named two existing tools for those checks. `tools/compare_push.py` compares rows already pushed to Postgres with a recipe database. It needs `SUPABASE_DB_URL`. It does not compare a v0.1 rebuild with a v0 rebuild. `tools/raw_flag_compare.py` compares `state/phase5.db` with an old `phase5.db` path, and it matches recipes by id. A dry v0.1 run does not write `state/phase5.db`, and a rebuilt recipe can get a new id.

The plan therefore uses two checks that match the product questions. `tools/ready_counts.py` would run the same `ready` test on the baseline and on v0.1, and compare the ready and held lists, with reasons. That tool is not written yet. The raw flag is already in the recipe compare: `is_raw` is a recipes column, and `compare_records.py` compares every product column except id and the date fields.

Accept those two replacement checks, or keep the spec tools as named?

---

**User**

nothing has been pushed to supabase so that is a useless check- there was local comparison work done that is liley valid, there is work from c 21 december that started to mess things up so we erased waht hasb neen pushed to supabase. maybe there are test items there but its not a reference point. 

---

**Grok Build**

The claim that Supabase is not a reference will be checked against local push records and the 21 December compare files, without treating Postgres as the baseline.

The local ledger matches that reading. A read-only query of `state/phase5.db` found tables `pushed` and `push_dead`, both with 0 rows. Older notes record a Supabase wipe on 18 December and deletion of the 2,000 pilot recipes on 19 December. Live Supabase was not opened in this check.

The 21 December push check was not a Supabase reference. The review doc says the unchanged push program sent 746,612 ready recipes to an empty Postgres 14 database on this computer. `docs/results/push-compared.csv` then compared those pushed rows with `phase5.db`. `tools/compare_push.py` reads `SUPABASE_DB_URL`. That tool is the wrong reference for v0.1.

The local compares that already exist are the ones that match the product questions.

The push list was compared with `tools/ready_compare.py`, which runs `ready` on two recipe databases. `docs/results/ready-to-push.csv` records 697,365 ready in the original and 747,033 ready in v0. `docs/results/ready-changes-recipes.csv` lists the recipes whose ready result differed. That is a local recipe-database compare, not a Postgres compare.

The raw flag was compared with `tools/raw_flag_compare.py`. `docs/results/raw-flag-compared.csv` records 778,408 English recipes with the same flag, and 21 with another flag. That tool always reads current `state/phase5.db` as one side, and it matches by id.

For v0.1 the reference is the saved v0 baseline, then v0.1. The push list is the ready and held lists from `ready`. The raw flag is `is_raw` on the recipe compare. Supabase is not used as the bar.

Accept those local v0-versus-v0.1 checks for the push list and the raw flag?

---

**User**

tldr

---

**Grok Build**

Supabase is not the reference. Local `pushed` and `push_dead` are empty. The 21 December push check used a local Postgres, not the app database.

The useful local checks already exist: ready and held lists from `ready`, and `is_raw` on the recipes.

For v0.1, compare those same local results: saved v0 baseline against v0.1. Do not use `compare_push.py`.

Accept those local v0-versus-v0.1 checks?

---

**User**

yes.  local v0-versus-v0.1 checks accepted

---

**Grok Build**

The local v0-versus-v0.1 checks are recorded. Next is why the baseline skips some pipeline commands.

Recorded: local v0-versus-v0.1 checks for the push list and the raw flag.

Point 6 is which pipeline commands the baseline runs.

v0.1 must keep today’s recipe results the same. The baseline therefore runs the recipe path on the sample: make recipes, compare lines, raw flag, ready and held lists, template extract on 3,000 saved pages, and the download check on 3,000 saved pages.

The spec also says to run every pipeline command on the sample. Some of those commands do not rebuild a recipe from a saved page. They change live state.

`pipeline run` downloads pages from the network and uploads them. `pipeline refresh --hours` reads live sitemaps, even with `--dry-run`. `pipeline po` opens the PO Chrome step. The push writes Supabase. `pipeline templates learn` starts model sessions and writes new template files. `pipeline templates apply` writes `state/cc-templates.db`.

Those runs would change pages, templates, or the app database. A later “same results” compare would then mix a code cleanup with new downloads or new templates. They also need their own go: network, Supabase, and corpus writes.

The plan skips them for the baseline. Status and dry modes of the other commands still run. The skipped commands are traced through their tests. That is a weaker file list than a real run. It does not change the recipe, line, raw-flag, or ready-list checks.

Skip those live commands for the v0.1 baseline, or run every command as the spec says?

---

**User**

Skip those live commands for the v0.1 baseline. 

---

**Grok Build**

The skip is recorded. Next is what “the merge” means for the file map.

Recorded: skip the live commands for the v0.1 baseline.

Point 7 is the word “merge” in the map decision.

In this spec, “the merge” is the code cleanup, not the recipe database. Spec 14.3 says the file and function map comes after the merge, so that only the final files are described, not the leftover versions and parallel copies that v0.1 removes.

That map is a catalogue of the cleaned code: every file, every function, what each one does to a recipe or a line, and which PO ruling it carries. It is written after the old copies are gone, so the PO reviews the pipeline that remains.

The plan adds a second map, earlier. The flow map shows how a recipe moves today: the order of operations on a page, a recipe, and an ingredient line, and the business rule each operation carries. It is built on v0 before the cleanup, then refreshed with the new file names at the end. A mark that an order or effect is wrong becomes a v1 item. v0.1 still keeps today’s behaviour.

The two maps answer different product questions. The flow map asks: is this the right order of work on a line? The later map asks: what does each remaining file and function do?

Add the flow map before the cleanup, or keep only the spec map after the cleanup?

---

**User**

Add the flow map before the cleanup

---

**Grok Build**

Recorded: add the flow map before the cleanup.

Point 8 is the family check.

A family is one job that today exists as several copies. Example: the load step reads a line with `ingredient_lines_v2`, and the writer reads the same line with `ingredient_lines_v15`. v0.1 cleans one such family at a time: loader, capture, leftover pass, line writer, raw flag, then the shared helpers.

After each family is cleaned, the product question is: did any recipe, ingredient line, raw flag, or ready list change?

The spec answers that by running `tools/code_compare.py` on the cleaned code and the v0 code, then `compare_records.py`. That tool rebuilds recipes on both sides. Its own docstring says it skips the raw flag. A family check that used only that tool could miss a raw-flag change.

The plan instead saves a v0 baseline first. After each family it runs `pipeline records --dry` on the same sample, which does set the raw flag, then compares recipes and lines with the saved baseline, and compares the ready and held lists. `code_compare.py` is kept only for the review lists, because that compare needs both code trees in one go.

If a family check finds a difference, that family’s change is undone and done again. The next family does not start on a changed recipe.

Use the saved baseline and `pipeline records --dry` after each family, or keep the spec’s `code_compare.py` check?

---

**User**

what is best practice? 

---

**Grok Build**

Best practice for this work is a saved golden master.

Freeze today’s v0 results once, before any cleanup. After each family, rebuild the same sample and compare with that frozen result. Every later check then uses the same bar. A change in family 3 cannot hide behind a new v0 rerun.

That rebuild must include every product field the app uses. `pipeline records` sets the raw flag. `tools/code_compare.py` skips the raw-flag step: its code returns at once when the step name is `raw`. A family check that used only `code_compare.py` could pass while `is_raw` changed.

`code_compare.py` is still useful for the review lists, because that compare needs both code trees in one go. It is not the best recipe check.

So: saved v0 baseline, then `pipeline records --dry` after each family, then compare recipes, lines, raw flag, and ready lists.

Use that best-practice check after each family?

---

**User**

follow best practice

---

**Grok Build**

Recorded: after each family, compare with the saved v0 baseline, using `pipeline records --dry`.

Point 9 is the capture file name.

Today capture is two files. `CC__capture_v3_15.py` is 16 lines. It only starts the real work. `CC__capture_body_v3_15.py` is 2,173 lines. That body reads the ingredient lines. `pipeline records` starts the 16-line file.

The spec example for the cleaned name is `ingredient-cleanup/capture-v3/capture_body.py`. That name matches today’s body file, without the version.

The plan folds the 16-line starter into the body and names the result `capture.py`. After that, one file is the capture step. The pipeline command would start `capture.py`.

The name does not change any recipe. It only changes what a reader and the command see. `capture.py` names the step. `capture_body.py` keeps the spec’s example and the old “body” word, which only made sense while a separate starter existed.

Neither `capture.py` nor `capture_body.py` exists today.

Name the cleaned capture file `capture.py`, or `capture_body.py` as the spec example?

---

**User**

what is best practice

---

**Grok Build**

Best practice is to name the file after the step.

The rule is one file per pipeline step, without a version in its name. The capture step reads the ingredient lines. After the 16-line starter is folded in, the remaining file is that step. `capture.py` says that.

`capture_body.py` is the spec’s example of dropping the version. It keeps the word “body”, which only made sense while a separate starter file existed. After the fold, that word describes an old split, not the step.

The name does not change a recipe. `pipeline records` and the writer import must be pointed at the new name either way.

Name the cleaned capture file `capture.py`?

---

**User**

yes. Name the cleaned capture file capture.py

---

**Grok Build**

Recorded: the cleaned capture file is `capture.py`.

Point 10 is data scripts.

v0.1 acceptance says every tracked Python file must be one of three kinds: a file a pipeline command runs, a test, or a review script outside the pipeline folders.

Some Python files are none of those. They are programs that write a data file the pipeline later reads. The plan’s example is `input/masters/not-main/promote_classified_15DEC2026.py`. `CLAUDE.md` says that script writes classified rows from `TO-CLASSIFY.csv` into the main master files. The inventory marks it not reached by a pipeline command. The copy on disk still points its masters path at `supabase-recipe-labelling/masters`, not at this repository’s `input/masters/`.

If the spec’s three kinds stay as written, that file fails acceptance. Phase 4 would then have to move it into `tools/`, or delete it. Deleting it would remove the program that puts classified foods onto the master lists. Moving it into `tools/` would separate the script from the lists it writes.

The plan adds a fourth kind: a data script, kept where the data lives, and named in the map. That does not change a recipe in v0.1. It only decides whether a master-list maintenance program may stay beside the lists.

Keep data scripts where the data lives, or keep only the spec’s three kinds?

---

**User**

unlkcear. masters in that pther repo will need to be copied into this one, and they are CSV files. is that the only example? 

---

**Grok Build**

The data-script claim will be checked against the tracked Python files that sit with master lists or other pipeline data, not only the one example in the plan.

The master lists are already in this repository. `input/masters/` holds the CSV files, including `WHEAT.csv` and `not-main/TO-CLASSIFY.csv`. `git ls-files` counts 43 tracked CSV files under `input/masters/`. They do not need to be copied in for this decision.

The data-script point is not about those CSV files. It is about a Python program that writes them.

In this repository, the only Python file under `input/` is `input/masters/not-main/promote_classified_15DEC2026.py`. That is the only example the plan named. The script reads `TO-CLASSIFY.csv` and appends classified foods to master CSV files such as `WHEAT.csv`. The copy on disk still points at `supabase-recipe-labelling/masters`, not at this repository’s `input/masters/`.

It is not yet known whether that is the only data script in the whole repository. Phase 4 has not classified the unreached files. The 23 December inventory marks 41 Python files as not reached, not a test, and not under `tools/`. Most of those are leftover version files or review reports. The full data-script list does not exist yet.

Keep `promote_classified_15DEC2026.py` beside the master lists, and let phase 4 name any other data script it finds?

---

**User**

<timestamp>Friday, Dec 25, 2026, 9:13 AM (UTC+1)</timestamp>
<system_notification>
The following task has finished. If you were already aware, ignore this notification and do not restate prior responses.

<task>
kind: shell
status: success
task_id: 487246
title: List unreached Python files and master-list scripts
tool_call_id: call-60a44f1e-43bd-4958-8e96-ac38a622d202-348
fc_2edc6396-4a38-9c6a-9a5c-461c043ef41f_0
output_path: /Users/laura/.cursor/projects/Users-laura-GitHub-mini2025-recipe-pipeline/terminals/487246.txt
</task>
</system_notification>
<user_query>Briefly inform the user about the task result and perform any follow-up actions (if needed). If there's no follow-ups needed, don't explicitly say that.</user_query>

---

**Grok Build**

The delayed search finished. This repository still has 43 tracked master CSV files, and the only Python file under `input/` is still `promote_classified_15DEC2026.py`. That script still points at `supabase-recipe-labelling/masters`.

The old repository holds other master-writing scripts, such as `phase5/transform_masters.py` and `brand_decisions_write_masters.py`. Those files are not in `recipe-pipeline`. `phase5/masters_io_v15.py` is here, and it is a pipeline helper, not a script sitting with the CSV lists.

Keep `promote_classified_15DEC2026.py` beside the master lists, and let phase 4 name any other data script it finds?

---

**User**

<timestamp>Friday, Dec 25, 2026, 9:13 AM (UTC+1)</timestamp>
<system_notification>
The following task has finished. If you were already aware, ignore this notification and do not restate prior responses.

<task>
kind: shell
status: success
task_id: 487247
title: Count master CSVs and find other master Python files
tool_call_id: call-91e2fbf1-4c55-4de5-9782-25ba4c135b68-359
fc_0653f126-067c-9407-81c6-39cde8082f58_5
output_path: /Users/laura/.cursor/projects/Users-laura-GitHub-mini2025-recipe-pipeline/terminals/487247.txt
</task>
</system_notification>
<user_query>Briefly inform the user about the task result and perform any follow-up actions (if needed). If there's no follow-ups needed, don't explicitly say that.</user_query>

---

**Grok Build**

The second search finished. This repository still has 43 tracked master CSV files. `recipe-global-database` has no `input/masters/` folder. The same promote script also exists at `supabase-recipe-labelling/masters/not-main/promote_classified_15DEC2026.py`. That search found no other Python file under that masters folder.

Keep `promote_classified_15DEC2026.py` beside the master lists, and let phase 4 name any other data script it finds?

---

**User**

unlcear what the point is? what is the alternative to proposal? why does this even matter? 

---

**Grok Build**

The point is the v0.1 pass rule, not a recipe change.

v0.1 is accepted only if every tracked Python file is a pipeline file, a test, or a review script in `tools/`. `promote_classified_15DEC2026.py` is none of those. It sits next to the master CSV files and writes classified foods into those lists. No pipeline command starts it.

If that three-kind rule stays, v0.1 cannot pass while that file remains beside the masters.

The proposal is to allow a fourth kind: a data script, kept where the data lives.

The alternative is to keep the spec’s three kinds. Then that file must move into `tools/`, or be deleted. Moving it splits the script from the lists it writes. Deleting it removes the program that puts classified foods onto the master lists.

This matters only for cleanup and acceptance. It does not change a recipe in v0.1. It decides whether a master-list maintenance program may stay next to the CSV files it writes.

Allow that fourth kind, or keep only the spec’s three kinds?

---

**User**

why is this a PO deciison? what is best practice ? 

---

**Grok Build**

It is a PO decision because it changes the acceptance text the PO already wrote. Spec 14.4 says every tracked Python file is a pipeline file, a test, or a review script outside the pipeline folders. The plan’s fourth kind is not in that sentence. An agent cannot widen that bar.

Best practice is to keep a maintenance script next to the data it writes, and to name it in the map. `CLAUDE.md` already treats `promote_classified_15DEC2026.py` as a program that writes the master lists, with a PO go. That file is not dead code, and it is not a pipeline step. Putting it in `tools/` would hide it among review scripts. Deleting it would remove the program that writes classified foods onto the masters.

The recipe results do not change either way. The choice is only whether v0.1 may keep that kind of file where the data lives.

Allow data scripts beside the data they write?

---

**User**

yes. Allow data scripts beside the data they write

---

**Grok Build**

Recorded: data scripts may stay beside the data they write.

Point 12 is the review lists.

These are five CSV files the PO uses to review foods the pipeline could not settle: `TIES.csv`, `TO-CLASSIFY.csv`, `LEFTOVERS.csv`, `UNCLEAR.csv` and `HEADINGS.csv`. They live in `input/masters/not-main/`. `pipeline records --review-files` rewrites them from the leftover pass. A food that is not on a master list can land on `TO-CLASSIFY.csv` even when the stored recipe line looks unchanged.

The spec keeps those five lists in the v0 baseline, with the recipes and the push list. After cleanup, the same lists must match.

The plan’s baseline run is `pipeline records --dry`. That command stops before the merge, and it writes the review lists only after a merge, and only with `--review-files`. So phase 1 does not save the lists. Phase 6 builds both sides at the end: the start clone and the final code, each writing into a copy of the masters.

That still checks the lists, but only at the end. A family change in the middle could alter `TO-CLASSIFY.csv` and still pass the recipe compare.

Keep the review lists in the phase 1 baseline, or leave them to the phase 6 compare?

---

**User**

unclear. 

---

**Grok Build**

These lists are worklists for the PO, not the recipe the app shows.

When a printed line cannot be matched to a master food, the pipeline writes that food onto a review list. `TO-CLASSIFY.csv` currently holds rows such as `coriander`, with example lines `20g Coriander` and `30g coriander`, and the note `no master row`. `HEADINGS.csv` holds lines such as `Water as needed`. The five files are `TIES`, `TO-CLASSIFY`, `LEFTOVERS`, `UNCLEAR` and `HEADINGS`.

v0.1 must keep today’s results the same. That includes these worklists. If cleanup changes which foods land on `TO-CLASSIFY.csv`, the PO’s review pile has changed, even if the stored recipe line still looks the same.

The spec says: save those lists at the start, with the recipes, then check they are unchanged at the end.

The plan’s start run is a dry recipe run. That run does not write the review lists. The lists are written only after a full merge, with `--review-files`. So the plan waits until the end, then builds the lists twice: once with the old code, once with the new code, and compares them.

The product difference is timing. Saving the lists at the start means every later family check can see a worklist change. Waiting until the end means a middle step could change `TO-CLASSIFY.csv` and still pass the recipe check.

Save the five review lists at the start, or compare them only at the end?

---

**User**

again, what is bests practice here? these are files PO can easiyl check and give fedback from. 

---

**Grok Build**

Best practice is to save the five review lists at the start, then check them after each family.

These are files the PO can open and mark. A cleanup that moves `coriander` on or off `TO-CLASSIFY.csv` has changed the PO’s work, even if the recipe line still looks the same. A golden master that omits those lists cannot show that change.

The live lists must stay untouched. `pipeline records --review-files` rewrites `input/masters/not-main/`. The compare tool already writes into copies of the masters, not the real folder. The baseline should keep those copies.

Two limits stay. The records help says `--review-files` is for a run on all recipes, because the files hold that run’s lines only. The 29,225-address sample is not all recipes. The saved sample lists are the sample’s worklists, not the full PO files now on disk. The current family check also does not compare the review lists. Best practice adds that compare after each family.

Save sample copies of the five review lists in the baseline, leave the live PO files unchanged, and compare the lists after each family?

---

**User**

tldr. follow best practice

---

**Grok Build**

Recorded: save sample copies of the five review lists in the baseline, leave the live PO files unchanged, and compare the lists after each family.

Next is where v0.1 results are recorded. The default is section 14 of the frozen review doc in `recipe-global-database`. That repository is meant to stay frozen. A file in this repository can be named instead.

Record v0.1 results in this repository, or in the frozen review doc?

---

**User**

in this repo

---

**Grok Build**

Recorded: v0.1 results go in this repository.

Next is where the baseline is kept.

The baseline is the saved v0 output: sample recipes, review-list copies, ready lists, template extract, download check, and the v0 full-check differences. Every later compare uses those files. If they are lost, v0.1 cannot prove the recipes stayed the same.

The runs write into `work/`. That folder is ignored by git and can be cleared. No `work/v0.1-baseline` folder exists yet.

The proposal is to copy the baseline to `/Users/laura/GitHub-mini2025/recipe-pipeline-v0.1-baseline/`, outside the repository, and commit a manifest in `docs/results/v0.1-baseline-manifest.csv` with file, size and sha256.

Keep the baseline in that outside folder, or name another place?

---

**User**

this reads as overkill. 

---

**Grok Build**

The only need is to keep the saved v0 output until v0.1 is accepted. The outside folder and the sha256 manifest are extra.

`work/` is ignored by git and can be cleared. That is why the plan proposed a second copy. A simpler rule is: leave the baseline in `work/v0.1-baseline`, and do not clear `work/` until v0.1 is accepted.

Keep the baseline in `work/v0.1-baseline` until acceptance?

---

**User**

yes

---

**Grok Build**

Recorded: keep the baseline in `work/v0.1-baseline`, and do not clear `work/` until v0.1 is accepted.

Last open point is the phase 2 run go.

After each family is cleaned, the sample is run again and compared with the baseline. `CLAUDE.md` says each sample run needs its own PO go. Phase 2 has many families, and a large family is checked in parts. That means many separate go asks.

The plan proposes one standing go for all those phase 2 sample compares. That would change the current rule. Until it is accepted, each run is asked for on its own.

One standing go for the phase 2 sample compares, or each run asked on its own?

---

**User**

cant answer this now. this depends on the plan and what the documetation will show to PO. 

---

**Grok Build**

The standing phase 2 go stays open. It can wait until the plan and the PO-facing documents show how many sample runs there are and what each one writes.

Decided in this walkthrough: one helper file; the proposed folder layout; drop `--by-key`; local v0-versus-v0.1 checks for the push list and the raw flag; full check with v0 first; skip live commands on the baseline; flow map before the cleanup; family check against the saved baseline; capture file `capture.py`; data scripts beside the data they write; unused data files stay with #652; review-list copies in the baseline, compared after each family; results recorded in this repository; baseline kept in `work/v0.1-baseline` until acceptance.

Still open: the standing phase 2 go, and each run go and deletion go when that phase is reached.

The handover has not been updated with these decisions.

---

**User**

update handover. is this dopcument ready to be used as source to write build plan ? 

---

**Grok Build**

The handover will be updated with the decisions from this walkthrough, then checked for whether it can serve as the source for the build plan.

The decided points will be written into the plan body. Historical review points stay unchanged.

The handover at `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` now holds the 25 December decisions in sections 3.3 and 4, and in point 17. The standing phase 2 go stays open. The file is uncommitted.

It can be used as the source for the build plan. It is not yet that plan.

Still missing, from reads of this file and the code:
- Phase 0 tools named in the plan do not exist (`ls` in earlier reviews).
- Phase 1 now writes sample review-list copies. `write_headings_csv_v15.py` takes one `--db`. A dry sample run keeps one `recipes.db` per part. How those part databases feed one HEADINGS write is not named.
- Phase 0a still has no flow-map file for review files, download, download check, or refresh.
- Section 5 still quotes 384 tracked Python files. `git ls-files '*.py'` today found 386.
- `tools/compare_records.py` line 1 still names `[--by-key]`. `--help` has no such option.

#656 and #658 record the decisions and the remaining gaps.

The standing go for phase 2 sample compares is still open. Until that is answered, each run needs its own go.

---

**User**

write prompt in new file CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md for CC to develop comprehensive build plan

---

**Grok Build**

The build-plan prompt will be written from the updated handover, the earlier Cursor prompt, and the remaining gaps those files still name.

The prompt will tell CC to turn the handover into an executable build plan, close the named gaps, and leave the build unstarted.

The prompt is in `/Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md`. CC is to write `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md` from the handover, including the 25 December decisions, and to leave the build unstarted.

The prompt requires CC to close the remaining gaps: the HEADINGS write from dry part databases, flow-map coverage, the 386 file count, stale handover sentences, and the spec bars. The standing phase 2 go stays open.

Paste text for the CC chat is at the end of the prompt file. The file is uncommitted. #655 records that the build plan is not written yet.

---

**User**

what is point 10 versus point 11? 

---

**Grok Build**

Point 10 is the work order for CC. Paste it into the CC chat after that chat has started. It tells CC to write the build plan only, names the files to read, and lists the stop conditions.

Point 11 is the start text for opening that new chat. It is shorter: start in this repository, read the prompt and the handover, have CC write the build plan, and do not start the build.

Point 11 opens the chat. Point 10 is the instruction CC then follows.

---

**User**

thats not clear. why isnt it one paste? 

---

**Grok Build**

One paste is enough. The two blocks were copied from the earlier finalization prompt, where Cursor ran the chat and CC was a separate worker. This prompt is for a CC chat that writes the build plan. Point 11 only opens that chat. Point 10 is the work order. Both jobs fit in one paste.

The standing go for phase 2 sample compares is still open. Until that is answered, each run needs its own go.

---

**User**

give PO one prompt to start the chat for the CC build, then another prompt for a new cursor chat. 

---

**Grok Build**

The prompt file will get two start texts: one for the CC chat that writes the build plan, and one for a later Cursor review of that plan.

The two start prompts are now at the end of `/Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md`.

**CC chat.** Start a new Claude Code chat in this repository and paste:

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md fully, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md including points 13 to 17, then CLAUDE.md and docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md. Spec: /Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md section 14.

Write /Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md only. Do not start the v0.1 build. Do not write pipeline tools. Do not run pipeline records, full_check, extract_sample, gate_sample, or any corpus command. Do not delete files. Do not edit the handover.

Re-run the named check before each plan sentence. Keep every PO decision of 25 December. Leave the standing phase 2 go open. Close the gaps named in the build-plan prompt, or list each one that stays open with its check. After writing, run venv/bin/python tools/date_stamp_doc.py on the build plan and remove dates that landed on function names or on the command po. Do not invent a PO acceptance.

Stop when the build plan is written, the checks are named, and the PO report is given.
```

**Cursor chat.** After CC has written the build plan, start a new Cursor chat in this repository and paste:

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-REFACTOR-BUILD-PLAN-25CDEC2026.md fully, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-v0.1-BUILD-PLAN-25DEC2026.md, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md including points 13 to 17. If the build plan is missing, stop and report that.

Review the build plan against the code, the handover decisions of 25 December, and the checks named in the build-plan prompt. Re-run every check. A CC sentence is not evidence. Do not start the v0.1 build. Do not write pipeline tools. Do not run corpus commands. Do not edit the build plan unless the PO asks for a correction.

Report whether a later build chat can carry out phase 0 from the plan, which gaps remain, and the open PO decisions as short plain lines. Each open line says what it decides and what the action does.
```

