"""B12 unit acceptance: crc32c-verified upload, verify-then-delete, backpressure
pause/resume, missing-staged safety, db snapshot. In-memory backend — no network."""

import errno
import gzip
import os
import stat

from common import db
from crawl.a7_upload import Uploader, crc32c_b64
from crawl.canonicalize import url_hash


class FakeBackend:
    """In-memory stand-in for GCS. `tamper` makes the reported crc32c disagree
    with the stored bytes, simulating a corrupted upload."""

    def __init__(self):
        self.store: dict[str, bytes] = {}
        self.tamper = False

    def upload(self, name, data, content_type):
        self.store[name] = data

    def remote_crc32c(self, name):
        data = self.store[name] + (b"!" if self.tamper else b"")
        return crc32c_b64(data)

    def delete(self, name):
        self.store.pop(name, None)


def make(tmp_path, cap_gb=20.0, mirror=None):
    conn = db.init_crawl(tmp_path / "c.db")
    staging = tmp_path / "staging"
    up = Uploader(conn, staging, FakeBackend(), raw_prefix="raw",
                  snapshot_prefix="state-snapshots", cap_gb=cap_gb,
                  batch_files=500, mirror=mirror)
    return conn, staging, up


def stage_fetched(conn, staging, domain="example.com", path="/recipes/pie", jpg=True):
    c = f"https://{domain}{path}"
    h = url_hash(c)
    db.insert_url_if_new(conn, h, domain, c, c, "sitemap")
    conn.execute("UPDATE urls SET status='fetched', fetched_at=? WHERE url_hash=?",
                 (db.utcnow(), h))
    conn.commit()
    d = staging / domain
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{h}.html.gz").write_bytes(gzip.compress(b"<html>pie</html>"))
    if jpg:
        (d / f"{h}.jpg").write_bytes(b"\xff\xd8jpeg-bytes")
    return h


def test_upload_verifies_marks_and_deletes(tmp_path):
    conn, staging, up = make(tmp_path)
    h = stage_fetched(conn, staging)
    assert up.drain() == {"uploaded": 1, "failed": 0}
    row = conn.execute("SELECT status, gcs_html, gcs_png FROM urls").fetchone()
    assert row["status"] == "uploaded"
    assert row["gcs_html"] == f"raw/example.com/{h}.html.gz"
    assert row["gcs_png"] == f"raw/example.com/{h}.jpg"
    # both objects in the backend, both local files deleted
    assert set(up.backend.store) == {row["gcs_html"], row["gcs_png"]}
    assert not (staging / "example.com" / f"{h}.html.gz").exists()
    assert not (staging / "example.com" / f"{h}.jpg").exists()


def test_crc_mismatch_keeps_local_and_status(tmp_path):
    conn, staging, up = make(tmp_path)
    h = stage_fetched(conn, staging)
    up.backend.tamper = True
    assert up.drain() == {"uploaded": 0, "failed": 1}
    row = conn.execute("SELECT status FROM urls").fetchone()
    assert row["status"] == "fetched"                       # not marked uploaded
    assert (staging / "example.com" / f"{h}.html.gz").exists()   # local NOT deleted
    assert conn.execute(
        "SELECT count(*) FROM events WHERE kind='upload_crc_mismatch'"
    ).fetchone()[0] == 1


def test_html_only_when_no_screenshot(tmp_path):
    conn, staging, up = make(tmp_path)
    stage_fetched(conn, staging, jpg=False)
    up.drain()
    row = conn.execute("SELECT status, gcs_png FROM urls").fetchone()
    assert row["status"] == "uploaded" and row["gcs_png"] is None


