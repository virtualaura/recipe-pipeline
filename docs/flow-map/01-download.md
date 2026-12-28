# 01 Download

Addresses of recipe pages go in, from the listing pages already read, from refresh and from earlier runs. Saved pages come out, stored compressed in cloud storage and in the local folder `mirror/new/`, and registered in the page table, and every address and every site ends in a named state. It is started by `python -m pipeline run --hours N`, on `state/crawl-new.db`. The PO's own Chrome is started by `python -m pipeline po`, or by `pipeline run --chrome` with `--start`, `--end` or `--interleaved`.

Read from the code, not traced.

## Chart

One address from top to bottom. The dotted lines with a condition are what happens to its whole site. Red boxes are places where it stops. Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["A waiting address of an active site"]) --> B{"Is the address allowed for this site? (process, crawl/a6_fetch.py (14DEC))"}
    B -->|no| BX["Skipped, reason crawl_scope"]:::stop
    B -->|yes| C["The page is fetched without a browser"]
    C --> D{"What does the site answer? (process, crawl/a6_fetch.py (14DEC))"}
    D -->|"404 or 410: page gone"| DX["Failed, not tried again"]:::stop
    D -->|"429 or 503: come back later"| DW["Stays waiting; the try is not counted"]
    D -->|"another failure"| E{"Third failed try?"}
    E -->|no| EW["Stays waiting"]
    E -->|yes| EX["Failed"]:::stop
    D -->|"a page"| F{"02-download-check.md (28DEC): is it a recipe page?"}
    F -->|no| FX["Rejected: only the address and the reason are kept"]:::stop
    F -->|yes| G{"Did another address answer? (saved_address, crawl/a6_fetch.py (14DEC))"}
    G -->|yes| GL["Saved under the address that answered; the asked address is skipped as redirected"]
    G -->|no| GS["Saved under its own address"]
    GL --> U{"Uploaded, and is the copy verified? (_transfer, crawl/a7_upload.py (20OCT))"}
    GS --> U
    U -->|no| UW["Sent again later"]
    U -->|yes| R(["Copy in mirror/new/, page registered in state/phase4.db"])
    D -. "25 answers 429 or 503 in a row" .-> TX["Site paused; no step of this run resumes it"]:::stop
    D -. "more than half of the last 200 answers are bot checks" .-> H["Site goes to the Chrome test (pipeline/migrate.py (05DEC))"]
    H --> I{"Do 3 of 5 pages pass the recipe test? (classify_site, pipeline/headless.py (06DEC))"}
    I -->|yes| J["The site is downloaded in Chrome without a window"]
    I -->|no| K["The site waits for the PO"]
    J -. "bot checks again" .-> K
    K --> L{"Is the site opened in the PO's Chrome? (open_sites, fetch/challenge_sites.py (06DEC))"}
    L -->|no| LX["The site keeps waiting for the PO"]:::stop
    L -->|yes| M["Its waiting pages are downloaded in that Chrome"]
    J --> F
    M --> F
    A -. "address and state" .-> Q1[("state/crawl-new.db, tables urls and domains")]:::db
    GL -.-> Q2[("staging/, one folder per site")]:::db
    GS -.-> Q2
    FX -.-> Q3[("state/crawl-new.db and reports/phase4/capture-rejects-v2.csv")]:::db
    R -. "page" .-> Q4[("cloud storage and mirror/new/")]:::db
    R -. "row" .-> Q5[("state/phase4.db, table page")]:::db
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

Every outcome, also skipped, failed, paused and waiting, is a state in `state/crawl-new.db`.

## Order

