"""test_build_to_classify_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of test_build_to_classify_v14c.py; imports point at the v15 copies.
v14c (CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md section 8.3): copy of test_build_to_classify_v14.py run on
build_to_classify_v14c.py, then the v14c printed-amount bin cases (section `v14c` at the end).
Usage: python3 -I test_build_to_classify_v14c.py
Tests for build_to_classify_v14.py: copy of test_build_to_classify_v5.py; changed checks name the v14 reason.
Tests for build_to_classify_v5.py (optional align, 11 Dec 2026; CC-PROMPT-optional-align-v3_12-11DEC2026.md).
classify() and main() on a temp run folder and a temp masters folder. Nothing outside the temp folder is written.
Usage: python3 -I test_build_to_classify_v5.py
"""
import csv, importlib.util, json, os, sys, tempfile

H = os.path.dirname(os.path.abspath(__file__)) + '/'
spec = importlib.util.spec_from_file_location('b2c14c', H + 'build_to_classify_v15.py')
B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
fails = 0


def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print('FAIL', name, '\n  got ', got, '\n  want', want)
    else:
        print('ok', name)


def item(phrase, master=''):
    return {'phrase': phrase, 'food': phrase, 'qualifiers': [], 'master_food': master, 'classification': ''}


def rec(raw, optional, state, occ, foods=None, quantity='', domain=None, **one):
    r = {'raw': raw, 'quantity': quantity, 'optional': optional, 'occurrences': occ, 'state': state}
    if foods: r.update(foods=foods, food_relation='mixed')
    else: r.update(item(raw), **one)
    if domain: r['domain'] = domain
    return r


RECORDS = [
    rec('mint or zzqa and zzqb', False, 'unknown', 3, foods=[item('mint', 'mint'), item('zzqa'), item('zzqb')]),
    rec('mint or zzqa and zzqb', True, 'unknown', 5, foods=[item('mint', 'mint'), item('zzqa'), item('zzqb')]),
    rec('1 cup zzqc 2 tbsp zzqd', False, 'unknown', 7, quantity='1', phrase='zzqc zzqd', food='zzqc zzqd'),
    rec('1 cup zzqc 2 tbsp zzqd', True, 'unknown', 11, quantity='1', phrase='zzqc zzqd', food='zzqc zzqd'),
    rec('Garnish', True, 'unknown', 13, phrase='garnish', food='garnish'),
    rec('Garnish zzqg', False, 'unknown', 17, phrase='garnish', food='garnish'),
    rec('Header, zzqh', False, 'unknown', 19, domain='other.com', phrase='zzqh', food='zzqh'),
    rec('Header, zzqh', False, 'unknown', 23, domain='boarshead.com', phrase='zzqh', food='zzqh'),
]

