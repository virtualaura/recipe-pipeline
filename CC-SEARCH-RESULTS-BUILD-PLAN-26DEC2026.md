# Search results side tool: build plan

Written 26 December 2026 from `/Users/laura/GitHub-mini2025/recipe-pipeline/CC-PROMPT-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md`. Backlog item: #662. The tool described here does not exist yet.

All relative paths are under `/Users/laura/GitHub-mini2025/recipe-pipeline`. In this plan, a "kept address" is an `http` or `https` link on a saved page that is not Google's.

## 1. Start

The build chat starts in `/Users/laura/GitHub-mini2025/recipe-pipeline`. It writes no code before the PO go to write the tool (part 4).

- It reads, in this order:
  - this plan;
  - `CLAUDE.md` (23DEC);
  - `docs/CC-CLAUDE-MD-AND-MEMORY-REVIEW-23DEC2026.md` (23DEC);
  - `tools/search_results_inspect.py`, the source of the counts in this plan. The method the extractor follows is part 6. Where the two differ, part 6 holds.
- It records the start state with `git status -sb`, `git log --oneline -5` and `ls -la search-results`.
- It compares the folder with part 5. If a file was added or removed, or `work/search-results-inspect/` is absent, it runs the inspect script again and uses the new counts. That folder is not in git, so it exists only on the computer where the script ran.

State when this plan was corrected (26 December 2026), from the first two commands: branch `main`, 10 commits ahead of `origin/main`, last commit `1e487f0`. The build chat records the state it finds.

## 2. Rules

**Scope.**

- The work is a side tool. It stays outside the pipeline steps. No pipeline step, `state/`, `input/masters/` or corpus command is touched.
- `/Users/laura/GitHub-mini2025/recipe-global-database` is read only, except for backlog writes through `tools/backlog_sync.py` there.
- No network. A picture that is not in the save stays missing.
- No research statistics, no rank column, no filter for recipe-looking pages.

**Input.**

- The input is a Google results page saved from Safari as a Web Archive (`.webarchive`), after the results and thumbnails have loaded. HTML-only saves are out of scope.
- One file is one Google results page. The PO may scroll before saving, so a file can hold more links than the first screen.
- The query is read from the Google address inside the file, not from the file name.

**What is kept.**

- Every non-Google address on the page is kept, including recipe sites, social and video.
- Google's own links are dropped: `google.` hosts, `gstatic.com`, `googleusercontent`, `about.google`.

**Output.**

- Everything is written under `search-results/`: one CSV for the whole folder, and the thumbnails.
- The CSV columns are: query, source file, URL, title, thumbnail file.

**Code and evidence.**

- One current file per program, without a version in its name.
- Every script is saved and named in part 7, with how to run it.
- Every count given to the PO comes from a script that writes a CSV.
- A commit is made only when the PO asks.

## 3. Goal and acceptance

The goal is one CSV the PO can open, listing the non-Google links of every saved page, with the title and thumbnail Google showed.

Acceptance is one command, run after the extractor:

```
venv/bin/python -I tools/search_results_check.py
```

It reads the saves again, without importing the extractor, prints one line per check, and exits 1 when any fails. The checks:

- **The CSV exists** and has exactly the five columns, in order.
- **Every row is real.** The source file exists. The URL is `http` or `https`, is not Google's, and equals the address of a link in that source file after the address cleaning of part 6.
- **Nothing is missing.** Every kept address of every saved page, after that cleaning, has a row.
- **No repeats.** No two rows share source file and URL.
- **Every named thumbnail exists** on disk, is a picture of at least 60 pixels on its shorter side, and has the content its name states.
- **No picture is lost.** The number of rows with a thumbnail is at least the inspect count for the same folder: the "all three" line of `work/search-results-inspect/merges.csv`, column "rows with a picture". Today's inspect figure, for the 11 files of 26 December, is 420. Extra pictures pass. PO, 26 December 2026: keep the 3 extra YouTube pictures; the check fails only when pictures are missing.
  - The check first compares the file names and sizes in `pages.csv` with the folder. If they differ, or the CSVs are absent, the check fails and names the inspect command to run.
  - The inspect script reads `search-results/` only. For any other folder, such as a test folder, this line is printed as not checked.

