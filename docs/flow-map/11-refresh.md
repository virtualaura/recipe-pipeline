# 11 Refresh

The sites already on the download list go in. New page addresses come out, waiting for the download, with a date for each site's next check. No page is downloaded here. It is started by `python -m pipeline refresh --hours H`. Four other commands are covered here because they add or leave out addresses or sites: `pipeline refresh migrate-done`, `pipeline refresh drop-tld`, `pipeline legacy-hygiene` and `pipeline harvest-redirects`.

Read from the code, not traced.

## Chart

One site, then each address its sitemaps list. The four other commands are not in the chart. Red boxes are places where it stops. Green cylinders show where the data is stored; a dotted line leads from a step to its storage.

```mermaid
flowchart TD
    A(["One site of the download list"]) --> B{"Is its state one that is checked? (due_rows, pipeline/refresh.py (14DEC))"}
    B -->|no| X["Not checked"]:::stop
    B -->|yes| C{"Blocked site, fewer than 50 registered pages, or listed as dead? (due_rows, pipeline/refresh.py (14DEC))"}
    C -->|yes| X
    C -->|no| D{"Has its waiting time passed? (is_due, pipeline/refresh.py (14DEC))"}
    D -->|no| X
    D -->|yes| E["Its sitemaps are read (check_one, pipeline/refresh.py (14DEC))"]
    E --> F{"Was the check finished?"}
    F -->|no| FX["Nothing is written; the site stays due"]:::stop
    F -->|yes| G["Each listed address, in its standard form"]
    G --> H{"A page of this site, and no skip rule applies? (keep_reason, pipeline/refresh.py (14DEC))"}
    H -->|no| L["Address left out"]:::stop
    H -->|yes| I{"In the known recipe folders, when these are used? (scope, pipeline/refresh.py (14DEC))"}
    I -->|no| L
    I -->|yes| J{"Already held, or on the never-fetch list? (record, pipeline/refresh.py (14DEC))"}
    J -->|yes| L
    J -->|no| K{"Is there room under the site's ceiling? (site_ceiling, pipeline/crawl_scope.py (14DEC))"}
    K -->|no| KX["Address not added; the site is paused for the PO"]:::stop
    K -->|yes| N(["Added as waiting for the download"])
    F -->|yes| T{"A confirmed new recipe since the previous check? (after_check, pipeline/refresh.py (14DEC))"}
    T -->|yes| TY["The check date is written; the waiting time stays"]
    T -->|no| TN["The check date is written; the next check comes later"]
    A -. "read from" .-> Q1[("state/crawl-new.db, table domains")]:::db
    J -. "looked up in" .-> Q2[("state/phase4.db, state/pages-new.db, state/crawl-new.db, state/legacy-hygiene.db")]:::db
    N -.-> Q3[("state/crawl-new.db, table urls")]:::db
    TY -.-> Q1
    TN -.-> Q1
    KX -.-> Q1
    classDef db fill:#e4f0e6,stroke:#3b7a4b,color:#16381f
    classDef stop fill:#fbe3e0,stroke:#b3392b,color:#5c1a12
```

## Order

1. The run refuses to start without a number of hours, without the page counts, or next to another refresh on the same database.
2. The sites that are due are selected, and the richest go first.
3. For each site, the sitemap addresses are read from `robots.txt`, or two standard places are tried.
4. The sitemaps are read, including the sitemaps they point to.
5. Every listed address is put in its standard form.
6. Addresses that cannot be a recipe page of this site are left out.
7. Addresses outside the site's recipe folders are left out, when such folders are known.
8. Addresses already held, or marked never to be fetched, are left out.
9. The rest are added as `pending`, up to the site's ceiling.
10. The check date is written and the time to the next check is set.
11. Later, when `pipeline run` registers pages, sites with a confirmed new recipe are checked more often.

The other commands run on their own:

1. `legacy-hygiene` copies the never-fetch list and the dead sites from the old databases.
2. `harvest-redirects` adds the new addresses of recipes that moved.
3. `drop-tld` marks sites to leave out by the ending or the pattern of their name.
4. `migrate-done` returns sites in the retired state `done` to `crawling`.

