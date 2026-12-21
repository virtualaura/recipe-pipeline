"""Ship 5b: hard stop, recover then slice, opt-in Chrome (CC-PIPELINE-SHIP5b-PROMPT-08DEC2026.md).

No network, no GCS, no Chrome, no production database: run_pass / run_domain_pass, the uploader tick, the register
subprocess and the Chrome batch are fakes; the database is a temp SQLite file.
"""
from __future__ import annotations

import asyncio
import os
import signal
import sqlite3
import subprocess
import time

import pytest

from common import db
from common.config import ROOT
from crawl import a6_fetch as a6
from pipeline import __main__ as cli
from pipeline import run as pr
from pipeline import states as S
from pipeline.tests.fakes import up_kw
from pipeline.tests.test_pipeline_run import render_fn
from pipeline.tests.test_pipeline_ship2 import Runner, phase4, uploaded
from pipeline.tests.test_pipeline_ship5 import FakePass, go, kw, lock_free

SHIP5B_BASE = "eb69a2a80"   # last commit before the Ship 5b build
PINNED = ["fetch/overnight_capture_v2.py", "fetch/queue_s2_batch.py", "phase4/cc-templates/",
          ":(exclude)phase4/cc-templates/templates/",   # saved templates are cc-headless loop output (Ship 5g)
          "phase4/cc-headless/cc_loop.py", "phase4/cc-headless/remeasure_loop.py"]


# Ship 5c: upload is an action next to the downloads (pipeline.upload.UploadAction); its fake is FakeUp.


# --- A. a6_fetch hard stop (unit, real run_pass, fake turns) -----------------------------------------

def seed(path, n):
    conn = db.init_crawl(path)
    for i in range(n):
        d = f"s{i}.com"
        conn.execute("INSERT INTO domains(domain, status, fetch_tier) VALUES (?, 'crawling', 'T1')", (d,))
        conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, status) VALUES (?,?,?,?, 'pending')",
                     (f"u-{d}", d, f"https://{d}/1", f"https://{d}/1"))
    conn.commit()
    conn.close()


def pending(path):
    with sqlite3.connect(path) as c:
        return c.execute("SELECT COUNT(*) FROM urls WHERE status='pending'").fetchone()[0]


@pytest.fixture
def two_workers(monkeypatch):
    monkeypatch.setattr(a6, "_fetch_concurrency", lambda cfg: 2)
    monkeypatch.setattr(a6, "REFILL_INTERVAL_S", 0.05)


def turns(calls, sleep_s, write=False):
    async def run_domain_pass(self, domain, limit):
        calls.append(domain)
        await asyncio.sleep(sleep_s)
        if write:
            self.conn.execute("UPDATE urls SET status='fetched' WHERE domain=?", (domain,))
            self.conn.commit()
        return 1
    return run_domain_pass


def test_budget_end_starts_no_queued_site(tmp_path, monkeypatch, two_workers):
    """Old rule: after the budget every site already queued got one more turn (6 turns here). Now 2."""
    path = tmp_path / "c.db"
    seed(path, 6)
    calls = []
    monkeypatch.setattr(a6.FetchWorker, "run_domain_pass", turns(calls, 1.5))
    asyncio.run(asyncio.wait_for(a6.run_pass(str(path), 10, budget_s=1.0), 20))
    assert len(calls) == 2 and pending(path) == 6


def test_turn_in_flight_past_grace_is_cancelled(tmp_path, monkeypatch, capsys, two_workers):
    path = tmp_path / "c.db"
    seed(path, 6)
    calls = []
    monkeypatch.setattr(a6, "HARD_STOP_GRACE_S", 0.5)
    monkeypatch.setattr(a6.FetchWorker, "run_domain_pass", turns(calls, 3600))
    t0 = time.monotonic()
    asyncio.run(asyncio.wait_for(a6.run_pass(str(path), 10, budget_s=0.5), 20))
    assert time.monotonic() - t0 < 5
    assert len(calls) == 2 and pending(path) == 6                           # URLs stay for the next pass
    assert "still in flight after 0 s are cancelled; their pending URLs stay" in capsys.readouterr().out


def test_cancel_starts_no_queued_site_and_finishes_turns_in_flight(tmp_path, monkeypatch, two_workers):
    path = tmp_path / "c.db"
    seed(path, 6)
    calls = []
    monkeypatch.setattr(a6.FetchWorker, "run_domain_pass", turns(calls, 0.5, write=True))

    async def main():
        task = asyncio.create_task(a6.run_pass(str(path), 10))
        while len(calls) < 2:
            await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(asyncio.wait_for(main(), 20))
    assert len(calls) == 2                                                  # 4 queued sites never started
    assert pending(path) == 4                                               # the 2 turns in flight finished


