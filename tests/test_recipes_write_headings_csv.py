"""Tests for recipes/write_headings_csv.py on temporary files. Nothing outside the temporary folder is written.

    venv/bin/python -m pytest -q tests/test_recipes_write_headings_csv.py
"""
import csv
import json
import sqlite3

import pytest

from recipes import write_headings_csv as W


@pytest.mark.parametrize("raw, group", [
    ("Spice Rub (see below)", "REFERENCE"), ("Pie Crust, see page 12", "REFERENCE"), ("Ingredients for the cake", "INGREDIENTS"),
    ("Optional toppings", "OPTIONAL"), ("For garnish", "GARNISH"), ("Water as needed", "AS-NEEDED"),
    ("For the sauce", "FOR"), ("To serve", "TO"), ("Filling", "")])
def test_category(raw, group):
    assert W.category(raw) == group


def test_main(tmp_path):
    left, masters, db = tmp_path / "leftover", tmp_path / "masters", tmp_path / "r.db"
    left.mkdir()
    (masters / "not-main").mkdir(parents=True)
    (masters / "not-main/HEADINGS.csv").write_text("old\n")
    (masters / "CONDIMENTS.csv").write_text("food,classification\nSauce,CONDIMENTS\n")
    lines = [{"raw": "For the Sauce", "occurrences": 2, "no_food_reason": "heading"},
             {"raw": "for the  sauce", "occurrences": 5, "no_food_reason": "heading"},
             {"raw": "Sauce", "occurrences": 1, "no_food_reason": "heading"},
             {"raw": "(see below)", "occurrences": 9, "no_food_reason": "pointer"}, {"raw": "1 egg", "occurrences": 4}]
    (left / "lines.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE recipes (url, language, ingredients)")
    con.executemany("INSERT INTO recipes VALUES (?,?,?)", [
        ("https://a.com/1", "en", json.dumps([{"raw": "1 egg"}, {"raw": "for the  sauce"}])),
        ("https://b.com/2", "en", json.dumps([{"raw": "Sauce"}, {"raw": "For the Sauce"}, {"raw": "1 egg"}])),
        ("https://c.com/3", "de", json.dumps([{"raw": "Sauce"}]))])
    con.commit()
    con.close()
    W.main([str(left), "--masters", str(masters), "--db", str(db)])
    with open(masters / "not-main/HEADINGS.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0]) == W.HEADER
    assert [(r["food"], r["recipes"], r["classification_2"], r["classification_3"], r["master_file"]) for r in rows] == [
        ("for the  sauce", "7", "FOR", "LAST-ROW", ""), ("Sauce", "1", "", "", "CONDIMENTS.csv")]
    assert [rows[0][f"example_line_{i}"] for i in (1, 2, 3)] == ["for the  sauce", "For the Sauce", ""]
    assert [rows[0][f"example_url_{i}"] for i in (1, 2, 3)] == ["https://a.com/1", "https://b.com/2", ""]
    assert rows[1]["example_url_1"] == "https://b.com/2"
