"""Tests for recipe-language/mark_non_en_language.py: the merge of the sources, and write / rollback on a copy.

    venv/bin/python -m pytest -q recipe-language/test_mark_non_en_language.py
"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mark_non_en_language as M  # noqa: E402

STORED = {"u1": ("1", "a.com", "en"), "u2": ("2", "b.com", "en"), "u3": ("3", "c.com", "fr"), "u4": ("4", "d.com", "en")}


def test_one_language_from_every_source_is_a_change():
    ch, cf = M.plan({"u1": {"A": "fr", "C": "fr"}}, STORED)
    assert [r[4] for r in ch] == ["fr"] and cf == []


def test_sources_that_disagree_are_a_conflict_not_a_change():
    ch, cf = M.plan({"u2": {"A": "nl", "C": "de"}}, STORED)
    assert ch == [] and len(cf) == 1


def test_recipes_not_stored_en_or_not_local_are_left_alone():
    ch, cf = M.plan({"u3": {"A": "it"}, "u9": {"A": "it"}}, STORED)
    assert ch == [] and cf == []


def test_write_and_rollback_on_a_copy(tmp_path, monkeypatch):
    db = tmp_path / "p.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE recipes (id TEXT, url TEXT, domain TEXT, language TEXT)")
    con.executemany("INSERT INTO recipes VALUES (?,?,?,?)", [("1", "u1", "a.com", "en"), ("4", "u4", "d.com", "en")])
    con.commit()
    monkeypatch.setattr(M, "loops_loaded", lambda: [])
    ch, _ = M.plan({"u1": {"A": "fr"}}, {"u1": ("1", "a.com", "en"), "u4": ("4", "d.com", "en")})
    M.write(str(db), ch, tmp_path)
    assert dict(con.execute("SELECT id, language FROM recipes")) == {"1": "fr", "4": "en"}
    stamp = con.execute("SELECT stamp FROM language_changes").fetchone()[0]
    M.rollback(str(db), stamp)
    assert dict(con.execute("SELECT id, language FROM recipes")) == {"1": "en", "4": "en"}


def test_write_refuses_with_a_loop_loaded(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "loops_loaded", lambda: ["com.recipe-global-database.catalogue-loop"])
    try:
        M.write(str(tmp_path / "x.db"), [], tmp_path)
    except SystemExit as e:
        assert "refused" in str(e)
    else:
        raise AssertionError("no refusal")
