"""Ship 5g: `python -m pipeline templates …`, the template lane, separate from capture (`pipeline run`). PO 08-DEC.

  templates status                    need learn / due apply / week % and cap (read-only; nothing starts)
  templates learn --count N [--hours H]
                                      template up to N new sites this session: pace.json synced from
                                      pipeline/settings.json, refused (exit 2) when the week % is at or above
                                      week_target, then `/usr/bin/python3 phase4/cc-headless/cc_loop_v2.py
                                      --templates-only --limit N`. Ends after N sessions, at cc_loop's own week cap,
                                      at --hours, or on a signal. v14b (#622): when cc_loop logs that its sessions
                                      ended (`stopped: …` or `no candidate domains left`), learn stops the child and
                                      returns; it does not wait on queued domain_run steps. Applying saved templates
                                      stays `templates apply`.
  templates apply --hours H           `/usr/bin/python3 phase4/cc-headless/remeasure_loop.py --hours H`; no week cap
                                      (no model). Stopped at H.

Stop (--hours or the first SIGINT/SIGTERM): SIGINT to the child's process group, crawl.a6_fetch.HARD_STOP_GRACE_S
(60 s), SIGTERM, SIGKILL (pipeline.templates.Children, Ship 5e). A second signal: SIGTERM at once.
The counts come from pipeline/templates_probe.py under /usr/bin/python3 (the loops' own functions).
Log: stdout and reports/phase4/pipeline-templates.log.
"""
from __future__ import annotations

import asyncio
import json
import re
import signal
import subprocess
import time

from common.config import ROOT
from crawl import a6_fetch
from pipeline import settings as psettings
from pipeline import templates as ptpl

PROBE = ROOT / "pipeline" / "templates_probe.py"
LOG = ROOT / "reports" / "phase4" / "pipeline-templates.log"
STATE = ptpl.HEADLESS / "loop" / "state.json"           # cc_loop's per-domain results (read only, before/after)
# v14b (#622): cc_loop.main() logs one of these after its session threads end, then only waits (q.join()) on the
# queued domain_run.py steps. Its log() line is "%Y-%m-%d %H:%M:%S msg", printed to the child's stdout file.
LEARN_END = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d (stopped: .*|no candidate domains left)$", re.M)
END_POLL_S = 2.0                                        # how often learn reads the child's stdout file for LEARN_END


class Log:
    def __init__(self, path):
        self.path = path

    def __call__(self, msg: str) -> None:
        line = f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} {msg}"
        print(line, flush=True)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a") as f:
                f.write(line + "\n")


