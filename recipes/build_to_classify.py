"""Review lists of foods without a master row: TIES, TO-CLASSIFY, LEFTOVERS and UNCLEAR in MASTERS/not-main/.

One row per food text, with its recipe count and up to three printed lines. All four files are written fresh; `note`, `review`,
`validated` and the examples of an earlier row for the same food are kept. A food on JUNK.csv gets no row.

Which list a food goes on:
  UNCLEAR       the line is on RUN/UNCLEAR-LINES.csv: two amounts and two foods without and / or
  TIES          the capture marked the food as a tie (PO 9 Dec: an empty food alone is not a tie)
  TO-CLASSIFY   the line has a stored or printed amount (PO 13 Dec); one such line is enough for the food
  LEFTOVERS     no line of the food has an amount
Lines on RUN/MIXED.csv are counted only. Headings, marked skips and foods on approved lines are left out.

Reads RUN (the output folder of the leftover pass): lines.jsonl, MIXED.csv, UNCLEAR-LINES.csv. Also writes STEP6-COUNTS.csv.

    venv/bin/python -I recipes/build_to_classify.py RUN [--masters DIR]
Tests: venv/bin/python -m pytest -q tests/test_recipes_build_to_classify.py
"""
import argparse, collections, csv, datetime, json, os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)                                   # -I leaves the repository out of the path
from phase5.optional_line_key_v15 import record_key, csv_key   # noqa: E402
from recipes.capture import (printed_quantity_start, amount_after_food, approx_quantity_start,   # noqa: E402
                             second_measure_unit, glued_unit, clean_raw)


def printed_amount(raw, rec):
    """The line has an amount: a stored quantity or unit, a printed quantity at the start, an amount after the food,
    about / approx + quantity, or a first printed word that is a unit (PO 13 Dec). The checks are those of the capture."""
    if str(rec.get('quantity') or '').strip() or str(rec.get('unit') or '').strip(): return True
    if printed_quantity_start(raw, rec) or amount_after_food(raw) or approx_quantity_start(raw): return True
    first = (clean_raw(raw or '').replace('\u25a2', ' ').split() or [''])[0].strip(',;:()')
    return bool(first) and bool(second_measure_unit(first) or glued_unit(first))


MASTERS = ROOT + '/input/masters/'
HEADER = ['classification', 'classification_2', 'food', 'rank', 'recipes', 'path', 'path2', 'example_line_1',
          'example_line_2', 'example_line_3', 'note', 'review', 'validated']
FILES = ('TIES', 'TO-CLASSIFY', 'LEFTOVERS', 'UNCLEAR')
CARRY = ('note', 'review', 'validated')
FLAG = ':OR-FOOD-REJECT'
OR = ':OR'
EXAMPLES = ('example_line_1', 'example_line_2', 'example_line_3')
csv.field_size_limit(sys.maxsize)


def key(s): return (s or '').strip().lower().replace('’', "'")


def read_rows(path):
    if not os.path.exists(path): return None, []
    with open(path, encoding='utf-8-sig', newline='') as fh:
        r = csv.DictReader(fh); rows = list(r)
        return r.fieldnames, rows


def junk_keys(masters):
    _, rows = read_rows(os.path.join(masters, 'JUNK.csv'))
    return {key(r.get('food')) for r in rows if key(r.get('food'))}


def prior_by_key(masters):
    """key -> last prior not-main row (TIES, TO-CLASSIFY, LEFTOVERS, UNCLEAR). Later file wins on collide."""
    nm = os.path.join(masters, 'not-main')
    out = {}
    for name in FILES:
        _, rows = read_rows(os.path.join(nm, name + '.csv'))
        for r in rows:
            k = key(r.get('food'))
            if k:
                out[k] = r
    return out


