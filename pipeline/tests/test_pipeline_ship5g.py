"""Ship 5g: capture and templates decoupled; `pipeline templates status|learn|apply` (CC-PIPELINE-SHIP5g-PROMPT-08DEC2026.md).

No model session, no `claude -p /usage`, no network, no production database. The counts run the real probe under
/usr/bin/python3 on a temp tree (--root). The learn / apply children are a stub Python process that starts a
grandchild (as the loops start domain_run.py / sessions) or a fake that ends at once. Settings, pace.json, the
loops' output and the templates log are temp files (conftest pipeline_settings_sandbox).
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time

import pytest

from common.config import ROOT
from crawl import a6_fetch as a6
from pipeline import __main__ as cli
from pipeline import run as pr
from pipeline import settings as psettings
from pipeline import templates as ptpl
from pipeline import templates_cmd as ptc
from pipeline.tests.test_pipeline_run import render_fn
from pipeline.tests.test_pipeline_ship5 import FakePass, go
from pipeline.tests.test_pipeline_ship5b import po_fx

SHIP5G_BASE = "9687562c7"   # last commit before the Ship 5g build
GRACE = 0.5
HAS_SYS_PY = os.path.exists(ptpl.PY)

CHILD = """
import pathlib, signal, subprocess, sys, time
out, mode = pathlib.Path(sys.argv[1]), sys.argv[2]
gc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
pathlib.Path(sys.argv[1] + ".gc").write_text(str(gc.pid))
def on_int(*a):
    if mode == "deaf":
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


def name_of(cmd) -> str:
    return "apply" if str(ptpl.APPLY) in cmd else "learn"


def stub_children(monkeypatch, tmp_path, mode="normal"):
    real = asyncio.create_subprocess_exec
    seen = {}

    async def spawn(*cmd, **k):
        assert cmd[0] == ptpl.PY, f"not a template child: {cmd}"
        n = name_of(cmd)
        seen[n] = (list(cmd), k)
        return await real(sys.executable, "-c", CHILD, str(tmp_path / f"{n}.txt"), mode, **k)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    return seen


def quick_children(monkeypatch, sb=None, on_start=None):
    seen = {}

    async def spawn(*cmd, **k):
        n = name_of(cmd)
        seen[n] = (list(cmd), k)
        if sb is not None and n == "learn":
            seen["pace_at_start"] = json.loads((sb / "pace.json").read_text())
        if on_start:
            on_start()

        class P:
            pid, returncode = 999999, 0

            async def wait(self):
                return 0
        return P()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    return seen


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(out) and not out.startswith("Z")


def gone(pid: int, within: float = 3.0) -> bool:
    end = time.monotonic() + within
    while time.monotonic() < end:
        if not alive(pid):
            return True
        time.sleep(0.05)
    return False


def log_text(sb) -> str:
    return (sb / "pipeline-templates.log").read_text()


# --- A. capture lane: pipeline run starts no template child ---------------------------------------------------

@pytest.mark.parametrize("flags", [["--apply-templates"], ["--learn-templates"], ["--learn-limit", "2"],
                                   ["--week-target", "40"], ["--pace-margin", "1"], ["--save-settings"],
                                   ["--chrome", "--start", "--apply-templates"]])
def test_run_template_flags_refused_with_pointer(monkeypatch, capsys, flags):
    monkeypatch.setattr(pr, "run", lambda *a, **k: pytest.fail("run started"))
    assert cli.main(["run", "--hours", "1", *flags]) == 2
    out = capsys.readouterr().out
    assert "pipeline run: templates are separate; use: python -m pipeline templates" in out
    flag = next(f for f in reversed(flags) if f.startswith("--") and f not in ("--chrome", "--start"))
    assert f"not started ({flag})" in out or f"{flag})" in out


def test_run_ship1_has_no_template_arguments():
    import inspect
    params = inspect.signature(pr.run_ship1).parameters
    assert not {"apply_templates", "learn_templates", "learn_limit", "week_target"} & set(params)


def test_capture_run_with_chrome_start_spawns_only_chrome(fx, tmp_path, monkeypatch):
    po_fx(fx)
    spawned = []

    async def spawn(*cmd, **k):
        spawned.append(list(cmd))

        class P:
            pid, returncode = 999999, 0

            async def wait(self):
                return 0
        return P()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), chrome="start", hours=0.01)
    assert len(spawned) == 1 and spawned[0][1:4] == ["-m", "pipeline", "po"]
    last = (tmp_path / "status.log").read_text().splitlines()[-1]
    assert "templates (./venv/bin/python -m pipeline templates status | learn --count N | apply --hours H)" in last


