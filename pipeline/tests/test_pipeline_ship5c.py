"""Ship 5c: parallel actions, serial DB writes, wall-clock appointment (CC-PIPELINE-SHIP5c-PROMPT-08DEC2026.md).

No network, no GCS, no Chrome, no page scan, no production database: the plain pass, the GCS transfer, the
headless page load, the register subprocess and the Chrome batch are fakes; the database is a temp SQLite file.
"""
from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
import threading
import time

import pytest

from common.config import ROOT
from crawl import a6_fetch as a6
from pipeline import register as preg
from pipeline import run as pr
from pipeline import states as S
from pipeline.db_writer import Writer
from pipeline.tests.fakes import FakeUp, up_kw
from pipeline.tests.test_pipeline_run import render_fn
from pipeline.tests.test_pipeline_ship2 import Runner, phase4, uploaded
from pipeline.tests.test_pipeline_ship5 import FakePass, go, kw
from pipeline.tests.test_pipeline_ship5b import PINNED, Batch, po_fx

SHIP5C_BASE = "b7368cce0"   # last commit before the Ship 5c build


@pytest.fixture
def short_grace(monkeypatch):
    monkeypatch.setattr(a6, "HARD_STOP_GRACE_S", 0.3)


def overlaps(a, b) -> bool:
    return a[0] < b[1] and b[0] < a[1]


# --- 1. parallel actions, serial writes ------------------------------------------------------------------

def test_plain_fetch_and_upload_transfer_overlap_while_writes_stay_serial(fx, tmp_path):
    fx.domain("a.com").urls("a.com", 8)
    fx.domain("left.com").urls("left.com", 12, status="fetched")          # staged: the upload has work at once
    main = threading.get_ident()
    seen = {"plain": None, "open_at_await": 0, "writes": []}

    async def plain(db_path, pass_limit, conn=None, **k):
        """Plain pass on the run's connection (as run_pass with conn=): an awaited fetch, then a write."""
        assert conn is not None, "the plain pass must write on the run's connection"
        conn.set_trace_callback(lambda sql: seen["writes"].append((threading.get_ident(), sql.split()[0].upper())))
        stop = asyncio.Event()

        async def watch():                                # runs only at awaits: sees any write left open there
            while not stop.is_set():
                seen["open_at_await"] += int(conn.in_transaction)
                await asyncio.sleep(0.001)
        w = asyncio.create_task(watch())
        t0 = time.monotonic()
        n = 0
        try:
            for (h,) in conn.execute("SELECT url_hash FROM urls WHERE domain='a.com' AND status='pending'").fetchall():
                await asyncio.sleep(0.05)                 # the HTTP fetch (action)
                conn.execute("UPDATE urls SET status='fetched' WHERE url_hash=?", (h,))
                conn.commit()                             # the row's write, no await inside
                n += 1
        finally:
            stop.set()
            await w
            conn.set_trace_callback(None)
            seen["plain"] = (t0, time.monotonic())
        return {"a.com": n}
    store = {}
    go(fx, tmp_path, render_fn(), run_pass_fn=plain, **up_kw(store, transfer_s=0.1, workers=3, commit_s=0.005))
    up = store["up"]
    assert any(overlaps(seen["plain"], t[:2]) for t in up.transfers)       # actions in flight together
    assert any(t[2] != main for t in up.transfers)                         # transfers ran in worker threads
    commits = sorted(c[:2] for c in up.commits)
    assert all(a[1] <= b[0] for a, b in zip(commits, commits[1:]))         # commit sections never overlap
    assert all(c[2] == main for c in up.commits)                           # every commit on the writer thread
    assert {t for t, op in seen["writes"] if op in ("UPDATE", "INSERT", "DELETE", "COMMIT")} == {main}
    assert seen["open_at_await"] == 0                                      # no write spans an await
    assert fx.url_counts("a.com") == {"uploaded": 8} and fx.url_counts("left.com") == {"uploaded": 12}


