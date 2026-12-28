"""tools/flow_map_lines.py and tools/line_trace.py on fixtures; state/phase5.db is not read."""
import csv
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import flow_map_lines as fml
import line_trace as lt

LINES = {"non-Latin text": {"raw": "1 cup gram flour (बेसन)", "food": "gram flour"},
         "heading": {"raw": "For the sauce", "no_food_reason": "heading"},
         "brand": {"raw": "2 cups Almond Breeze", "food": "almond milk"},
         "optional": {"raw": "1 tsp chili", "food": "chili", "optional": True},
         "and / or after a comma": {"raw": "1 onion, peeled and chopped", "food": "onion"},
         "amount range": {"raw": "2-3 cloves garlic", "food": "garlic"},
         "brackets": {"raw": "1 can (400 g) tuna", "food": "tuna"},
         "or": {"raw": "1 cup milk or cream", "food": "milk"},
         "and": {"raw": "1 tsp salt and pepper", "food": "salt"},
         "no amount or to taste": {"raw": "Salt", "food": "salt"},
         "qualifier word": {"raw": "1 cup frozen corn", "food": "corn", "qualifiers": [{"word": "frozen"}]},
         "food on more than one master list": {"raw": "1 cup coconut", "food": "coconut"},
         "comma": {"raw": "1 egg, beaten", "food": "egg"},
         "plural": {"raw": "2 carrots", "food": "carrots"}}


@pytest.fixture
def store(tmp_path):
    m = tmp_path / "masters"
    (m / "helper-files").mkdir(parents=True)
    (m / "FRUIT.csv").write_text("food\nCoconut\nfig\n")
    (m / "OILS.csv").write_text("food\ncoconut\n")
    (m / "helper-files/PLURALS.csv").write_text("word,language,singular,kind\nmolasses,en,,not-plural\n")
    (m / "helper-files/JUNK-BRANDS.csv").write_text("brand,source,note\nalmond breeze,,\n")
    db = tmp_path / "phase5.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE recipes (url, language, ingredients)")
    for i in range(1, 5):
        lines = [*LINES.values(), {"raw": f"{i} cups fig, only once"}]
        if i == 1:
            lines.append({"raw": "1 cup water", "food": "water"})
        con.execute("INSERT INTO recipes VALUES (?, 'en', ?)", (f"https://a.com/{i}", json.dumps(lines, ensure_ascii=False)))
    con.execute("INSERT INTO recipes VALUES ('https://a.com/it', 'it', ?)", (json.dumps([{"raw": "sale, q.b."}] * 2),))
    con.commit()
    con.close()
    return tmp_path, db, m


def test_one_line_for_each_case(store):
    tmp, db, m = store
    assert fml.main(["--per-case", "1"], db, m, tmp / "out") == 0
    rows = list(csv.DictReader(open(tmp / "out/trace-lines.csv", newline="")))
    by_case = {r["case"]: r for r in rows}
    assert set(by_case) == set(LINES)
    assert by_case["comma"]["line"] == "1 cups fig, only once"
    assert by_case["comma"]["recipes"] == "1"
    assert all(r["recipes"] in {"1", "4"} for r in rows)


def test_rare_and_common_lines_for_a_case(store):
    tmp, db, m = store
    assert fml.main(["--per-case", "2"], db, m, tmp / "out") == 0
    rows = [r for r in csv.DictReader(open(tmp / "out/trace-lines.csv", newline="")) if r["case"] == "comma"]
    assert {r["line"] for r in rows} == {"1 cups fig, only once", "1 egg, beaten"}
    assert {r["recipes"] for r in rows} == {"1", "4"}