# --- B. templates status ---------------------------------------------------------------------------------------

def build_tree(root):
    """A temp repo-shaped tree with the files cc_loop.candidates, cc_loop_v2 and remeasure_loop.due read."""
    (root / "state").mkdir(parents=True)
    p4 = sqlite3.connect(root / "state/phase4.db")
    p4.execute("CREATE TABLE page (domain TEXT, url TEXT, store TEXT, missing INTEGER DEFAULT 0)")
    pages = {"big1.com": 60, "big2.com": 55, "small.com": 10, "www.big3.com": 50, "skip.com": 70, "inst.com": 80,
             "tastelist.com": 90, "seed.com": 3, "low.com": 12, "tmpl2.com": 5}
    for d, n in pages.items():
        p4.executemany("INSERT INTO page VALUES (?,?,?,0)", [(d, f"https://{d}/r{i}", "new") for i in range(n)])
    p4.commit()
    p4.close()
    cc = sqlite3.connect(root / "state/cc-templates.db")
    cc.execute("CREATE TABLE template_version (domain TEXT)")
    cc.execute("CREATE TABLE domain (domain TEXT, last_run TEXT, pages INTEGER)")
    cc.execute("CREATE TABLE page (url TEXT, run_id TEXT)")
    cc.executemany("INSERT INTO template_version VALUES (?)", [("big2.com",), ("tmpl2.com",)])
    cc.execute("INSERT INTO domain VALUES ('big2.com', 'r1', 53)")
    cc.executemany("INSERT INTO page VALUES (?, 'r1')", [(f"https://big2.com/r{i}",) for i in range(53)])
    cc.commit()
    cc.close()
    (root / "reports/phase4/cc-templates").mkdir(parents=True)
    (root / "reports/phase4/cc-templates/OVERNIGHT-STATUS.md").write_text("# status\n- skip.com (thin pages)\n")
    (root / "input").mkdir()
    (root / "input/seed-domains-po-17SEP2026.txt").write_text("# PO seeds\nhttps://www.seed.com/\n")
    (root / "loop").mkdir()
    (root / "loop/state.json").write_text(json.dumps({
        "inst.com": {"status": "saved"},
        "low.com": {"status": "skipped_screen", "reason": "12 English pages (< 50)", "pages": 12}}))
    (root / "loop/remeasure-state.json").write_text("{}")


@pytest.mark.skipif(not HAS_SYS_PY, reason="/usr/bin/python3 not present")
def test_probe_counts_with_the_loops_own_functions_and_writes_nothing(tmp_path):
    root = tmp_path / "repo"
    build_tree(root)
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    c = ptc.counts(root)
    # need learn: big1 (60), big3 (www merged, 50), seed.com (seed list, any size); not big2 (templated),
    # small (< 50), skip (OVERNIGHT-STATUS), inst/low (state.json), tastelist (out of scope), tmpl2 (templated)
    assert c["need_learn"] == 3 and set(c["first_learn"]) == {"big1.com", "big3.com", "seed.com"}
    assert c["first_learn"][0] == "seed.com"                                   # PO seed list first
    assert c["rescreen_due"] == 1                                               # low.com page-count skip
    # due apply: big2 (2 store=new pages its last run did not cover), tmpl2 (templated, never run)
    assert c["due_apply"] == 2 and set(c["first_apply"]) == {"big2.com", "tmpl2.com"}
    after = {p: p.stat().st_mtime_ns for p in root.rglob("*") if p.is_file()}
    assert after == before


def test_status_prints_counts_and_cap(monkeypatch, capsys):
    def runner(cmd, **k):
        assert cmd[:2] == [ptpl.PY, str(ptc.PROBE)]

        class R:
            returncode = 0
            stdout = json.dumps({"need_learn": 174, "rescreen_due": 39, "due_apply": 1556,
                                 "first_learn": ["a.com"], "first_apply": ["b.com"]})
        return R()
    monkeypatch.setattr(subprocess, "run", runner)
    monkeypatch.setattr(psettings, "read_week_pct", lambda *a, **k: 42)
    assert cli.main(["templates", "status"]) == 0
    out = capsys.readouterr().out
    assert ("templates status: need learn 174 (before re-screen; +39 to re-screen) · due apply 1,556 · "
            "learn week 42% / cap 60%") in out
    assert "next to learn: a.com" in out and "templates learn --count N" in out


