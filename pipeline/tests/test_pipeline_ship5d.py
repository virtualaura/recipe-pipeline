"""Ship 5d: Chrome at start, the terminal for the Chrome child, the Chrome child cut at the deadline
(CC-PIPELINE-SHIP5d-PROMPT-08DEC2026.md).

No network, no GCS, no Chrome, no production database: the Chrome child is a stub Python process (or a fake
returning at once); the plain pass and the page loads are fakes; the database is a temp SQLite file.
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
from pipeline import __main__ as cli
from pipeline import run as pr
from pipeline.tests.test_pipeline_run import render_fn
from pipeline.tests.test_pipeline_ship5 import FakePass, go, kw
from pipeline.tests.test_pipeline_ship5b import PINNED, Batch, po_fx

SHIP5D_BASE = "c6e36f50e"   # last commit before the Ship 5d build
GRACE = 0.5

# A stand-in for `pipeline po`: writes how it ended to argv[1], sleeps; with argv[2] == "deaf" it ignores SIGINT.
CHILD = """
import pathlib, signal, sys, time
out = pathlib.Path(sys.argv[1])
def on_int(*a):
    if sys.argv[2] == "deaf":
        out.write_text("SIGINT ignored")
        return
    out.write_text("SIGINT")
    sys.exit(130)