def classify(run):
    """Reads the lines of RUN. -> (foods without a master row by key, items per case, recipe lines per case, other counts)."""
    mixed = set()
    mp = os.path.join(run, 'MIXED.csv')
    if os.path.exists(mp):
        with open(mp, encoding='utf-8', newline='') as fh: mixed = {csv_key(r) for r in csv.DictReader(fh)}
    g = {}
    part = collections.Counter()
    part_rl = collections.Counter()
    extra = collections.Counter()
    mixed_lines_seen = set()
    unclear = {}
    up = os.path.join(run, 'UNCLEAR-LINES.csv')
    if os.path.exists(up):
        with open(up, encoding='utf-8', newline='') as fh: unclear = {csv_key(r): r['phrase'] for r in csv.DictReader(fh)}
    with open(os.path.join(run, 'lines.jsonl'), encoding='utf-8') as fh:
        for line in fh:
            j = json.loads(line)
            if j.get('no_food_reason'): continue
            o, st, raw = int(j.get('occurrences') or 0), j.get('state'), j.get('raw', '')
            q = str(j.get('quantity') or '').strip()
            printed_amt = printed_amount(raw, j)
            jk = record_key(j)                                                      # line + optional (+ site)
            on_mixed = jk in mixed
            for it in (j.get('foods') or [j]):
                if (it.get('master_food') or '').strip(): continue
                ph = (it.get('phrase') or '').strip()
                if not ph: continue
                # PO 9 Dec: non-Latin, product code, botanical name and other marked skips go on no list
                if (it.get('no_food_reason') or '').strip():
                    extra['dropped: no_food_reason (non-EN / skip)'] += 1
                    extra['dropped recipe lines: no_food_reason (non-EN / skip)'] += o
                    continue
                if on_mixed:
                    part['U'] += 1; part_rl['U'] += o
                    part['c'] += 1; part_rl['c'] += o; mixed_lines_seen.add(jk); continue
                if j.get('food_relation') == 'mixed': extra['unmatched foods on stated MIXED lines'] += 1
                food = (it.get('food') or '').strip()
                match_note = (it.get('match_note') or j.get('match_note') or '').strip()
                if unclear.get(jk) == ph:
                    case = 'UNCLEAR'
                elif match_note == 'tie':
                    case = 'TIES'
                elif not food:
                    extra['dropped: empty food, not a capture tie'] += 1
                    extra['dropped recipe lines: empty food, not a capture tie'] += o
                    continue
                else:
                    case = 'TO-CLASSIFY' if q or printed_amt else 'LEFTOVERS'               # stored or printed amount
                if case in ('TO-CLASSIFY', 'LEFTOVERS') and st == 'approved':
                    extra['dropped: empty master on approved line'] += 1
                    extra['dropped recipe lines: empty master on approved line'] += o
                    continue
                part['U'] += 1; part_rl['U'] += o
                part[case] += 1; part_rl[case] += o
                cl = case + (FLAG if st == 'reject' else (OR if case == 'TIES' and st == 'approved' else ''))
                k = key(ph)
                e = g.setdefault(k, {'forms': collections.Counter(), 'raws': collections.Counter(),
                                     'by_cl': collections.Counter(), 'items': collections.Counter()})
                e['forms'][ph] += o; e['raws'][raw] += o; e['by_cl'][cl] += o; e['items'][cl] += 1
    extra['MIXED.csv lines'] = len(mixed)
    extra['MIXED.csv lines found in lines.jsonl with an unmatched food'] = len(mixed_lines_seen)
    return g, part, part_rl, extra


def choose(e):
    """The one list a food goes on when its lines point to more than one: the case with the most recipe lines."""
    rank = {c: n for n, c in enumerate([f + s for f in FILES for s in ('', OR, FLAG)])}
    by = collections.Counter(e['by_cl'])
    if 'TIES' + OR in by and ('TIES' in by or 'TIES' + FLAG in by):
        by['TIES'] += by.pop('TIES' + OR)
    best = max(by, key=lambda c: (by[c], -rank[c]))
    tc = [c for c in by if c.split(':')[0] == 'TO-CLASSIFY']                 # any TO-CLASSIFY
    if best.split(':')[0] == 'LEFTOVERS' and tc:                             # line makes the key TO-CLASSIFY;
        best = max(tc, key=lambda c: (by[c], -rank[c]))                      # LEFTOVERS only when every line is
    return best


def merge_examples(run_top, prior):
    """Run examples first; fill empty slots from prior examples not already listed."""
    out = []
    seen = set()
    for r in run_top:
        if r and r not in seen and len(out) < 3:
            out.append(r); seen.add(r)
    if prior:
        for c in EXAMPLES:
            r = (prior.get(c) or '').strip()
            if r and r not in seen and len(out) < 3:
                out.append(r); seen.add(r)
    return out


