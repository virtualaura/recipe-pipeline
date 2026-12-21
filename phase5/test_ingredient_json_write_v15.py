"""test_ingredient_json_write_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of test_ingredient_json_write_v14.py; imports point at the v15 copies.
Tests for writer v14 (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md): every test of test_ingredient_json_write_v13.py on
writer v14, then the v14 cases (setup state equal to v13, classification_3, spec 6.2 checks).
Temp run folders and temp recipe DBs only. Run: venv/bin/python -m pytest -q phase5/test_ingredient_json_write_v14.py"""
import csv, json, os, sqlite3

import pytest

from phase5 import ingredient_json_write_v4 as W4
from phase5 import ingredient_json_write_v7 as W7
from phase5 import ingredient_json_write_v13 as W13v13
from phase5 import ingredient_json_write_v15 as W13      # v14: the v13 tests below run on writer v14
from phase5 import ingredient_json_write_v15 as W14
from phase5.line_optional import line_optional

KNOWN = {f: f for f in ('mint', 'parsley', 'salt', 'sugar')}


def item(phrase, master='', cl=''):
    return {'phrase': phrase, 'food': phrase, 'qualifiers': [], 'master_food': master, 'classification': cl,
            'classification_2': ''}


def rec(raw, optional, state, occ, domain=None, foods=None, **one):
    r = {'raw': raw, 'optional': optional, 'occurrences': occ, 'state': state}
    if foods: r.update(foods=foods, food_relation='and')
    else: r.update(item(raw, raw if state == 'approved' else ''), **one)
    if domain: r['domain'] = domain
    return r


@pytest.fixture(autouse=True)
def masters(monkeypatch):
    monkeypatch.setattr(W4, 'master_foods', lambda: KNOWN)       # no masters folder read
    monkeypatch.setattr(W14, 'master_foods', lambda folder=None: KNOWN)
    monkeypatch.setattr(W14, 'capture_map', lambda folder=None: {})          # v14 label checks: no master rows
    monkeypatch.setattr(W14, 'masters_rows_differ', lambda run, folder=None: [])   # v14: tested apart below


