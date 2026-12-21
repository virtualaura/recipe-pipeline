"""Digest for one domain, written before a headless session so it starts from one file instead of exploratory calls.

    python3 phase4/cc-headless/digest.py DOMAIN        # writes phase4/cc-headless/digest/DOMAIN.md

Read-only on sources; no database writes. Content: screen counts and 20 sample URLs, platform fingerprint of 3 pages,
and inspect output (where JSON-LD / stored join.db values sit in the DOM) for 3 pages.
"""
import contextlib
import io
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = [sys.executable, str(HERE / 'tool.py')]


def run(*args):
    return subprocess.run(TOOL + list(args), capture_output=True, text=True).stdout.rstrip()


def main(domain):
    sample = run('sample', domain, '20')
    urls = [line for line in sample.splitlines() if line.startswith('http')]
    parts = [f'# Digest: {domain}', '', '## Screen and 20 sample pages', '', '```', sample, '```', '',
             '## Platform fingerprint (first 3 sample pages)', '', '```']
    parts += [f'{u}: {run("fingerprint", u)}' for u in urls[:3]]
    parts += ['```', '', '## Inspect (first 3 sample pages)', '', '```', run('inspect', *urls[:3]), '```', '']
    out = HERE / 'digest' / f'{domain}.md'
    out.parent.mkdir(exist_ok=True)
    out.write_text('\n'.join(parts))
    print(out, len(out.read_text()), 'chars')


if __name__ == '__main__':
    main(sys.argv[1])
