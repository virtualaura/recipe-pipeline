# recipe-pipeline v0

One repository from web address to finished recipe. It holds the v15 pipeline of `recipe-global-database`, copied without a change in behaviour. The databases in `state/` are its own copies; the old repositories are not opened.

## Commands, in the order of the path

Run from this folder. `status` and `--help` change nothing.

1. **Find new addresses.** `venv/bin/python -m pipeline refresh --hours H`: reads the site maps of the reviewed sites in `state/crawl-new.db`.
2. **Download and upload.** `venv/bin/python -m pipeline run --hours H`: downloads pages, keeps recipe pages, uploads them to the bucket folder `new/`, keeps a copy in `mirror/new/`, and registers them in `state/phase4.db`.
3. **Learn new sites.** `venv/bin/python -m pipeline templates learn --count N`: Claude sessions write a template per site. Uses the weekly allowance.
4. **Apply templates.** `venv/bin/python -m pipeline templates apply --hours H`: reads the pages of known sites with their template into `state/cc-templates.db`.
5. **Push list.** `/usr/bin/python3 phase4/cc-headless/category_report.py`: which pages are good enough to become a recipe.
6. **Make recipes.** `venv/bin/python -m pipeline records --new`: load, read foods and amounts, write the line JSON, set the raw flag, and merge into `state/phase5.db`. Also `--domains`, `--urls FILE`, `--all`; `--dry` merges nothing; `--review-files` rewrites the review lists in `input/masters/not-main/`, for a run on all recipes.
   Reject a site: `venv/bin/python -m tools.reject_domains.server`, then open `http://127.0.0.1:8765`. It also deletes the site's files in the bucket.
7. **Push.** First `venv/bin/python tools/pre_push_check.py` (read-only: tables, columns, counts), then `venv/bin/python -m phase5.push_loop`: sends ready recipes. Needs a Supabase address, which is not in this copy.

## Databases in `state/`

- `crawl-new.db`: the reviewed sites and every address found on them, with its state.
- `pages-new.db`: addresses found earlier that still wait for a turn.
- `phase4.db`: one row per saved page (table `page`).
- `cc-templates.db`: templates, their runs, and every value they read.
- `phase5.db`: the recipes, and the record of what was pushed.
- `recipes.db`: approved food phrases for the loader's amount reader. A 6 MB extract of the old 5.5 GB file.
- `legacy-join.db`, `legacy-verify.db`: source name, publication date and address check of recipes from the first collections. Extracts of `join.db` and `verify.db`.
- `legacy-hygiene.db`: old addresses that must not be downloaded again.
- `discovery.db`: the judgement per site from the first web search. The search for new addresses reads its recipe paths.
- `crawl.db`, `pages.db`: the first download round. Only the reject page uses them, to find and delete a site's files in the bucket.
- `seed-bar.db`: progress of reading site maps for seed sites.

## Checks

- `tools/run_tests.sh` runs all tests, with the old repositories blocked.
- `tools/full_check.py OUT --merge`: rebuilds every recipe and compares it with the stored one, line by line.
- `tools/isolated.sb`: runs a command with the old repositories blocked: `sandbox-exec -f tools/isolated.sb …`.
- `tools/old_code_check.py`: runs the original code and this code on the recipes a rebuild changed.
- `tools/trace/` and `tools/trace_report.py`: with `TRACE_FILES=DIR PYTHONPATH=tools/trace` a run notes every file it looks for and does not find. Many steps skip a missing file without a message, so this is run after each change of files.
- `tools/manifest.py OLD_REPO`: which files equal the old repository. `docs/port/manifest.csv` holds the result.

## Set up on this computer

`python3.13 -m venv venv && venv/bin/pip install -r requirements.txt`. The template steps use `/usr/bin/python3` with `beautifulsoup4==4.12.3` and `lxml==6.0.2`, because seven templates hold a pattern that Python 3.11 and later refuse. 

Not in git, so a new clone needs them from this computer:

- `state/` (the databases), `mirror/` (the saved pages), `secrets/gcs-key.json`;
- `input/lid.176.bin`, the public fastText language model (131 MB; GitHub accepts files up to 100 MB);
- `reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv`, the push list (147 MB), written again by the push list step.