1. The run refuses to start when another capture program or another `pipeline run` is writing the same database, or when the list of running programs cannot be read.
2. Sites paused for bot checks are moved to the state `needs_headless`.
3. The upload of saved pages starts and continues next to all later work; pages left by an earlier run go first.
4. With `--chrome --start`, the PO's Chrome opens the waiting sites now.
5. Uploaded pages that an earlier run left unregistered are registered.
6. A cycle starts. When few addresses wait, new ones are added from the listing pages (`state/pages-new.db`).
7. Before that addition, sites with 50 or more refused pages and none kept are stopped.
8. The plain download fetches waiting addresses for at most 5 minutes, without a browser.
9. Each fetched page gets its landing address, then the download check (`docs/flow-map/02-download-check.md` (28DEC)), and is saved or refused.
10. Sites that were paused for bot checks in step 8 are moved to `needs_headless`.
11. Each `needs_headless` site is tested in Chrome without a window, on up to 5 pages.
12. Sites that passed are downloaded in that same Chrome, through the same download check.
13. Every third cycle, uploaded pages are registered.
14. With `--chrome --interleaved`, one batch of the PO's Chrome runs.
15. Steps 6 to 14 repeat until nothing waits, nothing progresses, or a stop rule applies.
16. When time is left, the upload finishes and a last registration runs. With `--chrome --end`, one batch of the PO's Chrome closes the run.

## Rules

### Three hosts are blocked or limited

- `nytimes.com` and `faxo.com` are never downloaded. `cooking.nytimes.com` is allowed. `hindustantimes.com` is downloaded only under `/lifestyle/recipe/`. The test runs when an address is added and again just before it is fetched; a waiting address that is not allowed becomes `skipped`.
- Code: `pipeline/crawl_scope.py:allowed_url:31` (14DEC)
- Ruling: PO 11-DEC-2026: "nytimes.com is not captured. cooking.nytimes.com is the recipe host."
- Example: `https://www.hindustantimes.com/lifestyle/health/a.html` is not allowed, `https://www.hindustantimes.com/lifestyle/recipe/aloo-gobi-101693646647527.html` is (`pipeline/tests/test_crawl_scope.py` (14DEC)).

### New addresses are added only when few are waiting

- Addresses are added when fewer than 2,000 wait for the plain download, or when fewer than 8,000 wait and they are spread over fewer than 32 sites. At most 8,000 are added at a time.
- Code: `pipeline/plain.py:needs_enqueue:55` (08DEC)
- Ruling: no ruling found
- Example: none yet

### Only recipe addresses found on listing pages are added

- An address is taken from `state/pages-new.db` when it is marked as a recipe, is still `queued`, has no saved page, comes from `pages.db`, and was found on a listing page.
- Code: `fetch/queue_s2_batch.py:select_candidates:118` (14DEC)
- Ruling: no ruling found
- Example: `https://a.com/r1`, found on a listing, is taken; `https://a.com/from-recipe`, found on a recipe page, is not (`tests/test_queue_s2_batch.py` (06DEC)).

### Addresses from the listing harvest are held back

- An address whose route reason starts with `listing_harvest` is not added. It stays `queued` and is written to a hold list.
- Code: `fetch/queue_s2_batch.py:accept:184` (14DEC)
- Ruling: PO 04-DEC pure B: "leave `listing_harvest%` rows queued; do not insert."
- Example: none yet

### Some addresses are left out when addresses are added

- Left out, in this order:
  - sites `cookbooks.com`, `177milkstreet.com` and `wsj.com`;
  - addresses outside the blocked or limited hosts above;
  - addresses already in the download database;
  - addresses the old database marks `fetch_error`, `nxdomain`, `unreachable` or `redirect_gone`;
  - addresses that cannot be put in their standard form;
  - addresses that meet a skip rule, such as tag, print, search and video pages (`docs/flow-map/11-refresh.md` (28DEC) lists them);
  - a second copy of an address in the same batch.
- Code: `fetch/queue_s2_batch.py:accept:184` (14DEC)
- Ruling: for the old-database marks: "PO: never fetch again". For the other parts: no ruling found
- Example: `https://cookbooks.com/x` is left out (`tests/test_queue_s2_batch.py` (06DEC)).

### The batch is spread over sites

- Sites are shuffled and give one address each in turn. Each site's share is the batch divided by the number of sites; with 50 or more sites it is at most 200 addresses (three times that number is read, to allow for held addresses).
- Code: `fetch/queue_s2_batch.py:select_candidates:118` (14DEC)
- Ruling: PO 21-OCT spread: "shuffle hosts and round-robin URLs so one site cannot fill the whole enqueue batch"
- Example: none yet