def test_writer_refuses_other_threads_and_nesting_and_acknowledges_submit(fx):
    async def main():
        w = Writer(fx.conn, asyncio.get_running_loop())
        with pytest.raises(RuntimeError, match="nested"):
            w.job(lambda: w.job(lambda: None))
        err = {}

        def from_thread():
            try:
                w.job(lambda: None)
            except RuntimeError as e:
                err["e"] = str(e)
        t = threading.Thread(target=from_thread)
        t.start()
        t.join()
        fx.domain("x.com")

        def write():
            fx.conn.execute("UPDATE domains SET status='paused' WHERE domain='x.com'")
            return "done"
        fut = await asyncio.to_thread(lambda: w.submit(write).result(5))
        return err, fut, w.idle()
    err, ack, idle = asyncio.run(main())
    assert "off the writer thread" in err["e"] and ack == "done" and idle
    assert fx.status("x.com")[0] == "paused"


# --- 2. headless respects --hours ------------------------------------------------------------------------

def slow_render(seconds):
    async def render(url):
        await asyncio.sleep(seconds)
        return await render_fn()(url)
    return render


@pytest.mark.parametrize("status,tier", [("crawling", S.TIER_HEADLESS), (S.NEEDS_HEADLESS, "T1")])
def test_headless_download_and_test_stop_at_hours(fx, tmp_path, short_grace, status, tier):
    fx.domain("h.com", status, tier).urls("h.com", 20)
    t0 = time.monotonic()
    out = go(fx, tmp_path, slow_render(600), run_pass_fn=FakePass(), hours=0.0003)     # 1.08 s
    assert time.monotonic() - t0 < 1.08 + 0.3 + 2
    assert "--hours" in out["stop"]
    assert fx.url_counts("h.com") == {"pending": 20} and fx.status("h.com")[0] == status
    assert "headless: cut 0 s after the stop" in (tmp_path / "status.log").read_text()


# --- 3. --chrome --end is an appointment ---------------------------------------------------------------------

def test_chrome_end_starts_by_the_deadline_after_automated_work_stops(fx, tmp_path, short_grace):
    po_fx(fx)
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 50)      # headless work that would run long
    batch = Batch()
    t0 = time.monotonic()
    out = go(fx, tmp_path, slow_render(600), run_pass_fn=FakePass(), run_batch_fn=batch, chrome="end",
             hours=0.002, chrome_reserve_s=4.0)                             # appointment 7.2 s, automated 3.2 s
    deadline, auto = t0 + 7.2, t0 + 3.2
    assert len(batch.calls) == 1 and auto <= batch.started <= deadline + 0.2
    assert out["stop"].startswith("--hours 0.002 reached (automated work ends 4 s early")
    log = (tmp_path / "status.log").read_text()
    assert "chrome: PO present (--chrome --end)" in log and "no automated work follows" in log
    assert "appointment: wall 0s / budget 7s · auto_deadline in 3s · chrome end reserved" in log


# --- 4. --chrome --interleaved skips when the reserve is gone -------------------------------------------------

def test_chrome_interleaved_skipped_when_reserve_exhausted(fx, tmp_path):
    po_fx(fx)
    batch = Batch()
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), run_batch_fn=batch, chrome="interleaved",
       hours=0.001, chrome_reserve_s=10)                                    # 3.6 s left < 10 s reserve
    assert batch.calls == []
    assert "chrome: skipped, wall clock reserve exhausted" in (tmp_path / "status.log").read_text()


# --- 5. #603: a signal stops an upload drain within the grace ------------------------------------------------

def test_sigint_during_slow_upload_drain_stops_within_grace(fx, tmp_path):
    fx.domain("left.com").urls("left.com", 40, status="fetched")
    store = {}
    timer = threading.Timer(0.6, os.kill, (os.getpid(), signal.SIGINT))
    timer.start()
    t0 = time.monotonic()
    try:
        out = pr.run(str(fx.path), render=render_fn(), run_pass_fn=FakePass(), **kw(tmp_path, plain=False),
                     **up_kw(store, transfer_s=0.4, workers=2))            # the full drain would take 8 s
    finally:
        timer.cancel()
    assert time.monotonic() - t0 < 3
    assert out["stop"] == "SIGINT received"
    left = fx.url_counts("left.com")
    assert 0 < left["uploaded"] < 40 and left["fetched"] == 40 - left["uploaded"]
    log = (tmp_path / "status.log").read_text()
    assert "register: not run" not in log                                   # register is off here
    assert "pipeline run end (SIGINT received)" in log


