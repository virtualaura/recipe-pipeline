"""Run the pipeline commands that only read (status or dry mode) under the open-file trace, one after the other.

Plan: CC-v0.1-BUILD-PLAN-25DEC2026.md, phase 1 step 7. No command here changes a database or uses the network.
Writes work/v0.1-trace/<command>/, work/v0.1-logs/command-<command>.txt and docs/results/v0.1-command-traces.csv with one row
per command: exit code, seconds, files opened for writing outside work/, last line printed, and whether a database file in
state/ changed (size or time of change; the -shm and -wal side files are left out).

Usage: venv/bin/python tools/command_traces.py [--out docs/results/v0.1-command-traces.csv] [--trace work/v0.1-trace]
"""
import argparse, csv, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/trace'))
import trace_files

VENV, SYS = str(ROOT / 'venv/bin/python'), '/usr/bin/python3'
PIPE = ('-m', 'pipeline')
COMMANDS = [   # drop-tail before drop-tld: the second reads the CSV of the first
    ('status', VENV, (*PIPE, 'status')), ('settings', VENV, (*PIPE, 'settings')),
    ('templates-status', VENV, (*PIPE, 'templates', 'status')), ('templates-probe', SYS, ('pipeline/templates_probe.py',)),
    ('refresh-status', VENV, (*PIPE, 'refresh', 'status')), ('migrate', VENV, (*PIPE, 'migrate', '--dry-run')),
    ('refresh-migrate-done', VENV, (*PIPE, 'refresh', 'migrate-done', '--dry-run')),
    ('refresh-drop-tail', VENV, (*PIPE, 'refresh', 'drop-tail', '--dry-run')),
    ('refresh-drop-tld', VENV, (*PIPE, 'refresh', 'drop-tld', '--dry-run')),
    ('legacy-hygiene', VENV, (*PIPE, 'legacy-hygiene')), ('harvest-redirects', VENV, (*PIPE, 'harvest-redirects')),
]


def databases():
    return {f.name: (f.stat().st_size, f.stat().st_mtime) for f in (ROOT / 'state').glob('*.db')}


def main():
    a = argparse.ArgumentParser(); a.add_argument('--out', default='docs/results/v0.1-command-traces.csv'); a.add_argument('--trace', default='work/v0.1-trace')
    a = a.parse_args(); logs = ROOT / 'work/v0.1-logs'; logs.mkdir(parents=True, exist_ok=True); rows = []
    for name, py, cmd in COMMANDS:
        folder, before, t = ROOT / a.trace / name, databases(), time.time()
        p = subprocess.run([py, 'tools/trace/run_traced.py', str(folder), *cmd], cwd=ROOT, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        (logs / f'command-{name}.txt').write_text(p.stdout + p.stderr)
        got, errors, n = trace_files.rows(folder)
        wrote = sorted({r[5] for r in got if r[4] in ('write', 'removed') and r[6] == 'yes' and not r[5].startswith('work/')})
        after = databases(); changed = sorted(k for k in after if after[k] != before.get(k))
        said = [l for l in (p.stdout + p.stderr).splitlines() if l.strip()]
        rows.append((name, ' '.join((Path(py).name, *cmd)), p.returncode, round(time.time() - t), n, len(errors), ' '.join(wrote), ' '.join(changed), said[-1][:300] if said else ''))
        print(f'{len(rows)} / {len(COMMANDS)} {name}: exit {p.returncode}, {rows[-1][3]} s, wrote {wrote}, databases changed {changed}', flush=True)
    with open(ROOT / a.out, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows([('command', 'started as', 'exit', 'seconds', 'traced processes', 'recording errors', 'files written outside work/', 'databases changed', 'last line'), *rows])
    return int(any(r[2] or r[5] or r[7] for r in rows))


if __name__ == '__main__':
    sys.exit(main())
