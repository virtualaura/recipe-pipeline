"""B64: the loader exits with no domain; a URL already in `pushed` keeps its `recipes.id` (P5-Def-32). Fixture stores."""
import csv
import sqlite3

import pytest

from phase5 import loader

URLS = ["https://x.com/pushed", "https://x.com/new"]


def stores():
    """In-memory stand-ins for cc-templates.db, phase4.db, verify.db, join.db with one run of two pages."""
    cc = sqlite3.connect(":memory:")
    cc.execute("CREATE TABLE field (run_id, url, field, category, state, value_json, check_result, template_alternative)")
    cc.execute("CREATE TABLE page (run_id, url, level, html_sha256, checks_json)")
    cc.execute("CREATE TABLE run (run_id, template_version, template_sha256, code_sha256, started_at, finished_at, pages, errors)")
    cc.execute("INSERT INTO run VALUES (1, 1, 's', 'c', NULL, NULL, 2, 0)")
    for u in URLS:
        cc.execute("INSERT INTO page VALUES (1, ?, 'cat1', 'h', NULL)", (u,))
        cc.execute("INSERT INTO field VALUES (1, ?, 'recipe_name', 'cat1', 'captured', '\"Name\"', NULL, NULL)", (u,))
    p4 = sqlite3.connect(":memory:")
    p4.execute("CREATE TABLE page (url, store, markup, jsonld_recipes, microdata, plugin, ld_lines, ld_lines_on_page, bytes, "
               "canonical, ld_published, ld_category, ld_prep, ld_cook, ld_total, object_path)")
    vf = sqlite3.connect(":memory:")
    vf.execute("CREATE TABLE recipe (url, url_status, url_http_code, url_validated_at, redirect_to_url)")
    jn = sqlite3.connect(":memory:")
    jn.execute("CREATE TABLE recipe (url, source_store, source_name, date_published, language)")
    return {loader.CC: cc, loader.P4: p4, loader.VERIFY: vf, loader.JOIN: jn}


@pytest.fixture
def env(tmp_path, monkeypatch):
    csv_path = tmp_path / "pushable-pages.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, ["domain", "url", "run_id", "pushable", "fail_reason", "generated_at"])
        w.writeheader()
        for u in URLS:
            w.writerow({"domain": "x.com", "url": u, "run_id": 1, "pushable": 1, "fail_reason": "", "generated_at": "t"})
    db = stores()
    monkeypatch.setattr(loader, "ROOT", tmp_path)
    monkeypatch.setattr(loader, "PUSHABLE", csv_path)
    monkeypatch.setattr(loader, "OUT", tmp_path / "phase5.db")
    monkeypatch.setattr(loader, "_ro", lambda p: db[p])
    monkeypatch.setattr(loader, "load_phrases", lambda: set())
    monkeypatch.setattr(loader, "variants", lambda: {})
    return tmp_path / "phase5.db"


def ids(path):
    return dict(sqlite3.connect(path).execute("SELECT url, id FROM recipes"))


def test_no_domain_exits():
    with pytest.raises(SystemExit):
        loader.main([])


def test_pushed_url_keeps_its_id_on_reload(env):
    loader.main(["x.com"])
    first = ids(env)
    db = sqlite3.connect(env)
    db.execute("CREATE TABLE pushed (url TEXT, target TEXT, outcome TEXT, at TEXT)")
    db.execute("INSERT INTO pushed VALUES (?, 't', 'inserted', 'now')", (URLS[0],))
    db.commit()
    loader.main(["x.com"])
    second = ids(env)
    assert second[URLS[0]] == first[URLS[0]]
    assert second[URLS[1]] != first[URLS[1]]
    procs = {r for (r,) in sqlite3.connect(env).execute("SELECT recipe_id FROM recipe_processing")}
    assert procs == set(second.values())


def test_kept_ids_without_pushed_table(env):
    loader.main(["x.com"])
    assert loader.kept_ids(sqlite3.connect(env), ["x.com"]) == {}
