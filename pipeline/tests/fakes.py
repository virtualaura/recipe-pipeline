"""Test doubles shared by the Ship 5b / 5c tests. No network, no GCS."""
from __future__ import annotations

import threading
import time


class FakeUp:
    """Stands in for crawl.a7_upload.Uploader inside pipeline.upload.UploadAction.

    `_transfer` (worker thread, no database) sleeps `transfer_s` and records its interval; `_commit_transfer`
    (loop thread, the run's connection) marks the row uploaded and records its interval. `on_commit` runs inside
    the commit, for assertions about what else is running."""

    def __init__(self, conn, *, transfer_s: float = 0.0, workers: int = 4, batch: int = 50, on_commit=None,
                 commit_s: float = 0.0):
        self.conn, self.transfer_s, self.commit_s, self.on_commit = conn, transfer_s, commit_s, on_commit
        self.upload_workers, self.batch_files = workers, batch
        self.transfers: list[tuple[float, float, int]] = []     # (start, end, thread id)
        self.commits: list[tuple[float, float, int]] = []
        self.active = 0
        self._lock = threading.Lock()

    def _transfer(self, row) -> dict:
        t0 = time.monotonic()
        with self._lock:
            self.active += 1
        try:
            time.sleep(self.transfer_s)
        finally:
            with self._lock:
                self.active -= 1
        self.transfers.append((t0, time.monotonic(), threading.get_ident()))
        return {"url_hash": row["url_hash"], "domain": row["domain"]}

    def _commit_transfer(self, t) -> bool:
        t0 = time.monotonic()
        if self.on_commit is not None:
            self.on_commit()
        self.conn.execute("UPDATE urls SET status='uploaded', gcs_html=? WHERE url_hash=?",
                          (f"new/{t['domain']}/{t['url_hash']}.html.gz", t["url_hash"]))
        if self.commit_s:
            time.sleep(self.commit_s)
        self.conn.commit()
        self.commits.append((t0, time.monotonic(), threading.get_ident()))
        return True

    def enforce_backpressure(self):
        return None


def fake_uploader(store: dict | None = None, **kw):
    """make_uploader for pipeline run: builds a FakeUp on the run's connection and keeps it in store['up']."""
    store = {} if store is None else store

    def make(conn):
        store["up"] = FakeUp(conn, **kw)
        return store["up"]
    return make


def up_kw(store: dict | None = None, **kw) -> dict:
    """pipeline run kwargs: upload on, FakeUp uploader, fast idle polling."""
    return dict(upload=True, make_uploader=fake_uploader(store, **kw), upload_kw={"idle_s": 0.02})
