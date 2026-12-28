"""Review list of headings: MASTERS/not-main/HEADINGS.csv, one row per heading text (PO 13 Dec).

Takes every line the leftover pass output marks as a heading. Each row has the printed text, its recipe count, up to three
printed forms and three recipe addresses, and the master file that holds the same text as a food, if any.
classification_2 is the group of the heading by its words (`category`); classification_3 is LAST-ROW when the heading is the
last ingredient line of a recipe. An existing HEADINGS.csv is overwritten (PO 13 Dec).

Reads LEFTOVER_DIR/lines.jsonl, the master lists, and the English recipes of --db (read only).

    venv/bin/python -I recipes/write_headings_csv.py LEFTOVER_DIR [--masters DIR] [--db FILE]
Tests: venv/bin/python -m pytest -q tests/test_recipes_write_headings_csv.py
"""
import argparse, csv, glob, json, os, re, sqlite3, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)                                   # -I leaves the repository out of the path
from phase5.paths_v15 import DB, MASTERS                       # noqa: E402

HEADER = ['classification', 'classification_2', 'classification_3', 'food', 'rank', 'recipes', 'path', 'path2',
          'example_line_1', 'example_line_2', 'example_line_3',
          'example_url_1', 'example_url_2', 'example_url_3',
          'note', 'review', 'validated', 'master_file']

# The references of recipes/leftover.py (POINT) and recipes/capture.py (POINTER), and the page references the PO named.
REFERENCE = re.compile(
    r'\(\s*see\s+(?:the\s+)?(?:recipe\b[^)]*|below|above|notes?)\s*\)'
    r'|\brecipe (?:below|above|follows)\b'
    r'|\bsee page \d+\b'
    r'|\(\s*page\s+\d+\s*\)'
    r'|\bpage\s+\d+\b',
    re.I)
INGREDIENTS_START = re.compile(r'^\s*ingredients\b', re.I)
OPTIONAL = re.compile(r'\boptional(?:ly)?\b', re.I)
GARNISH = re.compile(r'\bgarnish(?:es|ing)?\b', re.I)
AS_NEEDED = re.compile(r'\b(?:as needed|as required|as desired|if desired|if needed)\b', re.I)
FOR_ANY = re.compile(r'\bfor\b', re.I)
TO_NAMED = re.compile(r'\bto (?:serve|finish|decorate)\b', re.I)


def category(raw):
    """The group of a heading by its words, or ''."""
    t = raw or ''
    if REFERENCE.search(t):
        return 'REFERENCE'
    if INGREDIENTS_START.search(t):
        return 'INGREDIENTS'
    if OPTIONAL.search(t):
        return 'OPTIONAL'
    if GARNISH.search(t):
        return 'GARNISH'
    if AS_NEEDED.search(t):
        return 'AS-NEEDED'
    if FOR_ANY.search(t):
        return 'FOR'
    if TO_NAMED.search(t):
        return 'TO'
    return ''


def food_key(s):
    """Lower case, single spaces."""
    return ' '.join((s or '').lower().split())


def master_files(folder):
    """food key -> first master CSV name. Skips not-main and helper-files."""
    out = {}
    for p in sorted(glob.glob(os.path.join(folder, '*.csv'))):
        name = os.path.basename(p)
        with open(p, encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh):
                k = food_key(r.get('food'))
                if k and k not in out:
                    out[k] = name
    return out


def last_raw(ings):
    """Last dict with a printed raw on the recipe ingredient list."""
    last = ''
    if not isinstance(ings, list):
        return last
    for ln in ings:
        if isinstance(ln, dict) and (ln.get('raw') or '').strip():
            last = ln.get('raw') or ''
    return last


def scan_recipes(db, keys, examples):
    """Read-only: LAST-ROW keys, and up to three URLs per example printed line."""
    last_keys = set()
    urls = {raw: [] for raw in examples}
    seen = {raw: set() for raw in examples}
    con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(db), uri=True)
    for url, ing in con.execute("select url, ingredients from recipes where language = 'en'"):
        try:
            lns = json.loads(ing or '[]')
        except json.JSONDecodeError:
            continue
        if not isinstance(lns, list) or not lns:
            continue
        end = last_raw(lns)
        ek = food_key(end)
        if ek in keys:
            last_keys.add(ek)
        if not url:
            continue
        for ln in lns:
            if not isinstance(ln, dict):
                continue
            raw = ln.get('raw') or ''
            if raw in urls and url not in seen[raw] and len(urls[raw]) < 3:
                seen[raw].add(url)
                urls[raw].append(url)
    con.close()
    return last_keys, urls


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('leftover')
    ap.add_argument('--masters', default=MASTERS)
    ap.add_argument('--db', default=DB)
    a = ap.parse_args(argv)
    leftover = os.path.normpath(a.leftover)
    lines = os.path.join(leftover, 'lines.jsonl')
    out = os.path.join(a.masters, 'not-main', 'HEADINGS.csv')
    masters = master_files(a.masters)
    groups = {}
    with open(lines, encoding='utf-8') as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get('no_food_reason') != 'heading':
                continue
            raw = rec.get('raw') or ''
            k = food_key(raw)
            g = groups.setdefault(k, {'raws': {}, 'occ': 0, 'cat': category(raw), 'master': masters.get(k, '')})
            occ = int(rec.get('occurrences') or 0)
            g['raws'][raw] = g['raws'].get(raw, 0) + occ
            g['occ'] += occ
            if not g['cat']:
                g['cat'] = category(raw)
    examples = set()
    tops = {}
    for k, g in groups.items():
        top = [r for r, _ in sorted(g['raws'].items(), key=lambda x: (-x[1], x[0]))]
        tops[k] = top
        examples.update(top[:3])
    last_keys, urls = scan_recipes(a.db, set(groups), examples)
    rows = []
    for k, g in groups.items():
        top = tops[k]
        food = top[0] if top else ''
        ex = [(top[i] if len(top) > i else '') for i in range(3)]
        pool = []
        for raw in ex:
            if not raw:
                continue
            for url in urls.get(raw) or []:
                if url and url not in pool:
                    pool.append(url)
        while len(pool) < 3:
            pool.append('')
        rows.append({
            'classification': 'HEADINGS',
            'classification_2': g['cat'],
            'classification_3': 'LAST-ROW' if k in last_keys else '',
            'food': food,
            'rank': '',
            'recipes': str(g['occ']),
            'path': '',
            'path2': '',
            'example_line_1': ex[0],
            'example_line_2': ex[1],
            'example_line_3': ex[2],
            'example_url_1': pool[0],
            'example_url_2': pool[1],
            'example_url_3': pool[2],
            'note': 'heading on leftover',
            'review': 'write_headings_csv.py %s' % leftover,
            'validated': '',
            'master_file': g['master'],
            '_occ': g['occ'],
        })
    rows.sort(key=lambda r: (r['classification_2'] == '', r['classification_2'],
                             r['classification_3'] != 'LAST-ROW', -r['_occ'], r['food']))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=HEADER, extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)
    print('heading rows: %d' % len(rows))
    print('LAST-ROW rows: %d' % sum(1 for r in rows if r['classification_3'] == 'LAST-ROW'))
    print('wrote %s' % out)


if __name__ == '__main__':
    main()
