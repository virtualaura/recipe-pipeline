"""Ship 2: status line `to register`, `to PO review` wording, `--upload` and `--register` (off by default).

No network, no GCS, no production database, no real page scan: the uploader uses an in-memory backend,
the register step a stubbed subprocess runner, and phase4.db is a temp file.
"""
import asyncio
import gzip
import sqlite3
import sys

import pytest

from common import db
from common.config import ROOT
from crawl.a7_upload import Uploader, _tick, crc32c_b64
from crawl.canonicalize import url_hash
from crawl.politeness import PolitenessScheduler
from pipeline import __main__ as cli
from pipeline import register as preg
from pipeline import run as pr
from pipeline import states as S
from pipeline import upload as pup
from pipeline.tests.test_pipeline_run import _build, render_fn


class FakeBackend:
    def __init__(self):
        self.store = {}

    def upload(self, name, data, content_type):
        self.store[name] = data

    def remote_crc32c(self, name):
        return crc32c_b64(self.store[name])


def uploader(conn, staging, cap_gb=20.0):
    return Uploader(conn, staging, FakeBackend(), raw_prefix="new", snapshot_prefix="snap",
                    cap_gb=cap_gb, batch_files=50)


def stage(fx, staging, domain, n, size=100):
    """n fetched rows for `domain` with a staged html.gz each."""
    (staging / domain).mkdir(parents=True, exist_ok=True)
    for i in range(n):
        url = f"https://{domain}/f{i}"
        h = url_hash(url)
        fx.conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, discovered_via, status, fetched_at)"
                        " VALUES (?,?,?,?,?,?,?)", (h, domain, url, url, "new:s2", "fetched", db.utcnow()))
        (staging / domain / f"{h}.html.gz").write_bytes(gzip.compress(b"x" * size))
    fx.conn.commit()


def phase4(tmp_path, urls=()):
    path = tmp_path / "phase4.db"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE IF NOT EXISTS page (url TEXT, store TEXT, PRIMARY KEY (url, store))")
    c.executemany("INSERT INTO page VALUES (?, 'new')", [(u,) for u in urls])
    c.commit()
    c.close()
    return path


def uploaded(fx, domain, n, prefix="new"):
    for i in range(n):
        url = f"https://{domain}/u{i}"
        fx.conn.execute("INSERT INTO urls(url_hash, domain, url, canonical_url, discovered_via, status, gcs_html)"
                        " VALUES (?,?,?,?,?,?,?)", (url_hash(url), domain, url, url, "new:s2", "uploaded",
                                                     f"{prefix}/{domain}/{i}.html.gz"))
    fx.conn.commit()


def go(fx, tmp_path, render, **kw):
    args = dict(hours=1, render=render, concurrency=2, status_every=3600, log_path=tmp_path / "status.log",
                classify_csv=tmp_path / "classify.csv", staging=tmp_path / "staging",
                sched=PolitenessScheduler(default_delay=0.0, max_delay=0.0, min_delay=0.0, speedup_after_ok=50),
                reject_log=tmp_path / "rejects.csv")
    args.update(kw)
    return asyncio.run(pr.run_ship1(str(fx.path), **args))


# --- A. status line and wording ---------------------------------------------------------------------

def test_to_register_na_without_phase4(fx):
    assert "to register n/a" in pr.status_line(fx.conn)


def test_to_register_counts_only_new_uploaded_not_in_page(fx, tmp_path):
    uploaded(fx, "a.com", 5)                               # 5 under new/
    uploaded(fx, "raw.com", 3, prefix="raw")               # not new/: never counted
    fx.urls("a.com", 4, status="fetched", prefix="z")     # not uploaded yet
    p4 = phase4(tmp_path, urls=["https://a.com/u0", "https://a.com/u1"])
    assert preg.to_register(fx.path, p4) == 3
    assert "to register 3 ·" in pr.status_line(fx.conn, p4)


def test_to_register_na_when_page_table_missing(fx, tmp_path):
    p4 = tmp_path / "empty.db"
    sqlite3.connect(p4).close()
    assert preg.to_register(fx.path, p4) is None


def test_printed_words_to_po_review_not_fail(fx, tmp_path):
    _build(fx)
    out = go(fx, tmp_path, render_fn(bad_hosts=("shut.com",)))
    assert out["fail"] == 1                                               # key kept for callers
    log = (tmp_path / "status.log").read_text()
    assert "shut.com: to PO review" in log and "shut.com: fail" not in log
    assert "to PO review 1" in log and "'fail'" not in log
    assert fx.events(S.EV_HEADLESS_FAIL) == ["shut.com"]                  # event kind unchanged
    assert "verdict" in (tmp_path / "classify.csv").read_text()
    assert ",fail," in (tmp_path / "classify.csv").read_text()           # CSV value unchanged