def test_extra_lines_and_empty_cases(store, capsys):
    tmp, db, m = store
    extra = tmp / "extra.txt"
    extra.write_text("3 cups fig, only once\nnot in any recipe\n")
    assert fml.main(["--per-case", "1", "--extra", str(extra)], db, m, tmp / "out") == 1
    rows = list(csv.reader(open(tmp / "out/trace-lines.csv", newline="")))
    assert rows[-1][:4] == ["extra", "3 cups fig, only once", "1", "https://a.com/3"]
    assert "extra line in no English recipe: not in any recipe" in capsys.readouterr().out
    con = sqlite3.connect(db)
    con.execute("DELETE FROM recipes WHERE url <> 'https://a.com/1'")          # every line now in one recipe only
    con.commit()
    con.close()
    assert fml.main([], db, m, tmp / "out") == 0
    rows = list(csv.DictReader(open(tmp / "out/trace-lines.csv", newline="")))
    assert rows and all(r["recipes"] == "1" for r in rows)


PLACES = {("step.py", "read"): ("line", "raw"), ("step.py", "clean"): ("text", None), ("step.py", "rare"): ("x", None)}
STEP = """def read(line):
    line["food"] = clean(line["raw"])
    return check(line["food"])

def clean(text):
    return text.replace("2 cups chopped ", "")

def check(food):
    return None
"""


def test_merge_check_coverage(tmp_path):
    (tmp_path / "lines.csv").write_text("line\n2 cups chopped onions\n")
    (tmp_path / "step.py").write_text(STEP)
    (tmp_path / "go.py").write_text(
        f"import sys\nsys.path[:0] = [{str(ROOT / 'tools/trace')!r}, {str(tmp_path)!r}]\nimport run_traced\n"
        f"run_traced.install('t/p0/capture', 'lines.csv', 'go.py', root={str(tmp_path.resolve())!r}, entries={PLACES!r})\n"
        "import step\nstep.read({'raw': '2 cups chopped onions'})\n")
    subprocess.run([sys.executable, "go.py"], cwd=tmp_path.resolve(), check=True)
    fm = tmp_path / "map"
    rows = lt.merge(tmp_path / "t", fm / "trace-calls.csv")
    assert [(r[0], r[2], r[4], r[6], r[11]) for r in rows] == [
        ("p0/capture", 1, "in the arguments", "read", "arguments changed"), ("p0/capture", 2, "inside such a call", "clean", "value given back"),
        ("p0/capture", 3, "inside such a call", "check", "no change")]
    assert {r[3] for r in rows} == {"2 cups chopped onions"} and json.loads(json.loads(rows[0][10])["line"])["food"] == "onions"
    (fm / "05-capture.md").write_text("Reads a line (`step.py:read`), then cleans it (`step.py:clean:5`). `step.py:gone` is old.\n")
    (fm / "10-push.md").write_text("`step.py:clean`\n")
    assert lt.check(fm, tmp_path) == [("traced, not in the map", "step.py", "check", ""), ("in the map, not in the code", "step.py", "gone", "05-capture.md")]
    (fm / "05-capture.md").write_text("`step.py:read` `step.py:clean` `step.py:check`\n")
    assert lt.check(fm, tmp_path) == [] and lt.coverage(fm) == []
    (tmp_path / "step.py").write_text(STEP + "\ndef rare(x):\n    return x\n")
    (fm / "05-capture.md").write_text("`step.py:read` `step.py:clean` `step.py:check` `step.py:rare`\n")
    assert lt.check(fm, tmp_path) == [] and lt.coverage(fm) == [("step.py", "rare", "did not run", "05-capture.md")]


def test_coverage_writes_every_english_line(store):
    tmp, db, m = store
    assert fml.main(["--per-case", "2"], db, m, tmp / "out", tmp / "cover") == 0
    assert not (tmp / "cover").exists()
    examples = list(csv.DictReader(open(tmp / "out/trace-lines.csv", newline="")))
    assert fml.main(["--per-case", "2", "--coverage"], db, m, tmp / "out", tmp / "cover") == 0
    again = list(csv.DictReader(open(tmp / "out/trace-lines.csv", newline="")))
    assert again == examples
    rows = list(csv.DictReader(open(tmp / "cover/coverage-lines.csv", newline="")))
    lines = {r["line"] for r in rows}
    assert "1 cup water" in lines and "1 cups fig, only once" in lines
    assert "sale, q.b." not in lines
    water = next(r for r in rows if r["line"] == "1 cup water")
    assert water["cases"] == "" and water["recipes"] == "1"
    once = next(r for r in rows if r["line"] == "1 cups fig, only once")
    assert once["recipes"] == "1" and "comma" in once["cases"]
    counts = {r["measure"]: r["count"] for r in csv.DictReader(open(tmp / "cover/coverage-counts.csv", newline=""))}
    assert counts["English recipes"] == "4" and counts["distinct lines"] == str(len(rows))
    assert int(counts["lines found in one recipe"]) >= 2


