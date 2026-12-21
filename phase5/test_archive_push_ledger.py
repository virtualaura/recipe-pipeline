"""phase5/archive_push_ledger.py on fixture DBs."""
import sqlite3

import pytest

from phase5 import push_supabase as ps
from phase5.archive_push_ledger import archive


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "p5.db"
    db = sqlite3.connect(p)
    ps.record(db, [{"url": "u1", "outcome": "inserted", "error": ""}, {"url": "u2", "outcome": "rejected", "error": "x"}], "t")
    db.close()
    return p


def rows(p, t):
    return sqlite3.connect(p).execute(f"SELECT * FROM {t}").fetchall()


def test_dry_run_changes_nothing(path):
    assert archive(path, "s") == {"pushed": 1, "push_dead": 1}
    assert len(rows(path, "pushed")) == 1
    assert not rows(path, "sqlite_master WHERE name LIKE '%archive%'")


def test_real_moves_the_rows(path):
    before = rows(path, "pushed"), rows(path, "push_dead")
    archive(path, "s", real=True)
    assert (rows(path, "pushed_archive_s"), rows(path, "push_dead_archive_s")) == before
    assert rows(path, "pushed") == [] and rows(path, "push_dead") == []


def test_second_run_same_stamp_stops_and_keeps_rows(path):
    archive(path, "s", real=True)
    ps.record(sqlite3.connect(path), [{"url": "u3", "outcome": "inserted", "error": ""}], "t")
    with pytest.raises(SystemExit):
        archive(path, "s", real=True)
    assert len(rows(path, "pushed")) == 1 and rows(path, "pushed_archive_s")[0][0] == "u1"
