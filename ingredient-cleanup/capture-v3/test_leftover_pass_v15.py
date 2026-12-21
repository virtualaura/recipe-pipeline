"""test_leftover_pass_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of test_leftover_pass_v14c.py; imports point at the v15 copies.
v14c (CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md section 6): copy of test_leftover_pass_v14a.py run on
leftover_pass_v14c.py.
Tests for leftover_pass_v14a.py (v14a build, CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md section 7): copy of
test_leftover_pass_v14.py run on leftover_pass_v14a.py, then the v14a cases (section `v14a`).
Tests for leftover_pass_v14.py: copy of test_leftover_pass_v10.py, then the v14 cases of spec 6.1 (end).
Runs main() on a temp run folder, temp masters and a temp recipes DB. Nothing outside the temp folder is written.
Usage: python3 -I test_leftover_pass_v14c.py
"""
import csv, importlib.util, json, os, sqlite3, sys, tempfile

H = os.path.dirname(os.path.abspath(__file__)) + '/'
fails = 0


def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print('FAIL', name, '\n  got ', got, '\n  want', want)
    else:
        print('ok', name)


def item(phrase, master='', cl=''):
    return {'phrase': phrase, 'food': phrase, 'qualifiers': [], 'master_food': master, 'classification': cl,
            'classification_2': ''}


def rec(raw, optional, state, occ, group=None, domain=None, foods=None, rel=None, structure=None, **one):
    r = {'raw': raw, 'quantity': None, 'unit': None, 'unit_standard': None, 'alt_quantity': None, 'alt_unit': None,
         'alt_unit_standard': None, 'group': group, 'optional': optional}
    if foods:
        r.update(phrase='', food='', qualifiers=[], master_food='', classification='', classification_2='',
                 food_relation=rel, foods=foods)
        if structure is not None: r['structure'] = structure
    else:
        r.update(item(raw), **one)
    if domain: r['domain'] = domain
    r.update(occurrences=occ, state=state)
    return r


RECORDS = [
    rec('parsley and zzqfood', True, 'approved', 1, 'To serve', foods=[item('parsley', 'parsley', 'HERBS'), item('zzqfood')], rel='and'),
    rec('parsley and zzqfood', False, 'unknown', 1, 'Topping', foods=[item('parsley', 'parsley', 'HERBS'), item('zzqfood')], rel='and'),
    rec('mint or parsley and zzqfood', False, 'unknown', 1, 'Topping', foods=[item('mint'), item('parsley', 'parsley', 'HERBS'), item('zzqfood')], rel='mixed', structure=''),
    rec('mint or parsley and zzqfood', True, 'unknown', 1, 'To serve', foods=[item('mint'), item('parsley', 'parsley', 'HERBS'), item('zzqfood')], rel='mixed', structure=''),
    rec('thyme basil, rosemary, optional', True, 'unknown', 1, phrase='thyme basil', food='thyme basil', quantity='1'),  # v14a 4.1: stored-amount fixture, printed line unchanged
    rec('Header, Toppings', False, 'approved', 1, domain='boarshead.com', no_food_reason='heading', phrase='', food=''),
    rec('Header, Toppings', False, 'unknown', 1, domain='other.com', phrase='Header, Toppings'),
    rec('Header, Cheddar Waffles', False, 'unknown', 1, domain='boarshead.com', phrase='Header, Cheddar Waffles'),
    rec('zzq salt', True, 'unknown', 1, phrase='zzq salt'),               # mark differs from line_optional
]
RECIPES = [
    ('r1', 'a.com', [{'raw': 'parsley and zzqfood', 'group': 'To serve'}, {'raw': 'mint or parsley and zzqfood', 'group': 'To serve'}]),
    ('r2', 'b.com', [{'raw': 'parsley and zzqfood', 'group': 'Topping'}, {'raw': 'mint or parsley and zzqfood', 'group': 'Topping'}]),
    ('r3', 'c.com', [{'raw': 'thyme basil, rosemary, optional', 'group': None}]),
    ('r4', 'boarshead.com', [{'raw': 'Header, Toppings', 'group': None}]),
    ('r5', 'other.com', [{'raw': 'Header, Toppings', 'group': None}]),
    ('r6', 'boarshead.com', [{'raw': 'Header, Cheddar Waffles', 'group': None}]),
]

