# Ship 1 and Ship 2: post-run checklist

Use after `migrate --apply` and any `pipeline run`. Every command here is read-only except where marked.
Run from the repo root.

## 0. Before anything else

- [ ] `git log --oneline -3` shows the Ship 1 commits, with `ac3279c7c` on top.
- [ ] `./venv/bin/python -m pipeline status` gives one status line and writes nothing.
- [ ] No `pipeline run` process is running. `state/crawl-new.db.pipeline.lock` may exist: it is a 0-byte file that stays after every run and is held only while a run is going.
- [ ] No manual Chrome batch is still running (check `ps` for `challenge_sites`).

## 0a. Test run

Run 2026-12-06 from the repo root. No `--run-network`. No failing tests.

| Command | Ran (CET) | pytest summary |
|---|---|---|
| `./venv/bin/python -m pytest pipeline/tests -q` | 2026-12-06 09:26:04 | `37 passed, 1 skipped in 0.31s` |
| `./venv/bin/python -m pytest tests/test_queue_s2_batch.py -q` | 2026-12-06 09:26:04 | `4 passed in 0.06s` |
| `./venv/bin/python -m pytest pipeline/tests/test_pipeline_oldpath.py tests/test_a6_seed_run.py -q` | 2026-12-06 09:26:05 | `6 passed in 0.12s` |

The skipped test is `pipeline/tests/test_pipeline_network.py`, which needs `--run-network`.
`tests/test_queue_s2_batch.py` had 3 tests failing on 05-DEC (`no such column: route_reason`). They pass after the fixture change, which adds `route_reason` to `pages` and names the insert columns.

## 1. Status counts (read-only)

```bash
sqlite3 "file:state/crawl-new.db?mode=ro" \
  "SELECT status, fetch_tier, COUNT(*) FROM domains GROUP BY 1,2 ORDER BY 3 DESC;"
```

Read for:

- `paused` should fall by the number moved. Throttle-paused sites should be unchanged.
- `needs_headless` should equal the migrate count, less any sites already classified.
- `crawling` + `headless` should equal sites that passed the headless test.
- `needs_po` should equal sites that failed it, plus any that hit bot checks during download.

## 2. Events from this run (read-only)

```bash
sqlite3 "file:state/crawl-new.db?mode=ro" \
  "SELECT kind, COUNT(*), MIN(ts), MAX(ts) FROM events
   WHERE ts >= '<START TIME, e.g. 2026-12-06T09:30>' GROUP BY kind ORDER BY 2 DESC;"
```

Expect `migrate`, and then only the Ship 1 headless events. A large `auto_pause_challenge_rate` count
means the headless download is being blocked too, not passing.

## 3. Headless classify result

File: `reports/phase4/pipeline-headless-classify.csv` (one row per site).

```bash
head -1 reports/phase4/pipeline-headless-classify.csv    # read the header; use its column names
wc -l reports/phase4/pipeline-headless-classify.csv
```

Record:

- sites tested
- sites passed (3 or more of 5 pages pass `is_recipe_html`)
- sites failed, and the number that had fewer than 3 pending URLs (the small-site rule)

Pass rate = passed / tested. This is the first measured number; write it into `pipeline/README.md` under
"Live throughput and the pass rate".

## 4. Needs-PO list

File: `reports/phase4/pipeline-needs-po.csv`.

- [ ] Count matches the `needs_po` count in section 1.
- [ ] Spot-check 5 sites: open the first one in the browser to confirm it is a real bot check, not a dead site.

## 5. Download result

```bash
sqlite3 "file:state/crawl-new.db?mode=ro" \
  "SELECT status, COUNT(*) FROM urls u JOIN domains d ON d.domain = u.domain
   WHERE d.fetch_tier = 'headless' GROUP BY status;"
```

- `fetched` rows are the new pages. They still need upload (`fetch.upload_new`) and register
  (`phase4.markup_census --add-new`), each a separate go.
- `failed` rows: check `last_error` before deciding anything.

## 6. Status line log

File: `reports/phase4/pipeline-ship1-status.log`. Read the last 10 lines for:

- the stop reason (`--hours` reached, disk floor, or Ctrl-C)
- any line showing a restart or a crashed worker

## 7. Decide before the next run

- [ ] Pass rate is recorded (section 3).
- [ ] Throughput per hour is recorded (from the status log).
- [ ] Small-site rule ruling is recorded.
- [ ] Any site stuck in `needs_headless` or `crawling` + `headless` with no movement is listed for the PO.
- [ ] Ship 2 go or hold is decided on the numbers above, not before.

# Ship 2: upload and register (added 06-DEC)

Use before and after each Ship 2 run (`pipeline/README.md`, "Finish Ship 2"). Every command here is
read-only. They use Python's `sqlite3` with a `mode=ro` URI, not the `sqlite3` command-line tool, which
failed on the live file on 06-DEC with "unable to open database file (14)". Each is one line; paste it alone.
Replace `<START>` with the run's start time from its first log line, e.g. `2026-12-06T14:00`.

## 8. Upload counts (read-only)

```bash
./venv/bin/python -m pipeline status
```

Read `to upload` and `to register`. Run it before and after the run and record both lines.

```bash
./venv/bin/python -c "import sqlite3; c=sqlite3.connect('file:state/crawl-new.db?mode=ro', uri=True); print(c.execute('''SELECT status, COUNT(*) FROM urls WHERE status IN ('fetched','uploaded') GROUP BY status''').fetchall())"
```

Rows `fetched` wait for upload; rows `uploaded` are in GCS. `urls` has no upload time, so the run's own
figure is the sum of the `pipeline_upload` events in section 9 and the `uploaded N` on the run-end line.

## 9. Upload and register events from the run (read-only)

```bash
./venv/bin/python -c "import sqlite3; c=sqlite3.connect('file:state/crawl-new.db?mode=ro', uri=True); [print(r) for r in c.execute('''SELECT kind, COUNT(*), MIN(ts), MAX(ts) FROM events WHERE ts >= '<START>' AND kind IN ('pipeline_upload','pipeline_register','backpressure_pause','backpressure_resume','upload_crc_mismatch','upload_missing_staged','mirror_write_failed','mirror_root_missing') GROUP BY kind''')]"
```

```bash
./venv/bin/python -c "import sqlite3; c=sqlite3.connect('file:state/crawl-new.db?mode=ro', uri=True); [print(r) for r in c.execute('''SELECT ts, kind, detail FROM events WHERE ts >= '<START>' AND kind IN ('pipeline_upload','pipeline_register') ORDER BY ts''')]"
```

Read for:

- `pipeline_upload` detail `uploaded N failed N locked N`: failed rows stay `fetched`; `locked` above 0 means a second writer was on the file.
- `upload_crc_mismatch` or `upload_missing_staged`: the failed uploads, one event per row.
- `backpressure_pause` / `backpressure_resume`: the upload brake. Headless sites must come back as `crawling` + `headless` (section 1).
- `pipeline_register` detail `to_register N rc N after N`: `rc 0` and `after` 0 (or small) is a clean scan.

## 10. Register result (read-only)

```bash
./venv/bin/python -c "import sqlite3; c=sqlite3.connect('file:state/phase4.db?mode=ro', uri=True); print(c.execute('''SELECT store, COUNT(*) FROM page WHERE store = 'new' GROUP BY store''').fetchall())"
```

Run before and after; the difference is the pages the scan added.

```bash
ls -lT reports/phase4/page-scan-*.md | tail -3
```

The scan writes a report only when it scanned at least one page. Paste the newest file's table.

## 11. Decide before the next Ship 2 run

- [ ] One-off upload and register recorded (README "Finish Ship 2", step 0).
- [ ] `--upload` run: stop reason, `uploaded`, `upload failed` recorded.
- [ ] `--upload --register` run: scan exit code, `to register` before and after, scan time recorded.

## Not in this checklist

- Template learn and apply: separate gos. Upload and register: sections 8 to 10 (Ship 2).
- The 46,978 uploads that predate Ship 1.