def counts(root=None, runner=None) -> dict:
    cmd = [ptpl.PY, str(PROBE)] + (["--root", str(root)] if root else [])
    r = (runner or subprocess.run)(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=900)
    if r.returncode:
        raise RuntimeError(f"templates probe failed (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-400:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def status_text(c: dict, st: dict, week) -> str:
    return (f"templates status: need learn {c['need_learn']:,} (before re-screen; +{c['rescreen_due']:,} to "
            f"re-screen) · due apply {c['due_apply']:,} · {psettings.describe_learn(st, week)}")


def cmd_status(root=None, runner=None) -> int:
    c = counts(root, runner)
    st = psettings.load()
    print(status_text(c, st, psettings.read_week_pct()), flush=True)
    if c.get("first_learn"):
        print("  next to learn: " + ", ".join(c["first_learn"]), flush=True)
    if c.get("first_apply"):
        print("  next to apply: " + ", ".join(c["first_apply"]), flush=True)
    print("  learn: ./venv/bin/python -m pipeline templates learn --count N   "
          "apply: ./venv/bin/python -m pipeline templates apply --hours H", flush=True)
    return 0


def _end_line(path, offset: int, pattern) -> str | None:
    """v14b (#622): the first `pattern` line written to `path` after byte `offset`, or None."""
    try:
        with open(path, "rb") as f:
            f.seek(offset)
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    m = pattern.search(text)
    return m.group(0) if m else None


def _results(path) -> dict:
    try:
        st = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return {d: v.get("status") for d, v in st.items() if isinstance(v, dict)}


async def run_child(name: str, cmd: list[str], *, hours: float | None, log, logs=None, end_pattern=None) -> int | None:
    """Start one template child; stop it at `hours`, on a signal, or (v14b #622) when `end_pattern` appears in its
    output file after the start. Returns its exit code."""
    loop = asyncio.get_running_loop()
    ch = ptpl.Children(log=log, logs=logs)
    main_task = asyncio.current_task()
    seen = {}

    def on_signal(sig_name):
        if seen.get("signal"):
            log(f"{sig_name} again: SIGTERM to the {name} child now")
            ch.kill_now()
            main_task.cancel()
            return
        seen["signal"] = sig_name
        ch.stop(a6_fetch.HARD_STOP_GRACE_S, f"{sig_name} received")

    sigs = []
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, on_signal, sig.name)
            sigs.append(sig)
        except (ValueError, RuntimeError, NotImplementedError):
            pass
    try:
        out = ch.logs[name]
        offset = out.stat().st_size if out.exists() else 0                  # v14b: read only what this child writes
        await ch.start(name, cmd)
        until = time.monotonic() + hours * 3600 if hours else float("inf")
        while True:
            await ch.wait_until(min(until, time.monotonic() + END_POLL_S) if end_pattern else until)
            if not ch.running() or time.monotonic() >= until or ch._stopping is not None or end_pattern is None:
                break
            line = _end_line(out, offset, end_pattern)
            if line:                                                         # v14b (#622): sessions ended
                seen["ended"] = line
                log(f"templates {name}: sessions ended (child logged: {line}); queued domain_run steps are not "
                    "waited on; apply saved templates with `templates apply`")
                ch.stop(a6_fetch.HARD_STOP_GRACE_S, "sessions ended")
                break
        if ch.running() and ch._stopping is None:
            ch.stop(a6_fetch.HARD_STOP_GRACE_S, f"--hours {hours:g} reached")
        if ch._stopping is not None:
            await ch._stopping
        rc = ch.procs[name].returncode
        if rc is None:
            await ch.procs[name].wait()
            rc = ch.procs[name].returncode
        log(f"templates {name}: child exit code {rc}"
            + (f" (stopped: {seen['signal']} received)" if seen.get("signal") else
               " (stopped: sessions ended)" if seen.get("ended") else ""))
        return rc
    finally:
        for sig in sigs:
            loop.remove_signal_handler(sig)
        ch.kill_now()


def learn(count: int, *, hours=None, log=None, logs=None, usage_reader=None, state_path=None) -> int:
    log = log or Log(LOG)
    if count < 1:
        log("templates learn: not started; --count must be 1 or more")
        return 2
    st = psettings.load()
    changed = psettings.sync_pace(st)
    week = (usage_reader or psettings.read_week_pct)()
    log(f"templates learn: up to {count} site(s)" + (f", --hours {hours:g}" if hours else "") + "; "
        f"{psettings.describe_learn(st, week)}; pace_margin {st['pace_margin']}%; "
        f"{psettings.PACE.name} {'written' if changed else 'already matches'} from pipeline settings")
    if week is not None and week >= st["week_target"]:
        log(f"templates learn: not started, week {week}% ≥ cap {st['week_target']}% "
            "(./venv/bin/python -m pipeline settings --week-target N)")
        return 2
    path = state_path or STATE
    before = _results(path)
    rc = asyncio.run(run_child("learn", ptpl.learn_cmd(count), hours=hours, log=log, logs=logs,
                               end_pattern=LEARN_END))                  # v14b (#622)
    after = _results(path)
    new = {d: s for d, s in after.items() if before.get(d) != s}
    by = {}
    for s in new.values():
        by[s] = by.get(s, 0) + 1
    log("templates learn end: " + (", ".join(f"{s} {n}" for s, n in sorted(by.items())) if by else
                                   "no site result recorded")
        + f" (loop/state.json); child exit code {rc}")
    return 0


def apply(hours: float, *, log=None, logs=None) -> int:
    log = log or Log(LOG)
    if not hours or hours <= 0:
        log("templates apply: not started; --hours must be above 0")
        return 2
    log(f"templates apply: --hours {hours:g} (no week cap; Python only)")
    rc = asyncio.run(run_child("apply", ptpl.apply_cmd(hours), hours=hours, log=log, logs=logs))
    log(f"templates apply end: child exit code {rc}; per-site lines in {ptpl.HEADLESS / 'loop' / 'remeasure.log'}; "
        f"child output in {ptpl.LOGS['apply']}")                              # v14b (#621)
    return 0
