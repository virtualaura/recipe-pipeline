# CC templates toolkit

Per-domain CSS templates written by Claude Code (CC) and applied by Python. Plan and field categories: `PLAN.md`. Pilot results: `PILOT-RESULTS-13OCT2026.md`, `PILOT2-RESULTS-13OCT2026.md`.

A new session starts here. Everything learned per domain is in `state/cc-templates.db`, not in chat.

## Where things are

- **`templates/<domain>.json`, `pilot2/templates/<domain>.json`.** The working template. The latest saved version is in the database.
- **`state/cc-templates.db`:**
  - **`template_version`:** every saved template, with the reason, evidence URLs and parent version.
  - **`learning_note`:** inspect/probe outputs, findings and decisions per domain.
  - **`fixture`:** regression pages. Expected field values that every new template version must still produce.
  - **`platform`, `domain_platform`:** platform fingerprints and which domain holds the tested starter template.
  - **`domain`, `run`, `page`, `field`, `spot_check`:** full-domain runs, field states and domain status.
- **`reports/phase4/cc-templates/<domain>.csv`:** per-page export after each run.

## Steps for a new domain

1. **Fingerprint.** `kit.py fingerprint URL` on a few saved pages. If a tested platform matches, copy its starter domain's template, set `"domain"` and `"version": 1`.
2. **Inspect.** `kit.py inspect DOMAIN URL ...` prints where known values (JSON-LD, else stored join.db values) sit in the DOM, as short tag/class paths. Output is stored as a learning note.
3. **Probe.** `kit.py probe DOMAIN 'css' ... --urls ...` checks selectors. Also stored.
4. **Write the template.** Then `apply.py`/`diff.py` on a pilot manifest, or `domain_run.py run DOMAIN --limit 200` once saved.
5. **Lock fixes.** For every defect fixed, add the page as a fixture: `kit.py add-fixture DOMAIN URL FIELD ... --reason '...'`. Expected = current output, so check the value first.
6. **Save.** Bump `"version"`, then `kit.py save-template DOMAIN --reason '...' --evidence URL ...`. It refuses if any fixture fails.
7. **Run.** `domain_run.py run DOMAIN`. It refuses a template that is not saved. Then `domain_run.py status DOMAIN`.
8. **Fix recurring failures.** Fix `not_captured` patterns from the status and CSV, then repeat 5–7.
9. **Done.** The PO sets `done` with `domain_run.py set-status DOMAIN done`.

## Template options (`apply.py`)

Field spec:
- `css`: alternatives, tried in order.
- `take`: one of
  - `text`;
  - `tight` (text without separators, for split spans);
  - `img` (largest URL from img/picture/srcset; `content` for meta);
  - `attr:NAME`.
- `strip`: regex removed from the value.
- `drop`: regex; matching values are skipped.
- `many`: return all values.
- `absent_if_unmatched`: an empty result means the site does not show the field.

Ingredients spec:
- `scope`: container alternatives.
- `rows`, `headings`.
- `prefix`: an amount element joined to the next row.
- `skip`: a regex; matching rows are dropped.
- `skip_groups`: drop rows under matching headings, e.g. equipment.
- `split_br`: split one element into rows at `<br>` or source lines.
- `heading_regex`: a line that is a group heading; group 1 is the name.
- `row_strip`: leading bullets.
- `continuation`: a regex; a matching line is appended to the previous row (a row the site split at a comma).
- `take`.

## Field states (`domain_run.py`)

- `captured`.
- `absent_confirmed`: JSON-LD lacks it, or the template records the site never shows it.
- `absent_no_label`: no label in the page text. This is an inferred absence.
- `not_captured`: the label or JSON-LD shows the field is on the page.

## Rules

- Sources are read-only.
- tastelist (all TLDs) and cookbooks.com are out of scope (PO, 13-OCT).
- Check counts are evidence, not validation; template agreement is not publication approval.
- Template history before 13-OCT 18:49 holds only the final pilot versions. Earlier steps are learning notes (`kit.py history DOMAIN`).
