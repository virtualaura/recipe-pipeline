"""tools/trace/run_traced.py on fixture scripts: same start as without the tracer, pool workers recorded, calls recorded."""
import ast
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TRACER = ROOT / "tools/trace/run_traced.py"
PYTHONS = [p for p in (sys.executable, "/usr/bin/python3") if Path(p).exists()]
STATE = "import json, sys\nprint(json.dumps([tuple(sys.flags), sys.path, sys.argv[1:], __name__, __file__]))\n"
POOL = """import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
HERE = str(Path(__file__).resolve().parent)

def job(n):
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import only_in_worker
    return only_in_worker.double(n)

if __name__ == "__main__":
    with ProcessPoolExecutor(2) as ex:
        print(list(ex.map(job, [1, 2, 3])))
"""


def run(cmd, cwd):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "PYTEST", "COV"))}
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stderr
    return p.stdout


def events(folder):
    return [json.loads(line) for f in sorted(Path(folder).rglob("*.jsonl")) for line in open(f, encoding="utf-8")]


@pytest.mark.parametrize("python", PYTHONS)
@pytest.mark.parametrize("flag", [[], ["-I"]])
def test_script_starts_the_same_with_and_without_the_tracer(tmp_path, python, flag):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub/state.py").write_text(STATE)
    plain = run([python, *flag, "sub/state.py", "a", "b"], tmp_path)
    assert run([python, *flag, TRACER, tmp_path / "t1", "sub/state.py", "a", "b"], tmp_path) == plain
    # -I given after the folder: the tracer restarts itself with it
    assert run([python, TRACER, tmp_path / "t2", *flag, "sub/state.py", "a", "b"], tmp_path) == plain
    assert not [e for e in events(tmp_path) if e["ev"] == "trace error"]


@pytest.mark.parametrize("python", PYTHONS)
def test_tracer_given_as_a_relative_path(tmp_path, python):
    (tmp_path / "work.py").write_text("import os\nos.chdir('/')\nimport colorsys\nopen(__file__).close()\n")
    run([python, os.path.relpath(TRACER, tmp_path.resolve()), "t", "work.py"], tmp_path.resolve())
    got = [(Path(e["path"]).name, e["how"]) for e in events(tmp_path / "t") if e["ev"] == "open"]
    assert ("work.py", "import") in got and ("work.py", "read") in got and ("colorsys.py", "import") in got


@pytest.mark.parametrize("python", PYTHONS)
def test_module_starts_the_same_with_and_without_the_tracer(tmp_path, python):
    (tmp_path / "pack").mkdir()
    (tmp_path / "pack/__init__.py").write_text("")
    (tmp_path / "pack/state.py").write_text(STATE)
    plain = run([python, "-m", "pack.state", "a"], tmp_path)
    assert run([python, TRACER, tmp_path / "t", "-m", "pack.state", "a"], tmp_path) == plain


@pytest.mark.parametrize("python", PYTHONS)
@pytest.mark.parametrize("flag", [[], ["-I"]])
@pytest.mark.parametrize("cached", [False, True])
def test_module_imported_only_in_a_pool_worker_is_recorded(tmp_path, python, flag, cached):
    (tmp_path / "pool.py").write_text(POOL)
    (tmp_path / "only_in_worker.py").write_text("def double(n):\n    return 2 * n\n")
    if cached:                                                 # loaded from __pycache__: still recorded as the .py file
        assert run([python, *flag, "pool.py"], tmp_path) == "[2, 4, 6]\n"
    assert run([python, *flag, TRACER, tmp_path / "t", "pool.py"], tmp_path) == "[2, 4, 6]\n"
    got = events(tmp_path / "t")
    assert {e["role"] for e in got if e["ev"] == "process"} == {"main", "pool worker"}
    assert {"ev": "open", "path": str((tmp_path / "only_in_worker.py").resolve()), "how": "import"} in \
        [{**e, "path": str(Path(e["path"]).resolve())} if e["ev"] == "open" else e for e in got]
    assert not [e for e in got if e["ev"] == "trace error"]


@pytest.mark.parametrize("python", PYTHONS)
def test_pool_worker_of_a_module_target_is_recorded(tmp_path, python):
    (tmp_path / "pack").mkdir()
    (tmp_path / "pack/__init__.py").write_text("")
    (tmp_path / "pack/pool.py").write_text(POOL)
    (tmp_path / "pack/only_in_worker.py").write_text("def double(n):\n    return 2 * n\n")
    assert run([python, TRACER, tmp_path / "t", "-m", "pack.pool"], tmp_path) == "[2, 4, 6]\n"
    assert any(e["ev"] == "open" and e["path"].endswith("pack/only_in_worker.py") and e["how"] == "import" for e in events(tmp_path / "t"))