with tempfile.TemporaryDirectory() as tmp:
    run, out, mdir = os.path.join(tmp, 'run'), os.path.join(tmp, 'out'), os.path.join(tmp, 'masters')
    os.makedirs(run); os.makedirs(os.path.join(mdir, 'mapped'))
    with open(os.path.join(run, 'lines.jsonl'), 'w', encoding='utf-8') as fh:
        for r in RECORDS: fh.write(json.dumps(r) + '\n')
    with open(os.path.join(run, 'MIXED.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['printed_line', 'optional', 'domain', 'structure', 'reason', 'recipe lines'])
        w.writerow(['mint or parsley and zzqfood', 'false', '', '', 'structure not readable', 1])
    with open(os.path.join(mdir, 'X.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['food', 'classification', 'recipes'])
        w.writerows([['mint', 'HERBS', 9], ['parsley', 'HERBS', 9], ['rosemary', 'HERBS', 9]])
    db = os.path.join(tmp, 'p5.db')
    con = sqlite3.connect(db)
    con.execute('create table recipes (id text, ingredients text, domain text, language text)')
    con.executemany('insert into recipes values (?, ?, ?, ?)', [(r, json.dumps(l), d, 'en') for r, d, l in RECIPES])
    con.commit(); con.close()

    spec = importlib.util.spec_from_file_location('lp14', H + 'leftover_pass_v15.py')
    L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
    old = sys.argv
    sys.argv = ['leftover_pass_v15.py', run, mdir, os.path.join(tmp, 'no-unclear.csv'), out, '--db', db]
    try: L.main()
    finally: sys.argv = old

    got = [json.loads(l) for l in open(os.path.join(out, 'lines.jsonl'), encoding='utf-8')]
    by = {L.record_key(r): r for r in got}
    tsv = {r['id']: r for r in csv.DictReader(open(os.path.join(out, 'recipes.tsv'), encoding='utf-8'))}
    summ = {r['measure']: r['after leftover pass'] for r in csv.DictReader(open(os.path.join(out, 'summary.csv'), encoding='utf-8'))}

    check('v10 one output record per input record', len(got), len(RECORDS))
    check('v10 two records, same raw, both states kept',
          (by[('parsley and zzqfood', True)]['state'], by[('parsley and zzqfood', False)]['state']), ('approved', 'unknown'))
    check('v10 recount r1 (optional readings)', (tsv['r1']['lines_approved'], tsv['r1']['lines_not_in_run']), ('2', '0'))
    check('v10 recount r2 (required readings)', (tsv['r2']['lines_unknown'], tsv['r2']['lines_not_in_run']), ('2', '0'))
    check('v10 MIXED required reading not re-read', by[('mint or parsley and zzqfood', False)]['state'], 'unknown')
    check('v10 MIXED required does not block the optional reading',
          by[('mint or parsley and zzqfood', True)]['state'], 'approved')
    r = by[('thyme basil, rosemary, optional', True)]
    check('v10 re-read keeps the optional mark', (r['optional'], r['state'], r.get('master_food')), (True, 'approved', 'rosemary'))
    check('v10 recount r3', tsv['r3']['lines_approved'], '1')
    check('v10 Header records keep their site',
          sorted(k for k in by if k[0] == 'Header, Toppings'),
          [('Header, Toppings', 'boarshead.com', False), ('Header, Toppings', 'other.com', False)])
    check('v10 Header recount per site', (tsv['r4']['lines_not_in_run'], tsv['r5']['lines_not_in_run']), ('0', '0'))
    check('v10 Header other.com re-read keeps domain', by[('Header, Toppings', 'other.com', False)].get('domain'), 'other.com')
    other = by[('Header, Toppings', 'other.com', False)]
    check('v10 Header other.com is not an HD heading; v14a 4.1: no stored amount, so capture v3_14a re-reads it as a heading',
          (other.get('no_food_reason') == 'heading', other['state'] == 'approved'), (True, True))
    bh = by[('Header, Cheddar Waffles', 'boarshead.com', False)]
    check('v10 Header boarshead.com unknown is a heading', (bh['state'], bh.get('no_food_reason'), bh.get('domain')), ('approved', 'heading', 'boarshead.com'))
    changes = list(csv.DictReader(open(os.path.join(out, 'changes.csv'), encoding='utf-8')))
    check('v10 HD writes the boarshead.com heading', 'HD' in [row['rule'] for row in changes if row['printed line'] == 'Header, Cheddar Waffles'], True)
    check('v10 HD does not write the other.com heading', 'HD' in [row['rule'] for row in changes if row['printed line'] == 'Header, Toppings'], False)
    check('v10 mark guard: not re-read', by[('zzq salt', True)]['state'], 'unknown')
    check('v10 mark guard counted',
          summ['v10: unknown lines not re-read, optional of the normalised line differs (lines / recipe lines)'], '1 / 1')

# ---------- v14 (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 4.5 / 6.1), live masters ----------
spec14 = importlib.util.spec_from_file_location('lp14b', H + 'leftover_pass_v15.py')
L = importlib.util.module_from_spec(spec14); spec14.loader.exec_module(L)
cap = L.cap
cap.TESTS.update(L.RUN_TESTS | cap.PO_ON); cap.P0_ON.update(L.RUN_P0)
lctx = cap.make_ctx(); lctx.junkcheck = {}


def reread(raw, **ln):
    """Capture the line with its stored amount keys, then the leftover re-read. -> (rule or None, state)."""
    j, st = cap.build(raw, dict(ln), lctx)
    j = dict(j, raw=raw, **{k: ln.get(k) for k in ('quantity', 'unit', 'alt_quantity', 'alt_unit')})
    if st != 'unknown': return 'capture', st
    got = L.several_foods(j, lctx, set()) if j.get('foods') else L.one_food(j, lctx, set())
    return (got[0], got[2]) if got else (None, 'unknown')


# PO 19 Dec: WHEAT.csv now holds `gluten free gnocchi`. Capture matches that master.
# Leftover GF stays dropped: the line is not rewritten to `gnocchi`.
_gf_j, _gf_st = cap.build('500g San Remo Gluten Free Gnocchi', dict(quantity='500', unit='g'), lctx)
check('v14 4.5 GF dropped: 500g San Remo Gluten Free Gnocchi matches master gluten free gnocchi',
      (_gf_st, _gf_j.get('master_food'), _gf_j.get('classification'), hasattr(L, 'GFREE')),
      ('approved', 'gluten free gnocchi', 'WHEAT:PASTA:GF', False))
for raw, ln, rule in [
        ('Spices Salt, pepper, lemon juice, vinegar', dict(quantity='1'), 'C1'),
        ('Sprinkle with Powdered Sugar. Serve with Maple Syrup for dipping.', dict(quantity='1'), 'D1'),
        ('4 cups (1L) GAY LEA - Cottage Cheese 4%', dict(quantity='4', unit='cups', alt_quantity='1', alt_unit='L'), 'BD'),
        ('Meat from the capon legs', dict(quantity='1'), 'MT'),
        ('m & M’s & red icing pen', dict(quantity='1'), 'N4')]:   # v14a 4.1: C1/D1/MT/N4 lines carry a stored-amount
                                                                   # fixture so they reach the leftover pass
    check('v14 4.5 %s dropped: %s stays unknown' % (rule, raw), reread(raw, **ln), (None, 'unknown'))
# v14: `Rub` (a SUB-HEADER row, no amount) is a heading already in capture v3_14 (spec 4.1.4); v10 read it at H2.
check('v14 4.5 Rub is still a heading', (reread('Rub'), cap.build('Rub', {}, lctx)[0].get('no_food_reason')),
      (('capture', 'approved'), 'heading'))
_r = reread('Glaze (optional)')
check('v14 4.5 Glaze (optional) is still a heading', _r[1] == 'approved' and _r[0] in ('H1', 'H2', 'capture'), True)
check('v14 4.5 SECTION gone', hasattr(L, 'SECTION'), False)
check('v14 4.5 H1/H2 words hold the SUB-HEADER rows and the OPTIONAL-WORDS headings',
      all(w in L.HEADING for w in ('rub', 'glaze', 'for serving', 'for garnish')), True)
check('v14 4.5 toppings stays off (PO 12 Dec)', 'toppings' in L.HEADING, False)
check('v14 dropped rule functions gone', [hasattr(L, n) for n in ('mid_dot_cut', 'outside_commas', 'lead_amount', 'GFREE')],
      [False, False, False, False])

# ---------- v14a (CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md sections 5 and 7) ----------
check('v14a capture import name', L.cap.__name__, 'CC__capture_body_v3_15')
check('v14a leftover source imports CC__capture_body_v3_15',
      'import CC__capture_body_v3_15 as cap' in open(H + 'leftover_pass_v15.py', encoding='utf-8').read(), True)
_mk = 'Makes about 6 servings.'
# v14c 4.1: `6 servings` is an amount after the food, so capture v3_14c leaves this line unknown; leftover Y1 heads it.
check('v14c Makes about 6 servings.: unknown in capture v3_14c, heading after leftover Y1',
      (cap.build(_mk, {}, lctx)[1], reread(_mk)), ('unknown', ('Y1', 'approved')))
_y = L.one_food({'raw': _mk, 'phrase': 'Makes about', 'food': 'Makes about', 'qualifiers': [], 'master_food': '',
                 'classification': '', 'classification_2': '', 'quantity': None, 'unit': None}, lctx, set())
check('v14a Makes about 6 servings. (leftover v14 capture shape) is a heading after leftover Y1',
      (_y[0], _y[1].get('no_food_reason'), _y[2]) if _y else None, ('Y1', 'heading', 'approved'))
check('v14a Makes about 6 servings.: no master row added', _y[1].get('master_food') if _y else None, '')
# v14a section 6: headings_caught_v14a.py on temp leftover files and temp masters (never on corpus JSON here)
_hc = importlib.util.spec_from_file_location('hc14a', os.path.join(H, '..', 'CC-shared-cleanup-v14', 'headings_caught_v14a.py'))
HC = importlib.util.module_from_spec(_hc); _hc.loader.exec_module(HC)
with tempfile.TemporaryDirectory() as tmp:
    md = os.path.join(tmp, 'masters'); os.makedirs(os.path.join(md, 'mapped')); os.makedirs(os.path.join(md, 'not-main'))
    for fname, rows in (('SPICES.csv', [['SPICES', '', 'seasonings', 9]]), ('OILS.csv', [['OILS', '', 'olive oil', 9]]),
                        ('NON-INGREDIENT.csv', [['NON-INGREDIENT:SUB-HEADER', '', 'sauce', 9]]),
                        ('JUNK.csv', [['JUNK', '', 'frosting', 9]]), ('not-main/TO-CLASSIFY.csv', [['', '', 'zzqthing', 1]])):
        with open(os.path.join(md, fname), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh); w.writerow(['classification', 'classification_2', 'food', 'recipes']); w.writerows(rows)
    def _r(raw, **kw):
        d = {'raw': raw, 'optional': False, 'occurrences': 1, 'state': 'approved', 'food': '', 'master_food': '',
             'classification': '', 'no_food_reason': None}
        d.update(kw); return d
    v14r = [_r('Seasonings', food='Seasonings', master_food='seasonings', classification='SPICES'),
            _r('Olive Oil', food='Olive Oil', master_food='olive oil', classification='OILS'),
            _r('Sauce', food='Sauce', master_food='sauce', classification='NON-INGREDIENT:SUB-HEADER'),
            _r('Frosting', food='Frosting', master_food='frosting', classification='JUNK'),
            _r('zzqthing', food='zzqthing', master_food='zzqthing', state='unknown'), _r('zzqother', food='zzqother', state='unknown'),
            _r('For the cake', no_food_reason='heading'), _r('1 cup frosting', food='frosting', master_food='frosting')]
    v14ar = [_r(x['raw'], occurrences=5 if x['raw'] == 'Seasonings' else 1, no_food_reason='heading') for x in v14r[:7]] + \
            [_r('1 cup frosting', food='frosting', master_food='frosting'), _r('New line', no_food_reason='heading')]
    for name, rows in (('v14.jsonl', v14r), ('v14a.jsonl', v14ar)):
        with open(os.path.join(tmp, name), 'w', encoding='utf-8') as fh:
            for x in rows: fh.write(json.dumps(x) + '\n')
    outp = os.path.join(tmp, 'caught.csv')
    HC.main([os.path.join(tmp, 'v14.jsonl'), os.path.join(tmp, 'v14a.jsonl'), outp, '--masters', md])
    got = list(csv.DictReader(open(outp, encoding='utf-8')))
    check('v14a 6 catch CSV columns', list(got[0].keys()), ['raw', 'occurrences', 'v14_food', 'v14_master_food',
          'v14_classification', 'v14_state', 'v14_no_food_reason', 'master_file', 'master_kind'])
    check('v14a 6 catch CSV rows: new headings only, v14 headings and food lines left out',
          sorted((x['raw'], x['occurrences'], x['master_file'], x['master_kind']) for x in got),
          sorted([('Seasonings', '5', 'SPICES.csv', 'food'), ('Olive Oil', '1', 'OILS.csv', 'food'),
                  ('Sauce', '1', 'NON-INGREDIENT.csv', 'NON-INGREDIENT'), ('Frosting', '1', 'JUNK.csv', 'JUNK'),
                  ('zzqthing', '1', 'not-main/TO-CLASSIFY.csv', 'not-main'), ('zzqother', '1', 'none', 'none')]))
    check('v14a 6 catch CSV: only the named CSV written', sorted(os.listdir(tmp)), ['caught.csv', 'masters', 'v14.jsonl', 'v14a.jsonl'])
print('fails', fails)


def test_leftover_v10():
    assert fails == 0


if __name__ == '__main__':
    raise SystemExit(fails)
