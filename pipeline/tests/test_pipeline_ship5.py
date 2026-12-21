"""Ship 5: plain download, enqueue, upload and register in `pipeline run` (CC-PIPELINE-SHIP5-PROMPT-07DEC2026.md).

No network, no GCS, no page scan, no production database: crawl.a6_fetch.run_pass, fetch.queue_s2_batch.main,
the uploader tick and the register subprocess are fakes; the database is a temp SQLite file.
"""
from __future__ import annotations

import ast
import asyncio
import csv
import os
import random
import signal
import sys
import sqlite3
import subprocess

import pytest

from common import db
from common.config import ROOT
from crawl.politeness import PolitenessScheduler
from pipeline import __main__ as cli
from pipeline import plain as pplain
from pipeline import run as pr
from pipeline import states as S
from pipeline.tests.test_pipeline_run import _build, render_fn
from pipeline.tests.fakes import up_kw
from pipeline.tests.test_pipeline_ship2 import Runner, phase4, uploaded

SHIP5_BASE = "b7ad07377"   # last commit before the Ship 5 build
# crawl/a6_fetch.py left this list with Ship 5b (its hard-stop change is allowed; test_pipeline_ship5b pins the rest)
PROTECTED = ["fetch/overnight_capture_v2.py", "fetch/queue_s2_batch.py",
             "phase4/cc-templates/", ":(exclude)phase4/cc-templates/templates/",   # saved templates: loop output
             "phase4/cc-headless/cc_loop.py", "phase4/cc-headless/remeasure_loop.py"]


class Killed(BaseException):
    """Stands in for a kill: not an Exception, so nothing in the run catches it."""


class FakePass:
    """Stands in for crawl.a6_fetch.run_pass: own connection, plain sites only, `per_site` rows per call.

    Each row is committed on its own (as FetchWorker does). Sites in `block` are paused with
    auto_pause_challenge_rate instead, as a6_fetch does on bot checks. Checks on every call that no other
    connection holds the write lock (BEGIN IMMEDIATE with busy_timeout 0)."""

    def __init__(self, per_site=1000, block=(), kill_at=None, ops=None):
        self.calls, self.per_site, self.block, self.kill_at = [], per_site, set(block), kill_at
        self.ops = ops if ops is not None else {"n": 0}
        self.active = False

    def step(self):
        self.ops["n"] += 1
        if self.kill_at is not None and self.ops["n"] >= self.kill_at:
            raise Killed()

    async def __call__(self, db_path, pass_limit, **kw):
        self.calls.append(dict(kw, pass_limit=pass_limit, db_path=db_path))
        self.active = True
        conn = sqlite3.connect(db_path, isolation_level=None)
        try:
            conn.execute("PRAGMA busy_timeout=0")
            conn.execute("BEGIN IMMEDIATE")          # raises 'database is locked' if the run holds a write
            conn.execute("COMMIT")
            stats = {}
            sites = [r[0] for r in conn.execute(
                "SELECT DISTINCT u.domain FROM urls u JOIN domains d ON d.domain=u.domain "
                f"WHERE u.status='pending' AND {pplain.PLAIN_PASS_SQL} ORDER BY u.domain")]
            for d in sites:
                if d in self.block:
                    conn.execute("UPDATE domains SET status='paused' WHERE domain=?", (d,))
                    conn.execute("INSERT INTO events(ts, domain, kind, detail) VALUES (?,?,?,?)",
                                 (db.utcnow(), d, S.EV_CHALLENGE, "fake"))
                    continue
                rows = [r[0] for r in conn.execute(
                    "SELECT url_hash FROM urls WHERE domain=? AND status='pending' ORDER BY url LIMIT ?",
                    (d, self.per_site))]
                for h in rows:
                    self.step()
                    conn.execute("UPDATE urls SET status='fetched', attempts=attempts+1 WHERE url_hash=?", (h,))
                    stats[d] = stats.get(d, 0) + 1
            return stats
        finally:
            conn.close()
            self.active = False


