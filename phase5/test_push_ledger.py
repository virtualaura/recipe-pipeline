"""B65: `ready` / `pick` holds, `push_dead`, `repair_ledger` (P5-Def-30, -31, -33). Fixture DBs only."""
import csv
import json
import sqlite3

from phase5 import push_supabase as ps

T = "db.example:5432/postgres"


def fixture_db(path, rows):
    """rows: (id, domain, url, ingredients list or None, unread)."""
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE recipes (id TEXT, url TEXT, domain TEXT, recipe_name TEXT, ingredients TEXT)")
    db.execute("CREATE TABLE recipe_processing (recipe_id TEXT, template_fields TEXT)")
    for rid, dom, url, ing, unread in rows:
        db.execute("INSERT INTO recipes VALUES (?,?,?,?,?)",
                   (rid, url, dom, "Name", None if ing is None else json.dumps(ing)))
        db.execute("INSERT INTO recipe_processing VALUES (?,?)",
                   (rid, json.dumps({"ingredients": {"unread": unread}})))
    db.commit()
    return db


LINE = [{"raw": "1 cup rice", "food": "rice"}]


def test_empty_ingredient_list_held_two_clean_returned(tmp_path):
    p = tmp_path / "p5.db"
    fixture_db(p, [("a", "x.com", "https://x.com/empty", [], 0),
                   ("b", "x.com", "https://x.com/one", LINE, 0),
                   ("c", "y.com", "https://y.com/two", LINE, 0),
                   ("d", "y.com", "https://y.com/null", None, 0)])
    keep, total, held, _ = ps.pick(["x.com", "y.com"], 0, tmp_path / "held.csv", T, path=p)
    assert sorted(keep) == ["b", "c"] and total == 2 and held == 2
    reasons = {r["url"]: r["reason"] for r in csv.DictReader(open(tmp_path / "held.csv"))}
    assert reasons == {"https://x.com/empty": "empty ingredient list", "https://y.com/null": "empty ingredient list"}


def test_pushed_and_push_dead_excluded_for_their_target_only(tmp_path):
    p = tmp_path / "p5.db"
    db = fixture_db(p, [("a", "x.com", "https://x.com/a", LINE, 0),
                        ("b", "x.com", "https://x.com/b", LINE, 0),
                        ("c", "x.com", "https://x.com/c", LINE, 0)])
    ps.ledger(db)
    db.execute("INSERT INTO pushed VALUES ('https://x.com/a', ?, 'inserted', 'now')", (T,))
    db.execute("INSERT INTO push_dead VALUES ('https://x.com/b', ?, 'check', 'now')", (T,))
    db.commit()
    by, _ = ps.ready(db, T)
    assert by == {"x.com": ["c"]}
    by, _ = ps.ready(db, "other:5432/postgres")
    assert sorted(by["x.com"]) == ["a", "b", "c"]


def test_ready_reads_a_db_without_ledger_tables(tmp_path):
    p = tmp_path / "p5.db"
    fixture_db(p, [("a", "x.com", "https://x.com/a", LINE, 0), ("b", "x.com", "https://x.com/b", LINE, 2)])
    by, held = ps.ready(sqlite3.connect(f"file:{p}?mode=ro", uri=True), T)
    assert by == {"x.com": ["a"]} and [h[4] for h in held] == ["unread ingredient lines"]


