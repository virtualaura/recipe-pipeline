import csv, json, sqlite3, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from comma_tails import connector, tail


def test_first_comma():
    assert tail('2 cup cooked, crushed bacon, drained') == 'crushed bacon, drained'
    assert tail('1 cup bacon (thick, smoked), cooked and drained.') == 'cooked and drained'
    assert tail('1,5kg beef brisket') is None and tail('1,5kg beef, diced') == 'diced'
    assert tail('75, ml, Coconut Milk') == 'ml, Coconut Milk'
    assert tail('3 tbsp cilantro (chopped, for garnish)') is None and tail('butter,') is None
    assert connector('1 cup bacon, cooked and drained') and not connector('1/2 onion, diced')


def test_list_joins_equal_texts_and_keeps_and_or_lines(tmp_path):
    db = tmp_path / 't.db'; con = sqlite3.connect(db)
    con.execute('create table recipes (id text, language text, ingredients text)')
    L = lambda *x: json.dumps([{'raw': r, 'line_state': 'approved' if s == 'heading' else s, 'food': 'x' if s == 'approved' else None,
                                 'no_food_reason': 'heading' if s == 'heading' else None} for r, s in x])
    con.executemany('insert into recipes values (?,?,?)', [
        ('a', 'en', L(('1 onion, Chopped', 'approved'), ('bacon, cooked and drained', 'pending'), ('2 eggs', 'approved'), ('salt, to taste', 'heading'))),
        ('b', 'en', L(('2 leeks,  chopped.', 'approved'))), ('c', 'fr', L(('1 oignon, haché', 'approved')))])
    con.commit(); con.close()
    subprocess.run([sys.executable, str(ROOT / 'tools/comma_tails.py'), '--db', str(db), '--out', str(tmp_path), '--workers', '1'], check=True)
    r = list(csv.reader(open(tmp_path / 'comma-tails.csv', encoding='utf-8')))[1:]
    assert [x[:7] for x in r] == [['chopped', '2', '0', '2', '0', '0', '0'], ['cooked and drained', '1', '1', '0', '0', '0', '1'],
                                   ['to taste', '1', '0', '0', '1', '0', '0']]