def go(fx, tmp_path, render, **kw):
    args = dict(hours=1, render=render, concurrency=2, status_every=3600, log_path=tmp_path / "status.log",
                classify_csv=tmp_path / "classify.csv", staging=tmp_path / "staging",
                sched=PolitenessScheduler(default_delay=0.0, max_delay=0.0, min_delay=0.0, speedup_after_ok=50),
                reject_log=tmp_path / "rejects.csv", plain=True, enqueue=False)
    args.update(kw)
    return asyncio.run(pr.run_ship1(str(fx.path), **args))


def boom(*a, **k):
    raise AssertionError("step started though switched off")


# --- 1. order ---------------------------------------------------------------------------------------

def test_plain_pass_runs_before_headless_steps(fx, tmp_path, monkeypatch):
    _build(fx)
    order = []
    fake = FakePass()

    async def plain(*a, **k):
        order.append("plain")
        return await fake(*a, **k)

    real_classify, real_fetch = pr.headless.classify_waiting, pr.pf.fetch_headless

    async def classify(*a, **k):
        order.append("headless test")
        return await real_classify(*a, **k)

    async def fetch(*a, **k):
        order.append("headless download")
        return await real_fetch(*a, **k)
    monkeypatch.setattr(pr.headless, "classify_waiting", classify)
    monkeypatch.setattr(pr.pf, "fetch_headless", fetch)
    out = go(fx, tmp_path, render_fn(bad_hosts=("shut.com",)), run_pass_fn=plain)
    assert order[:3] == ["plain", "headless test", "headless download"]
    assert out["plain"] == 4 and fx.url_counts("plain.com") == {"fetched": 4}
    kw = fake.calls[0]
    assert (kw["gate"], kw["gate_dry_run"], kw["domains"], kw["drop_listing_keeps"]) == (True, False, None, False)
    assert kw["reject_log"] == tmp_path / "rejects.csv" and kw["pass_limit"] == 100
    assert kw["budget_s"] <= 3600 and kw["top_up"] is None                # enqueue off: no mid-pass top-up


def test_pass_budget_cut_to_hours_left(fx, tmp_path):
    fx.domain("p.com").urls("p.com", 2)
    fake = FakePass()
    go(fx, tmp_path, render_fn(), run_pass_fn=fake, hours=0.01, pass_budget_min=60)
    assert 0 < fake.calls[0]["budget_s"] <= 36


# --- 2. a site the plain pass pauses is tested in the same run ---------------------------------------

def test_site_paused_by_plain_pass_is_headless_tested_same_run(fx, tmp_path):
    fx.domain("ok.com").urls("ok.com", 3)
    fx.domain("cf.com", "crawling", "T1").urls("cf.com", 6)
    render = render_fn()
    out = go(fx, tmp_path, render, run_pass_fn=FakePass(block={"cf.com"}))
    assert fx.events(S.EV_CHALLENGE) == ["cf.com"]
    assert fx.events(S.EV_MIGRATE) == ["cf.com"]
    assert fx.status("cf.com") == ("crawling", S.TIER_HEADLESS)          # passed the headless test
    assert fx.url_counts("cf.com") == {"fetched": 6}                      # and downloaded headless
    assert out["pass"] == 1 and out["moved"] == 1 and out["stop"] == "nothing waiting"
    assert "paused by the plain pass" in (tmp_path / "status.log").read_text()


# --- 3. only plain work ------------------------------------------------------------------------------

def test_only_plain_work_ends_nothing_waiting(fx, tmp_path):
    fx.domain("a.com").urls("a.com", 5)
    fx.domain("b.com", "crawling", "T2").urls("b.com", 3)
    fake = FakePass(per_site=2)                                            # several passes needed
    render = render_fn()
    out = go(fx, tmp_path, render, run_pass_fn=fake)
    assert out["stop"] == "nothing waiting"
    assert fx.url_counts("a.com") == {"fetched": 5} and fx.url_counts("b.com") == {"fetched": 3}
    assert out["plain"] == 8 and len(fake.calls) == 3 and render.calls == []


