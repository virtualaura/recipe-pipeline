"""tools/flow_map_run_leftover_work.py: the four remaining commands, and the stops."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import flow_map_run_leftover_work as run


def test_four_commands_skip_the_line_pick():
    assert len(run.STEPS) == 4
    assert run.STEPS[0][1:4] == ["-m", "pipeline", "records"]
    assert "--dry" in run.STEPS[0] and "--coverage" in run.STEPS[0]
    assert "flow_map_lines.py" not in " ".join(run.STEPS[0])
    assert run.STEPS[1][2] == "write"
    assert run.STEPS[2][-2:] == ["merge", str(run.WORK / "trace")]
    assert run.STEPS[3][-2] == "merge-coverage"


def test_stops_when_a_required_list_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "NEED", (tmp_path / "missing.csv",))
    monkeypatch.setattr(run, "WORK", tmp_path / "flow-map")
    try:
        run.main()
    except SystemExit as e:
        assert "missing" in str(e)
    else:
        raise AssertionError("the script started without the line lists")


def test_stops_when_a_previous_run_folder_exists(tmp_path, monkeypatch):
    work = tmp_path / "flow-map"
    (work / "p0").mkdir(parents=True)
    need = tmp_path / "have.csv"
    need.write_text("line\n")
    monkeypatch.setattr(run, "WORK", work)
    monkeypatch.setattr(run, "NEED", (need,))
    try:
        run.main()
    except SystemExit as e:
        assert "already holds a records run" in str(e)
    else:
        raise AssertionError("the script started a second run")
