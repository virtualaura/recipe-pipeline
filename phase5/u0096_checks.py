"""u0096_checks.py (19 Dec 2026, docs/handover-transcripts/cc-prompt-u0096-glued-dash-19DEC2026.md 7, 9.4, 9.5).
Read-only checks around the U+0096 / glued-dash fix. The database is opened `mode=ro`; only OUTDIR is written.

  venv/bin/python -I phase5/u0096_checks.py inventory OUTDIR [--db DB]
      counts.csv (the section 7 counts, English recipes) and split-lines.csv (every distinct line whose dash gets spaces)
  venv/bin/python -I phase5/u0096_checks.py inventory-632 OUTDIR [--db DB]
      #632: counts.csv, point-1-lines.csv (`Eggs-2`: hyphen, no space, no unit) and point-2-lines.csv (`– 1cup`)
  venv/bin/python -I phase5/u0096_checks.py one-url LEFTOVER [--db DB] [--url URL]
      the Stage 7 JSON of one recipe from the new leftover, with the section 9.5 checks; exit 1 when one fails
  venv/bin/python -I phase5/u0096_checks.py changed LEFTOVER OLD-recipe-hashes.csv NEW-recipe-hashes.csv OUTDIR [--db DB]
      recipes whose hash differs, and changed-lines.csv: the stored line against the new line for 200 random ones
"""
import argparse, collections, csv, json, os, random, re, sqlite3, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import ingredient_json_write_v15 as W                        # noqa: E402
from phase5.paths_v15 import DB                                          # noqa: E402
from phase5 import raw_clean_v15 as RC                                   # noqa: E402
from phase5.raw_clean_v15 import C1, C1_PUNCTUATION, clean_raw, split_glued_dash   # noqa: E402

URL = 'https://amritaraichand.com/instant-jalebi-2/'
DASH_DIGIT = re.compile('[-–—\x96][\\d½¼¾⅓⅔⅛⅜⅝⅞]')
C1_ANY = re.compile('[\x91-\x97]')
SHOW = ('raw', 'raw_clean', 'quantity', 'unit', 'phrase', 'food', 'master_food', 'no_food_reason', 'line_state')
# raw -> (food, quantity, unit, no_food_reason, raw_clean must be set): section 9.5
WANT = {'Water \x963/4 cup': ('Water', '3/4', 'cup', None, True), 'Cornflour \x961 tbsp': ('Cornflour', '1', 'tbsp', None, True),
        'Sugar \x96 1cup': ('Sugar', '1', 'cup', None, True), 'Lemon juice – 1 tsp': ('Lemon juice', '1', 'tsp', None, False),
        'Ghee \x96 for deep frying': (None, None, None, 'heading', True)}
PHRASE = {'Sugar \x96 1cup': 'Sugar', 'Flour \x96 1cup': 'Flour', 'Curd \x96 2tbsp': 'Curd'}       # #632 point 2


def connect(db):
    return sqlite3.connect('file:%s?mode=ro' % os.path.abspath(db), uri=True)


def lines_in(ing):
    return [l for l in json.loads(ing or '[]') if isinstance(l, dict)]


def write_csv(path, header, rows):
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)


def inventory(a):
    os.makedirs(a.outdir, exist_ok=True)
    con, t0 = connect(a.db), time.time()
    total = con.execute("select count(*) from recipes where language = 'en'").fetchone()[0]
    n, rec, split = collections.Counter(), collections.defaultdict(set), collections.Counter()
    heads = collections.Counter()
    for i, (rid, ing) in enumerate(con.execute("select id, ingredients from recipes where language = 'en'"), 1):
        if i % 50000 == 0:
            print('inventory: %d / %d recipes, %.0fs' % (i, total, time.time() - t0), flush=True)
        for l in lines_in(ing):
            raw = l.get('raw') or ''
            head = l.get('no_food_reason') == 'heading'

            def add(name):
                n[name] += 1; rec[name].add(rid)
            if '\x96' in raw and l.get('raw_clean') is None:
                add('raw contains U+0096 and raw_clean is null')
            if C1_ANY.search(raw):
                add('raw contains any of U+0091-U+0097')
                for c in set(C1_ANY.findall(raw)): add('raw contains U+%04X' % ord(c))
            if DASH_DIGIT.search(raw):
                add('a dash or U+0096 directly before a digit or fraction (ranges such as 2-3 included)')
                if head: add('a dash or U+0096 directly before a digit or fraction, stored as heading')
                mapped = C1.sub(lambda m: C1_PUNCTUATION[m[0]], raw)
                if split_glued_dash(mapped) != mapped:
                    add('dash glued to the amount: split by the new clean_raw')
                    if head: add('dash glued to the amount: split by the new clean_raw, stored as heading')
                    split[raw] += 1; heads[raw] += head
    con.close()
    write_csv(os.path.join(a.outdir, 'counts.csv'), ['measure', 'recipe lines', 'recipes'],
              [['English recipes read', '', total]] + [[k, n[k], len(rec[k])] for k in sorted(n)])
    write_csv(os.path.join(a.outdir, 'split-lines.csv'), ['raw (escaped)', 'reading copy', 'recipe lines', 'stored as heading'],
              [[r.encode('unicode_escape').decode() if C1_ANY.search(r) else r, clean_raw(r), c, heads[r]]
               for r, c in split.most_common()])
    print(open(os.path.join(a.outdir, 'counts.csv'), encoding='utf-8').read())
    print('written: %s/counts.csv, %s/split-lines.csv' % (a.outdir, a.outdir))