### A site that receives a new address becomes active

- A new site is added as `crawling`. An existing site is set to `crawling`, unless its state is `paused`, `dropped_no_recipe`, `dropped_tld`, `dropped_brand`, `rejected`, `browser`, `needs_headless` or `needs_po`.
- Code: `fetch/queue_s2_batch.py:apply_batch:256` (14DEC)
- Ruling: no ruling found
- Example: none yet

### A site is stopped after 50 refused pages and none kept

- A site in state `crawling`, `paused` or `queued` with at least 50 refused pages and no kept page becomes `dropped_no_recipe`. Its waiting addresses stay in the database and are not fetched. The count runs when addresses are added.
- Code: `fetch/drop_no_recipe_domains.py:candidates:39` (05DEC)
- Ruling: INV-0423, PO 05-DEC: "Drop a site after 50 captured pages with no recipe page"
- Example: none yet

### The plain download takes only active sites

- Only sites in state `crawling` are taken, and not those set to download through Chrome (`headless` or `cdp`). Sites in state `browser` or `seed-run` are fetched only when a command names them.
- Code: `crawl/a6_fetch.py:domain_status_sql:163` (14DEC)
- Ruling: no ruling found
- Example: none yet

### Plain pages are fetched without running their scripts

- With the setting `t1_only: true` in `config.yaml` (14DEC), the plain download reads the page as the server sends it. Text that the page adds later by script is not seen.
- Code: `crawl/a6_fetch.py:run_pass:508` (14DEC)
- Ruling: no ruling found
- Example: a page holding only `<div id="root"></div>` is not loaded again in a browser (`tests/test_fetch_worker.py` (05DEC), `test_t1_only_no_escalation`, with the download check off).

### Sites take turns, 100 addresses at a time

- Sites are shuffled. Each turn takes up to 100 waiting addresses of one site, those with the fewest failed tries first. A site gets another turn while it has work and time is left.
- Code: `crawl/a6_fetch.py:run_domain_pass:434` (14DEC)
- Ruling: PO 21-OCT: "spread across hosts (shuffle)", cited in `run_pass`
- Example: none yet

### Requests to one site are spaced

- Requests to one site are at least 1 second apart. An answer 429 or 503 doubles the wait, up to 30 seconds; 50 good answers in a row shorten it again. A wait asked for by the site is followed, up to 30 seconds. A site whose wait is over 5 seconds gives its place to another site.
- Code: `crawl/politeness.py:record_response:65` (26JUL)
- Ruling: no ruling found
- Example: none yet

### The page is read in the character set it declares

- The server's declared character set is used first, then the one named in the page, then UTF-8. `iso-8859-1` is read as Windows-1252. When UTF-8 does not fit, Windows-1252 is used. Characters that still cannot be read are replaced by a mark, not dropped.
- Code: `crawl/fetch.py:decode_html:153` (06DEC)
- Ruling: PO 5-NOV: "The page as text, decoded by the character set it declares"
- Example: `½ cup of Brown Sugar` on a page declaring `iso-8859-1` keeps its `½` (`tests/test_fetch_charset.py` (05NOV)).

### A page is stored under the address that answered

- A change of only `http`/`https`, `www.` or a final slash counts as the same page. Any other landing address is a different page: the page is stored under the landing address, and the asked address becomes `skipped` with the reason `redirected`. A landing address that was already uploaded keeps its state.
- Code: `crawl/a6_fetch.py:saved_address:58` (14DEC), `crawl/a6_fetch.py:_save_under_landed:257` (14DEC)
- Ruling: no ruling found
- Example: `https://www.epicurious.com/old` landing on `https://www.epicurious.com/recipes/food/views/pie` is stored under the second address (`tests/test_a6_saved_address.py` (23OCT)).

### The answer decides the state of the address

