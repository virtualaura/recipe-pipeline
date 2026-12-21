"""test_optional_align_e2e_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of test_optional_align_e2e_v14c.py; imports point at the v15 copies.
v14c (CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md section 6): copy of test_optional_align_e2e_v14a.py loading capture
v3_14c and leftover_pass_v14c; writer stays v14.
v14a (CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md section 7): copy of test_optional_align_e2e_v14.py loading capture
v3_14a and leftover_pass_v14a; writer stays v14 (no writer copy).
End-to-end test of the v14 build on temp data (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md): copy of
test_optional_align_e2e_v3_12.py. capture v3_14 main -> leftover_pass_v14 main -> writer v14 dry run (temp masters, so
the spec 6.2 masters-rows check reads them) -> optional_align_report_v3_12. Changed checks carry the v14 reason.
Usage: venv/bin/python -I ingredient-cleanup/capture-v3/test_optional_align_e2e_v14c.py
"""
import csv, importlib.util, json, os, sqlite3, sys, tempfile

H = os.path.dirname(os.path.abspath(__file__)) + '/'
ROOT = os.path.abspath(H + '../../')
sys.path.insert(0, ROOT); sys.path.insert(0, H.rstrip('/'))
fails = 0


def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print('FAIL', name, '\n  got ', got, '\n  want', want)
    else:
        print('ok', name)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def run_argv(fn, argv):
    old = sys.argv; sys.argv = argv
    try: fn()
    finally: sys.argv = old


# v14a 4.1: food lines carry a stored amount (printed, or a fixture with the printed line unchanged); a no-amount line
# is a heading. Header lines keep no amount.
RECIPES = [
    ('r1', 'a.com', [{'quantity': '1', 'raw': 'mint', 'group': 'To serve'}, {'quantity': '1', 'raw': 'mint and zzqfood', 'group': 'To serve'},
                     {'quantity': '1/4', 'unit': 'cup', 'raw': '1/4 cup Candied Orange Peel (recipe follows)', 'group': 'Topping', 'optional': True}]),
    ('r2', 'b.com', [{'quantity': '1', 'raw': 'mint', 'group': 'Topping', 'optional': True}, {'quantity': '1', 'raw': 'mint and zzqfood', 'group': 'Topping'},
                     {'quantity': '1', 'raw': 'thyme basil, rosemary, optional', 'group': None}]),
    ('r3', 'boarshead.com', [{'raw': 'Header, Toppings', 'group': None}, {'quantity': '1', 'raw': 'parsley (optional)', 'group': None}]),
    ('r4', 'other.com', [{'raw': 'Header, Toppings', 'group': None}, {'quantity': '1', 'raw': 'mint or parsley and zzqfood', 'group': 'Topping'},
                         {'quantity': '1', 'raw': 'mint or parsley and zzqfood', 'group': 'To serve'}]),
]
S3 = [['mint and zzqfood', 'mint', 'zzqfood', '', 'AND', '', '', ''],
      ['mint or parsley and zzqfood', 'mint', 'parsley', 'zzqfood', 'MIXED', '', '', '']]

