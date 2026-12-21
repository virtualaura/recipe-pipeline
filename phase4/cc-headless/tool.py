"""Read-only tools for a headless template session. No database writes; no access to saved templates or fixtures.

    python3 phase4/cc-headless/tool.py sample DOMAIN [N]                  # screen counts + N random page URLs
    python3 phase4/cc-headless/tool.py fingerprint URL                    # known platforms the page matches
    python3 phase4/cc-headless/tool.py inspect URL [URL ...]               # where JSON-LD / stored values sit in the DOM
    python3 phase4/cc-headless/tool.py probe 'css' ['css' ...] --urls URL ... [--take text|img|attr:NAME]
    python3 phase4/cc-headless/tool.py text URL 'css' [N]                  # text of the first 2 matches, N chars
    python3 phase4/cc-headless/tool.py html URL 'regex' [UP] [N]           # HTML around a text match, UP parents up
    python3 phase4/cc-headless/tool.py count DOMAIN 'marker' ...           # pages by raw-HTML substring
    python3 phase4/cc-headless/tool.py show TEMPLATE URL [URL ...]         # rows and fields a template captures
    python3 phase4/cc-headless/tool.py try TEMPLATE [N]                    # checks and field states on N random pages
"""
import argparse
import collections
import contextlib
import gzip
import io
import json
import random
import re
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

CT = Path(__file__).resolve().parents[1] / 'cc-templates'
sys.path.insert(0, str(CT))
import apply as ap  # noqa: E402
import checks as ck  # noqa: E402
import domain_run as dr  # noqa: E402
import score as sc  # noqa: E402
import kit  # noqa: E402

ALLOW_ANY = False   # set by score.py only
DROP_LINE = re.compile(r'svg|^\s+a\.|menu-item|nav-item')


def raw_of(url):
    with dr.ro(dr.ROOT / 'state/phase4.db') as c:
        r = c.execute('SELECT object_path FROM page WHERE url=?', (url,)).fetchone()
    if not r:
        raise SystemExit(f'no saved page for {url}')
    return gzip.open(dr.ROOT / 'mirror' / r[0]).read().decode('utf-8', 'replace')


def soup_of(url, strip=True):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(raw_of(url), 'lxml')
    if strip:
        for t in s(['script', 'style']):
            t.decompose()
    return s


def cmd_sample(a):
    ps = dr.pages_for(a.domain, None)
    random.seed(5)
    s = random.sample(ps, min(a.n, len(ps)))
    C = collections.Counter
    print(f"{len(ps)} English pages; JSON-LD {sum(bool(p['jsonld_recipes']) for p in ps)}; "
          f"visible_chars<500 {sum((p['visible_chars'] or 0) < 500 for p in ps)}; plugin {C(p['plugin'] for p in ps).most_common(3)}")
    print('top titles', C((p.get('title') or '')[:40] for p in ps).most_common(5))
    for p in s:
        print(p['url'])


def cmd_fingerprint(a):
    db = sqlite3.connect(f"file:{dr.ROOT / 'state/cc-templates.db'}?mode=ro", uri=True)
    hits = kit.fingerprints(db, ap.load(kit.page_record(a.url)))
    print('\n'.join(f'{n}: starter {s or "-"} ({"tested" if t else "untested"})' for n, s, t in hits) or 'no known platform')


def cmd_inspect(a):
    import inspect_page
    for url in a.urls:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            inspect_page.show(kit.page_record(url))
        print('\n'.join(line[:200] for line in buf.getvalue().splitlines() if not DROP_LINE.search(line)))


def cmd_probe(a):
    for url in a.urls:
        soup = ap.load(kit.page_record(url))
        cells = []
        for css in a.css:
            els = soup.select(css)
            v = ap.take(els[0], a.take) if els else ''
            cells.append(f'{len(els):>3} {(v or "")[:60]!r}')
        print(f'{url[-45:]:45} | ' + ' | '.join(cells))


def cmd_text(a):
    for e in soup_of(a.url).select(a.css)[:2]:
        print(e.get_text(' | ', strip=True)[:a.n])
        print('====')


def cmd_html(a):
    s = soup_of(a.url)
    for e in s.find_all(string=re.compile(a.regex, re.I))[:2]:
        p = e.parent
        for _ in range(a.up):
            p = p.parent or p
        print(p.name, p.get('class'), p.get('id'))
        print(re.sub(r'\n\s*\n+', '\n', str(p))[:a.n])
        print('====')


def cmd_count(a):
    c, ex = collections.Counter(), {}
    for p in dr.pages_for(a.domain, None):
        raw = gzip.open(p['path']).read().decode('utf-8', 'replace')
        k = tuple(m in raw for m in a.markers)
        c[k] += 1
        ex.setdefault(k, p['url'])
    for k, v in c.most_common():
        print(k, v, ex[k])


