"""tools/flow_map_run.py on a small program in place of pipeline records: no pipeline step and no recipe is read."""
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import flow_map_run as run

FAKE = """import json, os, sys, time
from pathlib import Path
urls, work, non_latin = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
n = len(Path(urls).read_text().split())
non_latin.write_text("this run only")
for step in ("load", "raw"):
    (work / "p0" / step).mkdir(parents=True)
    (work / "p0" / step / "big.db").write_text("x" * 1000)
    (work / "p0" / f"{step}.log").write_text(f"{step} has {n} pages\\n")
    (work / "trace/p0" / step).mkdir(parents=True)
    (work / "trace/p0" / step / "1-1.jsonl").write_text(json.dumps({"ev": "seen", "line": "x"}) + "\\n")
BODY
print(f'records: p0 done, {n} English recipes, seconds {{"load": 1, "raw": 2}}')
"""


@pytest.fixture
def place(tmp_path, monkeypatch):
    work, docs, non_latin = tmp_path / "work", tmp_path / "docs", tmp_path / "NON-LATIN.csv"
    work.mkdir(); docs.mkdir()
    non_latin.write_text("before")
    (work / "coverage-urls.txt").write_text("".join(f"https://a.com/{i}\n" for i in range(5)))
    (work / "coverage-lines.csv").write_text("line,cases\nx,\n")
    (docs / "trace-urls.txt").write_text("https://a.com/1\n")
    (docs / "trace-lines.csv").write_text("line\nx\n")
    tools = []
    for name, value in (("WORK", work), ("DOCS", docs), ("NON_LATIN", non_latin), ("QUIET", 0.3), ("FREE", 0),
                        ("tool", lambda *a: tools.append([str(x) for x in a]))):
        monkeypatch.setattr(run, name, value)

    def program(body=""):
        (tmp_path / "fake.py").write_text(FAKE.replace("BODY", body))
        monkeypatch.setattr(run, "records", lambda urls, w, *lists: [sys.executable, str(tmp_path / "fake.py"), str(urls), str(w), str(non_latin)])
    program()
    return work, docs, non_latin, tools, program


def test_the_records_command_is_a_dry_run_in_one_part():
    cmd = run.records("u.txt", Path("/w"), "--coverage", "c.csv")
    assert cmd[1:] == ["-m", "pipeline", "records", "--urls", "u.txt", "--dry", "--keep", "--work", "/w", "--parts", "1", "--trace", "/w/trace",
                       "--coverage", "c.csv"]


def test_pick_keeps_finished_lists(place):
    work, docs, _, tools, _ = place
    with pytest.raises(SystemExit, match="already there"):
        run.main(["pick"])
    assert tools == []
    for f in (work / "coverage-urls.txt", work / "coverage-lines.csv", docs / "trace-urls.txt", docs / "trace-lines.csv"):
        f.unlink()
    run.main(["pick"])
    assert tools == [["flow_map_lines.py", "--coverage"]]


def test_examples_run_then_ready_counts_and_merge(place, capsys):
    work, _, non_latin, tools, _ = place
    run.main(["examples"])
    assert [t[:2] for t in tools] == [["ready_counts.py", "write"], ["line_trace.py", "merge"]]
    assert non_latin.read_text() == "before" and (work / "examples/p0/load/big.db").exists()
    assert "load: load has 1 pages" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="finished run"):
        run.main(["examples"])


