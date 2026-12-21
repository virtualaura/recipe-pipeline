"""Ship 5c: the one connection that writes crawl-new.db during `pipeline run`.

Action vs write. An action is network, disk or Chrome work: an HTTP fetch, a headless page load, a GCS transfer,
the page-scan subprocess. Actions of `pipeline run` may overlap. A write is an INSERT, UPDATE or COMMIT on
crawl-new.db. Writes may not overlap, and there is only one writing connection.

How the writes are kept serial:
  - every write runs on the event-loop thread, on the run's connection (this Writer's `conn`);
  - a write never spans an `await`: code between two awaits runs alone on that thread, so one write block
    (execute ... commit) ends before another task's block starts;
  - action code in a worker thread never touches the connection: the upload transfer (crawl.a7_upload
    Uploader._transfer) runs in a thread pool, and its row update (Uploader._commit_transfer) runs through
    `job` on the loop thread. A thread that must write hands the write to `submit` and waits on the returned
    future (the acknowledgement).
The plain download (crawl.a6_fetch.run_pass with conn=) and the headless steps write on this connection from
loop-thread code, each write block ending in a commit before the next await (FetchWorker.process).
The S2 enqueue (fetch.queue_s2_batch, its own connection) runs on the loop thread too, so no write of the run's
connection can start while it runs. The PO's Chrome batch is a child process with its own connection; the run's
actions are paused while it runs (pipeline.run).
"""
from __future__ import annotations

import concurrent.futures
import threading


class Writer:
    def __init__(self, conn, loop=None):
        self.conn = conn
        self.thread = threading.get_ident()
        self.loop = loop
        self.jobs = 0
        self._busy = False

    def job(self, fn, *a, **k):
        """Run one write on the loop thread and commit it. Refuses another thread and a nested job."""
        if threading.get_ident() != self.thread:
            raise RuntimeError("crawl-new.db write off the writer thread; use Writer.submit")
        if self._busy:
            raise RuntimeError("nested write job")
        self._busy = True
        try:
            out = fn(*a, **k)
            if self.conn.in_transaction:
                self.conn.commit()
            self.jobs += 1
            return out
        except BaseException:
            if self.conn.in_transaction:
                self.conn.rollback()
            raise
        finally:
            self._busy = False

    def submit(self, fn, *a, **k) -> concurrent.futures.Future:
        """From any thread: queue a write for the loop thread; the future holds its result or error."""
        if self.loop is None:
            raise RuntimeError("Writer.submit needs the event loop")
        fut: concurrent.futures.Future = concurrent.futures.Future()

        def go():
            if not fut.set_running_or_notify_cancel():
                return
            try:
                fut.set_result(self.job(fn, *a, **k))
            except BaseException as e:      # noqa: BLE001 — handed to the waiting thread
                fut.set_exception(e)
        self.loop.call_soon_threadsafe(go)
        return fut

    def idle(self) -> bool:
        """True when no write transaction is open on the connection."""
        return not self.conn.in_transaction

    def flush(self) -> None:
        if self.conn.in_transaction:
            self.conn.commit()