def test_cancel_cuts_turns_in_flight_after_grace(tmp_path, monkeypatch, two_workers):
    path = tmp_path / "c.db"
    seed(path, 6)
    calls = []
    monkeypatch.setattr(a6, "HARD_STOP_GRACE_S", 0.5)
    monkeypatch.setattr(a6.FetchWorker, "run_domain_pass", turns(calls, 3600))

    async def main():
        task = asyncio.create_task(a6.run_pass(str(path), 10))
        while len(calls) < 2:
            await asyncio.sleep(0.01)
        t0 = time.monotonic()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        return time.monotonic() - t0
    assert asyncio.run(asyncio.wait_for(main(), 20)) < 3
    assert len(calls) == 2 and pending(path) == 6


def test_grace_is_60_s():
    assert a6.HARD_STOP_GRACE_S == 60


# --- 1. --hours is a hard wall clock -------------------------------------------------------------------

def test_hours_cancel_a_long_plain_pass_and_the_upload(fx, tmp_path):
    fx.domain("a.com").urls("a.com", 5)
    fx.domain("left.com").urls("left.com", 2, status="fetched")
    order, seen, store = [], {}, {}

    async def ten_minutes(db_path, pass_limit, **k):                   # ignores its budget
        order.append("plain")
        seen["budget"] = k["budget_s"]
        try:
            await asyncio.sleep(600)
        except asyncio.CancelledError:
            order.append("cancelled")
            raise
        return {}
    t0 = time.monotonic()
    out = go(fx, tmp_path, render_fn(), run_pass_fn=ten_minutes, hours=0.0005, **up_kw(store))   # 1.8 s
    assert time.monotonic() - t0 < 1.8 + 3
    assert "--hours" in out["stop"]
    assert order[:2] == ["plain", "cancelled"]
    assert fx.url_counts("left.com") == {"uploaded": 2}                     # uploaded while the plain pass ran
    log = (tmp_path / "status.log").read_text()
    assert "--hours 0.0005 reached: stopping automated work" in log and "plain download: ended by" in log
    assert fx.url_counts("a.com") == {"pending": 5}


# --- 2. SIGINT hard stop, pipeline level, real run_pass ------------------------------------------------

def test_sigint_in_plain_pass_starts_no_queued_site(fx, tmp_path, monkeypatch, two_workers):
    for i in range(6):
        fx.domain(f"s{i}.com").urls(f"s{i}.com", 1)
    calls = []

    async def run_domain_pass(self, domain, limit):
        calls.append(domain)
        if len(calls) == 2:
            os.kill(os.getpid(), signal.SIGINT)                     # real signal, both workers busy
        await asyncio.sleep(0.5)
        self.conn.execute("UPDATE urls SET status='fetched' WHERE domain=?", (domain,))
        self.conn.commit()
        return 1
    monkeypatch.setattr(a6.FetchWorker, "run_domain_pass", run_domain_pass)
    store = {}
    t0 = time.monotonic()
    out = pr.run(str(fx.path), render=render_fn(), run_pass_fn=None, **kw(tmp_path), **up_kw(store))
    assert time.monotonic() - t0 < 10
    assert out["stop"] == "SIGINT received"
    assert len(calls) == 2                                          # 4 queued sites got no last turn
    fetched = sum(fx.url_counts(f"s{i}.com").get("fetched", 0) for i in range(6))
    assert fetched == 2                                             # turns in flight finished
    assert lock_free(fx.path)
    assert "pipeline run end (SIGINT received)" in (tmp_path / "status.log").read_text()


# --- 3. startup recover ----------------------------------------------------------------------------------

