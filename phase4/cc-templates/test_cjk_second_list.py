"""Chinese and Japanese second-list capture: CURSOR-NON-LATIN-TEMPLATE-CLEANUP-PLAN-08NOV2026.md, section "Test".

Each fixture is the ingredient scope cut from a saved page (fixtures/cjk_second_list/<name>.html). baseline.json holds
the rows and scope index ingredients() returned on 8 November 2026, before the check, equal to the rows stored in
state/cc-templates.db. Every call uses the domain's template file as saved; no `skip` is added for this rule (a skip
the template already has, e.g. tanigawa-jozo.com, tastefrance.com, stays).

The check is not written yet. Until it is, the tests that need a row dropped fail; the tests that need rows unchanged
pass.
"""
import json
import re
import sys
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply as ap  # noqa: E402

FIX = HERE / 'fixtures' / 'cjk_second_list'
BASE = json.loads((FIX / 'baseline.json').read_text(encoding='utf-8'))
CJK = re.compile(r'[぀-ゟァ-ヺー-ヿ㐀-鿿]')


def run(name):
    """(row texts, scope index) from ingredients() on the fixture, with the domain's template."""
    spec = json.loads((HERE / 'templates' / f"{BASE[name]['domain']}.json").read_text(encoding='utf-8'))['ingredients']
    soup = BeautifulSoup((FIX / f'{name}.html').read_text(encoding='utf-8'), 'lxml')
    rows, alt = ap.ingredients(soup, spec)
    return [r['text'] for r in rows], alt


def base(name):
    return [r['text'] for r in BASE[name]['rows']]


# Pages where the rule drops nothing: rows and scope index stay as stored.
UNCHANGED = [
    'tastefrance-stewed-hamburger-steak',      # 卵 1 個 is one CJK row among 16 English rows
    'tastefrance-baked-mont-dor',              # Mont d'Or x 1, then 8 Japanese rows
    'maindish-bluefin-tuna-sashimi',           # Wasabi S&B, one Latin-only row
    'maindish-mentaiko-cream-spaghetti',       # Butter 18g, one Latin-only row
    'maindish-deep-fried-basa',                # 13 Japanese rows, then Salt & Pepper
    'tanigawa-recipe-f52',                     # first scope returned; second scope holds method steps
    'tanigawa-recipe-f89',
    'nomss-chinese-papaya-soup',               # 1 C Black Eye Peas 眉豆 1杯
    'thewoksoflife-braised-eggs-with-noodles',  # 1 tablespoon spicy bean sauce (辣豆瓣酱)
    'ciao-salted-butter-roll',                 # 40 g 法國老麵 / starter*
]


@pytest.mark.parametrize('name', UNCHANGED)
def test_unchanged(name):
    rows, alt = run(name)
    assert alt == BASE[name]['alternative']
    assert rows == base(name)


@pytest.mark.parametrize('name', sorted(BASE))
def test_scope_index_and_order_kept(name):
    """The check runs on the scope already returned: same index, no new row, kept rows in stored order."""
    rows, alt = run(name)
    assert alt == BASE[name]['alternative']
    it = iter(base(name))
    assert all(r in it for r in rows), 'a row is new or out of stored order'


@pytest.mark.parametrize('name,dropped,kept', [
    ('okinawa-shrimp-chili',
     ['2）茄子 1條（隨意切開）', '3）生薑 適量', '3）蒜頭 適量', '5）水溶生粉 適量', '4）水 200ml'],
     ['2) 1 egg plant (cut into random pieces)', '3) 1 tsp doubanjiang (spicy bean paste)',
      '4) 20-40g KOKUTO (adjust to taste)']),
    ('okinawa-purple-sweet-potato-muffin',
     ['A沖繩香檸果汁 1湯匙', 'A乾燥香草 1湯匙', 'A原味乳酪 3湯匙'],
     ['A) 1 tablespoon shikuwasa juice', '60g Okinawa purple sweet potato']),
    ('okinawa-awamelon',
     ['苦瓜 2片', '苦瓜糖漿 5mL'],                       # 5mL is the unit ml
     ['忠孝酒造 夢航海 25mL', 'JA沖繩 沖繩香檸泡盛利口酒 25mL', '5ml bitter gourd syrup']),
    ('okinawa-awamori-basil-smash',                     # 比嘉… is the first of six CJK rows here: in the run
     ['比嘉酒造 殘波「白」30mL', '菠蘿酒 15mL', '羅勒葉 4-5塊'],
     ['30ml Zanpa White']),
    ('okinawa-sweet-berries',                           # 比嘉… is followed by 榛果儷Frangelico 20mL: not a run
     ['檸檬汁 10mL', '士多啤梨泥 10mL'],
     ['比嘉酒造 殘波「白」30mL', '榛果儷Frangelico 20mL', '30ml Zanpa White']),
    ('okinawa-nostalgia',
     ['菠蘿酒 15mL', '檸檬汁 10mL'],
     ['金巴利Campari 20mL', '20ml Campari']),
    ('okinawa-brown-sugar-sukiyaki',
     [],
     ['・onion (1)', '・cooking sake (200ml)']),          # ・ does not make an English row a CJK row
    ('anncoojournal-apple-walnut-brownies',
     ['120克 牛油'],
     ['120g Butter']),
    ('foodiebaker-black-vinegar-drumsticks',
     ['鸡腿 2个'],
     ['2 large chicken drumsticks']),
])
def test_second_list(name, dropped, kept):
    rows, _ = run(name)
    for t in dropped:
        assert t in base(name), f'fixture row missing: {t}'
        assert t not in rows, f'kept: {t}'
    for t in kept:
        assert t in base(name), f'fixture row missing: {t}'
        assert t in rows, f'dropped: {t}'


@pytest.mark.parametrize('name', ['okinawa-shrimp-chili', 'okinawa-brown-sugar-sukiyaki',
                                  'anncoojournal-apple-walnut-brownies', 'foodiebaker-black-vinegar-drumsticks'])
def test_english_rows_all_kept(name):
    """Every stored row with no CJK character stays."""
    rows, _ = run(name)
    assert [t for t in base(name) if not CJK.search(t)] == [t for t in rows if not CJK.search(t)]


def test_sukiyaki_chinese_run_dropped():
    """The ・ bullet must not hide the English run: the Chinese run on brown-sugar-sukiyaki is dropped."""
    rows, _ = run('okinawa-brown-sugar-sukiyaki')
    assert 'A味醂 200cc' in base('okinawa-brown-sugar-sukiyaki')
    assert 'A味醂 200cc' not in rows


def test_end_check_skips_dropped_second_list():
    """anncoojournal.com prints the English list, then the Chinese list, then 'Instructions'. With the Chinese rows
    dropped, the Chinese lines after the last English row are the second list, not a missed section."""
    import checks
    rows = ['120g Butter', '180g Semi sweet chocolate, chop to pieces', '2 Eggs']
    lines = rows + ['120克 牛油', '180克 半甜巧克力, 切碎', '2个 鸡蛋', 'Instructions']
    assert checks.end_check(rows, lines)[0] == 'confirmed'
    # one Chinese amount line alone after an English list is still a missed section
    assert checks.end_check(rows, rows + ['60克 烤香核桃，切碎', '1 cup walnuts', 'Instructions'])[0] == 'amount_after'
