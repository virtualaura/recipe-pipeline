# pipeline/ — Ship 1: crawl-new drain hand-off (05-DEC-2026); Ship 2: upload and register (06-DEC-2026); Ship 4: templates and old-database harvest (07-DEC-2026); Ship 5: one run command (07-DEC-2026); Ship 5b: hard stop, recover, opt-in Chrome (08-DEC-2026); Ship 5c: parallel actions, serial writes, wall-clock appointment (08-DEC-2026); Ship 5d: Chrome at start, terminal for Chrome, Chrome cut at the deadline (08-DEC-2026); Ship 5e: template apply and learn from `pipeline run` (08-DEC-2026); Ship 5f: pipeline settings (08-DEC-2026); Ship 5g: capture and templates as two lanes (08-DEC-2026); Ship 6: URL supply / site freshness, `done` retired (09-DEC-2026); Ship 6b: content floor, junk tail dropped from crawl-new (09-DEC-2026); Ship 6c: TLD allowlist and name-pattern prune (09-DEC-2026)

Spec: `CC-PIPELINE-SHIP1-PROMPT-05DEC2026.md`. Ship 2 spec: `CC-PIPELINE-SHIP2-PROMPT-06DEC2026.md`; Ship 2 delivery record: v2 proposal §12. Full end state: `CC-CAPTURE-UPLOAD-SCAN-TEMPLATE-PROPOSAL-v2-05DEC2026.md` §2 and §4; Ship 1 delivery record: same file, §11.

Status: **live and finished on 06-DEC.** `migrate --apply` and one `pipeline run --hours 3` ran on the live `state/crawl-new.db`: 137 sites tested, 66 passed, 71 sent to PO review, ended on "nothing waiting". Results: "Live record" below. Earlier status, 05-DEC: built, tests green, not live.

Ship 2 status (06-DEC): **built, tests green, not live.** `pipeline run --upload` and `--register` exist, off by default, and have not run on the live database. Runbook: "Finish Ship 2" below.

Ship 4 status (07-DEC, Option C, PO go 07-DEC): **built, tests green, not live.** Spec: `CC-PIPELINE-SHIP4-PROMPT-07DEC2026.md`; delivery record: v2 proposal §15. `pipeline legacy-hygiene`, `pipeline harvest-redirects` and `phase4/cc-headless/cc_loop_v2.py` exist; their dry runs ran read-only on the live files 07-DEC (results in "Finish Ship 4"). Nothing was applied. Runbook: "Finish Ship 4" below.

Ship 5 status (07-DEC): **built, tests green, not live.** Amendment 1 items 1 to 5 done (07-DEC); the live slice no longer waits on them. Spec: `CC-PIPELINE-SHIP5-PROMPT-07DEC2026.md`; delivery record: v2 proposal §17. `pipeline run` now also enqueues, downloads plain sites, uploads and registers by default. Runbook: "Finish Ship 5" below.

Ship 5b status (08-DEC): **built, tests green, not live.** Spec: `CC-PIPELINE-SHIP5b-PROMPT-08DEC2026.md`. `--hours` is a hard wall clock, a stop no longer gives every queued site one last turn, the run first drains what an earlier run left, plain downloads run in 5-minute slices with an upload after each, and `--chrome --end` / `--chrome --interleaved` open the PO's Chrome. Section "Ship 5b (08-DEC)" below.

Ship 5c status (08-DEC): **built, tests green, not live.** Spec: `CC-PIPELINE-SHIP5c-PROMPT-08DEC2026.md`. `--hours` now covers every automated step, uploads run next to the downloads while all database writes stay on one connection, `--chrome --end` keeps 120 s so the PO's Chrome starts by the end, and Ctrl-C stops an upload within the grace (#603). Section "Ship 5c (08-DEC)" below; the "Finish Ship 5" runbook now uses a 10-minute slice with `--chrome --end`.

Ship 5d status (08-DEC): **built, tests green, live slice pass** (PO `--hours 0.05 --chrome --start`, start 10:42:10 UTC). Spec: `CC-PIPELINE-SHIP5d-PROMPT-08DEC2026.md`. Section "Ship 5d (08-DEC)" below; live record under "Finish Ship 5".

Ship 5e status (08-DEC): **built, tests green, not live; superseded by Ship 5g** (templates no longer start from `pipeline run`). Spec: `CC-PIPELINE-SHIP5e-PROMPT-08DEC2026.md`. `pipeline run --apply-templates` starts template apply (`remeasure_loop.py`) and `--learn-templates` starts template learn (`cc_loop_v2.py --templates-only`) as child processes inside the same wall clock; both off by default. Section "Ship 5e (08-DEC)" below.

Ship 5f status (08-DEC): **built, tests green, not live.** Spec: `CC-PIPELINE-SHIP5f-PROMPT-08DEC2026.md`. The weekly Claude spend cap for template learn is set in `pipeline/settings.json` (`./venv/bin/python -m pipeline settings`), not in `phase4/cc-headless/loop/pace.json`. Section "Pipeline settings (Ship 5f)" below.