The second-run check compares checksums from before and after a repeated run. `diff` prints nothing when the run changed nothing:

```
find search-results -type f \( -name '*.csv' -o -path 'search-results/thumbnails/*' \) -print0 | sort -z | xargs -0 shasum > work/before.txt
venv/bin/python -I tools/search_results.py
find search-results -type f \( -name '*.csv' -o -path 'search-results/thumbnails/*' \) -print0 | sort -z | xargs -0 shasum > work/after.txt
diff work/before.txt work/after.txt
```

## 4. Open decisions and goes

The three decisions below were answered by the PO on 26 December 2026. The two goes were given the same day.

1. **Addresses that differ only by one part.** PO answer: yes, merge all three. Such addresses share one row per page, and the part is removed from the URL written in the CSV. With none merged, the 11 files give 595 rows. With all three merged, they give 548. Source: `work/search-results-inspect/merges.csv`.
   - YouTube time stamp (`&t=45`): 595 rows become 555. Google lists the chapters of one video as separate links, with titles such as "From 45 seconds, Sear the beef. 2 of 4."
   - `srsltid=`, which appears on 5 addresses: 595 rows become 591. In 4 of the 5 cases the same address without it is on the same page. That Google adds this tag is an inference from its name and from those pairs. A visit to the site would settle it, and no fetch is part of this work.
   - Page section (`#h-skinny-thighs`): 595 rows become 592. All 3 are sections of one recipe page.
2. **Files kept out of git.** PO answer: yes; the lines were added to `.gitignore` (23DEC) on 26 December 2026. The lines are in part 7. The saved pages total 414 MB.
3. **Non-English rows.** PO answer: yes, the CSV keeps them. The prompt keeps every non-Google address, and `CLAUDE.md` (23DEC) says files shown to the PO hold English recipes only. The search "salade composée" returns French pages. They stay in the CSV; only the validation sample of part 9 is limited to English.

Goes, both given. PO, in the Cursor chat of 26 December 2026: "yes, ok to write the tool, and to run it on the saved Google pages." Source: `CC-PROMPT-SEARCH-RESULTS-BUILD-26DEC2026.md`.

- **Go to write the tool: yes.** It covers the extractor, the check script and the tests.
- **Go to run it on the saved pages: yes.** The run writes the CSV and the thumbnails into `search-results/`. It is not a corpus run and not a network fetch. It changes no saved page.

## 5. What is there today

Source: `tools/search_results_inspect.py`, run on 26 December 2026. It wrote `pages.csv`, `links.csv`, `sizes.csv` and `merges.csv` in `work/search-results-inspect/`. Counts below are before any merging. The query is shown as the CSV will hold it; `pages.csv` keeps the no-break space at the end of both "curry tofu" queries.

`search-results/` holds 11 `.webarchive` files, 413,833,047 bytes together. It holds no CSV, no extractor and no thumbnail folder.

- `Aubergine with Sauce - Google Search.webarchive`: 43.1 MB, query "Aubergine with Sauce", 60 kept addresses, 44 with a picture.
- `Salata Falahiyeh - Google Search.webarchive`: 51.6 MB, query "Salata Falahiyeh", 51 kept addresses, 41 with a picture.
- `broccoli stir fry - Google Search.webarchive`: 36.3 MB, query "broccoli stir fry", 73 kept addresses, 47 with a picture.
- `curry tofu  - Google Search.webarchive`: 33.4 MB, query "curry tofu", 26 kept addresses, 10 with a picture.
- `curry tofu  - Google Search2.webarchive`: 35.2 MB, query "curry tofu", 59 kept addresses, 44 with a picture.
- `lentil prosciutto sweet potato stew - Google Search.webarchive`: 22.7 MB, same query, 22 kept addresses, 21 with a picture.
- `ottolenghi-inspired recipes - Google Search.webarchive`: 50.8 MB, same query, 58 kept addresses, 34 with a picture.
- `pan seared salmon with mustard cream sauce - Google Search.webarchive`: 29.0 MB, same query, 43 kept addresses, 41 with a picture.
- `salade composée - Google Search.webarchive`: 41.9 MB, same query, 67 kept addresses, 53 with a picture.
- `seared chiken bearst with mushrooms - Google Search.webarchive`: 37.0 MB, same query with the spelling as typed, 88 kept addresses, 44 with a picture.
- `shrimp diavolo - Google Search.webarchive`: 33.0 MB, query "shrimp diavolo", 48 kept addresses, 48 with a picture.

