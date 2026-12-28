"""#632 (19 Dec 2026, docs/handover-transcripts/cc-prompt-632-dash-amount-19DEC2026.md section 7): readings of capture v15
`build`, leftover and the writer's AmountReader, with the corpus CAPTURE_TESTS of run_step6_v15.sh and the live masters.
FROZEN: the readings before the change (commit dbf7b9924); they must not move.
Run: venv/bin/python -m pytest -q phase5/test_632_dash_amount.py"""
import re
import sys

import pytest

from phase5 import ingredient_json_write_v15 as W
from phase5.paths_v15 import CAPTURE
from recipes import capture as C

sys.path.insert(0, CAPTURE)
import leftover_pass_v15 as L                                            # noqa: E402

SH = open(CAPTURE + '/run_step6_v15.sh', encoding='utf-8').read()
CORPUS = set(re.search(r'CAPTURE_TESTS:-([^}]+)}', SH)[1].split())

POINT_2 = [  # raw, phrase = food, quantity, unit
    ('Sugar – 1cup', 'Sugar', '1', 'cup'), ('Sugar - 1cup', 'Sugar', '1', 'cup'), ('Sugar \x96 1cup', 'Sugar', '1', 'cup'),
    ('Sugar–1cup', 'Sugar', '1', 'cup'), ('Sugar –1cup', 'Sugar', '1', 'cup'), ('Sugar– 1cup', 'Sugar', '1', 'cup'),
    ('Flour – 1cup', 'Flour', '1', 'cup'), ('Flour \x96 1cup', 'Flour', '1', 'cup'),
    ('Curd – 2tbsp', 'Curd', '2', 'tbsp'), ('Curd \x96 2tbsp', 'Curd', '2', 'tbsp'),
    ('Garlic – 2cloves', 'Garlic', '2', 'cloves'), ('Butter (soft) – 100g', 'Butter', '100', 'g')]