Ship 5g status (08-DEC; updated 13-DEC, v14b): **built, tests green; run live by the PO three times** (source `reports/phase4/pipeline-templates.log`): 09-DEC 07:45 and 09-DEC 12:28, apply 0.5 h with learn `--count 4` 0.5 h, both stopped by SIGINT at `--hours`; 11-DEC 11:05, learn `--count 4` and apply, both `--hours 2`, learn stopped by SIGINT, apply sent SIGTERM after the 60 s grace. No live run in the v14b build. v14b (13-DEC): apply child output goes to `loop/remeasure-stdout.txt` (#621); `templates learn` returns when `cc_loop` logs that its sessions ended, without waiting on queued `domain_run` steps (#622). Spec: `CC-PIPELINE-SHIP5g-PROMPT-08DEC2026.md`. Capture (`pipeline run`) and templates (`pipeline templates status | learn --count N | apply --hours H`) are two lanes with their own clocks. `pipeline run --apply-templates` / `--learn-templates` / `--learn-limit` / `--week-target` / `--pace-margin` / `--save-settings` are refused (exit 2) with a pointer. Section "Templates lane (Ship 5g)" below.

## What Ship 1 does

- Works on `state/crawl-new.db` only.
- `migrate`: every `paused` site whose latest pause event is `auto_pause_challenge_rate` → `needs_headless`. Throttle-last, backpressure-last and no-event sites stay `paused`. Idempotent; counts read at run time.
- Headless test (`pipeline/headless.py`): per `needs_headless` site, up to 5 pending URLs are loaded in installed Google Chrome with no window. 3 or more pass `crawl.recipe_gate.is_recipe_html` (PO 05-DEC) → `crawling` + `headless`; fewer → `needs_po`. One row per site in `reports/phase4/pipeline-headless-classify.csv`.
- Headless download (`pipeline/fetch.py`): every pending URL of `crawling` + `headless` sites, through `crawl.a6_fetch.FetchWorker` (same recipe and language gate, same staging files, same `urls` updates as today). A site that turns to bot checks mid-download (over half of the last 200 answers, at least 20 seen) → `needs_po`.
- `pipeline po`: lists `needs_po` sites (`reports/phase4/pipeline-needs-po.csv`) and hands them to `fetch.challenge_sites.batch`, the 05-DEC run-to-empty code (commit `15612a2e1`).
- `pipeline run --hours N`: migrate once, then headless test → headless download, repeated until nothing waits. Status line every minute to stdout and `reports/phase4/pipeline-ship1-status.log`.

## What Ship 1 does not do

- No upload, no register, no template learn/apply. Upload stays `python -m fetch.upload_new`; register stays `python -m phase4.markup_census --add-new`. Each is its own PO go. Ship 2 adds both as `pipeline run` flags, off by default ("Ship 2 flags" below).
- No first-crawl list (`state/crawl.db`), no sitemap refresh, no link picking, no `join.db` change, no `cc_loop`.
- No plain (T1) download: that stays `fetch.overnight_capture_v2` / `fetch.capture_loop`. Ship 5 adds it to `pipeline run` ("Ship 5 run command" below).
- No cooldown step for throttle-paused sites, no #595 enqueue back-off, no re-block counter on PO-opened sites (Known gaps).
- No `--resume-paused-non-harvest`.

## Status × fetch_tier (values Ship 1 reads or writes)

| status | fetch_tier | Meaning | Written by | Downloaded by |
|---|---|---|---|---|
| `paused` | any | latest pause challenge → moved by migrate; throttle/backpressure → stays | `crawl.a6_fetch`, `crawl.a7_upload` | nobody |
| `needs_headless` | unchanged (`T1`) | waits for the headless test | `pipeline migrate` | nobody |
| `crawling` | `headless` | passed the headless test | `pipeline/headless.py` | `pipeline run` only |
| `needs_po` | unchanged | sent to PO review: did not pass the headless test, or bot checks during headless download. Printed as `to PO review` (Ship 2); event kind and CSV value stay `pipeline_headless_fail` / `fail` | `pipeline/headless.py`, `pipeline/fetch.py` | nobody; `pipeline po` offers it |
| `browser` | unchanged | the PO passed the check in Chrome | `fetch.challenge_sites` (via `pipeline po`) | `fetch.challenge_sites batch` |
| `crawling` | `T1`/`T2`/`safari` | plain download, as today | unchanged | `crawl.a6_fetch` plain pass |
| `cdp` tier | — | reserved (v2 §4.2); not written by Ship 1 | — | — |
| `crawling` with zero pending | any | Ship 6: a fully fetched site stays `crawling` (`done` retired, PO 09-DEC); `pipeline refresh` revisits it when due | `crawl/engine.py`, `crawl/run_batch.py` (no longer write `done`); `pipeline refresh migrate-done` | nothing until refresh queues `pending` |
| `closed` | any | Ship 6: set by the PO only (reject UI, later operator UI); never checked by refresh | the PO | nobody |

Shared code changed so today's loops leave Ship 1 sites alone. Each change is inert until a site carries a Ship 1 value:

- `crawl/a6_fetch.py`: the plain (no `--domain`) pass skips `fetch_tier` `headless`/`cdp` (`PLAIN_PASS_SQL`). Without it, `fetch.t1_only: true` would re-fetch headless sites over plain HTTP.
- `fetch/overnight_capture_v2.py`, `fetch/capture_loop.py`: `pending_n` / `domains_with_work_n` use the same cut, so the loop does not count pending rows it cannot fetch.
- `fetch/queue_s2_batch.py`: enqueue never re-arms `needs_headless` / `needs_po` to `crawling`.

### Ship 2 upload and register in `pipeline run` (on by default since Ship 5)

Ship 2 built both off by default; Ship 5 turns them on in the command (`--no-upload`, `--no-register` switch them off). Called as a function (`run_ship1`) without them, a run does what Ship 1 does (test `test_no_flag_run_starts_no_upload_and_no_register`). Neither flag writes a new status or `fetch_tier` value.

- Upload (`pipeline/upload.py`): after each download pass (plain and headless), and once at the end, drains `crawl-new.db` rows with status `fetched` to GCS `new/<domain>/<url_hash>.html.gz`, copy kept in `mirror/new/`. Calls `fetch.upload_new.build` and `crawl.a7_upload._tick` unchanged, as `fetch/overnight_capture_v2.py` does. Rows go `fetched` → `uploaded`. One `pipeline_upload` event per drain.
- The upload brake runs on each upload tick (`crawl.a7_upload` `enforce_backpressure`). Staging over `cap_gb` sets every `crawling` site to `paused`, `crawling` + `headless` sites included. Back under `cap_gb` × 0.8 sets them back to `crawling`. `fetch_tier` stays `headless` throughout (test `test_brake_pauses_headless_sites_and_resumes_them_tier_kept`).
- A locked database (a second writer, such as a manual `fetch.upload_new` or `pipeline po`) is retried every 10 s, up to 30 times in a row. After that the drain ends for this cycle; the rows stay `fetched` and the next cycle tries again (test `test_two_writers_real_lock`).
- The drain runs in the run's own process and connection. While it runs, the headless download waits.
- Register (`pipeline/register.py`): every third cycle, and once at the end, when `to register` is above 0, runs `./venv/bin/python -m phase4.markup_census --add-new` as a subprocess. `--census-workers N` passes `--workers N` (the scan's own default is 8). A non-zero exit is logged and the run goes on. One `pipeline_register` event per scan. Tests check the command line and never run the scan.
- `to register` in the status line: `crawl-new.db` rows `uploaded` with `gcs_html` under `new/` whose URL has no row in `state/phase4.db` table `page` (the rows the scan picks). Both files opened read-only. `to register n/a` when `state/phase4.db` is absent or its `page` table cannot be read.
- Printed words: a site sent to `needs_po` prints `to PO review`, never `fail`. The run-end line prints `to PO review N`.

### Ship 5 run command (07-DEC)

`./venv/bin/python -m pipeline run --hours N` does the work of `fetch.overnight_capture_v2` and the Ship 1–2 steps in one process. Code: `pipeline/plain.py`, `pipeline/run.py`. `fetch/overnight_capture_v2.py` and `fetch/queue_s2_batch.py` are not edited (zero diff against `b7ad07377`, tested). `crawl/a6_fetch.py` was not edited by Ship 5; Ship 5b changes its stop (below).

One cycle, in this order:

1. Enqueue, when plain pending is under 2,000 (or under 8,000 on fewer than 32 sites): `fetch.queue_s2_batch` with the old arguments `--limit 8000 --apply --hold-listing-harvest --hold-log reports/phase4/capture-holds-v2.csv`, plus `--crawl-new <the run's --db>`. No #595 back-off: the hold log grows on every call. `--no-enqueue` skips it.
2. Plain download pass: `crawl.a6_fetch.run_pass` on every `crawling` site whose `fetch_tier` is not `headless` or `cdp`, as `overnight_capture_v2` `fetch_pass()` does: recipe gate enforced, reject log `reports/phase4/capture-rejects-v2.csv`, `--pass-limit` (100), `--pass-budget-min` (60) cut to the hours left, the same mid-pass enqueue top-up.
3. Upload drain (the Ship 2 step).
4. Migrate: a site the pass paused for bot checks goes to `needs_headless`, so step 5 tests it in the same run.
5. Headless test, headless download, upload drain (Ships 1–2).
6. Register every third cycle (`phase4.markup_census --add-new`).

The run stops on "nothing waiting" (no plain, `needs_headless` or headless pending rows a pass can take, after one more enqueue try), `--hours`, `--min-free-gb` (checked between steps, as the old script checks between cycles; a plain pass ends on its budget), Chrome closing, "no progress in a cycle", or Ctrl-C. Then a final upload drain and register.

Flags: `--no-plain` (skips steps 1, 2 and 4: the Ship 2 run), `--no-enqueue`, `--no-upload`, `--no-register`, `--pass-budget-min`. `--upload` and `--register` are still accepted and change nothing.

Before the lock, the run reads the process list (`ps`, read only) and refuses to start while `fetch.overnight_capture_v2` or `fetch.capture_loop` runs, printing the process line. It also refuses, with a printed reason, when the process list cannot be read (`ps` blocked). A second `pipeline run` on the same database is refused with a printed reason. A refusal exits with code 3 and writes nothing.

Amendment 1 (07-DEC), items 1 to 5, all done:

1. The two Ship 2 CLI-default tests (`test_flags_on_by_default_no_flags_switch_off`, `test_cli_passes_flags`) now expect upload and register on, and `--no-upload` / `--no-register` off. Every other Ship 2 test is unchanged.
2. SIGINT (Ctrl-C) and SIGTERM end the run the same way. No new turn starts; turns in flight finish; the final upload drain and register run; the stop reason (`SIGINT received`, `SIGTERM received`) is printed; the lock is released. A running plain pass is cancelled. Under Ship 5, `run_pass` then gave each site already in its queue one last turn, so the stop could take minutes; Ship 5b removed that turn (below). The same signal sent again stops at once (exit 130). Exit codes: 130 after SIGINT, 143 after SIGTERM. Nothing in `pipeline/` or the download, upload and enqueue code it calls reads the terminal (tested).
3. A cycle that raises is logged (`ERROR cycle N fail k/5`), waited out for 60 s and retried, as `overnight_capture_v2` does. Five failed cycles in a row end the run (`5 failed cycles in a row`, exit 1).
4. Old logs carried over: one row per cycle in `reports/phase4/capture-yield-v2.csv` (same columns as the old script), and the reject-shape lines (`reject shapes (top)`, `reject reasons`) after each plain pass and at the end, in the run's log.
5. When `ps` cannot be run, the run refuses to start with a printed reason, not a traceback.

The status line starts with `plain N sites / N pending` and adds `browser+seed-run N sites / N pending (not taken by pipeline run)`.

### Ship 5b (08-DEC)

Why: the PO's 08-DEC smoke run `pipeline/run-ship1.sh --hours 0.1` was still downloading at 559 s with `uploaded 0 this run`, and Ctrl-C still waited on queued turns. `run-ship1.sh` passed `--hours` through correctly and was never the bug. `run_pass` treated its budget as soft: after it, every site already in its queue got one more turn. Upload ran only after the pass returned.

What changed:

1. Hard wall clock. When `--hours` runs out during a plain slice, the run cancels the slice, the same way the first Ctrl-C does (`hours_watch` in `pipeline/run.py`).
2. Hard stop in `crawl/a6_fetch.py` (`run_pass`; the only Ship 5b change there). After the budget, or once the pass is cancelled, a site still in the queue is not started. Turns in flight get `HARD_STOP_GRACE_S` (60 s); then they are cancelled. Their URLs stay `pending` for the next pass. A turn writes each URL as it finishes, so a cancelled turn loses only the page it was loading.
3. First SIGINT or SIGTERM: the same hard stop. The second signal stops at once; then the final upload and register do not run, and the next run's recover does them.
4. Recover at start, before any download. With upload on, `fetched` rows left by an earlier run are uploaded (`recover: upload N fetched row(s)`). With register on and `to register` above 0, the page scan runs once (`recover: register N`). `--no-plain` is the drain-only restart after an outage: recover, headless steps, upload, register, no plain slice.
5. Slices. Each plain download is `min(--pass-budget-min, PLAIN_SLICE_S = 300 s, hours left)`, then upload, then migrate, then the headless test and download, then upload. Register runs every third cycle and at the end, as before. Download and upload take turns on one connection; they never run together. (Ship 5c: the upload now runs next to the downloads; the writes stay on one connection.)
6. Opt-in Chrome. `--chrome --end`: one batch after the final upload and register (skipped after a signal). `--chrome --interleaved`: one batch per cycle, after that cycle's last upload, cut to the hours left. The batch is `pipeline po --sites 20` (`pipeline.po.run_batch`, then `fetch.challenge_sites.batch`) run as a child process while the run waits, with the terminal not read. `--chrome` without exactly one of `--end` / `--interleaved`, either timing flag without `--chrome`, or `--chrome` with a `--db` other than `state/crawl-new.db` is refused with a printed reason (exit 2). Without `--chrome` nothing opens Chrome, and the end line still names `pipeline po` under "not started here". A SIGTERM to the run is passed on to the Chrome child as SIGINT; a terminal Ctrl-C reaches both.

Why a child process for Chrome: `fetch.challenge_sites.batch` calls `asyncio.run`, which cannot run inside the run's event loop. A child also gets Ctrl-C from the terminal on its own and closes its Chrome, as `pipeline po` does today.

### Ship 5c (08-DEC)

Why: the PO's 08-DEC run `pipeline run --hours 0.167 --chrome --interleaved` (about 08:49–09:00 UTC, spec) spent its first minutes on the recover upload and a plain slice. The headless download then still had 2,231 pending URLs and ran past the 10 minutes. No Chrome window appeared, because the interleaved batch came only after the cycle's headless download and upload. PO rule, 08-DEC: `--hours` is an appointment for everything, Chrome included. PO correction, 08-DEC: an action (network, GCS, Chrome) and a database write are different things. Writes must be serial; whole steps need not be.

What changed:

1. The appointment. `deadline` = start + `--hours`. Every automated step ends at `auto_deadline`: the plain slice (cancelled as in Ship 5b), the headless test and headless download (no new turn or page load after it; the step is cancelled `HARD_STOP_GRACE_S`, 60 s, later), the upload (no new transfer; transfers in flight get 60 s) and register (not started without time left; a running page scan is stopped at `auto_deadline`). After the wall clock or a signal there is no final register; the next run's recover scans.
2. Action vs write (`pipeline/db_writer.py`). All writes the run makes to `state/crawl-new.db` run on the event-loop thread on the run's one connection, and none spans an `await`, so two writes cannot interleave. The plain pass writes on that connection (`crawl/a6_fetch.run_pass` got a `conn=` argument; nothing else changed there). The headless steps already did. The S2 enqueue (`fetch.queue_s2_batch`, its own connection) runs on the loop thread, so no write of the run can start while it runs; the mid-pass top-up no longer runs in a worker thread.
3. Upload as an action (`pipeline.upload.UploadAction`). It starts before any download (the rows an earlier run left first, `recover: upload N`) and runs for the whole run next to the downloads. The GCS transfer (`Uploader._transfer`, no database) runs in `upload_workers` threads; each row's update (`Uploader._commit_transfer`) runs on the loop thread. The upload brake runs after every `upload_batch_files` commits; one `pipeline_upload` event per such round. `crawl/a7_upload.py` is not edited. The old per-step drain (`pipeline.upload.drain`) is no longer called by `pipeline run`.
4. `--chrome --end`: automated work ends `CHROME_RESERVE_S` (120 s) before the deadline; the Chrome batch then starts, by the deadline, and may run past it while the PO works (Ship 5d: stopped at the deadline); no automated work follows. `--chrome --interleaved`: a batch is skipped with `chrome: skipped, wall clock reserve exhausted` when less than 120 s is left. While a Chrome child runs, the upload action is paused (transfers in flight finish; their commits wait until the child ends), so the child is the only writer.
5. #603: the first Ctrl-C or SIGTERM stops the upload: no new transfer, transfers in flight get the grace, the rest stay `fetched`.
6. Status: every status line starts with `wall Ns / budget Ns · auto_deadline in Ns` (and `· chrome end reserved`); the run prints one `appointment:` line at start.

### Ship 5d (08-DEC)

Why: the PO's 08-DEC run from 10:12:09 UTC with `--chrome --end`. Enter and `s` + Enter did nothing on `chatfieldcsa.org`, and the run stayed in Chrome after the hour. Cause (code read, spec): the run started `pipeline po` with `stdin=DEVNULL`, so `fetch.challenge_sites.wait_for_po` saw no terminal and only polled the tab title until `--wait-s` (300 s per site); and the run waited for the child with no deadline. PO 08-DEC: the PO clears `needs_po` first, then the machines run alone.

What changed (`pipeline/run.py`, `pipeline/__main__.py`; `challenge_sites` not edited):

1. Terminal. The `pipeline po` child is started without `stdin=DEVNULL` and inherits the run's stdin, stdout and stderr. Enter / `s` / `q` work when the PO starts `pipeline/run-ship1.sh ... --chrome ...` from an interactive terminal, not a detached or background job. The run itself still reads nothing from the terminal.
2. Chrome cut at the deadline. With every timing, at the deadline the child gets SIGINT (`chrome: stopped, wall clock`), then up to `HARD_STOP_GRACE_S` (60 s), then SIGTERM, then SIGKILL after 10 s more. On the run's first SIGINT/SIGTERM the same grace applies (`chrome: stopped, signal`): SIGTERM is passed on as SIGINT, as in Ship 5b; a terminal Ctrl-C already reached the child and is not sent twice. A SIGINT sent to the run alone by `kill -INT` (not from the terminal) reaches the child only as the SIGTERM after the grace. Sites not answered stay `needs_po`.
3. Per site, `--wait-s` passed to the child is `min(300, max(5, seconds to the deadline))` (`CHROME_MIN_WAIT_S` = 5).
4. `--chrome --start`: one batch after migrate and after the upload action starts (the upload is paused while the child runs), before the recover register and the first cycle. Then automated work runs until the deadline; there is no end reserve and no Chrome at the end. `--chrome` now needs exactly one of `--start` / `--end` / `--interleaved`; anything else is refused (exit 2). `--end` keeps the 120 s reserve and is now also cut at the deadline. `--interleaved` keeps the Ship 5c skip rule.
5. Status lines show `chrome batches N` after the wall clock with `--chrome`; the end line already shows `Chrome batches N`.

### Templates lane (Ship 5g, 08-DEC)

Why (PO 08-DEC): capture and templates are different jobs with different budgets. A short capture test made a bad template test, and the reverse. The hire (and a later UI) sees how many sites need templates, enters how many to template this session, and the weekly cap in `pipeline/settings.json` still applies.

```bash
./venv/bin/python -m pipeline templates status                  # counts; read-only, starts nothing
./venv/bin/python -m pipeline templates learn --count 2         # template up to 2 new sites (model sessions)
./venv/bin/python -m pipeline templates learn --count 2 --hours 0.5
./venv/bin/python -m pipeline templates apply --hours 1         # apply saved templates to new pages (no model)
./venv/bin/python -m pipeline settings --week-target 60         # the weekly learn cap
```

1. `templates status` prints `need learn N (before re-screen; +M to re-screen) · due apply K · learn week W% / cap Y%`, then the first sites of each list. The counts come from `pipeline/templates_probe.py`, run with `/usr/bin/python3`. It calls the loops' own functions read-only: need learn is `cc_loop.candidates`, which is the candidate list before the #597 re-screen; M is `cc_loop_v2.due_for_rescreen`, page-count skips that are screened again when learn starts and join the list if they pass; due apply is `remeasure_loop.due`. `cc_loop.screen` at claim time can still skip a candidate. Measured 08-DEC on the real files: 155 · +39 · 1,668; 15 s warm, 2 min 34 s on the first (cold) read. The files' timestamps did not change.
2. `templates learn --count N [--hours H]`: writes `pace.json` from `pipeline/settings.json`, reads the week % (`claude -p /usage`), and is refused (exit 2) at or above `week_target`. Otherwise it starts `/usr/bin/python3 phase4/cc-headless/cc_loop_v2.py --templates-only --limit N`. It ends after N sessions, at `cc_loop`'s own week cap, at `--hours`, or on a signal. The end line counts the site results `loop/state.json` gained (e.g. `saved 1, skipped_screen 1`) and gives the child's exit code.
3. `templates apply --hours H` (required): `/usr/bin/python3 phase4/cc-headless/remeasure_loop.py --hours H`, stopped at H. No week check.
4. Stop, as in Ship 5e (`pipeline/templates.py`, unchanged): the child runs in its own process group with stdin closed. At `--hours` or the first SIGINT/SIGTERM the group gets SIGINT, then 60 s, then SIGTERM, then SIGKILL. A second signal sends SIGTERM at once. Output: apply appends to `phase4/cc-headless/loop/remeasure.log`, learn to `loop/stdout.txt`; the command's own lines go to stdout and `reports/phase4/pipeline-templates.log`.
5. Capture and templates can run at the same time as two commands (two terminals); they share the databases and `pipeline/settings.json`, not a timer. Apply and the capture's register can both write `state/phase4.db` (#606).

`pipeline/run.py` is its pre-Ship 5e text plus a pointer under "not started here".

### Ship 5e (08-DEC) — superseded by Ship 5g: templates no longer start from `pipeline run`

Why: v2 §4.1 steps 11–12 (template apply, template learn) were still started by hand. One `pipeline run --hours N` now starts them; no new shell script.

What changed (`pipeline/templates.py` new, `pipeline/run.py`, `pipeline/__main__.py`; the template code is not edited):

1. `--apply-templates`: `/usr/bin/python3 phase4/cc-headless/remeasure_loop.py --hours H`, H = time left to `auto_deadline`. Its output is appended to `phase4/cc-headless/loop/remeasure.log`, where it already logs.
2. `--learn-templates`: `/usr/bin/python3 phase4/cc-headless/cc_loop_v2.py --templates-only` (`--learn-limit N` adds `--limit N`). Model sessions, paced by `cc_loop`'s own `loop/pace.json` `week_target`. Output appended to `phase4/cc-headless/loop/stdout.txt`, as the hand command did. Turn it on only when a model session is wanted in that run.
3. Both are off by default, so a short drain run opens no model session. They start after the recover register (and after the `--chrome --start` batch), before the first cycle, and run beside the capture cycles as separate processes. Each starts in its own process group with stdin closed: the Chrome child keeps the terminal, and a stop reaches what the loop started (`domain_run.py`, model sessions).
4. Stop: at `auto_deadline` or on the first SIGINT/SIGTERM, the group gets SIGINT, then up to `HARD_STOP_GRACE_S` (60 s), then SIGTERM, then SIGKILL after 10 s. If the capture cycles end early ("nothing waiting"), the run waits for the template children until `auto_deadline`, then stops them. A second signal, or an error out of the run, sends SIGTERM to every group still running. Log lines: `templates: apply started (pid N): …`, `templates: stopping apply, learn (<reason>)`, `templates: apply stopped, exit N`.
5. Status lines show `templates: apply off|on|running|ended N · learn …`; the end line shows `templates apply ended N, …`; with a flag off, "not started here" names it.

Template apply and learn write `state/cc-templates.db` and `state/phase4.db` (and commit locally after each finished domain run, as before); none writes `state/crawl-new.db`. Template apply and the run's register can both write `state/phase4.db` at the same time (known gap below). The hand commands in "Finish Ship 4" slices 3–5 stay valid; v2 §4.4 retires them as run commands after a Ship 5e live slice passes.

### Pipeline settings (Ship 5f, 08-DEC)

Where to set the weekly learn spend: `pipeline/settings.json`, through the pipeline. Do not edit `phase4/cc-headless/loop/pace.json` by hand; the pipeline writes it.

```bash
./venv/bin/python -m pipeline settings                                  # print the settings
./venv/bin/python -m pipeline settings --week-target 60 --pace-margin 3 # write them; pace.json is synced
./venv/bin/python -m pipeline status                                    # status line + "settings: week_target … · learn week W% / cap Y%"
```

Keys (committed defaults = the values in force on 08-DEC):

- `week_target` (60): % of the weekly Claude limit template learn may use by the weekly reset. `cc_loop.py` sleeps or ends at this cap.
- `pace_margin` (3): % above `cc_loop`'s straight pace line still allowed.
- `min_pages_template` (50): English pages a site needs for a template session. Listed only: the value in force is `cc_loop.MIN_PAGES` (50); nothing reads this key yet. A test checks the two are equal.

How it works: `cc_loop.py` is not edited and still reads `pace.json` at every check. `pipeline settings` (with flags) and `pipeline templates learn` (before learn starts; Ship 5g, was `pipeline run --learn-templates`) write `week_target` and `pace_margin` into `pace.json`; other keys there are kept. The per-run overrides on `pipeline run` (`--week-target`, `--pace-margin`, `--save-settings`) are refused since Ship 5g; change the cap with `pipeline settings`. A missing `pipeline/settings.json` means the defaults above, not `cc_loop`'s own `WEEK_TARGET` (99).

The week cap at start: with `pipeline templates learn` (Ship 5g), the week % is read once before learn starts, with the meter `cc_loop` and `po_pipeline_dashboard.py` use (`claude -p /usage`, no model tokens). At or above `week_target`, learn is not started: `learn: not started, week W% ≥ cap Y%`. Apply and the capture still run. Unreadable usage prints `learn cap Y% (usage n/a)` and learn starts; `cc_loop` then paces itself as before. `pipeline status` reads the week % the same way (a few seconds).

`phase4/cc-headless/po_pipeline_dashboard.py`: the "week near target" hint now points at `pipeline settings --week-target N`, and the pulse label reads "learn cap (pipeline/settings.json)" (the value shown is still read from the synced `pace.json`).

Settings audit (Cursor, 08-DEC; spec). Moved in Ship 5f: `week_target`, `pace_margin`. Still elsewhere:

- Template learn knobs in `cc_loop.py` constants: `MIN_PAGES` 50 (mirrored as `min_pages_template`), `FIX_MIN_PAGES` 30, and the fallbacks `WEEK_TARGET` 99 / `WEEK_PACE_MARGIN` 3 used only when `pace.json` is missing.
- Pipeline constants: `MIN_FREE_GB` 15 (also `--min-free-gb`), `PLAIN_SLICE_S` 300, `CHROME_RESERVE_S` 120, `CHROME_SITES` 20, `CHROME_MIN_WAIT_S` 5 (`pipeline/run.py`); `PENDING_FLOOR` 2,000 / `QUEUE_LIMIT` 8,000 (`pipeline/plain.py`, taken from `fetch/overnight_capture_v2.py`); `PASS_PAGES` / `SAMPLE_PAGES`, the headless 3-of-5 (`pipeline/states.py`); `HARD_STOP_GRACE_S` 60 (`crawl/a6_fetch.py`).
- Crawl and storage settings: `config.yaml` (`common.config.load()`): delays, staging cap, GCS, timeouts, `hard_stop_free_disk_gb`. Already a settings file; not duplicated.
- Runtime state, not settings: `phase4/cc-headless/loop/state.json`, `inflight.json`, `remeasure-state.json`, `regate.json`, logs.
- Secrets and paths: `config.yaml` paths, `secrets/gcs-key.json`, `input/seed-domains-po-17SEP2026.txt`.

Not covered by Ship 5 (spec): `browser` sites, `bonappetit.com` (`seed-run`), new domains (no step picks up a `queued` domain or `state/crawl.db`; Ship 6 and the intake proposal), sitemap refresh, link picking, cooldown, #595 back-off, starting template learn/apply.

### URL-supply lane (Ship 6, 09-DEC)

Why (PO 09-DEC): sites already captured must be checked again for new recipe addresses. Many sat as `done`, which no step reads; Safari-tier sites got new addresses only from side scripts. Ship 6 retires `done`, adds freshness columns, and adds a third lane, separate from `pipeline run`, that reads the sitemaps of due sites and queues new addresses for the capture lane. Code: `pipeline/refresh.py`.

```bash
./venv/bin/python -m pipeline refresh status                          # due now / due dormant / closed / still done; no network, no write
./venv/bin/python -m pipeline refresh migrate-done --dry-run          # done sites and their pending counts; writes nothing
./venv/bin/python -m pipeline refresh migrate-done --apply            # adds the columns; every done site -> crawling (fetch_tier kept)
./venv/bin/python -m pipeline refresh --hours 1 --dry-run             # network: fetches sitemaps, counts what it would queue; writes nothing
./venv/bin/python -m pipeline refresh --hours 1                       # network; writes state/crawl-new.db (pending rows, freshness columns)
./venv/bin/python -m pipeline refresh --hours 1 --domain southernliving.com --domain seriouseats.com   # allowlist
```

1. **`status` is the next step only.** `done` is never written again. `crawl/engine.py`, `crawl/run_batch.py` and `fetch/import_collection.py` leave a site with zero pending on `crawling`; `common.db.set_domain_status` refuses `done`. `crawl.engine.repair_zombies` and `crawl.run_batch.count_idle` (was `mark_done`) count those sites and write nothing. `phase3/seed_harvested.py` and `crawl/resume_paused.py` still read `done` on old rows; they are unchanged and find none after `migrate-done --apply`.
2. **Columns on `domains`** (added by `migrate-done --apply` or by the first `refresh` that writes; idempotent): `last_checked_at` (set when a sitemap check finishes, whatever it found), `last_new_recipe_at` (set only when the page scan confirms a recipe at an address found by a later check), `check_every_days` (default 7), `activity` (`active`, default, or `dormant`).
3. **`migrate-done`**: every `done` site goes to `crawling`, `activity active`, `check_every_days 7`; `fetch_tier` is kept (`safari` stays `safari`). With pending URLs the plain pass takes them (`PLAIN_PASS_SQL` includes `safari`); without, refresh visits the site when due. One event per site: `pipeline_refresh_migrate_done`.
4. **Due**: status not `closed`, `rejected`, `dropped_no_recipe`, `queued`, `enumerating` (the first crawl has not run) or `done` (run `migrate-done` first); host not in `state/legacy-hygiene.db` `legacy_domain`; and `active` with `last_checked_at` empty or older than `check_every_days`, or `dormant` with it empty or older than 90 days. Never-checked sites go first, then the oldest check. `browser`, `needs_po`, `needs_headless`, `paused`, `seed-run` and `crawling` sites are due; a check never changes their status.
5. **One check**: sitemaps from `robots.txt` `Sitemap:` lines (host and `www.` host), else `/sitemap_index.xml` and `/sitemap.xml`; child sitemaps on the same host only (`fetch/seed_sitemap.py` `sitemap_start`, `collect_locs`, `http_fetch`: 1 s between requests, gzip unpacked). No page is downloaded. A `<loc>` is kept when it canonicalizes, its host is the site or `www.` site, its path is not a static file and not the home page, `crawl.canonicalize.skip` gives no reason (with `config.yaml` `domain_rules`), and it is under the site's `state/discovery.db` `evidence.recipe_path_prefixes` when there are any, unless those prefixes would drop a hyphenated one-folder post (the first-crawl scope, `crawl.a5_enumerate`). A kept loc is skipped when its `url_hash` is in the crawl DB `urls`, its address is in `state/phase4.db` `page` or `state/pages-new.db` `pages` for the site, or in `legacy-hygiene.db` `do_not_chase_url`. Otherwise it is inserted `pending`, `discovered_via` `refresh:sitemap:first` on the site's first check, `refresh:sitemap` after. A site with no sitemap is a finished check with 0 locs (`no_sitemap` in the end line). One event per check: `pipeline_refresh_check`.
6. **Ladder** 1, 2, 5, 7, 10, 14 days. After a check, when no scan-confirmed new recipe has landed since the previous check, `check_every_days` moves one step up; at 14 such a check sets `dormant` (checked every 90 days, stays at 14). Queued addresses alone never shorten the ladder. After every page scan (`pipeline/register.py`, inside `pipeline run`), `confirm_new_recipes` finds sites with a `refresh:sitemap` address that is `uploaded`, has a `phase4.db` `page` row with markup `jsonld`, `microdata` or `plugin-only`, and was fetched after `last_new_recipe_at`. Each such site gets `last_new_recipe_at` now, `activity active`, and one step down (a dormant site: 14 → 10). `refresh:sitemap:first` addresses never count: a half-collected site's first check (the partial-crawl backlog) does not prove the site publishes a lot. One event per site: `pipeline_refresh_confirm`.
7. **Wall clock**: `--hours` is required. At `--hours` or the first SIGINT/SIGTERM no new site starts. A site whose walk is in flight stops at its next sitemap request and nothing is written for it. In-flight walks get `crawl.a6_fetch.HARD_STOP_GRACE_S` (60 s). A second signal stops at once. `--workers 8` (default) walks 8 sites at once; all writes run on the main thread, one commit per site. A lock file `<db>.refresh.lock` refuses a second refresh on the same database; `pipeline run` and `pipeline templates` may run at the same time. Log: stdout and `reports/phase4/pipeline-refresh.log`.
8. **Safari sites**: no Safari side script is needed for new addresses. Refresh queues them as `pending` on the site as it is. A `crawling` + `safari` site goes to the plain pass; a block there follows the existing pause → headless test → `needs_po` chain. A `browser` site keeps its status; its pending rows are taken by `fetch.challenge_sites batch`, as before.

## Commands

```bash
./venv/bin/python -m pipeline status                                 # one status line, read-only
./venv/bin/python -m pipeline migrate --db state/crawl-new.db --dry-run
./venv/bin/python -m pipeline migrate --db state/crawl-new.db --apply
./venv/bin/python -m pipeline run --hours 1                          # Ship 5: enqueue, plain + headless download, upload, register
./venv/bin/python -m pipeline run --hours 1 --no-plain               # Ship 2 run: headless, upload, register; Ship 5b: drain-only restart
./venv/bin/python -m pipeline run --hours 1 --chrome --start         # Ship 5d: PO Chrome batch first, then automated work alone (interactive terminal)
./venv/bin/python -m pipeline run --hours 1 --chrome --end           # Ship 5b/5c: PO Chrome batch by the end (automated work ends 120 s early)
./venv/bin/python -m pipeline run --hours 1 --chrome --interleaved   # Ship 5b: one PO Chrome batch per cycle (PO at the machine)
pipeline/run-ship1.sh --hours 1                                      # same, kept awake by caffeinate
./venv/bin/python -m pipeline templates status                     # Ship 5g: template lane (see "Templates lane")
./venv/bin/python -m pipeline refresh status                       # Ship 6: URL-supply lane (see "URL-supply lane")
./venv/bin/python -m pipeline po --list                              # list only
./venv/bin/python -m pipeline po --sites 20                          # PO at the screen; network
pipeline/run-ship1.sh --hours 1 --no-plain --no-register             # Ship 2 step 3 run: headless + upload
./venv/bin/python -m pipeline legacy-hygiene                         # Ship 4: counts only
./venv/bin/python -m pipeline legacy-hygiene --apply                 # Ship 4: writes state/legacy-hygiene.db
./venv/bin/python -m pipeline harvest-redirects                      # Ship 4: counts only
./venv/bin/python -m pipeline harvest-redirects --apply              # Ship 4: writes state/crawl-new.db
/usr/bin/python3 phase4/cc-headless/cc_loop_v2.py --dry-run          # Ship 4: re-screen on a copy of state.json
```

`run` options: `--pool-size` (Chrome pages at once; default `fetch.playwright_contexts` = 10), `--sites-at-once`, `--sample 5`, `--need 3`, `--pass-limit 100`, `--min-free-gb 15`, `--status-every 60`; Ship 2: `--census-workers`; Ship 5: `--pass-budget-min 60`, `--no-plain`, `--no-enqueue`, `--no-upload`, `--no-register`; Ship 5b, 5d: `--chrome` with `--start`, `--end` or `--interleaved`. Ship 5e flags `--apply-templates`, `--learn-templates`, `--learn-limit`, and Ship 5f `--week-target`, `--pace-margin`, `--save-settings`: refused since Ship 5g (exit 2, pointer to `pipeline templates`). A lock file `state/crawl-new.db.pipeline.lock` refuses a second `run` on the same database while a run holds it (`fcntl.flock` in `pipeline/run.py`, `run_lock`). The file is created on the first run and is never deleted; the lock is released when the run ends, so the file existing after a run is normal.

## Finish Ship 1 (PO runs; updated 06-DEC)

**In plain words.** Sites that bot checks paused are tested in headless Chrome. Sites that pass are downloaded. Sites that fail go to a manual review list. It works only on the live `state/crawl-new.db`.

Ship 1 is finished when all five are true and written in the live record below:

1. `migrate --apply` has run on `state/crawl-new.db`.
2. One `pipeline run --hours 1` (or longer) has ended with a recorded stop reason and no crashed worker.
3. The headless pass rate (sites passed / sites tested) is recorded.
4. Downloads per hour are recorded from `reports/phase4/pipeline-ship1-status.log`.
5. The small-site rule (Known gaps) has a written PO ruling.

The run stopping is not the end. Ship 1 is finished only when the run has printed a stop reason and these five items are written in the live record.

Upload and register are **not** part of finishing Ship 1. They are Ship 2 and each needs its own go.

Run from the repo root. Paste each output into the chat. Cursor writes it into the live record below in the same turn and ticks the matching line in `pipeline/POST-RUN-CHECKLIST.md`.

### Step 0. Check that nothing else is running (read-only)

```bash
ps aux | grep -E "challenge_sites|overnight_capture|capture_loop|pipeline" | grep -v grep
ls state/crawl-new.db.pipeline.lock
```

What this does: looks for running capture or pipeline processes, and lists the lock file. It writes nothing. Only a running `pipeline run` process holds the lock; the file itself stays after every run.

Paste back any process lines. Start step 3 only when none of those processes runs. The lock file may or may not exist: it is a 0-byte file that stays after every run. What matters is that no `pipeline run` process appears in the `ps` output. Run the two lines one after the other, exactly as printed. Do not join them with the word "and".  

PO: re_loop|pipeline" | grep -v grep  ls: state/crawl-new.db.pipeline.lock: No such file or directory

### Step 1. Status line (read-only)

```bash
./venv/bin/python -m pipeline status
```

What this does: prints one line of counts. It writes nothing.

Paste back the one status line.  
PO: needs_headless 0 sites / 0 pending · headless 0 sites / 0 pending · needs_po 0 sites / 0 pending · paused 147 sites / 10,278 pending · to upload 54,596 · free 220 GB

### Step 2. Migrate dry-run (read-only)

```bash
./venv/bin/python -m pipeline migrate --db state/crawl-new.db --dry-run
```

Paste back the output. It says how many `paused` sites would move to `needs_headless`, and how many pending URLs they hold. Nothing is written.  

Po: migrate dry-run on state/crawl-new.db

  paused 147: latest pause challenge 139, throttle 8, backpressure 0, none 0; to needs_headless 139 (9,385 pending URLs)

  dry-run: nothing written

### Step 3. Migrate apply (writes `state/crawl-new.db`)

```bash
./venv/bin/python -m pipeline migrate --db state/crawl-new.db --apply
```

What this does: changes the status of challenge-paused sites in the live database, from `paused` to `needs_headless`. Throttle-paused sites stay `paused`. Done on 06-DEC: it moved 139 sites.

Paste back the output (sites moved, pending URLs).  

PO: migrate apply on state/crawl-new.db

  paused 146: latest pause challenge 139, throttle 7, backpressure 0, none 0; to needs_headless 139 (9,385 pending URLs)

  moved 139 site(s) paused -> needs_headless 

### Step 4. The run (network; writes `state/crawl-new.db`)

```bash
pipeline/run-ship1.sh --hours 1
```

What this does: keeps the Mac awake and repeats three things: the headless test of each `needs_headless` site, the headless download of each site that passed, and a check for work left. Downloaded pages go to the staging files. It uses the network and writes the live database.

You do not need to sit with it. Leave the terminal open. It stops on the first of: `--hours` reached, free disk below 15 GB, Ctrl-C, or no site left waiting. A line with the counts prints every minute.  
  
PO: 2026-12-06T09:49:16+00:00 status: needs_headless 2 sites / 0 pending · headless 66 sites / 2 pending · needs_po 71 sites / 3,303 pending · paused 7 sites / 589 pending · to upload 60,096 · free 219 GB

2026-12-06T09:49:19+00:00   recipe gate: ingredient_marker 373 · recipe_jsonld 5,125 · recipe_links 13 · reject:no_recipe_content 559

2026-12-06T09:49:19+00:00 pipeline run end (nothing waiting): {'moved': 0, 'pass': 66, 'fail': 71, 'pages': 6082, 'cycles': 1}

2026-12-06T09:49:19+00:00 status: needs_headless 2 sites / 0 pending · headless 66 sites / 0 pending · needs_po 71 sites / 3,303 pending · paused 7 sites / 589 pending · to upload 60,098 · free 219 GB

2026-12-06T09:49:19+00:00 not started here: upload (./venv/bin/python -m fetch.upload_new), register (./venv/bin/python -m phase4.markup_census --add-new), PO's Chrome (./venv/bin/python -m pipeline po)

What is left over after it stops:

- Sites in `needs_po`, waiting for your review.
- Sites still in `needs_headless`, if the run stopped early.
- Downloaded pages that are not uploaded. Upload and register are Ship 2, each its own go.
- The 8 throttle-paused sites, which stay `paused` by design.
- The 3,320 pages from the manual Chrome batch. They are not in any Ship 1 number.
- The lock file `state/crawl-new.db.pipeline.lock` stays after every run. It does not block the next run once the process has ended.

When it ends, paste back the last 15 lines of the terminal, and the output of:

```bash
tail -20 reports/phase4/pipeline-ship1-status.log
```

### Step 5. Post-run queries (read-only)

Run sections 1 to 5 of `pipeline/POST-RUN-CHECKLIST.md` and paste back the output of each query. They are read-only.

How the results are checked:

- The status log (`tail -20`, step 4): the stop reason and any crashed worker.
- Pass rate = sites passed / sites tested, from `reports/phase4/pipeline-headless-classify.csv` (checklist section 3).
- Downloads per hour, from the status log.
- The `needs_po` count and a 5-site spot check (checklist section 4).

### Step 6. Small-site ruling

Write one sentence in chat, in this form: "A site with fewer than 3 pending URLs passes when …". This closes the first item under Known gaps.

What you decide at the end, besides this ruling:

- Whether the `needs_po` review happens now or later.
- Whether Ship 2 (upload and register) gets its go. That is a separate decision.

### Optional, not needed to finish Ship 1

```bash
./venv/bin/python -m pipeline po --list
```

Lists the `needs_po` sites and writes nothing to the database. `pipeline po --sites 20` needs you at the screen: it opens the manual Chrome review for sites in `needs_po`, and your clicks decide each site. Do it after the run, not during it.

If step 4 stops early or a site never leaves `needs_headless`, paste the last 40 lines of `reports/phase4/pipeline-ship1-status.log` and stop. Do not rerun.

### Live record (filled by Cursor from the PO's pastes)

**Already recorded**

- **Dry-run on a copy of `crawl-new.db` (copy taken 05-DEC 22:18):** paused 180; latest pause challenge 171, throttle 9; 171 would move to `needs_headless`, holding 17,841 pending URLs.
- **Dry-run on production (PO paste, 06-DEC):** paused 161; challenge 154, throttle 7, backpressure 0, none 0; 154 would move, holding 12,777 pending URLs.
- **Manual Chrome batch, `challenge_sites` (not `pipeline`), PO paste, 06-DEC:** 20 sites, 3,320 downloaded, 723 not a recipe, 274 failed, 304 still to download, 18.1 minutes. No dialog crash and no TypeError. Per-site rows: `reports/phase4/challenge-sites-runs.csv`.

**To fill from your pastes** (each line is written by Cursor, with date and source)

- Step 1, status line (PO paste, 06-DEC, before apply): needs_headless 0 sites / 0 pending · headless 0 sites / 0 pending · needs_po 0 sites / 0 pending · paused 147 sites / 10,278 pending · to upload 54,596 · free 220 GB.
- Step 2, dry-run before apply (PO paste, 06-DEC): paused 147; latest pause challenge 139, throttle 8, backpressure 0, none 0; 139 would move to `needs_headless`, holding 9,385 pending URLs. Nothing written.
- Two sites deleted (PO, 06-DEC, reported in chat, not checked by Cursor): dead and non-recipe sites, removed from the reject page. This accounts for the 139 moved by apply and the 137 waiting when the run started.
- Domain deletion (PO, 06-DEC, reported in chat, not checked by Cursor): `simplemomrecipes.com` was deleted from the reject page. Its 262 failed rows and whether they were removed are not verified.
- `fetch.challenge_sites list` (PO ran it, 06-DEC 13:38; Cursor read `reports/phase4/challenge-sites.csv`): 43 sites with pending URLs, 265 pending in total. 2 are `paused`: `memusclenutrition.com.au` (85 pending, 0 kept; the PO has flagged it for rejection, still `pending` on the reject list) and `zeroforlife.com` (17 pending, 10 failed; the 05-DEC test in v2 §1.3 lists it as "Under Construction"). 41 are `browser`, each with 1 to 7 pending URLs and hundreds kept. The command only lists sites that still have pending URLs, so it cannot show the 7 throttle-paused sites counted at step 3. Where the other 5 went is not checked: deleted, 0 pending, or reopened.
- Step 0, nothing else running (PO paste, 06-DEC, in step 0 above): the paste ends with the echoed end of the `ps` command line, then `ls: state/crawl-new.db.pipeline.lock: No such file or directory`. No process lines are shown. Read as: no matching process and no lock file. Cursor's earlier note that step 0 was invalid was wrong; it misread the echoed command line as a joined command.
- Step 3, migrate apply (PO paste, 06-DEC): paused 146; latest pause challenge 139, throttle 7, backpressure 0, none 0; to needs_headless 139 (9,385 pending URLs); moved 139 site(s) paused -> needs_headless. Dry-run at step 2 said paused 147 and throttle 8, so one throttle-paused site is unaccounted for (not checked; cause unknown).
- Step 0 lock check (Cursor, read-only, 06-DEC): `state/crawl-new.db.pipeline.lock` is absent, matching the PO's step 0 paste. After the run it exists: 0 bytes, created 10:15:57 CET, when the run started (PO `ls -lT`, 06-DEC 13:35). `pipeline/run.py` `run_lock` takes `fcntl.flock` on that file and releases it on exit, and never deletes it. So it does not block the next run. Cursor's earlier statements that it should be absent, and that it stays only after a crash, were wrong.
- Step 4, run (Cursor read of `reports/phase4/pipeline-ship1-status.log`, 06-DEC; the PO's terminal paste has not been received): started 09:15:57 UTC, ended 09:49:19 UTC (33 min 22 s). Stop reason: "nothing waiting", in cycle 1. Totals: moved 0, pass 66, fail 71, pages 6,082. The run was started with `--hours 3` on purpose (PO, 06-DEC), to be sure it completed. It finished at 33 min, before the limit, with nothing waiting. Ship 1 did not start upload, register or `pipeline po`, as the log's last line says.
- Step 4, crashed workers: none in the log. Checked by searching it for "Traceback", "crash" and "Error"; none found.
- Step 5 (checklist §3), headless pass rate (Cursor count of `reports/phase4/pipeline-headless-classify.csv`, 137 rows): tested 137, passed 66 (48.2%), failed 71.
- Step 5, among the failed sites, how many had fewer than 3 pending URLs (Claude Code count of the classify CSV, 06-DEC): 16 of 71 (9 sampled 1 page, 7 sampled 2). The other 55 sampled 4 or 5 pages. Of the 71 failed sites, 60 had 0 recipe pages, 3 had 1 and 8 had 2.
- Step 4, downloads per hour (Claude Code, 06-DEC): the log's `pages` 6,082 in 33 min 22 s, about 10,900 per hour. `urls` rows of headless sites with `fetched_at` from 09:15:57 UTC: fetched 5,502 (about 9,900 per hour), rejected 559, skipped 54, failed 10.
- Step 5 (checklist §4), `needs_po` count and the 5-site spot check (Claude Code, read-only, 06-DEC): the database holds 71 `needs_po` sites with 3,303 pending URLs, matching checklist §1. `reports/phase4/pipeline-needs-po.csv` does not match. It is the 05-DEC test file with 2 fixture rows (big.com, small.com), and `pipeline po --list` has not been run since. The 5-site spot check has not been done: it opens sites in a browser, which is a network step.
- Step 5 (checklist §1), status × fetch_tier (Claude Code, read-only, 06-DEC): crawling/T1 16,839 · browser/T1 107 · needs_po/T1 71 · queued/T1 71 · crawling/headless 66 · rejected/T1 29 · paused/T1 7 · queued/T2 6 · crawling/T2 4 · crawling/safari 2 · done/safari 2 · needs_headless/T1 2 · browser/safari 1 · seed-run/T1 1. The 2 `needs_headless` sites have 0 pending URLs (status log, last line), so the test did not take them up.
- Step 5 (checklist §2), events since 05-DEC 20:00 UTC (Claude Code, read-only, 06-DEC): pipeline_migrate_needs_headless 139 (09:07:01) · pipeline_headless_fail 71 (09:16:00–09:19:22) · pipeline_headless_pass 66 (09:16:04–09:19:03) · challenge_solved_by_po 40 (08:13–08:30, before the run) · rejected_domain 2 (09:04–09:06) · auto_pause_throttled 1 (08:40, before the run). No `auto_pause_challenge_rate` event, and no headless site moved to `needs_po` during the download.
- Step 5 (checklist §5), `urls` of `fetch_tier = 'headless'` sites, all time (Claude Code, read-only, 06-DEC): fetched 5,502 · failed 2,866 · rejected 559 · skipped 210 · uploaded 7. Only 10 of the failed rows date from the run. The older ones mostly have `last_error` http_403 (2,582) or ConnectTimeout (264).
- Step 6, small-site rule ruling (PO, 06-DEC): "OK" to the proposed wording, which is: a site with fewer than 3 pending URLs passes when every sampled page passes. Same as the code (`needed()` in `pipeline/headless.py` returns `min(3, pages sampled)`). All five items under "Finish Ship 1" are now recorded.
- What the 71 are (PO asked for plain words, 06-DEC): the 71 sites with the log word `fail` are the sites on the manual list. They are status `needs_po`, which means "sent to PO review", not "failed". `pipeline po` is the command that opens them. Cause per site: `reports/phase4/pipeline-headless-classify.csv`; for 60 of the 71 no sampled page was a recipe page (Claude Code count, above). The 43 `paused` or `browser` sites from `challenge_sites list` are a different list, read by `challenge_sites`, not by `pipeline po`.
- `pipeline po --sites 20` (PO ran it after the 71 were identified, reported in chat 06-DEC; result not received): `reports/phase4/challenge-sites-runs.csv` has no rows after 11:49:04 UTC, which is the earlier `challenge_sites batch`, so Cursor has no figure. Waiting for the PO's paste of the run output, or of `pipeline status`.
- `./venv/bin/python -m pipeline status` (PO paste, 06-DEC, about 13:51 CET, after the upload and `pipeline po` commands were given): needs_headless 2 sites / 0 pending · headless 66 sites / 0 pending · needs_po 71 sites / 3,303 pending · paused 1 site / 17 pending · to upload 14,251 · free 217 GB. Read by Cursor as: `needs_po` is unchanged, so this paste does not show `pipeline po` moving any site out of `needs_po`. `paused` fell from 7 sites / 589 pending (06-DEC 09:49 line above) to 1 site / 17 pending. `to upload` fell from 60,096 to 14,251. The paste does not say whether the upload finished, and does not say which sites left `paused`. Not checked by Cursor.
- Upload (PO paste, 06-DEC 13:54 CET): "uploaded 0, mirrored 0, failed 0, staging 0.17GB, backpressure=none" (the last pass had nothing left). Cursor read-only query of `state/crawl-new.db`, 06-DEC about 13:56 CET: no `fetched` rows left; 469,034 rows `uploaded`, all with `gcs_html` under `new/`.
- Register, `phase4.markup_census --add-new` (PO paste, 06-DEC 14:40 CET): 62,663 pages scanned in 63 s, rows added to `state/phase4.db` table `page`. Markup: jsonld 60,916 (97.2%) · plugin-only 1,083 (1.7%) · none 345 (0.6%) · microdata 319 (0.5%).
- Manual review batch, `fetch.challenge_sites batch --sites 20` (Cursor read of `reports/phase4/challenge-sites-runs.csv`, rows at 13:03:42 UTC, 6.2 min; the PO's terminal paste has not been received): 20 sites, all answered `ok`. 18 ended `browser`, 2 ended `paused` (`chatfieldcsa.org` 157 pending, `waitrose.ae` 47 pending). Cursor's hand sum of the rows: 651 downloaded, 840 not a recipe, 102 failed. All 20 had a `pipeline_headless_fail` event, so they came from the 71 (read-only query: 18 of those are now `browser`). Status after, read-only query 06-DEC about 14:45 CET: `needs_po` 51 sites / 1,505 pending (was 71 / 3,303) · `browser` 130 sites / 163 pending · `paused` 3 sites / 221 pending (`zeroforlife.com` 17 plus the two above).
- Non-food sites among the 71 (PO, 06-DEC, in chat): "c. 6-8 from that 71 are not food sites". Candidates from the batch rows, with zero pages kept and every other page rejected as not a recipe: `thebuyguide.com`, `louistellier.fr`, `sharkninja.com`, `portugal.com`, `quebecyachting.ca`, `8fit.com` (this is Cursor's inference from the CSV; the PO's own list decides).
- Sites to ignore going forward (PO, 06-DEC, in chat): `pandadoc.com` and `memusclenutrition.com.au`, both on the reject list as `pending`. They are only ignored by the code once Apply sets their status to `rejected`. Until then `fetch.challenge_sites` still lists `memusclenutrition.com.au` (status `paused`, 85 pending).

Counts in the three recorded entries will differ from production at apply time, because the manual Chrome batches move sites out of `paused`. Always use the step 2 dry-run, not these.

Why the 3,320 downloaded pages are not in the Ship 1 numbers: `challenge_sites batch` is the old manual path. Ship 1 numbers come only from `pipeline run`.

## Finish Ship 2 (PO runs; written 06-DEC)

**In plain words.** `pipeline run` can now also send the downloaded pages to GCS (`--upload`) and add them to the page table that later steps read (`--register`). Both are off unless the flag is given. Without them the run is the same as Ship 1. The PO runs every live step.

Ship 2 is finished when all five are true and written in the live record below:

1. The one-off upload and register of the pages already waiting (PO decision 6, 06-DEC) are recorded as done.
2. One `pipeline run --hours 1 --upload` has ended with a recorded stop reason; its `uploaded` and `upload failed` totals are recorded.
3. One `pipeline run --hours 1 --upload --register` has ended with a recorded stop reason; the scan's exit code and `to register` before and after are recorded.
4. The time the scan took during that run is recorded (the first live number for the 8-worker scan next to headless Chrome).
5. Sections 8 to 10 of `pipeline/POST-RUN-CHECKLIST.md` are recorded for both runs.

The run printing a stop reason is not the end. Ship 2 is finished only when these five items are written in the live record.

What the code does when no site has pending work (read from `pipeline/run.py`, not run live): the run does one cycle, stops on "nothing waiting", then does the final upload drain and the final scan. So the runs below still upload and register even if the headless sites have nothing left to download.

Run from the repo root. Paste each output into the chat. Cursor writes it into the live record below.

### Step 0. One-off upload and register recorded (PO decision 6)

```bash
./venv/bin/python -m pipeline status
```

What this does: prints one status line, read-only. Ship 2 adds `to register` to it.

The one-off upload (`./venv/bin/python -m fetch.upload_new`) is done when `to upload` is near 0 and the upload command has returned to the prompt. The one-off register (`./venv/bin/python -m phase4.markup_census --add-new`) is done when it has returned to the prompt and `to register` is 0.

Paste back: the status line, and the last 10 lines of each one-off command if they are still in the terminal.

### Step 1. Check that nothing else is running (read-only)

```bash
ps -axo pid,etime,command | grep -E "pipeline run|upload_new|markup_census|challenge_sites|overnight_capture" | grep -v grep
```

What this does: lists any process that writes `state/crawl-new.db` or `state/phase4.db`. An empty answer means nothing is running.

```bash
ls -lT state/crawl-new.db.pipeline.lock
```

What this does: shows the lock file. It exists after every run since 06-DEC and does not mean a run is going.

Paste back: both outputs. If the first one lists a process, stop here.

### Step 2. Upload go (PO, in chat)

The PO writes the go in chat before step 3. Proposed wording (spec, "Decisions status" 1): "Go: `pipeline run --upload` may call `fetch.upload_new` against `state/crawl-new.db` and GCS prefix `new/`. Valid for the runs I start."

### Step 3. Run with upload (network and GCS; writes `state/crawl-new.db`)

```bash
pipeline/run-ship1.sh --hours 1 --upload
```

What this does: the Ship 1 run, plus an upload drain after each cycle and once at the end. Uploaded pages go to GCS `new/` and `mirror/new/`. The start line ends with `ship2: upload`. Every drain prints `upload: uploaded N failed N locked N`.

What is left over: rows that failed to upload stay `fetched` and are retried by the next drain. Sites the upload brake paused are set back to `crawling` when staging falls under the cap. Nothing is registered.

How it is checked: the run-end line (`uploaded N · upload failed N`), then checklist sections 8 and 9.

Paste back: the last 15 lines of the terminal, and:

```bash
tail -20 reports/phase4/pipeline-ship1-status.log
```

### Step 4. Post-run queries after step 3 (read-only)

Run sections 8 and 9 of `pipeline/POST-RUN-CHECKLIST.md`. Paste back each output.

### Step 5. Run with upload and register (network, GCS; writes `state/crawl-new.db` and `state/phase4.db`)

```bash
pipeline/run-ship1.sh --hours 1 --upload --register
```

What this does: as step 3, and every third cycle and once at the end, when `to register` is above 0, it runs the page scan with 8 workers. The scan writes `state/phase4.db` table `page` and, when it scanned at least one page, a `reports/phase4/page-scan-<date>.md` file. Every scan prints `register: N to register`, then `register: exit N; to register now N`.

What is left over: pages uploaded after the last scan wait for the next run. A scan that exits non-zero leaves its pages in `to register`.

How it is checked: the `register:` lines, checklist sections 8 to 10, and the time between the `register: N to register` line and the next `register: exit` line (item 4 above).

Paste back: the last 15 lines of the terminal, and:

```bash
grep -E "register|upload:" reports/phase4/pipeline-ship1-status.log | tail -20
```

### Step 6. Post-run queries after step 5 (read-only)

Run sections 8 to 10 of `pipeline/POST-RUN-CHECKLIST.md`. Paste back each output.

If a run stops early, or a `register: exit` line shows a non-zero code, paste the last 40 lines of `reports/phase4/pipeline-ship1-status.log` and stop. Do not rerun.

### Ship 2 live record (filled by Cursor from the PO's pastes)

- Step 0, one-off upload and register: not received.
- Step 1, nothing running: not received.
- Step 2, upload go: not given.
- Step 3, run with upload: not run.
- Step 5, run with upload and register: not run.
- Scan time next to headless Chrome: not measured.

## Finish Ship 4 (PO runs; written 07-DEC)

**In plain words.** Ship 4 keeps the template code as it is (Option C): `domain_run.py`, `remeasure_loop.py`, `cc_loop.py`, `make_manifest.py`, `apply.py`, `checks.py`, `score.py`, `fetch/queue_s2_batch.py` and `phase5/loader_v2.py` are unchanged, so finished templates are not extracted again. Three new pieces:

1. `pipeline legacy-hygiene` copies from the old `join.db` / `verify.db` what later URL work needs: dead URLs, dead hosts, and `verify.db` seed URLs held nowhere. It writes `state/legacy-hygiene.db`.
2. `pipeline harvest-redirects` queues English moved-recipe addresses (old recipe URLs that redirect to a new recipe URL) into `state/crawl-new.db` as `pending`, `discovered_via = 'legacy_redirect'`.
3. `phase4/cc-headless/cc_loop_v2.py` is `cc_loop.py` plus #597: sites once skipped for too few English pages are screened again (Python, no model); those that now pass get a template session.

The 792 templates never applied (#266) need no code: `remeasure_loop.py` already offers them (Step 0, v2 §1.8). Live slice 3 runs it.

**Dry runs, read-only on the live files (CC, 07-DEC).**

- `legacy-hygiene`: 980,112 dead URLs; the `join.db` and `verify.db` sets are the same URLs (0 only in either). 8 dead hosts. 790,550 of 1,001,176 `verify.db` seed URLs are held nowhere.
- `harvest-redirects` (without `state/legacy-hygiene.db`): 97,956 source rows, 84,536 distinct targets, held: 8,515 in `phase5.db`, 1,083 in `phase4.db`, 125 in `crawl-new.db`; **74,813 before the `do_not_chase` rule** (Step 0 figure reproduced); 1,379 share a canonical URL with another target; **73,434 to queue**, all on existing domains (0 new). By domain status: `queued` 67,255, `crawling` 3,171, `seed-run` 2,683, `browser` 325. 4 `verify.db` redirects are unclassified (all `pinchofyum.com`, upper-case to lower-case address) and not queued.
- `cc_loop_v2.py --dry-run`: 161 `skipped_screen` entries, 156 for page count; re-screen: **31 pass, 125 still fail**; 174 candidates after the re-screen.

**`queued` domains (PO 07-DEC, #598: "these are all active, live recipes that we need to capture").** 67,255 of the 73,434 targets are on 30 domains with status `queued`, which the plain download pass does not take (`crawl/a6_fetch.py` `PLAIN_PASS_SQL`, `crawling` only). Since `66f497c49`, `harvest-redirects --apply` sets those 30 domains to `crawling`; other statuses are not changed. Their 138,631 old addresses stay `skipped` (`last_error` "H-29: old-store URL … not fetched (PO 20-OCT)").

Run from the repo root. Paste each output into the chat.

### Slice 1. Export the old-database hygiene tables (writes `state/legacy-hygiene.db`)

```bash
./venv/bin/python -m pipeline legacy-hygiene --apply
```

What this does: reads `join.db` and `verify.db` read-only and writes `state/legacy-hygiene.db` (about 1.8 M rows; built under a temporary name, then renamed).

Paste back: the whole output.

### Slice 2. Queue the moved-recipe addresses (writes `state/crawl-new.db`)

```bash
./venv/bin/python -m pipeline harvest-redirects
```

What this does: counts only, now with the `do_not_chase` rule (needs slice 1). Prints how many targets the rule removes.

```bash
./venv/bin/python -m pipeline harvest-redirects --apply
```

What this does: inserts the counted URLs as `pending`; refuses without `state/legacy-hygiene.db`. Sets the 30 `queued` target domains to `crawling`. One event `pipeline_harvest_redirects`.

Paste back: both outputs.

### Slice 2b. Download the moved-recipe addresses (network; writes `state/crawl-new.db` and staging)

Needs slice 2 `--apply`. Each command needs its own PO go.

First, a capped Cookpad run. `cookpad.com` holds 56,925 of the 73,434 addresses. At the configured 1 request per second per site (`config.yaml` `politeness.default_crawl_delay_s`), all of it takes about 16 hours at least. Bot checks and download speed on Cookpad are not measured.

```bash
./venv/bin/python -m crawl.a6_fetch --domain cookpad.com --pass-limit 50 --budget-min 30
```

What this does: downloads only `cookpad.com` pending addresses for 30 minutes (at most about 1,800 requests), then stops handing out turns. Unfinished rows stay `pending`. `--budget-min` was added for this (`run_pass` `budget_s`). Pages are not uploaded by this command.

```bash
./venv/bin/python - <<'EOF'
import sqlite3
c = sqlite3.connect("file:state/crawl-new.db?mode=ro", uri=True)
for r in c.execute("SELECT status, substr(last_error,1,40), COUNT(*) FROM urls WHERE domain='cookpad.com' "
                   "AND discovered_via='legacy_redirect' GROUP BY 1,2 ORDER BY 3 DESC"):
    print(*r, sep=" | ")
print(*c.execute("SELECT status, fetch_tier FROM domains WHERE domain='cookpad.com'").fetchone(), sep=" | ")
EOF
```

What this shows: how many Cookpad addresses were fetched, failed or are still pending, with the error, and whether `a6_fetch` paused the site for bot checks.

Then the normal capture run, without new enqueues:

```bash
./venv/bin/python -m fetch.overnight_capture_v2 --hours 10 --no-enqueue
```

What this does: downloads and uploads pending addresses on all `crawling` sites, the harvested addresses included. `--no-enqueue` adds no new S2 addresses; the run stops when nothing is pending. It is not limited to the harvested addresses: 5,022 other addresses were pending on `crawling` sites (read 07-DEC: 4,999 `new:s2`, 21 `pathcrawl`, 2 `seed:recipes-index`).

Not covered by either command: 3,008 harvested addresses on sites that a run takes only when it names them: `bonappetit.com` (`seed-run`, 2,683), and `picky-palate.com` 142, `davidlebovitz.com` 138, `rasamalaysia.com` 42 and `twopeasandtheirpod.com` 3 (all `browser`: 4 of the 158 sites the PO cleared in Chrome; all 158 have 0 pending today, these addresses are new). `browser` sites download through the PO's Chrome run, `./venv/bin/python -m fetch.challenge_sites batch`; `bonappetit.com` (`seed-run`) through a named `a6_fetch --domain bonappetit.com` run with the PO login session (`SEED-DOMAINS-PLAN-22OCT2026.md`).

Paste back: each output.

### Slice 3. Apply templates to new and never-applied sites (writes `state/cc-templates.db`)

Since Ship 5g the same apply runs from `./venv/bin/python -m pipeline templates apply --hours N`, and slices 4–5 from `pipeline templates learn --count N` (section "Templates lane (Ship 5g)"); the hand commands below still work.

```bash
/usr/bin/python3 phase4/cc-headless/remeasure_loop.py --dry-run
```

What this does: lists the due domains (1,556 on 07-DEC, Step 0), runs nothing.

```bash
/usr/bin/python3 phase4/cc-headless/remeasure_loop.py --hours 1
```

What this does: runs `domain_run.py` on due domains for one hour, largest new-page count first; each finished run is committed locally.

Paste back: the last 20 lines of `phase4/cc-headless/loop/remeasure.log`.

### Slice 4. One template session through `cc_loop_v2.py` (model session; writes `state/cc-templates.db`)

```bash
/usr/bin/python3 phase4/cc-headless/cc_loop_v2.py --templates-only --limit 1
```

What this does: re-screens the 156 page-count skips (writes `loop/state.json`), then starts one headless template session on the first candidate, paced on `/usage` and `loop/pace.json`.

Paste back: the last 30 lines of `phase4/cc-headless/loop/loop.log`.

### Slice 5. Autonomous learning within `week_target`

```bash
caffeinate -is nohup /usr/bin/python3 phase4/cc-headless/cc_loop_v2.py --templates-only > phase4/cc-headless/loop/stdout.txt 2>&1 &
```

What this does: template sessions on every candidate until none are left or the week cap in `loop/pace.json` stops it.

Paste back: `tail -30 phase4/cc-headless/loop/loop.log` after the first hour.

### Ship 4 live record

- Slice 1, hygiene export: **run by the PO 07-DEC (afternoon)**. 980,112 `do_not_chase_url` rows (`join.db` and `verify.db` identical, 0 in either only); 8 `legacy_domain` rows; 1,001,176 seed rows, 790,550 `verify_seed_unharvested`; wrote `state/legacy-hygiene.db`. Matches the dry run.
- Slice 2, dry run with `do_not_chase` and `--apply`: **run by the PO 07-DEC (afternoon)**. The rule removed 1 target (74,813 before; 1,379 same canonical URL); 73,433 to queue, all on existing domains; 30 `queued` domains set to `crawling`; 4 unclassified (`pinchofyum.com` case changes), not queued. Apply: 73,420 `urls` rows inserted, 13 ignored (`url_hash` already present); 73,420 + 13 = 73,433, equal to the dry run. Cursor read-only check of `state/crawl-new.db` afterwards: 73,420 rows `pending` with `discovered_via='legacy_redirect'`; one `pipeline_harvest_redirects` event. By domain status and tier: `crawling`/`T1` 45 domains 69,303 rows; `crawling`/`T2` 4 domains 892; `crawling`/`headless` 1 domain 221; `seed-run` 1 domain 2,679 (`bonappetit.com`); `browser` 4 domains 325. Largest: `cookpad.com` 56,925, `bonappetit.com` 2,679, `lovefood.com` 1,810, `landolakes.com` 1,387, `closetcooking.com` 1,313, `deliaonline.com` 1,046.
- Slice 2b, Cookpad capped run and capture run: not run.
- Slice 3, `remeasure_loop.py --hours 1`: not run.
- Slice 4, one `cc_loop_v2.py` session: not run.
- Slice 5, autonomous run: not run.

## Finish Ship 5 (PO runs; written 07-DEC)

**In plain words.** One command now does what `fetch.overnight_capture_v2` and `pipeline run --upload --register` did: it adds S2 addresses, downloads plain and headless sites, uploads, and registers. A site that bot-checks in the plain pass is tested in headless Chrome in the same run. The PO starts the run; starting it is the go for the network, GCS upload, `state/crawl-new.db` and `state/phase4.db` writes it contains, as for the old script.

Run from the repo root. Paste each output into the chat. Cursor writes it into the live record below.

Updated 08-DEC for Ship 5b. The manual process check is gone: `pipeline run` refuses to start next to `overnight_capture_v2`, `capture_loop` or another `pipeline run` on the same database, and prints why.

### Step 1. Counts before the run (read-only)

```bash
./venv/bin/python -m pipeline status
./venv/bin/python - <<'EOF'
import sqlite3
c = sqlite3.connect("file:state/crawl-new.db?mode=ro", uri=True)
print("legacy_redirect rows by status:")
for r in c.execute("SELECT status, COUNT(*) FROM urls WHERE discovered_via='legacy_redirect' GROUP BY 1 ORDER BY 2 DESC"):
    print("  ", *r, sep=" ")
p = sqlite3.connect("file:state/phase4.db?mode=ro", uri=True)
print("phase4.db page rows, store new:", p.execute("SELECT COUNT(*) FROM page WHERE store='new'").fetchone()[0])
EOF
./venv/bin/python -m pipeline migrate --dry-run
```

What this does: prints the status line (`plain`, `to upload`, `to register` among others), the harvested rows by status, the `phase4.db` page count for store `new`, and how many `paused` sites have a bot check as their latest pause. All read-only.

### Step 2. The run (network, GCS; writes `state/crawl-new.db`, `state/phase4.db`, staging)

Updated 08-DEC for Ship 5d. Start it from an interactive terminal window (not a background job), so Enter / `s` / `q` reach Chrome's prompt.

```bash
pipeline/run-ship1.sh --hours 0.167 --chrome --start
```

What this does: `pipeline run` for 10 minutes of wall clock, kept awake by `caffeinate`. The upload starts first and runs the whole time next to the downloads (`recover: upload N` for rows earlier runs left). Then the PO's Chrome opens for the `needs_po` sites (or the log says there is none): Enter when a site's recipe page shows, `s` + Enter to skip a site, `q` + Enter to end the batch. Each site waits at most 300 s (less near the deadline). The upload pauses while Chrome is open. After the batch the PO can leave; the rest runs alone. The page scan runs once if `to register` is above 0. Then each cycle: enqueue when plain pending is low, a plain download slice (at most 5 minutes), migrate, headless test, headless download; the page scan every third cycle. At 10 minutes automated work stops: nothing new starts, work in flight gets up to 60 s. If Chrome is still open at 10 minutes, it is stopped too (`chrome: stopped, wall clock`). The status lines start with `wall Ns / budget 601s` and show `chrome batches N`. The end line prints the stop reason and `plain URLs N · ... · uploaded N · register runs N · Chrome batches N`.

Templates are not part of this command since Ship 5g; run them in a second terminal with `./venv/bin/python -m pipeline templates apply --hours 0.167` (and `templates learn --count N` only when a model session is wanted).

Staged pages not uploaded by 10 minutes stay `fetched` for the next run. `--chrome --end` instead stops automated work at 8 minutes and opens Chrome then, cut at 10 minutes. Without `--chrome`, the same command runs automated work for the full 10 minutes and opens no Chrome.

What is left over: rows not reached stay `pending`; rerun the same command to go on.

Paste back: the last 20 lines of the terminal and

```bash
tail -20 reports/phase4/pipeline-ship1-status.log
```

### Step 3. Counts after the run (read-only)

Repeat step 1. Paste back the output.

### Acceptance (checked by Cursor with read-only queries on `state/crawl-new.db` and `state/phase4.db`)

1. One command, `pipeline/run-ship1.sh --hours 0.167 --chrome --start`, from an interactive terminal: Chrome opens first for `needs_po`, or the log says there is none. Enter continues and `s` + Enter skips (on at least one site). Automated work then runs without the keyboard. The run ends at about 10 minutes (+ 60 s grace) even if a Chrome tab is still waiting; the stop reason is printed and the lock is released.
2. `pending` `legacy_redirect` rows fall; `fetched` rows appear and are `uploaded` in the same run.
3. `to register` falls to the number of rows added in that run or less; `phase4.db` page rows with store `new` grow.
4. A site that bot-checks in the run is in `needs_headless` or later by the end: `migrate --dry-run` after the run shows no new site with latest pause `challenge`.
5. The stop reason is printed ("nothing waiting", hours, disk or "no progress in a cycle").

### Ship 5 live record

- Live slice `pipeline run --hours 1`: not run.
- Ship 5b live slice `pipeline/run-ship1.sh --hours 0.1`: not run.
- Ship 5c live slice `pipeline/run-ship1.sh --hours 0.167 --chrome --end`: run 08-DEC from 10:12:09 UTC by the PO; Enter / `s` did nothing in Chrome and the run stayed in Chrome after the hour (Ship 5d spec). Fixed by Ship 5d, not yet run live.
- Ship 5d live slice (PO 08-DEC, `pipeline/run-ship1.sh --hours 0.05 --chrome --start`, start 10:42:10 UTC): **pass.** Chrome first (`chrome: PO present … 4 of 4 needs_po`; PO: opened the 4, then continued). Recover upload next to downloads (`uploaded 602`). Stop `--hours 0.05 reached` at wall **241s** / budget 180s (~60 s grace). End: `Chrome batches 1 · register runs 1 · plain URLs 0` (cancelled slice not counted; plain pending 60,198→59,684). `needs_po` 5→3 sites. Headless pages 0 at cut. #604 (tab cleanup mid-wait) not exercised.

## How we run (PO 09-DEC): all lanes together

Not a staged Ship-6-only ritual. Day-to-day the PO starts the lanes in separate terminals with the same hours. Refresh feeds new addresses into the download list that `pipeline run` already takes.

One-time (done 09-DEC on live DB): `./venv/bin/python -m pipeline refresh migrate-done --apply` (clears old `done`; adds freshness columns).

```bash
cd /Users/laura/GitHub-mini2025/recipe-global-database
./venv/bin/python -m pipeline refresh --hours 0.5
./venv/bin/python -m pipeline templates learn --count 4 --hours 0.5
./venv/bin/python -m pipeline templates apply --hours 0.5
./venv/bin/python -m pipeline run --hours 0.5 --chrome --start
```

Optional allowlist on refresh (debug only): `--domain southernliving.com` etc. Default is every due site until hours end.

### Ship 6 acceptance (live)

1. `migrate-done --apply` done once; `still done 0`.
2. In a normal multi-lane run, `pipeline refresh --hours H` queues `pending` rows; `pipeline run` downloads them (same appointment as learn/apply).
3. Safari side scripts not required for new addresses.

### Ship 6 live record

- `migrate-done --apply` 09-DEC: `nytimes.com` + `southernliving.com` → crawling/safari; done left 0.
- Full multi-lane live (refresh + learn + apply + run): not yet.

## Ship 6b: content floor and drop-tail (09-DEC; built and tested, not live)

Spec: `CC-PIPELINE-SHIP6b-PROMPT-09DEC2026.md`. Code: `pipeline/content_floor.py`, `pipeline/refresh.py`, `pipeline/__main__.py`.

A site stays on the download list (`state/crawl-new.db`) only when `state/phase4.db` table `page` holds at least 50 rows for it. The bare host and the `www.` host are counted together (`CONTENT_MIN_PAGES`, the same 50 as `min_pages_template`). `--min-pages N` overrides it; below 1 is refused.

- `refresh drop-tail --dry-run` reads the page counts and writes `reports/phase4/pipeline-refresh-drop-tail.csv`. Columns: `domain,status,fetch_tier,phase4_pages,url_rows,pending_rows,action`. One row per crawl site, richest first. It prints keep, drop, the url rows that would be deleted, and the pending rows among the drops. The crawl DB is not written.
- `refresh drop-tail --apply` makes the same plan. It deletes each dropped site's `urls` rows, then its `domains` row, whatever the status (`rejected` and `closed` too). Everything goes in one transaction with one `pipeline_refresh_drop_tail` event, and the CSV is rewritten. It refuses while `<db>.pipeline.lock` or `<db>.refresh.lock` is held, which means a `pipeline run` or `pipeline refresh` is running. A second apply drops 0.
- Nothing is deleted from `phase4.db`, `phase5.db`, GCS, mirrors or template files.
- `pipeline refresh --hours H` and `refresh status` read the same counts at start. A site below the floor is never due; `refresh status` shows it as `below content floor N`. Due sites run richest first: phase4 pages descending, then never checked or oldest check, then domain. Before Ship 6b the walk was alphabetical.
- If `phase4.db` or its `page` table is missing, `drop-tail`, `refresh` and `refresh status` refuse with exit 3, and nothing is written.
- The `refresh:sitemap:first` pending rows on dropped sites are deleted with their sites. This is intended (PO 09-DEC).

### Ship 6b live (PO go after Cursor's review of the dry-run CSV)

```bash
cd /Users/laura/GitHub-mini2025/recipe-global-database
./venv/bin/python -m pipeline refresh drop-tail --dry-run      # reads phase4.db and crawl-new.db; writes the CSV only
./venv/bin/python -m pipeline refresh drop-tail --apply        # deletes from state/crawl-new.db; no run or refresh running
./venv/bin/python -m pipeline refresh status                   # read-only
./venv/bin/python -m pipeline refresh --hours 0.5              # network; walks keep-set due sites only
```

### Ship 6b live record

- Not run.

## Ship 6c: TLD allowlist and name-pattern prune (09-DEC; built and tested, not live)

Spec: `CC-PIPELINE-SHIP6c-PROMPT-09DEC2026.md`; frame: `reports/phase4/RELEVANCE-FILTER-17k-09DEC2026.md` (relevance step 1). Code: `pipeline/drop_tld.py`, `pipeline/__main__.py`. It runs on the full crawl DB and is not gated on a Ship 6b apply.

Each crawl site is decided by its host without a leading `www.`, in this order:

1. A name pattern drops it, even when the site is grandfathered. The patterns are listed in `NAME_PATTERNS`:
   - `punycode`: any `xn--` label;
   - `x-prefix`: the host starts with `x-`;
   - `biocoop-prefix`: the host starts with `biocoop-`;
   - `blog-subdomain`: `blog.` plus at least two more labels;
   - `oceanspray`: the host starts with `oceanspray.`;
   - `demo.typo3.org`: that exact host.
2. A last host label in `TLD_KEEP` keeps it, with reason `allowlist`. `TLD_KEEP` holds `com` and the European country codes; `.co.uk` ends in `uk`, while `.eu` and `.co.th` are not in it.
3. Otherwise, a host with `action=keep` in the grandfather CSV keeps it, with reason `grandfather-keep`. The default CSV is `reports/phase4/pipeline-refresh-drop-tail.csv`, the Ship 6b dry run of 09-DEC 16:51 with 4,224 keep rows. That is how today's `.net` and `.eu` keep sites stay.
4. Otherwise the site drops, with reason `tld`.

Both modes write `reports/phase4/pipeline-refresh-drop-tld.csv` (`domain,phase4_pages,reason,action`, richest first) and print keep, drop and the count per reason. `--apply` soft-flags each drop as `domains.status=dropped_tld` (notes carry the reason); urls/domains rows stay so a host can be restored. Refresh and enqueue skip `dropped_tld`. It refuses while `<db>.pipeline.lock` or `<db>.refresh.lock` is held, and logs one `pipeline_refresh_drop_tld` event. A second apply flags 0.

It refuses, writing nothing, when:
- the grandfather CSV is missing, or has no keep row;
- `phase4.db` is missing (it is read only for the page column).

Brand rules are not in this module; the brand pass comes later.

### Ship 6c live (PO go; `--apply` after Cursor's review of the report)

```bash
cd /Users/laura/GitHub-mini2025/recipe-global-database
./venv/bin/python -m pipeline refresh drop-tld --dry-run      # reads crawl-new.db, phase4.db, the grandfather CSV; writes the report only
./venv/bin/python -m pipeline refresh drop-tld --apply        # deletes from state/crawl-new.db; no run or refresh running
```

Run `drop-tld` before any further `drop-tail`: each `drop-tail` run rewrites the grandfather CSV.

### Ship 6c live record

- Not run.

## Tests

```bash
./venv/bin/python -m pytest pipeline/tests -q                        # default: no network, temp SQLite only
./venv/bin/python -m pytest pipeline/tests -q --run-network          # adds test_pipeline_network.py (loads cookieandkate.com)
```

Result 06-DEC 09:26 CET: 37 passed, 1 skipped (the network test). `tests/test_queue_s2_batch.py`: 4 passed after the `route_reason` fixture fix. Old-path check: 6 passed. Detail: `pipeline/POST-RUN-CHECKLIST.md` §0a. The network test has not been run.

Ship 2 result (Claude Code, 06-DEC): `pipeline/tests` 58 passed, 1 skipped (the network test). `tests/test_queue_s2_batch.py tests/test_a6_seed_run.py tests/test_browser_gone_and_dialogs.py`: 14 passed. `tests/test_upload.py`: 30 passed. Ship 2 tests: `pipeline/tests/test_pipeline_ship2.py`. No test calls GCS, the network, the page scan or a production database: `S.PHASE4` points at a missing temp file in every test (`conftest.py`, `no_production_phase4`).

Ship 4 result (Claude Code, 07-DEC): `pipeline/tests` 69 passed, 1 skipped (the network test); Ship 4 tests: `pipeline/tests/test_pipeline_ship4.py` (11). They cover: the hygiene export (dead URLs from both stores, `responding` and `live` hosts not exported, seeds held nowhere); `harvest-redirects` filters, `do_not_chase`, unclassified redirects never queued, `--apply` refused without the hygiene file, a second `--apply` adding nothing, an existing domain's status unchanged; both CLI dry runs writing nothing; `cc_loop_v2.py` re-screening both `(< 50)` and `(< 103)` skips, never bot-check skips, the seed floor of 1, `p4_count` stopping a repeat re-screen, `--dry-run` writing nothing, `main()` installing the new `candidates()`; and zero diff of the protected files against `4b938040d`. No test reads a production database or the PO's reject list.

Whole repository, 07-DEC: `tests` + `pipeline/tests`: 969 passed, 2 failed, 1 skipped; `phase4/cc-templates/test_*.py`: 109 passed; `phase4/cc-headless/test_*.py`: 12 passed. The 2 failures are not Ship 4: `tests/test_split_address_lists.py` and `tests/test_write_supabase_address_sql.py` expect 169 addresses in `reports/phase4/supabase-address-count.txt`, which now holds none, and they write `reports/phase4/overwrite-url.csv`, `delete-old-url.csv` and `supabase-address-fix.sql` when run (those three git-ignored files were rewritten by the 07-DEC run). `phase4/tests` does not collect: 45 modules import code moved to `archive/` on 18-OCT (for example `phase4/llm.py`).

Ship 5 result after Amendment 1 (Claude Code, 07-DEC): `pipeline/tests` 120 passed, 1 skipped (the network test). `pipeline/tests/test_pipeline_ship5.py`: 49 passed. The signal tests send real SIGTERM and SIGINT to the test process; 10 repeated runs of them all passed. Old-path checks `pipeline/tests/test_pipeline_oldpath.py tests/test_a6_seed_run.py tests/test_queue_s2_batch.py`: 10 passed. Whole repository suite not run (#599). The Ship 5 tests replace `run_pass`, `queue_s2_batch.main`, the upload tick and the register subprocess with fakes; no test downloads, uploads, scans or opens a production database. Since Amendment 1, `conftest.py` also points the yield file at a temp file (`no_production_yield`). Before that guard, one test run appended 31 test rows to `reports/phase4/capture-yield-v2.csv`. They were removed, restoring the file's earlier 7 lines (header and 6 rows of 04 and 05-DEC).

Ship 5c result (Claude Code, 08-DEC): `pipeline/tests` 162 passed, 1 skipped (the network test); `pipeline/tests/test_pipeline_ship5c.py`: 14 passed; Ship 5, 5b and 5c test files 91 passed in 3 runs in a row. Old-path, `run_pass` and upload checks `tests/test_a6_seed_run.py tests/test_queue_s2_batch.py tests/test_capture_speed.py tests/test_h28.py tests/test_a6_budget_cli.py tests/test_fetch_worker.py tests/test_run_batch.py tests/test_capture_loop_pending.py tests/test_upload.py`: 96 passed. The 5c tests show a plain fetch and GCS transfers in flight at the same time while every write ran on one thread, commit sections never overlapped and no write was open at an await (SQLite trace callback on the run's connection). They also cover headless test and download cut at `--hours`, Chrome started between `auto_deadline` and the deadline, the interleaved skip, a real SIGINT stopping a slow upload within the grace, the upload starting first and stopping at `auto_deadline`, and register inside the wall clock. Four mutations each made the matching tests fail: transfers on the loop thread, a signal that does not stop the upload, no Chrome reserve, no headless cut after the grace. Tests changed to match the spec: the Ship 2, 5 and 5b tests that faked the upload `tick` now use `pipeline/tests/fakes.py` `FakeUp`, and their "upload after each step" orderings became "uploaded by the end" and "no commit inside the plain pass or the Chrome batch". `crawl/a7_upload.py` and the pinned files (`fetch/overnight_capture_v2.py`, `fetch/queue_s2_batch.py`, `phase4/cc-templates/`, `cc_loop.py`, `remeasure_loop.py`): zero diff against `b7368cce0`.

Ship 5d result (Claude Code, 08-DEC): `pipeline/tests/test_pipeline_ship5d.py` 21 passed; gate `pipeline/tests/test_pipeline_ship5b.py test_pipeline_ship5c.py test_pipeline_ship5d.py`: 63 passed in 3 runs in a row; `pipeline/tests`: 183 passed, 1 skipped (the network test). The 5d tests use a stub Python child in place of `pipeline po`. They show the child stopped by SIGINT at the deadline with `--start` and `--end`, a child that ignores SIGINT ended by SIGTERM after the grace, and the first SIGTERM to the run stopping the child within the grace. They also cover the spawn without `stdin`/`stdout`/`stderr` arguments for all three timings, the `--start` batch before any plain download, `--wait-s` cut to 5 s and to about 36 s, and the CLI refusals. Four mutations each made 2–9 of the 5d tests fail: `stdin=DEVNULL` back, no SIGINT at the deadline, no `--start` batch, no `--wait-s` cut. One earlier test changed: `test_pipeline_ship5b.py::test_default_chrome_batch_is_pipeline_po_child` asserted `stdin=DEVNULL`; it now asserts stdin is inherited (product reason: Enter / s / q must reach `wait_for_po`). `fetch/challenge_sites.py`, `pipeline/db_writer.py`, `pipeline/upload.py`, `crawl/a6_fetch.py` and the pinned files: zero diff against `c6e36f50e`.

Ship 5g result (Claude Code, 08-DEC): `pipeline/tests/test_pipeline_ship5g.py` 29 passed; gate `test_pipeline_ship5b.py` … `test_pipeline_ship5g.py` + `test_pipeline_ship4.py`: 120 passed in 3 runs in a row; `pipeline/tests`: 227 passed, 1 skipped (the network test). The 5g tests run the real probe (`/usr/bin/python3`) on a temp repo-shaped tree and check each count against hand-built cases, with the tree's files unchanged after. They also check refusal of every run template flag, a `--chrome --start` capture run spawning only the Chrome child, `learn --count 3` argv with `--limit 3` and `pace.json` written first, learn refused at 60 % and 75 % with cap 60, the learn end line from `loop/state.json`, apply argv without a week read, and stops at `--hours`, after the grace for a child that ignores SIGINT, on the first SIGTERM, and at once on the second. Grandchildren end in each case. Four mutations each made 1–7 tests fail: no week cap, no `pace.json` sync, no stop at `--hours`, run ignoring the template flags. Earlier tests changed (product reason: build item A, templates out of `pipeline run`): removed from `test_pipeline_ship5e.py` the 10 tests that started templates from the run, and from `test_pipeline_ship5f.py` the 7 that synced, overrode or capped learn through the run; their checks are in `test_pipeline_ship5g.py`. `test_pipeline_ship5e.py::test_default_run_starts_no_template_child` checks the new end-line pointer. The pin lists in `test_pipeline_ship5.py`, `5b` (reused by 5c, 5d), `5e`, `5f` now exclude `phase4/cc-templates/templates/`. Product reason: those are templates the headless loop saves (commit `f6513a508`, `whatsheate.com.json`); the pins guard code, and they failed at HEAD before this build. Template code, `pipeline/templates.py`, `settings.py`, `db_writer.py`, `upload.py`, `plain.py`, `crawl/a6_fetch.py`: zero diff against `9687562c7`.

Ship 5f result (Claude Code, 08-DEC): `pipeline/tests/test_pipeline_ship5f.py` 22 passed; gate `test_pipeline_ship5b.py` … `test_pipeline_ship5f.py` + `test_pipeline_ship4.py`: 115 passed in 3 runs in a row; `pipeline/tests`: 222 passed, 1 skipped (the network test). No earlier test changed. `pipeline/tests/conftest.py` gained an autouse fixture: settings and `pace.json` in a temp folder, week % unavailable, so no test writes the real files or runs `claude -p /usage`. The tests cover committed defaults equal to the 08-DEC `pace.json` and `cc_loop.MIN_PAGES`, a missing file giving 60 not 99, bad values refused, `pipeline settings` write and sync, `pace.json` written before the learn child starts, a run-only override written back, `--save-settings`, learn refused at 60 % and 75 % with cap 60 (started at 59 % and with usage unreadable; apply not held), the `/usage` parser, and the status and settings print. Four mutations each made 1–9 of the 5f tests fail: no sync before learn, no cap check, override not written back, 99 as default. Template code, `pace.json`, `pipeline/templates.py`, `db_writer.py`, `upload.py`, `plain.py`, `crawl/a6_fetch.py`: zero diff against `e47b6e430`. `phase4/cc-headless/po_pipeline_dashboard.py`: two strings changed (spec item 4); compiles under `/usr/bin/python3`.

Ship 5e result (Claude Code, 08-DEC): `pipeline/tests/test_pipeline_ship5e.py` 17 passed; gate `test_pipeline_ship5b.py test_pipeline_ship5c.py test_pipeline_ship5d.py test_pipeline_ship5e.py test_pipeline_ship4.py`: 93 passed in 3 runs in a row; `pipeline/tests`: 200 passed, 1 skipped (the network test). No earlier test changed. The 5e tests replace the two loops at the spawn by a stub Python child that starts a grandchild. They show no child without the flags; the apply argv (`/usr/bin/python3`, `remeasure_loop.py`, `--hours` cut to the time left, and to `auto_deadline` with `--chrome --end`); the learn argv (`cc_loop_v2.py --templates-only --limit N`); stdin closed and a new process group. They also show children and grandchildren stopped at the deadline (apply, learn, both), a child that ignores SIGINT ended after the grace, the first SIGTERM stopping both within the grace and at once (not after the other stages' grace), and no child left after an aborted run. Five mutations each made a 5e test fail: signal to the child only (not its group), no stop on the hard stop, apply `--hours` not cut, no kill when the run aborts, no wait to the deadline. The template code (`phase4/cc-templates/`, `remeasure_loop.py`, `cc_loop.py`, `cc_loop_v2.py`), `pipeline/db_writer.py`, `upload.py`, `plain.py`, `crawl/a6_fetch.py`, `fetch/challenge_sites.py`, `fetch/overnight_capture_v2.py`: zero diff against `73dc52c66`.

Ship 5b result (Claude Code, 08-DEC): `pipeline/tests` 148 passed, 1 skipped (the network test); `pipeline/tests/test_pipeline_ship5b.py`: 28 passed, 3 runs in a row. Old-path and `run_pass` checks `tests/test_a6_seed_run.py tests/test_queue_s2_batch.py tests/test_capture_speed.py tests/test_h28.py tests/test_a6_budget_cli.py tests/test_fetch_worker.py tests/test_run_batch.py tests/test_capture_loop_pending.py`: 66 passed. The Ship 5b tests drive the real `run_pass` with fake turns (budget end, grace, cancel, a real SIGINT through `pipeline run`) and fake the plain pass, upload tick, register subprocess and Chrome batch. With the queue skip in `run_pass` switched off, 3 of them fail. Tests changed to match the spec: `tests/test_capture_speed.py::test_budget_stops_another_turn_while_pages_remain` (with `budget_s=0` a queued site is no longer started, so its one turn now starts inside a 1 s budget); 3 register counts in `test_pipeline_ship2.py` and `test_pipeline_ship5.py` (+1 for the recover scan); `crawl/a6_fetch.py` left the Ship 5 pinned-file list. Pinned files (`fetch/overnight_capture_v2.py`, `fetch/queue_s2_batch.py`, `phase4/cc-templates/`, `cc_loop.py`, `remeasure_loop.py`): zero diff against `eb69a2a80`, tested.

Ship 6 result (Claude Code, 09-DEC): `pipeline/tests/test_pipeline_ship6.py` 20 passed; `pipeline/tests`: 247 passed, 1 skipped (the network test). `tests` + `fetch` test files: 963 passed, 2 failed (`tests/test_split_address_lists.py`, `tests/test_write_supabase_address_sql.py`). Neither failure is from Ship 6: both expect 169 addresses in `reports/phase4/supabase-address-count.txt`, which holds none (listed since 07-DEC), and the run rewrote their git-ignored output files again. Tests changed to the new meaning (product reason: `done` retired, PO 09-DEC): 6 in `tests/test_engine.py` now check that a drained site stays `crawling` with zero pending, and 5 in `tests/test_run_batch.py` test `count_idle` (was `mark_done`), which writes nothing. `tests/test_seed_harvested.py` is unchanged: it tests `phase3/seed_harvested.py` reading old `done` rows, which still works. The Ship 6 tests cover the column migration, `done` → `crawling` with `fetch_tier` kept, no `done` writer left (a source scan plus `set_domain_status` refusing it), due selection, queueing only unknown addresses and the two tags, the ladder and dormant steps, a 500-address first check not shortening the ladder, the confirm hook (later-check address with recipe markup only; once; a dormant site reactivated 14 → 10; called from `register.run`), the stop at `--hours` (an in-flight site abandoned, nothing written; no new site started), the CLI, a dry run writing nothing, the lock, and the Safari and `browser` sites. Three mutations each made 1–2 Ship 6 tests fail: no lengthening, the first-check tag confirming, no stop before a new site starts. `phase4/cc-templates/`, `pipeline/run.py`, `upload.py`, `db_writer.py`, `templates*.py`, `crawl/a6_fetch.py`: not edited.

First Ship 5 result (07-DEC, commit `f704781e8`): `pipeline/tests` 100 passed, 4 failed (the Ship 2 CLI-default tests, fixed by Amendment 1 item 1), 1 skipped.

History: result 05-DEC: 37 passed, 1 skipped (the network test).

Ship 6b result (Claude Code, 09-DEC): `pipeline/tests/test_pipeline_ship6b.py` 9 passed, together with `test_pipeline_ship6.py` 20 passed. The Ship 6 sandbox fixture gained one stub: every fixture site counts 10^6 phase4 pages, so the floor does not hide its cases. The new tests cover:
- the bare + `www.` sum; 50 kept and 49 dropped;
- the dry run: CSV richest first, crawl DB unchanged, no event;
- apply: the drops' urls and domains gone, kept rows identical, one event, a second apply drops 0;
- apply refused under either lock;
- the CLI: `--min-pages 0` refused, `--dry-run` with `--apply` refused;
- `due_rows`: below-floor sites excluded, the richer site first even when checked before;
- a refresh walking only the keep set, richest first;
- a missing `phase4.db` or `page` table refusing `drop-tail`, `refresh` and `refresh status`, with nothing written.

Three planted bugs each made new tests fail: floor `>` instead of `>=` (3 failed), no `www.` sum (7), the old alphabetical order (2).

`pipeline/tests` overall: 251 passed, 1 skipped, 5 failed. All 5 are pinned-file tests in `test_pipeline_ship4.py`, `ship5`, `ship5b`, `ship5c` and `ship5d`. They fail on files Ship 6b did not edit: an uncommitted 2-line docstring edit in `phase4/cc-headless/remeasure_loop.py`, and template JSON files committed by the headless loop after the pinned base commits.

`tests` + `fetch`: 963 passed, 2 failed. These are the same two failures that predate Ship 6: `tests/test_split_address_lists.py` and `tests/test_write_supabase_address_sql.py`. `phase4/cc-templates/domain_run.py`: not edited.

Ship 6c result (Claude Code, 09-DEC): `pipeline/tests/test_pipeline_ship6c.py` 6 passed; 35 passed together with the Ship 6 and 6b tests. The tests cover:
- the allowlist, including the PO's list of failing suffixes;
- every rule on 16 fixture sites: a grandfathered `.net` and `.eu` kept, and a grandfathered `blog.` subdomain dropped by its pattern;
- the dry run: report richest first, crawl DB unchanged;
- apply: drops' urls and domains gone, kept rows identical, one event, a second apply drops 0;
- refusals with nothing deleted: grandfather CSV missing, no keep row, `phase4.db` missing, a lock held;
- the CLI.

Three planted bugs each made new tests fail: grandfather checked before patterns (4 failed), grandfather off (4), `.net` allowed (5).

`pipeline/tests`: 257 passed, 1 skipped, and the same 5 pinned-file failures as in Ship 6b, on files Ship 6c did not edit. `tests` + `fetch` were not rerun: no file there imports `pipeline/drop_tld.py`.

## Old path unchanged — how to confirm

```bash
./venv/bin/python -m fetch.overnight_capture_v2 --help     # identical to before Ship 1 (diffed 05-DEC)
./venv/bin/python -m fetch.challenge_sites --help          # identical
./venv/bin/python -m crawl.a6_fetch --help                 # identical
./venv/bin/python -m pytest pipeline/tests/test_pipeline_oldpath.py tests/test_a6_seed_run.py -q
```

Nothing in `fetch/` or `crawl/` calls `pipeline`; no status moves unless a `pipeline` command runs.

## Known gaps

- **Small sites:** a site with fewer than 3 pending URLs passes only when every sampled page passes. CC rule; PO ruled 06-DEC: kept as is.
- **Cooldown:** throttle-paused sites stay `paused` (no stub status written).
- **#595 back-off:** not built. It changes the enqueue of `overnight_capture_v2`, which Ship 1 must not change. TODO for a later ship.
- `**browser` → `crawling` + `cdp`:** not done. `pipeline po` still ends with `browser`, as `fetch.challenge_sites` sets it.
- **Re-block loop:** a PO-opened site that bot-checks again is paused by `a6_fetch` → next migrate → `needs_headless` → test → `needs_po`. No counter yet (v2 §4.2).
- `**fetch.challenge_sites list/batch**` lists `paused`, `needs_po` and `browser` sites with pending URLs (`needs_po` added 06-DEC at the PO's request, so one command covers the manual review). `pipeline po` still works and reads only `needs_po`.
- **Double load:** the headless test does not store its 5 pages; the download loads them again.
- **Upload brake:** `crawl/a7_upload.enforce_backpressure` pauses `crawling` + `headless` sites like any crawling site and resumes them; the tier is kept.
- `**drop_no_recipe_domains**` does not drop `needs_headless` / `needs_po` sites (eligible: crawling, paused, queued).
- **Ship 5, stop during a plain pass:** fixed by Ship 5b (no turn for a queued site; 60 s grace). Time to stop not measured live.
- **Ship 5b, a signal during an upload drain (#603):** fixed by Ship 5c (upload stops within the grace; tested with a real SIGINT).
- **`--chrome --end`:** the batch starts by the deadline (Ship 5c) and, since Ship 5d, is stopped at it. Pages it downloads are uploaded by the next run.
- **Ship 5d, keyboard in Chrome under `pipeline run`:** fixed (stdin inherited). Live 08-DEC: PO cleared 4 `needs_po` sites then automated work continued.
- **Ship 5f/5g, week % only at learn start:** the cap check reads the week % once, before learn starts; during the session `cc_loop` itself sleeps or ends at the cap (its own `/usage` reads).
- **Ship 5g, `need learn` is before the re-screen:** the status count is `cc_loop.candidates`; the #597 re-screen (it reads pages) runs only when learn starts and can add up to the `+M` shown. `cc_loop.screen` at claim can still skip a site.
- **Ship 5g, `templates status` time:** 15 s on warm files, 2 min 34 s on the first read (08-DEC); a UI should not call it every few seconds.
- **Ship 5f, `pace.json` is tracked in git:** a `pipeline settings` change shows as a diff in `phase4/cc-headless/loop/pace.json` as well as `pipeline/settings.json`.
- **Ship 5e, two writers on `state/phase4.db`:** template apply (`domain_run.py`) and the run's register (`phase4.markup_census --add-new`) can run at the same time; no lock between them was added (spec: no one-off lock). Not measured live.
- **Ship 5e, how the real loops end on SIGINT:** `remeasure_loop.py`, `cc_loop.py` and `domain_run.py` have no SIGINT handler of their own; what a SIGINT mid-run leaves in `state/cc-templates.db`, `loop/state.json` or a half-written commit is not tested (the tests use a stub child that starts a grandchild). After the grace they get SIGTERM, then SIGKILL.
- **Ship 5d, how `pipeline po` ends on SIGINT:** `fetch.challenge_sites.batch` has no handler of its own; whether it closes its Chrome tab cleanly on SIGINT mid-wait is not tested (the tests use a stub child). After the grace it gets SIGTERM, then SIGKILL.
- **Ship 5c, work on the loop thread:** the S2 enqueue, `to register` counts, status lines and each upload commit (including moving the staged file to the mirror) run on the event-loop thread; downloads and uploads wait while they run. Their times on the live files are not measured.
- **Ship 5c, staged pages at the end:** after the wall clock or a signal, pages not yet uploaded stay `fetched` for the next run; there is no unbounded final drain any more.
- **Ship 5c, page scan stopped at the wall clock:** `phase4.markup_census --add-new` is sent SIGTERM (SIGKILL after 10 s) at `auto_deadline`. What it has written to `state/phase4.db` by then has not been checked; the pages it did not add stay `to register`.
- **Ship 5c, a cut page load:** a headless page or plain turn still in flight after the 60 s grace is cancelled; its URL stays `pending` and is fetched again next run.
- **Ship 5b, `kill -INT` to the run only:** not passed on to the Chrome child (a terminal Ctrl-C reaches both; SIGTERM is passed on).
- **Ship 5, `--resume-paused-non-harvest`:** not carried over from the old script.
- **Ship 5, disk floor during a plain pass:** checked between steps only; since Ship 5b a plain slice is at most 5 minutes.
- **Two writers:** `pipeline run` refuses to start next to `overnight_capture_v2` or `capture_loop` (Ship 5). `pipeline run` alongside `overnight_capture_v2` started later, `pipeline run --upload` alongside a manual `fetch.upload_new`, or `pipeline po` during an upload, are two writers on `crawl-new.db`. The upload drain's retry on a locked database is tested with a temp file (`test_two_writers_real_lock`). Two live processes together are not tested.
- **Live throughput and the pass rate of the 171 sites:** not measured.
- **Ship 2, scan against headless Chrome:** the page scan runs 8 workers by default while headless Chrome is open. How they compete for CPU is not measured; Ship 2 step 5 records the first live number. `--census-workers` lowers it.
- **Ship 2, upload brake and headless sites:** the brake pauses `crawling` + `headless` sites with all other crawling sites and resumes them; tested, not seen live.
- **Ship 2, upload blocks downloads:** the drain runs in the run's process; while it runs, no page downloads. Not measured live.
- **Ship 2, `to register` on live files:** the count reads `state/phase4.db` and `state/crawl-new.db` read-only every status line. Its time on the live files is not measured.
- **Left out of Ship 2 on purpose (PO 06-DEC):** the cooldown step for throttle-paused sites (on hold) and the #595 enqueue back-off (pinned). No `cooldown` or `needs_po_review` status, no `--cooldown` flag, no change to `fetch/queue_s2_batch.py` or `fetch/overnight_capture_v2.py`.
- **Ship 4, `seed-run` and `browser` sites:** 3,008 harvested addresses (`bonappetit.com` 2,683; four `browser` sites 325) are fetched only by a run that names the site (slice 2b). #598.
- **Ship 4, re-screen cost:** the first `cc_loop_v2.py` candidate call screens up to 156 sites (reads `phase4.db`, `join.db`, `verify.db`) while holding the loop's state lock; the dry run of all 156 finished in a few minutes on 07-DEC (not timed).
- **Ship 4, `cc_loop_v2.py` and `claim()`:** a new site that fails its first screen in `cc_loop.Slots.claim` is stored without `p4_count`, so it is re-screened once more on the next candidate call, then stamped.
- **Ship 6, first refresh round:** on 09-DEC (read-only count of `state/crawl-new.db` `domains`) about 17,000 sites are due at once. At 8 workers and 1 s between sitemap requests per site, the round's length is not measured; `--hours` cuts it and the next run goes on with the sites not yet checked.
- **Dashboard on system Python 3.9 (PO 09-DEC):** `phase5/units.py` keeps `from __future__ import annotations` so `str | None` does not crash `/usr/bin/python3` 3.9 when apply rebuilds `po_pipeline_dashboard.py`. No project Python upgrade.
- **Dashboard import on system Python 3.9 (PO 11-DEC, "fix pls"):** `phase5/ingredient_lines.py` and `phase5/loader.py` keep `from __future__ import annotations` so `str | None` and `tuple | None` do not crash `/usr/bin/python3` 3.9 when the dashboard imports `phase5.push_supabase`. Checked: those modules import on 3.9.6.
- **Ship 6, recipe confirm:** "scan-confirmed recipe" is a `phase4.db` `page` row with markup `jsonld`, `microdata` or `plugin-only`. A recipe page without markup (`none`) does not shorten the ladder.
- **Ship 6, ladder lengthening (#609, PO 09-DEC):** **rule 3 wins.** After a check, if no scan-confirmed new recipe landed since the previous check, lengthen one step (even if the check queued shop/tag/other addresses). Prompt §D.4 (“lengthen only when a check queued nothing”) is **superseded** — under that wording a site that keeps emitting non-recipe locs would stay on a weekly check forever. Shorten only via `confirm_new_recipes` on `refresh:sitemap` (never `refresh:sitemap:first`).
- **Ship 6c, grandfather file:** the default grandfather CSV is the Ship 6b report, which every `drop-tail` run overwrites. A `drop-tail --min-pages` above 50, or a `drop-tail --apply` before `drop-tld`, changes which sites are grandfathered. `--keep-csv` names a different file.
- **Ship 6b, page count:** the floor counts `phase4.db` `page` rows. A page held in two stores (`page` key is `url, store`) counts twice. The spec says "page rows", and that is what was built.
- **Fixed 06-DEC:** the 3 tests in `tests/test_queue_s2_batch.py` that failed with `no such column: route_reason` pass after the fixture fix.

## Commits

| Part | Commit |
|---|---|
| A migrate | `c4dbb3926` |
| B headless test | `ad333d526` |
| C headless download + old-path guards | `148078e40` |
| D `pipeline po` | `710ae01d0` |
| E `pipeline run` / `status` | `d28fbc70e` |
| Docs (this file, v2 §11) | commit after `d28fbc70e`, see `git log -- pipeline/README.md` |
| Ship 2 A, B, C (status line, `--upload`, `--register`, wording) | `3cd5a61c4` |
| Ship 2 docs (this file, checklist §8–10, v2 §12) | see `git log -- pipeline/README.md` |
| Ship 4 Step 0 (read-only counts) | `79f577145` |
| Ship 4 code: `cc_loop_v2.py`, `legacy-hygiene`, `harvest-redirects`, tests | `69f83bcca` |
| Ship 4 tests extended | `cfcb1a71c` |
| Ship 4 docs (this file, v2 §15, spec status) | see `git log -- pipeline/README.md` |
| Ship 5 code and tests (`pipeline/plain.py`, `run.py`, `__main__.py`, `test_pipeline_ship5.py`) and docs (this file, v2 §4.4, §13.4, §17) | see `git log -- pipeline/plain.py` |
| Ship 5b code, tests and docs (`crawl/a6_fetch.py`, `pipeline/run.py`, `__main__.py`, `test_pipeline_ship5b.py`, this file) | `b847ca190` |
| Ship 5c code, tests and docs (`pipeline/db_writer.py`, `upload.py`, `register.py`, `plain.py`, `run.py`, `crawl/a6_fetch.py` `conn=`, `test_pipeline_ship5c.py`, `fakes.py`, this file) | `d1ae73fd0` |
| Ship 5g code, tests and docs (`pipeline/templates_cmd.py`, `templates_probe.py`, `run.py`, `__main__.py`, `tests/conftest.py`, `test_pipeline_ship5g.py`, 5e/5f tests trimmed, pins in 5/5b/5e/5f, this file) | see `git log -- pipeline/templates_cmd.py` |
| Ship 5f code, tests and docs (`pipeline/settings.py`, `settings.json`, `run.py`, `__main__.py`, `tests/conftest.py`, `test_pipeline_ship5f.py`, two strings in `po_pipeline_dashboard.py`, this file) | see `git log -- pipeline/settings.py` |
| Ship 5e code, tests and docs (`pipeline/templates.py`, `run.py`, `__main__.py`, `test_pipeline_ship5e.py`, this file) | see `git log -- pipeline/templates.py` |
| Ship 6 code, tests and docs (`pipeline/refresh.py`, `__main__.py`, `register.py`, `test_pipeline_ship6.py`; `done` writers in `crawl/engine.py`, `crawl/run_batch.py`, `fetch/import_collection.py`, `common/db.py`; `tests/test_engine.py`, `tests/test_run_batch.py`; this file) | see `git log -- pipeline/refresh.py` |
| Ship 5d code, tests and docs (`pipeline/run.py`, `__main__.py`, `test_pipeline_ship5d.py`, one assertion in `test_pipeline_ship5b.py`, this file) | see `git log -- pipeline/tests/test_pipeline_ship5d.py` |
| Ship 6b code, tests and docs (`pipeline/content_floor.py`, `refresh.py`, `__main__.py`, `test_pipeline_ship6b.py`, sandbox fixture in `test_pipeline_ship6.py`, this file) | see `git log -- pipeline/content_floor.py` |
| Ship 6c code, tests and docs (`pipeline/drop_tld.py`, `__main__.py`, `test_pipeline_ship6c.py`, this file) | see `git log -- pipeline/drop_tld.py` |
