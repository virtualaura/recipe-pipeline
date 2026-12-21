"""Show template vs JSON-LD ingredient differences per page (template building aid). Read-only.

    python3 phase4/cc-templates/diff.py DOMAIN [--split discovery]
"""
import argparse
import json
import re

from apply import PILOT, MANIFEST

ap = argparse.ArgumentParser()
ap.add_argument('domain')
ap.add_argument('--split', default='discovery')
a = ap.parse_args()
norm = lambda s: re.sub(r'\W+', '', (s or '').lower())
m = {p['url']: p for p in json.load(open(MANIFEST))['pages']}
for line in open(PILOT / 'runs' / f'{a.domain}-{a.split}.jsonl'):
    r = json.loads(line)
    p = m[r['url']]
    ld = [x for x in (json.loads(p['ld_ingredients']) if p['ld_ingredients'] else p.get('stored_rows') or []) if x.strip()]
    got = [x['text'] for x in r['fields']['ingredients']]
    only_t = [g for g in got if norm(g) not in {norm(x) for x in ld}]
    only_l = [x for x in ld if norm(x) not in {norm(g) for g in got}]
    if only_t or only_l:
        print(f"{r['url'][-45:]}\n   template only: {only_t[:4]}\n   json-ld only:  {only_l[:4]}")
