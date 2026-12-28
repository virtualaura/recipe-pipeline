"""Tests for recipes/raw_flag.py: the weight of a line, the method reading, the decision, and the program on a temporary
database. The expected values are those of the earlier files (is-raw-cleanup-16DEC2026/), read on 28 December 2026.

    venv/bin/python -m pytest -q tests/test_recipes_raw_flag.py
"""
import csv, json, sqlite3, sys

import pytest

from recipes import raw_flag as R


def line(raw, food, cls, qty=None, unit="", optional=False):
    return {"raw": raw, "foods": [[food, food, [cls]]], "unit": unit, "qty": qty, "optional": optional}


SPINACH = line("4 cups spinach", "spinach", "VEGGIES", "4", "cup")
PASTA = line("8 cups pasta", "pasta", "WHEAT:PASTA", "8", "cup")


def flag(name, lines, method, title=None):
    """(step text, score row) of one recipe, with one food code: spinach is eaten raw."""
    r = {"id": "x", "name": name, "url": "https://a.com/x", "lines": lines}
    row = R.score_recipe(r, method, {"spinach": {"code": "R", "item": "1"}}, title or {})
    return R.step(r, row), row


@pytest.mark.parametrize("q,want", [("1/2", 0.5), ("1 1/2", 1.5), ("½", 0.5), ("1½", 1.5), ("2-3", 2.0), ("", None), (None, None),
                                    ("a few", None), (2, 2.0)])
def test_qty(q, want):
    assert R.qty(q) == want


@pytest.mark.parametrize("qty,unit,item,want", [
    ("1", "can", 1, 1.75), ("2", "", 0.25, 0.5), (None, "", 1, 0), (None, "bunch", 1, 3), (None, "handful", 1, 1),
    ("1.5", "cup", 1, 1.5), ("2", "tbsp", 1, 0.125), ("2", "no such unit", 1, 0)])
def test_cups(qty, unit, item, want):
    assert R.cups({"qty": qty, "unit": unit}, item) == want


def test_form_of():
    assert R.form_of("1 lemon, zested and juiced", "lemon", "") == ["juice"]
    assert R.form_of("1 can tomatoes", "tomatoes", "can") == ["canned"]
    assert R.form_of("2 tomatoes", "tomatoes", "") == []


@pytest.mark.parametrize("name,want", [("Tomato Salsa with Chips", "Tomato Salsa"), ("Easy Pesto (vegan)", "Easy Pesto"),
                                       ("Green Smoothie Recipe", "Green Smoothie"), ("Slaw - a side", "Slaw")])
def test_title_head(name, want):
    assert R.title_head(name) == want


def test_has_heat():
    assert R.has_heat("Bake for 20 minutes.") and not R.has_heat("Mix and serve.")


@pytest.mark.parametrize("method,want", [
    ("Fry the spinach.", "cooked"), ("Boil the pasta. Serve over the spinach.", "raw"), ("Boil the pasta.", "absent"),
    ("Mix the spinach with oil. Bake 25 minutes.", "cooked")])
def test_produce_status(method, want):
    assert R.produce_status(method, ["spinach"], ["pasta"])["spinach"][0] == want


@pytest.mark.parametrize("name,lines,method,title,want", [
    ("Tuna Ceviche", [PASTA], "Mix.", {"tuna ceviche": {"code": "R"}}, "2 true: raw-dish or smoothie title"),
    ("Tomato Salsa", [PASTA], "Mix.", None, "2 true: raw-dish or smoothie title"),
    ("Berry Smoothie", [PASTA], "Mix.", None, "2 true: raw-dish or smoothie title"),
    ("Garlic Sauce", [PASTA], "Mix.", None, "3 null: dressing, dip, sauce ..."),
    ("Spinach Dip", [SPINACH], "Mix.", None, "5 true: raw produce bulk"),
    ("Spinach and Pasta", [SPINACH, PASTA], "Mix.", None, "4 false: cooked main"),
    ("Spinach Plate", [SPINACH], "Mix.", None, "5 true: raw produce bulk"),
    ("Spinach Plate", [SPINACH], "Fry the spinach.", None, "6 false: no raw produce bulk"),
    ("Fried Spinach", [SPINACH], "Mix.", None, "6 false: no raw produce bulk"),
    ("Spinach Plate", [SPINACH], "", None, "6 false: no raw produce bulk"),
    ("Spinach Plate", [dict(SPINACH, optional=True)], "Mix.", None, "6 false: no raw produce bulk"),
    ("Spinach Plate", [dict(SPINACH, raw="4 cups frozen spinach")], "Mix.", None, "6 false: no raw produce bulk")])