@pytest.mark.parametrize("python", PYTHONS)
def test_events(tmp_path, python):
    (tmp_path / "in.txt").write_text("x")
    (tmp_path / "work.py").write_text(
        "import os, sqlite3, subprocess, sys\n"
        "open('in.txt').read(); open('in.txt').read()\n"
        "open('gone.txt', 'w').close(); os.remove('gone.txt')\n"
        "open('tmp.txt', 'a').close(); os.replace('tmp.txt', 'final.txt')\n"
        "sqlite3.connect('a.db').close()\n"
        "sqlite3.connect('file:a.db?mode=ro', uri=True).close()\n"
        "subprocess.run([sys.executable, '-c', 'pass', 'secret-word'])\n")
    run([python, TRACER, tmp_path / "t", "work.py"], tmp_path)
    got = [(e["ev"], Path(e["path"]).name, e["how"]) for e in events(tmp_path / "t") if e["ev"] in ("open", "connect", "remove")]
    assert got.count(("open", "in.txt", "read")) == 1
    for want in (("open", "gone.txt", "write"), ("remove", "gone.txt", ""), ("open", "final.txt", "write"),
                 ("connect", "a.db", "read and write"), ("connect", "a.db", "read only"), ("open", "work.py", "import")):
        assert want in got
    text = "".join(f.read_text() for f in (tmp_path / "t").glob("*.jsonl"))
    assert '"ev": "start"' in text and "secret-word" not in text


@pytest.mark.parametrize("python", PYTHONS)
def test_exit_code_and_error_stay(tmp_path, python):
    (tmp_path / "stop.py").write_text("import sys\nsys.exit(3)\n")
    assert subprocess.run([python, str(TRACER), str(tmp_path / "t"), "stop.py"], cwd=tmp_path).returncode == 3


GO = """import sys
sys.path.insert(0, {root!r})
import importlib.util
spec = importlib.util.spec_from_file_location("run_traced", {tracer!r})
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ENTRIES = {{("steps.py", "one"): ("line", "raw"), ("steps.py", "clean"): ("text", None)}}
if __name__ == "__main__":
    m.install({out!r}, {calls!r}, "fixture", root={root!r}, coverage={cover!r}, entries=ENTRIES)
    import steps
"""
STEPS = """def recipe(r, table=None):
    for line in r["ingredients"]:
        one(line, table)

def one(line, table=None):
    line["food"] = clean(line["raw"].split(" ", 2)[-1])

def clean(text):
    return strip(text)

def strip(text):
    return text.strip()

def fails(line):
    raise ValueError(line)

def pages(rows):
    for r in rows:
        one(r)
        yield r

def job(raw):
    one({"raw": raw})
    return raw
"""


def follow(tmp_path, python, body, calls=None, cover=None):
    """The trace rows of `body`, run on STEPS with named places one (field raw of line) and clean (text)."""
    root = tmp_path.resolve()
    (root / "steps.py").write_text(STEPS)
    for name, text in (("calls.csv", calls), ("cover.csv", cover)):
        if text:
            (root / name).write_text(text)
    go = GO.format(root=str(root), tracer=str(TRACER), out=str(root / "t"), calls=str(root / "calls.csv") if calls else None,
                   cover=str(root / "cover.csv") if cover else None)
    (root / "main.py").write_text(go + "".join(f"    {x}\n" for x in body.splitlines()))
    run([python, "main.py"], root)
    got = events(root / "t")
    assert not [e for e in got if e["ev"] == "trace error"]
    return got


def reached(got):
    return {(e["kind"], e["function"], e["line"]) for e in got if e["ev"] == "reached"}


@pytest.mark.parametrize("python", PYTHONS)
def test_a_line_is_followed_through_cleaned_text(tmp_path, python):
    got = follow(tmp_path, python, 'steps.recipe({"ingredients": [{"raw": "2 cups chopped  onions"}, {"raw": "1 egg"}]})\nsteps.strip("water")',
                 calls="line\n2 cups chopped onions\nsalt\n")
    calls = [e for e in got if e["ev"] == "call"]
    assert [(e["function"], e["inside"], e["lines"]) for e in calls] == [
        ("one", None, {"2 cups chopped onions": "line"}), ("clean", 1, {}), ("strip", 2, {})]      # nothing for "1 egg", not an example
    back = {e["call"]: e for e in got if e["ev"] == "return"}
    assert '"food": "chopped  onions"' in back[1]["changed"]["line"] and back[3]["value"] == '"chopped  onions"'
    assert {e["function"] for e in got if e["ev"] == "no line"} == {"recipe", "strip"}             # strip("water"): outside any line