def test_batches_first_then_the_rest(place, capsys):
    work, _, non_latin, tools, _ = place
    top = work / "coverage"
    run.main(["coverage", "--batch-size", "2", "--batches", "1"])
    assert sorted(p.name for p in top.glob("batch-*")) == ["batch-001"] and "--lines" not in tools[-1]
    first = (top / "batch-001/done.json").stat().st_mtime_ns
    run.main(["coverage", "--batch-size", "2"])
    assert (top / "batch-001/done.json").stat().st_mtime_ns == first                      # a finished batch is not run again
    urls = [u for n in (1, 2, 3) for u in (top / f"batch-00{n}/urls.txt").read_text().split()]
    assert sorted(urls) == [f"https://a.com/{i}" for i in range(5)]
    assert tools[-1][:2] == ["line_trace.py", "merge-coverage"] and len(tools[-1]) == 7 and tools[-1][-2] == "--lines"
    assert (top / "batch-001/p0/load/big.db").exists() and not (top / "batch-002/p0/load").exists()
    assert (top / "batch-002/p0/load.log").exists() and (top / "batch-002/trace/p0/load/1-1.jsonl").exists()
    rows = list(csv.DictReader(open(top / "batches.csv", newline="")))
    assert [(r["batch"], r["addresses"], r["English recipes"], json.loads(r["seconds per step"])) for r in rows] == [
        (f"batch-00{n}", a, a, {"load": 1, "raw": 2}) for n, a in ((1, "2"), (2, "2"), (3, "1"))]
    assert int(rows[0]["folder bytes"]) > 2000 and int(rows[0]["highest memory of one process, bytes"]) > 10**6
    assert non_latin.read_text() == "before" and "3 of 3 batches finished" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="another size"):
        run.main(["coverage", "--batch-size", "3"])


def test_a_failed_batch_is_renamed_and_run_again(place):
    work, _, non_latin, _, program = place
    program("sys.exit(4)")
    with pytest.raises(SystemExit) as e:
        run.main(["coverage", "--batches", "1"])
    assert e.value.code == 4 and non_latin.read_text() == "before"
    program()
    run.main(["coverage", "--batches", "1"])
    names = sorted(p.name for p in (work / "coverage").glob("batch-*"))
    assert names[0] == "batch-001" and names[1].startswith("batch-001-stopped-") and len(names) == 2
    assert (work / "coverage" / names[1] / "p0/load/big.db").exists()


def test_a_copy_left_by_a_killed_run_is_the_one_put_back(place):
    work, _, non_latin, _, _ = place
    (work / "NON-LATIN.before.csv").write_text("older, right")
    run.main(["coverage", "--batches", "1"])
    assert non_latin.read_text() == "older, right" and not (work / "NON-LATIN.before.csv").exists()


def test_low_disk_space_stops_before_the_run(place, monkeypatch):
    work, _, non_latin, _, _ = place
    monkeypatch.setattr(run, "FREE", 10**18)
    with pytest.raises(SystemExit, match="GB free"):
        run.main(["coverage"])
    assert not (work / "coverage/batch-001").exists() and non_latin.read_text() == "before"


def test_a_silent_step_is_named(place, capsys):
    place[4]("time.sleep(2.5)")
    run.main(["coverage", "--batches", "1"])
    assert "raw: running" in capsys.readouterr().out


def test_memory_of_a_program_started_by_the_command(place):
    place[4]("import subprocess\nsubprocess.run([sys.executable, '-c', 'x = bytearray(300 * 10**6)'])")
    run.main(["coverage", "--batches", "1"])
    row = json.loads((place[0] / "coverage/batch-001/done.json").read_text())
    assert row["highest memory of one process, bytes"] > 300 * 10**6


def test_a_stop_also_stops_the_run_and_puts_the_file_back(place, tmp_path):
    work, docs, non_latin, _, program = place
    program(f"Path({str(tmp_path / 'pid')!r}).write_text(str(os.getpid()))\ntime.sleep(60)")
    code = (f"import sys\nfrom pathlib import Path\nsys.path.insert(0, {str(ROOT / 'tools')!r})\nimport flow_map_run as run\n"
            f"run.WORK, run.DOCS, run.NON_LATIN, run.FREE = Path({str(work)!r}), Path({str(docs)!r}), Path({str(non_latin)!r}), 0\n"
            f"run.records = lambda urls, w, *lists: [sys.executable, {str(tmp_path / 'fake.py')!r}, str(urls), str(w), {str(non_latin)!r}]\n"
            "run.main(['coverage', '--batches', '1'])\n")
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.DEVNULL)
    for _ in range(100):
        if (tmp_path / "pid").exists() and (tmp_path / "pid").read_text():
            break
        time.sleep(0.1)
    p.terminate()
    assert p.wait(20) == 143 and non_latin.read_text() == "before"
    with pytest.raises(ProcessLookupError):
        os.kill(int((tmp_path / "pid").read_text()), 0)