def test_enqueued_rows_are_downloaded_then_stop_on_empty(fx, tmp_path):
    fx.domain("a.com")
    added = []

    def runner(argv):
        added.append(argv)
        if len(added) == 1:                                                # first call adds 3 rows
            fx.urls("a.com", 3, prefix="s2-")
        return 0
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(), enqueue=True, enqueue_runner=runner)
    assert fx.url_counts("a.com") == {"fetched": 3}
    assert out["stop"] == "nothing waiting"
    assert out["enqueues"] == len(added) >= 2                              # one more try before stopping on empty
    assert added[0] == pplain.enqueue_args(fx.path)
    assert added[0][:6] == ["--limit", "8000", "--apply", "--hold-listing-harvest", "--hold-log",
                            str(pplain.HOLD_CSV)]


def test_no_enqueue_when_pending_above_floor(fx, tmp_path, monkeypatch):
    fx.domain("a.com").urls("a.com", 3)
    monkeypatch.setattr(pplain, "PENDING_FLOOR", 2)
    monkeypatch.setattr(pplain, "MIN_DOMAINS_WITH_WORK", 0)
    assert pplain.needs_enqueue(fx.conn, 2, 8000) is False
    assert pplain.needs_enqueue(fx.conn, 4, 8000) is True


def test_enqueue_nonzero_exit_raises():
    with pytest.raises(RuntimeError):
        pplain.enqueue("x.db", runner=lambda argv: 1)


def test_rows_at_max_attempts_do_not_hold_the_run(fx, tmp_path):
    from crawl.a6_fetch import MAX_ATTEMPTS
    fx.domain("a.com").urls("a.com", 2, attempts=MAX_ATTEMPTS)
    fake = FakePass()
    out = go(fx, tmp_path, render_fn(), run_pass_fn=fake)
    assert out["stop"] == "nothing waiting" and fake.calls == []


# --- 4. --no-plain is the Ship 2 run -----------------------------------------------------------------

def test_no_plain_run_is_ship2(fx, tmp_path):
    _build(fx)
    out = go(fx, tmp_path, render_fn(bad_hosts=("shut.com",)), plain=False, enqueue=True,
             run_pass_fn=boom, enqueue_runner=boom)
    assert (out["moved"], out["pass"], out["fail"], out["stop"]) == (2, 1, 1, "nothing waiting")
    assert "plain" not in out and "enqueues" not in out
    assert fx.url_counts("plain.com") == {"pending": 4}
    assert "ship5:" not in (tmp_path / "status.log").read_text()


# --- 5. kill and restart -----------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(6))
def test_kill_at_random_point_then_rerun_continues(fx, tmp_path, seed):
    fx.domain("a.com").urls("a.com", 6)
    fx.domain("b.com").urls("b.com", 4)
    fx.domain("cf.com").urls("cf.com", 5)
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 4)
    ops = {"n": 0}
    kill_at = random.Random(seed).randint(1, 20)
    base = render_fn()

    async def render(url):
        ops["n"] += 1
        if ops["n"] >= kill_at:
            raise Killed()
        return await base(url)
    common = dict(hours=1, concurrency=2, status_every=3600, log_path=tmp_path / "status.log",
                  classify_csv=tmp_path / "classify.csv", staging=tmp_path / "staging",
                  sched=PolitenessScheduler(default_delay=0.0, max_delay=0.0, min_delay=0.0, speedup_after_ok=50),
                  reject_log=tmp_path / "rejects.csv", plain=True, enqueue=False, process_lines=[])
    with pytest.raises(Killed):
        pr.run(str(fx.path), render=render, run_pass_fn=FakePass(per_site=2, block={"cf.com"}, kill_at=kill_at,
                                                                 ops=ops), **common)
    out = pr.run(str(fx.path), render=render_fn(), run_pass_fn=FakePass(per_site=2, block={"cf.com"}),
                 **common)                                                  # same command again; lock released
    assert out["stop"] == "nothing waiting"
    assert fx.url_counts("a.com") == {"fetched": 6} and fx.url_counts("b.com") == {"fetched": 4}
    assert fx.url_counts("h.com") == {"fetched": 4}
    assert fx.status("cf.com") == ("crawling", S.TIER_HEADLESS) and fx.url_counts("cf.com") == {"fetched": 5}
    assert fx.conn.execute("SELECT COUNT(*) FROM urls WHERE status='fetched' AND attempts > 1").fetchone()[0] == 0


