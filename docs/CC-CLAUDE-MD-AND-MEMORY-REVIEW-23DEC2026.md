# CLAUDE.md and saved memory for recipe-pipeline: review (23 December 2026)

For PO review. Nothing here is in force until the PO has marked it.

## How the memory works, and how the review is done

- Claude Code keeps saved memory per working folder.
  - The notes below are in `/Users/laura/.claude/projects/-Users-laura-GitHub-mini2025-recipe-global-database/memory/`: 100 files, 92 of them listed in its index `MEMORY.md` (8 are not).
  - A chat started in `/Users/laura/GitHub-mini2025/recipe-pipeline` reads a different folder, which is empty today. It also reads that repository's `CLAUDE.md`, the draft next to this file, and the global `~/.claude/CLAUDE.md`.
  - The old repository's guard hook (`.claude/hooks/guard.sh`) does not exist in `recipe-pipeline`. There, the protected actions are held by `CLAUDE.md` and the session's permission prompts only.
- Proposed steps:
  1. The PO marks each line below: keep, change or drop.
  2. CC writes the marked result: the kept working rules into `recipe-pipeline/CLAUDE.md`, the kept rulings into the place the PO chooses (part B), and the kept context notes into the new memory folder.
  3. The old memory folder stays as it is, for chats in `recipe-global-database`.
- Each note below gives the file name, the proposal, and the reason.

## Part A: working rules, proposed for CLAUDE.md (already in the draft)

