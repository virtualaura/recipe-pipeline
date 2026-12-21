"""`pipeline run --hours N`: the Ship 1, 2, 5, 5b, 5c and 5d steps on state/crawl-new.db, in one process.

The appointment (Ship 5c): --hours N is wall clock for the whole run. deadline = start + N h. Automated work (plain
and headless downloads, headless test, upload, register) ends at auto_deadline: the deadline, or with
`--chrome --end` CHROME_RESERVE_S (120 s) before it, so the PO's Chrome batch starts by the deadline.

Action vs write (Ship 5c, pipeline/db_writer.py). Actions (HTTP fetches, headless page loads, GCS transfers, the
page-scan subprocess) may run at the same time. Writes to crawl-new.db may not: they all run on the event-loop
thread on the run's one connection, and none spans an await. Action tasks never write from another thread.

  1. migrate, once at start (pipeline.migrate)
  upload action (with upload on): starts before any download and runs for the whole run next to the downloads
     (pipeline.upload.UploadAction): `fetched` rows, the ones an earlier run left first, are sent to GCS new/ in
     worker threads and committed on the loop thread. Recover register: with `to register` > 0, the page scan
     runs once before the first cycle.
  Ship 5, on with plain=True (CLI default; `--no-plain` turns it off):
  2a. enqueue S2 addresses when plain pending is low (pipeline.plain; off with enqueue=False / --no-enqueue)
  2b. plain download slice of every crawling T1/T2/safari site (crawl.a6_fetch.run_pass on the run's connection,
      as overnight_capture_v2), budget min(--pass-budget-min, PLAIN_SLICE_S = 5 min, time to auto_deadline)
  2c. migrate again, so a site the pass paused for bot checks is tested below
  3. headless test of every needs_headless site (pipeline.headless)
  4. headless download of every crawling+headless site (pipeline.fetch)
  5. register every third cycle (inside the wall clock: pipeline.register.run_until)
  6. with `--chrome --interleaved`: one batch of the PO's Chrome for needs_po sites (pipeline po), per cycle,
     skipped when less than CHROME_RESERVE_S is left; the upload action is paused while it runs
  2-6 repeat until nothing waits, auto_deadline, free disk falls under --min-free-gb, Chrome closes, 5 cycles in a
  row fail, or SIGINT (Ctrl-C) / SIGTERM. Every stop is resumable: rerun the same command; `--no-plain` is the
  drain-only restart (upload, headless steps, register; no plain slice).
  At the end: on "nothing waiting" (or another stop with time left) the upload runs on until nothing is staged or
  auto_deadline, then the final register. After the wall clock or a signal there is no final register (the next
  run's recover scans). With `--chrome --end`: one batch of the PO's Chrome after that, started by the deadline
  and stopped at it (Ship 5d); no automated work follows it.
  A cycle that raises is logged, waited out (60 s) and retried, as overnight_capture_v2 does (CONSECUTIVE_FAIL_STOP).

Hard stop (Ship 5b, 5c): at auto_deadline, or on the first SIGINT/SIGTERM, no new turn, page load or upload starts.
  A plain slice is cancelled: run_pass starts no queued site; its turns in flight get crawl.a6_fetch.HARD_STOP_GRACE_S
  (60 s). A headless step gets the same grace, then is cancelled. Uploads in flight get the grace; finished ones are
  committed, the rest stay `fetched` (backlog #603). URLs not reached stay `pending`. The stop reason is printed; the
  lock is released. The same signal again stops at once.

A lock file (<db>.pipeline.lock) refuses a second `pipeline run` on the same database. The lock file is kept after
the run; only the flock on it means a run is going.

Templates are a separate lane (Ship 5g, PO 08-DEC): `pipeline run` starts no template apply or learn. They run
under their own clock with `python -m pipeline templates status|learn --count N|apply --hours H`
(pipeline/templates_cmd.py). Ship 5e started them from here; 5g took that out.
The PO's Chrome runs only with `--chrome --start`, `--chrome --end` or `--chrome --interleaved`, as a `pipeline po`
subprocess (pipeline.po.run_batch -> fetch.challenge_sites.batch) with its own connection, while the run's actions
wait. Ship 5d:
  --start: one batch after the upload action starts, before recover register and the first cycle; then automated
    work runs alone until the deadline (no end reserve). Sites not answered stay needs_po for the next session.
  The child inherits the run's terminal (stdin, stdout, stderr), so Enter / s / q work in
    challenge_sites.wait_for_po when the PO starts `pipeline run` from an interactive terminal.
  Its --wait-s (per site) is cut to min(300, max(5, time to the deadline)).
  At the deadline the child gets SIGINT, then up to HARD_STOP_GRACE_S, then SIGTERM ("chrome: stopped, wall
    clock"). On the first SIGINT/SIGTERM of the run the same grace applies ("chrome: stopped, signal"); SIGTERM is
    forwarded as SIGINT, a terminal Ctrl-C already reached the child (same process group) and is not sent twice.

`run()` refuses to start while fetch.overnight_capture_v2 or fetch.capture_loop runs, or when the process list cannot
be read (`ps`, read only); the reason is printed. The run itself never reads the terminal; only the Chrome child does.

A status line goes to stdout and reports/phase4/pipeline-ship1-status.log every --status-every s; it starts with
`wall Ns / budget Ns · auto_deadline in Ns` (and `· chrome end reserved` with --chrome --end; `chrome batches N`
follows with --chrome).
"""
from __future__ import annotations

