"""cc_loop.save_state keeps another process's state.json records (cc_loop.py and fix_round.py at once, PO 21-OCT)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'phase4/cc-headless'))
import cc_loop as L  # noqa: E402


def test_records_of_the_other_process_survive(tmp_path, monkeypatch):
    path = tmp_path / 'state.json'
    monkeypatch.setattr(L, 'STATE', path)
    path.write_text(json.dumps({'a.com': {'status': 'saved'}, 'b.com': {'status': 'run_done'}, '_fix': {}}))
    st = L.load_state()                                   # this process (the template loop)
    other = json.loads(path.read_text())                  # the other process (a fix round) writes meanwhile
    other['b.com'] = {'status': 'run_failed'}
    other['new.com'] = {'status': 'session_failed'}
    other['_fix'] = {'b.com': {'status': 'fix_saved', 'at': '2026-10-21 19:00'}}
    path.write_text(json.dumps(other))
    st['a.com']['status'] = 'run_done'                     # this process changes only its own record
    L.save_state(st)
    disk = json.loads(path.read_text())
    assert disk['a.com'] == {'status': 'run_done'}
    assert disk['b.com'] == {'status': 'run_failed'}
    assert disk['new.com'] == {'status': 'session_failed'}
    assert disk['_fix']['b.com']['status'] == 'fix_saved'


def test_own_change_wins_and_baseline_moves(tmp_path, monkeypatch):
    path = tmp_path / 'state.json'
    monkeypatch.setattr(L, 'STATE', path)
    path.write_text(json.dumps({'a.com': {'status': 'saved'}}))
    st = L.load_state()
    st['a.com'] = {'status': 'run_done'}
    L.save_state(st)
    other = json.loads(path.read_text())
    other['a.com'] = {'status': 'run_failed'}             # the other process changes it after this one's save
    path.write_text(json.dumps(other))
    L.save_state(st)                                      # unchanged here since the last save: the disk value stays
    assert json.loads(path.read_text())['a.com'] == {'status': 'run_failed'}