# --- 6. plain and headless never hold the database together ------------------------------------------

def test_plain_and_headless_never_overlap(fx, tmp_path):
    _build(fx)
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 3)
    fake = FakePass(per_site=2)
    base = render_fn()

    async def render(url):
        assert not fake.active, "headless page loaded while the plain pass runs"
        return await base(url)
    store = {}

    def no_commit_in_plain():                                # Ship 5c: uploads run alongside; commits never inside
        assert not fake.active
    out = go(fx, tmp_path, render, run_pass_fn=fake, **up_kw(store, on_commit=no_commit_in_plain))
    assert len(fake.calls) >= 2 and store["up"].commits      # each fake call took BEGIN IMMEDIATE with no wait
    assert out["stop"] == "nothing waiting"


# --- 7. no second writer -----------------------------------------------------------------------------

LINES_OLD = ["4242 /Users/x/venv/bin/python -m fetch.overnight_capture_v2 --hours 10 --no-enqueue"]


@pytest.mark.parametrize("line", [
    "4242 /Users/x/venv/bin/python -m fetch.overnight_capture_v2 --hours 10",
    "4243 caffeinate -ims ./venv/bin/python -m fetch.capture_loop --hours 2",
    "4244 /usr/bin/python3 fetch/overnight_capture_v2.py --hours 1",
])
def test_other_writer_stops_run_before_any_write(tmp_path, line):
    path = tmp_path / "crawl-new.db"
    with pytest.raises(SystemExit) as e:
        pr.run(str(path), hours=1, process_lines=["1 /sbin/launchd", line], render=boom, run_pass_fn=boom)
    assert "another capture process" in str(e.value) and line in str(e.value)
    assert not path.exists() and not (tmp_path / "crawl-new.db.pipeline.lock").exists()


@pytest.mark.parametrize("line", [
    "5 grep overnight_capture_v2",
    "6 tail -f reports/phase4/overnight-capture-v2.log",
    "7 vim fetch/overnight_capture_v2.py",
    "8 ./venv/bin/python -m pipeline run --hours 1",
])
def test_other_writer_check_ignores_non_writers(line):
    assert pplain.other_writers([line]) == []


def test_process_list_reads_ps():
    try:
        lines = pplain.other_writers()                          # real `ps`, read only
    except pplain.ProcessListUnreadable:
        pytest.skip("ps not permitted here (sandbox); covered by test_ps_blocked_refuses_with_reason")
    assert isinstance(lines, list)


# --- Amendment 1 item 5: ps blocked ------------------------------------------------------------------

def test_ps_blocked_refuses_with_reason(tmp_path, monkeypatch, capsys):
    def blocked(*a, **k):
        raise PermissionError("Operation not permitted")
    monkeypatch.setattr(pplain.subprocess, "run", blocked)
    path = tmp_path / "crawl-new.db"
    with pytest.raises(pr.RunRefused) as e:
        pr.run(str(path), hours=1, render=boom, run_pass_fn=boom)
    assert "process list cannot be read" in str(e.value) and "PermissionError" in str(e.value)
    assert not path.exists() and not (tmp_path / "crawl-new.db.pipeline.lock").exists()
    assert cli.main(["run", "--hours", "1", "--db", str(path)]) == 3
    assert "process list cannot be read" in capsys.readouterr().out
    assert not path.exists()


# --- 8. protected files unchanged --------------------------------------------------------------------



# --- 9. defaults: upload, register and enqueue on; each --no- flag switches one off -------------------

def test_cli_defaults_all_on():
    a = cli.build_parser().parse_args(["run", "--hours", "1"])
    assert (a.plain, a.enqueue, a.upload, a.register, a.pass_budget_min) == (True, True, True, True, 60)


@pytest.mark.parametrize("flag,key", [("--no-plain", "plain"), ("--no-enqueue", "enqueue"),
                                      ("--no-upload", "upload"), ("--no-register", "register")])