import asyncio
import contextlib
import fcntl
import pathlib
import shutil
import signal
import sys
import time

from common import db
from common.config import ROOT
from pipeline import fetch as pf
from pipeline import headless, migrate
from pipeline import plain as pplain
from pipeline import po as ppo
from pipeline import register as preg
from pipeline import upload as pup
from pipeline.db_writer import Writer
from crawl import a6_fetch
from pipeline import states as S

STATUS_LOG = S.REPORTS / "pipeline-ship1-status.log"
MIN_FREE_GB = 15        # same floor as fetch/overnight_capture_v2.py MIN_FREE_GB
FAIL_STOP = pplain.oc.CONSECUTIVE_FAIL_STOP     # 5 failed cycles in a row end the run
ERROR_WAIT_S = 60                               # wait after a failed cycle, as the old script
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM)
PLAIN_SLICE_S = 300                             # Ship 5b: a plain slice is at most 5 min, then upload
CHROME_TIMINGS = ("start", "end", "interleaved")  # Ship 5b, 5d: `--chrome --start|--end|--interleaved`
CHROME_SITES = 20                               # as `pipeline po --sites 20`
CHROME_RESERVE_S = 120                          # Ship 5c: with --chrome --end, automated work ends this early
CHROME_MIN_WAIT_S = 5                           # Ship 5d: --wait-s floor when the deadline is near
REGISTER_LEFT = "register (./venv/bin/python -m phase4.markup_census --add-new)"


def grace_s() -> float:
    """Seconds a turn or upload in flight gets after a stop: crawl.a6_fetch.HARD_STOP_GRACE_S (read each time)."""
    return float(a6_fetch.HARD_STOP_GRACE_S)


class RunRefused(SystemExit):
    """`pipeline run` did not start; the message says why. Nothing was written."""


def free_disk_gb(path=ROOT) -> float:
    return shutil.disk_usage(path).free / (1024 ** 3)


def _main_path(conn) -> str:
    return next(r[2] for r in conn.execute("PRAGMA database_list") if r[1] == "main")


def status_line(conn, phase4_path=None) -> str:
    q = conn.execute("""
      SELECT CASE WHEN d.status = ? AND d.fetch_tier = ? THEN 'headless' ELSE d.status END AS pile,
             COUNT(DISTINCT d.domain),
             COALESCE(SUM(u.status = 'pending'), 0)
        FROM domains d LEFT JOIN urls u ON u.domain = d.domain
       WHERE d.status IN (?, ?, ?) OR (d.status = ? AND d.fetch_tier = ?)
       GROUP BY pile""", (S.CRAWLING, S.TIER_HEADLESS, S.NEEDS_HEADLESS, S.NEEDS_PO, S.PAUSED,
                          S.CRAWLING, S.TIER_HEADLESS)).fetchall()
    piles = {r[0]: (r[1], r[2]) for r in q}
    fetched = conn.execute("SELECT COUNT(*) FROM urls WHERE status = 'fetched'").fetchone()[0]
    reg = preg.to_register(_main_path(conn), phase4_path)
    pl = conn.execute("SELECT COUNT(DISTINCT u.domain), COUNT(*) FROM urls u JOIN domains d ON d.domain = u.domain "
                      f"WHERE u.status = 'pending' AND {pplain.PLAIN_PASS_SQL}").fetchone()
    other = conn.execute("SELECT COUNT(DISTINCT u.domain), COUNT(*) FROM urls u JOIN domains d ON d.domain = u.domain "
                         "WHERE u.status = 'pending' AND d.status IN ('browser', 'seed-run')").fetchone()

    def p(name):
        sites, pend = piles.get(name, (0, 0))
        return f"{sites} sites / {pend:,} pending"
    return (f"plain {pl[0]} sites / {pl[1]:,} pending · "
            f"needs_headless {p(S.NEEDS_HEADLESS)} · headless {p('headless')} · "
            f"needs_po {p(S.NEEDS_PO)} · paused {p(S.PAUSED)} · "
            f"browser+seed-run {other[0]} sites / {other[1]:,} pending (not taken by pipeline run) · "
            f"to upload {fetched:,} · "
            f"to register {'n/a' if reg is None else f'{reg:,}'} · free {free_disk_gb():.0f} GB")