- A page with an answer below 400 goes to the download check: kept becomes `fetched`, refused becomes `rejected`.
- 404 or 410 becomes `failed` at once, with the reason `gone`.
- 429 or 503 leaves the address `pending`, and the try is not counted.
- Any other failure counts one try. After 3 tries the address becomes `failed`; before that it stays `pending`.
- Code: `crawl/a6_fetch.py:process:331` (14DEC)
- Ruling: no ruling found
- Example: three addresses answering "gone" become `failed` (`pipeline/tests/test_pipeline_fetch.py` (05DEC), `test_gone_pages_fail`).

### A refused page is not saved and not fetched again

- Nothing of the page is stored. The address stays as `rejected`, with the reason and the language, and a line is added to the refusal list.
- Code: `crawl/a6_fetch.py:process:331` (14DEC)
- Ruling: no ruling found
- Example: 2 shop pages out of 8 pages become `rejected`, the other 6 `fetched` (`pipeline/tests/test_pipeline_fetch.py` (05DEC), `test_downloads_headless_sites_only`).

### A site that mostly answers with bot checks is paused

- The last 200 answers of a site are kept. With at least 20 seen and more than half of them 401 or 403, the site becomes `paused`.
- Code: `crawl/a6_fetch.py:_challenge_check:320` (14DEC)
- Ruling: no ruling found
- Example: 11 of 20 answers with 403 pause the site, 10 of 20 do not (`tests/test_fetch_worker.py` (05DEC)).

### A site that only says "come back later" is paused

- After 25 answers 429 or 503 in a row, the site becomes `paused`. Any other answer starts the count again. No step of this run resumes such a site.
- Code: `crawl/a6_fetch.py:_throttle_check:305` (14DEC)
- Ruling: for the missing resume step, PO 06-DEC in `pipeline/README.md` (14DEC): "the cooldown step for throttle-paused sites (on hold)". For the 25: no ruling found
- Example: `test_endless_503_pauses_the_domain` in `tests/test_fetch_worker.py` (05DEC).

### Only sites paused for bot checks go to the Chrome test

- The latest pause reason decides. A bot-check pause moves the site to `needs_headless`. A "come back later" pause, an upload pause, or no recorded reason leaves it `paused`.
- Code: `pipeline/migrate.py:plan:31` (05DEC)
- Ruling: no ruling found
- Example: a site paused first for "come back later" and then for bot checks is moved; the reverse order is not (`pipeline/tests/test_pipeline_migrate.py` (05DEC)).

### Chrome loads a page without images, styles or other sites' content

- Chrome without a window loads the page and blocks images, media, fonts, styles and every request to another site. A script that comes from another site therefore does not run.
- Code: `crawl/fetch.py:block_heavy:224` (06DEC), `pipeline/browser.py:render:61` (06DEC)
- Ruling: no ruling found
- Example: none yet

### A bot-check page is recognised by its title

- The title is compared with: `just a moment`, `attention required`, `access denied`, `verify`, `verifying`, `security check`, `checking your browser`, `please wait`, `one moment`, `ddos`, `captcha`, `are you a robot`, `human`. A page with such a title is a bot-check page, unless it passes the recipe test. Chrome waits up to 5 seconds for the check to go away; after that the page counts as a failed try.
- Code: `pipeline/browser.py:is_check_page:27` (06DEC)
- Ruling: no ruling found
- Example: `Just a moment...` is a check page; `Humane bacon, verified` on a recipe page is not (`pipeline/tests/test_pipeline_headless.py` (05DEC)).

### A site passes the Chrome test with 3 recipe pages out of 5

- Up to 5 waiting addresses are loaded. With 3 or more passing the recipe test, the site becomes `crawling` through Chrome. With fewer it becomes `needs_po`, printed as "to PO review". When Chrome closes during the test, the site stays as it was.
- Code: `pipeline/headless.py:classify_site:53` (06DEC)
- Ruling: PO 05-DEC: "3 of 5"
- Example: 3 of 5 passes, 2 of 5 does not (`pipeline/tests/test_pipeline_headless.py` (05DEC), `test_three_of_five`).

### A site with fewer than 3 waiting addresses needs all of them to pass

