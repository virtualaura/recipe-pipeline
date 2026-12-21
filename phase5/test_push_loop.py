"""B66: `push_loop` continues past quarantined rejects; stops on psql failure or an all-reject batch."""
from pathlib import Path

import pytest

from phase5 import push_loop, push_supabase


def summary(**outcomes):
    return {"batch": sum(outcomes.values()), "outcomes": outcomes}


def test_after_batch():
    assert push_loop.after_batch(summary(inserted=2, rejected=1)) is None
    assert push_loop.after_batch(summary(**{"skipped: url already loaded": 3})) is None
    assert "every row" in push_loop.after_batch(summary(rejected=3))
    assert "empty" in push_loop.after_batch(summary())


@pytest.fixture
def loop(monkeypatch):
    """Stub connection and push; the waiting count falls by one per batch."""
    state = {"waiting": [2, 1, 0], "batches": []}
    monkeypatch.setattr(push_supabase, "connection", lambda env: ("u:p@host:5432/db", {}))
    monkeypatch.setattr(push_supabase, "every_domain", lambda: ["x.com"])
    monkeypatch.setattr(push_loop, "waiting_count", lambda target: state["waiting"].pop(0))
    return state


def test_reject_does_not_stop_the_loop(loop, monkeypatch):
    results = [summary(inserted=1, rejected=1), summary(**{"skipped: url already loaded": 1})]
    monkeypatch.setattr(push_supabase, "main", lambda *a: (Path("push-x"), results.pop(0)))
    push_loop.main(10, "SUPABASE_DB_URL", 0)
    assert results == [] and loop["waiting"] == []


def test_all_rejected_batch_stops(loop, monkeypatch):
    monkeypatch.setattr(push_supabase, "main", lambda *a: (Path("push-x"), summary(rejected=2)))
    with pytest.raises(SystemExit, match="every row"):
        push_loop.main(10, "SUPABASE_DB_URL", 0)


def test_psql_failure_stops(loop, monkeypatch):
    def fail(*a):
        raise push_supabase.PsqlFailed("psql failed: boom")
    monkeypatch.setattr(push_supabase, "main", fail)
    with pytest.raises(SystemExit, match="psql failed"):
        push_loop.main(10, "SUPABASE_DB_URL", 0)