Totals: 595 kept addresses, of which 154 are social or video.

- **Pictures:** 427 addresses have one in the save. For 114, the page names a picture that is not in the save. For 54, no picture was found.
- **Titles:** 592 addresses have one. The other 3 are YouTube links whose titled twin carries a time stamp; merging time stamps leaves no row without a title.
- **Two saves of one query:** all 26 addresses of the first "curry tofu" save are also in the second.

Findings that shape the method:

- **No redirect wrappers.** No link points to Google's `/url?` redirect. The wrapper sits in a separate `data-sb` attribute, and the link itself holds the real address. `pages.csv` counts 1 wrapped address that is not also a link, on the broccoli page. Its value is `https://` with nothing after it (re-read of `data-sb` on that file), so no address is lost.
- **Ads.** 4 links go through Google's `/aclk` ad address, on the broccoli and shrimp pages. Their `adurl` field is empty in the one opened in full.
- **Text highlights.** 25 links end in `#:~:text=`, a browser instruction to highlight a sentence on the same page.
- **Embedded frames.** The only non-Google-host links found there are 3 entries of Google's own app menu (YouTube, YouTube Music, Blogger), in 10 of the 11 files.

## 6. Extract method

The method uses the structure of the page, not Google's class names, which look machine-made. The extractor follows this part. The inspect script supplies the counts, taken before merging, and differs from this part in three places: it keeps the no-break space in the query, does not put chapter labels last, and takes the full text of a heading.

**Reading a file.**

- `plistlib` reads the Web Archive. `WebMainResource` holds the page; `WebSubresources` holds the separate pictures.
- Embedded frames (`WebSubframeArchives`) are not read, for the reason in part 5.
- `lxml`, already in `requirements.txt` (14JUL), parses the page.

**Query.** The `q` value of the main address, decoded. A no-break space becomes a space, and outer spaces are removed. Both "curry tofu" saves then carry the query "curry tofu". This is the spelling in the CSV the PO opens.

**URL.**

- Every `<a href>` with an `http` or `https` address and a non-Google host is kept. A link that starts with `/` is Google's own, so `/search` and `/aclk` links are dropped by the same rule.
- The host test is on the host name only, so a recipe site whose path contains "google" stays.
- The `#:~:text=` ending is removed: it is a highlight, not another page.
- The three merges of part 4 are applied here, by removing:
  - the `t` value from the query part of a `youtube.com` or `youtu.be` address;
  - the `srsltid` value from the query part of any address;
  - everything from `#` onwards.
  - The other values, and their order, stay as they are.
- One page gives one row per URL, however many times the page links to it: 1,148 links give 595 rows, and 548 after the merges.
- Two saves of one query each keep their own rows. The source file column tells them apart.
- Row order is source file name, then first appearance on the page.

**Title.** The title is chosen once per CSV row, after the merges, over all links on the page that became that row. Links whose address carried a removed part count the same as the others. The first of these that gives text is used; within one step, the first on the page, except where step 3 says otherwise.

1. A heading inside the link (`h3` or `role="heading"`): its first piece of text. 436 addresses before merging.
2. The text named by the first name in the link's `aria-labelledby`: 38 addresses.
3. The link's `aria-label`: 97 addresses. A label with ", Video, watch on …" is preferred, with that ending removed; otherwise the longest label is used.
4. The first piece of text inside the link: 21 addresses.
5. A chapter label. Text of the form "From 45 seconds, Sear the beef. 2 of 4." (or minutes, or hours) is skipped in steps 1 to 4 and used only here, as written.

If none gives text, the title cell is empty.

What this gives on today's saves:

- **Merged rows.** Of the 548 merged rows, 8 have more than one title among their addresses (`links.csv`, grouped by source file and cleaned URL). All 8 have a heading, so step 1 decides. The chicken page row gets "Pan Seared Chicken Mushroom Recipe", not the section text "Skinny thighs". No row needs step 5.
- **Headings with channel and date.** Some YouTube and Facebook headings hold title, site, channel and date as separate pieces of text. `links.csv` shows them glued: "Seared Chicken Breast with MushroomsYouTube · Lidia BastianichSep 25, 2020". The first piece alone is the title, "Seared Chicken Breast with Mushrooms", and that is what the CSV holds. No other heading in a kept link has more than one piece (re-read of the markup of the 11 files).

Known limits:

- Google cuts some long titles with "...", and the CSV shows them as cut.
- In at least one row the only label is the site name ("Trois fois par jour").
- If Google later splits a plain title into several pieces, for example to put one word in bold, step 1 would keep only the first piece.

**Thumbnail.**

- First choice: a picture inside a link to that URL. This covers 391 addresses.
- Second choice: a picture in the link's card. The card is the largest block around the link that holds no other kept address and no ad link. This covers 36 more.
- The picture is read from the `data:image` text in the page, or from `WebSubresources` by its address.
- A picture counts only when its shorter side is at least 60 pixels. This leaves out site icons: in `sizes.csv` no icon is above 32 pixels, and no picture lies between 32 and 61.
- When several qualify, the one with the largest area is used.
- Checked by eye: 4 of the 36 card pictures were opened, and all 4 fit their title. The 391 pictures inside links were not opened; part 9 covers a sample.

**Writing a thumbnail.**

- The bytes are written unchanged. The file name is the first 16 characters of the SHA-256 of the content, plus `.jpg`, `.webp`, `.png` or `.gif` according to the content. Today's saves hold GIF only as 1 by 1 placeholders (`sizes.csv`); a GIF of 60 pixels or more in a later save is written as `.gif` like any other thumbnail. A picture of any other kind is not used, and is named in the output.
- The same picture used by two rows is stored once. The 427 addresses use 416 different pictures, 3.5 MB together.
- The CSV cell holds the path relative to `search-results/`, for example `thumbnails/0123456789abcdef.jpg`.

