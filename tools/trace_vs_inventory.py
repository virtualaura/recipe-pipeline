"""Compare the Python files opened in the traced runs with the inventory of files reached by a pipeline command.

Reads docs/results/v0.1-trace-files.csv (tools/trace/trace_files.py) and docs/results/version-chains.csv (tools/chain_inventory.py).
Writes docs/results/v0.1-trace-vs-inventory.csv: one row per tracked Python file, whether the inventory counts it as reached,
whether a pipeline step opened it, whether only a test opened it, and the steps. A file that only a test opened is not in use
by the pipeline; a reached file that was never opened is marked, which is no ground to delete it.

Usage: venv/bin/python tools/trace_vs_inventory.py
"""
import collections, csv, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / 'docs/results'


def main():
    tracked = subprocess.run(['git', 'ls-files', '*.py'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split('\n')
    reached = {r['file']: r['reached by a pipeline command'] for r in csv.DictReader(open(R / 'version-chains.csv', newline=''))}
    steps, tests = collections.defaultdict(set), set()
    for r in csv.DictReader(open(R / 'v0.1-trace-files.csv', newline='')):
        if not r['file'].endswith('.py') or r['action'] not in ('import', 'read', 'started'): continue
        if r['step'].startswith('tests-'): tests.add(r['file'])
        else: steps[r['file']].add('/'.join(p for p in r['step'].split('/') if not (p[:1] == 'p' and p[1:].isdigit())))
    rows, n = [], collections.Counter()
    for f in sorted(x for x in tracked if x):
        inv = reached.get(f, 'not in the inventory')
        use = 'by a pipeline step' if f in steps else 'only by a test' if f in tests else 'never'
        rows.append((f, inv, use, ' '.join(sorted(steps[f])) if f in steps else '')); n[inv, use] += 1
    with open(R / 'v0.1-trace-vs-inventory.csv', 'w', newline='') as fh:
        csv.writer(fh).writerows([('file', 'reached by a pipeline command (inventory)', 'opened', 'steps that opened it'), *rows])
    for k, v in sorted(n.items()): print(f'inventory {k[0]}, opened {k[1]}: {v}')


if __name__ == '__main__':
    main()
