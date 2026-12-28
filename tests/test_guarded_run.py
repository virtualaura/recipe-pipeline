import subprocess, sys, time
from pathlib import Path
T = Path(__file__).resolve().parents[1] / 'tools/guarded_run.py'


def run(tmp_path, *limits, cmd):
    return subprocess.run([sys.executable, str(T), str(tmp_path / 'log.csv'), '--every', '0.2', *limits, '--', *cmd], capture_output=True, text=True, timeout=60)


def test_exit_code_of_the_command_is_kept(tmp_path):
    assert run(tmp_path, '--min-memory', '0', '--min-disk-gb', '0', cmd=[sys.executable, '-c', 'import sys; sys.exit(3)']).returncode == 3


def test_command_and_its_children_are_stopped_at_the_limit(tmp_path):
    mark = tmp_path / 'late'
    t = time.time()
    r = run(tmp_path, '--min-disk-gb', '1e9', cmd=['/bin/sh', '-c', f'(sleep 5; touch {mark}) & wait'])
    assert r.returncode == 75 and 'STOPPED' in r.stdout and time.time() - t < 5
    time.sleep(5.5); assert not mark.exists()