def test_status_probe_failure_is_reported(monkeypatch, capsys):
    class R:
        returncode, stdout, stderr = 1, "", "ImportError: no module domain_run"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: R())
    assert cli.main(["templates", "status"]) == 1
    assert "templates probe failed (exit 1): ImportError" in capsys.readouterr().out


# --- C. templates learn --count N ------------------------------------------------------------------------------------

def test_learn_count_spawns_limit_and_syncs_pace_first(monkeypatch, pipeline_settings_sandbox):
    sb = pipeline_settings_sandbox
    psettings.save({"week_target": 45, "pace_margin": 2})
    (sb / "pace.json").write_text(json.dumps({"week_target": 99, "pace_margin": 3}))     # stale hand edit
    seen = quick_children(monkeypatch, sb)
    assert cli.main(["templates", "learn", "--count", "3"]) == 0
    cmd, k = seen["learn"]
    assert cmd == [ptpl.PY, str(ptpl.LEARN), "--templates-only", "--limit", "3"]
    assert k["stdin"] == asyncio.subprocess.DEVNULL and k["start_new_session"] is True
    assert seen["pace_at_start"] == {"week_target": 45, "pace_margin": 2}
    log = log_text(sb)
    assert "templates learn: up to 3 site(s)" in log and "pace.json written from pipeline settings" in log
    assert "templates learn end: no site result recorded (loop/state.json); child exit code 0" in log


@pytest.mark.parametrize("week,started", [(59, True), (60, False), (75, False), (None, True)])
def test_learn_refused_at_or_over_cap(monkeypatch, pipeline_settings_sandbox, week, started):
    seen = quick_children(monkeypatch)
    monkeypatch.setattr(psettings, "read_week_pct", lambda *a, **k: week)
    rc = cli.main(["templates", "learn", "--count", "2"])
    assert ("learn" in seen) is started and rc == (0 if started else 2)
    if not started:
        assert f"templates learn: not started, week {week}% ≥ cap 60%" in log_text(pipeline_settings_sandbox)


def test_learn_count_must_be_positive(monkeypatch, pipeline_settings_sandbox):
    seen = quick_children(monkeypatch)
    assert cli.main(["templates", "learn", "--count", "0"]) == 2 and seen == {}


def test_learn_count_required(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["templates", "learn"])
    assert e.value.code == 2


def test_learn_end_reports_site_results_from_state_json(monkeypatch, pipeline_settings_sandbox):
    sb = pipeline_settings_sandbox
    (sb / "state.json").write_text(json.dumps({"old.com": {"status": "saved"}}))

    def child_writes():
        (sb / "state.json").write_text(json.dumps({"old.com": {"status": "saved"}, "a.com": {"status": "saved"},
                                                   "b.com": {"status": "skipped_screen"}}))
    quick_children(monkeypatch, on_start=child_writes)
    assert cli.main(["templates", "learn", "--count", "2"]) == 0
    assert "templates learn end: saved 1, skipped_screen 1 (loop/state.json)" in log_text(sb)


def test_learn_hours_stops_the_child(monkeypatch, tmp_path, short_grace, pipeline_settings_sandbox):
    stub_children(monkeypatch, tmp_path)
    t0 = time.monotonic()
    assert ptc.learn(2, hours=0.0005) == 0                                       # 1.8 s
    took = time.monotonic() - t0
    assert (tmp_path / "learn.txt").read_text() == "SIGINT"
    assert gone(int((tmp_path / "learn.txt.gc").read_text()))
    assert 1.8 - 0.3 <= took < 1.8 + GRACE + 2.0
    assert "templates: stopping learn (--hours 0.0005 reached)" in log_text(pipeline_settings_sandbox)


# --- D. templates apply --hours H --------------------------------------------------------------------------------------

def test_apply_hours_spawns_remeasure_without_week_check(monkeypatch, pipeline_settings_sandbox):
    seen = quick_children(monkeypatch)
    monkeypatch.setattr(psettings, "read_week_pct", lambda *a, **k: pytest.fail("apply read the week %"))
    assert cli.main(["templates", "apply", "--hours", "0.01"]) == 0
    cmd, k = seen["apply"]
    assert cmd == [ptpl.PY, str(ptpl.APPLY), "--hours", "0.0100"] and k["start_new_session"] is True
    assert not (pipeline_settings_sandbox / "pace.json").exists()              # apply does not touch the cap