def _template(path):
    here = Path(__file__).resolve().parent
    if not any(Path(path).resolve().is_relative_to(here / d) for d in ('trials', 'loop')) and not ALLOW_ANY:
        raise SystemExit('template must be under phase4/cc-headless/trials/ or loop/')
    return json.load(open(path))


def _pages(domain, urls=None):
    ps = dr.pages_for(domain, None)
    for p in ps:
        p['html_sha256'] = None
    return {p['url']: p for p in ps} if urls is not None else ps


def cmd_show(a):
    t = _template(a.template)
    ps = _pages(t['domain'], a.urls)
    for u in a.urls:
        r = ap.apply(ps[u], t)
        print('##', u)
        for row in r['fields']['ingredients']:
            print('  ', (row['group'] or '')[:24], '|', row['text'][:110])
        print('  ', {k: (v[:80] if isinstance(v, str) else v) for k, v in r['fields'].items() if k != 'ingredients' and v})


FIELD_CHECKS = ('author', 'servings', 'image_credit', 'times', 'category_cuisine', 'image_alt')


def _one(args):
    p, t = args
    try:
        rec = ap.apply(p, t)
        raw = gzip.open(p['path']).read().decode('utf-8', 'replace')
        c = sc.check(p, rec, ck.run(p, rec, raw))
        return {'url': p['url'], 'n': len(rec['fields']['ingredients']), 'level': c['level'],
                'pass': c['ingredients_pass'], 'end': c['end_check'], 'method': c['method_check'],
                'unlisted': c['method_unlisted'], 'amount_after': c['end_detail'] if c['end_check'] == 'amount_after' else None,
                'f': {k: rec['fields'].get(k) for k in ('recipe_name', 'image_url', 'author_name', 'servings', 'image_credit',
                                                         'recipe_source', 'recipe_book')},
                'checks': {k: c.get(k) for k in FIELD_CHECKS}}
    except Exception as e:   # reported, not raised
        return {'url': p['url'], 'err': f'{type(e).__name__}: {e}'[:120]}


def cmd_try(a):
    t = _template(a.template)
    ps = _pages(t['domain'])
    random.seed(1)
    ps = random.sample(ps, min(a.n, len(ps)))
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(_one, [(p, t) for p in ps], chunksize=4))
    C = collections.Counter
    errs = [r for r in res if 'err' in r]
    res = [r for r in res if 'err' not in r]
    print(f"{t['domain']} {len(ps)} pages; errors {len(errs)} {[e['err'] for e in errs[:2]]}")
    print(' no rows', sum(r['n'] == 0 for r in res), '| end', dict(C(r['end'] for r in res)), '| method', dict(C(r['method'] for r in res)))
    print(' ingredients pass', sum(r['pass'] for r in res), '| level', dict(C(r['level'] for r in res)))
    print(' unlisted top', C(f for r in res for f in r['unlisted']).most_common(15))
    print(' amount_after', [(r['url'][-40:], r['amount_after'][:50]) for r in res if r['amount_after']][:6])
    for k in ('recipe_name', 'image_url', 'author_name', 'servings', 'image_credit'):
        vals = [r['f'][k] for r in res if r['n']]
        print(f' {k}: filled {sum(bool(v) for v in vals)}/{len(vals)} e.g. {[str(v)[:40] for v in vals if v][:3]}')
    flagged = [r for r in res if r['n'] and not r['pass']][:6]
    print(' failing pages', [(r['url'], r['end'], r['unlisted'][:4]) for r in flagged])


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('sample'); s.add_argument('domain'); s.add_argument('n', nargs='?', type=int, default=20)
    s = sub.add_parser('fingerprint'); s.add_argument('url')
    s = sub.add_parser('inspect'); s.add_argument('urls', nargs='+')
    s = sub.add_parser('probe'); s.add_argument('css', nargs='+'); s.add_argument('--urls', nargs='+', required=True); s.add_argument('--take', default='text')
    s = sub.add_parser('text'); s.add_argument('url'); s.add_argument('css'); s.add_argument('n', nargs='?', type=int, default=1500)
    s = sub.add_parser('html'); s.add_argument('url'); s.add_argument('regex'); s.add_argument('up', nargs='?', type=int, default=2); s.add_argument('n', nargs='?', type=int, default=2500)
    s = sub.add_parser('count'); s.add_argument('domain'); s.add_argument('markers', nargs='+')
    s = sub.add_parser('show'); s.add_argument('template'); s.add_argument('urls', nargs='+')
    s = sub.add_parser('try'); s.add_argument('template'); s.add_argument('n', nargs='?', type=int, default=150)
    a = p.parse_args()
    globals()['cmd_' + a.cmd](a)


if __name__ == '__main__':
    main()