- With 1 or 2 addresses, every loaded page must pass the recipe test.
- Code: `pipeline/headless.py:needed:29` (06DEC)
- Ruling: `pipeline/README.md` (14DEC), Known gaps: "PO ruled 06-DEC: kept as is"
- Example: `two.com` with 2 of 2 passes, `two-bad.com` with 1 of 2 does not (`pipeline/tests/test_pipeline_headless.py` (05DEC)).

### A Chrome site that turns to bot checks goes to the PO

- During the Chrome download the same measure applies: more than half of the last 200 answers, at least 20 seen. A check page still showing also counts. The site then becomes `needs_po`, not `paused`.
- Code: `pipeline/fetch.py:_challenge_check:50` (05DEC)
- Ruling: no ruling found
- Example: `cf.com` with 40 addresses goes to `needs_po` after 20 check pages; all 40 stay `pending` (`pipeline/tests/test_pipeline_fetch.py` (05DEC)).

### A closed browser is not counted against a page

- When Chrome closes or crashes, the download stops and the address stays as it was.
- Code: `crawl/a6_fetch.py:browser_closed:130` (14DEC)
- Ruling: no ruling found
- Example: `test_browser_closed_stops_and_leaves_rows` in `pipeline/tests/test_pipeline_fetch.py` (05DEC).

### The PO's Chrome gets the waiting sites with most addresses first

- Sites in state `needs_po` with waiting addresses are offered, 20 per batch, largest first. `spinneys.com` is never offered.
- Code: `pipeline/po.py:needs_po_sites:21` (05DEC)
- Ruling: PO 05-DEC: "spinneys.com, a shop catalogue answering 403"
- Example: `big.com` with 7 waiting comes before `small.com` with 2; `spinneys.com` is left out (`pipeline/tests/test_pipeline_po.py` (06DEC)).

### A site counts as opened when its own page shows

- The tab must show the site's own host, with a title that holds none of the bot-check words and is not just the address, twice in a row. Enter also accepts the site, `s` skips it, `q` stops. Without an answer within 300 seconds the site is skipped. An opened site becomes `browser`; a skipped one stays `needs_po`.
- Code: `fetch/challenge_sites.py:passed_check:160` (06DEC), `fetch/challenge_sites.py:open_sites:192` (06DEC)
- Ruling: no ruling found
- Example: none yet

### Every waiting page of an opened site is downloaded

- The same Chrome downloads the opened sites until no address waits, through the same download check. A time limit applies only when it is given, or when the run's own time ends.
- Code: `fetch/challenge_sites.py:batch:243` (06DEC)
- Ruling: PO 05-DEC: "capture ALL of a site"
- Example: none yet

### A page counts as uploaded only after its copy is verified

- The saved page is sent to cloud storage under `new/<site>/`, with a checksum. When it matches, the address becomes `uploaded` and the local copy moves to `mirror/new/<site>/`, where registration, templates and the raw flag open it. If that move fails, the local copy is deleted and the page is only in cloud storage. Otherwise the address stays `fetched` and is sent again later. A missing local copy is recorded, never marked as uploaded.
- Code: `crawl/a7_upload.py:_transfer:256` (20OCT), `crawl/a7_upload.py:_commit_transfer:330` (20OCT), `crawl/a7_upload.py:_retire:314` (20OCT)
- Ruling: no ruling found
- Example: `test_crc_mismatch_keeps_local_and_status` in `tests/test_upload.py` (19SEP).

### Downloads pause when too many pages wait for upload

- With more than 20 GB waiting, every `crawling` site becomes `paused`. At 16 GB or less, the sites paused for this reason become `crawling` again. The size is measured after every 500 uploads.
- Code: `crawl/a7_upload.py:enforce_backpressure:398` (20OCT)
- Ruling: no ruling found
- Example: `test_backpressure_pauses_then_resumes` in `tests/test_upload.py` (19SEP).

### Every uploaded page is registered

- Each uploaded page without a row in the page table (`state/phase4.db`, `page`) gets one. The row records which recipe markup the page holds: `jsonld`, `microdata`, `plugin-only` or `none`. No page is refused at this point.
- Code: `pipeline/register.py:to_register:35` (09DEC), `phase4/markup_census.py:scan:120` (05DEC)
- Ruling: no ruling found
- Example: none yet

