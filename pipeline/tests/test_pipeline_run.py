"""Ship 1 part E: `pipeline run` end to end on a fixture DB, render injected (no Chrome, no network)."""
import asyncio
import csv

import pytest

from crawl.fetch import FetchResult
from crawl.politeness import PolitenessScheduler
from pipeline import run as pr
from pipeline import states as S
from pipeline.tests.conftest import NOT_RECIPE_HTML, RECIPE_HTML


def render_fn(bad_hosts=(), check_hosts=()):
    calls = []

    async def render(url):
        calls.append(url)
        if any(h in url for h in check_hosts):
            return FetchResult(url=url, tier="headless", outcome="error", http_status=403,
                               error="challenge_page: Just a moment...")
        html = NOT_RECIPE_HTML if any(h in url for h in bad_hosts) else RECIPE_HTML
        return FetchResult(url=url, tier="headless", outcome="ok", http_status=200, final_url=url, html=html)
    render.calls = calls
    return render


def go(fx, tmp_path, render, **kw):
    args = dict(hours=1, render=render, concurrency=2, status_every=3600, log_path=tmp_path / "status.log",
                classify_csv=tmp_path / "classify.csv", staging=tmp_path / "staging",
                sched=PolitenessScheduler(default_delay=0.0, max_delay=0.0, min_delay=0.0, speedup_after_ok=50),
                reject_log=tmp_path / "rejects.csv")
    args.update(kw)
    return asyncio.run(pr.run_ship1(str(fx.path), **args))


def _build(fx):
    fx.domain("open.com", "paused").urls("open.com", 12).event("open.com", S.EV_CHALLENGE)
    fx.domain("shut.com", "paused").urls("shut.com", 8).event("shut.com", S.EV_CHALLENGE)
    fx.domain("slow.com", "paused").urls("slow.com", 5).event("slow.com", S.EV_THROTTLE)
    fx.domain("plain.com", "crawling").urls("plain.com", 4)


def test_end_to_end(fx, tmp_path):
    _build(fx)
    render = render_fn(bad_hosts=("shut.com",))
    out = go(fx, tmp_path, render)
    assert out["moved"] == 2 and out["pass"] == 1 and out["fail"] == 1
    assert out["stop"] == "nothing waiting"
    assert fx.status("open.com") == ("crawling", S.TIER_HEADLESS)
    assert fx.url_counts("open.com") == {"fetched": 12}
    assert fx.status("shut.com") == (S.NEEDS_PO, "T1")
    assert fx.url_counts("shut.com") == {"pending": 8}
    assert fx.status("slow.com") == ("paused", "T1")
    assert fx.url_counts("plain.com") == {"pending": 4}          # plain sites are not Ship 1's
    assert not any("plain.com" in u or "slow.com" in u for u in render.calls)
    log = (tmp_path / "status.log").read_text()
    assert "migrate: 2 site(s)" in log and "needs_po 1 sites / 8 pending" in log
    assert "fetch.upload_new" in log
    rows = {r["domain"]: r["verdict"] for r in csv.DictReader((tmp_path / "classify.csv").open())}
    assert rows == {"open.com": "pass", "shut.com": "fail"}


def test_rerun_continues_and_is_quiet(fx, tmp_path):
    _build(fx)
    go(fx, tmp_path, render_fn(bad_hosts=("shut.com",)))
    render = render_fn()
    out = go(fx, tmp_path, render)
    assert out["moved"] == 0 and out["pages"] == 0 and render.calls == []
    assert out["stop"] == "nothing waiting"


def test_hours_zero_stops_before_work(fx, tmp_path):
    _build(fx)
    render = render_fn()
    out = go(fx, tmp_path, render, hours=0)
    assert render.calls == [] and out["stop"].startswith("--hours")
    assert fx.status("open.com")[0] == S.NEEDS_HEADLESS                 # migrate still ran


def test_disk_floor_stops(fx, tmp_path):
    _build(fx)
    out = go(fx, tmp_path, render_fn(), free_gb=lambda: 1.0)
    assert out["stop"].startswith("free disk")
    assert fx.url_counts("open.com") == {"pending": 12}


def test_headless_site_blocked_mid_download_goes_to_po(fx, tmp_path):
    fx.domain("cf.com", "crawling", S.TIER_HEADLESS).urls("cf.com", 30)
    out = go(fx, tmp_path, render_fn(check_hosts=("cf.com",)))
    assert fx.status("cf.com")[0] == S.NEEDS_PO
    assert out["stop"] == "nothing waiting"


def test_status_line(fx):
    _build(fx)
    fx.domain("h.com", "crawling", S.TIER_HEADLESS).urls("h.com", 3).urls("h.com", 2, status="fetched", prefix="f")
    line = pr.status_line(fx.conn)
    assert "needs_headless 0 sites" in line
    assert "headless 1 sites / 3 pending" in line
    assert "paused 3 sites / 25 pending" in line
    assert "to upload 2" in line


def test_lock_refuses_second_run(fx):
    with pr.run_lock(fx.path):
        with pytest.raises(SystemExit):
            with pr.run_lock(fx.path):
                pass
    with pr.run_lock(fx.path):      # released
        pass