def test_cli_each_no_flag_switches_one_off(monkeypatch, flag, key):
    seen = {}

    def fake_run(db_path, **kw):
        seen.update(kw)
        return {"stop": "nothing waiting"}
    monkeypatch.setattr(pr, "run", fake_run)
    assert cli.main(["run", "--hours", "1", flag]) == 0
    flags = {k: seen[k] for k in ("plain", "enqueue", "upload", "register")}
    assert flags == {k: k != key for k in flags}


def test_cli_old_ship2_flags_still_accepted():
    a = cli.build_parser().parse_args(["run", "--hours", "1", "--upload", "--register"])
    assert a.upload and a.register


def test_default_run_uploads_each_pass_registers_every_third_cycle_and_enqueues(fx, tmp_path, monkeypatch):
    fx.domain("a.com").urls("a.com", 7)
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 7)
    uploaded(fx, "old.com", 1)                                             # something to register
    enq, store = [], {}

    def runner(argv):
        enq.append(argv)
        return 0

    async def fake_fetch(conn, render, **kw):                              # one headless row per cycle
        conn.execute("UPDATE urls SET status='fetched' WHERE url_hash = (SELECT url_hash FROM urls "
                     "WHERE domain='h.com' AND status='pending' LIMIT 1)")
        conn.commit()
        return {"pages": 1, "browser_closed": False}
    monkeypatch.setattr(pr.pf, "fetch_headless", fake_fetch)
    reg = Runner()
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), enqueue=True, enqueue_runner=runner,
             register=True, register_runner=reg, phase4_path=phase4(tmp_path), **up_kw(store))
    assert out["cycles"] == 7 and out["stop"] == "nothing waiting"
    # Ship 5c: the upload runs next to the downloads; everything fetched is uploaded by the end
    assert fx.url_counts("a.com") == {"uploaded": 7} and fx.url_counts("h.com") == {"uploaded": 7}
    assert out["uploaded"] == 14 and fx.events(S.EV_UPLOAD)
    assert len(reg.calls) == 4                                             # Ship 5b recover, cycles 3, 6, the end
    assert out["enqueues"] == len(enq) >= 7 and all(a == pplain.enqueue_args(fx.path) for a in enq)
    log = (tmp_path / "status.log").read_text()
    assert "ship2: upload register ship5: plain enqueue" in log


# --- E. status line ----------------------------------------------------------------------------------

def test_status_line_plain_and_not_taken_piles(fx):
    _build(fx)
    fx.domain("t2.com", "crawling", "T2").urls("t2.com", 2)
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 3)
    fx.domain("bon.com", "seed-run").urls("bon.com", 5)
    fx.domain("pp.com", "browser").urls("pp.com", 1)
    line = pr.status_line(fx.conn)
    assert line.startswith("plain 2 sites / 6 pending · ")
    assert "headless 1 sites / 3 pending" in line
    assert "browser+seed-run 2 sites / 6 pending (not taken by pipeline run)" in line


# --- Amendment 1 item 2: web-interface checks (spec test 10) -----------------------------------------

def lock_free(path) -> bool:
    try:
        with pr.run_lock(path):
            return True
    except SystemExit:
        return False


def kw(tmp_path, **more):
    d = dict(hours=1, concurrency=2, status_every=3600, log_path=tmp_path / "status.log",
             classify_csv=tmp_path / "classify.csv", staging=tmp_path / "staging",
             sched=PolitenessScheduler(default_delay=0.0, max_delay=0.0, min_delay=0.0, speedup_after_ok=50),
             reject_log=tmp_path / "rejects.csv", plain=True, enqueue=False, process_lines=[])
    d.update(more)
    return d