def apply_carry(row, prior, default_note, default_review):
    """Keep PO review / validated / note when the prior row had them; else defaults."""
    row['note'] = default_note
    row['review'] = default_review
    if not prior:
        return
    for c in CARRY:
        old = (prior.get(c) or '').strip()
        if old:
            row[c] = prior.get(c) or ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run'); ap.add_argument('--masters', default=MASTERS)
    a = ap.parse_args()
    run = os.path.normpath(a.run)
    nm = os.path.join(a.masters, 'not-main')
    os.makedirs(nm, exist_ok=True)
    junk = junk_keys(a.masters)
    prior = prior_by_key(a.masters)
    g, part, part_rl, extra = classify(run)
    today = datetime.date.today().isoformat()
    runname = '/'.join(run.split(os.sep)[-2:])
    review = 'CC %s: step 6, %s, build_to_classify.py' % (today, runname)
    new = {f: [] for f in FILES}
    stat = collections.defaultdict(lambda: collections.Counter())
    split_keys = 0
    carried = 0
    for k in sorted(g, key=lambda k: (-sum(g[k]['by_cl'].values()), k)):
        e = g[k]; cl = choose(e); f = cl.split(':')[0]
        if len(e['by_cl']) > 1: split_keys += 1
        s = stat[cl]; s['keys'] += 1; s['items'] += sum(e['items'].values()); s['recipe lines'] += sum(e['by_cl'].values())
        if k in junk:
            s['skipped: already on JUNK'] += 1
            continue
        top = [r for r, _ in sorted(e['raws'].items(), key=lambda x: (-x[1], x[0]))]
        form = max(e['forms'], key=lambda p: (e['forms'][p], p))
        prev = prior.get(k)
        default_note = {
            'TIES': 'tie',
            'UNCLEAR': 'two amounts and two foods, no and/or (capture v3_4)',
        }.get(f, 'no master row')
        row = dict.fromkeys(HEADER, '')
        row.update(classification=cl, food=form, recipes=str(sum(e['by_cl'].values())))
        if f == 'UNCLEAR':
            row['path'] = 'UNCLEAR'
        apply_carry(row, prev, default_note, review)
        if prev:
            carried += 1
            s['carried review fields from prior'] += 1
        for c, r in zip(EXAMPLES, merge_examples(top[:3], prev)):
            row[c] = r
        new[f].append(row); s['new rows'] += 1

    ok = part['c'] + sum(part[f] for f in FILES) == part['U']
    counts = [['partition', 'items with empty master_food and a phrase (U)', part['U'], part_rl['U']],
              ['partition', 'c: on MIXED.csv lines', part['c'], part_rl['c']]]
    counts += [['partition', 'a/b/d/e: ' + f, part[f], part_rl[f]] for f in FILES]
    counts += [['partition', 'check c + a + b + d + e = U', 'ok' if ok else 'FAILED', '']]
    for cl in sorted(stat):
        for m, v in sorted(stat[cl].items()): counts.append([cl, m, v, ''])
    counts += [['keys', 'keys whose foods fell in more than one case or flag (most recipe lines wins)', split_keys, '']]
    counts += [['keys', 'keys that carried note/review/validated from a prior holding row', carried, '']]
    counts += [['other', m, v, ''] for m, v in sorted(extra.items())]
    counts += [['mode', 'TIES TO-CLASSIFY LEFTOVERS UNCLEAR all rewritten fresh; carry note/review/validated/examples', '', '']]
    counts_path = os.path.join(nm, 'STEP6-COUNTS.csv')
    with open(counts_path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['group', 'measure', 'value', 'recipe lines']); w.writerows(counts)
    print('wrote', counts_path)

    for f in FILES:
        p = os.path.join(nm, f + '.csv')
        fields, _ = read_rows(p)
        if fields is not None and fields != HEADER:
            sys.exit('header of %s differs from the expected header; nothing written' % p)
        if os.path.isfile(p):
            bak = os.path.join(nm, '%s.csv.bak-before-v4-fresh' % f)
            if not os.path.isfile(bak):
                shutil.copy2(p, bak)
                print('backup', bak)
        with open(p, 'w', newline='', encoding='utf-8') as fh:
            w = csv.DictWriter(fh, HEADER); w.writeheader(); w.writerows(new[f])
        print('wrote', p, 'fresh', len(new[f]))

    for r in counts: print(*r, sep=' | ')
    if not ok: sys.exit(1)


if __name__ == '__main__':
    main()
