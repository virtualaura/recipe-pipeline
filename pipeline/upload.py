"""Ship 2 upload step: `pipeline run --upload` drains crawl-new.db rows with status `fetched` to GCS `new/`.

Off by default. Calls fetch.upload_new.build and crawl.a7_upload._tick unchanged, the same way
fetch/overnight_capture_v2.py upload_drain does: tick until a tick uploads and fails nothing.

One writer at a time: the Uploader is built on the run's own connection, so the download steps
and the upload write in turn inside one process. A second process writing crawl-new.db (a manual
`fetch.upload_new`, `pipeline po`) shows up as "database is locked"; _tick rolls back and reports it,
and this step waits LOCK_WAIT_S and tries again, up to MAX_LOCKED times in a row. After that the drain
ends for this cycle and the next cycle tries again; the fetched rows stay `fetched`.

Each tick also runs the upload brake (Uploader.enforce_backpressure): staging over cap_gb pauses every
`crawling` site, headless sites included; back under cap_gb x resume_ratio resumes them. It changes
`status` only; `fetch_tier` stays `headless` (pipeline/tests/test_pipeline_upload.py).

One event per drain: pipeline_upload, detail "uploaded N failed N locked N".

Ship 5c: `pipeline run` no longer calls drain(); it runs UploadAction (below) next to the downloads, with
the transfer in worker threads and every row update on the run's writer (pipeline/db_writer.py).
"""
from __future__ import annotations

import time

from common import db
from pipeline import states as S

MAX_LOCKED = 30         # same as fetch/upload_new.py and fetch/overnight_capture_v2.py
LOCK_WAIT_S = 10


def build_uploader(conn):
    """The real uploader (GCS). Refuses to start when the mirror root is not valid, as fetch.upload_new does."""
    from common.config import load as load_config
    from crawl.a7_upload import validate_mirror_root
    from fetch import upload_new
    reason = validate_mirror_root(load_config())
    if reason:
        raise RuntimeError(f"upload refused: {reason}")
    return upload_new.build(conn)


def close_uploader(up) -> None:
    from crawl.a7_upload import _close_backend
    _close_backend(up.backend)


def drain(up, conn, *, should_stop=lambda: False, log=print, sleep=time.sleep,
          max_locked: int = MAX_LOCKED, lock_wait_s: float = LOCK_WAIT_S, tick=None) -> dict:
    """Upload until nothing is left, should_stop() is true, or the DB stays locked max_locked ticks in a row."""
    if tick is None:
        from crawl.a7_upload import _tick as tick
    out = {"uploaded": 0, "failed": 0, "locked": 0, "ticks": 0, "backpressure": []}
    locked = 0
    while True:
        s = tick(up)
        out["ticks"] += 1
        if s.get("locked"):
            locked += 1
            out["locked"] += 1
            if locked >= max_locked:
                log(f"upload: crawl-new.db locked {locked} times in a row; left for the next cycle")
                break
            sleep(lock_wait_s)
            continue
        locked = 0
        out["uploaded"] += int(s.get("uploaded") or 0)
        out["failed"] += int(s.get("failed") or 0)
        if s.get("backpressure"):
            out["backpressure"].append(s["backpressure"])
        if not s.get("uploaded") and not s.get("failed"):
            break
        if should_stop():
            break
    detail = f"uploaded {out['uploaded']} failed {out['failed']} locked {out['locked']}"
    if out["backpressure"]:
        detail += " brake " + ",".join(out["backpressure"])
    db.log_event(conn, S.EV_UPLOAD, None, detail)
    conn.commit()
    log(f"upload: {detail}")
    return out


# --- Ship 5c: upload as an action next to the downloads ---------------------------------------------------

UPLOAD_IDLE_S = 2.0     # wait between looks for new `fetched` rows when none is waiting