def test_sigterm_during_plain_pass_stops_cleanly_then_rerun_continues(fx, tmp_path):
    fx.domain("a.com").urls("a.com", 6)
    seen = {}

    async def plain(db_path, pass_limit, **k):
        conn = sqlite3.connect(db_path)
        try:
            for i, (h,) in enumerate(conn.execute("SELECT url_hash FROM urls WHERE status='pending' ORDER BY url")
                                     .fetchall()):
                conn.execute("UPDATE urls SET status='fetched' WHERE url_hash=?", (h,))
                conn.commit()                                       # this row's turn is finished
                if i == 1:
                    os.kill(os.getpid(), signal.SIGTERM)            # real signal
                for _ in range(100):
                    await asyncio.sleep(0.01)                       # the cancel lands here
            return {"a.com": 6}
        except asyncio.CancelledError:
            seen["cancelled"] = True
            raise
        finally:
            conn.close()
    out = pr.run(str(fx.path), render=render_fn(), run_pass_fn=plain, **kw(tmp_path))
    assert out["stop"] == "SIGTERM received" and seen["cancelled"]
    assert fx.url_counts("a.com") == {"fetched": 2, "pending": 4}
    log = (tmp_path / "status.log").read_text()
    assert "SIGTERM: stopping after the turns in flight" in log and "pipeline run end (SIGTERM received)" in log
    assert lock_free(fx.path)
    assert signal.getsignal(signal.SIGTERM) == signal.SIG_DFL               # handler removed
    out = pr.run(str(fx.path), render=render_fn(), run_pass_fn=FakePass(), **kw(tmp_path))
    assert out["stop"] == "nothing waiting" and fx.url_counts("a.com") == {"fetched": 6}


def test_sigint_during_headless_download_finishes_turn_in_flight(fx, tmp_path):
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 6)
    base = render_fn()

    async def render(url):
        if not base.calls:
            os.kill(os.getpid(), signal.SIGINT)
        await asyncio.sleep(0.01)                       # a page load gives the event loop a turn, as Chrome does
        return await base(url)
    out = pr.run(str(fx.path), render=render, run_pass_fn=FakePass(), pass_limit=3, **kw(tmp_path))
    assert out["stop"] == "SIGINT received"
    assert fx.url_counts("h.com") == {"fetched": 3, "pending": 3}           # the 3-page turn finished, no new turn
    assert "pipeline run end (SIGINT received)" in (tmp_path / "status.log").read_text()
    assert lock_free(fx.path)
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler


def test_second_signal_stops_at_once_and_releases_lock(fx, tmp_path):
    fx.domain("a.com").urls("a.com", 3)

    async def plain(db_path, pass_limit, **k):
        os.kill(os.getpid(), signal.SIGTERM)
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:                  # like run_pass: its finally keeps going
            os.kill(os.getpid(), signal.SIGTERM)
            await asyncio.sleep(5)
        return {}
    with pytest.raises(asyncio.CancelledError):
        pr.run(str(fx.path), render=render_fn(), run_pass_fn=plain, **kw(tmp_path))
    assert "SIGTERM again: stopping at once" in (tmp_path / "status.log").read_text()
    assert lock_free(fx.path)


@pytest.mark.parametrize("stop,rc", [("SIGINT received", 130), ("SIGTERM received", 143), ("nothing waiting", 0),
                                     ("5 failed cycles in a row", 1)])
def test_cli_exit_code_per_stop(monkeypatch, stop, rc):
    monkeypatch.setattr(pr, "run", lambda db_path, **k: {"stop": stop})
    assert cli.main(["run", "--hours", "1"]) == rc


def test_second_run_refused_with_printed_reason(fx, monkeypatch, capsys):
    monkeypatch.setattr(pplain, "process_lines", lambda: [])
    with pr.run_lock(fx.path):
        assert cli.main(["run", "--hours", "1", "--db", str(fx.path)]) == 3
    out = capsys.readouterr().out
    assert "not started; another run holds" in out and "one download writer at a time" in out


TERMINAL_READS = {"input", "getpass", "stdin"}
CALLED_MODULES = ["crawl/a6_fetch.py", "crawl/a7_upload.py", "crawl/recipe_gate.py", "crawl/fetch.py",
                  "fetch/queue_s2_batch.py", "fetch/upload_new.py", "fetch/overnight_capture_v2.py"]


