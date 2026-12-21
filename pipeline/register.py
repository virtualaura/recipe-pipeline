"""Ship 2 register step: `pipeline run --register` adds uploaded new pages to state/phase4.db table `page`.

Off by default. Runs `python -m phase4.markup_census --add-new [--workers N]` as a subprocess, as
fetch/overnight_capture_v2.py census() does. phase4/markup_census.py is not edited; its database paths
are hard-coded (state/crawl-new.db read only, state/phase4.db written), so tests check the command line
and never run it.

`to register` = crawl-new rows `uploaded` with gcs_html under new/ whose url has no row in phase4.db
table `page` (the same rows markup_census --add-new picks). Read with both files opened read only.
None when state/phase4.db is absent or cannot be read: the status line prints `to register n/a`.

One event per register run: pipeline_register, detail "to_register N rc N".
Ship 6: after each scan, pipeline.refresh.confirm_new_recipes moves the check ladder of sites whose refresh-found
addresses the scan confirmed as recipes (a no-op before `refresh migrate-done --apply` adds the columns).
"""
from __future__ import annotations

import contextlib
import pathlib
import sqlite3
import subprocess
import sys

from common import db
from common.config import ROOT
from pipeline import states as S

EVERY = 3       # every third run cycle, and once at the end (as overnight_capture_v2 CENSUS_EVERY)


def _ro_uri(path) -> str:
    return f"file:{pathlib.Path(path).resolve()}?mode=ro"


def to_register(crawl_path, phase4_path=None) -> int | None:
    phase4_path = phase4_path or S.PHASE4
    if not pathlib.Path(phase4_path).is_file() or not pathlib.Path(crawl_path).is_file():
        return None
    try:
        with contextlib.closing(sqlite3.connect(_ro_uri(phase4_path), uri=True)) as c:
            c.execute("ATTACH DATABASE ? AS cn", (_ro_uri(crawl_path),))
            return c.execute(
                "SELECT COUNT(*) FROM cn.urls u WHERE u.status='uploaded' AND u.gcs_html LIKE 'new/%' "
                "AND NOT EXISTS (SELECT 1 FROM main.page p WHERE p.url = u.url)").fetchone()[0]
    except sqlite3.Error:
        return None


def confirm_refresh(conn, phase4_path=None, log=print) -> list[str]:
    """Ship 6 hook: pipeline.refresh.confirm_new_recipes; an error is logged, never raised (downloads go on)."""
    from pipeline import refresh
    try:
        sites = refresh.confirm_new_recipes(conn, phase4_path)
    except sqlite3.Error as e:
        log(f"register: refresh confirm skipped ({type(e).__name__}: {e})")
        return []
    if sites:
        log(f"register: refresh confirmed a new recipe on {len(sites)} site(s); check ladder one step shorter")
    return sites


def command(workers: int | None = None) -> list[str]:
    cmd = [sys.executable, "-m", "phase4.markup_census", "--add-new"]
    if workers:
        cmd += ["--workers", str(workers)]
    return cmd


def run(conn, crawl_path, *, workers: int | None = None, phase4_path=None, runner=subprocess.run,
        log=print) -> dict:
    """Run the census when `to register` is above 0. A non-zero exit is logged, not raised: downloads go on."""
    n = to_register(crawl_path, phase4_path)
    if not n:
        log(f"register: to register {'n/a' if n is None else 0}; not run")
        return {"ran": False, "to_register": n, "rc": None}
    cmd = command(workers)
    log(f"register: {n:,} to register; " + " ".join(cmd))
    rc = runner(cmd, cwd=str(ROOT)).returncode
    after = to_register(crawl_path, phase4_path)
    db.log_event(conn, S.EV_REGISTER, None, f"to_register {n} rc {rc} after {after}")
    conn.commit()
    log(f"register: exit {rc}; to register now {'n/a' if after is None else f'{after:,}'}")
    confirmed = confirm_refresh(conn, phase4_path, log)
    return {"ran": True, "to_register": n, "rc": rc, "after": after, "refresh_confirmed": confirmed}


async def run_until(conn, crawl_path, *, until: float, workers: int | None = None, phase4_path=None,
                    runner=None, log=print) -> dict:
    """Ship 5c: `run` inside the wall clock. Not started with no time left before `until` (time.monotonic());
    a scan still running at `until` is stopped (SIGTERM, then SIGKILL after 10 s) and logged; the pages it
    did not add stay `to register` for the next run. `runner` (tests) is called as in `run`."""
    import asyncio
    import time
    n = to_register(crawl_path, phase4_path)
    if not n:
        log(f"register: to register {'n/a' if n is None else 0}; not run")
        return {"ran": False, "to_register": n, "rc": None}
    left = until - time.monotonic()
    if left <= 0:
        log(f"register: {n:,} to register; skipped, no time left on the wall clock")
        return {"ran": False, "to_register": n, "rc": None}
    cmd = command(workers)
    log(f"register: {n:,} to register; " + " ".join(cmd) + f" (up to {left:.0f} s)")
    if runner is not None:
        rc = runner(cmd, cwd=str(ROOT)).returncode
    else:
        proc = await asyncio.create_subprocess_exec(*cmd, cwd=str(ROOT), stdin=asyncio.subprocess.DEVNULL)
        try:
            rc = await asyncio.wait_for(asyncio.shield(proc.wait()), left)
        except (asyncio.TimeoutError, asyncio.CancelledError) as e:
            if proc.returncode is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(asyncio.shield(proc.wait()), 10)
                except (asyncio.TimeoutError, asyncio.CancelledError):
                    proc.kill()
            if isinstance(e, asyncio.CancelledError):
                raise
            rc = proc.returncode
            log(f"register: stopped at the wall clock (exit {rc})")
    after = to_register(crawl_path, phase4_path)
    db.log_event(conn, S.EV_REGISTER, None, f"to_register {n} rc {rc} after {after}")
    conn.commit()
    log(f"register: exit {rc}; to register now {'n/a' if after is None else f'{after:,}'}")
    confirmed = confirm_refresh(conn, phase4_path, log)
    return {"ran": True, "to_register": n, "rc": rc, "after": after, "refresh_confirmed": confirmed}
