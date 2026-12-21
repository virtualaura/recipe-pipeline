"""Shared runtime helpers for long-running loop scripts (§ H.6).

Graceful shutdown: route SIGTERM (`kill`) onto the same KeyboardInterrupt path as
Ctrl-C, so a loop's `except KeyboardInterrupt:` handler runs on either signal and
the script exits with a final summary instead of a traceback. Every long-running
entry point (orchestrate, upload loop, monitor loop, supervisors) installs this
and prints a clean wrap-up on stop — resumability is the point of the summary.
"""

from __future__ import annotations

import fcntl
import os
import signal
import sys


def _raise_keyboard_interrupt(signum, frame):
    raise KeyboardInterrupt()


def install_sigterm_as_keyboardinterrupt() -> None:
    """Make `kill <pid>` (SIGTERM) raise KeyboardInterrupt in the main thread, so
    it takes the same clean-shutdown path as Ctrl-C (SIGINT)."""
    signal.signal(signal.SIGTERM, _raise_keyboard_interrupt)


def run_periodic(fn, interval_s: float, stop_event) -> int:
    """Call `fn()` immediately and then every `interval_s` until `stop_event` is
    set. Used for the background upload + monitor loops that run alongside the
    crawl (§ H.6 continuous A7/A8). Returns the number of calls made. Each `fn`
    is expected to open and close its own DB connection per call (thread-safe)."""
    calls = 0
    while not stop_event.is_set():
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 — a transient error (e.g. a DB lock,
            # Def-17) must NOT kill a background loop; log it and keep going.
            print(f"[periodic loop] {type(exc).__name__}: {exc} — continuing", flush=True)
        calls += 1
        stop_event.wait(interval_s)
    return calls


def acquire_single_instance_lock(lock_path):
    """§ H.6 / P-16: only one crawl **writer** may run against `crawl.db` — two
    writers is contention/corruption. Take an exclusive advisory lock; if another
    process holds it, print who and exit rather than start a second writer. The
    lock releases automatically when this process exits (including on crash), so
    there is no stale-pidfile problem. Returns the open lock file — the caller
    keeps a reference so it stays held for the process lifetime."""
    f = open(lock_path, "w")
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        holder = ""
        try:
            with open(lock_path) as r:
                holder = r.read().strip()
        except OSError:
            pass
        print(f"REFUSING TO START — another crawl writer holds {lock_path}"
              f"{f' (pid {holder})' if holder else ''}. Stop it first; two writers on "
              f"crawl.db corrupt it.", flush=True)
        sys.exit(1)
    f.write(str(os.getpid()))
    f.flush()
    return f