with tempfile.TemporaryDirectory() as tmp:
    run, masters = os.path.join(tmp, 'run'), os.path.join(tmp, 'masters')
    os.makedirs(run); os.makedirs(os.path.join(masters, 'not-main'))
    with open(os.path.join(run, 'lines.jsonl'), 'w', encoding='utf-8') as fh:
        for r in RECORDS: fh.write(json.dumps(r) + '\n')
    with open(os.path.join(run, 'MIXED.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['printed_line', 'optional', 'domain', 'structure', 'reason', 'recipe lines'])
        w.writerow(['mint or zzqa and zzqb', 'false', '', '', 'structure not readable', 3])
        w.writerow(['Header, zzqh', 'false', 'other.com', '', 'structure not readable', 19])
    with open(os.path.join(run, 'UNCLEAR-LINES.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['printed_line', 'optional', 'domain', 'phrase', 'recipe lines'])
        w.writerow(['1 cup zzqc 2 tbsp zzqd', 'false', '', 'zzqc zzqd', 7])
    with open(os.path.join(masters, 'JUNK.csv'), 'w', newline='', encoding='utf-8') as fh:
        csv.writer(fh).writerow(['food', 'classification'])

    g, part, part_rl, extra = B.classify(run)
    check('v5 required MIXED reading is c (2 foods)', (part['c'], part_rl['c']), (2 + 1, 3 * 2 + 19))
    check('v5 optional reading of the MIXED words is not c',
          sorted(cl for cl in g['zzqa']['by_cl']), ['LEFTOVERS'])
    check('v5 optional reading recipe lines', g['zzqa']['by_cl']['LEFTOVERS'], 5)
    check('v5 UNCLEAR only on the required reading',
          (g['zzqc zzqd']['by_cl'].get('UNCLEAR'), g['zzqc zzqd']['by_cl'].get('TO-CLASSIFY')), (7, 11))
    # v14 spec 4.4.4: OPTIONAL_ROLE removed, so the optional `Garnish` record (13) is no longer dropped; it is
    # counted with the required one (17). v5 expected (13, 17).
    check('v14 optional role word no longer dropped',
          (extra.get('dropped recipe lines: optional role remainder already in raw', 0), g['garnish']['by_cl']['LEFTOVERS']), (0, 30))
    check('v14 OPTIONAL_ROLE gone', hasattr(B, 'OPTIONAL_ROLE'), False)
    check('v5 Header MIXED per site', (g['zzqh']['by_cl']['LEFTOVERS'], len(g['zzqh']['raws'])), (23, 1))
    check('v5 MIXED lines seen per key', extra['MIXED.csv lines found in lines.jsonl with an unmatched food'], 2)

    old = sys.argv
    sys.argv = ['build_to_classify_v15.py', run, '--masters', masters + '/']
    try: B.main()
    finally: sys.argv = old
    rows = {f: list(csv.DictReader(open(os.path.join(masters, 'not-main', f + '.csv'), encoding='utf-8'))) for f in B.FILES}
    check('v5 UNCLEAR.csv row', [(r['food'], r['recipes']) for r in rows['UNCLEAR']], [])
    check('v5 TO-CLASSIFY.csv food', [(r['food'], r['recipes']) for r in rows['TO-CLASSIFY']], [('zzqc zzqd', '18')])
    check('v14c review stamp names v14c (v14 stamp named v14; v5 named v5)', all('build_to_classify_v15.py' in r['review'] for f in rows for r in rows[f]), True)
    counts = list(csv.DictReader(open(os.path.join(masters, 'not-main', 'STEP6-COUNTS.csv'), encoding='utf-8')))
    check('v5 partition check ok', [r['value'] for r in counts if r['measure'] == 'check c + a + b + d + e = U'], ['ok'])

# Spec 4.4.4 / 6.1 (corrected 12 Dec): `topping` on `whipped cream or topping, optional` follows the v5 bin rule. The
# 11 Dec leftover record is approved with no quantity, so the no-master `topping` is dropped (not TO-CLASSIFY);
# on an unknown line it goes to LEFTOVERS.
with tempfile.TemporaryDirectory() as tmp:
    for f, h in (('MIXED.csv', 'printed_line,optional,domain,structure,reason,recipe lines'), ('UNCLEAR-LINES.csv', 'printed_line,optional,domain,phrase,recipe lines')):
        open(os.path.join(tmp, f), 'w', encoding='utf-8').write(h + '\n')
    wc = {'raw': 'whipped cream or topping, optional', 'quantity': None, 'optional': True, 'food_relation': 'or', 'occurrences': 1,
          'foods': [item('whipped cream', 'whipped cream'), item('topping')]}
    with open(os.path.join(tmp, 'lines.jsonl'), 'w', encoding='utf-8') as fh:
        fh.write(json.dumps(dict(wc, state='approved')) + '\n'); fh.write(json.dumps(dict(wc, state='unknown', occurrences=2)) + '\n')
    g, part, part_rl, extra = B.classify(tmp)
    check('v14 4.4.4 topping: approved line dropped, unknown line LEFTOVERS, never TO-CLASSIFY',
          (extra.get('dropped recipe lines: empty master on approved line'), dict(g['topping']['by_cl'])), (1, {'LEFTOVERS': 2}))

# ---------- v14c (spec 8.2 / 8.3, PO 13 Dec 11:11): bins on the printed amount ----------
with tempfile.TemporaryDirectory() as tmp:
    for f, h in (('MIXED.csv', 'printed_line,optional,domain,structure,reason,recipe lines'), ('UNCLEAR-LINES.csv', 'printed_line,optional,domain,phrase,recipe lines')):
        open(os.path.join(tmp, f), 'w', encoding='utf-8').write(h + '\n')
    cases = [('1 tbsp Ginger/Garlic paste', 'Ginger/Garlic paste', 'TO-CLASSIFY'),
             ('200 g ladyfiners', 'ladyfiners', 'TO-CLASSIFY'),
             ('1/2 cucmber, thinly sliced', 'cucmber', 'TO-CLASSIFY'),
             ('1 teaspoon toppings of your choice (pomegranate seeds, cocoa nibs, mini chocolate chips, coconut flakes, '
              'chopped nuts or seeds, etc.)', 'toppings of your choice', 'TO-CLASSIFY'),
             ('Cherry tomatoes 1 cup, halved', 'zzq cherry tomatoes', 'TO-CLASSIFY'),
             ('zzqfood for the plate', 'zzqfood for the plate', 'LEFTOVERS')]
    with open(os.path.join(tmp, 'lines.jsonl'), 'w', encoding='utf-8') as fh:
        for raw, ph, _ in cases:
            fh.write(json.dumps({'raw': raw, 'quantity': None, 'unit': None, 'optional': False, 'occurrences': 1,
                                 'state': 'unknown', **item(ph)}) + '\n')
    g, part, part_rl, extra = B.classify(tmp)
    for raw, ph, want in cases:
        check('v14c 8.2 %s (stored quantity empty): %s' % (raw[:40], want), dict(g[B.key(ph)]['by_cl']), {want: 1})
    check('v14c 8.2 leftover quantity is not filled', all(json.loads(l)['quantity'] is None
          for l in open(os.path.join(tmp, 'lines.jsonl'), encoding='utf-8')), True)
check('v14c 8.2 printed tests come from capture v3_14c',
      (B.printed_quantity_start.__module__, B.amount_after_food.__module__), ('CC__capture_body_v3_15',) * 2)

# ---------- v14c spec 13 (PO 13 Dec 11:11): last LEFTOVERS printed-amount bin ----------
with tempfile.TemporaryDirectory() as tmp:
    for f, h in (('MIXED.csv', 'printed_line,optional,domain,structure,reason,recipe lines'), ('UNCLEAR-LINES.csv', 'printed_line,optional,domain,phrase,recipe lines')):
        open(os.path.join(tmp, f), 'w', encoding='utf-8').write(h + '\n')
    cases13 = [('tsp ¼turmeric powder', '¼turmeric powder', None, 'tsp', 1, 'TO-CLASSIFY'),
               ('pinch black pepepr', 'black pepepr', None, 'pinch', 1, 'TO-CLASSIFY'),
               ('handful of croûtons', 'croûtons', None, 'handful', 1, 'TO-CLASSIFY'),
               ('About 10 pickled gerkins', 'pickled gerkins', None, None, 1, 'TO-CLASSIFY'),
               ('about 2cm (¾ inch) thick', 'thick', None, None, 1, 'TO-CLASSIFY'),
               ('zzqfood for the plate', 'zzqfood for the plate', None, None, 1, 'LEFTOVERS')]
    tur = [('tsp ½turmeric powder', '½turmeric powder', None, None, 5), ('1 tsp ½turmeric powder', '½turmeric powder', '1', 'tsp', 1)]
    with open(os.path.join(tmp, 'lines.jsonl'), 'w', encoding='utf-8') as fh:
        for raw, ph, q_, u_, occ, *_ in cases13 + tur:
            fh.write(json.dumps({'raw': raw, 'quantity': q_, 'unit': u_, 'optional': False, 'occurrences': occ,
                                 'state': 'unknown', **item(ph)}) + '\n')
    g, part, part_rl, extra = B.classify(tmp)
    for raw, ph, q_, u_, occ, want in cases13:
        check('v14c 13.2 %s (stored quantity %s, unit %s): %s' % (raw, q_, u_, want), B.choose(g[B.key(ph)]).split(':')[0], want)
    check('v14c 13.2 ½turmeric powder (tsp ½turmeric powder + 1 tsp ½turmeric powder): TO-CLASSIFY',
          B.choose(g[B.key('½turmeric powder')]).split(':')[0], 'TO-CLASSIFY')
    check('v14c 13.2 leftover quantity / unit not filled',
          [(json.loads(l)['quantity'], json.loads(l)['unit']) for l in open(os.path.join(tmp, 'lines.jsonl'), encoding='utf-8')][:5],
          [(None, 'tsp'), (None, 'pinch'), (None, 'handful'), (None, None), (None, None)])
check('v14c 13.2 choose: any TO-CLASSIFY line makes the key TO-CLASSIFY, even when LEFTOVERS has more lines',
      B.choose({'by_cl': {'LEFTOVERS': 9, 'TO-CLASSIFY': 1}}), 'TO-CLASSIFY')
check('v14c 13.2 choose: all LEFTOVERS stays LEFTOVERS', B.choose({'by_cl': {'LEFTOVERS': 3}}), 'LEFTOVERS')
check('v14c 13.2 choose: TIES / UNCLEAR winner unchanged',
      (B.choose({'by_cl': {'TIES': 5, 'TO-CLASSIFY': 1}}), B.choose({'by_cl': {'UNCLEAR': 5, 'TO-CLASSIFY': 1}})), ('TIES', 'UNCLEAR'))
check('v14c 13.2 printed checks come from capture v3_14c',
      {f.__module__ for f in (B.approx_quantity_start, B.second_measure_unit, B.glued_unit)}, {'CC__capture_body_v3_15'})

print('fails', fails)


def test_step6_v5():
    assert fails == 0


if __name__ == '__main__':
    raise SystemExit(fails)
