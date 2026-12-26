"""tools/review_copies.py with the pipeline's own review scripts, on two small parts."""
import csv
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import review_copies as rc

HEAD = "classification,classification_2,food,rank,recipes,path,path2,example_line_1,example_line_2,example_line_3,note,review,validated"
OLD = "CC 2026-12-06: step 6, run-06DEC-v3_8/leftover, build_to_classify_v2.py"


def heading(raw, n):
    return {"raw": raw, "no_food_reason": "heading", "occurrences": n}


def food(raw, phrase, **more):
    return {"raw": raw, "phrase": phrase, "food": phrase, "occurrences": 2, "state": "unknown", "optional": False, **more}


@pytest.fixture
def run(tmp_path):
    masters = tmp_path / "masters"
    (masters / "not-main").mkdir(parents=True)
    (masters / "JUNK.csv").write_text(HEAD + "\n")
    for n in ("TIES", "LEFTOVERS", "UNCLEAR"):
        (masters / f"not-main/{n}.csv").write_text(HEAD + "\n")
    (masters / "not-main/TO-CLASSIFY.csv").write_text(f'{HEAD}\nTO-CLASSIFY,,stock,,9,,,1 cup stock,,,PO: ask the site,"{OLD}",\n')
    work = tmp_path / "work"
    recipes = {0: [("https://b.com/2", ["Sauce", "1 cup stock"])], 1: [("https://a.com/1", ["2 cups tahoon", "Sauce"])]}
    lines = {0: [heading("Sauce", 1), food("1 cup stock", "stock", quantity="1")],
             1: [heading("Sauce", 1), food("2 cups tahoon", "tahoon", quantity="2")]}
    for n in (0, 1):
        (work / f"p{n}/load").mkdir(parents=True)
        (work / f"p{n}/leftover").mkdir()
        db = sqlite3.connect(work / f"p{n}/load/recipes.db")
        db.execute("CREATE TABLE recipes (id, url, language, ingredients)")
        db.executemany("INSERT INTO recipes VALUES ('x', ?, 'en', ?)", [(u, json.dumps([{"raw": x} for x in raws])) for u, raws in recipes[n]])
        db.commit()
        db.close()
        (work / f"p{n}/leftover/lines.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines[n]))
        for f, col in (("MIXED.csv", "printed_line,optional,domain"), ("UNCLEAR-LINES.csv", "printed_line,optional,domain,phrase")):
            (work / f"p{n}/leftover/{f}").write_text(col + "\n")
    yield tmp_path, work, masters
    rc.rec.TRACE = None


def digest(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*")) if p.is_file()}


def rows(folder, name):
    return list(csv.DictReader(open(folder / f"not-main/{name}.csv", newline="")))


def test_write(run):
    tmp, work, masters = run
    before = digest(masters)
    live = digest(ROOT / "input/masters/not-main")
    assert rc.write(work, masters, tmp / "a", tmp / "trace") == {"TIES": 0, "TO-CLASSIFY": 2, "LEFTOVERS": 0, "UNCLEAR": 0, "HEADINGS": 1}
    assert digest(masters) == before and digest(ROOT / "input/masters/not-main") == live
    h = rows(tmp / "a", "HEADINGS")[0]
    assert h["classification_3"] == "LAST-ROW"                               # last line only in the recipe of the second part
    assert (h["example_url_1"], h["example_url_2"]) == ("https://a.com/1", "https://b.com/2")      # by address, not by part
    got = {r["food"]: r for r in rows(tmp / "a", "TO-CLASSIFY")}
    assert got["stock"]["note"] == "PO: ask the site" and got["stock"]["review"] == OLD             # carried over
    assert rc.RUN in got["tahoon"]["review"]
    assert {p.name for p in (tmp / "trace").rglob("*") if p.is_dir()} >= {"build_to_classify_v15", "write_headings_csv_v15"}
    with pytest.raises(SystemExit, match="exists"):
        rc.write(work, masters, tmp / "a")


def edit(folder, name, old, new):
    p = folder / f"not-main/{name}.csv"
    text = p.read_text()
    assert old in text
    p.write_text(text.replace(old, new))


def test_compare(run):
    tmp, work, masters = run
    rc.write(work, masters, tmp / "a")
    rc.write(work, masters, tmp / "b")
    assert rc.compare(tmp / "a", tmp / "b", tmp / "d.csv") == []
    # another day, another work folder and scripts without a version in the name: no difference
    edit(tmp / "b", "TO-CLASSIFY", "build_to_classify_v15.py", "build_to_classify.py")
    edit(tmp / "b", "TO-CLASSIFY", "work/leftover-all", "v0.1-check-capture/leftover-all")
    edit(tmp / "b", "HEADINGS", "write_headings_csv_v15.py", "write_headings_csv.py")
    assert rc.compare(tmp / "a", tmp / "b", tmp / "d.csv") == []
    # a carried stamp or a PO note that changes is a difference
    edit(tmp / "b", "TO-CLASSIFY", "run-06DEC-v3_8", "run-07DEC-v3_9")
    edit(tmp / "b", "TO-CLASSIFY", "PO: ask the site", "no master row")
    assert {r[2] for r in rc.compare(tmp / "a", tmp / "b", tmp / "d.csv")} == {"review", "note"}
    edit(tmp / "b", "HEADINGS", "LAST-ROW", "")
    assert [r[0] for r in rc.compare(tmp / "a", tmp / "b", tmp / "d.csv")].count("HEADINGS") == 1


def test_an_incomplete_part_stops(run):
    tmp, work, masters = run
    (work / "p1/leftover/lines.jsonl").rename(work / "p1/leftover/other")
    with pytest.raises(SystemExit, match="not complete"):
        rc.write(work, masters, tmp / "a")