with tempfile.TemporaryDirectory() as tmp:
    mdir = os.path.join(tmp, 'masters'); os.makedirs(os.path.join(mdir, 'mapped'))
    with open(os.path.join(mdir, 'X.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['food', 'classification', 'recipes'])
        w.writerows([['mint', 'HERBS', 9], ['parsley', 'HERBS', 9], ['rosemary', 'HERBS', 9]])
    s3p = os.path.join(tmp, 'step3.csv')
    with open(s3p, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['printed_line', 'phrase_1', 'phrase_2', 'phrase_3', 'relation', 'structure', 'header', 'override_case'])
        w.writerows(S3)
    db = os.path.join(tmp, 'p5.db')
    con = sqlite3.connect(db)
    con.execute('create table recipes (id text, url text, domain text, ingredients text, language text)')
    con.executemany('insert into recipes values (?, ?, ?, ?, ?)',
                    [(r, 'https://%s/%s' % (d, r), d, json.dumps(l), 'en') for r, d, l in RECIPES])
    con.commit(); con.close()

    C = load('CC__capture_body_v3_15', H + 'CC__capture_body_v3_15.py')   # v14a: leftover v14a imports this module name
    sys.modules['CC__capture_body_v3_15'] = C
    helper = os.path.join(tmp, 'helper') + '/'; os.makedirs(helper)
    C._HELPER = helper                                                   # NON-LATIN.csv copy to the temp folder
    run = os.path.join(tmp, 'run')
    run_argv(C.main, ['CC__capture_v3_15.py', os.path.join(run, 'capture'), '--db', db, '--masters', mdir + '/', '--step3', s3p])
    L = load('lp14', H + 'leftover_pass_v15.py')
    run_argv(L.main, ['leftover_pass_v15.py', os.path.join(run, 'capture'), mdir, os.path.join(tmp, 'none.csv'),
                      os.path.join(run, 'leftover'), '--db', db])

    from phase5 import ingredient_json_write_v15 as W14
    from phase5 import masters_io_v15 as MIO
    W14._KNOWN = None
    W14.master_foods = lambda folder=None: MIO.master_foods(mdir + '/', W14.run_key, W14.TOK)
    W14.capture_map = lambda folder=None: MIO.load_masters(mdir + '/', W14.run_key, W14.TOK, W14.T30_KEYS)[0]
    _differ = W14.masters_rows_differ
    W14.masters_rows_differ = lambda run_, folder=None: _differ(run_, mdir + '/')
    check('e2e v14: capture and leftover wrote masters-files.csv',
          [os.path.exists(os.path.join(run, d, 'masters-files.csv')) for d in ('capture', 'leftover')], [True, True])
    dry = os.path.join(tmp, 'dry')
    tally, problems = W14.dry_run(os.path.join(run, 'leftover'), dry, db)
    check('e2e writer: no failed check', {k: v for k, v in problems.items() if v}, {})

    R = load('oar', H + 'optional_align_report_v3_12.py')
    rep = os.path.join(tmp, 'report.csv')
    run_argv(R.main, ['optional_align_report_v3_12.py', os.path.join(run, 'leftover'), dry,
                      '--baseline', os.path.join(run, 'leftover'), '--db', db, '--out', rep])
    rows = {r['measure']: r for r in csv.DictReader(open(rep, encoding='utf-8'))}
    for m in ('writer v13 dry run: ' + R.OPT_RULE, 'this script: recipe lines whose record optional differs from line_optional',
              'writer v13 dry run: ' + R.OPT_CAP, 'writer v13 dry run: FAILED: no capture line for the raw',
              'writer v13 dry run: FAILED: recipe counts differ from recipes.tsv',
              'this script: recipe lines with no capture record under their key',
              'this script: capture records without optional true or false'):
        check('e2e report %s' % m, rows[m]['value'], '0')
    check('e2e report recipe lines', rows['this script: recipe lines']['value'], '11')
    check('e2e report every line approved = dry run',
          rows['recipes with every line approved (writer v13 dry run)']['value'],
          rows['recipes with every line approved (leftover summary)']['value'])
    check('e2e MIXED rows split by optional', (rows['MIXED.csv rows, optional false']['value'],
                                               'MIXED.csv rows, optional true' in rows), ('1', False))
    sample = [json.loads(l) for l in open(os.path.join(dry, 'sample-recipes.jsonl'), encoding='utf-8')]
    lines = {(s['id'], i): l for s in sample for i, l in enumerate(s['ingredients'])}
    check('e2e orange peel under Topping: pointer, optional false',
          (lines[('r1', 2)]['no_food_reason'], lines[('r1', 2)]['optional']), ('pointer', False))
    check('e2e thyme basil keeps optional after the leftover food read',
          (lines[('r2', 2)]['optional'], lines[('r2', 2)]['master_food'], lines[('r2', 2)]['line_state']),
          (True, 'rosemary', 'approved'))
    check('e2e mint and zzqfood: two states by optional',
          (lines[('r1', 1)]['line_state'], lines[('r2', 1)]['line_state']), ('approved', 'unknown'))
    check('e2e boarshead Header heading; other.com own reading',
          (lines[('r3', 0)]['no_food_reason'], lines[('r4', 0)]['raw']), ('heading', 'Header, Toppings'))
    check('e2e no file written outside the temp folder', os.listdir(helper), ['NON-LATIN.csv'])
    # v14a spec section 3: writer v14 unit_from_capture_food drops unit `sprigs` on capture food `thyme sprigs`, so the
    # writer is not copied.
    check('e2e v14a writer v14: thyme sprigs, unit sprigs not kept',
          W14.unit_from_capture_food({'quantity': '2', 'unit': 'sprigs', 'unit_standard': 'sprig'}, '2 thyme sprigs',
                                     {'food': 'thyme sprigs', 'master_food': 'thyme sprigs'}).get('unit'), None)

print('fails', fails)


def test_optional_align_e2e():
    assert fails == 0


if __name__ == '__main__':
    raise SystemExit(fails)
