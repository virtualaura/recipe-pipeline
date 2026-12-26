# How to run the search-results tool

This tool reads Google result pages that were saved from Safari. It writes one list of the links on those pages, with the title and picture Google showed.

It does not search Google. It does not download anything from the web. It stays outside the recipe pipeline.

## 1. Save a Google results page

1. Open Safari and run the search.
2. Scroll so the results and pictures load.
3. Choose File, then Save As.
4. Set Format to Web Archive.
5. Save the file into this folder:

`/Users/laura/GitHub-mini2025/recipe-pipeline/search-results/`

The file name can be anything, as long as it ends in `.webarchive`.

Safari may show only the search words in the address bar. That is fine. The saved file still holds the real Google address.

## 2. Build the list

In Terminal, from the recipe-pipeline folder:

```
cd /Users/laura/GitHub-mini2025/recipe-pipeline
venv/bin/python -I tools/search_results.py
```

The tool reads every `.webarchive` file in `search-results/`. It writes:

- `search-results/search-results.csv` — one row per link, for every saved page
- `search-results/thumbnails/` — the pictures

Each run rebuilds the CSV from all saved pages in the folder. Old rows do not pile up.

The CSV columns are: query, source file, URL, title, thumbnail file.

## 3. Check the list

```
venv/bin/python -I tools/search_results_check.py
```

If every line says `ok`, the list matches the saved pages.

To make a picture page for a visual check:

```
venv/bin/python -I tools/search_results_check.py --sample
```

That writes `search-results/validation-sample.html`. Open it in a browser. The first group is pictures inside the result link. The second group is pictures beside the link.

## 4. Add more searches later

Save more Web Archives into `search-results/`, then run the two commands in steps 2 and 3 again.

## What this tool keeps

- Recipe sites, social pages, and video links
- The search words from the saved Google address
- Pictures that were already in the save

## What this tool leaves out

- Google’s own links
- Pictures that never loaded before the page was saved

A missing picture leaves the thumbnail cell empty. The tool does not fetch it later.

## Files that stay on this computer

The saved pages and the thumbnails are kept on disk and are not meant for git. The CSV can be opened in a spreadsheet.