def test_nothing_reads_the_terminal(fx, tmp_path, monkeypatch):
    files = sorted((ROOT / "pipeline").glob("*.py")) + [ROOT / f for f in CALLED_MODULES]
    for f in files:
        for node in ast.walk(ast.parse(f.read_text())):
            name = getattr(node, "id", None) or getattr(node, "attr", None)
            assert name not in TERMINAL_READS, f"{f}: {name} at line {node.lineno}"

    class NoTerminal:
        def __getattr__(self, name):
            raise AssertionError(f"stdin.{name} used")
    monkeypatch.setattr(sys, "stdin", NoTerminal())
    _build(fx)
    out = pr.run(str(fx.path), render=render_fn(bad_hosts=("shut.com",)), run_pass_fn=FakePass(), **kw(tmp_path))
    assert out["stop"] == "nothing waiting"


# --- Amendment 1 item 3: retry after an error --------------------------------------------------------

def test_failed_cycle_is_retried_and_run_goes_on(fx, tmp_path, monkeypatch):
    fx.domain("a.com").urls("a.com", 2)
    real = pr.headless.classify_waiting
    calls = {"n": 0}

    async def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise RuntimeError("database is locked")
        return await real(*a, **k)
    monkeypatch.setattr(pr.headless, "classify_waiting", flaky)
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(), error_wait_s=0)
    assert out["stop"] == "nothing waiting" and out["errors"] == 2 and out["cycles"] == 3
    log = (tmp_path / "status.log").read_text()
    assert "ERROR cycle 1 fail 1/5: RuntimeError: database is locked" in log and "failed cycles 2" in log
    assert fx.url_counts("a.com") == {"fetched": 2}


def test_five_failed_cycles_in_a_row_stop_the_run(fx, tmp_path, monkeypatch):
    fx.domain("a.com").urls("a.com", 2)

    async def broken(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(pr.headless, "classify_waiting", broken)
    waits = []
    real_sleep = asyncio.sleep

    async def sleep(s):
        waits.append(s)
        await real_sleep(0)
    monkeypatch.setattr(pr.asyncio, "sleep", sleep)
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(), error_wait_s=0.05)
    assert out["stop"] == "5 failed cycles in a row" and out["errors"] == 5 and out["cycles"] == 5
    assert waits                                                           # waited between failed cycles


def test_error_wait_is_60_s_as_old_script():
    assert pr.ERROR_WAIT_S == 60 and pr.FAIL_STOP == 5


# --- Amendment 1 item 4: old logs --------------------------------------------------------------------

def test_yield_row_per_cycle_and_reject_shapes(fx, tmp_path):
    fx.domain("a.com").urls("a.com", 4)
    rej = tmp_path / "rejects.csv"
    with rej.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["url", "reason", "address_shape"])
        w.writeheader()
        w.writerows([{"url": "u1", "reason": "no_recipe", "address_shape": "slug"},
                     {"url": "u2", "reason": "no_recipe", "address_shape": "slug"},
                     {"url": "u3", "reason": "lang", "address_shape": ""}])
    ycsv = tmp_path / "yield.csv"
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=2), yield_csv=ycsv)
    rows = list(csv.DictReader(ycsv.open()))
    assert list(rows[0]) == pplain.YIELD_FIELDS and len(rows) == out["cycles"] == 2
    assert [r["fetched"] for r in rows] == ["2", "2"] and rows[-1]["pending_crawling"] == "0"
    assert rows[0]["gate_reject_rows_file"] == "3"
    log = (tmp_path / "status.log").read_text()
    assert "reject shapes (top): slug=2, (blank)=1" in log and "reject reasons: no_recipe=2, lang=1" in log
    assert log.count("reject shapes (top)") == 3                           # 2 passes + the end


def test_no_plain_writes_no_yield_row(fx, tmp_path):
    _build(fx)
    ycsv = tmp_path / "yield.csv"
    go(fx, tmp_path, render_fn(bad_hosts=("shut.com",)), plain=False, yield_csv=ycsv)
    assert not ycsv.exists()


def test_yield_columns_equal_old_script():
    import inspect
    src = inspect.getsource(pplain.oc.append_yield)
    assert all(f'"{c}"' in src for c in pplain.YIELD_FIELDS)