HYPHEN_NUMBER = re.compile(rf"(?P<word>[^\W\d_{RC._FRAC}]+)-(?=[\d{RC._FRAC}])")
DASH_GLUED = re.compile(rf"[-–—\x96\x97]\s*(?:{RC._NUMBER}\s+)?{RC._NUMBER}(?P<unit>(?:{W.HL.amount_reader_pattern()}))(?![^\W\d_])", re.I)


def inventory_632(a):
    os.makedirs(a.outdir, exist_ok=True)
    known = W.master_foods()
    con, t0 = connect(a.db), time.time()
    total = con.execute("select count(*) from recipes where language = 'en'").fetchone()[0]
    one, two, n, rec = {}, {}, collections.Counter(), collections.defaultdict(set)
    now = lambda l: (l.get('food'), l.get('phrase'), l.get('quantity'), l.get('unit'), l.get('line_state'), l.get('no_food_reason'))
    for i, (rid, ing) in enumerate(con.execute("select id, ingredients from recipes where language = 'en'"), 1):
        if i % 50000 == 0:
            print('inventory-632: %d / %d recipes, %.0fs' % (i, total, time.time() - t0), flush=True)
        for l in lines_in(ing):
            raw = l.get('raw') or ''
            if any(not RC._UNIT_AFTER.match(raw, m.end()) for m in HYPHEN_NUMBER.finditer(raw)):
                one.setdefault(raw, collections.Counter())[now(l)] += 1
                for k in ('point 1: hyphen, no space, no unit', 'point 1, stored state %s%s' % (
                        l.get('line_state'), ', heading' if l.get('no_food_reason') == 'heading' else '')):
                    n[k] += 1; rec[k].add(rid)
            m = DASH_GLUED.search(raw)
            if m:
                two.setdefault(raw, collections.Counter())[now(l)] += 1
                held = bool(DASH_GLUED.search(l.get('phrase') or ''))
                for k in ('point 2: dash, number glued to a unit', 'point 2, unit %s, stored phrase %s' % (
                        m['unit'].lower(), 'holds the amount' if held else 'clean or empty')):
                    n[k] += 1; rec[k].add(rid)
    con.close()
    show = lambda s: s.encode('unicode_escape').decode() if C1_ANY.search(s) else s
    head = ['recipe lines', 'food', 'phrase', 'quantity', 'unit', 'line_state', 'no_food_reason']
    rows1 = []
    for raw, c in sorted(one.items(), key=lambda x: -sum(x[1].values())):
        m = next(m for m in HYPHEN_NUMBER.finditer(raw) if not RC._UNIT_AFTER.match(raw, m.end()))
        left = raw[:m.end() - 1].strip().lower()
        rows1.append([show(raw), sum(c.values()), *c.most_common(1)[0][0][:6], 'yes' if left in known else 'no',
                      'yes' if re.fullmatch(RC._NUMBER, raw[m.end():].strip(' .')) else 'no'])
    write_csv(os.path.join(a.outdir, 'point-1-lines.csv'), ['raw', *head, 'text before the hyphen is a master food',
              'number ends the line'], rows1)
    write_csv(os.path.join(a.outdir, 'point-2-lines.csv'), ['raw', *head, 'new reading copy'],
              [[show(raw), sum(c.values()), *c.most_common(1)[0][0][:6], clean_raw(raw)]
               for raw, c in sorted(two.items(), key=lambda x: -sum(x[1].values()))])
    write_csv(os.path.join(a.outdir, 'counts.csv'), ['measure', 'recipe lines', 'recipes'],
              [['English recipes read', '', total], ['point 1: distinct lines', len(one), ''], ['point 2: distinct lines', len(two), '']]
              + [[k, n[k], len(rec[k])] for k in sorted(n)])
    print(open(os.path.join(a.outdir, 'counts.csv'), encoding='utf-8').read())
    print('written: counts.csv, point-1-lines.csv, point-2-lines.csv in %s' % a.outdir)


