"""Overnight status lines and the hand-check sample, from state/cc-templates.db (current runs). No model call.

    python3 phase4/cc-templates/overnight.py line DOMAIN [--usage '52%']   # appends one line to OVERNIGHT-STATUS.md
    python3 phase4/cc-templates/overnight.py sample [--n 250]              # hand-check-sample.csv of Cat1 pages
"""
import argparse
import csv
import json
import random
import time
from collections import Counter

import domain_run as dr

STATUS = dr.REPORTS / 'OVERNIGHT-STATUS.md'
CAT1 = ('1', '1-2', '1-2-3')


def why_not_cat1(c):
    """The first Cat1 condition a page fails, in gate order."""
    if c.get('ingredients') in ('missing', 'none_and_no_jsonld'):
        return 'no ingredient rows'
    if c.get('ingredients') == 'bad_shape':
        return 'ingredient rows bad shape'
    if c.get('end_check') != 'confirmed':
        return f"end check {c.get('end_check')}"
    if c.get('method_check') != 'clean':
        return f"method check {c.get('method_check')}"
    if c.get('image') not in ('captured', 'absent_confirmed'):
        return f"image {c.get('image')}"
    return f"name {c.get('name')}"


def line(domain, usage):
    db = dr.connect()
    d = db.execute('SELECT template_version, last_run, pages FROM domain WHERE domain=?', (domain,)).fetchone()
    if not d or not d[1]:
        raise SystemExit(f'{domain}: no finished run')
    levels, why, seas = Counter(), Counter(), 0
    for level, cj in db.execute('SELECT level, checks_json FROM page WHERE run_id=?', (d[1],)):
        levels[level] += 1
        if level not in CAT1 and cj:
            c = json.loads(cj)
            why[why_not_cat1(c)] += 1
            seas += (c.get('method_check') == 'unlisted_food' and not c.get('method_unlisted_beyond_seasoning')
                     and c.get('end_check') == 'confirmed')
    n = (d[2] or 0) - levels['none_no_recipe']   # recipe pages only; no rows and no recipe JSON-LD = no recipe (PO, 14-OCT)
    no_recipe = [u for (u,) in db.execute("SELECT url FROM page WHERE run_id=? AND level='none_no_recipe'", (d[1],))]
    out = dr.REPORTS / 'no-recipe' / f'{domain}.txt'   # for the separate listing-page work stream
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(''.join(u + '\n' for u in sorted(no_recipe)))
    c1 = sum(levels[k] for k in CAT1)
    c12 = levels['1-2'] + levels['1-2-3']
    pct = lambda k: f'{k} ({100 * k / n:.0f}%)' if n else str(k)
    main = '; '.join(f'{k} {v}' for k, v in why.most_common(2))
    text = (f'- {time.strftime("%H:%M")} {domain}: {n} recipe pages (+{len(no_recipe)} no recipe); Cat1 {pct(c1)}, 1–2 {pct(c12)}, 1–2–3 {pct(levels["1-2-3"])}; '
            f'errors {levels[None]}; main failure: {main or "-"}; '
            f'template v{d[0]}; run {d[1]}; usage est. {usage or "-"}\n')
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    if not STATUS.exists():
        STATUS.write_text('# CC templates — overnight status, 13–14 October 2026\n\n## Summary\n\n(written before 08:00)\n\n## Per domain\n\n')
    with open(STATUS, 'a') as fh:
        fh.write(text)
    print(text, end='')


def sample(n):
    db = dr.connect()
    rows = db.execute("""SELECT p.url, p.domain, f.field, f.value_json FROM current_page p JOIN current_field f USING (run_id, url)
                         WHERE p.level IN ('1','1-2','1-2-3') AND f.field IN ('recipe_name','ingredients','image_url')""").fetchall()
    pages = {}
    for url, domain, field, value in rows:
        pages.setdefault(url, {'url': url, 'domain': domain})[field] = json.loads(value) if value else None
    random.seed(20261014)
    by = {}
    for u in sorted(pages):
        by.setdefault(pages[u]['domain'], []).append(u)
    for us in by.values():
        random.shuffle(us)
    pick = []   # round robin over domains, so every domain is in the sample
    while len(pick) < n and any(by.values()):
        for d in sorted(by):
            if by[d] and len(pick) < n:
                pick.append(by[d].pop())
    out = dr.REPORTS / 'hand-check-sample.csv'
    with open(out, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['url', 'domain', 'title', 'ingredient_rows', 'image'])
        for u in pick:
            p = pages[u]
            w.writerow([u, p['domain'], p.get('recipe_name') or '',
                        '\n'.join(r['text'] for r in p.get('ingredients') or []), p.get('image_url') or ''])
    print(f'{len(pick)} of {len(pages)} Cat1 pages -> {out}')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    x = sub.add_parser('line'); x.add_argument('domain'); x.add_argument('--usage')
    y = sub.add_parser('sample'); y.add_argument('--n', type=int, default=250)
    a = ap.parse_args()
    line(a.domain, a.usage) if a.cmd == 'line' else sample(a.n)


if __name__ == '__main__':
    main()
