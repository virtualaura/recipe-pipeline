"""tools/trace/run_traced.py on fixture scripts: same start as without the tracer, pool workers recorded, calls recorded."""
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


CALLS = """import sys
sys.path.insert(0, {root!r})
import importlib.util
spec = importlib.util.spec_from_file_location("run_traced", {tracer!r})
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.install({out!r}, {lines!r}, "fixture", root={root!r})
import steps
steps.recipe({{"ingredients": [{{"raw": "2 cups chopped  onions"}}, {{"raw": "salt"}}, {{"raw": "1 egg"}}]}})
steps.apart("water")
steps.apart("a pinch of salt")
"""
STEPS = """def recipe(r):
    for line in r["ingredients"]:
        one(line)

def one(line):
    line["food"] = clean(line["raw"].split(" ", 2)[-1])

def clean(text):
    return strip(text)

def strip(text):
    return text.strip()

def apart(text):
    return text
"""


@pytest.mark.parametrize("python", PYTHONS)
def test_call_on_derived_text_is_recorded(tmp_path, python):
    root = tmp_path.resolve()
    (root / "lines.csv").write_text("line\n2 cups chopped onions\nsalt\n")
    (root / "steps.py").write_text(STEPS)
    (root / "main.py").write_text(CALLS.format(root=str(root), tracer=str(TRACER), out=str(root / "t"), lines=str(root / "lines.csv")))
    run([python, "main.py"], root)
    got = events(root / "t")
    calls = [e for e in got if e["ev"] == "call"]
    names = [(e["function"], e["lines"]) for e in calls]
    assert names[0] == ("recipe", {"2 cups chopped onions": "list", "salt": "list"})
    assert names[1] == ("one", {"2 cups chopped onions": "line"})
    assert ("clean", {}) in names and ("strip", {}) in names       # they get "chopped  onions" only, inside `one`
    assert next(e for e in calls if e["function"] == "strip")["inside"] == next(e for e in calls if e["function"] == "clean")["call"]
    assert "apart" not in [n for n, _ in names]                    # another text, and a short line that is only a part of a text
    back = {e["call"]: e for e in got if e["ev"] == "return"}
    assert '"food": "chopped  onions"' in back[calls[1]["call"]]["changed"]["line"]
    assert not [e for e in got if e["ev"] == "trace error"]


def test_calls_through_the_command_reach_repository_files(tmp_path):
    (tmp_path / "lines.csv").write_text("line\n1 cup sugar\n")
    (tmp_path / "go.py").write_text(f"import sys\nsys.path.insert(0, {str(ROOT)!r})\nfrom phase5.line_heading import is_heading\nis_heading('1 cup sugar')\n")
    run([sys.executable, TRACER, tmp_path / "t", "--calls", tmp_path / "lines.csv", "go.py"], tmp_path)
    calls = [e for e in events(tmp_path / "t") if e["ev"] == "call"]
    assert ("phase5/line_heading.py", "is_heading") in [(e["file"], e["function"]) for e in calls]


COVER = """import sys
sys.path.insert(0, {root!r})
import importlib.util
spec = importlib.util.spec_from_file_location("run_traced", {tracer!r})
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.install({out!r}, {lines!r}, "fixture", root={root!r}, coverage={cover!r})
import steps
steps.recipe({{"ingredients": [{{"raw": "2 cups chopped  onions"}}, {{"raw": "salt"}}]}})
steps.one({{"raw": "rare coverage line"}})
"""


@pytest.mark.parametrize("python", PYTHONS)
def test_coverage_records_a_compact_row_and_calls_keep_full_rows(tmp_path, python):
    root = tmp_path.resolve()
    (root / "lines.csv").write_text("line\n2 cups chopped onions\n")
    (root / "cover.csv").write_text("line\n2 cups chopped onions\nrare coverage line\nsalt\n")
    (root / "steps.py").write_text(STEPS)
    (root / "main.py").write_text(COVER.format(root=str(root), tracer=str(TRACER), out=str(root / "t"),
                                               lines=str(root / "lines.csv"), cover=str(root / "cover.csv")))
    run([python, "main.py"], root)
    got = events(root / "t")
    calls = [e for e in got if e["ev"] == "call"]
    cover = [e for e in got if e["ev"] == "coverage"]
    assert calls and all("arguments" in e for e in calls)
    assert {e["line"] for e in cover} >= {"2 cups chopped onions", "rare coverage line"}
    assert any(e["function"] == "clean" and e["line"] == "2 cups chopped onions" for e in cover)
    assert any(e["function"] == "one" and e["line"] == "rare coverage line" for e in cover)
    assert not any("arguments" in e for e in cover)
    assert not [e for e in got if e["ev"] == "trace error"]
