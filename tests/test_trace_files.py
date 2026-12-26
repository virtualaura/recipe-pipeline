"""tools/trace/trace_files.py on a fixture trace, with and without a removed file."""
import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/trace"))
import trace_files


def trace(tmp_path):
    (tmp_path / "go.py").write_text(f"import sys\nsys.path.insert(0, {str(ROOT)!r})\nimport phase5.line_heading\nopen('made.txt', 'w').close()\n")
    subprocess.run([sys.executable, str(ROOT / "tools/trace/run_traced.py"), "t/p0/load", "go.py"], cwd=tmp_path, check=True)


def listed(path):
    return list(csv.DictReader(open(path, newline="")))


def test_files_and_removed(tmp_path, capsys):
    trace(tmp_path)
    out = tmp_path / "out.csv"
    assert trace_files.main([str(tmp_path / "t"), str(out)]) == 0
    rows = listed(out)
    hit = [r for r in rows if r["file"] == "phase5/line_heading.py"]
    assert hit and hit[0]["step"] == "p0/load" and hit[0]["action"] == "import" and hit[0]["in this repository"] == "yes"
    assert any(r["file"].endswith("made.txt") and r["action"] == "write" and r["in this repository"] == "no" for r in rows)
    assert not [r for r in rows if "Python.framework" in r["file"]]
    removed = tmp_path / "removed.csv"
    removed.write_text("file\nphase5/not_there.py\n")
    assert trace_files.main([str(tmp_path / "t"), str(out), "--removed", str(removed)]) == 0
    removed.write_text("file\nphase5/not_there.py\nphase5/line_heading.py\n")
    assert trace_files.main([str(tmp_path / "t"), str(out), "--removed", str(removed)]) == 1
    assert "opened: phase5/line_heading.py in p0/load" in capsys.readouterr().out


def test_empty_trace_or_recording_error_is_not_a_pass(tmp_path):
    (tmp_path / "none").mkdir()
    assert trace_files.main([str(tmp_path / "none"), str(tmp_path / "out.csv")]) == 2
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad/1-1.jsonl").write_text('{"ev": "process", "program": "x.py", "role": "main"}\n{"ev": "trace error", "path": "open", "how": "x"}\n')
    assert trace_files.main([str(tmp_path / "bad"), str(tmp_path / "out.csv")]) == 2