def test_step(name, lines, method, title, want):
    assert flag(name, lines, method, title)[0] == want


def test_score_row():
    row = flag("Spinach Plate", [SPINACH, PASTA], "Mix.")[1]
    assert (row["method"], row["cups_total"], row["cups_B"], row["tier"]) == ("no heat", 12.0, 4.0, "B")
    assert row["produce"] == "spinach|R|raw|B|4.0|method heats nothing"


def test_lists_are_read():
    assert R.SKIP_CLASS == {"ALCOHOL", "JUNK"}
    assert R.load_codes("food") and R.load_codes("title")
    with pytest.raises(KeyError):
        R.items("NO SUCH LIST")


def database(tmp_path, recipes):
    db = tmp_path / "recipes.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE recipes (id, recipe_name, url, domain, ingredients, language, lines_total, is_raw)")
    con.execute("CREATE TABLE recipe_processing (recipe_id, page)")
    for rid, name, cls, language, total in recipes:
        ing = [{"raw": "8 cups pasta", "food": "pasta", "master_food": "pasta", "classification": cls, "quantity": "8", "unit_standard": "cup"}]
        con.execute("INSERT INTO recipes VALUES (?,?,?,?,?,?,?,?)", (rid, name, f"https://a.com/{rid}", "a.com", json.dumps(ing), language, total, "old"))
        con.execute("INSERT INTO recipe_processing VALUES (?,?)", (rid, json.dumps({"object_path": f"new/a.com/{rid}.html.gz"})))
    con.commit(); con.close()
    return db


def run(monkeypatch, tmp_path, db, methods):
    known = tmp_path / "known.jsonl"
    known.write_text("".join(json.dumps(m) + "\n" for m in methods))
    monkeypatch.setattr(sys, "argv", ["raw_flag", "--db", str(db), "--work", str(tmp_path / "work"), "--methods", str(known)])
    R.main()
    return dict(sqlite3.connect(db).execute("SELECT id, is_raw FROM recipes"))


def test_main_writes_the_flag(monkeypatch, tmp_path, capsys):
    db = database(tmp_path, [("salsa", "Tomato Salsa", "WHEAT:PASTA", "en", 1), ("sauce", "Garlic Sauce", "WHEAT:PASTA", "en", 1),
                             ("main", "Pasta", "WHEAT:PASTA", "en", 1), ("junk", "Tomato Salsa", "JUNK", "en", 1),
                             ("french", "Salsa", "WHEAT:PASTA", "fr", 1), ("no lines", "Salsa", "WHEAT:PASTA", "en", None)])
    got = run(monkeypatch, tmp_path, db, [{"id": "salsa", "src": "template", "method": "Mix."}, {"id": "main", "src": "template", "method": "Boil."},
                                          {"id": "sauce", "src": "page row not found", "method": ""}])
    assert got == {"salsa": "1", "sauce": None, "main": "0", "junk": "0", "french": "old", "no lines": "old"}
    assert "1 recipes without a row in phase4.db page, no method text: sauce" in capsys.readouterr().out
    rows = list(csv.DictReader(open(tmp_path / "work/score.csv", newline="")))
    assert [r["id"] for r in rows] == ["salsa", "sauce", "main"]


def test_an_unread_page_stops_the_run(monkeypatch, tmp_path):
    db = database(tmp_path, [("main", "Pasta", "WHEAT:PASTA", "en", 1)])
    with pytest.raises(SystemExit, match="1 saved pages could not be read"):
        run(monkeypatch, tmp_path, db, [{"id": "main", "src": "error: FileNotFoundError", "method": ""}])
    assert dict(sqlite3.connect(db).execute("SELECT id, is_raw FROM recipes")) == {"main": "old"}