def write_log(folder, rows, summary=False):
    folder.mkdir(parents=True)
    with open(folder / "push-log.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "url", "domain", "outcome", "error"])
        w.writerows(rows)
    if summary:
        (folder / "summary.json").write_text("{}")


def test_repair_ledger_records_every_folder_without_summary_once(tmp_path):
    p, reports = tmp_path / "p5.db", tmp_path / "reports"
    fixture_db(p, [])
    write_log(reports / "push-21OCT2026-220054", [(i, f"https://x.com/{i}", "x.com", "inserted", "") for i in (1, 2, 3)])
    write_log(reports / "push-22OCT2026-100000", [(1, "https://x.com/9", "x.com", "inserted", "")], summary=True)
    write_log(reports / "push-22OCT2026-110000", [(1, "https://x.com/4", "x.com", "skipped: url already loaded", ""),
                                                  (2, "https://x.com/5", "x.com", "rejected", "violates check")])
    assert ps.repair_ledger(T, reports, p) == {"push-21OCT2026-220054": 3, "push-22OCT2026-110000": 2}
    db = sqlite3.connect(p)
    pushed = {u for (u,) in db.execute("SELECT url FROM pushed")}
    assert pushed == {"https://x.com/1", "https://x.com/2", "https://x.com/3", "https://x.com/4"}
    assert db.execute("SELECT url, error FROM push_dead").fetchall() == [("https://x.com/5", "violates check")]
    ps.repair_ledger(T, reports, p)
    assert db.execute("SELECT COUNT(*) FROM pushed").fetchone()[0] == 4
    assert db.execute("SELECT COUNT(*) FROM push_dead").fetchone()[0] == 1


def test_record_puts_rejects_in_push_dead_not_pushed(tmp_path):
    db = sqlite3.connect(tmp_path / "p5.db")
    ps.record(db, [{"url": "u1", "outcome": "inserted", "error": ""},
                   {"url": "u2", "outcome": "rejected", "error": "recipes_ingredients_check"}], T)
    assert db.execute("SELECT url FROM pushed").fetchall() == [("u1",)]
    assert db.execute("SELECT url, target FROM push_dead").fetchall() == [("u2", T)]


# ---------- 15 Dec: Stage 7 readiness and heading hold (CURSOR-STEP7-PLAN-v3-15DEC2026.md 8c.3) ----------
import pytest

H, F = {"raw": "For the cake", "food": "", "no_food_reason": "heading"}, {"raw": "1 cup rice", "food": "rice"}


def stage7_db(path, rows, heading_col=True):
    """rows: (id, ingredients list, valued_at, lines_heading); lines_total and lines_approved (every line) set only when
    valued_at is."""
    db = fixture_db(path, [(rid, "x.com", f"https://x.com/{rid}", ing, 0) for rid, ing, _, _ in rows])
    db.execute("ALTER TABLE recipes ADD COLUMN valued_at TEXT")
    db.execute("ALTER TABLE recipes ADD COLUMN lines_total INTEGER")
    db.execute("ALTER TABLE recipes ADD COLUMN lines_approved INTEGER")
    if heading_col:
        db.execute("ALTER TABLE recipes ADD COLUMN lines_heading INTEGER")
    for rid, ing, at, head in rows:
        db.execute("UPDATE recipes SET valued_at = ?1, lines_total = ?2, lines_approved = ?2 WHERE id = ?3",
                   (at, len(ing) if at else None, rid))
        if heading_col:
            db.execute("UPDATE recipes SET lines_heading = ? WHERE id = ?", (head, rid))
    db.commit()
    return db


@pytest.mark.parametrize("ing,at,head,reason", [
    ([H] * 3 + [F] * 7, "t", 3, None),                                    # 3/10 = 0.30: not held
    ([H] * 4 + [F] * 6, "t", 4, "heading share > 0.30"),                  # 4/10: held
    ([H] * 4, "t", 4, "heading share > 0.30"),                            # every line a heading
    ([H] + [F] * 3, "t", 1, None),
    ([H] * 4 + [F] * 6, "t", None, "heading share > 0.30"),               # column NULL: recount from the JSON
    ([F] * 2, None, None, "not yet valued (Stage 7 lines_total empty)"),    # not yet written by Stage 7
    ([H] * 4, None, 4, "not yet valued (Stage 7 lines_total empty)"),
])
def test_ready_stage7_holds(tmp_path, ing, at, head, reason):
    db = stage7_db(tmp_path / "p5.db", [("a", ing, at, head)])
    by, held = ps.ready(db, T)
    assert ([h[4] for h in held] == [reason]) if reason else (by == {"x.com": ["a"]} and held == [])


def test_ready_stage7_without_lines_heading_column_recounts(tmp_path):
    db = stage7_db(tmp_path / "p5.db", [("a", [H] * 4 + [F] * 6, "t", None), ("b", [H] * 3 + [F] * 7, "t", None)],
                   heading_col=False)
    by, held = ps.ready(db, T)
    assert by == {"x.com": ["b"]} and [h[4] for h in held] == ["heading share > 0.30"]


def test_ready_without_lines_total_keeps_unread_rule(tmp_path):
    p = tmp_path / "p5.db"
    db = fixture_db(p, [("a", "x.com", "https://x.com/a", [H] * 4, 0)])     # pre-write DB: no Stage 7 columns
    db.execute("ALTER TABLE recipes ADD COLUMN valued_at TEXT"); db.commit()  # loader.tables adds valued_at, not lines_total
    by, held = ps.ready(sqlite3.connect(p), T)
    assert by == {"x.com": ["a"]} and held == []


# ---------- 18 Dec: every line approved, unread dropped (CURSOR-SUPABASE-PUSH-v2-18DEC2026.md P3, P4, P5, C4) ----------
@pytest.mark.parametrize("approved,unread,head,reason", [
    (4, 0, 0, None),
    (4, 2, 0, None),                                   # unread is not a gate after Stage 7
    (3, 0, 0, ps.NOT_APPROVED),                        # one line unknown, rejected or pending
    (0, 0, 0, ps.NOT_APPROVED),
    (None, 0, 0, ps.NOT_APPROVED),                     # counts missing: held, not pushed
    (4, 0, 2, "heading share > 0.30"),                 # every line approved does not lift the heading hold
])
def test_ready_every_line_approved(tmp_path, approved, unread, head, reason):
    db = stage7_db(tmp_path / "p5.db", [("a", [F] * 4, "t", head)])
    db.execute("UPDATE recipes SET lines_approved = ?", (approved,))
    db.execute("UPDATE recipe_processing SET template_fields = ?", (json.dumps({"ingredients": {"unread": unread}}),))
    by, held = ps.ready(db, T)
    assert ([h[4] for h in held] == [reason] and not by) if reason else (by == {"x.com": ["a"]} and held == [])


def test_ready_stage7_db_without_lines_approved_column_holds(tmp_path):
    db = stage7_db(tmp_path / "p5.db", [("a", [F] * 4, "t", 0)])
    db.execute("ALTER TABLE recipes DROP COLUMN lines_approved")
    by, held = ps.ready(db, T)
    assert not by and [h[4] for h in held] == [ps.NOT_APPROVED]


def test_ready_does_not_hold_on_empty_is_raw_and_holds_other_languages(tmp_path):
    db = stage7_db(tmp_path / "p5.db", [("a", [F] * 4, "t", 0), ("b", [F] * 4, "t", 0)])
    db.execute("ALTER TABLE recipes ADD COLUMN is_raw TEXT")
    db.execute("ALTER TABLE recipes ADD COLUMN language TEXT")
    db.execute("UPDATE recipes SET language = CASE id WHEN 'a' THEN 'en' ELSE 'fr' END")
    by, held = ps.ready(db, T)
    assert by == {"x.com": ["a"]} and [h[4] for h in held] == ["language is not en"]


def test_stage7_hold_is_not_read_again_by_the_old_loader(tmp_path):
    from phase5 import catalogue_loop
    p = tmp_path / "p5.db"
    db = stage7_db(p, [("a", [F] * 4, "t", 0), ("b", [], "t", 0)])
    db.execute("UPDATE recipes SET lines_approved = 3 WHERE id = 'a'")
    db.execute("ALTER TABLE recipe_processing ADD COLUMN url_origin TEXT")
    db.execute("ALTER TABLE recipe_processing ADD COLUMN processed_at TEXT")
    db.commit()
    assert catalogue_loop.urls_to_reread(T, 0, 10, p) == (["https://x.com/b"], 1)


@pytest.mark.parametrize("col,stored,sent", [
    ("is_raw", "1", True), ("is_raw", "0", False), ("is_raw", None, None), ("lines_total", 7, 7),
    ("valued_at", "2026-12-16T05:54:24.229483+00:00", "2026-12-16T05:54:24.229483+00:00")])
def test_export_types(col, stored, sent):
    from phase5 import export
    assert export.typed(col, stored) is sent or (sent not in (True, False, None) and export.typed(col, stored) == sent)


def test_export_row_leaves_global_avoid_to_the_supabase_default(tmp_path, monkeypatch):
    from phase5 import export
    p = tmp_path / "p5.db"
    db = sqlite3.connect(p)
    cols = export.RECIPES + export.COUNT_COLS
    db.execute(f"CREATE TABLE recipes ({', '.join(cols)})")
    db.execute(f"CREATE TABLE recipe_processing ({', '.join(export.PROCESSING)})")
    db.execute("INSERT INTO recipes (id, url, domain, ingredients, is_raw, global_avoid, lines_total, valued_at) "
               "VALUES ('a', 'u', 'x.com', '[]', '1', 'False', 1, '2026-12-16T05:54:24.229483+00:00')")
    db.execute("INSERT INTO recipe_processing (recipe_id) VALUES ('a')")
    db.commit()
    monkeypatch.setattr(export, "OUT", p)
    export.main(tmp_path / "out", [], ids=["a"])
    rec = json.loads(list(csv.DictReader(open(tmp_path / "out/recipes.stage.csv")))[0]["rec"])
    assert "global_avoid" not in rec
    assert rec["is_raw"] is True and rec["lines_total"] == 1 and rec["valued_at"] == "2026-12-16T05:54:24.229483+00:00"


def test_loader_v2_row_without_unread_key_is_held(tmp_path):
    db = stage7_db(tmp_path / "p5.db", [("a", [F] * 2, None, None)])      # #612: never valued by Stage 7, no unread key
    db.execute("UPDATE recipe_processing SET template_fields = '{}'")
    by, held = ps.ready(db, T)
    assert not by and [h[4] for h in held] == ["not yet valued (Stage 7 lines_total empty)"]
