# recipe-pipeline: project rules

DRAFT of 23 December 2026, for PO review: `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`.

The global rules in `~/.claude/CLAUDE.md` apply: no anthropomorphism, use passive or third-person form, terseness, scope.

## This repository

- The recipe pipeline, copied on 21 December 2026 from `recipe-global-database` (v0). All pipeline code changes are made here.
- `/Users/laura/GitHub-mini2025/recipe-global-database` is frozen. It is read for history and rulings; no code is changed there.
- Current work: v0.1, as specified in `/Users/laura/GitHub-mini2025/recipe-global-database/Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md`, section 14. v1 follows, in the order of section 13.
- Backlog: the GitHub project on `virtualaura/recipe-global-database`, label `backlog`.
  - Tool: `python3 -I tools/backlog_sync.py`, run from `recipe-global-database`. Guide: `backlog-issues/CC-backlog-AGENT-GUIDE-v2-05DEC2026.md` there.
  - Every point that is not done in the session gets an item before the turn ends: deferred work, defects found, unanswered questions. Chat cites `#number`.
  - Agents never set Next or Done.

## Protected actions: each needs its own PO go

- `git push`, adding or changing remotes, and rewriting history. Only the PO pushes.
- Network fetches: crawls, downloads, any external call. The exception is `backlog_sync.py`, for backlog issues only.
- Writes to Supabase.
- Runs of pipeline commands or checks on corpus data, for example `pipeline records`, apply, register, the push list, `tools/full_check.py` and sample runs. They write `state/*.db` and `work/`.
- Deleting files, database rows or sites, including the reject program.
- Stopping or killing processes not started in the session.
- Hand edits to `input/masters/`. The PO maintains the master food lists. Programs write into the folder only as part of a run that has its go:
  - the capture rewrites `helper-files/NON-LATIN.csv` on every run;
  - `pipeline records --review-files` rewrites the review lists `not-main/TIES.csv`, `TO-CLASSIFY.csv`, `LEFTOVERS.csv`, `UNCLEAR.csv` and `HEADINGS.csv`;
  - `input/masters/not-main/promote_classified_15DEC2026.py` writes classified rows from `TO-CLASSIFY.csv` into the main master files (PO, 15 December).

Read-only checks, tests and scripts that only read run without a go.

## Code

- One file per pipeline step, without a version in its name. No file imports an older version of itself, and no file replaces another module's functions while running. No new `_vN` file is ever added; the step's own file is changed.
- Existing pipeline code is reused. No side script edits finished recipes; a change runs through the pipeline, on the sample first, then on all recipes.
- What code happens to do is never presented as a rule.
- Every script is saved, committed and named in the plan doc, with how to run it.

## Evidence and results

- Every count quoted to the PO comes from a saved script that writes a CSV the PO can open.
- Result files over 1 MB stay out of git: they are listed in `.gitignore` and kept on disk.
- Files shown to the PO hold English recipes only. Shares are split by state (done, waiting, failed), never given as a bare share of all.
- Every claim names the check that produced it. An inference is labelled as one, in the same sentence, with the test that would settle it. The test is run before reporting, where it can be.
- A fix is complete only when the defect cannot recur; anything less is reported as partial in the same sentence.
- Long runs print progress (done / total, elapsed), flushed.

## Git

- Commit locally after each build and after each run's results, by named path. Files the PO saves are committed in the same turn.
- `git status` is read at the moment of any claim about commits.
- Commit messages end with the attribution line given by the session.

## PO decisions and questions

- Before any question: search the code under discussion (docstrings and comments citing "PO "), the plan docs and the rulings. A decided point is never asked again.
- PO comments in docs are instructions and are done. Before applying a PO comment beyond the file or rows it was made on, ask its scope.
- PO feedback blocks in docs are never removed. A file the PO says they edited is never rewritten.
- Questions are short plain lines at the end of the message, never the AskUserQuestion dialog. Each says what it decides and what the action does. A pending go is stated once.
- The state of the PO's work is never described; it is the PO's to state.

## Chat and documents

- Chat: 150 words by default, 300 at most. No tables, no document section references, no invented shorthand. Code behaviour is named by its identifier plus one plain, product-facing sentence.
- One plain line before each tool call says what runs and why.
- Documents are named by full path. They are written in paragraphs with sub-points, never as text in tables. A `|` inside a markdown table cell is escaped.

## Product rulings

- The PO's rulings on ingredients, foods, the raw flag and sites are listed in `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md`, part B, until the PO decides where they live.