@pytest.mark.parametrize("python", PYTHONS)
def test_cleaned_text_that_is_another_line_does_not_switch(tmp_path, python):
    lists = "line,cases\n1 tsp salt,comma\nsalt,no amount or to taste\n"
    got = follow(tmp_path, python, 'steps.one({"raw": "1 tsp salt"})', calls=lists, cover=lists)
    assert [e["line"] for e in got if e["ev"] == "seen"] == ["1 tsp salt"]
    assert reached(got) == {("comma", f, "1 tsp salt") for f in ("one", "clean", "strip")}
    assert [e["lines"] for e in got if e["ev"] == "call"] == [{"1 tsp salt": "line"}, {}, {}]


@pytest.mark.parametrize("python", PYTHONS)
def test_a_table_in_the_arguments_gives_no_line(tmp_path, python):
    lists = "line,cases\n1 tsp salt,\n" + "".join(f"{i} cups flour,\n" for i in range(300))
    for n in (3, 300):
        (tmp_path / str(n)).mkdir()
        got = follow(tmp_path / str(n), python, f'table = {{(f"{{i}} cups flour", False): {{"raw": f"{{i}} cups flour"}} for i in range({n})}}\n'
                     'steps.one({"raw": "1 tsp salt"}, table)', calls=lists, cover=lists)
        assert [e["line"] for e in got if e["ev"] == "seen"] == ["1 tsp salt"]
        assert {x[2] for x in reached(got)} == {"1 tsp salt"}
    assert next(e for e in got if e["ev"] == "call")["arguments"]["table"] == "<dict of 300 entries>"


@pytest.mark.parametrize("python", PYTHONS)
def test_coverage_writes_each_fact_once(tmp_path, python):
    got = follow(tmp_path, python, 'for raw in ["1 onion, chopped", "2 eggs", "3 eggs", "2 eggs", "not listed"] * 3:\n    steps.one({"raw": raw})',
                 cover='line,cases\n"1 onion, chopped",comma; and\n2 eggs,\n3 eggs,\n')
    assert [e["line"] for e in got if e["ev"] == "seen"] == ["1 onion, chopped", "2 eggs", "3 eggs", "not listed"]
    rows = [(e["kind"], e["function"], e["line"]) for e in got if e["ev"] == "reached"]
    assert len(rows) == len(set(rows)) == 12 and set(rows) == {(k, f, x) for f in ("one", "clean", "strip") for k, x in (
        ("comma", "1 onion, chopped"), ("and", "1 onion, chopped"), ("no case", "2 eggs"), ("not in the list", "not listed"))}
    assert not [e for e in got if e["ev"] == "call"]


@pytest.mark.parametrize("python", PYTHONS)
def test_the_line_ends_after_an_error_and_between_pages(tmp_path, python):
    body = ('try:\n    steps.one({"raw": 5})\nexcept AttributeError:\n    pass\n'
            'for p in steps.pages([{"raw": "2 eggs"}, {"raw": "3 pears"}]):\n    steps.strip("between")')
    got = follow(tmp_path, python, body, cover="line,cases\n2 eggs,\n3 pears,\n")
    assert [e["line"] for e in got if e["ev"] == "seen"] == ["2 eggs", "3 pears"]
    assert {e["function"] for e in got if e["ev"] == "no line"} == {"one", "pages", "strip"}


@pytest.mark.parametrize("python", PYTHONS)
def test_a_pool_worker_follows_lines_too(tmp_path, python):
    body = 'from concurrent.futures import ProcessPoolExecutor\nwith ProcessPoolExecutor(1) as ex:\n    list(ex.map(steps.job, ["2 eggs"]))'
    got = follow(tmp_path, python, body, cover="line,cases\n2 eggs,\n")
    assert reached(got) == {("no case", f, "2 eggs") for f in ("one", "clean", "strip")}


def test_every_named_place_is_in_the_code():
    sys.path.insert(0, str(TRACER.parent))
    import run_traced
    for (file, function), (argument, _) in run_traced.ENTRIES.items():
        found = [n for n in ast.parse((ROOT / file).read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef) and n.name == function]
        assert len(found) == 1 and argument in [a.arg for a in found[0].args.args], (file, function, argument)


def test_calls_through_the_command_reach_repository_files(tmp_path):
    (tmp_path / "lines.csv").write_text("line\n1 cup sugar\n")
    (tmp_path / "go.py").write_text(f"import sys\nsys.path.insert(0, {str(ROOT)!r})\nfrom phase5.line_heading import is_heading\nis_heading('1 cup sugar')\n")
    run([sys.executable, TRACER, tmp_path / "t", "--calls", tmp_path / "lines.csv", "go.py"], tmp_path)
    calls = [e for e in events(tmp_path / "t") if e["ev"] == "call"]
    assert ("phase5/line_heading.py", "is_heading") in [(e["file"], e["function"]) for e in calls]
