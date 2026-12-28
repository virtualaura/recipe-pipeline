# The pipeline, from addresses to the online database

One chart of the whole flow. Each box is one step: first the file of this folder that describes it, then a plain sentence, then the code file in brackets. Rounded boxes are data. Red boxes are places where a site, a page or a recipe stops. Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

Built from the code, and for the steps from "load" to "raw flag" also from the example run of 21 addresses on 27 December 2026. The files of this folder are numbered in the order of the flow. Refresh (11) leads back to the download (01). The shared helpers (12) are not a step.

The date after a file name is the day that file was last changed, before or after the copy of 21 December. A file without a date is not in git here, mostly data that runs rewrite.

```mermaid
flowchart TD
    A(["Addresses of recipe pages, from listing pages already read, from refresh and from earlier runs"]) --> D
    D["01-download.md (28DEC)<br/>Download: each page is fetched (pipeline/run.py (08DEC), crawl/a6_fetch.py (14DEC), pipeline/fetch.py (05DEC))"]
    D --> DX["Stops: page not fetched, or site waiting for the PO"]:::stop
    D --> C["02-download-check.md (28DEC)<br/>Download check: is the fetched page a recipe page (crawl/recipe_gate.py (04NOV))"]
    C --> CX["Stops: page refused, only its address and the reason are kept"]:::stop
    C --> UP["01-download.md (28DEC)<br/>Upload: the kept page goes to cloud storage, its local copy to mirror/ (crawl/a7_upload.py (20OCT))"]
    UP --> S(["Saved pages: mirror/"])
    S --> R["01-download.md (28DEC)<br/>Register: each saved page is entered in the page table of state/phase4.db (pipeline/register.py (09DEC))"]
    R --> T["03-templates.md (28DEC)<br/>Templates learn: where on the page of this site each field stands (pipeline/templates_cmd.py (13DEC))"]
    T --> TA["03-templates.md (28DEC)<br/>Templates apply: the fields of every page are read (pipeline/templates_cmd.py (13DEC))"]
    TA --> TX["Stops: page marked not pushable, with a reason"]:::stop
    TA --> P(["/reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv and the template results database /state/cc-templates.db"])
    P --> L["04-load.md (27DEC)<br/>Load: recipe fields and printed lines, first amount reading, language (phase5/loader_v2.py (26NOV))"]
    L --> LX["Stops: address skipped, with a reason, in load_skip"]:::stop
    L --> LE{"04-load.md (27DEC)<br/>Is the recipe labelled English?"}
    LE -->|no| M
    LE -->|yes| K["05-capture.md (27DEC)<br/>Capture: the food of each printed line is looked up in the master lists (CC__capture_v3_15.py (14DEC))"]
    K --> LO["06-leftover.md (27DEC)<br/>Leftover pass: lines still unknown are read once more (leftover_pass_v15.py (14DEC))"]
    LO --> W["07-line-writer.md (27DEC)<br/>Line writer: amount read again, one record per line (ingredient_json_write_v15.py (19DEC))"]
    W --> WX["Run stops: a check of the line records failed, nothing is stored"]:::stop
    W --> F["08-raw-flag.md (27DEC)<br/>Raw flag: is the dish raw (pipeline/raw_flag.py (21DEC))"]
    F --> M["00-pipeline.md (28DEC), merge rules<br/>Merge: new and changed recipes are stored in one go (pipeline/records.py (26DEC))"]
    M --> DB(["state/phase5.db"])
    DB --> RV["09-review-files.md (28DEC)<br/>Review files: foods and lines for the PO to decide (pipeline/records.py (26DEC), with --review-files)"]
    RV --> MA(["input/masters/not-main/: TIES, TO-CLASSIFY, LEFTOVERS, UNCLEAR, HEADINGS"])
    DB --> U["10-push.md (28DEC)<br/>Push: ready recipes are sent (phase5/push_supabase.py (19DEC))"]
    U --> UX["Held: recipe stays local, with a reason"]:::stop
    U --> ON(["Online database"])
    R -. "later" .-> RE["11-refresh.md (28DEC)<br/>Refresh: known sites are looked at again for new page addresses (pipeline/refresh.py (14DEC))"]
    RE -. "new addresses" .-> A
    D -. "state of each address" .-> Q1[("state/crawl-new.db")]:::db
    R -. "one row per page" .-> Q2[("state/phase4.db, table page")]:::db
    T -. "templates" .-> Q3[("state/cc-templates.db, table template_version")]:::db
    TA -. "values and checks" .-> Q4[("state/cc-templates.db, tables field and page")]:::db
    L -. "work copy" .-> Q5[("load/recipes.db in the work folder")]:::db
    K -.-> Q6[("capture/lines.jsonl in the work folder")]:::db
    LO -.-> Q7[("leftover/lines.jsonl in the work folder")]:::db
    W -. "column ingredients" .-> Q5
    F -. "column is_raw" .-> Q5
    U -. "what was sent" .-> Q8[("state/phase5.db, tables pushed and push_dead")]:::db
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

## The steps, what they read and what they write

- **01 Download** (`python -m pipeline run`). Details: `docs/flow-map/01-download.md` (28DEC).
  - Reads the address lists and `state/crawl-new.db`.
  - Writes the saved pages in `mirror/` and the state of each address in `state/crawl-new.db`.  PO: why is anything ever being written to `mirror/`? What is the current purpose of that DB? How did it get to have this role? `mirror/` is not referenced at all in the [download.md](http://download.md) file...
    - **Answer, 27 December.** `mirror/` is a folder of saved pages, not a database.
    - Purpose today: four steps open the pages there: register (`phase4/markup_census.py` (05DEC)), templates learn (`phase4/cc-headless/tool.py` (19OCT)), templates apply (`phase4/cc-templates/domain_run.py` (03NOV)) and the raw flag (`is-raw-cleanup-16DEC2026/is_raw_v4_methods.py` (16DEC)).
    - How it got this role: until 19 September the local copy was deleted after the upload to cloud storage. Since commit `a9b1e216c` of that day in `recipe-global-database` it is moved to `mirror/` instead (`crawl/a7_upload.py:_retire:314` (20OCT)). On 23 September the older pages were pulled back from cloud storage, PO: "we need to download the gsc for ALL of the not-downloaded recipes mapping to what we have in join" (`PRODUCTIZATION-phase3-19SEPT2026.md` in that repository).
    - `docs/flow-map/01-download.md` (28DEC) had it only as "the mirror folder" and in its last list. It is now named in the introduction and in the upload rule.
  - After the check, uploads each kept page and registers it in `state/phase4.db`.
- **02 Download check**, called by the download for every fetched page, before the page is saved. Details: `docs/flow-map/02-download-check.md` (28DEC).
  - Reads the fetched page.
  - Gives the answer, kept or refused, that the download writes in `state/crawl-new.db`.
- **03 Templates** (`python -m pipeline templates learn`, `python -m pipeline templates apply`). Details: `docs/flow-map/03-templates.md` (28DEC).
  - Reads the saved pages.
  - Writes one template per site, the field values of every page in the template results database, and the list `reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv`.
- **04 to 08, Records** (`python -m pipeline records`). One command runs the next six steps on work copies and then merges.
  - The addresses are cut into at most 8 parts of 3,500 addresses, more per part when there are over 28,000. All spellings of one address stay in one part.
  - **04 Load.** Details: `docs/flow-map/04-load.md` (27DEC). Reads `pushable-pages.csv`, the template results, `state/phase4.db`, `verify.db`, `join.db`, `state/recipes.db` and the word lists in `input/food-lists/`. Writes `load/recipes.db` in the work folder.
  - **05 Capture.** Details: `docs/flow-map/05-capture.md` (27DEC). Reads that work database, `input/masters/`, `input/masters/mapped/` and the lists in `input/masters/helper-files/`. Writes `capture/lines.jsonl` and `input/masters/helper-files/NON-LATIN.csv`.
  - **06 Leftover pass.** Details: `docs/flow-map/06-leftover.md` (27DEC). Reads the capture result, the master lists and `input/masters/not-main/UNCLEAR.csv` (20DEC). Writes `leftover/lines.jsonl`.
  - **07 Line writer.** Details: `docs/flow-map/07-line-writer.md` (27DEC). Reads the leftover result, `UNITS.csv` (13DEC) and the master lists. Writes the line records into the work database, after a check run without writing.
  - **08 Raw flag.** Details: `docs/flow-map/08-raw-flag.md` (27DEC). Reads the line records, the saved page for the method text, and the `IS-RAW-` lists in `input/masters/helper-files/`. Writes `is_raw` into the work database.
  - **Merge.** Reads the work databases. Writes `state/phase5.db`.
- **09 Review files** (`python -m pipeline records` with `--review-files`). Details: `docs/flow-map/09-review-files.md` (28DEC). Reads the leftover results of every part. Writes the lists in `input/masters/not-main/`.
- **10 Push** (`python -m phase5.push_loop`). Details: `docs/flow-map/10-push.md` (28DEC). Reads `state/phase5.db`. Writes to the online database and records what was sent.
- **11 Refresh** (`python -m pipeline refresh`). Details: `docs/flow-map/11-refresh.md` (28DEC).

Helper functions used by several steps are in `docs/flow-map/12-shared-helpers.md` (27DEC). The 28 example lines, step by step, are in `docs/flow-map/examples.md` (27DEC).

## Where the data is stored

- **Addresses and sites**: `state/crawl-new.db`, tables `urls` and `domains`.
- **Saved pages**: cloud storage and `mirror/`.
- **One row per page, with its JSON-LD values**: `state/phase4.db`, table `page`.
- **Templates**: `phase4/cc-templates/templates/`, one file per site; every version in `state/cc-templates.db`, table `template_version`.
- **Values read from each page**: `state/cc-templates.db`, table `field`, one row per page and field; the checks in table `page`.
- **Work copies of a run**: `load/recipes.db`, `capture/lines.jsonl` and `leftover/lines.jsonl` in the work folder.
- **Finished recipes**: `state/phase5.db`, table `recipes`. The ingredient lines are JSON in its column `ingredients` (keys: `docs/flow-map/07-line-writer.md` (27DEC)). Table `recipe_processing` holds how each value was found, `load_skip` the skipped addresses.
- **What was sent**: `state/phase5.db`, tables `pushed` and `push_dead`; online, `public.recipes` and `public.recipe_processing`.

## Where a recipe can stop after the templates

- **Not pushable**: the template step gave the page a fail reason.
- **Skipped by the loader**, with the reason in the table `load_skip`: site or address on the rejected list; not pushable; the address was not fetched in the last address check; the address leads to another one; the address was left out when spellings were compared; another spelling of the address is already loaded; no template result for the page; address not read by the loader. `phase5/loader_v2.py:read_pages:225` (26NOV), `pipeline/records.py:record_dropped:116` (26DEC)
- **Not English**: the recipe is stored with its language, but its lines are not read for foods, it gets no raw flag, and it is held at the push. `pipeline/records.py:one_part:132` (26DEC)
- **The whole run stops** when a check of the line records fails, or when the merge finds an address twice or a recipe without its processing row. Nothing is stored then. `pipeline/records.py:one_part:132` (26DEC), `pipeline/records.py:merge:156` (26DEC)
- **Held at the push** (`phase5/push_supabase.py:ready:171` (19DEC)), the first reason that applies:
  - empty ingredient list;
  - name, a printed line or a food empty once non-Latin letters are removed;
  - language is not English;
  - lines not yet valued;
  - more than 30% of the lines are headings;
  - at least one line is not approved.

In the example run 19 of the 21 recipes were ready and 2 were held: one because its name was empty after the strip, one because of its headings (`work/flow-map/examples/ready.csv`).

## Merge rules

### 1. A stored recipe is replaced only when a value differs

- A new address is inserted. A known address is updated when at least one value other than the run's own dates differs; it keeps its id and the date it was added. Otherwise it is left as it is.
- Code: `pipeline/records.py:merge:156` (26DEC)
- Ruling: no ruling found
- Example: none; the example run was a dry run and merged nothing.

### 2. A language decided earlier by review is kept

- When the stored recipe is labelled as another language than English, that label replaces the one the loader gave.
- Code: `pipeline/records.py:reviewed_languages:104` (26DEC)
- Ruling: "The language rulings kept in state/phase5.db (9 and 26 Nov)" (docstring)
- Example: none in the example run
- PO: we did work on language identification at the recipe level in December. Where is that work? 