def coverage_trace(tmp_path, folder, body):
    (tmp_path / "cover.csv").write_text('line,cases\n2 cups chopped onions,plural\nrare line here,\n"left out, on purpose",comma\n')
    (tmp_path / "step.py").write_text(STEP + "\ndef rare(x):\n    return x\n\ndef whole(r):\n    return r\n")
    (tmp_path / "go.py").write_text(
        f"import sys\nsys.path[:0] = [{str(ROOT / 'tools/trace')!r}, {str(tmp_path)!r}]\nimport run_traced\n"
        f"run_traced.install({folder!r}, None, 'go.py', root={str(tmp_path.resolve())!r}, coverage='cover.csv', entries={PLACES!r})\n"
        f"import step\nstep.whole([])\n{body}\n")
    subprocess.run([sys.executable, "go.py"], cwd=tmp_path.resolve(), check=True)


def test_coverage_of_two_batches(tmp_path):
    coverage_trace(tmp_path, "b1/trace/p0/capture", "step.read({'raw': '2 cups chopped onions'})")
    coverage_trace(tmp_path, "b2/trace/p0/capture", "step.rare('rare line here')\nstep.check('x')")
    fm, folders = tmp_path / "map", [tmp_path / "b1/trace", tmp_path / "b2/trace"]
    rows, none, missed = lt.merge_coverage(folders, fm, tmp_path / "cover.csv", steps=("capture", "raw"))
    assert rows == [("no case", "capture", "step.py", "rare", "rare line here"), *(("plural", "capture", "step.py", f, "2 cups chopped onions")
                                                                                 for f in ("check", "clean", "read"))]
    assert none == [("capture", "step.py", "check", "yes"), ("capture", "step.py", "whole", "no")]
    assert missed == [("2 cups chopped onions", "raw"), ("rare line here", "raw"), ("left out, on purpose", "capture; raw")]
    (fm / "05-capture.md").write_text("`step.py:read` `step.py:check` `step.py:rare` `step.py:whole` `step.py:gone`\n")
    assert lt.coverage(fm) == [("step.py", "gone", "did not run", "05-capture.md"), ("step.py", "whole", "ran, no line recognised", "05-capture.md")]
    assert lt.merge_coverage(folders[:1], fm)[2] is None                                 # not all batches: lines not seen are not listed


def test_no_trace_stops(tmp_path):
    with pytest.raises(SystemExit):
        lt.merge(tmp_path, tmp_path / "out.csv")
    with pytest.raises(SystemExit):
        lt.check(tmp_path)


def test_a_saved_trace_is_read_with_the_new_name_of_a_migrated_file(tmp_path, monkeypatch):
    import line_trace
    (tmp_path / "docs/results").mkdir(parents=True)
    (tmp_path / "docs/results/v0.1-removed-files.csv").write_text("file,replaced by\nold/a.py,new/a.py\nold/gone.py,\n")
    names = line_trace.moved(tmp_path)
    assert names == {"old/a.py": "new/a.py"}
    monkeypatch.setattr(line_trace, "moved", lambda: names)
    (tmp_path / "x.csv").write_text("file,function\nold/a.py,f\nb.py,g\n")
    assert line_trace.pairs(tmp_path / "x.csv") == {("new/a.py", "f"), ("b.py", "g")}
