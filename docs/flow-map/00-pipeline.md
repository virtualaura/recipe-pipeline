# The pipeline, from addresses to the online database

One chart of the whole flow. Each box is one step in a plain sentence, with its file in brackets. Rounded boxes are data. Red boxes are places where a site, a page or a recipe stops.

Built from the code, and for the steps from "load" to "raw flag" also from the example run of 21 addresses on 27 December 2026. The rules of each step are in the numbered files of this folder.

```mermaid
flowchart TD
    A(["New sites and page addresses"]) --> R["Register: the addresses are entered in the crawl list (pipeline/register.py)"]
    R --> D["Download: each page is fetched and saved (pipeline/run.py, pipeline/fetch.py)"]
    D --> DX["Stops: page not fetched, or site waiting for the PO"]:::stop
    D --> S(["Saved pages: mirror/"])
    S --> C["Download check: is the saved page a real recipe page (pipeline/content_floor.py)"]
    C --> CX["Stops: page kept out"]:::stop
    C --> T["Templates learn: where on the page of this site each field stands (pipeline/templates.py)"]
    T --> TA["Templates apply: the fields of every page are read (pipeline/templates.py)"]
    TA --> TX["Stops: page marked not pushable, with a reason"]:::stop
    TA --> P(["pushable-pages.csv and the template results database"])
    P --> L["Load: recipe fields and printed lines, first amount reading, language (phase5/loader_v2.py)"]
    L --> LX["Stops: address skipped, with a reason, in load_skip"]:::stop
    L --> LE{"Is the recipe labelled English?"}
    LE -->|no| M
    LE -->|yes| K["Capture: the food of each printed line is looked up in the master lists (CC__capture_v3_15.py)"]
    K --> LO["Leftover pass: lines still unknown are read once more (leftover_pass_v15.py)"]
    LO --> W["Line writer: amount read again, one record per line (ingredient_json_write_v15.py)"]
    W --> WX["Run stops: a check of the line records failed, nothing is stored"]:::stop
    W --> F["Raw flag: is the dish raw (pipeline/raw_flag.py)"]
    F --> M["Merge: new and changed recipes are stored in one go (pipeline/records.py)"]
    M --> DB(["state/phase5.db"])
    DB --> RV["Review files: foods and lines for the PO to decide (pipeline/records.py, with --review-files)"]
    RV --> MA(["input/masters/not-main/: TIES, TO-CLASSIFY, LEFTOVERS, UNCLEAR, HEADINGS"])
    DB --> U["Push: ready recipes are sent (phase5/push_supabase.py)"]
    U --> UX["Held: recipe stays local, with a reason"]:::stop
    U --> ON(["Online database"])
    D -. "later" .-> RE["Refresh: known sites are looked at again for new or changed pages (pipeline/refresh.py)"]
    RE -.-> D
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

## The steps, what they read and what they write

- **Register and download** (`python -m pipeline register`, `python -m pipeline run`). Details: `docs/flow-map/10-download.md`.
  - Reads the address lists and `state/crawl-new.db`.
  - Writes the saved pages in `mirror/` and the state of each address in `state/crawl-new.db`.
- **Download check**. Details: `docs/flow-map/11-download-check.md`.
  - Reads the saved page.
  - Writes the verdict on the page in the crawl database.
- **Templates** (`python -m pipeline templates learn`, `python -m pipeline templates apply`). Details: `docs/flow-map/07-templates.md`.
  - Reads the saved pages.
  - Writes one template per site, the field values of every page in the template results database, and the list `reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv`.
- **Records** (`python -m pipeline records`). One command runs the next six steps on work copies and then merges.
  - The addresses are cut into at most 8 parts of 3,500 addresses, more per part when there are over 28,000. All spellings of one address stay in one part.
  - **Load.** Details: `docs/flow-map/01-load.md`. Reads `pushable-pages.csv`, the template results, `state/phase4.db`, `verify.db`, `join.db`, `state/recipes.db` and the word lists in `input/food-lists/`. Writes `load/recipes.db` in the work folder.
  - **Capture.** Details: `docs/flow-map/02-capture.md`. Reads that work database, `input/masters/`, `input/masters/mapped/` and the lists in `input/masters/helper-files/`. Writes `capture/lines.jsonl` and `input/masters/helper-files/NON-LATIN.csv`.
  - **Leftover pass.** Details: `docs/flow-map/03-leftover.md`. Reads the capture result, the master lists and `input/masters/not-main/UNCLEAR.csv`. Writes `leftover/lines.jsonl`.
  - **Line writer.** Details: `docs/flow-map/04-line-writer.md`. Reads the leftover result, `UNITS.csv` and the master lists. Writes the line records into the work database, after a check run without writing.
  - **Raw flag.** Details: `docs/flow-map/05-raw-flag.md`. Reads the line records, the saved page for the method text, and the `IS-RAW-` lists in `input/masters/helper-files/`. Writes `is_raw` into the work database.
  - **Merge.** Reads the work databases. Writes `state/phase5.db`.
- **Review files** (`python -m pipeline records` with `--review-files`). Details: `docs/flow-map/09-review-files.md`. Reads the leftover results of every part. Writes the lists in `input/masters/not-main/`.
- **Push** (`python -m phase5.push_loop`). Details: `docs/flow-map/06-push.md`. Reads `state/phase5.db`. Writes to the online database and records what was sent.
- **Refresh** (`python -m pipeline refresh`). Details: `docs/flow-map/12-refresh.md`.

Helper functions used by several steps are in `docs/flow-map/08-shared-helpers.md`. The 28 example lines, step by step, are in `docs/flow-map/examples.md`.

## Where a recipe can stop after the templates

- **Not pushable**: the template step gave the page a fail reason.
- **Skipped by the loader**, with the reason in the table `load_skip`: site or address on the rejected list; not pushable; the address was not fetched in the last address check; the address leads to another one; the address was left out when spellings were compared; another spelling of the address is already loaded; no template result for the page; address not read by the loader. `phase5/loader_v2.py:read_pages:225`, `pipeline/records.py:record_dropped:116`
- **Not English**: the recipe is stored with its language, but its lines are not read for foods, it gets no raw flag, and it is held at the push. `pipeline/records.py:one_part:132`
- **The whole run stops** when a check of the line records fails, or when the merge finds an address twice or a recipe without its processing row. Nothing is stored then. `pipeline/records.py:one_part:132`, `pipeline/records.py:merge:156`
- **Held at the push** (`phase5/push_supabase.py:ready:171`), the first reason that applies:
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
- Code: `pipeline/records.py:merge:156`
- Ruling: no ruling found
- Example: none; the example run was a dry run and merged nothing.

### 2. A language decided earlier by review is kept

- When the stored recipe is labelled as another language than English, that label replaces the one the loader gave.
- Code: `pipeline/records.py:reviewed_languages:104`
- Ruling: "The language rulings kept in state/phase5.db (9 and 26 Nov)" (docstring)
- Example: none in the example run
