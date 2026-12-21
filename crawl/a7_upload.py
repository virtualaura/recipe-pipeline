"""A7 — GCS uploader (SSOT § D.5 / task B12).

Drains the staging ring buffer into GCS and frees local disk:
    staging/{domain}/{url_hash}.html.gz  →  raw/{domain}/{url_hash}.html.gz
    staging/{domain}/{url_hash}.jpg      →  raw/{domain}/{url_hash}.jpg

Every object is verified by **crc32c** (compare the checksum GCS computed on
receipt against the checksum of the local bytes) BEFORE the URL is marked
`uploaded`. When `paths.mirror_dir` is set, the staged file is moved to
`<mirror>/<gcs object name>` instead of unlinked. A mismatch leaves the staged
file in place and the URL `fetched`, so the next pass retries — nothing is
deleted on an unverified upload.

Backpressure: when the staging directory exceeds `staging.cap_gb`, every
`crawling` domain is paused (event-logged) so fetchers stop producing while the
uploader drains; once staging falls back under the cap, domains that were
paused *by backpressure* resume automatically. (Disk hard-stop and challenge
pauses are left to the monitor / manual decision — they do not auto-resume.)

Nightly: snapshot `crawl.db` to GCS `state-snapshots/`.

CLI:
  python -m crawl.a7_upload --once          # one drain + backpressure check
  python -m crawl.a7_upload --interval 60   # loop
  python -m crawl.a7_upload --snapshot      # crawl.db → GCS, then exit
"""

from __future__ import annotations

import argparse
import base64
import datetime
import errno
import os
import pathlib
import queue
import shutil
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
import time

import google_crc32c

from common import db
from common.config import ROOT, load as load_config
from common.runtime import install_sigterm_as_keyboardinterrupt


def validate_mirror_root(cfg) -> str | None:
    """Reason the configured mirror is unusable, or None when fine. Never raises."""
    raw = cfg["paths"].get("mirror_dir")
    if not raw:
        return None
    root = pathlib.Path(raw)
    root = root if root.is_absolute() else ROOT / root
    staging = (ROOT / cfg["paths"]["staging_dir"]).resolve()
    try:
        root_r = root.resolve()
    except OSError as e:
        return f"mirror_dir {root} cannot be resolved: {e}"
    if root_r == staging or staging in root_r.parents:
        return (f"mirror_dir {root_r} is inside staging_dir {staging} — its bytes "
                f"would count toward staging.cap_gb and pause every crawling domain")
    if not root_r.exists():
        return f"mirror_dir {root_r} does not exist"
    if not os.access(root_r, os.W_OK):
        return f"mirror_dir {root_r} is not writable"
    return None


def mirror_root(cfg) -> pathlib.Path | None:
    raw = cfg["paths"].get("mirror_dir")
    if not raw:
        return None
    p = pathlib.Path(raw)
    p = p if p.is_absolute() else ROOT / p
    return p.resolve()


def crc32c_b64(data: bytes) -> str:
    """Base64 crc32c — the same form GCS reports in `blob.crc32c`."""
    checksum = google_crc32c.Checksum()
    checksum.update(data)
    return base64.b64encode(checksum.digest()).decode()


def _pin_http_pool(client) -> None:
    """One keep-alive socket per client.

    Each worker holds one client and uploads one file at a time. The default
    urllib3 pool (10 sockets per session, plus a second session for token
    refresh) would hold unused descriptors until `close()`. Tests that replace
    `_new_storage_client` never call this.
    """
    from requests.adapters import HTTPAdapter
    http = getattr(client, "_http", None)
    if http is None or not hasattr(http, "mount"):
        return
    adapter = HTTPAdapter(pool_connections=1, pool_maxsize=1)
    http.mount("https://", adapter)
    http.mount("http://", adapter)
    auth = getattr(http, "_auth_request_session", None)
    if auth is not None and hasattr(auth, "mount"):
        auth_adapter = HTTPAdapter(pool_connections=1, pool_maxsize=1, max_retries=3)
        auth.mount("https://", auth_adapter)
        auth.mount("http://", auth_adapter)


def _new_storage_client(key_file: str):
    """One google-cloud-storage Client. Tests replace this to avoid the network."""
    from google.cloud import storage
    client = storage.Client.from_service_account_json(key_file)
    _pin_http_pool(client)
    return client


def _close_backend(backend) -> None:
    closer = getattr(backend, "close", None)
    if closer is not None:
        closer()


