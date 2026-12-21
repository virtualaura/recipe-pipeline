"""B69: dashboard counts from fixture files — pushable not loaded, untemplated below MIN_PAGES, live holdouts."""
import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import po_pipeline_dashboard as dash


def build(root: Path) -> None:
    (root / "state").mkdir()
    rep = root / dash.PUSHABLE_CSV
    rep.parent.mkdir(parents=True)
    with rep.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["domain", "url", "pushable"])
        w.writerows([("a.com", "https://a.com/1", "1"), ("a.com", "https://a.com/2", "1"),
                     ("b.com", "https://b.com/1", "1"), ("c.com", "http://www.c.com/1", "1"),
                     ("d.com", "https://d.com/1", "0")])
    p5 = sqlite3.connect(root / "state/phase5.db")
    p5.execute("CREATE TABLE recipes (id, url, domain)")
    p5.execute("CREATE TABLE recipe_processing (recipe_id, template_fields, url_origin)")
    p5.execute("CREATE TABLE load_skip (domain, url, reason, detail)")
    for rid, url, unread, stored in (("1", "https://a.com/1", 0, None), ("2", "https://c.com/1", 3, "http://www.c.com/1"),
                                     ("3", "https://a.com/9", 2, None)):
        p5.execute("INSERT INTO recipes VALUES (?,?,?)", (rid, url, url.split("/")[2]))
        p5.execute("INSERT INTO recipe_processing VALUES (?,?,?)",
                   (rid, json.dumps({"ingredients": {"unread": unread}}), json.dumps({"stored_url": stored})))
    p5.execute("INSERT INTO load_skip VALUES ('b.com', 'https://b.com/1', 'not pushable', '')")
    p5.commit()
    cc = sqlite3.connect(root / "state/cc-templates.db")
    cc.execute("CREATE TABLE template_version (domain)")
    cc.execute("CREATE TABLE domain (domain, last_run)")
    cc.execute("INSERT INTO template_version VALUES ('t.com')")
    cc.commit()
    p4 = sqlite3.connect(root / "state/phase4.db")
    p4.execute("CREATE TABLE page (domain, store, missing)")
    rows = [("small.com", "new", 0)] * 5 + [("www.small2.com", "new", 0)] * 2 + [("small2.com", "rgd", 0)] * 3 \
        + [("big.com", "new", 0)] * 103 + [("t.com", "new", 0)] * 4 + [("old.com", "rgd", 0)] * 3
    p4.executemany("INSERT INTO page VALUES (?,?,?)", rows)
    p4.commit()


class Counts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build(self.root)
        self.old = dash.ROOT
        dash.ROOT = self.root

    def tearDown(self):
        dash.ROOT = self.old
        self.tmp.cleanup()

    def test_pushable_not_loaded(self):
        self.assertEqual(dash.pushable_not_loaded(), {"urls": 1, "domains": 1})   # only https://a.com/2

    def test_pushable_not_loaded_keep_url_seen(self):
        """B71: a URL whose B25 keep_url is already recipes.url is loaded (same rule as urls_to_load)."""
        v = self.root / dash.VARIANTS_CSV
        v.parent.mkdir(parents=True, exist_ok=True)
        with v.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["domain", "address_1", "address_2", "address_3", "outcome", "keep_url"])
            w.writerow(["a.com", "https://a.com/2", "https://a.com/9", "", "import", "https://a.com/9"])
        self.assertEqual(dash.pushable_not_loaded(), {"urls": 0, "domains": 0})

    def test_untemplated_below_min(self):
        unt = dash.untemplated_column()
        self.assertEqual(unt["n_below_min"], 2)            # small.com, small2.com; big.com at the floor; old.com no new
        self.assertEqual(unt["new_pages_below_min"], 7)    # 5 + 2 store=new pages
        self.assertEqual(unt["n_ready"], 1)                # big.com only (≥103)
        self.assertTrue(any(lab == "100-250" for lab, *_ in unt["bands"]))

    def test_holdouts_live(self):
        h = dash.phase5_holdouts()
        self.assertEqual((h["held"], h["unread_lines"]), (2, 5))

    def test_render_shows_both_counts(self):
        page = dash.render()
        self.assertIn("never opened by cc_loop): <b>2</b> domains · <b>7</b> store=new pages", page)
        self.assertIn("not in recipes, load_skip, or stored_url): <b>1</b> URLs · <b>1</b> domains", page)
        self.assertIn("phase4/cc-headless/loop/work/&lt;domain&gt;/", page)
        self.assertIn("Code flow into this column", page)
        self.assertIn("Already pushed (local ship log", page)

    def test_pairs_top_rest(self):
        rows = [(f"d{i}.com", i) for i in range(5, 0, -1)]
        html = dash.pairs_top_rest_html(rows, top=2)
        self.assertIn("d5.com", html)
        self.assertIn("All others", html)
        self.assertIn("3 domains", html)

    def test_wal_db_open_and_closed(self):
        p = self.root / "state/wal.db"
        w = sqlite3.connect(p)
        w.execute("PRAGMA journal_mode=wal")
        w.execute("CREATE TABLE t (x)")
        w.execute("INSERT INTO t VALUES (1)")
        w.commit()
        w.execute("INSERT INTO t VALUES (2)")
        w.commit()                                          # writer open: rows sit in -wal
        reader = dash.ro(p)
        self.assertEqual(reader.execute("SELECT COUNT(*) FROM t").fetchone()[0], 2)
        reader.close()
        w.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        w.close()
        for side in ("-wal", "-shm"):                       # the pages-new.db / phase4.db state, 22-OCT
            Path(f"{p}{side}").unlink(missing_ok=True)
        self.assertEqual(dash.ro(p).execute("SELECT COUNT(*) FROM t").fetchone()[0], 2)

    def test_failed_open_exits(self):
        bad = self.root / "state/not-a-db.db"
        bad.write_text("not sqlite")
        with self.assertRaises(SystemExit):
            dash.ro(bad)


if __name__ == "__main__":
    unittest.main()
