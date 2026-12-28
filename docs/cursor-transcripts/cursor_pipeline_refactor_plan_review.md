# Pipeline refactor plan review
_Exported on 26/12/2026 at 22:11:26 CET from Grok Build (3.36.4)_

---

**User**

@CC-PROMPT-v0.1-HANDOVER-23DEC2026.md reveiw this doc. is this the correct approach to getting a true stanadlione, streamlined pipeline? this plan is meant to be a behaviour-preserving refactoring of legacy code, checked against a golden master, with business rules extracted for PO review. The refactor inclludes dead code removal, consolidation, golden master testing, and business rules exrtraction. 

valdiate every assertion, ensure no omissions (to the degree possible), check all calaims, do not infer, do not assume. 

return exhasutive critical Cursor feedback as point 11 in doc. the build / prompt work will not proceed before this review. 

---

**Grok Build**

The handover document will be read first, then each assertion checked against the code, plan docs, and rulings.

The v0.1 spec and the measured result files will be read next, so each handover claim can be checked against them.

Counts, git state, file existence, and the remaining spec gaps will be checked next with read-only commands.

The review is complete enough to write. Point 11 will be added to the handover with each checked claim, false claim, and omission.

Date stamps attached file dates to function names in the review. Those lines will be corrected before the backlog items are written.

Reading point 11 to confirm the review is complete, then logging the unfinished defects.

The handover was rewritten after the first review. Reading the current file before logging anything.

The three blockers still hold on disk. Logging the unfinished plan defects, then the reply.

Behaviour-preserving refactoring is the right class of work for keeping recipe results. The first plan as written cannot be carried out, and it does not produce a standalone, streamlined pipeline. The full review is at the end of `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-23DEC2026.md`.

Three facts still block a build, rechecked today. `tools/compare_records.py --help` has no `--by-key`. `tools/trace/sitecustomize.py` records a path only when it is missing or outside this repository, and `pipeline/records.py` starts capture, leftover pass and the line writer with `-I`. `tools/chain_inventory.py` marks `phase5/line_optional.py` as reached because the imported function has the same name; capture and the writer take that function from `phase5/line_optional_v15.py`.

`/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md` now exists and was not part of this review. The tools it names for the new trace and ready counts are not on disk.

#655 #656

Is the working plan the first handover or the v2 file? This decides which text a later build follows.

---

**User**

@CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md v2. review as thoroughly and compeltely as done for version above; return comprehenisve, exhausive, sourced feedback as point 13 in this new doc. validiate every assertion, ensure no omissions (to the degree possible), check all calaims, do not infer, do not assume. the build / prompt work will not proceed before this next review. 

---

**Grok Build**

Reading the full v2 plan, then checking every claim against the code, CSVs, spec, and git.

Checking start-state facts, inventory counts, and the tools the plan names.

Writing the sourced review as point 13 in the v2 plan.

Re-checking start state, inventory counts, and the tools and code claims the v2 plan cites.

Checks are in. Writing the sourced review as point 13 in the v2 plan.

Removing dates the stamper put on function names and the `po` command in the review.

The v2 plan is the right kind of work, and it is not yet a plan that can be run. The review is written at the end of `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`.

It answers the first review on paper: no `--by-key`, a planned open-file trace, an inventory fix, layout, unreached files. On disk the new tools are absent. `--help` fails on four compare tools. `full_check` writes `totals.csv`, not `rounds.csv`. `ready` needs a target. `s2_phrases.py` does not import `phase5.ingredient_lines`. Later sample runs have no named go. Spec section 14 still holds until those listed changes are accepted.

Pytest this review: 1 failed, 1,276 passed, 9 skipped. Capture tests: fails 0. No corpus run.

#655 and #656 already hold this work. A backlog comment could not be posted: the write to `recipe-global-database` needs approval that did not complete.

Build should not start.

Checking whether the v2 file still holds the review, then re-validating claims against the code.

Point 13 is already on disk. Re-reading the plan and the review, then rechecking the claims the review rests on.

The v2 plan is the right kind of work, and it is not yet a plan that can be run. The review is written at the end of `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md`.

It answers the first review on paper: no `--by-key`, a planned open-file trace, an inventory fix, layout, unreached files. On disk the new tools are absent. `--help` fails on four compare tools. `full_check` writes `totals.csv`, not `rounds.csv`. `ready` needs a target. `s2_phrases.py` does not import `phase5.ingredient_lines`. Decision 4 and the phase 1 download check disagree on the interpreter. Later sample runs have no named go. Spec section 14 still holds until those listed changes are accepted.

Pytest in this review: 1 failed, 1,276 passed, 9 skipped. Capture tests: fails 0. No corpus run.

#655 and #656 now carry the review result. Build should not start.

---

**User**

write a complete prompt as CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md with concrete, actionable, pseudo code supported steps for CC to finalize the v2 doc so we can move to build. Cursor as controller of all work, starting in new chat.  

---

**Grok Build**

Reading the v2 plan, the review corrections, and existing prompt style so the finalization prompt can name every required change.

Writing the Cursor-controlled finalization prompt, with a step for every review correction that still blocks the build.

The finalization prompt is `/Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md`. Cursor controls the next chat. CC only corrects the v2 handover. The build does not start in that chat.

Each review correction has a check, an edit, and a Cursor re-check. Point 13 stays. Point 14 is the re-review. Open PO decisions stay open. Phase 0 tools are not written here.

Start the new Cursor chat with:

```
Start in /Users/laura/GitHub-mini2025/recipe-pipeline. Read /Users/laura/GitHub-mini2025/recipe-pipeline/CURSOR-PROMPT-v0.1-FINALIZATION-23DEC2026.md fully, then /Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-v0.1-HANDOVER-v2-23DEC2026.md including point 13. Cursor controls the work. CC finalizes the v2 plan text only. Do not start the v0.1 build. Do not write the phase 0 tools. After the corrections, Cursor re-checks every claim and writes point 14. Open PO decisions stay open until the PO answers them.
```

#655 records that the prompt exists and the v2 file is not yet finalized.