def test_missing_staged_file_is_skipped(tmp_path):
    conn, staging, up = make(tmp_path)
    # a 'fetched' row whose staged file never existed / was lost
    c = "https://example.com/recipes/ghost"
    h = url_hash(c)
    db.insert_url_if_new(conn, h, "example.com", c, c, "sitemap")
    conn.execute("UPDATE urls SET status='fetched' WHERE url_hash=?", (h,))
    conn.commit()
    assert up.drain() == {"uploaded": 0, "failed": 1}
    assert conn.execute("SELECT status FROM urls").fetchone()[0] == "fetched"
    assert conn.execute(
        "SELECT count(*) FROM events WHERE kind='upload_missing_staged'"
    ).fetchone()[0] == 1


def test_drain_batch_uploads_all(tmp_path):
    conn, staging, up = make(tmp_path)
    for i in range(5):
        stage_fetched(conn, staging, path=f"/recipes/dish-{i}-of-many")
    assert up.drain()["uploaded"] == 5
    assert conn.execute("SELECT count(*) FROM urls WHERE status='uploaded'").fetchone()[0] == 5


def test_backpressure_pauses_then_resumes(tmp_path):
    conn, staging, up = make(tmp_path, cap_gb=1e-12)   # any staged byte exceeds cap
    conn.execute("INSERT INTO domains(domain, status) VALUES ('example.com','crawling')")
    conn.commit()
    stage_fetched(conn, staging)
    # over cap → crawling domain paused (backpressure fires)
    assert up.enforce_backpressure() == "paused"
    assert conn.execute("SELECT status FROM domains").fetchone()[0] == "paused"
    assert conn.execute(
        "SELECT count(*) FROM events WHERE kind='backpressure_pause'"
    ).fetchone()[0] == 1
    # drain empties staging → the backpressure-paused domain auto-resumes
    up.drain()
    assert up.enforce_backpressure() == "resumed"
    assert conn.execute("SELECT status FROM domains").fetchone()[0] == "crawling"


def test_backpressure_does_not_resume_challenge_pause(tmp_path):
    conn, staging, up = make(tmp_path, cap_gb=20.0)
    conn.execute("INSERT INTO domains(domain, status) VALUES ('example.com','paused')")
    db.log_event(conn, "auto_pause_challenge_rate", "example.com", "30/30")
    conn.commit()
    # staging empty, under cap — but this domain was paused for challenges, not backpressure
    assert up.enforce_backpressure() is None
    assert conn.execute("SELECT status FROM domains").fetchone()[0] == "paused"


def test_snapshot_db_uploads_verified(tmp_path):
    conn, staging, up = make(tmp_path)
    name = up.snapshot_db(str(tmp_path / "c.db"))
    assert name.startswith("state-snapshots/crawl-") and name.endswith(".db")
    assert name in up.backend.store


class _ServerSideBackend:
    """A backend that validates during upload, as GCS does with checksum='crc32c'."""
    server_side_checksum = True

    def __init__(self, corrupt=None):
        self.store: dict[str, bytes] = {}
        self.reload_calls = 0
        self.corrupt = corrupt or set()

    def upload(self, name, data, content_type):
        if any(c in name for c in self.corrupt):
            raise RuntimeError("DataCorruption: checksum mismatch")   # what GCS raises
        self.store[name] = data

    def remote_crc32c(self, name):
        self.reload_calls += 1                                        # must never happen
        return crc32c_b64(self.store[name])

    def delete(self, name):
        self.store.pop(name, None)


def make_ss(tmp_path, corrupt=None):
    conn = db.init_crawl(tmp_path / "c.db")
    staging = tmp_path / "staging"
    up = Uploader(conn, staging, _ServerSideBackend(corrupt), raw_prefix="raw",
                  snapshot_prefix="state-snapshots", cap_gb=20.0, batch_files=500)
    return conn, staging, up


def test_server_side_checksum_skips_the_readback(tmp_path):
    """Def-33: the read-back was a second network round trip per file and half the
    upload cost — ~5 files/s, which throttled fetching through backpressure."""
    conn, staging, up = make_ss(tmp_path)
    stage_fetched(conn, staging)
    assert up.drain()["uploaded"] == 1
    assert up.backend.reload_calls == 0               # no verification round trip
    assert len(up.backend.store) == 2                 # html + jpg