FROZEN = [  # raw, [(food, phrase, master_food)], no_food_reason, state, (quantity, unit)
    ('Eggs-2', [('Eggs-2', 'Eggs-2', '')], None, 'unknown', (None, None)),
    ('Eggs\u20132', [('Eggs', 'Eggs –', 'eggs')], None, 'approved', ('2', None)),
    ('Eggs -2', [('Eggs', 'Eggs - 2', 'eggs')], None, 'approved', ('2', None)),
    ('Eggs - 2', [('Eggs', 'Eggs - 2', 'eggs')], None, 'approved', ('2', None)),
    ('Eggs 2', [('Eggs', 'Eggs', 'eggs')], None, 'approved', (None, None)),
    ('Eggs-2 cups', [('Eggs', 'Eggs', 'eggs')], None, 'approved', ('2', 'cups')),
    ('Sugar \u2013 1 cup', [('Sugar', 'Sugar', 'sugar')], None, 'approved', ('1', 'cup')),
    ('Sugar \u2013 1 kg', [('Sugar', 'Sugar', 'sugar')], None, 'approved', ('1', 'kg')),
    ('Flour 1cup', [('Flour', 'Flour', 'flour')], None, 'approved', ('1', 'cup')),
    ('Lemon juice \u2013 1 tsp', [('Lemon juice', 'Lemon juice', 'lemon juice')], None, 'approved', ('1', 'tsp')),
    ('Water-3/4 cup', [('Water', 'Water', 'water')], None, 'approved', ('3/4', 'cup')),
    ('Water \x963/4 cup', [('Water', 'Water', 'water')], None, 'approved', ('3/4', 'cup')),
    ('Cornflour \x961 tbsp', [('Cornflour', 'Cornflour', 'cornflour')], None, 'approved', ('1', 'tbsp')),
    ('Cardamom pods \x96 2-3', [('Cardamom pods', 'Cardamom pods', 'cardamom pods')], None, 'approved', ('2-3', None)),
    ('Baking soda (to be added in the end) \x96 1 tsp', [('Baking soda', 'Baking soda', 'baking soda')], None, 'approved', ('1', 'tsp')),
    ('Boiled & mashed potato \u2013 1cup', [('Boiled mashed potato', 'Boiled & mashed potato', 'mashed potato')], None, 'approved', ('1', 'cup')),
    ('Potato boiled & mashed \u2013 1cup', [('Potato', 'Potato', 'potato')], None, 'approved', ('1', 'cup')),
    ("K&N's Combo Wings - 425g", [("K&N's Combo Wings", "K&N's Combo Wings", "K&N's Combo Wings")], None, 'approved', ('425', 'g')),
    ('K&N\u2019s Chicken Tikka Chunks - 400gm', [('Chicken Tikka Chunks', 'K&N’s Chicken Tikka Chunks', 'chicken tikka chunks')], None, 'approved', ('400', 'gm')),
    ('Cinnamon stick-1', [('', '', '')], 'heading', 'approved', (None, None)),
    ('Cinnamon stick \u2013 1', [('Cinnamon stick', 'Cinnamon stick', 'Cinnamon Stick')], None, 'approved', ('1', None)),
    ('V-8 juice', [('juice V-8', 'V-8 juice', 'v-8')], None, 'approved', (None, None)),
    ('8 oz V-8 juice', [('juice V-8', 'V-8 juice', 'v-8')], None, 'approved', ('8', 'oz')),
    ('A-1 sauce', [('A-1 sauce', 'A-1 sauce', '')], None, 'unknown', (None, None)),
    ('U-15 shrimp', [('shrimp', 'U-15 shrimp', 'shrimp')], None, 'approved', (None, None)),
    ('omega-3 eggs', [('eggs', 'omega-3 eggs', 'eggs')], None, 'approved', (None, None)),
    ('Omega\u20133 eggs', [('eggs', 'Omega–3 eggs', 'eggs')], None, 'approved', (None, None)),
    ('Oakdell Omega-3 Brown Eggs', [('', '', '')], 'heading', 'approved', (None, None)),
    ('Level-1 or Phormula-1 mix', [('', '', '')], None, 'pending', (None, None)),
    ('whole-30 mayonnaise', [('mayonnaise', 'whole-30 mayonnaise', 'mayonnaise')], None, 'approved', (None, None)),
    ('Egg-Lands Best Hard Cooked Peeled Eggs', [('', '', '')], 'heading', 'approved', (None, None)),
    ('about-1-inch piece ginger', [('ginger', 'about-1-inch piece ginger', 'ginger')], None, 'approved', (None, None)),
    ('one-14 oz can tomatoes', [('tomatoes', 'one-14 oz can tomatoes', 'tomatoes')], None, 'approved', (None, None)),
    ('one-540 mL can of chickpeas', [('chickpeas', 'one-540 mL can of chickpeas', 'chickpeas')], None, 'approved', (None, None)),
    ('Optional-1 cup chopped walnuts or chocolate chips', [('chopped walnuts', 'chopped walnuts', 'chopped walnuts'), ('chocolate chips', 'chocolate chips', 'chocolate chips')], None, 'approved', ('1', 'cup')),
    ('Butter -1 stick or 1/4 lb.', [('Butter', 'Butter', 'butter')], None, 'approved', (None, None)),
    ('Sour Creme -8oz. or 1 cup', [('Sour Creme', 'Sour Creme', 'sour creme')], None, 'approved', ('8', 'oz')),
    ('7-Up', [('7-Up', '7-Up', '7-up')], None, 'approved', ('7', None)),
    ('vitamin B-12', [('', '', '')], 'heading', 'approved', (None, None)),
    ('5-spice powder', [('5-spice powder', '5-spice powder', '5-spice powder')], None, 'approved', ('5', None)),
    ('1cup Rava/Suji', [('', '', '')], None, 'pending', ('1', 'cup')),
    ('semi-sweet chocolate', [('', '', '')], 'heading', 'approved', (None, None)),
    ('1 lb-2 lb beef', [('beef', 'lb-2 lb beef', 'beef')], None, 'approved', ('1 to 2', 'lb')),
    ('Ghee \x96 for deep frying', [('', '', '')], 'heading', 'approved', (None, None)),
    ('Saffron \x96 a few strands', [('', '', '')], 'heading', 'approved', ('a few', 'strands')),
    ('Saffron \u2013 a few strands', [('', '', '')], 'heading', 'approved', ('a few', 'strands')),
    ('Water \x96 1/2 to \xbe cup (or as required for a semi thick batter)', [('Water', 'Water', 'water')], None, 'approved', (None, None)),
    ('Masoor dal \u2013 30gms/2.5tbsp', [('', '', '')], 'heading', 'approved', ('30', 'gms')),
    ('Cumin \u2013 1tbsp/ 12 gms', [('', '', '')], None, 'pending', ('1', 'tbsp')),
    ('fresh ginger \u2013 2cm piece', [('', '', '')], 'heading', 'approved', ('2cm', 'piece')),
    ('Salt \u2013 1tsp, sugar', [('Salt', 'Salt – 1tsp', 'salt'), ('sugar', 'sugar', 'sugar')], None, 'approved', ('1', 'tsp')),
    ('Potato - Chorizo \u2013 1cup', [('Potato - Chorizo', 'Potato - Chorizo – 1cup', 'Potato - Chorizo')], None, 'approved', ('1', 'cup')),
]