class GCSBackend:
    """Thin wrapper over google-cloud-storage. Injected into Uploader so tests
    can substitute an in-memory backend.

    Def-40: at most `max_clients` `storage.Client` objects live on this backend
    (equal to `staging.upload_workers`, still 10). A transfer borrows one,
    uses it, and returns it. The pool is independent of thread identity, so a
    new `ThreadPoolExecutor` each `drain()` does not create new clients.
    `--interval` keeps this backend for the process and calls `close()` on
    exit. `--once` and `--snapshot` still close after that one call. One
    shared client across the pool leaked sockets until `OSError: [Errno 24]
    Too many open files`. Closing and rebuilding ten clients every tick also
    leaked: `Client.close()` does not return every socket to the OS.
    """

    # Def-33: GCS validates the checksum server-side and fails the request on
    # mismatch, so the read-back round trip is unnecessary. Same guarantee, half
    # the network calls.
    server_side_checksum = True

    def __init__(self, bucket_name: str, key_file: str, max_clients: int = 10):
        self._bucket_name = bucket_name
        self._key_file = key_file
        self._max_clients = max(1, max_clients)
        self._idle: queue.LifoQueue = queue.LifoQueue()
        self._clients: list = []
        self._lock = threading.Lock()

    def _borrow(self):
        try:
            return self._idle.get_nowait()
        except queue.Empty:
            pass
        with self._lock:
            if len(self._clients) < self._max_clients:
                client = _new_storage_client(self._key_file)
                bucket = client.bucket(self._bucket_name)
                self._clients.append(client)
                return bucket
        return self._idle.get()

    def _release(self, bucket) -> None:
        self._idle.put(bucket)

    def upload(self, name: str, data: bytes, content_type: str) -> None:
        bucket = self._borrow()
        try:
            bucket.blob(name).upload_from_string(
                data, content_type=content_type, checksum="crc32c")
        finally:
            self._release(bucket)

    def remote_crc32c(self, name: str) -> str | None:
        bucket = self._borrow()
        try:
            blob = bucket.blob(name)
            blob.reload()
            return blob.crc32c
        finally:
            self._release(bucket)

    def delete(self, name: str) -> None:
        bucket = self._borrow()
        try:
            bucket.blob(name).delete()
        finally:
            self._release(bucket)

    def close(self) -> None:
        with self._lock:
            clients = self._clients
            self._clients = []
        while True:
            try:
                self._idle.get_nowait()
            except queue.Empty:
                break
        for client in clients:
            closer = getattr(client, "close", None)
            if closer is not None:
                closer()


