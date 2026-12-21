"""§ H.6 runtime helpers: single-instance lock (P-16), graceful shutdown."""

import signal

import pytest

from common.runtime import (
    acquire_single_instance_lock,
    install_sigterm_as_keyboardinterrupt,
)


def test_single_instance_lock_blocks_second_writer(tmp_path):
    lock = str(tmp_path / "crawl.db.lock")
    f1 = acquire_single_instance_lock(lock)            # first writer acquires
    assert f1 is not None
    with pytest.raises(SystemExit):                    # second refuses and exits
        acquire_single_instance_lock(lock)
    f1.close()                                         # release on exit
    f2 = acquire_single_instance_lock(lock)            # now free again
    assert f2 is not None
    f2.close()


def test_single_instance_lock_records_pid(tmp_path):
    import os
    lock = str(tmp_path / "crawl.db.lock")
    f = acquire_single_instance_lock(lock)
    with open(lock) as r:
        assert r.read().strip() == str(os.getpid())
    f.close()


def test_sigterm_routes_to_keyboardinterrupt():
    install_sigterm_as_keyboardinterrupt()
    handler = signal.getsignal(signal.SIGTERM)
    assert handler is not signal.SIG_DFL and callable(handler)


def test_run_periodic_calls_until_stopped():
    import threading
    from common.runtime import run_periodic
    stop = threading.Event()
    calls = {"n": 0}
    def fn():
        calls["n"] += 1
        if calls["n"] >= 3:
            stop.set()          # third call stops the loop
    n = run_periodic(fn, 0.001, stop)
    assert n == 3 and calls["n"] == 3


def test_run_periodic_survives_exceptions():
    # Def-17: a transient error in fn() must not kill the loop.
    import threading
    from common.runtime import run_periodic
    stop = threading.Event()
    calls = {"n": 0}
    def fn():
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("boom")     # transient failure mid-loop
        if calls["n"] >= 4:
            stop.set()
    n = run_periodic(fn, 0.001, stop)
    assert n == 4 and calls["n"] == 4      # continued past the exception
