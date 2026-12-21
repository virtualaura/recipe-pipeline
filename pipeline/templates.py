"""Ship 5e: template apply and learn as child processes of `pipeline run` (v2 §4.1 steps 11-12, §4.3).

  apply: /usr/bin/python3 phase4/cc-headless/remeasure_loop.py --hours H     (`pipeline run --apply-templates`)
  learn: /usr/bin/python3 phase4/cc-headless/cc_loop_v2.py --templates-only [--limit N]
                                                                             (`pipeline run --learn-templates`)

Both are off by default. The files are run as they are (not imported): domain_run.py stays in its own process.
H is the time left to the run's auto_deadline. cc_loop has no --hours; its pace (loop/pace.json week_target) is its
own, and the run stops it at auto_deadline.

Each child starts in its own process group (start_new_session), so a stop reaches what it started (domain_run.py,
model sessions) and a terminal Ctrl-C reaches only `pipeline run`, which passes it on. Stdin is closed: only the
Chrome child reads the terminal. Output is appended to the loops' own files: apply to loop/remeasure-stdout.txt,
learn to loop/stdout.txt (as the hand command does). v14b (#621, 13 Dec): apply output went to loop/remeasure.log,
where remeasure_loop.log() also appends, so every line was written twice; remeasure.log is now written only by
remeasure_loop.py.

Stop (wall clock, first signal, or the run's end): SIGINT to the group, up to `grace` s, SIGTERM, 10 s, SIGKILL.
"""
from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import time

from common.config import ROOT

PY = "/usr/bin/python3"                    # as remeasure_loop.PY and the cc_loop hand command
HEADLESS = ROOT / "phase4" / "cc-headless"
APPLY = HEADLESS / "remeasure_loop.py"
LEARN = HEADLESS / "cc_loop_v2.py"
LOGS = {"apply": HEADLESS / "loop" / "remeasure-stdout.txt", "learn": HEADLESS / "loop" / "stdout.txt"}   # v14b #621
TERM_WAIT_S = 10.0


def apply_cmd(hours: float) -> list[str]:
    return [PY, str(APPLY), "--hours", f"{hours:.4f}"]


def learn_cmd(limit: int | None = None) -> list[str]:
    return [PY, str(LEARN), "--templates-only"] + (["--limit", str(limit)] if limit else [])


class Children:
    """The run's template children. Event-loop thread only."""

    def __init__(self, *, log, logs=None):
        self.log, self.logs = log, dict(LOGS if logs is None else logs)
        self.procs: dict[str, asyncio.subprocess.Process] = {}
        self.ended: dict[str, int] = {}
        self._stopping: asyncio.Task | None = None

    async def start(self, name: str, cmd: list[str]) -> None:
        path = self.logs[name]
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "ab") as out:      # the child keeps its own copy of the descriptor
            proc = await asyncio.create_subprocess_exec(
                *cmd, cwd=str(ROOT), stdin=asyncio.subprocess.DEVNULL, stdout=out, stderr=out,
                start_new_session=True)
        self.procs[name] = proc
        self.log(f"templates: {name} started (pid {proc.pid}): {' '.join(cmd)}; output {path}")

    def state(self, name: str) -> str:
        p = self.procs.get(name)
        if p is None:
            return "off"
        return "running" if p.returncode is None else f"ended {p.returncode}"

    def running(self) -> list[str]:
        return [n for n, p in self.procs.items() if p.returncode is None]

    async def wait_until(self, until: float) -> None:
        """Let running children work on until `until` (monotonic) or until they end."""
        live = [p.wait() for p in self.procs.values() if p.returncode is None]
        if live:
            await asyncio.wait([asyncio.ensure_future(w) for w in live],
                               timeout=max(0.0, until - time.monotonic()))

    def stop(self, grace: float, why: str) -> asyncio.Task:
        """Start the stop once; later calls return the same task."""
        if self._stopping is None:
            self._stopping = asyncio.ensure_future(self._stop(grace, why))
        return self._stopping

    async def _stop(self, grace: float, why: str) -> None:
        live = {n: p for n, p in self.procs.items() if p.returncode is None}
        if not live:
            return
        self.log(f"templates: stopping {', '.join(live)} ({why}); SIGINT, up to {grace:g} s, then SIGTERM")
        for p in live.values():
            _signal_group(p, signal.SIGINT)
        await _wait_all(live.values(), grace)
        for sig, wait in ((signal.SIGTERM, TERM_WAIT_S), (signal.SIGKILL, TERM_WAIT_S)):
            left = [p for p in live.values() if p.returncode is None]
            if not left:
                break
            for p in left:
                _signal_group(p, sig)
            await _wait_all(left, wait)
        for n, p in live.items():
            self.log(f"templates: {n} stopped, exit {p.returncode}")

    def kill_now(self) -> None:
        """Second signal / run aborted: SIGTERM to every group still running, no wait."""
        for p in self.procs.values():
            if p.returncode is None:
                _signal_group(p, signal.SIGTERM)


def _signal_group(proc, sig) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(proc.pid, sig)


async def _wait_all(procs, timeout: float) -> None:
    procs = list(procs)
    if procs:
        await asyncio.wait([asyncio.ensure_future(p.wait()) for p in procs], timeout=timeout)
