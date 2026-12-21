"""Ship 5e: template apply / learn as children of `pipeline run` (CC-PIPELINE-SHIP5e-PROMPT-08DEC2026.md).

Ship 5g (PO 08-DEC) took templates out of `pipeline run`: the tests that started them from the run were removed;
their stop / grandchild / signal checks run against `pipeline templates` in test_pipeline_ship5g.py.

No model session, no network, no GCS, no production database: remeasure_loop.py and cc_loop_v2.py are replaced at
the spawn by a stub Python child (which starts a grandchild, as the loops start domain_run.py / sessions) or by a
fake that ends at once; their output goes to temp files, never to phase4/cc-headless/loop/.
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
from pipeline import templates as ptpl
from pipeline.tests.test_pipeline_run import render_fn
from pipeline.tests.test_pipeline_ship5 import FakePass, go, kw
from pipeline.tests.test_pipeline_ship5b import po_fx

SHIP5E_BASE = "73dc52c66"   # last commit before the Ship 5e build
GRACE = 0.5

# Stand-in for a template loop: starts a grandchild, writes how it ended to argv[1]; "deaf" ignores SIGINT.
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


@pytest.fixture
def tlogs(tmp_path):
    return {"apply": tmp_path / "remeasure-stdout.txt", "learn": tmp_path / "stdout.txt"}   # v14b #621


def name_of(cmd) -> str:
    return "apply" if str(ptpl.APPLY) in cmd else "learn"


def stub_children(monkeypatch, tmp_path, mode="normal"):
    """Template spawns run the stub child; other spawns are refused. Returns {name: (cmd, kwargs)}."""
    real = asyncio.create_subprocess_exec
    seen = {}

    async def spawn(*cmd, **k):
        assert cmd[0] == ptpl.PY, f"not a template child: {cmd}"
        n = name_of(cmd)
        seen[n] = (list(cmd), k)
        return await real(sys.executable, "-c", CHILD, str(tmp_path / f"{n}.txt"), mode, **k)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    return seen


def quick_children(monkeypatch):
    seen = {}

    async def spawn(*cmd, **k):
        seen[name_of(cmd)] = (list(cmd), k)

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


# --- 1. default: no template child ----------------------------------------------------------------------

def test_default_run_starts_no_template_child(fx, tmp_path, monkeypatch, tlogs):
    fx.domain("a.com").urls("a.com", 2)

    async def refuse(*cmd, **k):
        pytest.fail(f"a child was started: {cmd}")
    monkeypatch.setattr(asyncio, "create_subprocess_exec", refuse)
    out = go(fx, tmp_path, render_fn(), run_pass_fn=FakePass(per_site=1), status_every=0.01)
    assert "templates" not in out
    log = (tmp_path / "status.log").read_text()
    last = log.splitlines()[-1]
    assert "templates (./venv/bin/python -m pipeline templates status | learn --count N | apply --hours H)" in last
    assert not tlogs["apply"].exists() and not tlogs["learn"].exists()


# --- 2, 3. argv -----------------------------------------------------------------------------------------------

def test_learn_argv_without_limit():
    assert ptpl.learn_cmd() == ["/usr/bin/python3", str(ptpl.LEARN), "--templates-only"]


# --- 4, 5. stop at the deadline / on a signal ----------------------------------------------------------------------

# --- CLI -----------------------------------------------------------------------------------------------------------

# --- 6. pinned / surgical -------------------------------------------------------------------------------------------

def test_template_code_and_working_pipeline_code_unchanged_since_ship5e_base():
    paths = ["phase4/cc-templates/", ":(exclude)phase4/cc-templates/templates/",   # saved templates: loop output "phase4/cc-headless/remeasure_loop.py", "phase4/cc-headless/cc_loop.py",
             "phase4/cc-headless/cc_loop_v2.py", "fetch/overnight_capture_v2.py", "fetch/challenge_sites.py",
             "pipeline/db_writer.py", "pipeline/upload.py", "pipeline/plain.py", "crawl/a6_fetch.py"]
    r = subprocess.run(["git", "diff", "--stat", SHIP5E_BASE, "--", *paths], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        pytest.skip(f"git diff unavailable: {r.stderr.strip()}")
    assert r.stdout == ""