class UploadAction:
    """Uploads `fetched` rows for the whole `pipeline run`, while the downloads run (Ship 5c).

    The GCS transfer (Uploader._transfer: read the staged file, put, verify) runs in a thread pool of
    `upload_workers` threads and touches no database. Each finished transfer is committed on the loop thread
    through the run's Writer (Uploader._commit_transfer: row -> uploaded, staged file retired). The upload brake
    (Uploader.enforce_backpressure) runs on the loop thread after every `batch_files` commits. One pipeline_upload
    event per round of `batch_files` rows, and one when the action goes idle or stops.

    stop(grace): no new transfer starts; transfers in flight get `grace` seconds, those that finish are
    committed, the rest are abandoned (their rows stay `fetched`; the object is sent again next time under the
    same name). pause(): no new transfer starts, the ones in flight are committed, then the action waits until
    resume() (the PO's Chrome child writes crawl-new.db meanwhile).
    """

    def __init__(self, up, writer, *, log=print, idle_s: float = UPLOAD_IDLE_S, workers: int | None = None,
                 batch: int | None = None, lock_wait_s: float = LOCK_WAIT_S):
        import concurrent.futures
        self.up, self.writer, self.conn, self.log = up, writer, writer.conn, log
        self.idle_s, self.lock_wait_s = idle_s, lock_wait_s
        self.workers = max(1, workers or int(getattr(up, "upload_workers", 10) or 10))
        self.batch = max(1, batch or int(getattr(up, "batch_files", 50) or 50))
        self.pool = concurrent.futures.ThreadPoolExecutor(self.workers, thread_name_prefix="upload")
        self.inflight: dict = {}            # url_hash -> asyncio future of the transfer
        self.uploaded = self.failed = self.locked = 0
        self.round = {"uploaded": 0, "failed": 0, "locked": 0, "brake": []}
        self.task = None
        self._stop_by: float | None = None
        self._paused = False
        self._held: list = []               # transfers finished while paused: committed on resume or stop
        self._wake = None
        self._idle_evt = None

    # control ------------------------------------------------------------------------------------------
    def start(self) -> None:
        import asyncio
        self._wake = asyncio.Event()
        self._idle_evt = asyncio.Event()
        self.task = asyncio.create_task(self._run())

    def _kick(self) -> None:
        if self._wake is not None:
            self._wake.set()

    async def stop(self, grace: float) -> None:
        if self.task is None:
            return
        if self._stop_by is None:
            self._stop_by = time.monotonic() + max(0.0, grace)
        self._paused = False
        self._kick()
        try:
            await self.task
        finally:
            self.pool.shutdown(wait=False, cancel_futures=True)

    def request_stop(self, grace: float) -> None:
        """Synchronous form of stop() for a signal handler or the wall-clock watch."""
        if self._stop_by is None:
            self._stop_by = time.monotonic() + max(0.0, grace)
        self._paused = False
        self._kick()

    async def pause(self, grace: float) -> None:
        self._paused = True
        self._idle_evt.clear()
        self._kick()
        import asyncio
        try:
            await asyncio.wait_for(self._idle_evt.wait(), max(0.0, grace) + 1)
        except asyncio.TimeoutError:
            pass

    def resume(self) -> None:
        self._paused = False
        self._kick()

    async def finish(self, until: float) -> None:
        """Upload what is staged until nothing is left or the wall clock `until` (monotonic) is reached."""
        import asyncio
        while time.monotonic() < until and self.task is not None and not self.task.done():
            if not self.inflight and not self._waiting():
                break
            self._kick()
            await asyncio.sleep(0.05)

    # work ---------------------------------------------------------------------------------------------
    def _waiting(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM urls WHERE status='fetched'").fetchone()[0]

    def _stopping(self) -> bool:
        return self._stop_by is not None

    def _start_transfers(self, loop) -> None:
        room = self.workers - len(self.inflight)
        if room <= 0 or self._stopping() or self._paused:
            return
        rows = self.conn.execute("SELECT * FROM urls WHERE status='fetched' ORDER BY fetched_at LIMIT ?",
                                 (room + len(self.inflight),)).fetchall()
        for r in rows:
            if room <= 0:
                break
            if r["url_hash"] in self.inflight:
                continue
            self.inflight[r["url_hash"]] = loop.run_in_executor(self.pool, self.up._transfer, r)
            room -= 1

    def _commit(self, t) -> None:
        import sqlite3
        try:
            ok = self.writer.job(self.up._commit_transfer, t)
        except sqlite3.OperationalError as e:
            if "locked" not in str(e):
                raise
            self.locked += 1
            self.round["locked"] += 1
            self.log(f"upload: crawl-new.db locked ({e}); row stays fetched, sent again later")
            return
        if ok:
            self.uploaded += 1
            self.round["uploaded"] += 1
        else:
            self.failed += 1
            self.round["failed"] += 1
        if self.round["uploaded"] + self.round["failed"] >= self.batch:
            bp = self.writer.job(self.up.enforce_backpressure)
            if bp:
                self.round["brake"].append(bp)
            self._event()

    def _event(self) -> None:
        r = self.round
        if not (r["uploaded"] or r["failed"] or r["locked"]):
            return
        detail = f"uploaded {r['uploaded']} failed {r['failed']} locked {r['locked']}"
        if r["brake"]:
            detail += " brake " + ",".join(r["brake"])
        self.writer.job(db.log_event, self.conn, S.EV_UPLOAD, None, detail)
        self.log(f"upload: {detail}")
        self.round = {"uploaded": 0, "failed": 0, "locked": 0, "brake": []}

    async def _run(self) -> None:
        import asyncio
        loop = asyncio.get_running_loop()
        try:
            while True:
                if self._held and not self._paused:
                    held, self._held = self._held, []
                    for t in held:
                        self._commit(t)
                if self._stopping():
                    left = self._stop_by - time.monotonic()
                    if not self.inflight or left <= 0:
                        break
                    done, _ = await asyncio.wait(list(self.inflight.values()), timeout=left,
                                                 return_when=asyncio.FIRST_COMPLETED)
                    self._collect(done)
                    continue
                self._start_transfers(loop)
                if not self.inflight:
                    self._event()
                    self._idle_evt.set()
                    self._wake.clear()
                    try:
                        await asyncio.wait_for(self._wake.wait(), self.idle_s)
                    except asyncio.TimeoutError:
                        pass
                    continue
                waits = list(self.inflight.values())
                wake = asyncio.ensure_future(self._wake.wait())
                self._wake.clear()
                done, _ = await asyncio.wait(waits + [wake], return_when=asyncio.FIRST_COMPLETED)
                wake.cancel()
                self._collect(done)
        finally:
            for t in self._held:                # stop() clears the pause: these are committed now
                self._commit(t)
            self._held = []
            abandoned = len(self.inflight)
            for f in self.inflight.values():
                f.cancel()
            self.inflight.clear()
            if self.conn.in_transaction:
                self.conn.rollback()
            self._event()
            if self._idle_evt is not None:
                self._idle_evt.set()
            if abandoned:
                self.log(f"upload: {abandoned} transfer(s) still in flight at the stop were abandoned; "
                         f"their rows stay fetched")

    def _collect(self, done) -> None:
        for h, f in list(self.inflight.items()):
            if f in done:
                del self.inflight[h]
                exc = f.exception()
                if exc is not None:
                    self.failed += 1
                    self.log(f"upload: transfer {h} raised {type(exc).__name__}: {exc}; row stays fetched")
                    continue
                if self._paused:
                    self._held.append(f.result())
                else:
                    self._commit(f.result())
