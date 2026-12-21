"""Run CSS selectors over a domain's pages; print match count and first value per page. Read-only.

    python3 phase4/cc-templates/probe.py DOMAIN 'css' ['css' ...] [--take text|img|attr:x] [--split discovery] [--limit 20]
"""
import argparse
import json

from apply import MANIFEST, load, take

ap = argparse.ArgumentParser()
ap.add_argument('domain')
ap.add_argument('css', nargs='+')
ap.add_argument('--take', default='text')
ap.add_argument('--split', default='discovery')
ap.add_argument('--limit', type=int, default=20)
a = ap.parse_args()
pages = [p for p in json.load(open(MANIFEST))['pages'] if p['domain'] == a.domain and p['split'] == a.split][:a.limit]
for p in pages:
    soup = load(p)
    cells = []
    for css in a.css:
        els = soup.select(css)
        v = take(els[0], a.take) if els else ''
        cells.append(f'{len(els):>3} {(v or "")[:55]!r}')
    print(f"{p['url'][-38:]:38} | " + ' | '.join(cells))
