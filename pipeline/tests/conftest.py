"""Fixtures: a temp `crawl-new`-shaped SQLite file built with the production schema (common.db.CRAWL_SCHEMA).

Tests marked `network` load real pages; they are skipped unless `--run-network` is given.
"""
from __future__ import annotations

import pathlib

import pytest

from common import db
from crawl.canonicalize import url_hash

FIXTURES = pathlib.Path(__file__).resolve().parents[2] / "tests/fixtures"
RECIPE_HTML = (FIXTURES / "static_recipe.html").read_text()
NOT_RECIPE_HTML = (FIXTURES / "shop.html").read_text()


def pytest_addoption(parser):
    parser.addoption("--run-network", action="store_true", default=False,
                     help="run tests marked network (they load live pages)")


def pytest_configure(config):
    config.addinivalue_line("markers", "network: loads live pages; skipped without --run-network")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-network"):
        return
    skip = pytest.mark.skip(reason="network test: pass --run-network")
    for item in items:
        if "network" in item.keywords:
            item.add_marker(skip)


class Fixture:
    """Builder for a small crawl-new DB."""

    def __init__(self, path: pathlib.Path):
        self.path = path
        self.conn = db.init_crawl(path)
        self._ts = 0

    def domain(self, name, status="crawling", tier="T1"):
        self.conn.execute("INSERT INTO domains(domain, status, fetch_tier) VALUES (?,?,?)", (name, status, tier))
        self.conn.commit()
        return self

    def urls(self, domain, n, status="pending", attempts=0, prefix="p"):
        for i in range(n):
            url = f"https://{domain}/{prefix}{i}"
            self.conn.execute(
                "INSERT INTO urls(url_hash, domain, url, canonical_url, discovered_via, status, attempts)"
                " VALUES (?,?,?,?,?,?,?)", (url_hash(url), domain, url, url, "new:s2", status, attempts))
        self.conn.commit()
        return self

    def event(self, domain, kind, detail=""):
        self._ts += 1
        self.conn.execute("INSERT INTO events(ts, domain, kind, detail) VALUES (?,?,?,?)",
                          (f"2026-12-05T00:00:{self._ts:02d}+00:00", domain, kind, detail))
        self.conn.commit()
        return self

    def status(self, domain):
        r = self.conn.execute("SELECT status, fetch_tier FROM domains WHERE domain=?", (domain,)).fetchone()
        return (r["status"], r["fetch_tier"])

    def url_counts(self, domain):
        return {r[0]: r[1] for r in self.conn.execute(
            "SELECT status, COUNT(*) FROM urls WHERE domain=? GROUP BY status", (domain,))}

    def events(self, kind):
        return [r[0] for r in self.conn.execute("SELECT domain FROM events WHERE kind=? ORDER BY rowid", (kind,))]


@pytest.fixture
def fx(tmp_path):
    f = Fixture(tmp_path / "crawl-new.db")
    yield f
    f.conn.close()


@pytest.fixture(autouse=True)
def no_production_phase4(tmp_path, monkeypatch):
    """No test reads state/phase4.db: S.PHASE4 points at a file that does not exist (`to register n/a`).
    Ship 2 tests that need it pass phase4_path explicitly."""
    from pipeline import states as S
    monkeypatch.setattr(S, "PHASE4", tmp_path / "no-phase4.db")


@pytest.fixture(autouse=True)
def no_production_yield(tmp_path, monkeypatch):
    """No test appends to reports/phase4/capture-yield-v2.csv: pipeline.plain.YIELD_CSV points at a temp file."""
    from pipeline import plain
    monkeypatch.setattr(plain, "YIELD_CSV", tmp_path / "capture-yield-v2.csv")


@pytest.fixture(autouse=True)
def pipeline_settings_sandbox(tmp_path, monkeypatch):
    """Ship 5f, 5g: no test writes pipeline/settings.json, phase4/cc-headless/loop/pace.json, the loops' output
    files or reports/phase4/pipeline-templates.log, and none runs `claude -p /usage`: they live in tmp_path, the
    week % reads as unavailable."""
    from pipeline import settings as psettings
    d = tmp_path / "settings-sandbox"
    d.mkdir()
    monkeypatch.setattr(psettings, "PATH", d / "settings.json")
    monkeypatch.setattr(psettings, "PACE", d / "pace.json")
    monkeypatch.setattr(psettings, "read_week_pct", lambda *a, **k: None)
    # Ship 5g: the template lane's log, child output files and cc_loop state.json read are temp files too
    from pipeline import templates as ptpl
    from pipeline import templates_cmd as ptc
    monkeypatch.setattr(ptpl, "LOGS", {"apply": d / "remeasure-stdout.txt", "learn": d / "stdout.txt"})   # v14b #621
    monkeypatch.setattr(ptc, "LOG", d / "pipeline-templates.log")
    monkeypatch.setattr(ptc, "STATE", d / "state.json")
    return d