@pytest.fixture(scope='module')
def read():
    saved, p0 = set(C.TESTS), set(C.P0_ON)
    C.TESTS.clear(); C.TESTS.update(CORPUS | C.PO_ON); C.P0_ON.clear()
    C.P0_ON.update(C.TESTS & C.P0_TESTS); C.TESTS.difference_update(C.P0_TESTS)
    ctx, reader = C.make_ctx(), W.AmountReader()

    def one(raw, ln=None):
        j, st = C.build(raw, ln or {}, ctx)
        a = reader('', raw, None)
        return j, st, (a['quantity'], a['unit'])
    one.ctx = ctx
    yield one
    C.TESTS.clear(); C.TESTS.update(saved); C.P0_ON.clear(); C.P0_ON.update(p0)


def test_t27_off():
    assert 'T27' not in CORPUS | C.PO_ON and 'T27' not in L.RUN_TESTS


@pytest.mark.parametrize('stored', [False, True])                        # no stored amount; the amount pass5 stored
@pytest.mark.parametrize('raw,food,qty,unit', POINT_2)
def test_point_2_phrase(read, raw, food, qty, unit, stored):
    j, st, amount = read(raw, {'quantity': qty, 'unit': unit} if stored else {})
    assert (j['raw'], j['phrase'], j['food'], st, amount) == (raw, food, food, 'approved', (qty, unit))


def test_food_without_a_master(read):
    j, st, amount = read('Zxqfood – 1cup')
    assert (j['phrase'], j['food'], st, amount) == ('Zxqfood', 'Zxqfood', 'unknown', ('1', 'cup'))
    assert L.one_food(dict(j, raw='Zxqfood – 1cup', state=st), read.ctx, set()) is None      # leftover keeps the record


@pytest.mark.parametrize('raw,foods,reason,state,amount', FROZEN, ids=[ascii(r[0]) for r in FROZEN])
def test_frozen(read, raw, foods, reason, state, amount):
    j, st, got = read(raw)
    assert [(f.get('food') or '', f.get('phrase') or '', f.get('master_food') or '') for f in j.get('foods') or [j]] == foods
    assert (j.get('no_food_reason'), st, got) == (reason, state, amount)


def test_inventory_lines(tmp_path):
    """phase5/u0096_checks.py: which lines each inventory lists (temporary database)."""
    import argparse, csv, json, sqlite3
    from phase5 import u0096_checks as U
    raws = ['Eggs-2', 'Cinnamon stick-1', 'V-8 juice', 'Water-3/4 cup', 'semi-sweet chocolate', '2-3 onions', 'Curd - 200g',
            'Sugar \x96 1cup', 'Sugar – 1 cup', 'Water \x963/4 cup']
    db = str(tmp_path / 'p5.db'); con = sqlite3.connect(db)
    con.execute('create table recipes (id, url, domain, ingredients, language)')
    con.executemany('insert into recipes values (?, ?, ?, ?, ?)', [
        ('r1', 'u1', 'a.com', json.dumps([{'raw': r, 'food': r, 'line_state': 'unknown'} for r in raws]), 'en'),
        ('r2', 'u2', 'a.com', json.dumps([{'raw': 'Eier-2'}]), 'de')])
    con.commit(); con.close()
    read = lambda f: [r['raw'] if 'raw' in r else r['raw (escaped)'] for r in csv.DictReader(open(tmp_path / f, encoding='utf-8', newline=''))]
    U.inventory_632(argparse.Namespace(outdir=str(tmp_path), db=db))
    assert set(read('point-1-lines.csv')) == {'Eggs-2', 'Cinnamon stick-1', 'V-8 juice'}
    assert set(read('point-2-lines.csv')) == {'Curd - 200g', 'Sugar \\x96 1cup'}
    U.inventory(argparse.Namespace(outdir=str(tmp_path), db=db))
    assert set(read('split-lines.csv')) == {'Water-3/4 cup', 'Water \\x963/4 cup'}