def test_recover_upload_and_register_before_any_download(fx, tmp_path, monkeypatch):
    fx.domain("left.com").urls("left.com", 4, status="fetched")           # staged by an interrupted run
    uploaded(fx, "old.com", 2)                                             # uploaded, not scanned
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 1)
    order = []
    real_fetch = pr.pf.fetch_headless

    async def fetch(*a, **k):
        order.append("download")
        return await real_fetch(*a, **k)
    monkeypatch.setattr(pr.pf, "fetch_headless", fetch)

    class Reg(Runner):
        def __call__(self, cmd, cwd=None):
            order.append("register")
            return super().__call__(cmd, cwd)
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(), plain=False, hours=0.01,
             register=True, register_runner=Reg(), phase4_path=phase4(tmp_path), **up_kw())
    assert order[0] == "register" and "download" in order[1:]
    log = (tmp_path / "status.log").read_text()
    assert "recover: upload 4 fetched row(s)" in log and "recover: register 2 uploaded page(s)" in log
    assert log.index("recover: upload") < log.index("headless download:")  # the upload starts first
    assert fx.url_counts("left.com") == {"uploaded": 4}
    assert out["stop"] in ("nothing waiting", "--hours 0.01 reached")


def test_no_recover_when_nothing_left(fx, tmp_path):
    fx.domain("a.com").urls("a.com", 1)
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(), **up_kw())
    assert "recover:" not in (tmp_path / "status.log").read_text()


# --- 4. slice then upload ----------------------------------------------------------------------------

@pytest.mark.parametrize("hours,cap", [(1, pr.PLAIN_SLICE_S), (0.01, 36)])
def test_each_plain_slice_capped_and_its_rows_uploaded(fx, tmp_path, hours, cap):
    fx.domain("a.com").urls("a.com", 3)
    fake = FakePass(per_site=1)
    go(fx, tmp_path, render_fn(), run_pass_fn=fake, hours=hours, pass_budget_min=60, **up_kw())
    budgets = [c["budget_s"] for c in fake.calls]
    assert len(budgets) >= 2 and all(0 < b <= cap for b in budgets)
    assert fx.url_counts("a.com") == {"uploaded": 3}


def test_plain_slice_is_5_min():
    assert pr.PLAIN_SLICE_S == 300


# --- 5, 6. opt-in Chrome -------------------------------------------------------------------------------

class Batch:
    """Fake Chrome batch (pipeline.po.run_batch shape). Async: it holds the loop for `hold_s`, as the child does."""

    def __init__(self, order=None, fake=None, hold_s=0.05):
        self.calls, self.order, self.fake, self.hold_s = [], order, fake, hold_s
        self.active, self.started = False, None

    async def __call__(self, rows, **k):
        if self.fake is not None:
            assert not self.fake.active, "Chrome batch while the plain pass runs"
        self.started = self.started or time.monotonic()
        self.calls.append((rows, k))
        if self.order is not None:
            self.order.append("chrome")
        self.active = True
        try:
            await asyncio.sleep(self.hold_s)
        finally:
            self.active = False


def po_fx(fx):
    fx.domain("a.com").urls("a.com", 2)
    fx.domain("po1.com", S.NEEDS_PO).urls("po1.com", 3)
    fx.domain("po2.com", S.NEEDS_PO).urls("po2.com", 1)
    fx.domain("cf.com", S.PAUSED).urls("cf.com", 1)


def test_no_chrome_flag_never_opens_chrome(fx, tmp_path):
    po_fx(fx)
    batch = Batch()
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), run_batch_fn=batch)
    assert batch.calls == []
    last = (tmp_path / "status.log").read_text().splitlines()[-1]
    assert "not started here:" in last and "PO's Chrome (./venv/bin/python -m pipeline po" in last


def test_chrome_end_runs_once_after_final_upload_with_needs_po_rows(fx, tmp_path):
    po_fx(fx)
    order, store = [], {}
    batch = Batch(order)
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), run_batch_fn=batch, chrome="end",
             **up_kw(store))
    assert len(batch.calls) == 1 and out["chrome"] == 1
    rows, k = batch.calls[0]
    assert {r["domain"] for r in rows} == {"po1.com", "po2.com"} and all(r["status"] == S.NEEDS_PO for r in rows)
    assert k == {"sites": 20, "pass_limit": 100, "budget_min": None, "wait_s": 300}   # as pipeline po --sites 20
    assert fx.url_counts("a.com") == {"uploaded": 2}                       # the final upload came first
    assert all(end <= batch.started for _, end, _ in store["up"].commits)
    log = (tmp_path / "status.log").read_text()
    assert "chrome: PO present (--chrome --end); 2 of 2 needs_po site(s), 4 pending" in log
    assert "PO's Chrome (" not in log