# --- defaults: Ship 5 (Amendment 1 item 1) turns upload and register on in the command --------------
# run_ship1 called without them still does what Ship 1 does (next test).

def test_flags_on_by_default_no_flags_switch_off():
    a = cli.build_parser().parse_args(["run", "--hours", "1"])
    assert a.upload is True and a.register is True and a.census_workers is None
    a = cli.build_parser().parse_args(["run", "--hours", "1", "--upload", "--register", "--census-workers", "4"])
    assert a.upload and a.register and a.census_workers == 4
    a = cli.build_parser().parse_args(["run", "--hours", "1", "--no-upload", "--no-register"])
    assert a.upload is False and a.register is False


def test_no_flag_run_starts_no_upload_and_no_register(fx, tmp_path):
    _build(fx)

    def boom(*a, **k):
        raise AssertionError("Ship 2 step started without its flag")
    out = go(fx, tmp_path, render_fn(bad_hosts=("shut.com",)), make_uploader=boom, register_runner=boom,
             phase4_path=phase4(tmp_path))
    assert (out["moved"], out["pass"], out["fail"], out["stop"]) == (2, 1, 1, "nothing waiting")
    assert "uploaded" not in out and "registers" not in out
    assert fx.url_counts("open.com") == {"fetched": 12}                  # left for fetch.upload_new
    assert fx.events(S.EV_UPLOAD) == [] and fx.events(S.EV_REGISTER) == []
    log = (tmp_path / "status.log").read_text()
    assert "not started here: upload" in log and "markup_census --add-new" in log


# --- B. upload --------------------------------------------------------------------------------------

def test_run_with_upload_uploads_what_it_fetched(fx, tmp_path):
    _build(fx)
    made = []

    def make(conn):
        made.append(uploader(conn, tmp_path / "staging"))
        return made[0]
    out = go(fx, tmp_path, render_fn(bad_hosts=("shut.com",)), upload=True, make_uploader=make)
    assert out["uploaded"] == 12 and out["upload_failed"] == 0
    assert fx.url_counts("open.com") == {"uploaded": 12}
    assert all(k.startswith("new/open.com/") for k in made[0].backend.store)
    assert len(fx.events(S.EV_UPLOAD)) >= 1        # Ship 5c: one per 50 rows, and when the upload goes idle
    log = (tmp_path / "status.log").read_text()
    assert "ship2: upload" in log and "uploaded 12" in log
    assert "not started here: upload" not in log


def test_drain_retries_a_locked_db_then_goes_on(fx):
    replies = iter([{"locked": True}, {"locked": True}, {"uploaded": 5, "failed": 0}, {"uploaded": 0, "failed": 0}])
    slept = []
    out = pup.drain(object(), fx.conn, tick=lambda up: next(replies), sleep=slept.append, log=lambda m: None)
    assert out["uploaded"] == 5 and out["locked"] == 2 and slept == [pup.LOCK_WAIT_S] * 2
    assert fx.events(S.EV_UPLOAD) == [None]


def test_drain_gives_up_after_max_locked_and_keeps_rows(fx):
    lines = []
    out = pup.drain(object(), fx.conn, tick=lambda up: {"locked": True}, sleep=lambda s: None,
                    log=lines.append, max_locked=3)
    assert out["locked"] == 3 and out["uploaded"] == 0
    assert any("left for the next cycle" in m for m in lines)


def test_two_writers_real_lock(fx, tmp_path):
    """A second connection holds the write lock (a manual fetch.upload_new or pipeline po); the drain waits."""
    staging = tmp_path / "staging"
    fx.domain("h.com", "crawling", S.TIER_HEADLESS)
    stage(fx, staging, "h.com", 3)
    mine = db.init_crawl(fx.path)
    mine.execute("PRAGMA busy_timeout=0")
    other = sqlite3.connect(fx.path, isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    other.execute("UPDATE domains SET notes='x' WHERE domain='h.com'")
    waits = []

    def release(s):
        waits.append(s)
        if other.in_transaction:
            other.execute("COMMIT")
    out = pup.drain(uploader(mine, staging), mine, sleep=release, log=lambda m: None)
    assert out["locked"] >= 1 and waits
    assert out["uploaded"] == 3
    assert fx.url_counts("h.com") == {"uploaded": 3}
    other.close()
    mine.close()


def test_brake_pauses_headless_sites_and_resumes_them_tier_kept(fx, tmp_path):
    staging = tmp_path / "staging"
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 2)
    fx.domain("t.com", "crawling", "T1").urls("t.com", 2)
    (staging / "keep").mkdir(parents=True)
    (staging / "keep" / "big.bin").write_bytes(b"x" * 2000)        # staged bytes the drain does not remove
    up = uploader(fx.conn, staging, cap_gb=1e-6)                   # 1,000 bytes
    pup.drain(up, fx.conn, log=lambda m: None)
    assert fx.status("h.com") == ("paused", S.TIER_HEADLESS)
    assert fx.status("t.com") == ("paused", "T1")
    assert set(fx.events("backpressure_pause")) == {"h.com", "t.com"}
    (staging / "keep" / "big.bin").unlink()
    pup.drain(up, fx.conn, log=lambda m: None)
    assert fx.status("h.com") == ("crawling", S.TIER_HEADLESS)
    assert fx.status("t.com") == ("crawling", "T1")