class Uploader:
    def __init__(self, conn, staging: pathlib.Path, backend, *, raw_prefix: str,
                 snapshot_prefix: str, cap_gb: float, batch_files: int,
                 resume_ratio: float = 0.8, upload_workers: int = 10,
                 mirror: pathlib.Path | None = None):
        self.conn = conn
        self.staging = staging
        self.backend = backend
        self.raw_prefix = raw_prefix
        self.snapshot_prefix = snapshot_prefix
        self.cap_gb = cap_gb
        self.batch_files = batch_files
        self.resume_ratio = resume_ratio
        self.upload_workers = upload_workers
        self.mirror = mirror
        self.last_mirrored = 0
        self._write_failed_logged = False
        self._root_gone = False

    # --- verified put ----------------------------------------------------------

    def _put_verified(self, name: str, data: bytes, content_type: str) -> bool:
        """Upload with the integrity check. Returns False on mismatch, which stops
        the local delete downstream.

        Def-33: a backend advertising `server_side_checksum` has GCS verify the
        crc32c during the upload and reject the request on mismatch, so no
        read-back is needed — that second round trip was half the upload cost and
        capped the drain at ~5 files/s. Backends without the flag (the in-memory
        test double) keep the explicit read-back, so verification is still
        asserted in tests.

        Called from worker threads: it must not touch the DB. The caller records
        the mismatch event on the main thread.
        """
        local = crc32c_b64(data)
        try:
            self.backend.upload(name, data, content_type)
        except Exception:                    # DataCorruption from a server-side check
            return False
        if getattr(self.backend, "server_side_checksum", False):
            return True
        return self.backend.remote_crc32c(name) == local

    def _staged(self, domain: str, url_hash: str) -> tuple[pathlib.Path, pathlib.Path | None]:
        html = self.staging / domain / f"{url_hash}.html.gz"
        jpg = self.staging / domain / f"{url_hash}.jpg"
        return html, (jpg if jpg.exists() else None)

    def _transfer(self, row) -> dict:
        """Network half of an upload — runs in a worker thread, touches NO DB.

        SQLite connections are not shared across threads, so every DB write and
        every local unlink is deferred to `_commit_transfer` on the caller's
        thread. Returns what that needs, plus a reason when it failed.
        """
        domain, url_hash = row["domain"], row["url_hash"]
        html_path, jpg_path = self._staged(domain, url_hash)
        out = {"row": row, "domain": domain, "url_hash": url_hash,
               "html_path": html_path, "jpg_path": jpg_path,
               "gcs_html": None, "gcs_png": None, "reason": None}
        if not html_path.exists():
            # fetched row with no staged html (already drained / lost) — skip,
            # do not fabricate an 'uploaded' state.
            out["reason"] = "upload_missing_staged"
            return out

        gcs_html = f"{self.raw_prefix}/{domain}/{url_hash}.html.gz"
        if not self._put_verified(gcs_html, html_path.read_bytes(), "application/gzip"):
            out["reason"] = "upload_crc_mismatch"
            return out
        out["gcs_html"] = gcs_html

        if jpg_path is not None:
            gcs_png = f"{self.raw_prefix}/{domain}/{url_hash}.jpg"
            if not self._put_verified(gcs_png, jpg_path.read_bytes(), "image/jpeg"):
                out["reason"] = "upload_crc_mismatch"
                return out
            out["gcs_png"] = gcs_png
        return out

    def _mirror_put(self, src: pathlib.Path, object_name: str) -> bool:
        """Move a verified staged file into the mirror at its GCS object name.

        Returns False on any failure — the caller then unlinks as before.
        Never raises.
        """
        dst = self.mirror / object_name
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.replace(src, dst)
            except OSError as e:
                if e.errno != errno.EXDEV:
                    raise
                tmp = dst.with_suffix(dst.suffix + ".tmp")
                shutil.copyfile(src, tmp)
                os.replace(tmp, dst)
                src.unlink(missing_ok=True)
            return True
        except Exception:
            try:
                dst.with_suffix(dst.suffix + ".tmp").unlink(missing_ok=True)
            except Exception:
                pass
            return False

    def _retire(self, path, object_name, domain, *, count: bool) -> None:
        """Mirror it if configured, else delete it. A mirror failure never fails
        the upload: the object is already in GCS, verified, and the row says
        uploaded. `count` is True for the HTML only.
        """
        if self.mirror is not None and object_name and not self._root_gone:
            if self._mirror_put(path, object_name):
                if count:
                    self.last_mirrored += 1
                return
            if not self._write_failed_logged:
                db.log_event(self.conn, "mirror_write_failed", domain, object_name)
                self.conn.commit()
                self._write_failed_logged = True
        path.unlink(missing_ok=True)

    def _commit_transfer(self, t: dict) -> bool:
        """DB half — caller's thread only. Marks uploaded, then retires local."""
        if t["reason"]:
            db.log_event(self.conn, t["reason"], t["domain"],
                         t["gcs_html"] or t["url_hash"])
            return False
        self.conn.execute(
            "UPDATE urls SET status='uploaded', gcs_html=?, gcs_png=? WHERE url_hash=?",
            (t["gcs_html"], t["gcs_png"], t["url_hash"]),
        )
        self.conn.commit()
        self._retire(t["html_path"], t["gcs_html"], t["domain"], count=True)
        if t["jpg_path"] is not None:
            self._retire(t["jpg_path"], t["gcs_png"], t["domain"], count=False)
        return True

    def upload_url(self, row) -> bool:
        """Upload one fetched URL's artifacts, verify, mark uploaded, delete local.
        Any failure returns False and leaves staging intact."""
        return self._commit_transfer(self._transfer(row))

    def drain(self, limit: int | None = None) -> dict[str, int]:
        """Upload a batch concurrently (Def-33).

        The work is latency-bound — two RTTs per file before, one now — so a
        thread pool scales close to linearly; single-threaded it measured
        ~5 files/s and throttled the whole crawler through backpressure. Only the
        network half runs in threads; DB writes and unlinks happen here.
        """
        self.last_mirrored = 0
        self._write_failed_logged = False
        self._root_gone = False
        if self.mirror is not None and not self.mirror.is_dir():
            db.log_event(self.conn, "mirror_root_missing", None, str(self.mirror))
            self.conn.commit()
            self._root_gone = True
        rows = self.conn.execute(
            "SELECT * FROM urls WHERE status='fetched' ORDER BY fetched_at"
            " LIMIT ?", (limit or self.batch_files,),
        ).fetchall()
        if not rows:
            return {"uploaded": 0, "failed": 0}
        ok = fail = 0
        workers = max(1, min(self.upload_workers, len(rows)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for t in pool.map(self._transfer, rows):
                if self._commit_transfer(t):
                    ok += 1
                else:
                    fail += 1
        return {"uploaded": ok, "failed": fail}

    # --- backpressure ----------------------------------------------------------

    def staging_gb(self) -> float:
        # Count only the crawl ring buffer, not the qualification sample dir
        # (staging/qualify_html, B15a) which shares the staging root (D-11).
        return sum(
            f.stat().st_size for f in self.staging.rglob("*")
            if f.is_file() and "qualify_html" not in f.parts
        ) / 1e9

    def _last_event_kind(self, domain: str) -> str | None:
        row = self.conn.execute(
            "SELECT kind FROM events WHERE domain=? ORDER BY ts DESC LIMIT 1", (domain,)
        ).fetchone()
        return row["kind"] if row else None

    def enforce_backpressure(self) -> str | None:
        """Over cap → pause crawling domains. Back under cap*resume_ratio →
        resume domains that backpressure paused. Returns 'paused'/'resumed'/None."""
        gb = self.staging_gb()
        if gb > self.cap_gb:
            crawling = [r["domain"] for r in self.conn.execute(
                "SELECT domain FROM domains WHERE status='crawling'")]
            for d in crawling:
                db.set_domain_status(self.conn, d, "paused")
                db.log_event(self.conn, "backpressure_pause", d,
                             f"staging {gb:.2f}GB > cap {self.cap_gb}GB")
            return "paused" if crawling else None
        if gb <= self.cap_gb * self.resume_ratio:
            resumed = []
            for r in self.conn.execute("SELECT domain FROM domains WHERE status='paused'"):
                if self._last_event_kind(r["domain"]) == "backpressure_pause":
                    db.set_domain_status(self.conn, r["domain"], "crawling")
                    db.log_event(self.conn, "backpressure_resume", r["domain"],
                                 f"staging {gb:.2f}GB")
                    resumed.append(r["domain"])
            return "resumed" if resumed else None
        return None

    # --- nightly db snapshot ---------------------------------------------------

    def snapshot_db(self, db_path: str) -> str | None:
        data = pathlib.Path(db_path).read_bytes()
        name = f"{self.snapshot_prefix}/crawl-{datetime.date.today().isoformat()}.db"
        return name if self._put_verified(name, data, "application/x-sqlite3") else None


def build_uploader(conn) -> Uploader:
    cfg = load_config()
    gcs = cfg["gcs"]
    workers = cfg["staging"].get("upload_workers", 10)
    backend = GCSBackend(
        gcs["bucket"], str(ROOT / gcs["key_file"]), max_clients=workers)
    return Uploader(
        conn, ROOT / cfg["paths"]["staging_dir"], backend,
        raw_prefix=gcs["raw_prefix"], snapshot_prefix=gcs["state_snapshot_prefix"],
        cap_gb=cfg["staging"]["cap_gb"], batch_files=cfg["staging"]["upload_batch_files"],
        upload_workers=workers,
        mirror=mirror_root(cfg),
    )


def _tick(up) -> dict:
    # H-28: a write lock held past the busy timeout raised "database is locked" and ended the upload loop
    # (20-OCT). The tick now rolls back and reports it; the caller retries on its next tick. An object
    # already sent to GCS whose row was not marked stays 'fetched' and is sent again (same object name).
    try:
        stats = up.drain()
    except sqlite3.OperationalError as exc:
        if "locked" not in str(exc):
            raise
        if up.conn.in_transaction:
            up.conn.rollback()
        print(f"upload: crawl DB locked ({exc}); retrying next tick", flush=True)
        return {"uploaded": 0, "failed": 0, "backpressure": None, "locked": True}
    bp = up.enforce_backpressure()
    print(f"uploaded {stats['uploaded']}, mirrored {up.last_mirrored}, "
          f"failed {stats['failed']}, staging {up.staging_gb():.2f}GB, "
          f"backpressure={bp or 'none'}", flush=True)
    return {**stats, "backpressure": bp}


def run_once(db_path: str) -> dict:
    conn = db.init_crawl(db_path)
    up = build_uploader(conn)
    try:
        return _tick(up)
    finally:
        _close_backend(up.backend)
        conn.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=None)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--snapshot", action="store_true", help="snapshot crawl.db to GCS, then exit")
    args = ap.parse_args()
    cfg = load_config()
    reason = validate_mirror_root(cfg)
    if reason:
        print(f"a7_upload: REFUSING TO START — {reason}", flush=True)
        raise SystemExit(2)
    db_path = args.db or str(ROOT / cfg["paths"]["crawl_db"])

    if args.snapshot:
        conn = db.init_crawl(db_path)
        up = build_uploader(conn)
        try:
            name = up.snapshot_db(db_path)
            print(f"snapshot → {name}" if name else "snapshot FAILED (crc mismatch)", flush=True)
        finally:
            _close_backend(up.backend)
            conn.close()
        return
    if args.once:
        run_once(db_path)
        return
    install_sigterm_as_keyboardinterrupt()
    print(f"upload loop: draining staging → GCS every {args.interval}s (Ctrl-C to stop)",
          flush=True)
    conn = db.init_crawl(db_path)
    up = build_uploader(conn)
    ticks = 0
    try:
        while True:
            _tick(up)
            ticks += 1
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print(f"\nupload loop stopped after {ticks} tick(s). Resumable — re-run to continue "
              f"draining staging.", flush=True)
    finally:
        _close_backend(up.backend)
        conn.close()


if __name__ == "__main__":
    main()