def test_chrome_end_skipped_after_a_signal(fx, tmp_path):
    po_fx(fx)

    async def plain(db_path, pass_limit, **k):
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.sleep(1)
        return {}
    batch = Batch()
    out = pr.run(str(fx.path), render=render_fn(), run_pass_fn=plain, run_batch_fn=batch, chrome="end",
                 **kw(tmp_path))
    assert out["stop"] == "SIGTERM received" and batch.calls == []
    assert "--chrome --end skipped, SIGTERM received" in (tmp_path / "status.log").read_text()


def test_chrome_interleaved_once_per_cycle(fx, tmp_path):
    po_fx(fx)
    fake = FakePass(per_site=1)
    batch = Batch(None, fake)
    store = {}

    def not_during_chrome():                    # Ship 5c: the upload is paused while the Chrome child runs
        assert not batch.active, "upload commit while the Chrome batch runs"
    out = go(fx, tmp_path, render_fn(), run_pass_fn=fake, run_batch_fn=batch, chrome="interleaved",
             **up_kw(store, on_commit=not_during_chrome))
    assert out["cycles"] >= 2 and len(batch.calls) == out["cycles"] == out["chrome"]
    assert all(0 < k["budget_min"] <= 60 for _, k in batch.calls)          # cut to the hours left
    assert store["up"].commits


@pytest.mark.parametrize("flags", [["--chrome"], ["--end"], ["--interleaved"], ["--chrome", "--end", "--interleaved"],
                                   ["--end", "--interleaved"]])
def test_cli_refuses_wrong_chrome_pair(monkeypatch, capsys, flags):
    monkeypatch.setattr(pr, "run", lambda *a, **k: pytest.fail("run started"))
    assert cli.main(["run", "--hours", "1", *flags]) == 2
    assert "pipeline run: not started; --" in capsys.readouterr().out


def test_cli_refuses_chrome_on_another_db(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(pr, "run", lambda *a, **k: pytest.fail("run started"))
    assert cli.main(["run", "--hours", "1", "--chrome", "--end", "--db", str(tmp_path / "x.db")]) == 2
    assert "state/crawl-new.db only" in capsys.readouterr().out


@pytest.mark.parametrize("flags,want", [([], None), (["--chrome", "--end"], "end"),
                                        (["--chrome", "--interleaved"], "interleaved")])
def test_cli_passes_chrome_timing(monkeypatch, flags, want):
    seen = {}

    def fake_run(db_path, **k):
        seen.update(k)
        return {"stop": "nothing waiting"}
    monkeypatch.setattr(pr, "run", fake_run)
    assert cli.main(["run", "--hours", "1", *flags]) == 0
    assert seen["chrome"] == want


def test_default_chrome_batch_is_pipeline_po_child(fx, tmp_path, monkeypatch):
    """Without a fake: `pipeline po` runs as a child (here a stub executable), the run waits. Ship 5d: the child
    inherits the terminal (no stdin=DEVNULL), so Enter / s / q reach challenge_sites.wait_for_po."""
    po_fx(fx)
    seen = {}

    async def fake_exec(*cmd, cwd=None, stdin=None):
        seen.update(cmd=list(cmd), cwd=cwd, stdin=stdin)

        class P:
            returncode = 0

            async def wait(self):
                return 0
        return P()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), chrome="end")
    assert seen["cmd"][1:] == ["-m", "pipeline", "po", "--db", str(fx.path), "--sites", "20", "--pass-limit", "100",
                               "--wait-s", "300"]
    assert seen["stdin"] is None and seen["cwd"] == str(ROOT)              # Ship 5d: stdin inherited


# --- 7. one writer -------------------------------------------------------------------------------------

def test_upload_commits_never_inside_plain_or_chrome(fx, tmp_path):
    po_fx(fx)
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 2)
    fake = FakePass(per_site=1)
    batch = Batch(fake=fake)
    store = {}

    def check():
        assert not fake.active, "upload commit inside the plain pass"
        assert not batch.active, "upload commit while the Chrome batch runs"
    out = go(fx, tmp_path, render_fn(), run_pass_fn=fake, run_batch_fn=batch, chrome="interleaved",
             **up_kw(store, on_commit=check))
    assert len(fake.calls) >= 2 and store["up"].commits and batch.calls    # each fake call took BEGIN IMMEDIATE
    assert out["stop"] == "nothing waiting"


# --- 9. pinned files ---------------------------------------------------------------------------------

def test_pinned_files_unchanged_since_ship5b_base():
    r = subprocess.run(["git", "diff", "--stat", SHIP5B_BASE, "--", *PINNED], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"git diff unavailable: {r.stderr.strip()}")
    assert r.stdout == ""
