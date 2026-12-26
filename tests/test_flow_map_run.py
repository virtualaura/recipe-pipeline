"""tools/flow_map_run.py: the five commands, and the stop when a previous run folder is still there."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import flow_map_run as run


def test_five_commands_in_order():
    assert len(run.STEPS) == 5
    assert run.STEPS[0][-1] == "--coverage"
    assert run.STEPS[1][1:4] == ["-m", "pipeline", "records"]
    assert "--dry" in run.STEPS[1] and "--coverage" in run.STEPS[1]
    assert run.STEPS[2][2] == "write"
    assert run.STEPS[3][-2:] == ["merge", str(run.WORK / "trace")]
    assert run.STEPS[4][-2] == "merge-coverage"


def test_stops_when_a_previous_run_folder_exists(tmp_path, monkeypatch):
    work = tmp_path / "flow-map"
    (work / "p0").mkdir(parents=True)
    monkeypatch.setattr(run, "WORK", work)
    try:
        run.main()
    except SystemExit as e:
        assert "already holds a run" in str(e)
    else:
        raise AssertionError("the script started a second run")