def test_apply_hours_required(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["templates", "apply"])
    assert e.value.code == 2


def test_apply_deadline_stops_child_and_grandchild(monkeypatch, tmp_path, short_grace, pipeline_settings_sandbox):
    stub_children(monkeypatch, tmp_path)
    t0 = time.monotonic()
    assert cli.main(["templates", "apply", "--hours", "0.0005"]) == 0
    took = time.monotonic() - t0
    assert (tmp_path / "apply.txt").read_text() == "SIGINT"
    assert gone(int((tmp_path / "apply.txt.gc").read_text()))
    assert 1.8 - 0.3 <= took < 1.8 + GRACE + 2.0
    log = log_text(pipeline_settings_sandbox)
    assert "templates apply: child exit code 130" in log and "templates apply end" in log


def test_apply_child_deaf_to_sigint_terminated_after_grace(monkeypatch, tmp_path, short_grace,
                                                           pipeline_settings_sandbox):
    stub_children(monkeypatch, tmp_path, mode="deaf")
    t0 = time.monotonic()
    ptc.apply(0.0005)
    took = time.monotonic() - t0
    assert (tmp_path / "apply.txt").read_text() == "SIGINT ignored"
    assert gone(int((tmp_path / "apply.txt.gc").read_text()))
    assert 1.8 + GRACE - 0.3 <= took < 1.8 + GRACE + 3.0


def test_first_sigterm_stops_apply_within_grace(monkeypatch, tmp_path, short_grace, pipeline_settings_sandbox):
    stub_children(monkeypatch, tmp_path)
    timer = threading.Timer(1.0, os.kill, (os.getpid(), signal.SIGTERM))
    t0 = time.monotonic()
    timer.start()
    try:
        ptc.apply(1.0)                                                          # an hour: only the signal ends it
    finally:
        timer.cancel()
    took = time.monotonic() - t0
    assert (tmp_path / "apply.txt").read_text() == "SIGINT"
    assert gone(int((tmp_path / "apply.txt.gc").read_text()))
    assert took < 1.0 + GRACE + 2.0
    assert "templates: stopping apply (SIGTERM received)" in log_text(pipeline_settings_sandbox)


def test_second_signal_kills_at_once(monkeypatch, tmp_path, pipeline_settings_sandbox):
    monkeypatch.setattr(a6, "HARD_STOP_GRACE_S", 30.0)
    stub_children(monkeypatch, tmp_path, mode="deaf")
    timers = [threading.Timer(t, os.kill, (os.getpid(), signal.SIGTERM)) for t in (1.0, 1.5)]
    t0 = time.monotonic()
    for t in timers:
        t.start()
    try:
        with pytest.raises((asyncio.CancelledError, KeyboardInterrupt)):
            ptc.apply(1.0)
    finally:
        for t in timers:
            t.cancel()
    assert time.monotonic() - t0 < 5.0
    assert gone(int((tmp_path / "apply.txt.gc").read_text()))


# --- G. surgical ------------------------------------------------------------------------------------------------------

def test_template_code_and_working_pipeline_code_unchanged_since_ship5g_base():
    paths = ["phase4/cc-templates/", ":(exclude)phase4/cc-templates/templates/",   # saved templates: loop output "phase4/cc-headless/remeasure_loop.py", "phase4/cc-headless/cc_loop.py",
             "phase4/cc-headless/cc_loop_v2.py", "phase4/cc-headless/loop/pace.json", "fetch/overnight_capture_v2.py",
             "fetch/challenge_sites.py", "pipeline/db_writer.py", "pipeline/upload.py", "pipeline/plain.py",
             "pipeline/settings.py", "crawl/a6_fetch.py"]   # v14b: pipeline/templates.py checked on its own below
    r = subprocess.run(["git", "diff", "--stat", SHIP5G_BASE, "--", *paths], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"git diff unavailable: {r.stderr.strip()}")
    assert r.stdout == ""