def make_run(tmp, records, recipes, counts=None):
    run = os.path.join(tmp, 'run'); os.makedirs(run)
    with open(os.path.join(run, 'lines.jsonl'), 'w', encoding='utf-8') as fh:
        for r in records: fh.write(json.dumps(r) + '\n')
    cap = {W13.record_key(r): r for r in records}
    with open(os.path.join(run, 'recipes.tsv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['id', 'lines_total', 'lines_approved', 'lines_unknown', 'lines_reject', 'lines_pending'])
        for rid, dom, lines in recipes:
            if counts and rid in counts:
                w.writerow([rid, *counts[rid]]); continue
            sts = [cap[W13.stored_key(l, dom)[0]]['state'] for l in lines]
            w.writerow([rid, len(sts), *(sts.count(s) for s in ('approved', 'unknown', 'reject', 'pending'))])
    db = os.path.join(tmp, 'p5.db')
    con = sqlite3.connect(db)
    con.execute('create table recipes (id text, url text, domain text, ingredients text, language text)')
    con.executemany('insert into recipes values (?, ?, ?, ?, ?)',
                    [(rid, 'https://%s/%s' % (dom, rid), dom, json.dumps(l), 'en') for rid, dom, l in recipes])
    con.commit(); con.close()
    return run, db


def summary(out):
    return {r['measure']: r['value'] for r in csv.DictReader(open(os.path.join(out, 'summary.csv'), encoding='utf-8'))}


CASES = [('1/4 teaspoon red pepper flakes (optional)', None), ('salt', None), ('mint', 'To serve'), ('mint', 'Topping'),
         ('1 teaspoon thyme, plus more for garnish (optional)', None), ('Suggested: lime wedges', None),
         ('To Garnish: mint', None), ('chai', 'chai tiramisu (mini cups, optional)'), ('parsley', '→ Garnish')]


@pytest.mark.parametrize('raw,group', CASES)
@pytest.mark.parametrize('flag', [True, False, None])
def test_json_optional_is_line_optional(raw, group, flag):
    stored = {'raw': raw, 'group': group, 'optional': flag}
    line = W13.build_line(stored, rec(raw, line_optional(raw, group), 'approved', 1))
    assert line['optional'] is line_optional(raw, group)


def test_json_optional_not_called(monkeypatch):
    monkeypatch.setattr(W4, 'json_optional', lambda *_: (_ for _ in ()).throw(AssertionError('json_optional called')))
    W13.build_line({'raw': 'salt', 'group': None, 'optional': True}, rec('salt', False, 'approved', 1))


def test_v4_json_optional_still_imports():
    from phase5.ingredient_json_write_v4 import json_optional
    assert json_optional({'raw': 'salt', 'optional': True}) is True        # v4 behaviour unchanged


def test_build_line_same_as_v4_apart_from_optional():
    for raw, group, cap in (('2 cups sugar', None, rec('sugar', False, 'approved', 1)),
                            ('mint and zzq', 'To serve', rec('mint and zzq', True, 'approved', 1,
                                                             foods=[item('mint', 'mint', 'HERBS'), item('zzq')])),
                            ('Header, Toppings', None, rec('Header, Toppings', False, 'approved', 1, no_food_reason='heading'))):
        stored = {'raw': raw, 'group': group, 'optional': True}
        a = W13.build_line(stored, cap)
        b = W13v13.build_line(stored, cap)                     # v14: compared with writer v13 (v13 compared with v4 + v7)
        assert tuple(a) == W4.LINE_KEYS and a.pop('optional') is line_optional(raw, group)
        b.pop('optional')
        assert a == b


def test_line_state_from_record_with_same_mark(tmp_path):
    records = [rec('mint and zzq', True, 'approved', 1, foods=[item('mint', 'mint', 'HERBS'), item('zzq')]),
               rec('mint and zzq', False, 'unknown', 1, foods=[item('mint', 'mint', 'HERBS'), item('zzq')])]
    cap = {W13.record_key(r): r for r in records}
    a, ca = W13.line_of({'raw': 'mint and zzq', 'group': 'To serve'}, cap, 'a.com')
    b, cb = W13.line_of({'raw': 'mint  and zzq', 'group': 'Topping', 'optional': True}, cap, 'b.com')
    assert (a['optional'], a['line_state'], ca is records[0]) == (True, 'approved', True)
    assert (b['optional'], b['line_state'], cb is records[1]) == (False, 'unknown', True)


def test_header_reading_stays_on_its_site():
    bh = rec('Header, Toppings', False, 'approved', 1, domain='boarshead.com', no_food_reason='heading')
    cap = {W13.record_key(bh): bh}
    line, _ = W13.line_of({'raw': 'Header, Toppings', 'group': None}, cap, 'boarshead.com')
    assert line['no_food_reason'] == 'heading'
    assert W13.line_of({'raw': 'Header, Toppings', 'group': None}, cap, 'other.com') == (None, None)
    other = rec('Header, Toppings', False, 'unknown', 1, domain='other.com', phrase='Header, Toppings')
    cap[W13.record_key(other)] = other
    line, c = W13.line_of({'raw': 'Header, Toppings', 'group': None}, cap, 'other.com')
    assert (c is other, line['no_food_reason'], line['line_state']) == (True, None, 'unknown')


def test_new_lines_uses_the_same_lookup():
    records = [rec('mint', True, 'approved', 1), rec('mint', False, 'approved', 1),
               rec('Header, Toppings', False, 'approved', 1, domain='boarshead.com', no_food_reason='heading')]
    cap = {W13.record_key(r): r for r in records}
    ing = json.dumps([{'raw': 'mint', 'group': 'To serve'}, {'raw': 'mint', 'group': 'Topping'},
                      {'raw': 'Header, Toppings', 'group': None}])
    lines, st = W13.new_lines(ing, cap, None, 'boarshead.com')
    assert [l['optional'] for l in lines] == [True, False, False] and st['approved'] == 3
    assert W13.new_lines(ing, cap, None, 'other.com') == (None, None)


def test_dry_run_every_line(tmp_path):
    records = [rec('mint', True, 'approved', 1), rec('mint', False, 'approved', 2),
               rec('mint and zzq', True, 'approved', 1, foods=[item('mint', 'mint', 'HERBS'), item('zzq')]),
               rec('mint and zzq', False, 'unknown', 1, foods=[item('mint', 'mint', 'HERBS'), item('zzq')]),
               rec('Header, Toppings', False, 'approved', 1, domain='boarshead.com', no_food_reason='heading'),
               rec('Header, Toppings', False, 'unknown', 1, domain='other.com', phrase='Header, Toppings')]
    recipes = [('r1', 'a.com', [{'raw': 'mint', 'group': 'To serve'}, {'raw': 'mint and zzq', 'group': 'To serve'}]),
               ('r2', 'b.com', [{'raw': 'mint', 'group': 'Topping', 'optional': True},
                                {'raw': 'mint and zzq', 'group': 'Topping'}, {'raw': 'mint', 'group': None}]),
               ('r3', 'boarshead.com', [{'raw': 'Header, Toppings', 'group': None}]),
               ('r4', 'other.com', [{'raw': 'Header, Toppings', 'group': None}])]
    run, db = make_run(str(tmp_path), records, recipes)
    out = os.path.join(str(tmp_path), 'out')
    tally, problems = W13.dry_run(run, out, db)
    s = summary(out)
    assert {k: v for k, v in s.items() if k.startswith('FAILED') and v != '0'} == {}
    assert (tally['recipes'], tally['lines'], tally['recipes with every line approved']) == (4, 7, 2)
    assert tally['lines optional false, loader flag true'] == 1
    assert sorted(os.listdir(out)) == ['masters-files.csv', 'problems.csv', 'recipe-hashes.csv', 'sample-recipes.csv',
                                       'sample-recipes.jsonl', 'summary.csv']


def test_dry_run_counts_a_record_without_optional(tmp_path):
    records = [{'raw': 'salt', 'occurrences': 1, 'state': 'approved', **item('salt', 'salt')}]   # older run: no optional
    run, db = make_run(str(tmp_path), records, [('r1', 'a.com', [{'raw': 'salt', 'group': None}])])
    tally, problems = W13.dry_run(run, os.path.join(str(tmp_path), 'out'), db)
    assert problems['capture records without optional true or false'] == 1 and problems[W13.OPT_CAP] == 1


def test_dry_run_count_check_kept(tmp_path):
    records = [rec('mint', True, 'approved', 1)]
    run, db = make_run(str(tmp_path), records, [('r1', 'a.com', [{'raw': 'mint', 'group': 'To serve'}])],
                       counts={'r1': (1, 0, 1, 0, 0)})
    _, problems = W13.dry_run(run, os.path.join(str(tmp_path), 'out'), db)
    assert problems['recipe counts differ from recipes.tsv'] == 1


def test_write_refuses_live_db_without_real(tmp_path):
    with pytest.raises(SystemExit, match='needs --real'):
        W13.write('run', W13.DB, None, None, str(tmp_path))


# ---------- v14 ----------

def test_classification_3_from_capture():
    c = rec('1 can chili beans', False, 'approved', 1)
    c.update(master_food='chili beans', classification='BEANS&PULSES:BEANS', classification_2='SPICES:SPICY:CHILI-PEPPER',
             classification_3='X:Y')
    line = W14.build_line({'raw': '1 can chili beans', 'group': None}, c)
    assert (line['classification_2'], line['classification_3']) == ('SPICES:SPICY:CHILI-PEPPER', 'X:Y')
    two = rec('mint and zzq', False, 'unknown', 1, foods=[dict(item('mint', 'mint', 'HERBS'), classification_3='Z'), item('zzq')])
    line = W14.build_line({'raw': 'mint and zzq', 'group': None}, two)
    assert [f['classification_3'] for f in line['foods']] == ['Z', None]


def test_no_v4_to_v13_import():
    src = open(W14.__file__, encoding='utf-8').read()
    assert not any('ingredient_json_write_v%d' % v in src.split('"""', 2)[2] for v in range(4, 14))
    assert 'phase5.units' not in src and 'CC__capture_body_v3_8' not in src.split('"""', 2)[2]
    code = '\n'.join(l.split('#')[0] for l in src.split('"""', 2)[2].splitlines())
    for old in ('lines_v3', 'ingredient_lines_v4', 'item_amounts_v4', 'quantities import', 'line_rules_v3', 'line_optional import'):
        assert old not in code, old


def test_check_line_v14():
    row = {'food': 'chili beans', 'classification': 'BEANS&PULSES:BEANS', 'classification_2': 'SPICES:SPICY:CHILI-PEPPER',
           'classification_3': 'A:B'}
    cmap = {'chili beans': row, 'rice cereal': {'food': 'rice cereal', 'classification': 'JUNK'}}
    def line(**it):
        c = rec('x', False, 'approved', 1); c.update(it)
        return W14.build_line({'raw': 'x', 'group': None}, c)
    ok = line(food='chili beans', master_food='chili beans', classification=row['classification'],
              classification_2=row['classification_2'], classification_3='A:B')
    assert W14.check_line_v14(ok, cmap) == []
    two = line(food='chili beans', master_food='chili beans', classification=row['classification'],
               classification_2=row['classification_2'])
    assert set(W14.check_line_v14(two, cmap)) == {W14.FEWER_LABELS, W14.NO_THIRD}
    assert W14.check_line_v14(line(food='rice cereal', master_food='rice cereal', classification='JUNK'), cmap) == []
    salt = line(food='chicken broth', master_food='chicken broth', classification='MEAT', qualifiers=[{'word': 'low-sodium'}])
    assert W14.check_line_v14(salt, {}) == [W14.SALT_OUT]
    salt_in = line(food='low-sodium chicken broth', master_food='chicken broth', classification='MEAT',
                   qualifiers=[{'word': 'low-sodium'}])
    assert W14.check_line_v14(salt_in, {}) == []
    bad_std = dict(ok, unit='cups', unit_standard='zzz')
    assert W14.check_line_v14(bad_std, cmap) == [W14.STD_DIFF]


def test_masters_rows_differ(tmp_path):
    m = tmp_path / 'm'; (m / 'mapped').mkdir(parents=True)
    (m / 'X.csv').write_text('classification,food,recipes\nA,a,1\n', encoding='utf-8')
    run = tmp_path / 'out' / 'leftover'; cap = tmp_path / 'out' / 'capture'; run.mkdir(parents=True); cap.mkdir()
    real = W14.MIO.file_hashes
    import importlib
    W = importlib.reload(W14)                                    # the autouse fixture patched masters_rows_differ
    try:
        assert len(W.masters_rows_differ(str(run), str(m))) == 2           # both files missing
        W.MIO.write_file_hashes(str(run), str(m)); W.MIO.write_file_hashes(str(cap), str(m))
        assert W.masters_rows_differ(str(run), str(m)) == []
        (m / 'X.csv').write_text('classification,food,recipes\nA,a,1\nB,b,2\n', encoding='utf-8')
        assert [f for _, f in W.masters_rows_differ(str(run), str(m))] == ['X.csv', 'X.csv']
    finally:
        assert W.MIO.file_hashes is real


def test_live_masters_vs_12dec_run_hashes(capsys):
    """Print master files whose rows or sha256 now differ from the 12 Dec v14 capture/leftover masters-files.csv."""
    from phase5.paths_v15 import MASTERS
    run = os.path.join(ROOT_DIR, 'ingredient-cleanup', 'capture-v3', 'run-12DEC-v14', 'leftover')
    got = W14.MIO.read_file_hashes(os.path.join(run, W14.MIO.MASTERS_FILES_CSV))
    mine = W14.MIO.file_hashes(MASTERS)
    diffs = []
    for f in sorted(set(mine) | set(got or {})):
        a, b = (got or {}).get(f), mine.get(f)
        if a != b:
            diffs.append('%s run=%s now=%s' % (f, a, b))
    with capsys.disabled():
        print('masters-files differ %d' % len(diffs), flush=True)
        for line in diffs:
            print(line, flush=True)
    assert got is not None


def test_living_ties_classified_rows(capsys):
    """Print living TIES.csv rows whose classification is not a TIES holding label."""
    import csv
    path = os.path.join('/Users/laura/GitHub-mini2025/supabase-recipe-labelling/masters/not-main/TIES.csv')
    rows = []
    with open(path, encoding='utf-8-sig', newline='') as fh:
        for r in csv.DictReader(fh):
            cl = (r.get('classification') or '').strip()
            if not cl or cl == 'TIES' or cl.startswith('TIES:'):
                continue
            rows.append((cl, (r.get('classification_2') or '').strip(), (r.get('food') or '').strip()))
    with capsys.disabled():
        print('living TIES classified rows', len(rows), flush=True)
        for cl, c2, food in rows:
            print('%s | %s | %s' % (cl, c2, food), flush=True)
    assert os.path.isfile(path)


def test_masters_foods_same_rows_as_v13_on_fixture(tmp_path):
    """Spec 6.1: master foods equal on the test fixtures (v13 read them through CC__capture_body_v3_8.load_masters)."""
    import sys
    from phase5 import masters_io_v15 as MIO
    m = tmp_path / 'm'; (m / 'mapped').mkdir(parents=True)
    rows = {'HERBS.csv': [('HERBS', 'Mint', 9), ('HERBS', 'mint', 3), ('HERBS', 'parsley', 5)],
            'SPICES.csv': [('SPICES', 'Salt', 9)], 'NON-INGREDIENT.csv': [('NON-INGREDIENT:SUB-HEADER', 'Sauce', 9)],
            'IGNORE.csv': [('IGNORE', 'water', 9)], 'SUGAR.csv': [('SUGAR', 'sugar', 4)]}
    for f, rs in rows.items():
        (m / f).write_text('classification,classification_2,food,recipes\n' + ''.join('%s,,%s,%d\n' % r for r in rs),
                           encoding='utf-8')
    (m / 'mapped' / 'SUGAR.csv').write_text('classification,classification_2,food,recipes\nSUGAR:WHITE,,sugar,2\n', encoding='utf-8')
    if W4.CAPTURE not in sys.path:
        sys.path.insert(0, W4.CAPTURE)
    from CC__capture_body_v3_8 import load_masters as lm8
    v13 = {}
    for r in lm8(str(m) + '/').values():
        cl = str(r.get('classification') or '').upper()
        if r.get('file') in W4.NOT_FOOD_FILES or cl.startswith(('NOT FOOD', 'NON-FOOD', 'NON-INGREDIENT')):
            continue
        v13[W4.ws(r.get('food')).lower()] = W4.ws(r.get('food')).lower()
    assert MIO.master_foods(str(m) + '/', W14.run_key, W14.TOK) == v13 == {'mint': 'mint', 'parsley': 'parsley',
                                                                          'salt': 'salt', 'sugar': 'sugar'}


def test_live_master_food_map_versus_writer_v4():
    """F3: compare the v14 writer food map with writer v4 master_foods on the live masters. No name is removed here."""
    import sys
    from phase5 import masters_io_v15 as MIO
    from phase5.paths_v15 import CAPTURE, MASTERS
    v14 = set(MIO.writer_foods(MASTERS))
    if CAPTURE not in sys.path:
        sys.path.insert(0, CAPTURE)
    from CC__capture_body_v3_8 import load_masters as lm8
    v4 = set()
    for r in lm8(MASTERS).values():
        cl = str(r.get('classification') or '').upper()
        if r.get('file') in W4.NOT_FOOD_FILES or cl.startswith(('NOT FOOD', 'NON-FOOD', 'NON-INGREDIENT')):
            continue
        f = W4.ws(r.get('food')).lower()
        if f:
            v4.add(f)
    only14 = sorted(v14 - v4)
    only4 = sorted(v4 - v14)
    print('master food map: v14', len(v14), 'v4', len(v4), 'only_v14', len(only14), 'only_v4', len(only4))
    print('only_v14_sample', only14[:20])
    print('only_v4_sample', only4[:20])
    assert v14, 'v14 writer food map is empty'
    assert v4, 'writer v4 food map is empty'


V14_LIVE = ['phase5/masters_io_v15.py', 'phase5/line_state_v15.py', 'phase5/paths_v15.py', 'phase5/ingredient_json_write_v15.py',
            'phase5/lines_v15.py', 'phase5/ingredient_lines_v15.py', 'phase5/item_amounts_v15.py', 'phase5/rule_score_v15.py',
            'phase5/word_sets_v15.py', 'phase5/phrase_scan_v15.py', 'phase5/line_rules_v15.py', 'phase5/quantities_v15.py',
            'phase5/line_optional_v15.py',
            'ingredient-cleanup/capture-v3/CC__capture_body_v3_15.py', 'ingredient-cleanup/capture-v3/CC__capture_v3_15.py',
            'ingredient-cleanup/capture-v3/leftover_pass_v15.py', 'ingredient-cleanup/capture-v3/build_to_classify_v15.py',
            'recipe-language/lexicon_v14.py']
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _module_assignments(path):
    """(line, target) of every assignment to an attribute of an imported module in `path`, and every call of a
    helper_lists.apply_* patcher."""
    import ast
    tree = ast.parse(open(path, encoding='utf-8').read())
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.asname or a.name.split('.')[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods |= {a.asname or a.name for a in n.names if a.name[:1].islower() and not a.name.startswith('_')}
    out = []
    for n in ast.walk(tree):
        targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign)) else []
        for t in targets:
            for e in (t.elts if isinstance(t, ast.Tuple) else [t]):
                base = e
                while isinstance(base, ast.Attribute):
                    base = base.value
                if isinstance(e, ast.Attribute) and isinstance(base, ast.Name) and base.id in mods:
                    out.append((n.lineno, ast.unparse(e)))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr.startswith('apply_') \
                and n.func.attr not in ('apply_carry', 'apply_percent_qualifiers'):
            out.append((n.lineno, 'call ' + n.func.attr))
        if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'setattr':
            out.append((n.lineno, 'setattr'))
    return out


@pytest.mark.parametrize('path', V14_LIVE)
def test_no_v14_file_assigns_into_another_module(path):
    """Spec 6.1 (fix round 12 Dec): no v14 live file assigns into another module."""
    assert _module_assignments(os.path.join(ROOT_DIR, path)) == []


@pytest.mark.parametrize('path', V14_LIVE)
def test_no_v14_file_imports_phase5_units(path):
    src = open(os.path.join(ROOT_DIR, path), encoding='utf-8').read()
    code = '\n'.join(l.split('#')[0] for l in src.splitlines())
    assert 'phase5.units' not in code.replace('phase5/units.py', '') and 'from phase5 import units' not in code


def test_v14_amount_path_imports_no_old_amount_module():
    """The writer v14 amount path loads the v14 copies only (no lines_v3 / ingredient_lines_v4 / phase5.units)."""
    import subprocess, sys as _s
    code = ('import sys; sys.path.insert(0, %r); from phase5 import ingredient_json_write_v15 as W; W.setup(); '
            'W.AmountReader()(None, "2 cups flour", None); '
            'print(sorted(m for m in sys.modules if m in ("phase5.units", "phase5.lines_v3", "phase5.lines_v4", '
            '"phase5.ingredient_lines_v4", "phase5.rule_score_v4", "phase5.word_sets_v4", "phase5.phrase_scan_v3", '
            '"phase5.item_amounts_v4", "phase5.quantities", "phase5.line_rules_v3")))' % ROOT_DIR)
    out = subprocess.run([_s.executable, '-I', '-c', code], capture_output=True, text=True, timeout=600)
    assert out.returncode == 0, out.stderr[-2000:]
    loaded = out.stdout.strip().splitlines()[-1]
    # ingredient_lines_v3 (COUNT_UNIT source in v13) is not imported either; see test_count_unit_same_as_v13
    assert loaded == '[]', loaded


def test_count_unit_same_as_v13():
    from phase5 import ingredient_lines_v3, ingredient_lines_v15
    assert ingredient_lines_v15.COUNT_UNIT.pattern == ingredient_lines_v3.COUNT_UNIT.pattern


def test_setup_state_same_as_v13(monkeypatch):
    """Spec 6.1: every value writer v13 sets at run time equals the value the v14 copies read themselves (live helper
    files and masters). Three values bound to the code UNITS list in v13 read the UNITS.csv pattern in v14 (fix round
    12 Dec); the readings that change on a 5,000-line sample are in amount-v14-sample-diff.csv."""
    monkeypatch.undo()
    W13v13.setup()
    from phase5 import (lines_v3 as L3, ingredient_lines_v4 as IL4, quantities as Q, phrase_scan_v3 as P3,
                        rule_score_v4 as R4, word_sets_v4 as WS4, lines_v4 as L4)
    from phase5 import (lines_v15 as L, ingredient_lines_v15 as IL, quantities_v15 as Q14, phrase_scan_v15 as P,
                        rule_score_v15 as R, word_sets_v15 as WS)
    from phase5 import helper_lists as HL
    W14.setup()
    assert (L.UNITS, IL.UNITS, L.LINE.pattern) == (L3.UNITS, IL4.UNITS, L3.LINE.pattern)
    assert (IL.PLUS_MID.pattern, IL.UNIT_WORD.pattern) == (IL4.PLUS_MID.pattern, IL4.UNIT_WORD.pattern)
    import inspect
    assert inspect.getsource(L.split) == inspect.getsource(L4.split)                   # split of lines_v4
    assert (IL.KEEP_IN_FOOD, IL.KEEP_IN_FOOD_PHRASES) == (IL4.KEEP_IN_FOOD, IL4.KEEP_IN_FOOD_PHRASES)
    assert Q14.WORDS == Q.WORDS
    assert set(L.app_foods()) == set(L3.app_foods()) and set(IL.approved_foods()) == set(IL4.approved_foods())
    # Spec 6.1: v13 setup holds these; v14 must hold them too (same object on a second call).
    assert L3.app_foods() is L3.app_foods() and IL4.approved_foods() is IL4.app_foods()
    assert P3.index() is P3.index()
    assert L.app_foods() is L.app_foods() and IL.approved_foods() is L.app_foods()
    assert P.index() is P.index()
    from phase5 import masters_io_v15 as MIO
    assert MIO.writer_foods() is MIO.writer_foods()
    assert MIO.writer_capture_map() is MIO.writer_capture_map()
    assert HL.units() is HL.units()
    assert P.index() == P3.index()
    assert IL.NOT_FOOD == set() and IL4.NOT_FOOD != set()
    assert IL.COUNT_UNIT.pattern == IL4.COUNT_UNIT.pattern
    with pytest.raises(RuntimeError):
        L.load_phrases()
    pat = HL.amount_reader_pattern()
    assert (R.UNITS, WS.UNIT.pattern) == (pat, r"^(?:%s)\.?$" % pat)                  # v13: the code list
    assert (R4.UNITS, WS4.UNIT.pattern) != (R.UNITS, WS.UNIT.pattern)


@pytest.mark.parametrize('raw,q,u,food', [('2 kaffir lime leaves', '2', None, 'kaffir lime leaves'),
                                          ('2 garlic cloves', '2', 'cloves', 'garlic'),
                                          ('1 cinnamon stick', '1', None, 'cinnamon stick')])
def test_amounts_unchanged_v13_v14(monkeypatch, raw, q, u, food):
    """Spec 6.1 amounts: the writer v14 line equals the writer v13 line (both readings kept, spec 4.3)."""
    monkeypatch.undo()
    W13v13.setup()
    c = rec(raw, False, 'approved', 1); c.update(food=food, phrase=food, master_food=food)
    stored = {'raw': raw, 'group': None, 'quantity': q, 'unit': u}
    a = W13v13.build_line(stored, c, W13v13.W4.AmountReader()(None, raw, None))
    W14.setup()
    b = W14.build_line(stored, c, W14.AmountReader()(None, raw, None))
    assert a == b
    print(raw, '->', b['quantity'], b['unit'], b['unit_standard'], b['food'])


def test_app_foods_returns_one_frozenset():
    """Writer v14 amount reader: app_foods and approved_foods return the same frozenset on every call, as writer v6
    use_masters did. A replaced writer_foods dict builds a new frozenset (tests that swap the master map)."""
    from phase5 import lines_v15 as L, masters_io_v15 as MIO
    first = L.app_foods()
    assert first is L.app_foods() and first is L.approved_foods()
    assert first == frozenset(MIO.writer_foods())
    fake = {'mint': 'mint'}
    old = MIO.writer_foods
    try:
        MIO.writer_foods = lambda folder=None: fake
        got = L.app_foods()
        assert got == frozenset(fake) and got is L.app_foods() and got is not first
    finally:
        MIO.writer_foods = old
    restored = L.app_foods()
    assert restored == frozenset(MIO.writer_foods()) and restored is L.app_foods()


def test_amount_reader_time_v13_v14(monkeypatch, capsys):
    """Time uncached AmountReader calls on writer v13 and writer v14. Prints seconds. Does not fail on a ratio.
    First 160 lines can include one-time scan setup. The second 160 are the steady cost."""
    import time
    monkeypatch.undo()
    raws = ['%d cups flour %d' % (n, n) for n in range(80)] + ['salt %d' % n for n in range(80)]
    ones = ['parsleyx%d' % n for n in range(80)]
    W13v13.setup()
    r13 = W13v13.W4.AmountReader()
    t0 = time.perf_counter()
    for raw in raws:
        r13(None, raw, None)
    t13 = time.perf_counter() - t0
    W14.setup()
    r14 = W14.AmountReader()
    t0 = time.perf_counter()
    for raw in raws:
        r14(None, raw, None)
    t14 = time.perf_counter() - t0
    t0 = time.perf_counter()
    for raw in raws:
        r14(None, raw + ' again', None)
    t14b = time.perf_counter() - t0
    t0 = time.perf_counter()
    for raw in ones:
        r13(None, raw, None)
    t13one = time.perf_counter() - t0
    t0 = time.perf_counter()
    for raw in ones:
        r14(None, raw, None)
    t14one = time.perf_counter() - t0
    with capsys.disabled():
        print('amount reader 160 uncached: v13 first %.3fs v14 first %.3fs v14 second %.3fs' % (t13, t14, t14b),
              flush=True)
        print('amount reader 80 one-word: v13 %.3fs v14 %.3fs' % (t13one, t14one), flush=True)
    assert t13 > 0 and t14 > 0 and t14b > 0


def test_std_unit_has_no_fallback():
    """Spec 4.2.1: a word with no UNITS.csv standard has none. A range of two known units still compares by standard."""
    from phase5.lines_v15 import std_unit
    from phase5.ingredient_lines_v15 import amount_shape
    assert std_unit('zzz') is None
    assert std_unit('Tablespoons') == 'tbsp'
    got = amount_shape('1 cup to 2 cups flour')
    assert got and got[0] == 'range'


def test_lists_read_from_connectors_equal_code():
    """Spec 4.4.1 (fix round 12 Dec): lists v14 reads from CONNECTORS.csv equal the code lists they replace (words read
    == words in code; the patterns by their text). Mapping: ingredient-cleanup/CC-shared-cleanup-v14/code-lists-map-v14.csv."""
    import sys as _s
    from phase5 import ingredient_lines_v4 as IL4, ingredient_lines_v15 as IL14
    for n in ('PLUS_TAIL', 'LIST', 'LIST_SEP'):
        assert getattr(IL14, n).pattern == getattr(IL4, n).pattern and getattr(IL14, n).flags == getattr(IL4, n).flags, n
    cap = os.path.join(ROOT_DIR, 'ingredient-cleanup', 'capture-v3')
    if cap not in _s.path:
        _s.path.insert(0, cap)
    import CC__capture_body_v3_15 as C14
    assert C14.LEAD_T26 == {'your', 'use', 'using', 'my', 'our'}             # CC__capture_body_v3_12.py:469


# ---------- 15 Dec: lines_heading (PO, CURSOR-STEP7-PLAN-v3-15DEC2026.md 8c.3) ----------
from phase5 import line_state_v15 as LS


def _h(n_head, n_food):
    return [{'no_food_reason': 'heading'}] * n_head + [{'no_food_reason': None, 'food': 'mint'}] * n_food


@pytest.mark.parametrize('n_head,n_food,count,held', [(3, 0, 3, True), (1, 3, 1, False), (3, 7, 3, False),
                                                      (4, 6, 4, True), (0, 0, 0, False), (0, 5, 0, False)])
def test_heading_lines_and_share(n_head, n_food, count, held):
    lines = _h(n_head, n_food)
    assert LS.heading_lines(lines) == count
    assert LS.heading_overload(LS.heading_lines(lines), len(lines)) is held


def test_lines_heading_column_written_and_rolled_back(tmp_path):
    import shutil
    records = [rec('mint', False, 'approved', 2),
               rec('For the sauce', False, 'approved', 2, no_food_reason='heading', phrase='For the sauce'),
               rec('Topping', False, 'approved', 1, no_food_reason='heading', phrase='Topping')]
    recipes = [('r1', 'a.com', [{'raw': 'For the sauce', 'group': None}, {'raw': 'Topping', 'group': None}]),  # all heading
               ('r2', 'b.com', [{'raw': 'For the sauce', 'group': None}, {'raw': 'mint', 'group': None},
                                {'raw': 'mint', 'group': None}, {'raw': 'mint', 'group': None}])]          # 1 of 4
    run, db = make_run(str(tmp_path), records, recipes)
    out = os.path.join(str(tmp_path), 'out')
    tally, problems = W14.dry_run(run, out, db)
    assert {k: v for k, v in summary(out).items() if k.startswith('FAILED') and v != '0'} == {}
    assert tally['recipes with heading share > 0.30'] == 1
    assert summary(out)['recipes with heading share > 0.30'] == '1'
    assert summary(out)['PUSH HOLD heading share > 30% (recipe count)'] == '1'
    assert summary(out)['PUSH HOLD heading share > 30% (percent of recipes)'] == '50.00%'
    assert 'push_supabase.ready' in summary(out)['PUSH HOLD rule']
    assert sorted((j['id'], j['lines_heading']) for j in map(json.loads, open(os.path.join(out, 'sample-recipes.jsonl')))) \
        == [('r1', 2), ('r2', 1)]
    backup = os.path.join(str(tmp_path), 'backup.db'); shutil.copy(db, backup)
    written, skipped = W14.write(run, db, backup, os.path.join(out, 'recipe-hashes.csv'), out, stamp='s1')
    assert (written, skipped) == (2, [])
    con = sqlite3.connect(db)
    assert dict(con.execute('select id, lines_heading from recipes')) == {'r1': 2, 'r2': 1}
    assert dict(con.execute('select id, lines_total from recipes')) == {'r1': 2, 'r2': 4}
    con.close()
    W14.rollback(db, 's1', out)
    con = sqlite3.connect(db)
    assert con.execute('select count(*) from recipes where lines_heading is not null or lines_total is not null '
                       'or valued_at is not null').fetchone()[0] == 0
    con.close()


# ---------- 19 Dec (cc-prompt-u0096-glued-dash-19DEC2026.md 8.2): U+0096 and a dash glued to the amount ----------

@pytest.mark.parametrize('raw,food,qty,unit,clean', [
    ('Water \x963/4 cup', 'Water', '3/4', 'cup', 'Water – 3/4 cup'),
    ('Cornflour \x961 tbsp', 'Cornflour', '1', 'tbsp', 'Cornflour – 1 tbsp'),
    ('Sugar \x96 1cup', 'Sugar', '1', 'cup', 'Sugar – 1 cup'),
    ('Water–3/4 cup', 'Water', '3/4', 'cup', 'Water – 3/4 cup'),
    ('Water-3/4 cup', 'Water', '3/4', 'cup', 'Water - 3/4 cup'),
    ('Lemon juice – 1 tsp', 'Lemon juice', '1', 'tsp', None),
    ('Flour 1-1/2 cups', 'Flour', '1 1/2', 'cups', None)])
def test_glued_dash_line(raw, food, qty, unit, clean):
    """A line stored as a heading (no amounts) gets its food from the capture record and its amount from AmountReader."""
    stored = {'raw': raw, 'group': None, 'quantity': None, 'unit': None, 'no_food_reason': 'heading'}
    cap = {'raw': raw, 'optional': False, 'state': 'approved', **item(food, food.lower(), 'X')}
    line = W14.build_line(stored, cap, W14.AmountReader(KNOWN)(None, raw, None))
    assert (line['raw'], line['raw_clean'], line['food'], line['quantity'], line['unit'], line['no_food_reason']) == \
        (raw, clean, food, qty, unit, None)


def test_amount_reader_keeps_the_degree_sign():
    r = W14.AmountReader(KNOWN)(None, '3/4 cup + 2 tbsp maple syrup, reduced to 111° C', None)
    assert (r['quantity'], [a['quantity'] for a in r['amounts']]) == (None, ['3/4', '2'])
