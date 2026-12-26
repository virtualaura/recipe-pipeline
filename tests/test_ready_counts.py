"""tools/ready_counts.py on small part databases."""
import csv
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ready_counts as rc

LINE = json.dumps([{"raw": "1 egg", "food": "egg"}])


def part(work, n, recipes, skips=(), checks="{}", extra=None):
    folder = work / f"p{n}/load"
    folder.mkdir(parents=True)
    db = sqlite3.connect(folder / "recipes.db")
    db.execute("CREATE TABLE recipes (id, url, domain, recipe_name, ingredients, language, lines_total INTEGER, lines_approved INTEGER, lines_heading INTEGER)")
    db.execute("CREATE TABLE recipe_processing (recipe_id, processed_at, template_fields, template_checks)")
    db.execute("CREATE TABLE load_skip (domain, url, reason, detail)")
    for rid, url, approved in recipes:
        db.execute("INSERT INTO recipes VALUES (?,?,'a.com','Egg',?,'en',1,?,0)", (rid, url, LINE, approved))
        db.execute("INSERT INTO recipe_processing VALUES (?,?,'{}',?)", (rid, f"time {work.name}", checks))
    db.executemany("INSERT INTO load_skip VALUES ('a.com',?,?,?)", skips)
    if extra:
        db.execute(f"CREATE TABLE {extra} (url, target)")
    db.commit()
    db.close()


def test_ready_held_skipped(tmp_path):
    part(tmp_path / "w", 0, [("1", "https://a.com/ready", 1), ("2", "https://a.com/held", 0)], [("https://a.com/skip", "not pushable", "no title")])
    part(tmp_path / "w", 1, [("3", "https://a.com/other", 1)])
    rows = {r[0]: r[1:4] for r in rc.write(tmp_path / "w", tmp_path / "a.csv")}
    from phase5.push_supabase import NOT_APPROVED
    assert rows == {"https://a.com/ready": ("ready", "", ""), "https://a.com/held": ("held", NOT_APPROVED, ""),
                    "https://a.com/skip": ("skipped", "not pushable", "no title"), "https://a.com/other": ("ready", "", "")}


def test_compare(tmp_path):
    a, b, c = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    part(a, 0, [("1", "https://a.com/1", 1), ("2", "https://a.com/2", 1)])
    part(b, 0, [("9", "https://a.com/2", 1)])                               # other ids, parts and load times: no difference
    part(b, 1, [("8", "https://a.com/1", 1)])
    part(c, 0, [("1", "https://a.com/1", 1), ("2", "https://a.com/2", 1)], checks='{"changed": 1}')
    for w in (a, b, c):
        rc.write(w, tmp_path / f"{w.name}.csv")
    run = lambda x, y: subprocess.run([sys.executable, str(ROOT / "tools/ready_counts.py"), "compare", str(tmp_path / f"{x}.csv"),
                                       str(tmp_path / f"{y}.csv"), str(tmp_path / "out.csv")], capture_output=True, text=True).returncode
    assert run("a", "b") == 0 and len(list(csv.reader(open(tmp_path / "out.csv")))) == 1
    assert run("a", "c") == 1                                              # the same recipes, another recipe_processing row
    assert {r["only in"] for r in csv.DictReader(open(tmp_path / "out.csv"))} == {"A", "B"}


def test_missing_address_is_a_difference(tmp_path):
    part(tmp_path / "a", 0, [("1", "https://a.com/1", 1), ("2", "https://a.com/2", 1)])
    part(tmp_path / "b", 0, [("1", "https://a.com/1", 1)])
    for w in "ab":
        rc.write(tmp_path / w, tmp_path / f"{w}.csv")
    assert [r[:2] for r in rc.compare(tmp_path / "a.csv", tmp_path / "b.csv", tmp_path / "o.csv")] == [("https://a.com/2", "A")]


@pytest.mark.parametrize("table", ["pushed", "push_dead"])
def test_a_push_table_stops_the_tool(tmp_path, table):
    part(tmp_path / "w", 0, [("1", "https://a.com/1", 1)], extra=table)
    with pytest.raises(SystemExit, match=table):
        rc.write(tmp_path / "w", tmp_path / "a.csv")
