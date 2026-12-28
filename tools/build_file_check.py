"""Check of the build file against the spec it was made from. Reads only; writes docs/results/build-file-check.csv.

venv/bin/python tools/build_file_check.py

Rows written: a spec line that is missing from the build file or out of order; a backlog number in a build block
that is not in the backlog cache; a file named in a build block that does not exist, also not in old/. Bar: 0 rows.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / 'Claude-PIPELINE-OPTIONS-REVIEW-v3-21DEC2026.md'
BUILD = ROOT / 'CC-PIPELINE-BUILD-28DEC2026.md'
CACHE = Path('/Users/laura/GitHub-mini2025/recipe-global-database/backlog-issues/BACKLOG.csv')
OUT = ROOT / 'docs/results/build-file-check.csv'
MARK = '**Build, 28 Dec.'
# files a later step writes, the result of this check, and a test deleted with a PO go (28 December)
NOT_ON_DISK = {'docs/results/build-file-check.csv', 'phase5/test_loader_v2.py',
         'recipes/leftover.py', 'docs/code-map/', 'tools/code_map.py', 'tools/unreached_files.py',
         'docs/results/backlog-move-proposal.csv', 'docs/results/backlog-number-map.csv'}


def main():
    spec = SPEC.read_text(encoding='utf-8').splitlines()
    build = BUILD.read_text(encoding='utf-8').splitlines()
    rows, at, matched = [], 0, set()
    for n, line in enumerate(spec, 1):
        try:
            at = build.index(line, at) + 1
            matched.add(at - 1)
        except ValueError:
            rows.append(['spec line missing or out of order', n, line[:200]])
    added = [l for i, l in enumerate(build) if i not in matched]
    csv.field_size_limit(10 ** 9)
    with CACHE.open(encoding='utf-8-sig') as f:
        known = {int(re.sub(r'\D', '', r['issue']) or 0) for r in csv.DictReader(f)}
    unlisted = {676, 682}                                   # issues that exist but are not on the board (#591)
    cited = {int(m) for l in added for m in re.findall(r'#(\d+)', l)}
    rows += [['backlog number not in the cache', n, ''] for n in sorted(cited - known - unlisted)]
    folders = r'(?:docs|tools|tests|recipes|phase\d|pipeline|work|input|common|recipe-language|is-raw[\w-]*|ingredient-cleanup)'
    files = {m for l in added for m in re.findall(r'`((?:/Users/laura/|' + folders + r'/)[^`*\s:<]+)`', l)}
    rows += [['file not found', '', f] for f in sorted(files - NOT_ON_DISK) if not (ROOT / f).exists() and not (ROOT / 'old' / f).exists()]
    with OUT.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['finding', 'spec line', 'text'])
        w.writerows(rows)
    print('spec lines %d, build lines %d, build blocks %d, backlog numbers cited %d, files cited %d, findings %d' % (
        len(spec), len(build), sum(MARK in l for l in added), len(cited), len(files), len(rows)))
    for r in rows[:30]:
        print(r)
    return bool(rows)


if __name__ == '__main__':
    sys.exit(main())