**Missing thumbnail.** The cell is empty. The 114 pictures that are named but not in the save were looked up by both addresses the page gives (`data-src` and Google's `google.ldi` list), and none is in the save. Scrolling further before saving may load more: the second "curry tofu" save has 44 pictures where the first has 10. That scrolling is the cause is an inference; the test is two saves of one page, one scrolled and one not.

**Second run.**

- Each run rebuilds the CSV from all `.webarchive` files in the folder, so rows never repeat. A saved page that leaves the folder leaves the CSV.
- The CSV is written to a temporary file and then renamed, so a failed run leaves the earlier CSV in place.
- A file that cannot be read, or whose address is not a Google search, is named in the output. The run then exits 1 and does not replace the CSV.
- The tool deletes nothing. Thumbnails no row uses any more are listed in the output; deleting them needs a PO go.

## 7. Files and commands

**Exists now.**

- `tools/search_results_inspect.py` is the read-only inspect behind this plan. It writes only to `work/search-results-inspect/`, which is not in git. It is not the extractor, and the build does not change it.

```
venv/bin/python -I tools/search_results_inspect.py
```

**To be written by the build chat.**

- `tools/search_results.py`, the extractor. It has one optional argument, the folder, which defaults to `search-results/`; the tests use it. It reads `*.webarchive` in that folder, writes the CSV and thumbnails there, and prints one line per file (done / total, rows, thumbnails).

```
venv/bin/python -I tools/search_results.py [FOLDER]
```

- `tools/search_results_check.py`, the acceptance check of part 3, with the same optional argument.

```
venv/bin/python -I tools/search_results_check.py [FOLDER]
```

- `tools/search_results_check.py --sample` writes the validation sample of part 9. It runs no acceptance check.
  - It reads the CSV, the thumbnails and the saved pages. The saved pages tell whether a picture sat in the link or in the card.
  - It also reads `work/search-results-sample-leave-out.txt` when that file exists: one URL per line, for rows to leave out as not English.
  - It writes `search-results/validation-sample.html` and nothing else.

```
venv/bin/python -I tools/search_results_check.py --sample
```

- `tests/test_search_results.py`, the tests. `tools/run_tests.sh` (21DEC) already runs everything in `tests/`.

```
venv/bin/python -m pytest -q tests/test_search_results.py
```

**Outputs.**

- `search-results/search-results.csv`, UTF-8 with a byte-order mark so that spreadsheet programs show accents.
- `search-results/thumbnails/`.
- `search-results/validation-sample.html`. It is not committed: it shows the thumbnails, which are not in git. The accepted `.gitignore` (23DEC) lines do not cover it, so `git status` lists it.

**Fixture tests.** Each test builds a small Web Archive with `plistlib` in a temporary folder, with made-up addresses and pictures. No saved page and no network is used.

- `test_query_from_address`: encoded words, accents and a no-break space.
- `test_google_links_dropped`: each Google host, a `/search` link and an `/aclk` link are dropped; a recipe site with "google" in its path stays.
- `test_social_and_video_kept`.
- `test_one_row_per_address`: three links to one address, one with a text highlight, give one row.
- `test_address_merges`: one case for each of the three merges, with the removed value first, in the middle and last in the address.
- `test_title_after_section_merge`: a main link with a heading and two section links with their own text give one row with the heading.
- `test_title_after_time_stamp_merge`: chapter links and a main link with a heading give one row with the heading; without a heading, another label wins over the chapter labels; with chapter labels only, the first one is used.
- `test_heading_with_channel_and_date`: only the first piece of text is kept.
- `test_title_order`: each of the five steps, and an empty title.
- `test_picture_in_link`, `test_picture_in_card`, `test_picture_from_subresource`.
- `test_gif_thumbnail`: a 60-pixel GIF is written as `.gif`.
- `test_picture_not_taken_from_neighbour`: two cards side by side, one without a picture.
- `test_icon_and_placeholder_ignored`: a 32-pixel icon and a 1-pixel placeholder give an empty cell.
- `test_two_saves_of_one_query`: both keep their rows.
- `test_second_run_changes_nothing`.
- `test_unreadable_file_keeps_old_csv`: exit 1, and the earlier CSV is unchanged.

**`.gitignore` (23DEC) lines,** accepted by the PO and added on 26 December 2026:

```
# saved Google result pages and their thumbnails: kept on disk only
/search-results/*.webarchive
/search-results/thumbnails/
```

The CSV is not ignored. If it passes 1 MB, the rule in `CLAUDE.md` (23DEC) applies and it is ignored too.

## 8. Build steps

1. Confirm that the goes of part 4 exist as PO text. Write them into part 4 of this plan.
2. Confirm that the `.gitignore` (23DEC) lines are in place. Check: `git status --short` lists no `.webarchive`.
3. Write `tests/test_search_results.py`, then `tools/search_results.py`. The extractor holds its own reading code, written from part 6; code may be copied from `tools/search_results_inspect.py` where it matches part 6. The inspect script stays unchanged and is not imported, so its picture count stays an independent check on the extractor. Check: the tests pass.
4. Write `tools/search_results_check.py`, with its own reading code and the `--sample` command. Check: it exits 1 on a fixture folder with one row removed, and 0 on a complete one.
5. Run all tests: `sh tools/run_tests.sh`.
6. With the run go, run the extractor on `search-results/`.
7. Run the check script and the second-run commands of part 3.
8. Write the validation sample of part 9 with `--sample`. Read its rows, add the URLs that are not English to `work/search-results-sample-leave-out.txt`, and run it again until every row is English.
9. Report the counts from the CSV, split into rows with and without a thumbnail, and name the files to open.
10. Comment the evidence on #662. Move it to `Done - Agent` only when every check passes. Commit only if the PO asks.

## 9. PO validation

The PO opens two things. Product content only is asked for.

- `search-results/search-results.csv`: do the rows match what the PO saw on the pages, and are the titles right?
- `search-results/validation-sample.html`: up to 40 rows with the picture shown beside title and link, since a CSV cannot show pictures. Does each picture belong to its title?
  - Up to 20 rows have the picture inside the link, and up to 20 have it in the card. Rows are taken from each saved page in turn, in CSV order, so the same folder gives the same sample.
  - English recipe pages only. The "salade composée" page is left out, and rows the build chat finds not to be English are left out through the file named in part 7.
  - It is written by the `--sample` command of part 7 and replaced on each run of it.

If a picture or title is wrong, the build chat fixes the rule for the whole class, adds a test for it and runs again. Rows are never edited by hand.

## 10. Paste text for the build chat

```
Read /Users/laura/GitHub-mini2025/recipe-pipeline/CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md and start with its part 1.
Backlog item: #662.

The three decisions in part 4 are answered there.

Go to write the tool: [yes/no].
Go to run it on search-results/: [yes/no].

Follow part 8 in order. No network, no pipeline command, no deletion, no commit unless I ask.
```

## 11. Cursor review of this build plan (26 December 2026)

This review was asked for after the build plan was written. Every statement below names the check that produced it. A CC sentence is not evidence. The extractor was not built. No thumbnail was written. No network fetch was made. The plan body above was not corrected.

### 11.1 Verdict

**No-go to start the build.** The two goes in part 4 are still open. The PO answered the three decisions and did not give those goes (read of the Claude Code session `b25d914d-d4db-4135-8cc7-91a7c42efe22`, PO text: "1. yes, agreed. 2. also yes for .gitignore. 3 yes").

**No-go on the plan text as the build instruction, until the blocking gaps in 11.3 are written into the plan.** The side-tool shape is the right one: Safari Web Archive in, one CSV, thumbnails from the save, no pipeline change, no fetch. The inspect counts in part 5 match `work/search-results-inspect/pages.csv` and `merges.csv` (recount, this review). A later build chat still cannot carry the plan out without inventing a title rule after the three merges, a query spelling, and the `--sample` command.

The three decisions stay decided. They are not asked again.

### 11.2 Checks re-run on 26 December

- `git status -sb`: `main...origin/main [ahead 10]`. HEAD `1e487f0` (`git log --oneline -5`). Part 1 still says 9 commits ahead and last commit `6011b13`. That start-state paragraph is stale. Part 1 already tells the build chat to record the state as found.
- `ls -la search-results`: 11 `.webarchive` files, 413,833,047 bytes together. No CSV, no thumbnail folder. Matches part 5.
- `ls` of `tools/search_results.py`, `tools/search_results_check.py` and `tests/test_search_results.py`: none exists. `tools/search_results_inspect.py` exists and is untracked.
- Read of `.gitignore`: lines 81 to 83 ignore `/search-results/*.webarchive` and `/search-results/thumbnails/`. `git check-ignore -v` matches every current `.webarchive`. The CSV is not ignored.
- `venv/bin/python`: 3.13.7. `lxml` 6.1.1, the version in `requirements.txt`.
- Recount of `work/search-results-inspect/pages.csv`: 1,148 links to kept addresses, 595 kept addresses, 154 social or video, 391 pictures in the link, 36 in the card, 114 not loaded, 54 with none, titles 436 / 38 / 97 / 21 / 3. `merges.csv`: 548 rows and 420 with a picture after all three merges; 0 rows without a title. The first "curry tofu" save's 26 addresses are all in the second (read of `links.csv`).
- Recount of `sizes.csv`: no picture has a shorter side from 33 to 60. Icons sit at 32 or below. The 60-pixel cut holds on today's saves.
- Read of every `WebSubframeArchives` in the 11 files: the only kept addresses found only in frames are `https://www.youtube.com?authuser=0`, `https://www.blogger.com/?authuser=0` and `https://music.youtube.com?utm_source=app_launcher&authuser=0`, in 10 files. Broccoli has none. Dropping frames drops no recipe address on these saves.
- The inspect field "wrapped addresses not kept as links" is 1, on the broccoli save. The value is `https://`, not a recipe address (re-read of `data-sb` on that file). Part 5 does not mention this 1.
- Read of `tools/search_results_inspect.py`: the query is `parse_qs(...)["q"][0]` with no no-break-space fold. `pages.csv` stores `'curry tofu\xa0'`. Part 6 says a no-break space becomes a space. The inspect script and the plan method differ.
- After the three merges, 8 groups in `links.csv` hold more than one title. On the chicken page, the main address has heading "Pan Seared Chicken Mushroom Recipe"; the three section links have link text "Skinny thighs", "Ingredient Notes and..." and "How to Make Chicken with...". Heading-first keeps the recipe title on that page. On YouTube merges, a heading is present on the groups checked, so the chapter labels lose. The inspect aria-label sort prefers a label that contains ", Video, watch on " and otherwise the longest label. It does not put a "From 45 seconds" label last. Part 6 says those chapter labels are used last. That sentence is not in the inspect script.
- Two YouTube headings in `links.csv` glue the channel and the date onto the title, for example "Seared Chicken Breast with MushroomsYouTube · Lidia BastianichSep 25, 2020". Part 6 names cut titles. It does not name this glue.
- Part 7 names `tools/search_results_check.py [FOLDER]`. Part 9 names `--sample`. The `--sample` command is not in part 7.
- Read of `tools/run_tests.sh` (21DEC): `tests/` is run by that script. A new `tests/test_search_results.py` would be included.
- `BACKLOG.csv` after `pull`: #662 is the side-tool item, stream `other-backlog`, still in Backlog.

### 11.3 Blocking gaps for the build chat

These stop a build chat from following the plan without inventing a rule.

- **Title after merge.** Part 6 chooses a title over all links to the cleaned URL, heading first. That is enough for the chicken section links on today's saves. It is not written as the merge rule. The inspect script still titles each unmerged address. The plan must say which title a merged row keeps, and must add a fixture test for a page-section merge and for a YouTube time-stamp merge.
- **Chapter labels.** Part 6 says "From 45 seconds" labels are used last. `tools/search_results_inspect.py` does not do that. The build must follow one written rule. Today's merged YouTube groups still have a heading, so the CSV title on those groups is not shown to fail. A later save without that heading would follow whichever rule the code happens to use.
- **Query spelling.** Part 6 folds a no-break space. The inspect CSV keeps it. The CSV the PO opens must use one spelling. The plan must name that spelling as the extractor rule, not as a property of the inspect output.
- **`--sample`.** Part 9 writes `search-results/validation-sample.html` with `tools/search_results_check.py --sample`. Part 7 must name that command, what it reads, and what it writes.
- **Acceptance 420.** Part 3 ties "no picture is lost" to 420, the inspect count for today's 11 files. Part 1 already reruns inspect when the folder changes. Acceptance must use the inspect count of the folder being checked, not the number 420 alone.
- **Goes.** Part 4 and the paste text still need the PO go to write the tool and the PO go to run it on `search-results/`.

### 11.4 Gaps that do not by themselves stop the build

- Part 1's start-state sentences are stale. The build chat records `git status` as found.
- `work/search-results-inspect/` is not in git. A later chat on another disk must rerun the inspect script. The plan cites those CSVs and does not say they are local to this computer.
- Part 4 still says "Recommended" under decisions the PO has answered.
- 4 of the 36 card pictures were opened. The 391 pictures inside links were not opened. Part 9's sample is the remaining check. That sample is honest about the gap.
- The English-only rule for the validation sample is applied by the build chat reading rows. No script marks language. A wrong keep or drop would be a sample-row error, not a CSV error. The CSV keeps non-English rows, as decided.
- `search-results/validation-sample.html` is not in `.gitignore`. Part 7 does not say whether that file is committed.
- Thumbnail names allow `.jpg`, `.webp` and `.png`. `sizes.csv` has GIF only at 1 by 1. A later GIF thumbnail would fall outside the written names.
- The second-run `find` line uses `-o` without grouping. On this folder it still lists the CSV and the thumbnails. A stricter `find` would remove the doubt.
- Build step 3 moves reading functions into the extractor and lets the inspect script import them. The check script must keep its own reading code, as part 8 already says. If the check imported the extractor, a shared defect would pass.
- Unused thumbnails stay on disk until a deletion go. That matches the deletion rule.

### 11.5 Open PO decisions and goes

The three decisions of part 4 are answered. Still open:

- Go to write the extractor, the check script and the tests.
- Go to run the extractor on `search-results/`, which writes the CSV and the thumbnails.

The plan-text gaps in 11.3 are for a correction if the PO asks. This review does not edit parts 1 to 10.

The build did not start. Nothing was committed.

## 12. Cursor re-review of the corrected plan (26 December 2026)

This re-review was asked for after CC corrected parts 1 to 10. Every statement below names the check that produced it. A CC sentence is not evidence. Point 11 stays. The extractor was not built. No thumbnail was written. No network fetch was made. Parts 1 to 11 were not edited.

### 12.1 Verdict

**Go on the plan text as the build instruction.** The blocking gaps of point 11.3 are written into parts 3, 6 and 7. A later build chat can follow part 6 without choosing between the plan and the inspect script.

**No-go to start the build.** The two goes in part 4 are still open.

The three decisions of 26 December stay decided. They are not asked again.

### 12.2 Checks re-run on 26 December

- `git status -sb`: `main...origin/main [ahead 10]`. HEAD `1e487f0`. Part 1 now matches that state.
- `ls` of `tools/search_results.py`, `tools/search_results_check.py` and `tests/test_search_results.py`: none exists.
- `ls` of `search-results/`: 11 `.webarchive` files, 413,833,047 bytes. Inspect `pages.csv` file names and sizes match that folder.
- `merges.csv`: 548 rows after all three merges, 420 with a picture, 0 without a title. Matches part 3's "today's figure".
- `links.csv` grouped by source file and the cleaned URL of part 6: 548 groups, 8 with more than one title, 420 with a picture. All 8 have a heading. The chicken row's heading is "Pan Seared Chicken Mushroom Recipe".
- Read of the 11 saves: 10 headings inside kept links have more than one text piece. Each first piece is the title; the later pieces are YouTube or Facebook, the channel, and the date. No other kept-link heading has more than one piece.
- Broccoli `data-sb`: one wrapped value is `https://` with nothing after it. Part 5 matches that read.
- `pages.csv` still stores the no-break space on both "curry tofu" queries. Part 6 folds it for the CSV.
- The corrected `find` line, on a scratch folder with a CSV, a thumbnail and a spare text file: it listed the CSV and the thumbnail only.
- Read of parts 1 to 10: "Recommended" is gone from the three answered decisions. `--sample` is named in part 7. GIF of 60 pixels or more is written as `.gif`. The inspect script stays the count source; part 6 holds where they differ.
- Point 11 is still in the file, with the same review text as written in this Cursor chat.

### 12.3 The blocking gaps of point 11.3

- **Title after merge.** Part 6 chooses one title per merged row, heading first. Tests for a section merge and a time-stamp merge are in part 7.
- **Chapter labels.** They are step 5, used only when no earlier step gives text. No merged row of today's saves needs that step.
- **Query spelling.** The CSV holds "curry tofu" without the no-break space.
- **`--sample`.** Part 7 names the command, the reads and the write.
- **Acceptance 420.** The check uses the inspect count of the folder being checked. 420 is labelled as today's figure.
- **Goes.** Still open, as required.

### 12.4 Changes beyond the correction prompt

- The inspect script stays unchanged and is not imported. That keeps its picture count independent of the extractor. Accepted.
- Non-English sample rows are listed in `work/search-results-sample-leave-out.txt`. The CSV is unchanged. Accepted. The build chat still decides English by reading the rows.
- The sample is "up to 40" rows. After the merges, the 10 saves other than "salade composée" hold 344 groups with a picture in the link and 24 with a picture in the card (`links.csv`, this review). Up to 20 of each is possible if those card rows are English. The language of those 24 was not checked.
- Part 6 names the removed address parts and keeps the other query values and their order. Accepted.

### 12.5 Gaps that remain and do not stop the plan

- 4 of the 36 card pictures were opened. The 391 pictures inside links were not opened. Part 9 is the remaining check.
- English for the sample is still a reading by the build chat. A wrong leave-out changes the sample only.
- `search-results/validation-sample.html` is not in `.gitignore`. Part 7 says `git status` will list it.
- CC's title trial used a throwaway script that was not saved. This re-review repeated the grouping from `links.csv` and the heading read from the saves. The fixture tests of part 7 are the lasting check.

### 12.6 Open goes

- Go to write the extractor, the check script and the tests.
- Go to run the extractor on `search-results/`.

The build did not start. Nothing was committed.