def test_upload_uses_real_tick_and_new_prefix(fx, tmp_path):
    staging = tmp_path / "staging"
    stage(fx, staging, "n.com", 2)
    up = uploader(fx.conn, staging)
    s = _tick(up)
    assert s["uploaded"] == 2
    assert sorted(r[0][:6] for r in fx.conn.execute("SELECT gcs_html FROM urls")) == ["new/n.", "new/n."]


# --- C. register ------------------------------------------------------------------------------------

class Runner:
    def __init__(self, rc=0):
        self.calls, self.rc = [], rc

    def __call__(self, cmd, cwd=None):
        self.calls.append((cmd, cwd))

        class R:
            returncode = self.rc
        return R()


def test_register_command_line():
    assert preg.command() == [sys.executable, "-m", "phase4.markup_census", "--add-new"]
    assert preg.command(4)[-2:] == ["--workers", "4"]


def test_register_runs_only_when_something_to_register(fx, tmp_path):
    r = Runner()
    out = preg.run(fx.conn, fx.path, phase4_path=phase4(tmp_path), runner=r, log=lambda m: None)
    assert out["ran"] is False and r.calls == []
    out = preg.run(fx.conn, fx.path, phase4_path=tmp_path / "absent.db", runner=r, log=lambda m: None)
    assert out["ran"] is False and out["to_register"] is None and r.calls == []
    uploaded(fx, "a.com", 2)
    out = preg.run(fx.conn, fx.path, workers=4, phase4_path=phase4(tmp_path), runner=r, log=lambda m: None)
    assert out["ran"] and r.calls == [([sys.executable, "-m", "phase4.markup_census", "--add-new",
                                         "--workers", "4"], str(ROOT))]
    assert fx.events(S.EV_REGISTER) == [None]


def test_register_nonzero_exit_is_logged_not_raised(fx, tmp_path):
    uploaded(fx, "a.com", 1)
    lines = []
    out = preg.run(fx.conn, fx.path, phase4_path=phase4(tmp_path), runner=Runner(rc=1), log=lines.append)
    assert out["rc"] == 1 and any("exit 1" in m for m in lines)


def test_run_with_register_scans_at_the_end(fx, tmp_path):
    _build(fx)
    uploaded(fx, "old.com", 3)
    r = Runner()
    out = go(fx, tmp_path, render_fn(bad_hosts=("shut.com",)), register=True, register_runner=r,
             census_workers=2, phase4_path=phase4(tmp_path))
    # Ship 5b: startup recover scans the 3 uploaded pages first; one cycle (< EVERY), then the end
    assert out["registers"] == 2 and len(r.calls) == 2
    assert r.calls[0][0][-2:] == ["--workers", "2"]
    log = (tmp_path / "status.log").read_text()
    assert "to register 3" in log and "register runs 2" in log and "recover: register 3" in log


def test_register_every_third_cycle(fx, tmp_path, monkeypatch):
    """Cycles counted by the run; the register step runs on cycles 3, 6, ... and once at the end."""
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 1)
    uploaded(fx, "old.com", 1)
    cycles = {"n": 0}

    async def fake_fetch(conn, render, **kw):
        cycles["n"] += 1
        return {"pages": 1, "browser_closed": False}
    monkeypatch.setattr(pr.pf, "fetch_headless", fake_fetch)
    monkeypatch.setattr(pr.pf, "sites_with_work", lambda conn: cycles["n"] < 7)
    r = Runner()
    out = go(fx, tmp_path, render_fn(), register=True, register_runner=r, phase4_path=phase4(tmp_path))
    assert out["cycles"] == 7
    assert len(r.calls) == 4                                             # Ship 5b recover, cycles 3, 6, the end


@pytest.mark.parametrize("flags", [[], ["--no-upload"], ["--no-register"]])
def test_cli_passes_flags(monkeypatch, flags):
    seen = {}

    def fake_run(db_path, **kw):
        seen.update(kw)
        return {"stop": "nothing waiting"}
    monkeypatch.setattr(pr, "run", fake_run)
    assert cli.main(["run", "--hours", "1", *flags]) == 0
    assert seen["upload"] is ("--no-upload" not in flags) and seen["register"] is ("--no-register" not in flags)