def records_for(run, keys):
    """The lines.jsonl records of `keys` only."""
    out = {}
    with open(os.path.join(run, 'lines.jsonl'), encoding='utf-8') as fh:
        for s in fh:
            d = json.loads(s); k = W.record_key(d)
            if k in keys: out[k] = d
    return out


def one_url(a):
    con = connect(a.db)
    rows = con.execute("select domain, ingredients from recipes where url = ? and language = 'en'", (a.url,)).fetchall()
    con.close()
    if len(rows) != 1:
        sys.exit('%d English recipes with url %s' % (len(rows), a.url))
    dom, stored = rows[0][0], lines_in(rows[0][1])
    cap = records_for(a.leftover, {W.stored_key(l, dom)[0] for l in stored})
    W.setup(); reader, seen, bad = W.AmountReader(), {}, 0
    for i, l in enumerate(stored, 1):
        line, _ = W.line_of(l, cap, dom, reader)
        if line is None:
            print('%2d NO CAPTURE LINE %a' % (i, l.get('raw'))); bad += 1; continue
        seen[line['raw']] = line
        print('%2d ' % i + ' | '.join('%s=%a' % (k, line[k]) for k in SHOW))
    if a.url == URL:
        for raw, (food, q, u, why, clean) in WANT.items():
            l = seen.get(raw)
            got = l and (l['food'], l['quantity'], l['unit'], l['no_food_reason'], l['raw_clean'] is not None)
            ok = got == (food, q, u, why, clean); bad += not ok
            print('PASS' if ok else 'FAIL', '%a' % raw, '' if ok else 'got %a' % (got,))
        for raw, want in PHRASE.items():
            got = (seen.get(raw) or {}).get('phrase'); ok = got == want; bad += not ok
            print('PASS' if ok else 'FAIL', 'phrase of %a is %r' % (raw, want), '' if ok else 'got %a' % (got,))
    sys.exit(1 if bad else 0)


def changed(a):
    os.makedirs(a.outdir, exist_ok=True)
    old, new = ({r['id']: r['sha256'] for r in csv.DictReader(open(p, encoding='utf-8', newline=''))} for p in (a.old, a.new))
    diff = sorted(i for i in set(old) & set(new) if old[i] != new[i])
    counts = [['recipes in both dry runs', len(set(old) & set(new))], ['recipes whose hash differs', len(diff)],
              ['only in the old dry run', len(set(old) - set(new))], ['only in the new dry run', len(set(new) - set(old))]]
    write_csv(os.path.join(a.outdir, 'changed-recipes.csv'), ['measure', 'recipes'], counts)
    for c in counts: print(*c)
    con, picked = connect(a.db), []
    for rid in random.Random(22).sample(diff, min(200, len(diff))):
        url, dom, ing = con.execute('select url, domain, ingredients from recipes where id = ?', (rid,)).fetchone()
        if url != URL: picked.append((url, dom, lines_in(ing)))
    con.close()
    cap = records_for(a.leftover, {W.stored_key(l, dom)[0] for _, dom, ls in picked for l in ls})
    W.setup(); reader, rows, seen = W.AmountReader(), [], set()
    for url, dom, ls in picked:
        for l in ls:
            line, _ = W.line_of(l, cap, dom, reader)
            keys = [k for k in W.LINE_KEYS if line is None or line[k] != l.get(k)]
            if keys and l.get('raw') not in seen:
                seen.add(l.get('raw'))
                rows.append([url, '%a' % l.get('raw'), ', '.join(keys) if line else 'NO CAPTURE LINE'] +
                            [json.dumps({k: d.get(k) for k in keys}, ensure_ascii=False) if d else '' for d in (l, line)])
    write_csv(os.path.join(a.outdir, 'changed-lines.csv'), ['url', 'raw (escaped)', 'keys changed', 'stored now', 'new'], rows)
    print('changed lines in %d random changed recipes: %d -> %s/changed-lines.csv' % (len(picked), len(rows), a.outdir))


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('inventory'); p.add_argument('outdir'); p.set_defaults(fn=inventory)
    z = sub.add_parser('inventory-632'); z.add_argument('outdir'); z.set_defaults(fn=inventory_632)
    q = sub.add_parser('one-url'); q.add_argument('leftover'); q.add_argument('--url', default=URL); q.set_defaults(fn=one_url)
    r = sub.add_parser('changed'); r.set_defaults(fn=changed)
    for x in ('leftover', 'old', 'new', 'outdir'): r.add_argument(x)
    for x in (p, q, r, z): x.add_argument('--db', default=DB)
    a = ap.parse_args(); a.fn(a)


if __name__ == '__main__':
    main()
