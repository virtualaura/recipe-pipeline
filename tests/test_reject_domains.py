import sqlite3

import common.reject_domains as rd


def _db(path, ddl, rows):
    con = sqlite3.connect(path)
    for d in ddl:
        con.execute(d)
    for sql, vals in rows:
        con.executemany(sql, vals)
    con.commit()
    con.close()


def _setup(tmp_path):
    p = {k: tmp_path / f"{k}.db" for k in ("crawl", "discovery", "pages", "recipes", "verify", "join", "phase4")}
    _db(p["crawl"], ["CREATE TABLE domains (domain TEXT, status TEXT, notes TEXT)",
                     "CREATE TABLE urls (url TEXT, domain TEXT, status TEXT, last_error TEXT)",
                     "CREATE TABLE events (ts TEXT, domain TEXT, kind TEXT, detail TEXT)"],
        [("INSERT INTO domains VALUES (?,?,?)", [("www.bad.com", "done", None), ("good.com", "done", None)]),
         ("INSERT INTO urls VALUES (?,?,NULL,NULL)", [("https://www.bad.com/a", "www.bad.com"), ("https://good.com/a", "good.com")])])
    _db(p["discovery"], ["CREATE TABLE evidence (domain TEXT, is_recipe_site TEXT, recipe_content_confirmed INT)",
                         "CREATE TABLE cc_sample_urls (domain TEXT, url TEXT)"],
        [("INSERT INTO evidence VALUES (?,?,?)", [("bad.com", "yes", 1)])])
    _db(p["pages"], ["CREATE TABLE pages (url TEXT, domain TEXT, gcs_html TEXT)"],
        [("INSERT INTO pages VALUES (?,?,?)", [("https://www.bad.com/a", "www.bad.com", "obj/a.gz"),
                                              ("https://good.com/a", "good.com", "obj/g.gz")])])
    _db(p["recipes"], ["CREATE TABLE recipe (url TEXT, domain TEXT, source_url TEXT)"],
        [("INSERT INTO recipe VALUES (?,?,?)", [("https://www.bad.com/a", "www.bad.com", None)])])
    _db(p["join"], ["CREATE TABLE recipe (url TEXT, domain TEXT, source_url TEXT)", "CREATE TABLE domain (domain TEXT)",
                    "CREATE TABLE rgd_overlap_diff (url TEXT)"],
        [("INSERT INTO recipe VALUES (?,?,?)", [("https://www.bad.com/a", "bad.com", None), ("https://good.com/a", "good.com", None)]),
         ("INSERT INTO rgd_overlap_diff VALUES (?)", [("https://www.bad.com/a",)])])
    _db(p["phase4"], ["CREATE TABLE page (url TEXT, store TEXT, domain TEXT, object_path TEXT)",
                      "CREATE TABLE ingredient_status (url TEXT, store TEXT, status TEXT)"],
        [("INSERT INTO page VALUES (?,?,?,?)", [("https://www.bad.com/a", "rgd", "www.bad.com", "raw/a.gz")]),
         ("INSERT INTO ingredient_status VALUES (?,?,?)", [("https://www.bad.com/a", "rgd", "x"), ("https://good.com/a", "rgd", "x")])])
    return p


class FakeCloud:
    def __init__(self):
        self.deleted = []

    def delete(self, name):
        self.deleted.append(name)


def test_preview_and_apply(tmp_path, monkeypatch):
    p = _setup(tmp_path)
    lst = tmp_path / "rejected.csv"
    monkeypatch.setattr(rd, "ARCHIVE", tmp_path / "archive")
    rd.add("https://www.Bad.com/path", "not food", lst)
    assert rd.read_list(lst)[0]["domain"] == "bad.com" and rd.read_list(lst)[0]["status"] == "pending"

    pv = rd.preview("bad.com", p)
    counts = {(c["db"], c["table"]): c["rows"] for c in pv["counts"]}
    assert pv["urls"] == ["https://www.bad.com/a"]
    assert counts[("join", "recipe")] == 1 and counts[("phase4", "ingredient_status")] == 1
    assert counts[("crawl", "domains")] == 1 and pv["cloud_objects"] == 1 and pv["mirror_files"] == 1

    (tmp_path / "mirror" / "raw").mkdir(parents=True)
    (tmp_path / "mirror" / "raw" / "a.gz").write_bytes(b"x")
    cloud = FakeCloud()
    res = rd.apply("bad.com", "not food", delete_mirror=True, cloud_backend=cloud, paths=p,
                   list_path=lst, mirror_root=tmp_path / "mirror")
    assert res["mirror_files_deleted"] == 1 and cloud.deleted == ["obj/a.gz"]

    q = lambda db, sql: sqlite3.connect(p[db]).execute(sql).fetchall()
    assert q("join", "SELECT url FROM recipe") == [("https://good.com/a",)]
    assert q("phase4", "SELECT url FROM ingredient_status") == [("https://good.com/a",)]
    assert q("pages", "SELECT url FROM pages") == [("https://good.com/a",)]
    assert q("crawl", "SELECT status FROM domains WHERE domain='www.bad.com'") == [("rejected",)]
    assert q("crawl", "SELECT count(*) FROM urls") == [(1,)]
    assert q("discovery", "SELECT is_recipe_site FROM evidence") == [("no",)]
    arc = sqlite3.connect(res["archive"])
    assert arc.execute("SELECT count(*) FROM join__recipe").fetchone()[0] == 1
    assert rd.read_list(lst)[0]["status"] == "deleted"
    assert "bad.com" in rd.rejected_domains(lst)


def test_remove_pending(tmp_path):
    lst = tmp_path / "rejected.csv"
    rd.add("x.com", "r", lst)
    assert rd.remove_pending("x.com", lst) and rd.read_list(lst) == []


def test_mark_url(tmp_path):
    p = _setup(tmp_path)
    lst = tmp_path / "urls.csv"
    res = rd.mark_url("https://good.com/a/", "shop page", paths=p, list_path=lst)
    q = lambda db, sql: sqlite3.connect(p[db]).execute(sql).fetchall()
    assert res["rows_marked"]["crawl"] == 1
    assert q("crawl", "SELECT count(*) FROM urls") == [(2,)]          # nothing deleted
    assert rd.not_recipe_url_keys(lst) == {"good.com/a"}


def test_apply_skips_deleted(tmp_path, monkeypatch):
    p = _setup(tmp_path)
    lst = tmp_path / "rejected.csv"
    monkeypatch.setattr(rd, "ARCHIVE", tmp_path / "archive")
    rd.apply("bad.com", "x", paths=p, list_path=lst)
    assert rd.apply("bad.com", "x", paths=p, list_path=lst)["skipped"] == "already deleted"
