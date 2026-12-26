"""tools/used_files.py, chain_inventory.py and chain_functions.py on a small repository in a temporary folder."""
import csv
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def repo(tmp_path, files, used):
    for name, text in files.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    for t in ("chain_inventory.py", "chain_functions.py", "used_files.py"):
        (tmp_path / "tools").mkdir(exist_ok=True)
        shutil.copy(ROOT / "tools" / t, tmp_path / "tools" / t)
    (tmp_path / "docs/results").mkdir(parents=True)
    (tmp_path / "docs/port").mkdir()
    (tmp_path / "docs/port/used-files.csv").write_text("file,used,reached from\n" + "".join(f"{f},1,command\n" for f in used))
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)


def run(tmp_path, tool):
    return subprocess.run([sys.executable, str(tmp_path / "tools" / tool)], cwd=tmp_path, capture_output=True, text=True)


def table(tmp_path, name):
    return list(csv.DictReader(open(tmp_path / "docs/results" / name, newline="")))


def test_an_imported_function_is_not_a_module(tmp_path):
    repo(tmp_path, {
        "lane/main.py": "from lane.optional_v15 import optional\nfrom lane import words\nfrom . import near\nfrom flat import helper\n",
        "lane/optional_v15.py": "def optional(x):\n    return x\n", "lane/optional.py": "def optional(x):\n    return x\n",
        "lane/words.py": "A = 1\n", "lane/near.py": "B = 1\n", "other/flat/helper.py": "C = 1\n", "lane/helper.py": "D = 1\n"}, ["lane/main.py"])
    assert run(tmp_path, "chain_inventory.py").returncode == 0
    rows = {r["file"]: r for r in table(tmp_path, "version-chains.csv")}
    assert rows["lane/main.py"]["project modules it imports"].split() == ["helper", "near", "optional_v15", "words"]
    reached = {f for f, r in rows.items() if r["reached by a pipeline command"] == "yes"}
    assert "lane/optional.py" not in reached and {"lane/optional_v15.py", "lane/words.py", "lane/near.py", "other/flat/helper.py"} <= reached


def test_equal_functions_that_read_different_values(tmp_path):
    body = "{imp}\nUNITS = {units!r}\nLINE = UNITS + 'x'\nSAME = 1\n\ndef number(x):\n    return UNITS, x\n\ndef line(x):\n    return LINE, x\n\n" \
           "def tidy(x):\n    return clean(x)\n\ndef plain(SAME_ARG):\n    UNITS = SAME\n    return UNITS\n\ndef other():\n    return {n}\n"
    repo(tmp_path, {"lane/main.py": "from lane import amounts, amounts_v2\n",
                    "lane/amounts.py": body.format(imp="from lane.text import clean", units="cup", n=1),
                    "lane/amounts_v2.py": body.format(imp="from lane.text_b import clean", units="cups", n=2),
                    "lane/text.py": "def clean(x):\n    return x\n", "lane/text_b.py": "def clean(x):\n    return x\n"}, ["lane/main.py"])
    assert run(tmp_path, "chain_inventory.py").returncode == 0
    done = run(tmp_path, "chain_functions.py")
    assert done.returncode == 0, done.stderr
    values = {r["name"]: r for r in table(tmp_path, "chain-module-values.csv")}
    assert set(values) == {"UNITS", "LINE", "clean"}
    assert values["UNITS"]["same-code functions that read it"] == "number" and values["UNITS"]["why it differs"] == "own text"
    assert values["LINE"]["why it differs"] == "built from UNITS" and values["clean"]["kind"] == "import"
    diffs = {r["name"]: (r["same code in all"], r["module values it reads that differ"]) for r in table(tmp_path, "chain-function-diffs.csv")}
    assert diffs == {"number": ("yes", "UNITS"), "line": ("yes", "LINE"), "tidy": ("yes", "clean"), "plain": ("yes", ""), "other": ("no", "")}
    assert "3 of the 4 same-code functions read one" in done.stdout


def test_a_missing_start_file_stops_used_files(tmp_path):
    repo(tmp_path, {"pipeline/__main__.py": "x = 1\n"}, [])
    before = (tmp_path / "docs/port/used-files.csv").read_text()
    p = run(tmp_path, "used_files.py")
    assert p.returncode != 0 and "phase5/push_loop.py" in p.stderr
    assert (tmp_path / "docs/port/used-files.csv").read_text() == before


def test_every_start_file_exists_here():
    import re
    names = re.findall(r'"([\w./-]+\.py)"', re.search(r"^START = \[(.*?)\]", (ROOT / "tools/used_files.py").read_text(), re.M | re.S).group(1))
    assert len(names) > 10 and [n for n in names if not (ROOT / n).exists()] == []