## Rules

### Some site states are never checked

- Not checked: `closed`, `rejected`, `dropped_no_recipe`, `dropped_tld`, `dropped_brand`, `queued`, `enumerating` and `done`. All other states are checked, including `paused`, `browser` and `needs_po`.
- Code: `pipeline/refresh.py:due_rows:229` (14DEC)
- Ruling: for `closed` and `rejected`: "PO-set". For the others: no ruling found
- Example: `closed.com`, `rej.com`, `queued.com` and `old.com` (`done`) are not due; `br.com` (`browser`) and `np.com` (`needs_po`) are (`pipeline/tests/test_pipeline_ship6.py` (09DEC), `test_due_selection`).

### Blocked, small and dead sites are not checked

- Left out are `nytimes.com` and `faxo.com`, then sites with fewer than 50 registered pages (`docs/flow-map/02-download-check.md` (28DEC)), then sites listed as dead in `state/legacy-hygiene.db`.
- Code: `pipeline/refresh.py:due_rows:229` (14DEC), `pipeline/refresh.py:legacy_dead_hosts:221` (14DEC)
- Ruling: blocked sites, PO 11-DEC-2026; 50 pages, "Ship 6b, PO 09-DEC". For dead sites: no ruling found
- Example: `deadhost.com` is not due (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### A site is due when its waiting time has passed

- A site never checked is due at once. An active site is due after its own number of days, 7 to start with. A dormant site is due after 90 days.
- Code: `pipeline/refresh.py:is_due:206` (14DEC)
- Ruling: no ruling found for the numbers
- Example: with 7 days, a site checked 8 days ago is due and one checked 3 days ago is not (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### The richest sites go first

- Due sites are ordered by number of registered pages, then never checked or longest ago, then by name.
- Code: `pipeline/refresh.py:due_rows:229` (14DEC)
- Ruling: PO 09-DEC, cited for the content floor part: "Due sites run richest first"
- Example: `rich.com` (120 pages), then `split.com` (60), then `edge.com` (50) (`pipeline/tests/test_pipeline_ship6b.py` (09DEC)).

### Sitemaps are found through robots.txt, else in two places

- The `Sitemap:` lines are read from `robots.txt` on the site and on its `www.` form. With none, `/sitemap_index.xml` and `/sitemap.xml` are tried. The pages of the site itself are not searched for links.
- Code: `fetch/seed_sitemap.py:sitemap_start:312` (14DEC)
- Ruling: no ruling found
- Example: none yet

### Only page entries of a sitemap are read

- The address of each page entry is read; addresses of images and videos inside an entry are not. A sitemap that points to other sitemaps is followed, on the same host only. A sitemap that cannot be read is noted and passed over.
- Code: `fetch/seed_sitemap.py:parse_sitemap:115` (14DEC), `fetch/seed_sitemap.py:collect_locs:148` (14DEC)
- Ruling: no ruling found
- Example: none yet

### Every address is put in one standard form

- The scheme and host are written in small letters and the path keeps its capitals. Double slashes, the final slash, the part after `#` and the standard port are removed. Everything after `?` is removed, except `p` and `page_id` when their value is a number. `http` and `https` stay different.
- Code: `crawl/canonicalize.py:canonicalize:118` (28JUL)
- Ruling: for `p` and `page_id`, `tests/test_canonicalize.py` (28JUL): "old-style WordPress numeric permalinks address a real distinct page (PO 25-JUL)". For the rest: no ruling found
- Example: `https://example.com/recipes/pie?utm_source=x&id=42` becomes `https://example.com/recipes/pie` (`tests/test_canonicalize.py` (28JUL)).

### Addresses that are not pages of this site are left out

- Left out, in this order:
  - an address that is not complete;
  - another host, where only the site and its `www.` form count as the same;
  - an address outside the blocked or limited hosts (`docs/flow-map/01-download.md` (28DEC));
  - a file ending in `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.svg`, `.pdf`, `.zip`, `.css`, `.js`, `.xml`, `.mp4` or `.mp3`;
  - the home page;
  - an address that meets a skip rule (next).
- Code: `pipeline/refresh.py:keep_reason:312` (14DEC)
- Ruling: limited hosts, PO 11-DEC-2026. For the others: no ruling found
- Example: `https://site.com/photo.jpg`, `https://other.com/recipe`, `https://site.com/` and `https://site.com/tag/soup/` are left out (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### Skip rules leave out page types that hold no recipe

- An address is left out when its path has:
  - `/tag/`, `/print`, `/feed`, `/wp-json`, `/search`, `/author/`, or ends in `/amp`;
  - a folder for video, watch, episode, podcast, player, webinar, photo, gallery, slideshow or `tv`;
  - a download ending such as `.pdf`, `.zip`, `.iso`, `.mp3` or `.epub`;
  - `/plugins/` or `/system/`;
  - one of the characters `` ` | < > { } [ ] ^ \ * ; ``, an `=`, or a second web address inside it;
  - round brackets with a number in them;
  - `/page/` with a number above 10.
- The words must be whole folders: `/tvorog` and `/feedback-cake` are kept.
- Code: `crawl/canonicalize.py:skip:152` (28JUL)
- Ruling: `/plugins/` and `/system/`, "Set by PO 25-JUL"; brackets, "PO 25-JUL". For the others: no ruling found
- Example: `https://example.com/recipes/dish-(2)` is left out; `.../1996-Krispy-kreme-donut-(doughnut)-recipe` is kept (`tests/test_canonicalize.py` (28JUL)).

### Three sites have their own patterns

- `importfood.com`: addresses with `/component/yoorecipe/` or `/recipes/<folder>/recipe/` are left out as copies of the same recipe. `nytimes.com` and `hindustantimes.com`: the limits of the blocked hosts are repeated.
- Code: `pipeline/refresh.py:_rules:291` (14DEC)
- Ruling: `nytimes.com` and `hindustantimes.com`, "PO 11-DEC" in `config.yaml` (14DEC). For `importfood.com`: no ruling found
- Example: `config.yaml` (14DEC) records 20,369 addresses of the first kind and 70,609 of the second.

### Known recipe folders limit a site

- When the first study of a site recorded recipe folders, only addresses in those folders are kept. The folder must be the first or second one, after any language folders, and its last part may be longer than the recorded one. When this would leave out a one-folder address with a hyphen, such as a dish name, the limit is not used for that site at all.
- Code: `pipeline/refresh.py:scope:331` (14DEC), `crawl/a5_enumerate.py:under_prefixes:103` (14DEC), `crawl/a5_enumerate.py:prefixes_block_hyphenated_posts:89` (14DEC)
- Ruling: "The rule set by the PO: the prefix must be the first or second directory, where any number of LOCALE segments may come first" (no date in the code)
- Example: with `/recipes/`, `https://s.com/recipes/a` is kept and `https://s.com/news/b` is not; `https://t.com/lemon-bars/` removes the limit for its site (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### An address already held is not added again

- An address is held when it is in the page table (`state/phase4.db`), in `state/pages-new.db` for that site, or in the download database in any state, including refused and failed. In the first two, `http`/`https`, `www.` and a final slash make no difference.
- Code: `pipeline/refresh.py:record:383` (14DEC), `pipeline/refresh.py:site_keys:352` (14DEC)
- Ruling: no ruling found
- Example: `https://site.com/in-pages-new` is not added because `https://site.com/in-pages-new/` is held (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### An address on the never-fetch list is not added

- The list is `do_not_chase_url` in `state/legacy-hygiene.db`. When that file is missing, refresh goes on without it.
- Code: `pipeline/refresh.py:do_not_chase:362` (14DEC)
- Ruling: "PO: never fetch again", cited in `pipeline/harvest.py` (14DEC)
- Example: `https://site.com/dead`, marked `nxdomain`, is not added (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### A site stops at its ceiling and is paused

- A site can have 5,000 waiting addresses, or 50,000 for the sites listed in `config.yaml` (14DEC). What does not fit is not added. The site then becomes `paused` with a note "PAUSED for PO review", unless it is rejected, closed or dropped.
- Code: `pipeline/crawl_scope.py:site_ceiling:46` (14DEC), `pipeline/refresh.py:record:383` (14DEC)
- Ruling: for the listed sites, `config.yaml` (14DEC): "ruled a genuine recipe site on 17-AUG-2026" and "PO 17-SEP: reviewed ... and kept". For the 5,000: no ruling found
- Example: `sunset.com` has 50,000 ("~7k recipes", `config.yaml` (14DEC)).

### Addresses from a first check are marked apart

- Addresses found at the first check of a site are marked `refresh:sitemap:first`, those of later checks `refresh:sitemap`. Only the second kind can show that the site publishes new recipes.
- Code: `pipeline/refresh.py:record:383` (14DEC)
- Ruling: PO rule 6, cited in the module: "the partial-crawl backlog"
- Example: `https://site.com/new-recipe` gets the first mark, `https://site.com/brand-new` the second (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### A finished check counts, whatever it found

- The check date is written also when no sitemap was found or it could not be read. The site then waits for its next turn.
- Code: `pipeline/refresh.py:record:383` (14DEC)
- Ruling: PO rule 4, cited in the module: "set when a sitemap check of the site finishes, whatever it found"
- Example: `nositemap.com` is counted as checked, with the next check in 10 days (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### An unfinished check writes nothing

- When the time ends or a stop is asked, no new site starts and sites being read are abandoned. A site that gives an error is passed over. In both cases the site stays due.
- Code: `pipeline/refresh.py:check_one:374` (14DEC), `pipeline/refresh.py:run:544` (14DEC)
- Ruling: no ruling found
- Example: `test_hours_stop_abandons_inflight_and_starts_no_new_site` in `pipeline/tests/test_pipeline_ship6.py` (09DEC).

### Without a new recipe, a site is checked less often

- The steps are 1, 2, 5, 7, 10 and 14 days. After a check with no confirmed new recipe since the previous one, the site moves one step up. At 14 days, such a check makes it dormant. New addresses alone do not count as new recipes.
- Code: `pipeline/refresh.py:after_check:180` (14DEC)
- Ruling: `pipeline/README.md` (14DEC), #609, PO 09-DEC: "rule 3 wins. After a check, if no scan-confirmed new recipe landed since the previous check, lengthen one step"
- Example: `quiet.com` goes 10 days, 14 days, dormant (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### A confirmed new recipe brings a site back sooner

- A recipe is confirmed when an address from a later check was uploaded and registered with recipe markup (`jsonld`, `microdata` or `plugin-only`). The site becomes active and moves one step down, at most once per registration.
- Code: `pipeline/refresh.py:confirm_new_recipes:461` (14DEC)
- Ruling: PO rule 5, cited in the module: "set only by confirm_new_recipes (below), never by a check"
- Example: `a.com` is confirmed by `https://a.com/later`; `b.com` is not, its page has no recipe markup (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### `migrate-done`: a finished site becomes active again

- Every site in state `done` becomes `crawling`, with a check every 7 days. Its download method is kept.
- Code: `pipeline/refresh.py:migrate_done:154` (14DEC)
- Ruling: PO rule 1, cited in the module: "`done` is retired"
- Example: `southernliving.com` goes from `done` to `crawling` (`pipeline/tests/test_pipeline_ship6.py` (09DEC)).

### `legacy-hygiene`: the never-fetch list

- Every address marked `fetch_error`, `nxdomain`, `unreachable` or `redirect_gone` in the old databases is put on the list. When both old databases have the address, the mark of the first (`legacy-join.db`) is used.
- Code: `pipeline/hygiene.py:plan:82` (21DEC)
- Ruling: "PO: never fetch again", cited in `pipeline/harvest.py` (14DEC)
- Example: `https://dead.com/a`, marked `nxdomain`, is on the list (`pipeline/tests/test_pipeline_ship4.py` (28DEC)).

### `legacy-hygiene`: the dead sites

- A site is listed when either old database gives it a state other than `live` or `responding`. An empty state also lists it.
- Code: `pipeline/hygiene.py:plan:82` (21DEC)
- Ruling: no ruling found
- Example: `dead.com`, `gone.com` and `nul.com` (empty state) are listed (`pipeline/tests/test_pipeline_ship4.py` (28DEC)).

### `legacy-hygiene`: old addresses not yet held

- Addresses the old database found but that are held nowhere are written to a table for review. None is added to the download.
- Code: `pipeline/hygiene.py:plan:82` (21DEC)
- Ruling: no ruling found
- Example: `https://s.com/1` is listed; `https://s.com/held` is not (`pipeline/tests/test_pipeline_ship4.py` (28DEC)).

### `harvest-redirects`: moved English recipes are taken

- Taken are the landing addresses of redirects marked English, with the action `re-capture at the landed address` or `landed page: new recipe candidate`. Two spellings of the same address count once.
- Code: `pipeline/harvest.py:plan:64` (14DEC)
- Ruling: "O5, PO 07-DEC"
- Example: `https://new.com/r1` is taken; the French `https://new.com/fr` and the `none: recipe gone` row are not (`pipeline/tests/test_pipeline_ship4.py` (28DEC)).

### `harvest-redirects`: which landing addresses are left out

- Left out, in this order: blocked or limited hosts, `cookbooks.com`, rejected sites, addresses already in the recipes, the page table or the download database, the never-fetch list, addresses with no standard form, and repeats.
- Code: `pipeline/harvest.py:plan:64` (14DEC)
- Ruling: never-fetch list, "PO: never fetch again"; limited hosts, PO 11-DEC-2026. For the others: no ruling found
- Example: `https://cookbooks.com/z` and `https://bad.com/z` (a rejected site) are left out (`pipeline/tests/test_pipeline_ship4.py` (28DEC)).

### `harvest-redirects`: a redirect with no action is only listed

- A redirect that the old database knows but the redirect table does not is printed as `unclassified` and never added.
- Code: `pipeline/harvest.py:unclassified:55` (14DEC)
- Ruling: no ruling found
- Example: `https://old.com/r9` to `https://new.com/r9` (`pipeline/tests/test_pipeline_ship4.py` (28DEC)).

### `harvest-redirects`: a waiting site is activated

- `--apply` adds the addresses as `pending`. An existing site in state `queued` becomes `crawling`; other states are kept. A new site is added as `queued`. Without the never-fetch list, `--apply` refuses.
- Code: `pipeline/harvest.py:apply:130` (14DEC)
- Ruling: PO 07-DEC, #598: "these are all active, live recipes that we need to capture"
- Example: `new.com` goes from `queued` to `crawling`; `fresh.com` is added as `queued` (`pipeline/tests/test_pipeline_ship4.py` (28DEC)).

### `drop-tld`: six name patterns leave a site out

- A site is left out when its name has a part starting `xn--`, starts with `x-`, `biocoop-` or `oceanspray.`, is `blog.` followed by at least two more parts, or is `demo.typo3.org`. This comes before every other test of `drop-tld`.
- Code: `pipeline/drop_tld.py:pattern:49` (14DEC)
- Ruling: no ruling found
- Example: `blog.kitchen.com` is left out with 150 pages; `blog.com` is kept (`pipeline/tests/test_pipeline_ship6c.py` (14DEC)).

### `drop-tld`: `.com` and European country endings are kept

- Kept endings: `com`, `uk`, `de`, `fr`, `it`, `es`, `nl`, `be`, `at`, `ch`, `se`, `no`, `dk`, `fi`, `pl`, `ie`, `pt`, `cz`, `hu`, `ro`, `gr`, `sk`, `si`, `hr`, `lt`, `lv`, `ee`, `lu`, `is`. Only the last part of the name is read.
- Code: `pipeline/drop_tld.py:tld_ok:54` (14DEC)
- Ruling: no ruling found
- Example: `bbc.co.uk` is kept; `a.net`, `a.eu`, `a.ca` and `a.com.au` are not on the list (`pipeline/tests/test_pipeline_ship6c.py` (14DEC)).

### `drop-tld`: a site kept by the content floor stays

- A site with another ending is kept when the latest `drop-tail` list says `keep`. Every other site is left out. Without that list, or with no `keep` in it, the command refuses.
- Code: `pipeline/drop_tld.py:decide:70` (14DEC), `pipeline/drop_tld.py:grandfathered:58` (14DEC)
- Ruling: no ruling found
- Example: `goodblog.net` is kept that way; `junk.net` and `maple.ca` are left out (`pipeline/tests/test_pipeline_ship6c.py` (14DEC)).

### `drop-tld`: a site is marked, not deleted

- `--apply` sets the site to `dropped_tld` with the reason in its notes. The site and its addresses stay in the database.
- Code: `pipeline/drop_tld.py:flag_dropped:112` (14DEC)
- Ruling: PO 10-DEC: "--apply soft-flags drops as domains.status=dropped_tld"
- Example: 9 of 16 test sites are marked and no row is deleted (`pipeline/tests/test_pipeline_ship6c.py` (14DEC)).

## Points to check

- The home page rule reads only the path. An address such as `https://example.com/?p=123`, which the standard form keeps as a page of its own, is left out by refresh as the home page.
- The file's heading says a check never changes a site's state. The ceiling rule sets the site to `paused`, also from `browser` or `needs_po`.
- A site paused by the ceiling for PO review can leave that state without a review. `pipeline run` looks only at the latest pause for bot checks, slow answers or upload; when an older bot-check pause is found, the site moves to the Chrome test.
- A site whose sitemaps could not be read, for example because access was refused, is handled as a site with nothing new and moves one step up.
- `177milkstreet.com` and `wsj.com` are left out when addresses are added from listing pages, but not by refresh or by `harvest-redirects`. `cookbooks.com` is not left out by refresh.
- An empty state in an old database makes a site "dead", and refresh then never checks it.
- `harvest-redirects` does not apply the skip rules, the file endings or the home page rule to landing addresses.
- `harvest-redirects` compares a rejected site by its exact name. `common/reject_domains.py` (21DEC) says a rejected site also covers its subdomains.
- A new site added by `harvest-redirects` stays `queued`. In `crawl/`, `fetch/` and `pipeline/`, the only other step found that activates a `queued` site is the one adding addresses from listing pages.
- `drop-tld --apply` also overwrites the states `rejected` and `closed` with `dropped_tld`.
- The help text of `drop-tld --apply` says "delete"; the code marks and deletes nothing.
- `drop-tld` uses the latest `drop-tail` list. Each `drop-tail` run rewrites that list, so the kept sites can change with it.

## Files read and written

- Read by refresh: `state/crawl-new.db`, `state/phase4.db`, `state/pages-new.db`, `state/legacy-hygiene.db`, `state/discovery.db` (recipe folders), `config.yaml` (14DEC), and the sitemaps of the sites over the network.
- Written by refresh: `state/crawl-new.db` (new addresses, check dates), `reports/phase4/pipeline-refresh.log`. With `--dry-run` the sitemaps are read and the database is not changed.
- `legacy-hygiene`: reads `state/legacy-join.db`, `state/legacy-verify.db`, `state/phase5.db`, `state/phase4.db` and `state/crawl-new.db`; with `--apply` writes `state/legacy-hygiene.db`.
- `harvest-redirects`: reads the same held databases, `state/legacy-verify.db`, `state/legacy-hygiene.db` and `input/rejected-domains.csv` (14DEC); with `--apply` writes `state/crawl-new.db`.
- `drop-tld`: reads `state/crawl-new.db`, `state/phase4.db` and `reports/phase4/pipeline-refresh-drop-tail.csv`; writes `reports/phase4/pipeline-refresh-drop-tld.csv`, and with `--apply` the site states in `state/crawl-new.db`.
