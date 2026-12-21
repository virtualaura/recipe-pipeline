"""Print where known recipe values sit in a saved page's DOM, as compact tag.class paths.

Anchors come from the frozen manifest's JSON-LD values. Output is what CC reads to write a template,
in place of the full HTML. Read-only: saved HTML and the manifest only.

    python3 phase4/cc-templates/inspect_page.py DOMAIN [--pages 5] [--split discovery] [--offset 0]
"""
import argparse
import gzip
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString

from apply import MANIFEST
DROP = ('script', 'style', 'noscript', 'svg', 'iframe', 'template')
HINT = re.compile(r'ingredient|recipe|yield|serving|author|byline|time|cuisine|categor|course|tag|credit|caption', re.I)


def load(page):
    raw = gzip.open(page['path']).read().decode('utf-8', 'replace')
    soup = BeautifulSoup(raw, 'lxml')
    for t in soup(DROP):
        t.decompose()
    return soup


def label(el):
    cls = '.'.join(c for c in (el.get('class') or [])[:3])
    ident = f"#{el['id']}" if el.get('id') else ''
    attrs = ''.join(f'[{a}={el.get(a)}]' for a in ('itemprop', 'data-testid') if el.get(a))
    return f"{el.name}{ident}{'.' + cls if cls else ''}{attrs}"


def path(el, depth=7):
    out = []
    while el is not None and el.name not in (None, '[document]', 'html', 'body') and len(out) < depth:
        out.append(label(el))
        el = el.parent
    return ' < '.join(out)


def words(s):
    return [w for w in re.findall(r'[a-z]{3,}', s.lower())]


def find(soup, anchor):
    """Smallest element whose text holds most of the anchor's words."""
    ws = words(anchor)
    if not ws:
        return None
    key = max(ws, key=len)
    for node in soup.find_all(string=re.compile(re.escape(key), re.I)):
        if not isinstance(node, NavigableString):
            continue
        el = node.parent
        if el.find_parent('head') is not None or el.name in ('title', 'meta'):
            continue
        for _ in range(4):
            text = el.get_text(' ', strip=True).lower()
            if sum(w in text for w in ws) >= max(1, int(len(ws) * 0.6)) and len(text) < len(anchor) * 3 + 40:
                return el
            el = el.parent
            if el is None:
                break
    return None


def ld(v):
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return v


def show(page):
    soup = load(page)
    print(f"\n### {page['url']}")
    ings = ld(page['ld_ingredients']) or page.get('stored_rows') or []
    author = ld(page['ld_author'])
    if isinstance(author, list) and author:
        author = author[0]
    if isinstance(author, dict):
        author = author.get('name')
    stored = page.get('stored') or {}
    anchors = [('name', page['ld_name'] or stored.get('recipe_name')), ('author', author), ('yield', ld(page['ld_yield']))]
    anchors += [(f'ing[{i}]', ings[i]) for i in (0, 1) if i < len(ings)]
    if ings:
        anchors.append((f'ing[-1]', ings[-1]))
    for kind, value in anchors:
        if not value or not isinstance(value, str):
            print(f"{kind}: (no JSON-LD value)")
            continue
        el = find(soup, value)
        print(f"{kind}: {value[:60]!r} -> {path(el) if el is not None else 'NOT FOUND'}")
    el = find(soup, ings[0]) if ings else None
    if el is not None:
        box = el
        for _ in range(4):
            box = box.parent
            if box is None or len(box.get_text(' ', strip=True)) > 200:
                break
        if box is not None:
            print('ingredient container children:')
            for ch in box.find_all(True, recursive=False)[:14]:
                print('   ', label(ch), '|', ch.get_text(' ', strip=True)[:70])
    for h in soup.find_all('h1')[:2]:
        print('h1:', path(h, 4), '|', h.get_text(' ', strip=True)[:80])
    for img in soup.find_all('img')[:6]:
        print('img:', path(img, 3), '|', (img.get('src') or img.get('data-src') or '')[:90], '| alt:', (img.get('alt') or '')[:40])
    seen = set()
    print('hint elements (class/itemprop):')
    for el in soup.find_all(True):
        key = ' '.join(el.get('class') or []) + ' ' + (el.get('itemprop') or '') + ' ' + (el.get('data-testid') or '')
        if HINT.search(key) and label(el) not in seen and len(seen) < 40:
            text = el.get_text(' ', strip=True)
            if 0 < len(text) < 120:
                seen.add(label(el))
                print('   ', label(el), '|', text[:70])
    for prop in ('og:image', 'og:title', 'og:site_name', 'author', 'article:author'):
        tag = soup.find('meta', attrs={'property': prop}) or soup.find('meta', attrs={'name': prop})
        if tag is not None:
            print(f"meta {prop}: {tag.get('content', '')[:100]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('domain')
    ap.add_argument('--pages', type=int, default=5)
    ap.add_argument('--offset', type=int, default=0)
    ap.add_argument('--split', default='discovery')
    a = ap.parse_args()
    pages = [p for p in json.load(open(MANIFEST))['pages'] if p['domain'] == a.domain and p['split'] == a.split]
    for p in pages[a.offset:a.offset + a.pages]:
        show(p)


if __name__ == '__main__':
    main()