def test_server_side_rejection_leaves_staging_intact(tmp_path):
    """A rejected upload must not mark the row uploaded or delete the local copy."""
    conn, staging, up = make_ss(tmp_path, corrupt={".html.gz"})
    h = stage_fetched(conn, staging)
    assert up.drain() == {"uploaded": 0, "failed": 1}
    assert (staging / "example.com" / f"{h}.html.gz").exists()
    assert conn.execute("SELECT status FROM urls").fetchone()["status"] == "fetched"


def test_drain_uploads_concurrently_with_db_writes_on_one_thread(tmp_path):
    """Def-33: the network half runs in a pool; DB writes and unlinks stay on the
    caller's thread, since the SQLite connection is not shared across threads."""
    import threading
    conn, staging, up = make_ss(tmp_path)
    up.upload_workers = 8
    for i in range(24):
        stage_fetched(conn, staging, path=f"/recipes/pie-{i}")

    seen, real = set(), up._transfer

    def spy(row):
        seen.add(threading.get_ident())
        return real(row)
    up._transfer = spy

    assert up.drain()["uploaded"] == 24
    assert len(seen) > 1, "transfers did not run concurrently"
    assert conn.execute("SELECT COUNT(*) FROM urls WHERE status='uploaded'").fetchone()[0] == 24
    assert len(list((staging / "example.com").iterdir())) == 0


def test_def40_one_storage_client_per_thread_then_close(monkeypatch):
    """Def-40: one shared Client leaked sockets across the upload pool."""
    import threading
    from crawl import a7_upload as mod

    created = []

    class FakeClient:
        def __init__(self):
            created.append(self)
            self.closed = False

        def bucket(self, _name):
            return self

        def blob(self, _name):
            return self

        def upload_from_string(self, *a, **k):
            pass

        def close(self):
            self.closed = True

    monkeypatch.setattr(mod, "_new_storage_client", lambda _key: FakeClient())
    n = 8
    backend = mod.GCSBackend("bucket", "key.json", max_clients=n)
    held = [None] * n
    all_holding = threading.Barrier(n)

    def worker(i):
        held[i] = backend._borrow()
        all_holding.wait()
        backend._release(held[i])

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(created) == n
    for _ in range(n * 2):
        backend.upload("raw/y.html.gz", b"data", "application/gzip")
    assert len(created) == n
    backend.close()
    assert all(c.closed for c in created)


def test_def40_clients_reused_across_two_drains(monkeypatch, tmp_path):
    """Def-40 remainder: a new ThreadPoolExecutor each drain() used to create
    new storage.Client objects because threading.local was empty on new
    threads, and close() after every tick leaked sockets. The backend now
    holds a bounded pool for its lifetime."""
    from crawl import a7_upload as mod

    created = []

    class FakeClient:
        def __init__(self):
            created.append(self)
            self.closed = False

        def bucket(self, _name):
            return self

        def blob(self, _name):
            return self

        def upload_from_string(self, *a, **k):
            pass

        def close(self):
            self.closed = True

    monkeypatch.setattr(mod, "_new_storage_client", lambda _key: FakeClient())
    backend = mod.GCSBackend("bucket", "key.json", max_clients=4)
    conn = db.init_crawl(tmp_path / "c.db")
    staging = tmp_path / "staging"
    up = Uploader(
        conn, staging, backend, raw_prefix="raw",
        snapshot_prefix="state-snapshots", cap_gb=20.0, batch_files=500,
        upload_workers=4)
    for i in range(8):
        stage_fetched(conn, staging, path=f"/recipes/a-{i}")
    assert up.drain()["uploaded"] == 8
    n_after_first = len(created)
    assert 1 <= n_after_first <= 4
    for i in range(8):
        stage_fetched(conn, staging, path=f"/recipes/b-{i}")
    assert up.drain()["uploaded"] == 8
    assert len(created) == n_after_first
    backend.close()
    assert all(c.closed for c in created)