### Stop rules leave addresses waiting

- The run stops at the given hours, under 15 GB of free disk, when nothing waits, when a cycle makes no progress, when Chrome closes, after 5 failed cycles in a row, or on a stop signal. Work in progress gets 60 seconds. Addresses not reached stay `pending`.
- Code: `pipeline/run.py:should_stop:220` (08DEC), `pipeline/run.py:run_ship1:194` (08DEC)
- Ruling: no ruling found
- Example: `test_stop_leaves_rows_pending` in `pipeline/tests/test_pipeline_fetch.py` (05DEC).

### A site that causes program errors leaves the plain pass

- After an error the site waits 60 seconds; after 3 errors in a row it leaves that pass. A pass in which no address gets an answer for 10 minutes ends.
- Code: `crawl/a6_fetch.py:run_pass:508` (14DEC)
- Ruling: no ruling found
- Example: `test_domain_leaves_run_after_error_limit_and_run_ends` in `tests/test_h28.py` (20OCT).

### A Chrome-test move happens only from the expected state

- A site is moved only when it is still in the state the step started from, so a state set by the PO in the meantime is kept. Each move is logged.
- Code: `pipeline/states.py:move:49` (06DEC)
- Ruling: no ruling found
- Example: a site set to `paused` before the test ends stays `paused` (`pipeline/tests/test_pipeline_headless.py` (05DEC), `test_only_needs_headless_sites_are_moved`).

## Points to check

- A page that needs its scripts to show the recipe is refused by the plain download as holding no recipe. Only sites paused for bot checks reach the Chrome test, so such a page is not tried in Chrome.
- The bot-check title test runs only in Chrome without a window. In the plain download and in the PO's Chrome, a bot-check page that answers with a normal code goes to the download check and can be refused as "not a recipe", which is final.
- Comments in `pipeline/fetch.py` (05DEC) and `fetch/challenge_sites.py` (06DEC) count 429 as a bot-check answer. In `process`, 429 is classed as "come back later" and never counts towards the bot-check pause.
- A page refused only for its language counts towards the 50 refused pages of "no recipe page".
- The landing address of a redirect gets the download check but not the skip rules for tag, search or video pages.
- When a landing address is outside the allowed hosts and not yet known, the code reads a record that does not exist. From reading, not run: this raises an error, the asked address stays `pending`, and the site error rule applies.
- The reason a page was kept is written on the asked address, not on the landing address.
- The enqueue leaves out sites in state `dropped_no_recipe` and `rejected`. `pipeline/drop_tld.py` (14DEC) says enqueue also skips `dropped_tld`; the code still adds waiting addresses to such a site, without making it active.
- `closed` is not among the states protected at enqueue, so a `closed` site that receives an address becomes `crawling`. `pipeline/README.md` (14DEC) describes `closed` as set by the PO only.
- The per-site patterns in `config.yaml` (14DEC) (`domain_rules`) are applied by refresh, not at enqueue.
- `robots.txt` is read by refresh, for sitemap addresses only. No code found in `crawl/`, `fetch/` or `pipeline/` reads its access rules or its requested delay.

## Files read and written

- Read: `state/crawl-new.db`, `state/pages-new.db`, `state/legacy-join.db`, `state/phase4.db`, `config.yaml` (14DEC).
- Written, databases: `state/crawl-new.db`, `state/pages-new.db` (addresses marked `enqueued`), `state/phase4.db` (table `page`).
- Written, pages: `staging/<site>/`, then `mirror/new/<site>/` and cloud storage `new/<site>/`.
- Written, lists in `reports/phase4/`:
  - `capture-rejects-v2.csv`: refused pages;
  - `capture-holds-v2.csv`: addresses held at enqueue;
  - `capture-yield-v2.csv`: one line per cycle;
  - `drop-no-recipe-domains.csv`: stopped sites;
  - `pipeline-headless-classify.csv`: Chrome test results;
  - `pipeline-needs-po.csv` and `challenge-sites-runs.csv`: the PO's Chrome;
  - `pipeline-ship1-status.log`: status lines;
  - `page-scan-<date>.md`: registration totals.