# --- 6. recover upload first, inside auto_deadline when Chrome end is set ----------------------------------

def test_recover_upload_starts_first_and_stops_at_auto_deadline(fx, tmp_path, short_grace):
    po_fx(fx)
    fx.domain("left.com").urls("left.com", 30, status="fetched")
    batch = Batch()
    store = {}
    t0 = time.monotonic()
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), run_batch_fn=batch, chrome="end",
       hours=0.001, chrome_reserve_s=2.0, **up_kw(store, transfer_s=0.3, workers=1))   # automated 1.6 s
    auto = t0 + 1.6
    up = store["up"]
    assert up.commits and all(end <= auto + 0.3 + 0.2 for _, end, _ in up.commits)
    assert all(end <= batch.started for _, end, _ in up.commits)
    assert 0 < fx.url_counts("left.com").get("uploaded", 0) < 30
    log = (tmp_path / "status.log").read_text()
    assert log.index("recover: upload 30") < log.index("plain download:")


# --- register inside the wall clock -------------------------------------------------------------------------

def test_register_not_started_without_time_left(fx, tmp_path):
    uploaded(fx, "old.com", 2)
    r = Runner()
    out = asyncio.run(preg.run_until(fx.conn, fx.path, until=time.monotonic() - 1, phase4_path=phase4(tmp_path),
                                     runner=r, log=lambda m: None))
    assert out["ran"] is False and r.calls == []


def test_register_subprocess_stopped_at_the_wall_clock(fx, tmp_path, monkeypatch):
    uploaded(fx, "old.com", 2)
    monkeypatch.setattr(preg, "command", lambda workers=None: [sys.executable, "-c", "import time; time.sleep(30)"])
    lines = []
    t0 = time.monotonic()
    out = asyncio.run(preg.run_until(fx.conn, fx.path, until=time.monotonic() + 0.5, phase4_path=phase4(tmp_path),
                                     log=lines.append))
    assert time.monotonic() - t0 < 5 and out["ran"] and out["rc"] != 0
    assert any("stopped at the wall clock" in m for m in lines) and fx.events(S.EV_REGISTER) == [None]


def test_no_final_register_after_hours(fx, tmp_path, short_grace):
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 5)
    uploaded(fx, "old.com", 1)
    r = Runner()
    go(fx, tmp_path, slow_render(600), run_pass_fn=FakePass(), hours=0.0003, register=True, register_runner=r,
       phase4_path=phase4(tmp_path))
    assert len(r.calls) == 1                                                # the recover scan only
    assert "register: not run at the end (--hours" in (tmp_path / "status.log").read_text()


# --- D. status line shows the wall clock -------------------------------------------------------------------

def test_status_lines_show_wall_clock(fx, tmp_path):
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 3)
    go(fx, tmp_path, slow_render(0.2), run_pass_fn=FakePass(), status_every=0.1, concurrency=1, pass_limit=1)
    lines = [ln for ln in (tmp_path / "status.log").read_text().splitlines() if " status: wall " in ln]
    assert len(lines) >= 3 and all("/ budget 3600s · auto_deadline in " in ln for ln in lines)


def test_constants():
    assert pr.CHROME_RESERVE_S == 120 and a6.HARD_STOP_GRACE_S == 60


# --- 9. pinned files --------------------------------------------------------------------------------------

def test_pinned_files_unchanged_since_ship5c_base():
    r = subprocess.run(["git", "diff", "--stat", SHIP5C_BASE, "--", *PINNED, "phase4/cc-headless/cc_loop.py"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"git diff unavailable: {r.stderr.strip()}")
    assert r.stdout == ""
