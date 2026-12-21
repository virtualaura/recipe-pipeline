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


def test_reject_covers_all_databases_and_new_files(tmp_path, monkeypatch):
    """PO 21-DEC: template results, first-collection facts and the files of newly downloaded pages go too; the addresses never to
    visit again stay."""
    p = {k: tmp_path / f"{k}.db" for k in ("crawl_new", "cc", "verify", "hygiene", "seed_bar")}
    two = [("https://www.bad.com/a", "www.bad.com"), ("https://good.com/a", "good.com")]
    _db(p["crawl_new"], ["CREATE TABLE domains (domain TEXT, status TEXT, notes TEXT)", "CREATE TABLE events (ts, domain, kind, detail)",
                         "CREATE TABLE urls (url TEXT, domain TEXT, gcs_html TEXT)"],
        [("INSERT INTO domains VALUES (?,?,NULL)", [("bad.com", "crawling"), ("good.com", "crawling")]),
         ("INSERT INTO urls VALUES (?,?,?)", [(u, d, f"new/{d}/x.gz") for u, d in two])])
    _db(p["cc"], ["CREATE TABLE run (run_id INTEGER, domain TEXT)", "CREATE TABLE page (run_id INTEGER, url TEXT, domain TEXT)",
                  "CREATE TABLE field (run_id INTEGER, url TEXT)", "CREATE TABLE domain (domain TEXT)",
                  "CREATE TABLE template_version (domain TEXT, version INTEGER)"],
        [("INSERT INTO run VALUES (?,?)", [(1, "bad.com"), (2, "good.com"), (3, "bad.com")]),
         ("INSERT INTO page VALUES (?,?,?)", [(1, *two[0]), (2, *two[1]), (3, *two[0])]),
         ("INSERT INTO field VALUES (?,?)", [(1, two[0][0]), (3, two[0][0]), (2, two[1][0])]),
         ("INSERT INTO domain VALUES (?)", [("bad.com",), ("good.com",)]),
         ("INSERT INTO template_version VALUES (?,1)", [("bad.com",), ("good.com",)])])
    _db(p["verify"], ["CREATE TABLE recipe (url TEXT, domain TEXT)"], [("INSERT INTO recipe VALUES (?,?)", two)])
    _db(p["hygiene"], ["CREATE TABLE do_not_chase_url (url TEXT)", "CREATE TABLE verify_seed_unharvested (url TEXT, domain TEXT)"],
        [("INSERT INTO do_not_chase_url VALUES (?)", [(two[0][0],)]), ("INSERT INTO verify_seed_unharvested VALUES (?,?)", two)])
    _db(p["seed_bar"], ["CREATE TABLE seed (domain TEXT)", "CREATE TABLE loc (domain TEXT, url TEXT)"],
        [("INSERT INTO seed VALUES (?)", [("bad.com",), ("good.com",)]), ("INSERT INTO loc VALUES (?,?)", [(d, u) for u, d in two])])
    monkeypatch.setattr(rd, "ARCHIVE", tmp_path / "archive")
    pv = rd.preview("bad.com", p)
    n = {(c["db"], c["table"]): c["rows"] for c in pv["counts"]}
    assert n[("cc", "field")] == 2 and n[("cc", "page")] == 2 and pv["cloud_objects"] == 1 and pv["mirror_files"] == 1
    f = tmp_path / "mirror/new/www.bad.com/x.gz"
    f.parent.mkdir(parents=True); f.write_bytes(b"x")
    cloud = FakeCloud()
    res = rd.apply("bad.com", "not food", delete_mirror=True, cloud_backend=cloud, paths=p, list_path=tmp_path / "l.csv",
                   mirror_root=tmp_path / "mirror")
    assert cloud.deleted == ["new/www.bad.com/x.gz"] and res["mirror_files_deleted"] == 1
    q = lambda db, sql: sqlite3.connect(p[db]).execute(sql).fetchall()
    for db, table in (("cc", "run"), ("cc", "page"), ("cc", "field"), ("cc", "domain"), ("cc", "template_version"), ("verify", "recipe"),
                      ("hygiene", "verify_seed_unharvested"), ("seed_bar", "seed"), ("seed_bar", "loc"), ("crawl_new", "urls"),
                      ("hygiene", "do_not_chase_url")):
        assert q(db, f"SELECT count(*) FROM {table}") == [(1,)], (db, table)
    assert q("cc", "SELECT run_id FROM field") == [(2,)]
    assert q("crawl_new", "SELECT status FROM domains WHERE domain='bad.com'") == [("rejected",)]
    arc = sqlite3.connect(res["archive"])
    assert arc.execute("SELECT count(*) FROM cc__field").fetchone()[0] == 2     # restorable