- `asks-at-end-of-chat`: keep. Asks go at the end of the message.
- `be-brief-no-chat-tables`: keep.
- `full-path-references`: keep.
- `self-contained-references`: keep. No bare labels or section references in chat.
- `commit-cadence`: keep.
- `commit-po-files`: keep, without the `approvals/` folder, which v0 does not have.
- `verify-git-state-before-claiming`: keep.
- `no-runs-without-po-ok`: keep, under protected actions.
- `validation-runs-autonomous`: keep. Read-only checks need no go.
- `test-then-decide-no-inference`: keep.
- `every-query-to-csv`: keep, changed: result files over 1 MB stay out of git (PO 23 Dec).
- `output-po-can-open`: keep, merged with the one above.
- `long-runs-print-progress`: keep.
- `report-shares-by-state`: keep.
- `no-non-en-in-po-files`: keep.
- `po-kills-processes`: keep.
- `read-docs-before-asking`: keep, with the case of 23 December (search the code's docstrings too).
- `do-stated-work-without-asking`: keep.
- `no-questionnaires`: keep.
- `no-green-light-nagging`: keep.
- `po-options-need-context`: keep.
- `ask-scope-of-po-comments`: keep.
- `keep-feedback-blocks`: keep.
- `po-edited-files`: keep.
- `po-marks-never-dropped`: keep.
- `code-side-effect-not-rule`: keep.
- `scripts-prompts-in-plan-docs`: keep.
- `no-text-in-doc-tables`: keep.
- `markdown-table-pipe-hazard`: keep.
- `supabase-access-in-repo`: change. v0 has `secrets/` but no `supabase/.temp` (checked 23 Dec). The Supabase access the rule describes is therefore not fully in v0; it matters at the hosted push.
- `backlog-stops-scope-creep`, `backlog-data-in-numbered-folder`, `backlog-detail-in-docs`, `state-change-po-comment`, `github-backlog-no-wipe`: keep, as long as the backlog stays on `recipe-global-database`.
- `never-end-turn-mid-task`: keep.
- `no-pushing-decisions`: keep. It sits uneasily with "asks at the end of the message"; the reading proposed is that asks are allowed, unrequested decision lists are not.

## Part A2: working rules that need a PO choice

- `no-extra-work`: keep "reuse what exists". The rule "no unscoped database queries" works against v0.1, which needs inventories. Proposal: queries for an approved step are allowed.
- `kiss-ask-po`: keep as a general rule, not tied to the ingredient work.
- `rules-from-corpus-tests`: keep for v1 result changes.
- `trace-top-unknowns-before-reporting`: keep for capture runs in v1.
- `no-parallel-chat-dev`: keep "fix the whole class, record every defect". Drop its references to Part K of the old SSOT.
- `plans-not-in-ssot-without-approval`, `plan-versions-carry-everything`: keep, if the PO names the plan doc of v0.1 and v1. Today it is the review v3 doc in the old repository.
- `ssot-state-not-po-views`: keep.
- `ssot-concurrent-edit-hazard`: keep. The PO and CC edit the same docs.
- `no-idle-time`, `parallel-runs-and-batches`: these were written for the template fix rounds of October. Keep only if those rounds run again in v1.
- `defer-decisions-to-data-gates`: keep or drop.
- `stay-within-project-scope`: change. Reading `recipe-global-database` is needed; other sibling folders are not read unless asked.
- `handover-paste-text`: keep the paste block. Drop `tasks/HANDOVER.md`, which no longer exists.
- From the old `CLAUDE.md`:
  - The auth tag on every tool call (`[auth: …]`) has not been used in the recent sessions. Drop it, or keep it?
  - The Part J and Part K length caps referred to the old SSOT. They are left out of the draft; only the chat cap is kept.

## Part B: product rulings (ingredients, foods, raw flag, sites)

These are PO rulings on what the pipeline produces. Proposal: move them into one rulings file in `recipe-pipeline`, for example `docs/PO-RULINGS.md`, so that code and the file map can cite them, instead of keeping them in memory. The place is the PO's to choose.
- `as-printed-is-default`, `capture-not-interpret`, `never-rewrite-text`, `longest-phrase-first`, `masters-only-matcher`: how a printed line becomes a food.
- `food-no-spelling-fixes`, `food-one-lookup-no-merge`, `food-use-what-is-in-recipe`, `po-spelling-not-default`: food names.
- `frozen-kept`, `ignore-bracket-subcategories`, `fallback-keeps-nutrition-words`, `nutrition-fit-not-regex`: words that stay in or leave the food.
- `no-amount-lines-stay-headings`: headings. Related to #650.
- `ties-no-master-rows`: ties.
- `junk-made-at-home-test`: the JUNK class.
- `is-raw-simple-test-no-borderline`: the raw flag.
- `no-invented-categories`: field categories and push gates.
- `out-of-scope-domains`: `cookbooks.com`, `tastelist.co.uk`, `tastelist.com.au`.
- `no-redirected-urls`: redirected addresses are never imported.
- `decide-cases-not-rules`, `po-examples-are-rules`, `ingredient-classification-cc-owns-method`, `no-classification-without-ask`: how CC works on ingredient cases.
- `po-rulings-register`: the register in Part G.0 of the old SSOT. Its rulings belong in the same rulings file.
- Not yet in any memory note, to be added: amounts come from the printed line only (PO 20 Dec 12:32, #653).

## Part C: context notes, proposed for the new memory folder

- `recipe-global-database-epic`: keep, updated for `recipe-pipeline`.
- `usage-window-rule`: keep.

## Part D: proposed to drop (obsolete)

- `cc-headless-not-queue`, `po-action-not-waiting`, `unresolved-to-controller-queue`, `no-cosmetic-questions`: written for `tasks/QUEUE.md` and the Cursor Controller, both revoked.
- `chat-gpt-stream-separate`: `chat-gpt/` is in the old repository only.
- `pantryvault-removal-is-po-tool`: the old reject tool. v0 has its own reject program.
- `step-protocol-and-ssot`, `ssot-checkmark-convention`: the blueprint SSOT of July to September.
- `phase5-code-self-contained`: replaced by the v0.1 rule of one file per step.
- `no-watch-notifications`: the status line of October.
- `remeasure-loop-paused`: no loop is loaded (checked 23 Dec).
- `train-test-mode`, `spot-check-every-machine-pass`, `spot-check-one-row-per-food`, `never-reshow-lines`, `no-single-recipe-review-rows`, `no-more-review-lists-to-push`, `one-pile-at-a-time`, `brief-readers-with-rulings`: the PO review lists and reader passes of November. Keep any of them if v1 brings PO review files back.
- `ingredient-stream-no-language`: already marked superseded.
- `json-structure-ssot`, `capture-v3-rules-only-from-points-doc`: the v8 plan and the capture v3 build of November. The line JSON keys still hold; the PO may want `json-structure-ssot` kept as a ruling.