def describe_totals(t: dict) -> str:
    """Printed run totals. Key 'fail' counts sites sent to PO review (printed S.PO_REVIEW), not failed sites."""
    parts = [f"migrated {t['moved']}"]
    if "plain" in t:
        parts += [f"plain URLs {t['plain']:,}", f"enqueues {t['enqueues']}"]
    parts += [f"headless pass {t['pass']}", f"{S.PO_REVIEW} {t['fail']}",
             f"pages {t['pages']:,}", f"cycles {t['cycles']}"]
    if "uploaded" in t:
        parts += [f"uploaded {t['uploaded']:,}", f"upload failed {t['upload_failed']:,}"]
    if "registers" in t:
        parts.append(f"register runs {t['registers']}")
    if "chrome" in t:
        parts.append(f"Chrome batches {t['chrome']}")
    if t.get("errors"):
        parts.append(f"failed cycles {t['errors']}")
    return " · ".join(parts)


class Log:
    def __init__(self, path: pathlib.Path | None):
        self.path = path

    def __call__(self, msg: str) -> None:
        line = f"{db.utcnow()} {msg}"
        print(line, flush=True)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")


@contextlib.contextmanager
def run_lock(db_path):
    path = pathlib.Path(f"{db_path}.pipeline.lock")
    fh = path.open("w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fh.close()
        raise RunRefused(f"pipeline run: not started; another run holds {path}; one download writer at a time")
    try:
        yield
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


async def run_ship1(db_path, *, hours: float, render=None, pool_size: int | None = None,
                    concurrency: int | None = None, sample: int = S.SAMPLE_PAGES,
                    pass_pages: int = S.PASS_PAGES, pass_limit: int = 100, min_free_gb: float = MIN_FREE_GB,
                    status_every: float = 60, log_path=STATUS_LOG, classify_csv=headless.CLASSIFY_CSV,
                    staging=None, sched=None, reject_log=pf.REJECT_CSV, free_gb=free_disk_gb,
                    upload: bool = False, register: bool = False, census_workers: int | None = None,
                    phase4_path=None, make_uploader=None, register_runner=None,
                    upload_kw: dict | None = None, plain: bool = False, enqueue: bool = False,
                    pass_budget_min: float = pplain.PASS_BUDGET_MIN, run_pass_fn=None,
                    enqueue_runner=None, yield_csv=None, error_wait_s: float = ERROR_WAIT_S,
                    plain_slice_s: float = PLAIN_SLICE_S, chrome: str | None = None, run_batch_fn=None,
                    chrome_sites: int = CHROME_SITES, chrome_pass_limit: int = 100,
                    chrome_wait_s: float = 300, chrome_reserve_s: float = CHROME_RESERVE_S) -> dict:
    if chrome is not None and chrome not in CHROME_TIMINGS:
        raise ValueError(f"chrome must be one of {CHROME_TIMINGS}, not {chrome!r}")
    log = Log(log_path)
    yield_csv = yield_csv or pplain.YIELD_CSV
    conn = db.init_crawl(db_path)
    loop = asyncio.get_running_loop()
    writer = Writer(conn, loop)
    t0 = time.monotonic()
    deadline = t0 + hours * 3600                          # the appointment: everything ends by here
    reserve = chrome_reserve_s if chrome == "end" else 0.0
    auto_deadline = deadline - reserve                    # automated actions end here
    why = {"stop": ""}

    def should_stop() -> bool:
        if why["stop"]:
            return True
        if time.monotonic() >= auto_deadline:
            why["stop"] = f"--hours {hours:g} reached" + (
                f" (automated work ends {reserve:.0f} s early for --chrome --end)" if reserve else "")
        elif free_gb() < min_free_gb:
            why["stop"] = f"free disk under {min_free_gb:g} GB"
        return bool(why["stop"])

    totals = {"moved": 0, "pass": 0, "fail": 0, "pages": 0, "cycles": 0, "errors": 0}
    running = {"plain": None, "headless": None, "chrome": None}
    chrome_stop = asyncio.Event()                         # Ship 5d: first signal -> the Chrome child gets the grace
    act = {"upload": None}
    main_task = asyncio.current_task()

    def hard_stop() -> None:
        """Wall clock or first signal: no new turn anywhere; turns and transfers in flight get the grace."""
        why["cut"] = True
        g = grace_s()
        if running["plain"] is not None:
            running["plain"].cancel()                     # run_pass: no queued site starts; in flight get g
        task = running["headless"]
        if task is not None and not task.done():          # should_stop() is true: no new turn starts
            loop.call_later(g, task.cancel)
        if act["upload"] is not None:
            act["upload"].request_stop(g)

    def on_signal(name: str) -> None:
        if why.get("signal"):
            log(f"{name} again: stopping at once")
            main_task.cancel()
            return
        why["signal"] = name
        why["stop"] = f"{name} received"
        log(f"{name}: stopping after the turns in flight (no new turn or upload starts; turns and uploads in "
            f"flight get up to {grace_s():.0f} s); send {name} again to stop at once")
        hard_stop()
        chrome_stop.set()
        proc = running["chrome"]
        if proc is not None and name == "SIGTERM" and proc.returncode is None:
            proc.send_signal(signal.SIGINT)     # `pipeline po` ends on KeyboardInterrupt and closes its Chrome

    signals = []
    for sig in STOP_SIGNALS:
        try:
            loop.add_signal_handler(sig, on_signal, sig.name)
            signals.append(sig)
        except (ValueError, RuntimeError, NotImplementedError):     # not the main thread
            pass
    if upload:
        totals.update(uploaded=0, upload_failed=0)
    if register:
        totals["registers"] = 0
    if plain:
        totals.update(plain=0, enqueues=0)
    if chrome:
        totals["chrome"] = 0
    up = None

    def clock() -> str:
        now = time.monotonic()
        return (f"wall {now - t0:.0f}s / budget {deadline - t0:.0f}s · "
                f"auto_deadline in {max(0.0, auto_deadline - now):.0f}s"
                + (" · chrome end reserved" if chrome == "end" else ""))

    def status() -> str:
        return clock() + (f" · chrome batches {totals['chrome']}" if chrome else "") + " · " + status_line(
            conn, phase4_path)

    def uploaded_now() -> int:
        a = act["upload"]
        return 0 if a is None else a.uploaded + a.failed

    def do_enqueue() -> None:
        log(f"plain: enqueue up to {pplain.QUEUE_LIMIT:,} (hold listing_harvest)")
        pplain.enqueue(db_path, pplain.QUEUE_LIMIT, runner=enqueue_runner)
        totals["enqueues"] += 1

    async def stage(name, coro, empty):
        """Run a headless step as a task the wall clock / a signal can cut; a cut step returns `empty`."""
        task = asyncio.create_task(coro)
        running[name] = task
        try:
            return await task
        except asyncio.CancelledError:
            if main_task.cancelling() or not why.get("cut"):
                raise
            if conn.in_transaction:
                conn.rollback()
            log(f"{name}: cut {grace_s():.0f} s after the stop ({why['stop']}); rows not reached stay pending")
            return empty
        finally:
            running[name] = None

    async def do_plain() -> tuple[int, int]:
        """Enqueue, plain slice, migrate. Returns (URLs handled, sites migrated). Upload runs alongside."""
        if enqueue and pplain.needs_enqueue(conn):
            do_enqueue()
        n = 0
        if pplain.has_work(conn) and not should_stop():
            budget = min(pass_budget_min * 60, plain_slice_s, max(0.0, auto_deadline - time.monotonic()))
            log(f"plain download: {pplain.pending_n(conn):,} pending on "
                f"{pplain.domains_with_work_n(conn)} site(s); slice budget {budget:.0f} s")
            top_up = (pplain.refill(conn, db_path, runner=enqueue_runner, log=log) if enqueue else None)
            task = asyncio.create_task(pplain.download(db_path, pass_limit=pass_limit, budget_s=budget,
                                                       reject_log=reject_log, top_up=top_up,
                                                       run_pass_fn=run_pass_fn, conn=conn))
            running["plain"] = task
            try:
                n = await task
                log(f"plain download: {n:,} URL(s) handled")
            except asyncio.CancelledError:
                if main_task.cancelling() or not why.get("cut"):
                    raise
                n = 0
                if conn.in_transaction:
                    conn.rollback()
                log(f"plain download: ended by {why.get('signal') or why['stop']}; "
                    f"URLs handled in this slice not counted")
            finally:
                running["plain"] = None
            totals["plain"] += n
            for line in pplain.reject_shapes(reject_log):
                log(line)
        m = migrate.apply(conn)
        totals["moved"] += len(m)
        if m:
            log(f"migrate: {len(m)} site(s) paused by the plain pass -> needs_headless")
        return n, len(m)

    def plain_waiting() -> bool:
        if not plain:
            return False
        if pplain.has_work(conn):
            return True
        if enqueue and not should_stop():
            do_enqueue()                    # the old script enqueues once more before stopping on empty
            return pplain.has_work(conn)
        return False

    async def do_register() -> None:
        r = await preg.run_until(conn, db_path, until=auto_deadline, workers=census_workers,
                                 phase4_path=phase4_path, runner=register_runner, log=log)
        totals["registers"] += int(r["ran"])

    async def po_subprocess(rows, *, sites, pass_limit, budget_min, wait_s):
        """Default Chrome batch: `pipeline po` (pipeline.po.run_batch) as a child; the run waits for it."""
        cmd = [sys.executable, "-m", "pipeline", "po", "--db", str(db_path), "--sites", str(sites),
               "--pass-limit", str(pass_limit), "--wait-s", f"{wait_s:g}"]
        if budget_min is not None:
            cmd += ["--budget-min", f"{budget_min:g}"]
        # Ship 5d: no stdin=DEVNULL; the child inherits the terminal so challenge_sites.wait_for_po reads Enter / s / q
        proc = await asyncio.create_subprocess_exec(*cmd, cwd=str(ROOT))
        running["chrome"] = proc
        try:
            waiter = asyncio.ensure_future(proc.wait())
            stopper = asyncio.ensure_future(chrome_stop.wait())
            try:
                await asyncio.wait({waiter, stopper}, timeout=max(0.0, deadline - time.monotonic()),
                                   return_when=asyncio.FIRST_COMPLETED)
            finally:
                stopper.cancel()
            if not waiter.done():               # Ship 5d: the Chrome child is cut like every other stage
                by_signal = chrome_stop.is_set()
                g = grace_s()
                log(f"chrome: stopped, {'signal' if by_signal else 'wall clock'} at {clock()}; the child gets up "
                    f"to {g:g} s, sites not answered stay needs_po")
                if not by_signal and proc.returncode is None:
                    proc.send_signal(signal.SIGINT)     # a signal was forwarded already (SIGTERM) or came from the tty
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(asyncio.shield(waiter), g)
                if proc.returncode is None:
                    proc.terminate()
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(asyncio.shield(waiter), 10)
                    if proc.returncode is None:
                        proc.kill()
            rc = await waiter
        except asyncio.CancelledError:          # second signal: end the child, its Chrome with it
            if proc.returncode is None:
                proc.send_signal(signal.SIGINT)
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(asyncio.shield(proc.wait()), 10)
                if proc.returncode is None:
                    proc.terminate()
            raise
        finally:
            running["chrome"] = None
        if rc:
            log(f"chrome: pipeline po ended with exit {rc}")

    async def do_chrome() -> None:
        rows = ppo.needs_po_sites(conn)
        if not rows:
            log(f"chrome: PO present (--chrome --{chrome}); no needs_po site with pending URLs")
            return
        now = time.monotonic()
        budget_min = None
        wait_s = min(chrome_wait_s, max(CHROME_MIN_WAIT_S, float(int(deadline - now))))   # Ship 5d
        if chrome == "interleaved":             # part of the same wall clock
            if now >= deadline - chrome_reserve_s:
                log(f"chrome: skipped, wall clock reserve exhausted ({max(0.0, deadline - now):.0f} s left, "
                    f"reserve {chrome_reserve_s:.0f} s)")
                return
            budget_min = (deadline - now) / 60
        take = rows[:chrome_sites]
        log(f"chrome: PO present (--chrome --{chrome}); {len(take)} of {len(rows)} needs_po site(s), "
            f"{sum(r['pending'] for r in take):,} pending; start at {clock()}"
            + (f"; up to {budget_min:.0f} min" if budget_min is not None else "")
            + f"; per site up to {wait_s:g} s; stopped at the deadline"
            + ("; no automated work follows" if chrome == "end" else "")
            + ("; automated work follows until the deadline" if chrome == "start" else ""))
        a = act["upload"]
        if a is not None and not a.task.done():
            await a.pause(grace_s())            # the child writes crawl-new.db: the run's actions wait
        writer.flush()
        kw = dict(sites=chrome_sites, pass_limit=chrome_pass_limit, budget_min=budget_min, wait_s=wait_s)
        try:
            if run_batch_fn is None:
                await po_subprocess(rows, **kw)
            else:
                r = run_batch_fn(rows, **kw)
                if asyncio.iscoroutine(r):
                    await r
        finally:
            if a is not None:
                a.resume()
        totals["chrome"] += 1

    try:
        flags = (" upload" if upload else "") + (" register" if register else "")
        flags5 = (" plain" if plain else "") + (" enqueue" if plain and enqueue else "")
        log(f"pipeline run start: db={db_path} hours={hours:g} sample={sample} pass={pass_pages}"
            + (f" ship2:{flags}" if flags else "") + (f" ship5:{flags5}" if flags5 else "")
            + (f" ship5b: chrome {chrome}" if chrome else ""))
        log(f"appointment: {clock()}" + (f"; Chrome starts by the end, {reserve:.0f} s reserved" if reserve else ""))
        if upload:
            up = (make_uploader or pup.build_uploader)(conn)
        moved = migrate.apply(conn)
        totals["moved"] = len(moved)
        log(f"migrate: {len(moved)} site(s) paused -> needs_headless")
        log("status: " + status())
        if upload:
            n = conn.execute("SELECT COUNT(*) FROM urls WHERE status = 'fetched'").fetchone()[0]
            if n:
                log(f"recover: upload {n:,} fetched row(s) left by an earlier run (next to the downloads)")
            act["upload"] = pup.UploadAction(up, writer, log=log, **(upload_kw or {}))
            act["upload"].start()
        if chrome == "start" and not should_stop():       # Ship 5d: the PO clears needs_po first, then leaves
            await do_chrome()
        if register and not should_stop():
            n = preg.to_register(db_path, phase4_path)
            if n:
                log(f"recover: register {n:,} uploaded page(s) not yet scanned")
                await do_register()

        async def ticker():
            while True:
                await asyncio.sleep(status_every)
                log("status: " + status())

        async def hours_watch():
            """--hours is a hard wall clock for every automated stage (Ship 5c)."""
            await asyncio.sleep(max(0.0, auto_deadline - time.monotonic()))
            if not why.get("cut"):
                should_stop()
                log(f"{why['stop']}: stopping automated work; no new turn or upload starts; "
                    f"turns and uploads in flight get up to {grace_s():.0f} s")
                hard_stop()

        async with contextlib.AsyncExitStack() as stack:
            if render is None:
                from pipeline.browser import HeadlessChrome
                pool = await stack.enter_async_context(HeadlessChrome(size=pool_size))
                render = pool.render
                pool_size = pool.size
            at_once = concurrency or pool_size or 4
            tick = asyncio.create_task(ticker())
            stack.callback(tick.cancel)
            watch = asyncio.create_task(hours_watch())
            stack.callback(watch.cancel)
            fails = 0
            while not should_stop():
                totals["cycles"] += 1
                try:
                    c0 = pplain.url_counts(conn) if plain else None
                    u0 = uploaded_now()
                    pn, pm = await do_plain() if plain else (0, 0)
                    c = await stage("headless", headless.classify_waiting(
                        conn, render, concurrency=at_once, should_stop=should_stop, log=log, sample=sample,
                        pass_pages=pass_pages, csv_path=classify_csv), {"pass": 0, "fail": 0, "undecided": 0})
                    totals["pass"] += c["pass"]
                    totals["fail"] += c["fail"]
                    f = await stage("headless", pf.fetch_headless(
                        conn, render, staging=staging, sched=sched, pass_limit=pass_limit, concurrency=at_once,
                        should_stop=should_stop, log=log, reject_log=reject_log),
                        {"pages": 0, "browser_closed": False})
                    totals["pages"] += f["pages"]
                    if f["browser_closed"]:
                        why["stop"] = "Chrome closed"
                        break
                    if register and totals["cycles"] % preg.EVERY == 0 and not should_stop():
                        await do_register()
                    if plain:
                        pplain.append_yield(yield_csv, conn, totals["cycles"], c0, pplain.url_counts(conn),
                                            reject_log=reject_log, free_gb=free_gb())
                    if chrome == "interleaved" and not should_stop():
                        await do_chrome()
                    fails = 0
                    if why["stop"]:                     # a signal, hours or disk: keep that reason
                        break
                    if not headless.sites_waiting(conn) and not pf.sites_with_work(conn) and not plain_waiting():
                        why["stop"] = "nothing waiting"
                        break
                    if not (c["pass"] or c["fail"] or f["pages"] or uploaded_now() - u0 or pn or pm):
                        why["stop"] = "no progress in a cycle"
                        break
                except Exception as e:                  # as overnight_capture_v2: wait, retry, stop after 5
                    if conn.in_transaction:
                        conn.rollback()
                    fails += 1
                    totals["errors"] += 1
                    log(f"ERROR cycle {totals['cycles']} fail {fails}/{FAIL_STOP}: {type(e).__name__}: {e}")
                    if fails >= FAIL_STOP:
                        why["stop"] = f"{FAIL_STOP} failed cycles in a row"
                        break
                    end = time.monotonic() + error_wait_s
                    while not should_stop() and time.monotonic() < end:
                        await asyncio.sleep(min(1.0, max(0.0, end - time.monotonic())))
        a = act["upload"]
        if a is not None:
            if not why.get("cut"):
                log("upload: final drain, until the wall clock")
                await a.finish(auto_deadline)
            await a.stop(grace_s())
            totals["uploaded"], totals["upload_failed"] = a.uploaded, a.failed
        writer.flush()
        if register:
            if why.get("cut"):
                log(f"register: not run at the end ({why['stop']}); the next run's recover registers")
            else:
                await do_register()
        if chrome == "end":
            if why.get("signal"):
                log(f"chrome: --chrome --end skipped, {why['signal']} received")
            else:
                await do_chrome()
        if plain:
            for line in pplain.reject_shapes(reject_log, 40):
                log(line)
        log(f"pipeline run end ({why['stop'] or 'stopped'}): {describe_totals(totals)}")
        log("status: " + status())
        left = [] if upload else ["upload (./venv/bin/python -m fetch.upload_new)"]
        if not register:
            left.append(REGISTER_LEFT)
        if not chrome:
            left.append("PO's Chrome (./venv/bin/python -m pipeline po; or pipeline run --chrome --start|--end|--interleaved)")
        left.append("templates (./venv/bin/python -m pipeline templates status | learn --count N | apply --hours H)")
        if left:
            log("not started here: " + ", ".join(left))
        totals["stop"] = why["stop"]
        return totals
    finally:
        for sig in signals:
            loop.remove_signal_handler(sig)
        a = act["upload"]
        if a is not None and a.task is not None and not a.task.done():
            a.task.cancel()
            a.pool.shutdown(wait=False, cancel_futures=True)
        if up is not None and make_uploader is None:
            pup.close_uploader(up)
        conn.close()


def refuse_other_writers(lines=None) -> None:
    """Spec G: no `pipeline run` next to the old capture loops (two writers on crawl-new.db)."""
    try:
        found = pplain.other_writers(lines)
    except pplain.ProcessListUnreadable as e:
        raise RunRefused("pipeline run: not started; the process list cannot be read, so a running "
                         f"fetch.overnight_capture_v2 or fetch.capture_loop cannot be ruled out ({e})") from None
    if found:
        raise RunRefused("pipeline run: not started; another capture process writes crawl-new.db, stop it first:\n  "
                         + "\n  ".join(found))


def run(db_path, *, process_lines=None, **kw) -> dict:
    refuse_other_writers(process_lines)
    with run_lock(db_path):
        return asyncio.run(run_ship1(db_path, **kw))