def test_templates_py_is_5g_plus_the_v14b_apply_output_path():
    """v14b (#621): pipeline/templates.py differs from the Ship 5g base only in LOGS['apply'] and its docstring."""
    r = subprocess.run(["git", "diff", "-U0", SHIP5G_BASE, "--", "pipeline/templates.py"], cwd=ROOT,
                       capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"git diff unavailable: {r.stderr.strip()}")
    code = [l for l in r.stdout.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    assert [l for l in code if l.lstrip("+-").startswith("LOGS")] and len(code) <= 10, code


def test_run_py_is_pre_5e_plus_the_pointer():
    r = subprocess.run(["git", "diff", "--numstat", "73dc52c66", "--", "pipeline/run.py"], cwd=ROOT,
                       capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"git diff unavailable: {r.stderr.strip()}")
    added, removed = (int(x) for x in r.stdout.split()[:2])
    assert added <= 8 and removed <= 2


# --- v14b (CC-CLEAN-v14b-BUILD-SPEC-13DEC2026.md section 5) -------------------------------------------------------------

def test_v14b_621_apply_child_output_is_remeasure_stdout():
    """#621: apply stdout and stderr go to loop/remeasure-stdout.txt; remeasure.log stays remeasure_loop's own."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("templates_fresh", ROOT / "pipeline" / "templates.py")
    fresh = importlib.util.module_from_spec(spec); spec.loader.exec_module(fresh)    # the conftest sandbox patches ptpl
    assert fresh.LOGS["apply"] == fresh.HEADLESS / "loop" / "remeasure-stdout.txt"
    assert fresh.LOGS["learn"] == fresh.HEADLESS / "loop" / "stdout.txt"


def test_v14b_621_apply_spawn_writes_to_the_apply_output_file(monkeypatch, pipeline_settings_sandbox):
    seen = quick_children(monkeypatch)
    assert ptc.apply(0.0001) == 0
    out = seen["apply"][1]["stdout"]
    assert out.name == str(pipeline_settings_sandbox / "remeasure-stdout.txt") and seen["apply"][1]["stderr"] is out
    assert "child output in " + str(pipeline_settings_sandbox / "remeasure-stdout.txt") in log_text(pipeline_settings_sandbox)


SESSIONS_END_CHILD = """
import signal, subprocess, sys, time
delay, gcfile = float(sys.argv[1]), sys.argv[2]
gc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])   # a queued domain_run.py step
open(gcfile, "w").write(str(gc.pid))
signal.signal(signal.SIGINT, lambda *a: sys.exit(130))
time.sleep(delay)
print("2026-12-13 10:00:00 limit 2 sessions started", flush=True)
print("2026-12-13 10:00:01 stopped: session_limit (started 2 sessions)", flush=True)
time.sleep(120)                                                                   # cc_loop q.join() on domain_run
"""


@pytest.mark.parametrize("line_before", [False, True])
def test_v14b_622_learn_ends_after_sessions_without_waiting_on_domain_run(monkeypatch, tmp_path, short_grace,
                                                                           pipeline_settings_sandbox, line_before):
    """#622: learn returns once cc_loop logs that its N sessions ended; the queued domain_run step is not waited on.
    An end line already in the file before this learn started does not end it."""
    sb = pipeline_settings_sandbox
    if line_before:
        (sb / "stdout.txt").write_text("2026-12-12 09:00:00 stopped: session_limit (started 4 sessions)\n")
    monkeypatch.setattr(ptc, "END_POLL_S", 0.2)
    real = asyncio.create_subprocess_exec
    gcfile = tmp_path / "gc.pid"
    delay = 1.5

    async def spawn(*cmd, **k):
        assert name_of(cmd) == "learn" and "--limit" in cmd and cmd[cmd.index("--limit") + 1] == "2"
        return await real(sys.executable, "-c", SESSIONS_END_CHILD, str(delay), str(gcfile), **k)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    t0 = time.monotonic()
    assert ptc.learn(2) == 0                                                      # no --hours
    took = time.monotonic() - t0
    assert delay <= took < delay + 0.2 + GRACE + 5.0
    assert gone(int(gcfile.read_text()))
    log = log_text(sb)
    assert "templates learn: sessions ended (child logged: 2026-12-13 10:00:01 stopped: session_limit" in log
    assert "templates: stopping learn (sessions ended)" in log
    assert "child exit code 130 (stopped: sessions ended)" in log


def test_v14b_622_no_candidates_line_also_ends_learn():
    assert ptc.LEARN_END.search("x\n2026-12-13 10:00:00 no candidate domains left\n")
    assert not ptc.LEARN_END.search("2026-12-13 10:00:00 a.com: stopped: early\n")
    assert not ptc.LEARN_END.search("2026-12-13 10:00:00 loop end\n")