def test_mirror_receives_uploaded_file(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    h = stage_fetched(conn, staging, jpg=False)
    original = (staging / "example.com" / f"{h}.html.gz").read_bytes()
    assert up.drain() == {"uploaded": 1, "failed": 0}
    dest = mirror / "raw" / "example.com" / f"{h}.html.gz"
    assert dest.read_bytes() == original
    assert not (staging / "example.com" / f"{h}.html.gz").exists()
    assert conn.execute("SELECT status FROM urls").fetchone()[0] == "uploaded"


def test_mirror_receives_jpg_too(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    h = stage_fetched(conn, staging, jpg=True)
    jpg_bytes = (staging / "example.com" / f"{h}.jpg").read_bytes()
    up.drain()
    dest = mirror / "raw" / "example.com" / f"{h}.jpg"
    assert dest.read_bytes() == jpg_bytes
    assert not (staging / "example.com" / f"{h}.jpg").exists()


def test_mirror_path_matches_gcs_object_name(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    stage_fetched(conn, staging)
    up.drain()
    row = conn.execute("SELECT gcs_html FROM urls").fetchone()
    assert (mirror / row["gcs_html"]).exists()


def test_mirror_unset_deletes_as_before(tmp_path):
    conn, staging, up = make(tmp_path)
    h = stage_fetched(conn, staging)
    extra = tmp_path / "elsewhere"
    extra.mkdir()
    up.drain()
    assert not (staging / "example.com" / f"{h}.html.gz").exists()
    assert not (staging / "example.com" / f"{h}.jpg").exists()
    assert list(extra.iterdir()) == []


def test_crc_mismatch_writes_nothing_to_mirror(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    h = stage_fetched(conn, staging)
    up.backend.tamper = True
    assert up.drain() == {"uploaded": 0, "failed": 1}
    assert not any(p.is_file() for p in mirror.rglob("*"))
    assert (staging / "example.com" / f"{h}.html.gz").exists()
    assert conn.execute("SELECT status FROM urls").fetchone()[0] == "fetched"


def test_missing_staged_file_writes_nothing_to_mirror(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    c = "https://example.com/recipes/ghost"
    h = url_hash(c)
    db.insert_url_if_new(conn, h, "example.com", c, c, "sitemap")
    conn.execute("UPDATE urls SET status='fetched' WHERE url_hash=?", (h,))
    conn.commit()
    assert up.drain() == {"uploaded": 0, "failed": 1}
    assert not any(p.is_file() for p in mirror.rglob("*"))


def test_mirror_write_failure_does_not_fail_upload(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    h = stage_fetched(conn, staging, jpg=False)
    os.chmod(mirror, 0o500)
    try:
        assert up.drain() == {"uploaded": 1, "failed": 0}
        assert conn.execute("SELECT status FROM urls").fetchone()[0] == "uploaded"
        assert not (staging / "example.com" / f"{h}.html.gz").exists()
        assert conn.execute(
            "SELECT count(*) FROM events WHERE kind='mirror_write_failed'"
        ).fetchone()[0] == 1
        assert not any(p.is_file() for p in mirror.rglob("*"))
    finally:
        os.chmod(mirror, stat.S_IRWXU)


def test_mirror_failure_logs_once_per_drain(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    for i in range(5):
        stage_fetched(conn, staging, path=f"/recipes/dish-{i}", jpg=False)
    os.chmod(mirror, 0o500)
    try:
        assert up.drain() == {"uploaded": 5, "failed": 0}
        assert conn.execute(
            "SELECT count(*) FROM events WHERE kind='mirror_write_failed'"
        ).fetchone()[0] == 1
    finally:
        os.chmod(mirror, stat.S_IRWXU)


def test_cross_filesystem_move_falls_back_to_copy(tmp_path, monkeypatch):
    import crawl.a7_upload as mod
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    h = stage_fetched(conn, staging, jpg=False)
    real_replace = os.replace
    calls = {"n": 0}

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError(errno.EXDEV, "cross-device")
        return real_replace(src, dst)

    monkeypatch.setattr(mod.os, "replace", flaky)
    assert up.drain() == {"uploaded": 1, "failed": 0}
    dest = mirror / "raw" / "example.com" / f"{h}.html.gz"
    assert dest.exists()
    assert not (staging / "example.com" / f"{h}.html.gz").exists()
    leftovers = list(mirror.rglob("*.tmp"))
    assert leftovers == []


def test_validate_rejects_mirror_inside_staging(tmp_path):
    from crawl.a7_upload import validate_mirror_root
    staging = tmp_path / "staging"
    staging.mkdir()
    nested = staging / "mirror"
    nested.mkdir()
    cfg = {"paths": {"staging_dir": str(staging), "mirror_dir": str(nested)}}
    reason = validate_mirror_root(cfg)
    assert reason is not None
    assert str(staging.resolve()) in reason
    assert str(nested.resolve()) in reason


def test_validate_rejects_missing_root(tmp_path):
    from crawl.a7_upload import validate_mirror_root
    cfg = {"paths": {
        "staging_dir": str(tmp_path / "staging"),
        "mirror_dir": str(tmp_path / "absent"),
    }}
    reason = validate_mirror_root(cfg)
    assert reason is not None
    assert "does not exist" in reason


def test_validate_accepts_unset():
    from crawl.a7_upload import validate_mirror_root
    assert validate_mirror_root({"paths": {}}) is None
    assert validate_mirror_root({"paths": {"mirror_dir": None}}) is None
    assert validate_mirror_root({"paths": {"mirror_dir": ""}}) is None


def test_build_uploader_does_not_raise_on_bad_mirror(tmp_path, monkeypatch):
    from crawl import a7_upload as mod
    conn = db.init_crawl(tmp_path / "c.db")
    nested = tmp_path / "staging" / "nested"
    cfg = {
        "paths": {
            "staging_dir": str(tmp_path / "staging"),
            "mirror_dir": str(nested),
        },
        "gcs": {
            "bucket": "b",
            "key_file": "secrets/gcs-key.json",
            "raw_prefix": "raw",
            "state_snapshot_prefix": "state-snapshots",
        },
        "staging": {"upload_workers": 1, "cap_gb": 20, "upload_batch_files": 500},
    }
    monkeypatch.setattr(mod, "load_config", lambda: cfg)
    up = mod.build_uploader(conn)
    assert up.mirror is not None


def test_last_mirrored_counts_urls_not_files(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    stage_fetched(conn, staging, jpg=True)
    up.drain()
    assert up.last_mirrored == 1


def test_last_mirrored_leaves_drain_dict_unchanged(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    stage_fetched(conn, staging)
    assert up.drain() == {"uploaded": 1, "failed": 0}


def test_missing_root_logs_once_and_skips_attempts(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    conn, staging, up = make(tmp_path, mirror=mirror)
    for i in range(5):
        stage_fetched(conn, staging, path=f"/recipes/dish-{i}", jpg=False)
    mirror.rmdir()
    puts = {"n": 0}
    real_put = up._mirror_put

    def spy(src, object_name):
        puts["n"] += 1
        return real_put(src, object_name)

    up._mirror_put = spy
    assert up.drain() == {"uploaded": 5, "failed": 0}
    assert puts["n"] == 0
    assert conn.execute(
        "SELECT count(*) FROM events WHERE kind='mirror_root_missing'"
    ).fetchone()[0] == 1
    assert conn.execute(
        "SELECT count(*) FROM events WHERE kind='mirror_write_failed'"
    ).fetchone()[0] == 0
    assert up.last_mirrored == 0
    leftover = list((staging / "example.com").glob("*"))
    assert leftover == []


def test_orchestrate_main_unaffected_when_mirror_unset():
    from crawl.a7_upload import validate_mirror_root
    from common.config import load as load_config
    assert validate_mirror_root(load_config()) is None