signal.signal(signal.SIGINT, on_int)
out.write_text("started")
time.sleep(120)
out.write_text("slept out")
"""


@pytest.fixture
def short_grace(monkeypatch):
    monkeypatch.setattr(a6, "HARD_STOP_GRACE_S", GRACE)


def stub_child(monkeypatch, out, mode="normal"):
    """Replace the `pipeline po` spawn by the stub child; record the argv and kwargs of the spawn."""
    real = asyncio.create_subprocess_exec
    seen = {}

    async def spawn(*cmd, **k):
        seen.update(cmd=list(cmd), kwargs=k)
        return await real(sys.executable, "-c", CHILD, str(out), mode, **k)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    return seen


def quick_child(monkeypatch):
    seen = {}

    async def spawn(*cmd, **k):
        seen.update(cmd=list(cmd), kwargs=k)

        class P:
            returncode = 0

            async def wait(self):
                return 0
        return P()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    return seen


# --- 1. CLI ------------------------------------------------------------------------------------------------

def test_cli_accepts_chrome_start(monkeypatch):
    seen = {}

    def fake_run(db_path, **k):
        seen.update(k)
        return {"stop": "nothing waiting"}
    monkeypatch.setattr(pr, "run", fake_run)
    assert cli.main(["run", "--hours", "1", "--chrome", "--start"]) == 0
    assert seen["chrome"] == "start"


@pytest.mark.parametrize("flags", [["--chrome"], ["--start"], ["--chrome", "--start", "--end"],
                                   ["--chrome", "--start", "--interleaved"], ["--start", "--end"]])
def test_cli_refuses_wrong_chrome_timing(monkeypatch, capsys, flags):
    monkeypatch.setattr(pr, "run", lambda *a, **k: pytest.fail("run started"))
    assert cli.main(["run", "--hours", "1", *flags]) == 2
    assert "pipeline run: not started; --" in capsys.readouterr().out


def test_chrome_timings():
    assert pr.CHROME_TIMINGS == ("start", "end", "interleaved")


# --- 2. stdin: the child gets the terminal -------------------------------------------------------------------

@pytest.mark.parametrize("timing", ["start", "end", "interleaved"])
def test_chrome_child_inherits_stdin(fx, tmp_path, monkeypatch, timing):
    po_fx(fx)
    seen = quick_child(monkeypatch)
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), chrome=timing)
    assert seen["cmd"][1:4] == ["-m", "pipeline", "po"]
    assert "stdin" not in seen["kwargs"] and "stdout" not in seen["kwargs"] and "stderr" not in seen["kwargs"]
    assert seen["kwargs"] == {"cwd": str(ROOT)}


# --- 3. --chrome --start runs before any automated work ---------------------------------------------------

def test_chrome_start_runs_once_before_plain_and_headless(fx, tmp_path):
    po_fx(fx)
    order = []
    fake = FakePass(per_site=1)

    async def plain(db_path, pass_limit, **k):
        order.append("plain")
        return await fake(db_path, pass_limit, **k)
    base = render_fn()

    async def render(url, *a, **k):
        order.append("headless")
        return await base(url, *a, **k)
    batch = Batch(order)
    out = go(fx, tmp_path, render, run_pass_fn=plain, run_batch_fn=batch, chrome="start")
    assert order[0] == "chrome" and order.count("chrome") == 1 and "plain" in order
    assert out["chrome"] == 1 and out["stop"] == "nothing waiting"
    log = (tmp_path / "status.log").read_text()
    assert "chrome: PO present (--chrome --start); 2 of 2 needs_po site(s)" in log
    assert "automated work follows until the deadline" in log
    assert "chrome end reserved" not in log                                  # no end reserve with --start
    assert "Chrome batches 1" in next(ln for ln in log.splitlines() if "pipeline run end (" in ln)


def test_chrome_start_has_no_end_reserve(fx, tmp_path):
    po_fx(fx)
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), run_batch_fn=Batch(), chrome="start",
             hours=0.001, chrome_reserve_s=100)
    log = (tmp_path / "status.log").read_text()
    assert "appointment: wall 0s / budget 4s · auto_deadline in 4s" in log
    assert "early for --chrome --end" not in out["stop"]


def test_status_line_shows_chrome_batches(fx, tmp_path):
    po_fx(fx)
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), run_batch_fn=Batch(), chrome="start")
    lines = [ln for ln in (tmp_path / "status.log").read_text().splitlines() if " status: wall " in ln]
    assert "· chrome batches 0 ·" in lines[0] and "· chrome batches 1 ·" in lines[-1]


# --- 4. the deadline stops the Chrome child -------------------------------------------------------------------

@pytest.mark.parametrize("timing", ["start", "end"])
def test_deadline_stops_a_sleeping_chrome_child(fx, tmp_path, monkeypatch, short_grace, timing):
    po_fx(fx)
    out_file = tmp_path / "child.txt"
    stub_child(monkeypatch, out_file)
    t0 = time.monotonic()
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), chrome=timing, hours=0.001,
             chrome_reserve_s=2.0)                                          # deadline 3.6 s
    took = time.monotonic() - t0
    assert out_file.read_text() == "SIGINT"
    assert took < 3.6 + GRACE + 2.0
    log = (tmp_path / "status.log").read_text()
    assert "chrome: stopped, wall clock" in log
    if timing == "start":                       # with --end the automated part ended first ("nothing waiting")
        assert "pipeline run end (--hours 0.001 reached" in log


def test_chrome_child_deaf_to_sigint_is_terminated_after_grace(fx, tmp_path, monkeypatch, short_grace):
    po_fx(fx)
    out_file = tmp_path / "child.txt"
    stub_child(monkeypatch, out_file, mode="deaf")
    t0 = time.monotonic()
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), chrome="start", hours=0.001)
    took = time.monotonic() - t0
    assert out_file.read_text() == "SIGINT ignored"                       # then SIGTERM ended it
    assert 3.6 + GRACE - 0.2 <= took < 3.6 + GRACE + 2.0
    assert "chrome: stopped, wall clock" in (tmp_path / "status.log").read_text()


def test_first_sigterm_stops_the_chrome_child_within_grace(fx, tmp_path, monkeypatch, short_grace):
    po_fx(fx)
    out_file = tmp_path / "child.txt"
    stub_child(monkeypatch, out_file)
    timer = threading.Timer(1.0, os.kill, (os.getpid(), signal.SIGTERM))
    t0 = time.monotonic()
    timer.start()
    try:
        out = pr.run(str(fx.path), render=render_fn(), run_pass_fn=FakePass(per_site=1), chrome="start",
                     **kw(tmp_path))
    finally:
        timer.cancel()
    took = time.monotonic() - t0
    assert out["stop"] == "SIGTERM received" and out_file.read_text() == "SIGINT"
    assert took < 1.0 + GRACE + 2.0
    assert "chrome: stopped, signal" in (tmp_path / "status.log").read_text()


# --- 5. --wait-s cut to the time left ---------------------------------------------------------------------------

def test_wait_s_cut_to_time_left(fx, tmp_path, monkeypatch):
    po_fx(fx)
    seen = quick_child(monkeypatch)
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), chrome="start", hours=0.001)   # 3.6 s left
    argv = seen["cmd"]
    assert argv[argv.index("--wait-s") + 1] == "5"                          # floor CHROME_MIN_WAIT_S


def test_wait_s_cut_between_floor_and_default(fx, tmp_path):
    po_fx(fx)
    batch = Batch()
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), run_batch_fn=batch, chrome="start",
       hours=0.01)                                                            # 36 s left
    assert 30 <= batch.calls[0][1]["wait_s"] <= 36


def test_wait_s_default_with_time_left(fx, tmp_path):
    po_fx(fx)
    batch = Batch()
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), run_batch_fn=batch, chrome="start")
    assert batch.calls[0][1]["wait_s"] == 300


# --- 7. pinned files ----------------------------------------------------------------------------------------------

def test_pinned_files_unchanged_since_ship5d_base():
    r = subprocess.run(["git", "diff", "--stat", SHIP5D_BASE, "--", *PINNED, "fetch/challenge_sites.py",
                        "pipeline/db_writer.py", "pipeline/upload.py", "crawl/a6_fetch.py"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"git diff unavailable: {r.stderr.strip()}")
    assert r.stdout == ""
