"""test_CC__capture_v3_15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of test_CC__capture_v3_14c.py; imports point at the v15 copies. v15 cases at the end (spec 10 PART_OF, spec 11 #626, spec 12 container leftover, spec 14 salt comma foods).
v14c (CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md section 6): copy of test_CC__capture_v3_14a.py run on
CC__capture_body_v3_14c.py, then the v14c cases (section `v14c` at the end).
v14a (CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md section 7): copy of test_CC__capture_v3_14.py run on
CC__capture_body_v3_14a.py, then the v14a cases (section `v14a` at the end). Changed checks name the v14a reason.
Tests for capture body v3_14 (v14 build, CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md): every check of
test_CC__capture_v3_12.py run on CC__capture_body_v3_14.py, then the v14 cases of spec section 6.1 (section `v14`
at the end, run on the live masters).
v3_14 removed `add_master`; the fixture rows are written to a temporary masters folder and read with
`load_masters` (phase5/masters_io_v14.py), one file per class as before.
Usage: python3 -I test_CC__capture_v3_14c.py
"""
import importlib.util, os, tempfile

H = os.path.dirname(os.path.abspath(__file__)) + '/'
spec = importlib.util.spec_from_file_location('c314a', H + 'CC__capture_body_v3_15.py')
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)

ROWS = [
    ('blueberries', 'FRUIT:BERRY', 9), ('whipped cream', 'DAIRY', 9), ('cream cheese', 'DAIRY', 9),
    ('cream', 'DAIRY', 9), ('flat-leaf parsley', 'HERBS', 9),
    ('parsley', 'HERBS', 9), ('Parsley', 'HERBS', 1), ('boneless skinless chicken thighs', 'MEAT:WHITE', 9),
    ('chicken thighs', 'MEAT:WHITE', 9), ('hot sauce', 'CONDIMENTS', 9), ('salt', 'SPICES:SALT', 9),
    ('black pepper', 'SPICES:SPICY', 9), ('pepper', 'SPICES:SPICY', 9), ('Sugar', 'SUGAR', 9),
    ('lime', 'FRUIT:CITRUS', 9), ('lime juice', 'FRUIT:CITRUS', 9), ('lemon', 'FRUIT:CITRUS', 9),
    ('lemons', 'FRUIT:CITRUS', 9), ('lemon zest', 'FRUIT:CITRUS', 9), ('lemon juice', 'FRUIT:CITRUS', 9),
    ('apple cider', 'FRUIT', 9), ('okra', 'VEGGIES', 9), ('frozen peas', 'VEGGIES', 9),
    ('peas and carrots', 'VEGGIES', 9), ('milk', 'DAIRY:MILK', 9), ('cocoa powder', 'SEEDS&NUTS:SEEDS', 9),
    ('butter', 'DAIRY', 9), ('unsalted butter', 'DAIRY', 9), ('sweet cream', 'DAIRY', 9),
    ('egg', 'EGGS', 9),
    ('garlic', 'VEGGIES', 9), ('fettuccine', 'WHEAT:PASTA', 9), ('pasta', 'WHEAT:PASTA', 9),
    ('kosher salt', 'SPICES:SALT', 9), ('sea salt', 'SPICES:SALT', 9), ('mayonnaise', 'CONDIMENTS', 9),
    ('sweetener', 'SUGAR', 9), ('tomatoes', 'VEGGIES', 9), ('tomato paste', 'VEGGIES', 9),
    ('crescent rolls', 'JUNK', 9), ('breast milk', 'NON-FOOD', 9),
    ('JUSTIN’S® Classic Almond Butter', 'JUNK', 9),
    ('grated parmesan', 'DAIRY:CHEESE', 9), ('parmesan cheese', 'DAIRY:CHEESE', 9),
    ('large egg', 'EGGS', 9), ('egg yolks', 'EGGS', 9), ('egg yolk', 'EGGS', 9),
    ('amarula', 'ALCOHOL', 9), ('whisky', 'ALCOHOL', 9),
    ('digestives', 'JUNK', 9), ('biscuits', 'JUNK', 9),
    ('water', 'IGNORE', 9), ('ice', 'IGNORE', 9),
    ('wooden skewers', 'NON-INGREDIENT:NOT-FOOD', 9),
    ('mushrooms', 'VEGGIES', 9), ('chocolate-hazelnut spread', 'JUNK', 9),
    ('mixed seeds', 'SEEDS&NUTS:SEEDS', 9),
    ('flour', 'WHEAT', 9), ('all-purpose flour', 'WHEAT', 9),
]
import csv as _csv
_FIX = tempfile.mkdtemp(prefix='c314-masters-')                 # v3_14: fixture rows as master files
_by = {}
for f, cl, n in ROWS:
    fname = {'ALCOHOL': 'ALCOHOL.csv', 'JUNK': 'JUNK.csv', 'IGNORE': 'IGNORE.csv',
             'NON-INGREDIENT:NOT-FOOD': 'NON-INGREDIENT.csv'}.get(cl, 'X.csv')
    _by.setdefault(fname, []).append([cl, '', f, n])
os.makedirs(os.path.join(_FIX, 'mapped'))
for fname, rows in _by.items():
    with open(os.path.join(_FIX, fname), 'w', encoding='utf-8', newline='') as fh:
        w = _csv.writer(fh); w.writerow(['classification', 'classification_2', 'food', 'recipes']); w.writerows(rows)
M = C.load_masters(_FIX)
S3 = {
    '12 ounces fettuccine or pasta of choice': (['fettuccine', 'pasta of choice'], 'OR', '', False),
    '5 oz. frozen peas and carrots': (['frozen peas and carrots'], 'none', '', False),
}
CTX = C.Ctx(M, S3)
fails = 0


def b(raw, **ln):
    return C.build(raw, ln, CTX)


def q(j):
    return [x['word'] for x in j['qualifiers']]


def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print('FAIL', name, '\n  got ', got, '\n  want', want)


def put(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        import csv
        w = csv.writer(fh)
        w.writerow(['classification', 'classification_2', 'food', 'recipes'])
        w.writerows(rows)


check('QUALIFIERS from helper has chopped', 'chopped' in C.QUALIFIERS, True)
check('QUAL_37 from helper has peeled', 'peeled' in C.QUAL_37, True)
check('v3_9 measure lead from UNITS.csv (scoop)', 'scoop' in C.MEASURE_WORDS, True)
check('v3_9 lead keeps each (after bare number)', 'each' in C.MEASURE_WORDS, True)
check('v3_9 lead keeps gms', 'gms' in C.MEASURE_WORDS, True)
check('v3_9 T11 count_after has clove not stick',
      ('clove' in C.COUNT_UNITS, 'stick' in C.COUNT_UNITS), (True, False))
# v14 spec 4.2.2: capture is_unit reads UNITS.csv capture_strips=yes; `stick` is such a row, so T11 amount_unit
# now takes it (v3_12 expected False: STD_UNIT of phase5/units.py had no count words).
check('v3_9d file count has stick; v14: T11 takes it (capture_strips)',
      ('stick' in C.COUNT_ALL, C.second_measure_unit('stick'), C.amount_unit('stick')),
      (True, True, True))
check('v3_9 T27 uni from UNITS.csv', 'uni' in C.T27_UNITS, True)
check('v3_9 lead excludes quantity no', 'no' in C.MEASURE_WORDS, False)
check('v3_9 uncased cs excluded', 'cs' in C.MEASURE_WORDS, False)

with tempfile.TemporaryDirectory() as d:
    put(os.path.join(d, 'MEAT.csv'), [['MEAT:RED', '', 'Chicken stock', 99]])
    put(os.path.join(d, 'CONDIMENTS.csv'), [['CONDIMENTS', '', 'ketchup', 9]])
    put(os.path.join(d, 'mapped', 'MEAT.csv'), [['MEAT:WHITE:CHICKEN:BROTH', '', 'Chicken stock', 3]])
    mm = C.load_masters(d)
    check('mapped first: mapped row wins', (mm['chicken stock']['classification'], mm['chicken stock']['file']),
          ('MEAT:WHITE:CHICKEN:BROTH', 'MEAT.csv'))
    check('mapped first: unmapped keeps top-level', mm['ketchup']['classification'], 'CONDIMENTS')

C.TESTS |= set(C.PO_ON)
j, s = b('6 cups unsweetened apple cider', quantity='6', unit='cups')
check('T37: unsweetened + cider', (j['food'], j['master_food'], q(j), s),
      ('unsweetened apple cider', 'apple cider', ['unsweetened'], 'approved'))
j, s = b('15 g Fresh Flat Leaf Parsley', quantity='15', unit='g')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('T37: fresh parsley; flat leaf stays out of food', (j['food'], j['master_food'], q(j)),
      ('Fresh Parsley', 'parsley', ['Fresh']))
j2, s2 = b('1 cup blueberries (fresh or frozen)', quantity='1', unit='cup')
check('T37: blueberries fresh -> food fresh blueberries',
      [(f['food'], q(f)) for f in j2.get('foods', [])],
      [('fresh blueberries', ['fresh']), ('frozen blueberries', ['frozen'])])
j, s = b('5 oz. frozen peas and carrots', quantity='5', unit='oz.')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('T37: frozen + peas and carrots', (j['food'], j['master_food'], q(j)),
      ('frozen peas and carrots', 'peas and carrots', ['frozen']))
j, s = b('2 tbsp unsweetened cooked okra', quantity='2', unit='tbsp')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('T37: two list words then master', (j['food'], j['master_food'], q(j)),
      ('unsweetened cooked okra', 'okra', ['unsweetened', 'cooked']))
j, s = b('okra frozen', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('T37: qualifier after master -> still qualifier then master in food',
      (j['food'], j['master_food'], q(j)), ('frozen okra', 'okra', ['frozen']))
j, s = b('low fat milk', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('T37: two-word list entry', (j['food'], j['master_food'], q(j)),
      ('low fat milk', 'milk', ['low fat']))
j, s = b('whole okra', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('T37: whole on QUALIFIERS.csv', (j['food'], j['master_food'], q(j)),
      ('whole okra', 'okra', ['whole']))
j, s = b('frozen peas', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('T37: list word inside matched master -> not a separate qualifier',
      (j['food'], j['master_food'], q(j)), ('frozen peas', 'frozen peas', []))

j, s = b('1/4 cup grated Parmesan cheese', quantity='1/4', unit='cup')
check('strip-tie: grated Parmesan -> parmesan cheese', (j['food'], j['master_food'], q(j), s),
      ('grated Parmesan cheese', 'parmesan cheese', ['grated'], 'approved'))
j, s = b('3 large egg yolks', quantity='3')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('strip-tie: large egg yolks -> egg yolks', (j['food'], j['master_food'], q(j), s),
      ('large egg yolks', 'egg yolks', ['large'], 'approved'))
j, s = b('2 tbsp Amarula whisky', quantity='2', unit='tbsp')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('alcohol-tie: Amarula whisky', (j['food'], j['master_food'], j['classification'], s),
      ('Amarula whisky', 'Amarula whisky', 'ALCOHOL', 'approved'))
j, s = b('2 Digestives Biscuits', quantity='2')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('junk-tie: Digestives Biscuits', (j['food'], j['master_food'], j['classification'], s),
      ('Digestives Biscuits', 'Digestives Biscuits', 'JUNK', 'approved'))
j, s = b('Water ice', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('ignore-tie: Water ice', (j['food'], j['master_food'], j['classification'], s),
      ('Water ice', 'Water ice', 'IGNORE', 'approved'))

C.TESTS.discard('T37')
j, s = b('6 cups unsweetened apple cider', quantity='6', unit='cups')
check('T37 off: food is master only', (j['food'], j['master_food'], q(j)),
      ('apple cider', 'apple cider', []))
C.TESTS |= set(C.PO_ON)

j, s = b('2 cups (8 oz) blueberries', quantity='2', unit='cups')
check('amount bracket', (j['food'], j['master_food'], s), ('blueberries', 'blueberries', 'approved'))
j, s = b('breast milk', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('NON-FOOD reject', s, 'reject')

CTX.dec = {C.product_key("JUSTIN'S® Classic Almond Butter"): 'WHOLE',
           C.product_key('Mix-a-Mato® tomatoes'): 'WHOLE',
           C.product_key('JENNIE-O® Turkey Breast with Gravy Packet'): 'WHOLE'}
CTX.by_product = {C.product_key(r.get('food') or ''): r for r in CTX.M.values()}
CTX.junk_brands = ['jennie-o']   # #610: listed brand, no per-product JUNK master
j, s = b("2 tbsp JUSTIN'S® Classic Almond Butter", quantity='2', unit='tbsp')
check('D15 WHOLE hits JUNK row', (j.get('master_food'), j.get('classification'), s),
      ("JUSTIN’S® Classic Almond Butter", 'JUNK', 'approved'))
j, s = b('320g Mix-a-Mato® tomatoes', quantity='320', unit='g')
check('D15 WHOLE no JUNK row -> unknown', (j.get('master_food') or '', s), ('', 'unknown'))
j, s = b('1 package JENNIE-O® Turkey Breast with Gravy Packet', quantity='1', unit='package')
check('D15 WHOLE JUNK-BRANDS (#610) without product master',
      (j.get('classification'), j.get('master_food') or '', s),
      ('JUNK', 'JENNIE-O Turkey Breast with Gravy Packet', 'approved'))
j, s = b('1 tbsp, chopped', quantity='1', unit='tbsp')
check('qualifier-only phrase ignored', (j.get('food') or '', j.get('no_food_reason'), s),
      ('', 'heading', 'approved'))
j, s = b('1 cup', quantity='1', unit='cup')
check('Decision 6 bare amount unknown (1 cup)', (j.get('phrase'), j.get('no_food_reason'), s),
      ('1 cup', None, 'unknown'))
j, s = b('2 tbsp', quantity='2', unit='tbsp')
check('Decision 6 bare amount unknown (2 tbsp)', (j.get('phrase'), s), ('2 tbsp', 'unknown'))

# After a real unit, food is not stripped again (broken run-08DEC-v3_9 ate cloves / No / paradise).
C.TESTS |= {'T12', 'T22', 'T25'}
j, s = b('1 teaspoon cloves', quantity='1', unit='teaspoon')
check('after unit phrase still has cloves', 'clove' in (j.get('phrase') or j.get('food') or '').lower(), True)
j, s = b('Pinch of clove powder (about 1/8 tsp)', quantity='1', unit='pinch')
check('after unit keep clove powder words', 'clove' in (j.get('phrase') or j.get('food') or '').lower(), True)
j, s = b('12 oz No Yolks Broad Noodles', quantity='12', unit='oz')
left = (j.get('phrase') or j.get('food') or j.get('master_food') or '').lower()
check('after unit keep No in No Yolks', left.startswith('no') or 'no yolks' in left, True)
# Bare number + container still strips the container (T12 job).
toks = C.strip_amount(['4', 'scoops', 'protein', 'powder'], set())
check('bare number then scoop still strips scoop', toks, ['protein', 'powder'])
check('scoop still on lead measure list', 'scoop' in C.MEASURE_WORDS, True)
C.TESTS.difference_update({'T12', 'T22', 'T25'})
C.TESTS |= set(C.PO_ON)

j, s = b('500 g Mytilus edulis', quantity='500', unit='g')
check('binomial skipped: line is unknown, phrase kept, no_food_reason stamped (PO 9 Dec)',
      (j.get('food') or '', j.get('phrase'), j.get('no_food_reason'), s),
      ('', 'Mytilus edulis', 'scientific binomial', 'unknown'))
check('binomial logged', any('Mytilus' in (ph or '') for _, _, ph, _ in CTX.non_latin), True)
j, s = b('400 g0SXE091', quantity='400')
check('SKU skipped: no_food_reason, not a tie (PO 9 Dec)',
      (j.get('food') or '', j.get('phrase'), j.get('no_food_reason'), j.get('match_note'), s),
      ('', 'g0SXE091', 'non-EN crumb / SKU code', None, 'unknown'))
for ph, want in [('Israeli couscous', ''), ('Greek feta', ''), ('Flaky sea salt', ''), ('Hungarian paprika', ''),
                 ('Mytilus edulis', 'scientific binomial'), ('Eruca sativa', 'scientific binomial'),
                 ('Suovas', ''), ('4 uova', 'non-EN crumb / SKU code'),
                 ('suikerbrood', ''), ('200 g suiker', 'non-EN crumb / SKU code'),
                 ('g0SX0030', 'non-EN crumb / SKU code'), ('g0SX0043', 'non-EN crumb / SKU code'),
                 ('g0SXE050', 'non-EN crumb / SKU code'), ('300 g0SX0030', 'non-EN crumb / SKU code')]:
    check('non_latin_reason %r (PO 6 Dec: word-ending test removed)' % ph, C.non_latin_reason(ph), want)
for line in ['parchment paper', '1 sheet aluminum foil', 'kitchen twine']:
    check('equipment.txt gone: %r is not a heading' % line, C.is_heading(line), False)

# Title Case gate: ship default is off (6e). Probe 'current' only for the refuse behaviour check.
_prev = C._TC_VARIANT
C._TC_VARIANT = 'current'
j, s = b('Lakanto Golden Monkfruit Sweetener', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('Title Case refuses short sweetener', (j.get('master_food') or '', s), ('', 'unknown'))
check('Title Case refusal logged',
      any((h or '').lower() == 'sweetener' for _, _, h in CTX.title_case_refused), True)
C._TC_VARIANT = _prev
j, s = b('Chopped Fresh Parsley', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('Title Case allows prep leftovers', (j.get('master_food'), s), ('parsley', 'approved'))

j, s = b('wooden skewers', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('equipment on NON-INGREDIENT:NOT-FOOD', (j.get('master_food'), j.get('classification'), s),
      ('wooden skewers', 'NON-INGREDIENT:NOT-FOOD', 'approved'))

# v3_9d: stick is on UNITS.csv; two_amounts sees it; T11 does not. Butter + stick + sweet cream → UNCLEAR.
_stick_line = '½ Cup butter 1 stick of softened unsalted sweet cream'
j, s = b(_stick_line, quantity='1/2', unit='Cup')
_unc = CTX.t.unclear.get(C.line_key(_stick_line, False)) or ''   # v3_12: keyed by (printed line, optional)
check('v3_9d stick second measure -> unknown + UNCLEAR-LINES',
      (s, j.get('master_food') or '', 'butter' in _unc and 'sweet cream' in _unc),
      ('unknown', '', True))
j, s = b('1 cup sugar 2 tbsp butter', quantity='1', unit='cup')
check('v3_9d cup second measure still UNCLEAR',
      (s, CTX.t.unclear.get(C.line_key('1 cup sugar 2 tbsp butter', False))),   # v3_12: keyed by (printed line, optional)
      ('unknown', 'sugar butter'))
toks_t11 = C.drop_after_food_amount(C.TOK.findall('butter 1 stick of sweet cream'))
# v14 spec 4.2.2: `stick` is capture_strips=yes, so T11 removes `1 stick` after the food (v3_12 kept it).
check('v3_9d T11 after butter; v14: stick is a capture_strips unit',
      toks_t11, C.TOK.findall('butter of sweet cream'))

# PO 9 Dec: prefixes exactly as written (… = any continuation). Food "… mix" stays.
for line in [
    'This is enough glaze for a double batch of doughnuts!;',
    'This makes enough for 5 batches of roasted veggies.',
    'Mix until smooth.',
    'Mix together until smooth',
    'Mix well',
    'Mix everything together in a bowl',
    'For the Glaze (Optional but recommended)',
    'To make the batter',
    'To make the glaze',
    'recipe Cornflake Crunch',
    '1/2 recipe Pâte Sucrée (page 333)',
]:
    j, s = b(line)
    check('LINE_CHROME %r' % line, (j.get('no_food_reason'), s), ('heading', 'approved'))
for line in ['15-bean mix', 'Trail mix', '7-spice mix']:
    j, s = b(line, quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
    check('food mix not LINE_CHROME %r' % line, j.get('no_food_reason'), None)

# PO 9 Dec: trailing `.` stripped; juice from the jar is not food "the jar"
j, s = b('1 teaspoon cinnamon.', quantity='1', unit='teaspoon')
check('trailing period not on food field', (j.get('food') or '').endswith('.'), False)
j, s = b('1/4 cup juice from the jar', quantity='1/4', unit='cup')
check('juice from the jar not food', (j.get('food') or '', j.get('no_food_reason'), s),
      ('', 'heading', 'approved'))

# PO 9 Dec: such as was already §9.1 but only in comma_split — Stage 3 saw and/or inside the
# example list first. Strip before CONN; also (such as …). Forget OR.
j, s = b('hot sauce, such as Tabasco', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('§9.1 such as', (j.get('food'), q(j)), ('hot sauce', []))
_mush = '2 pounds mixed fresh mushrooms such as chanterelle, shiitake, oyster, and white'
CTX.s3[_mush] = (['chanterelle', 'shiitake', 'oyster', 'white'], 'AND', '', False)
j, s = b(_mush, quantity='2', unit='pounds')
check('such as before Stage 3 (not oyster)', (j.get('master_food'), s, j.get('food_relation')),
      ('mushrooms', 'approved', None))
j, s = b('1 1/4 cups chocolate-hazelnut spread (such as Nutella)', quantity='1 1/4', unit='cups')
check('(such as Nutella) dropped', (j.get('master_food'), s), ('chocolate-hazelnut spread', 'approved'))
j, s = b('½ cup mixed seeds, such as pumpkin, sunflower and sesame', quantity='½', unit='cup')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('such as seeds list not sunflower', (j.get('master_food'), s), ('mixed seeds', 'approved'))

# v3_9e: QUALIFIERS.csv (organic); leading qualifier commas join to the food
check('organic in QUAL_37 from CSV', 'organic' in C.QUAL_37, True)
j, s = b('1/2 cup organic, unbleached, all-purpose flour', quantity='1/2', unit='cup')
check('organic comma chain not lone food',
      (j.get('master_food'), j.get('food') == 'organic', s),
      ('all-purpose flour', False, 'approved'))

# v3_10: SITE-RULES.csv (T32 heading; line_rules domains)
check('SITE-RULES heading boarshead only',
      (C.site_heading_match('boarshead.com', 'Header, For the sauce'),
       C.site_heading_match('other.com', 'Header, For the sauce')),
      (True, False))
CTX.dom = 'boarshead.com'
j, s = b('Header, For the sauce')
check('T32 via SITE-RULES', (j.get('no_food_reason'), s), ('heading', 'approved'))
CTX.dom = None
from phase5 import line_rules_v3 as lr
check('line_rules from SITE-RULES',
      (lr.domains().get('recipecialist.com'), lr.domains().get('vivachefs.com'),
       'performancefoodservice.com' in lr.domains()),
      (('label_prefix',), ('count_after',), False))

# T34 (PO 9 Dec on for next ship run): [ ] → ( ); gloss / amount clause only — nothing else.
C.TESTS.add('T34')
j, s = b('2 cups milk [about 500 ml]', quantity='2', unit='cups')
check('T34 square bracket is a clause', (j.get('food'), s), ('milk', 'approved'))
j, s = b('Milk [दूध] - 300 ml', quantity='300', unit='ml')
check('T34 EN+[Devanagari] gloss → milk', (j.get('master_food') or j.get('food') or '').lower(), 'milk')
C.TESTS.discard('T34')


# ---------- v3_12: optional from line_optional(raw, group) (CC-PROMPT-optional-align-v3_12-11DEC2026.md) ----------

def bo(raw, group=None, **ln):
    """build() with the stored printed line and its heading on ln, as capture main passes them."""
    return C.build(raw, dict(ln, raw=raw, group=group), CTX)


def opt_of(raw, group=None, **ln):
    return bo(raw, group, **ln)[0].get('optional')


OPT_TRUE = [
    ('1/4 teaspoon red pepper flakes (optional)', None),
    ('1 teaspoon fresh thyme leaves, plus more for garnish (optional)', 'To serve'),   # heading kept
    ('Optionally: 1/2 tsp vanilla powder or cinnamon', None),
    ('(Optionally: 1–2 tablespoons plain yogurt)', None),
    ('Suggested toppings: Sour cream, shredded lettuce, fresh or jar salsa.', None),
    ('Suggested: lime wedges', None),
    ('Suggested sauces: salsa verde', None),
    ('▢ Garnish: Pickles', None), ('Optionals: walnuts', None), ('Optional add in: chia seeds', None),
    ('For garnish: parsley', None), ('For serving: tortilla chips', None), ('To serve: rice', None),
    ('Serve with: crusty bread', None), ('Garnishes: lime', None), ('Optional: pinch of salt', None),
    ('Toppings: salsa (optional)', None),
    ('1 1/2 cups basmati rice', 'To serve'),
    ('Fresh chillis, sliced', '→ Garnish'),
    ('chopped walnuts', 'Optional Add-In(s)'), ('chopped walnuts', "Optional add-in's"),
]
OPT_FALSE = [
    ('1 teaspoon fresh thyme leaves, plus more for garnish (optional)', None),
    ('1 pound chicken breasts or thighs (optionally boneless and skinless)', None),
    ('3 to 4 cups mixed baby vegetables (see note at bottom for suggestions)', None),
    ('4 tbsp vinegar (see notes for suggestions)', None),
    ('Toppings: Lettuce, Pickles, Cheese', None), ('Topping: 1 Tbsp butter', None),
    ('To Garnish: mint', None), ('For topping: walnuts', None),
    ('3/4 cup brown sugar', 'Topping'),
    ('chai', 'chai tiramisu (mini cups, optional)'),
    ('Spices Salt, pepper, gastrique, and optionally cayenne pepper', None),
    ('salt and ground black pepper, to taste', None),
]
for raw, g in OPT_TRUE:
    check('v3_12 optional %r under %r' % (raw, g), opt_of(raw, g), True)
for raw, g in OPT_FALSE:
    check('v3_12 required %r under %r' % (raw, g), opt_of(raw, g), False)

# the loader flag is not an input
check('v3_12 loader optional flag ignored', opt_of('salt', None, optional=True), False)
# heading, note / chrome, pointer, amount-only, pending lines: optional written true or false
j, s = bo('For the Glaze (Optional but recommended)')
check('v3_12 heading line keeps line_optional', (j.get('no_food_reason'), j.get('optional')), ('heading', True))
for g, want in (('To serve', True), (None, False)):
    j, s = bo('Mix until smooth.', g)
    check('v3_12 chrome line under %r' % g, (j.get('no_food_reason'), j.get('optional')), ('heading', want))
j, s = bo('1/4 cup Candied Orange Peel (recipe follows)', 'Topping', quantity='1/4', unit='cup')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('v3_12 recipe follows under Topping', (j.get('no_food_reason'), j.get('optional'), s), ('pointer', False, 'approved'))
j, s = bo('1/4 cup Candied Orange Peel (recipe follows)', 'To serve', quantity='1/4', unit='cup')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('v3_12 recipe follows under To serve', (j.get('no_food_reason'), j.get('optional')), ('pointer', True))
# PO 15 Dec: page note is chrome when a master hits; bare page N = see page N when no master
j, s = b('12 ounces butter, lightly toasted (4 cups; see page 323)', quantity='12', unit='ounces')
check('PO 15 Dec see page keeps food', (j.get('master_food'), j.get('no_food_reason'), s), ('butter', None, 'approved'))
# page-only paren; no and/or / comma prep (those are Stage 3 / other rules)
j, s = b('1 cup butter (see page 323)', quantity='1', unit='cup')
check('PO 15 Dec see-page-only paren keeps food', (j.get('master_food'), j.get('no_food_reason'), s), ('butter', None, 'approved'))
j, s = b('24 One-Bowl Chocolate Cupcakes (page 152)', quantity='24')
check('PO 15 Dec bare page recipe title is pointer', (j.get('no_food_reason'), j.get('classification'), s),
      ('pointer', 'NON-INGREDIENT', 'approved'))
j, s = b('24 One-Bowl Chocolate Cupcakes (see page 152)', quantity='24')
check('PO 15 Dec see page recipe title is pointer', (j.get('no_food_reason'), s), ('pointer', 'approved'))
j, s = bo('1 cup', None, quantity='1', unit='cup')
check('v3_12 amount-only line', (s, j.get('optional')), ('unknown', False))
j, s = bo('2 eggs and okra zzq', None, quantity='2')  # v14a 4.1: stored amount given (a no-amount line is a heading)
check('v3_12 pending line', (s, j.get('optional')), ('pending', False))
# a leftover rewrite passes other words; optional stays from the stored printed line
j, s = C.build('rosemary', {'raw': 'thyme basil, rosemary, optional', 'group': None}, CTX)
check('v3_12 rewritten text keeps optional of the printed line', j.get('optional'), True)
j, s = C.build('vanilla wafer', {'raw': '1 vanilla wafer, crushed, optional', 'group': None}, CTX)
check('v3_12 rewritten text keeps optional (vanilla wafer)', j.get('optional'), True)
# one-food line: food state whatever optional says; reject rules unchanged
for g in ('To serve', 'Topping'):
    j, s = bo('parsley', g, quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
    check('v3_12 one food keeps its state under %r' % g, (j.get('master_food'), s), ('parsley', 'approved'))
    j, s = bo('breast milk', g, quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
    check('v3_12 reject unchanged under %r' % g, s, 'reject')
# several foods: optional = best food, required = AND (worst)
CTX.s3['parsley and zzqfood'] = (['parsley', 'zzqfood'], 'AND', '', False)
check('v3_12 two foods optional -> best', bo('parsley and zzqfood', 'To serve', quantity='1')[1], 'approved')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('v3_12 two foods required -> AND', bo('parsley and zzqfood', 'Topping', quantity='1')[1], 'unknown')  # v14a 4.1: stored-amount fixture, printed line unchanged
# MIXED keyed by printed line + optional: the required reading does not mark the optional reading
CTX.s3['parsley or okra and zzqfood'] = (['parsley', 'okra', 'zzqfood'], 'MIXED', '', False)
CTX.t.mixed.clear()
bo('parsley or okra and zzqfood', 'Topping', quantity='1'); bo('parsley or okra and zzqfood', 'To serve', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('v3_12 MIXED keys', sorted(CTX.t.mixed), [('parsley or okra and zzqfood', False)])
bo('parsley or okra and zzqfood', 'To serve', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('v3_12 optional reading does not clear required MIXED', ('parsley or okra and zzqfood', False) in CTX.t.mixed, True)
# Header, stays a boarshead.com rule
check('v3_12 site_heading_match other.com', C.site_heading_match('other.com', 'Header, For the sauce'), False)
check('v3_12 Header key per site', (C.line_key('Header, Toppings', False, 'boarshead.com'),
                                    C.line_key('Header, Toppings', False, 'other.com') == C.line_key('Header, Toppings', False, 'boarshead.com')),
      (('Header, Toppings', 'boarshead.com', False), False))
check('v3_12 key shape = T32_HEADER', C.T32_HEADER.pattern, __import__('phase5.optional_line_key_v15', fromlist=['x']).HEADER_SHAPE.pattern)


# ---------- v3_12: the cache path (main) on a temp DB ----------

def run_main(tmp, recipes, s3_rows):
    import json, sqlite3, sys, csv as _csv
    mdir = os.path.join(tmp, 'masters'); os.makedirs(os.path.join(mdir, 'mapped'))
    with open(os.path.join(mdir, 'X.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = _csv.writer(fh); w.writerow(['food', 'classification', 'recipes'])
        w.writerows([['mint', 'HERBS', 9], ['parsley', 'HERBS', 9], ['cheese', 'DAIRY:CHEESE', 9]])
    s3p = os.path.join(tmp, 'step3.csv')
    with open(s3p, 'w', newline='', encoding='utf-8') as fh:
        w = _csv.writer(fh); w.writerow(['printed_line', 'phrase_1', 'phrase_2', 'phrase_3', 'relation', 'structure', 'header', 'override_case'])
        w.writerows(s3_rows)
    db = os.path.join(tmp, 'p5.db')
    con = sqlite3.connect(db)
    con.execute('create table recipes (id text, ingredients text, domain text, language text)')
    con.executemany('insert into recipes values (?, ?, ?, ?)', [(r, json.dumps(l), d, 'en') for r, d, l in recipes])
    con.commit(); con.close()
    helper = os.path.join(tmp, 'helper') + '/'; os.makedirs(helper)
    old_helper, old_argv = C._HELPER, sys.argv
    C._HELPER = helper                                        # NON-LATIN.csv copy goes to the temp folder
    out = os.path.join(tmp, 'out')
    sys.argv = ['CC__capture_v3_12.py', out, '--db', db, '--masters', mdir + '/', '--step3', s3p]
    try: C.main()
    finally: C._HELPER, sys.argv = old_helper, old_argv
    recs = [json.loads(l) for l in open(os.path.join(out, 'lines.jsonl'), encoding='utf-8')]
    rd = lambda n: list(_csv.DictReader(open(os.path.join(out, n), encoding='utf-8')))
    return recs, rd('MIXED.csv'), rd('UNCLEAR-LINES.csv'), rd('recipes.tsv')


_tc, _tt, _cm = set(C.TESTS), set(C.P0_ON), dict(C.T25_M)
with tempfile.TemporaryDirectory() as tmp:
    # v14a 4.1: food lines carry a stored-amount fixture (printed line unchanged); a no-amount line is a heading
    RECIPES = [
        ('r1', 'a.com', [{'quantity': '1', 'raw': 'mint', 'group': 'To serve'}, {'quantity': '1', 'raw': 'mint and zzqfood', 'group': 'To serve'},
                         {'quantity': '1', 'raw': 'mint or parsley and zzqfood', 'group': 'To serve'}]),
        ('r2', 'b.com', [{'quantity': '1', 'raw': 'mint', 'group': 'Topping'}, {'quantity': '1', 'raw': 'mint and zzqfood', 'group': 'Topping'},
                         {'quantity': '1', 'raw': 'mint or parsley and zzqfood', 'group': 'Topping'}]),
        ('r3', 'b.com', [{'quantity': '1', 'raw': 'mint', 'group': 'Topping', 'optional': True}]),
        ('r4', 'boarshead.com', [{'raw': 'Header, Toppings', 'group': None}]),
        ('r5', 'other.com', [{'raw': 'Header, Toppings', 'group': None}, {'raw': 'Header,  Toppings', 'group': None}]),
    ]
    S3 = [['mint and zzqfood', 'mint', 'zzqfood', '', 'AND', '', '', ''],
          ['mint or parsley and zzqfood', 'mint', 'parsley', 'zzqfood', 'MIXED', '', '', '']]
    recs, mixed_rows, unc_rows, rtsv = run_main(tmp, RECIPES, S3)
    by = {(r['raw'], r['optional'], r.get('domain')): r for r in recs}
    check('v3_12 cache: one record per key', len(recs), len(by))
    check('v3_12 cache: mint two records', sorted(k[1] for k in by if k[0] == 'mint'), [False, True])
    check('v3_12 cache: mint states (one food keeps its state)',
          (by[('mint', True, None)]['state'], by[('mint', False, None)]['state']), ('approved', 'approved'))
    check('v3_12 cache: mint occurrences (loader flag not an input)',
          (by[('mint', True, None)]['occurrences'], by[('mint', False, None)]['occurrences']), (1, 2))
    check('v3_12 cache: two foods, two states',
          (by[('mint and zzqfood', True, None)]['state'], by[('mint and zzqfood', False, None)]['state']),
          ('approved', 'unknown'))
    check('v3_12 cache: optional key on every record', all(isinstance(r.get('optional'), bool) for r in recs), True)
    check('v3_12 cache: Header records per site',
          sorted((k[2], r.get('no_food_reason')) for k, r in by.items() if k[0] == 'Header, Toppings'),
          [('boarshead.com', 'heading'), ('other.com', 'heading')])   # v14a 4.1: no stored amount = heading (v14: None)
    check('v3_12 cache: domain only on Header records',
          sorted(r['raw'] for r in recs if 'domain' in r), ['Header, Toppings', 'Header, Toppings'])
    check('v3_12 cache: Header other.com occurrences (ws key)',
          by[('Header, Toppings', False, 'other.com')]['occurrences'], 2)
    check('v3_12 MIXED.csv header', list(mixed_rows[0].keys()) if mixed_rows else None,
          ['printed_line', 'optional', 'domain', 'structure', 'reason', 'recipe lines'])
    check('v3_12 MIXED.csv rows (required reading only)',
          [(r['printed_line'], r['optional'], r['domain'], r['recipe lines']) for r in mixed_rows],
          [('mint or parsley and zzqfood', 'false', '', '1')])
    check('v3_12 recipes.tsv counts per key', {r['id']: (r['lines_total'], r['lines_approved']) for r in rtsv},
          {'r1': ('3', '3'), 'r2': ('3', '1'), 'r3': ('1', '1'), 'r4': ('1', '1'), 'r5': ('2', rtsv[-1]['lines_approved'])})
C.TESTS.clear(); C.TESTS.update(_tc); C.P0_ON.clear(); C.P0_ON.update(_tt); C.T25_M.clear(); C.T25_M.update(_cm)

# ---------- v14 (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md section 6.1), live masters ----------
_saved_tests = set(C.TESTS)
C.TESTS.clear()
C.TESTS.update(set('T3 T10 T11 T12 T13 T14 T14b T15 T16 T17 T18 T19 T19b T20 T21 T22 T23 T24 T25 T26 T34'.split())
               | set(C.PO_ON))                                    # run_step6 CAPTURE_TESTS + PO_ON
LIVE = C.make_ctx()


def lv(raw, **ln):
    return C.build(raw, ln, LIVE)


def labs(j):
    return (j.get('classification'), j.get('classification_2'), j.get('classification_3'))


j, s = lv('1 can of chili beans', quantity='1', unit='can')
check('v14 4.1.2 chili beans: every label, parent SPICES:SPICY dropped', (j['master_food'], labs(j), s),
      ('chili beans', ('BEANS&PULSES:BEANS', 'SPICES:SPICY:CHILI-PEPPER', ''), 'approved'))
j, s = lv('1 cup rice cereal we used Rice Krispies', quantity='1', unit='cup')
check('v14 4.1.3 rice cereal: JUNK only', (j['master_food'], labs(j)), ('rice cereal', ('JUNK', '', '')))
j, s = lv('Frosting')
# `Frosting` alone is caught by is_heading (phase5/line_heading_v3.HEADING) before the masters, as in v3_12.
check('v14 4.1.4 Frosting alone is a heading', (j.get('no_food_reason'), j['food'], s), ('heading', '', 'approved'))
j, s = lv('1 cup frosting', quantity='1', unit='cup')
check('v14 4.1.4 1 cup frosting is food JUNK', (j['food'], j['classification'], s), ('frosting', 'JUNK', 'approved'))
j, s = lv('2 tablespoons balsamic glaze', quantity='2', unit='tablespoons')
check('v14 4.1.4 balsamic glaze stays the food', (j['food'], j['master_food'].lower(), j['classification'], s),
      ('balsamic glaze', 'balsamic glaze', 'VINEGAR', 'approved'))
j, s = lv('1/4 cup glazed pecans', quantity='1/4', unit='cup')
check('v14 4.1.4 glazed pecans stays the food', (j['food'], s), ('glazed pecans', 'approved'))
j, s = lv('Dough for single-crust pie')
check('v14 4.1.4 Dough for single-crust pie is a heading (PO 12 Dec); v14a 4.1: by the line, no SUB-HEADER label',
      (j.get('no_food_reason'), j['classification']), ('heading', ''))
j, s = lv('OR homemade cookie dough')
check('v14a 4.1 OR homemade cookie dough: no amount = heading (PO 13 Dec 09:13; v14 4.1.4: unknown)',
      (j.get('no_food_reason'), j['master_food'], s), ('heading', '', 'approved'))
_fs = LIVE.s3.get('Frosting and sprinkles, optional')
if _fs is not None:
    j, s = lv('Frosting and sprinkles, optional')
    check('v14 4.1.4 Frosting and sprinkles, optional is a heading (PO 12 Dec); v14a 4.1: no SUB-HEADER label',
          (j.get('no_food_reason'), j['classification']), ('heading', ''))
else:
    print('NOTE v14: Frosting and sprinkles, optional is not in AND-OR-PHRASES.csv; case read with a test entry')
    LIVE.s3['Frosting and sprinkles, optional'] = (['Frosting', 'sprinkles'], 'AND', '', False)
    j, s = lv('Frosting and sprinkles, optional')
    LIVE.s3.pop('Frosting and sprinkles, optional')
    check('v14 4.1.4 Frosting and sprinkles, optional is a heading (PO 12 Dec); v14a 4.1: no SUB-HEADER label',
          (j.get('no_food_reason'), j['classification']), ('heading', ''))
j, s = lv('Small bunch, chopped coriander', quantity='1')  # v14a 4.1: stored-amount fixture, printed line unchanged
check('v14 4.1.6 T30 coriander herb: HERBS row labels only', (labs(j), s), (('HERBS:CILANTRO', '', ''), 'approved'))
j, s = lv('1 teaspoon coriander', quantity='1', unit='teaspoon')
check('v14 4.1.6 T30 coriander spice: SPICES row labels only', labs(j)[0], 'SPICES:MILD')
check('v14 4.1.6 T30 coriander spice: no HERBS label', 'HERBS:CILANTRO' in labs(j), False)
check('v14 4.1.7 line JSON carries classification_3', 'classification_3' in lv('1 cup frosting', quantity='1', unit='cup')[0], True)
# T36 with a one-row fixture (as test_CC__capture_v3_5.py:507-517)
_m36 = dict(M); _m36['sauce'] = {'food': 'Sauce', 'classification': 'NON-INGREDIENT:SUB-HEADER', 'classification_2': '',
                                 'classification_3': '', 'file': 'NON-INGREDIENT.csv'}
_c36 = C.Ctx(_m36, {})
j, s = C.build('1 Teaspoon Chili-Garlic Sauce', {'quantity': '1', 'unit': 'Teaspoon'}, _c36)
check('v14 T36 unchanged: amount line keeps printed food, no master', (j['food'], j['master_food'], s),
      ('Chili-Garlic Sauce', '', 'unknown'))
j, s = C.build('Chili-Garlic Sauce', {}, _c36)
# v3_5 expected the SUB-HEADER row here; v14 4.1.4 (PO 12 Dec, `OR homemade cookie dough`): a SUB-HEADER word inside a
# longer food on a no-amount line is not the master.
check('v14a 4.1 no-amount line Chili-Garlic Sauce is a heading (v14 4.1.4: no master, unknown)',
      (j['master_food'], j.get('no_food_reason'), s), ('', 'heading', 'approved'))
# v14 4.7 O23: salt qualifier printed back into food when not part of the master
def fq(raw, **ln):
    j, s = lv(raw, **ln)
    return [(i['food'], i['master_food'], [x['word'] for x in i['qualifiers']]) for i in (j.get('foods') or [j])]
check('v14 4.7 low-sodium chicken broth', fq('1/2 cup low-sodium chicken broth', quantity='1/2', unit='cup'),
      [('low-sodium chicken broth', 'chicken broth', ['low-sodium'])])
check('v14 4.7 salt free cream style corn', fq('1 can salt free cream style corn', quantity='1', unit='can')[0][0],
      'salt free cream style corn')
check('v14 4.7 salt free seasoning is the master, unchanged',
      fq('1/2 tsp. salt free seasoning (such as Mrs. Dash)', quantity='1/2', unit='tsp.')[0][:2],
      ('salt free seasoning', 'salt free seasoning'))
check('v14 4.7 low-sodium soy sauce stays the master version',
      fq('2 tbsp low-sodium soy sauce', quantity='2', unit='tbsp')[0][:2], ('low-sodium soy sauce', 'low-sodium soy sauce'))
check('v14 4.7 butter (unsalted): unsalted printed back',
      fq('1 stick of butter (unsalted)', quantity='1', unit='stick'), [('unsalted butter', 'butter', ['unsalted'])])
check('v14 4.7 Butter, unsalted: comma rule', fq('Butter, unsalted - 1 tbsp', quantity='1', unit='tbsp')[0][:2],
      ('Butter, unsalted', 'butter'))
_o = fq('2 cups (or more) homemade chicken stock or low-sodium chicken broth', quantity='2', unit='cups')
check('v14 4.7 OR line: the broth item carries low-sodium', 'low-sodium chicken broth' in [f for f, _, _ in _o], True)
# v14 6.1 amounts: capture v3_14 reads these lines as capture v3_12 does (spec 4.3: both readings kept)
_s12 = importlib.util.spec_from_file_location('c312ref', H + 'CC__capture_body_v3_12.py')
C12 = importlib.util.module_from_spec(_s12); _s12.loader.exec_module(C12)
C12.TESTS.clear(); C12.TESTS.update(C.TESTS)
LIVE12 = C12.make_ctx(C12.MASTERS, C.STEP3)                    # v3_12 path name renamed by the PO 11 Dec
for raw, ln, want in [('2 kaffir lime leaves', dict(quantity='2'), 'kaffir lime leaves'),
                      ('2 garlic cloves', dict(quantity='2', unit='cloves'), 'garlic'),
                      ('1 cinnamon stick', dict(quantity='1'), None)]:
    a14, a12 = lv(raw, **ln)[0], C12.build(raw, dict(ln), LIVE12)[0]
    check('v14 6.1 amounts: %s food as v3_12' % raw, (a14['food'], a14.get('unit'), a14.get('unit_standard')),
          (a12['food'], a12.get('unit'), a12.get('unit_standard')))
    if want: check('v14 6.1 amounts: %s food' % raw, a14['food'], want)
# v14 4.2 units from UNITS.csv
import sys as _sys
check('v14 4.2.2 is_unit: balls is a capture_strips row', 'balls' in C.STD_UNIT, True)
check('v14 4.2.2 is_unit: tbsp is a capture_strips row', 'tbsp' in C.STD_UNIT, True)
check('v14 4.2.2 is_unit: tblsps has capture_strips blank in UNITS.csv', 'tblsps' in C.STD_UNIT, False)
check('v14 4.2.2 is_unit: a food word is not a unit', 'butter' in C.STD_UNIT, False)
check('v14 4.2.1 standard from UNITS.csv', (C.std_unit('Tablespoons'), C.std_unit('tblsps'), C.unit_standard('zzz')),
      ('tbsp', 'tbsp', None))
check('v14 4.2.1 std_unit has no fallback', C.std_unit('zzz'), None)
for _raw in ('salt for serving', 'butter to grease the pan', 'oil if using'):
    _a, _b = C.FOR_TAIL_T26.search(_raw), C.FOR_TAIL_T26_V3_12.search(_raw)
    check('v14 4.4.2 FOR_TAIL cut equals v3_12: %s' % _raw,
          None if _a is None else _a.start(), None if _b is None else _b.start())
check('v14 4.2 capture body does not import phase5.units',
      'phase5.units' in open(H + 'CC__capture_body_v3_15.py', encoding='utf-8').read().split('"""', 2)[2]
      .replace('phase5/units.py', ''), False)
# ---------- v14a (CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md section 7), live masters, same lv helper ----------
def a14(raw, **ln):
    j, s = lv(raw, **ln)
    return j.get('no_food_reason'), j.get('food'), j.get('master_food'), j.get('unit'), s


for raw in ('Seasonings', 'Condiments', 'Olive Oil'):
    check('v14a 4.1 %s: no quantity, no unit = heading' % raw, a14(raw)[0], 'heading')
# v14c 4.1 (amount after the food): `6 servings` is is_number + a second_measure_unit word (`servings` is a UNITS.csv
# capture_strips row), so capture v3_14c does not head this line; leftover Y1 heads it (test_leftover_pass_v15.py).
check('v14c 4.1 Makes about 6 servings.: capture leaves it unknown (amount after the food; leftover Y1 heads it)',
      a14('Makes about 6 servings.')[::4], (None, 'unknown'))
_tp = ('1 teaspoon toppings of your choice (pomegranate seeds, cocoa nibs, mini chocolate chips, coconut flakes, '
       'chopped nuts or seeds, etc.)')
check('v14a 4.1 (review 10:03) toppings line: printed quantity, stored none, not a heading', a14(_tp)[0] != 'heading', True)
_cc = 'One sleeve Club crackers packaged in individual 1/4 size pieces'
check('v14a 4.1 (review 10:09) Club crackers: first word One is NUMBER-WORDS.csv, stored none, not a heading',
      a14(_cc)[0] != 'heading', True)
check('v14a 4.1 1 cup frosting: food line', a14('1 cup frosting', quantity='1', unit='cup')[:2], (None, 'frosting'))
check('v14a 4.1 4 Banana Shallots: quantity only, food line', a14('4 Banana Shallots', quantity='4')[:2],
      (None, 'Banana Shallots'))
check('v14a 4.1 Decision 6 bare amount stays unknown', a14('1 cup', quantity='1', unit='cup')[::4], (None, 'unknown'))
check('v14a 4.2 2 thyme sprigs: master thyme sprigs', a14('2 thyme sprigs', quantity='2', unit='sprigs')[1:3],
      ('thyme sprigs', 'thyme sprigs'))
check('v14a 4.2 10 basil leaves: master basil leaves', a14('10 basil leaves', quantity='10', unit='leaves')[1:3],
      ('basil leaves', 'basil leaves'))
check('v14a 4.2 2 bay leaves: master bay leaves', a14('2 bay leaves', quantity='2')[1:3], ('bay leaves', 'bay leaves'))
check('v14a 4.2 2 garlic cloves: food garlic, unit cloves (named exception)',
      a14('2 garlic cloves', quantity='2', unit='cloves')[1:4:2], ('garlic', 'cloves'))
check('v14a 4.2 2 garlic cloves, no stored unit: food garlic (named exception)',
      a14('2 garlic cloves', quantity='2')[1], 'garlic')
check('v14a 4.2 2 cloves: food cloves (SPICES.csv)', a14('2 cloves', quantity='2')[1:3], ('cloves', 'cloves'))
check('v14a 4.2 1 teaspoon basil leaves: unit teaspoon', a14('1 teaspoon basil leaves', quantity='1', unit='teaspoon')[1:4],
      ('basil leaves', 'basil leaves', 'teaspoon'))
check('v14a 4.2 2 handfuls basil leaves: unit handfuls', a14('2 handfuls basil leaves', quantity='2', unit='handfuls')[1:4],
      ('basil leaves', 'basil leaves', 'handfuls'))
check('v14a 4.2 leftover 2 handfuls basil leaves, fresh, torn: unit handfuls',
      a14('2 handfuls basil leaves, fresh, torn', quantity='2', unit='handfuls')[1:4],
      ('basil leaves', 'basil leaves', 'handfuls'))
_j, _s = lv('1 each Egg', quantity='1', unit='each')
check('v14a 4.3 1 each Egg: food has no each', 'each' in (_j.get('food') or '').lower().split(), False)
check('v14a 4.3 1 each Egg: unit_standard empty when unit kept',
      (_j.get('unit'), _j.get('unit_standard') or None), ('each', None))
check('v14a 4.3 each has no UNITS.csv standard', C.std_unit('each'), None)
_t = C.TOK.findall('Egg - 1 each')
check('v14a 4.3 drop_loader_amount drops a stored unit with no standard (F1 revert)',
      C.drop_loader_amount(_t, {'quantity': '1', 'unit': 'each', 'raw': 'Egg - 1 each'}), ['Egg'])
check('v14a 4.3 drop_loader_amount: standard units unchanged',
      C.drop_loader_amount(C.TOK.findall('Garlic - 1 clove'), {'quantity': '1', 'unit': 'clove', 'raw': 'Garlic - 1 clove'}),
      ['Garlic'])
check('v14a 4.3 std_unit still has no fallback', C.std_unit('bar spoon'), None)
# v14a 4.1: the fixture food lines above, read with no stored amount, are headings
for _raw in ('okra frozen', 'low fat milk', 'whole okra', 'frozen peas', 'Water ice', 'breast milk', 'wooden skewers',
             'Chopped Fresh Parsley', 'hot sauce, such as Tabasco', 'Trail mix', 'Small bunch, chopped coriander', 'parsley'):
    check('v14a 4.1 %r with no stored amount is a heading' % _raw, C.build(_raw, {}, LIVE)[0].get('no_food_reason'), 'heading')
# ---------- v14c (CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md section 6), live masters, same lv helper ----------
for raw in ('Salt and pepper to taste', 'Salt to taste', 'Salt', 'Kosher salt', 'Freshly ground black pepper'):
    check('v14c 4.1 %s: salt / pepper line, not a heading' % raw, a14(raw)[0] != 'heading', True)
for raw in ('Cherry tomatoes 1 cup, halved', 'Chili powder 1/4 c. 1 tbsp.', 'Coconut milk 125 g (½ cup)'):
    check('v14c 4.1 %s: amount after the food, not a heading' % raw, a14(raw)[0] != 'heading', True)
for raw in ('Seasonings', 'Olive Oil'):
    check('v14c 4.1 %s: still a heading' % raw, a14(raw)[0], 'heading')
check('v14c 4.1 toppings line: not a heading', a14(_tp)[0] != 'heading', True)
check('v14c 4.1 Club crackers line: not a heading', a14(_cc)[0] != 'heading', True)
check('v14c 2 thyme sprigs: master thyme sprigs', a14('2 thyme sprigs', quantity='2', unit='sprigs')[2], 'thyme sprigs')
check('v14c 2 garlic cloves: food garlic, unit cloves', a14('2 garlic cloves', quantity='2', unit='cloves')[1:4:2],
      ('garlic', 'cloves'))
check('v14c 4.1 salt and pepper keys come from SPICES.csv rows only',
      all(LIVE.M[k]['file'] == 'SPICES.csv' for k in C.salt_pepper_keys(LIVE.M)), True)
check('v14c 4.1 olive oil is not a salt / pepper food', C.salt_pepper_line('Olive Oil', LIVE.M), False)
check('v14c 4.1 salt, pepper, and olive oil: not every part salt / pepper', C.salt_pepper_line('salt, pepper, and olive oil', LIVE.M), False)
check('v14c 4.1 amount_after_food needs a number after the first word', (C.amount_after_food('1 cup flour'),
      C.amount_after_food('Flour 2 cups'), C.amount_after_food('Chili powder')), (False, True, False))
# ---------- v14c spec section 9 (PO 13 Dec 12:42 / 12:44 / 12:47): heading misses, live masters ----------
_sl = 'Coarse salt (kosher or sea) and freshly ground black pepper'
check('v14c 9.1 %s: (...) dropped before the and/or split, salt / pepper line' % _sl, C.salt_pepper_line(_sl, LIVE.M), True)
_j, _s = lv(_sl)
check('v14c 9.1 %s: not a heading, foods coarse salt and black pepper' % _sl,
      (_j.get('no_food_reason'), [f.get('master_food') for f in _j.get('foods') or []]), (None, ['coarse salt', 'black pepper']))
for raw, want in (('bay leaves 2', 'bay leaves'), ('onion 1', 'onion'), ('Onion 1', 'onion'), ('carrot 1', 'carrot'),
                  ('Carrot 1', 'carrot'), ('zucchini 1', 'zucchini'), ('Zucchini 1', 'zucchini'),
                  ('green chilli 4', 'green chilli'), ('Eggs x 1', 'eggs'), ('Egg Whole 1 medium', 'egg'),
                  ('egg 1', 'egg'), ('bell pepper 1', 'bell pepper'), ('Lemon 1', 'lemon'), ('scallion 1', 'scallion'),
                  ('tomato 1', 'tomato'), ('Avocado 1', 'avocado'), ('apple 1', 'apple')):
    check('v14c 9.2 %s: count after the food, stored quantity none, not a heading' % raw, a14(raw)[0:3:2], (None, want))
for raw, ln in (('2 bay leaves', {'quantity': '2'}), ('1 onion', {'quantity': '1'}), ('1 carrot', {'quantity': '1'}),
                ('1 zucchini', {'quantity': '1'}), ('1 green chilli', {'quantity': '1'})):
    check('v14c 9.2 %s: food, unit null (unchanged)' % raw, a14(raw, **ln)[0:4:3], (None, None))
check('v14c 9.2 count_after_food: food-master rows only (Step 1, Serves 4 on NON-INGREDIENT, number first)',
      (C.count_after_food('Step 1', LIVE.M), C.count_after_food('Serves 4', LIVE.M), C.count_after_food('1 onion', LIVE.M),
       C.count_after_food('onion', LIVE.M)), (False, False, False, False))
check('v14c 9.2 food_master_keys: no JUNK / NON-INGREDIENT / NON-FOOD / IGNORE row',
      any(LIVE.M[k].get('file') in ('JUNK.csv', 'NON-INGREDIENT.csv', 'NON-FOOD.csv', 'IGNORE.csv') for k in C.food_master_keys(LIVE.M)), False)
for raw in ('Step 1', 'Serves 4'):
    check('v14c 9.2 %s: still a heading' % raw, a14(raw)[0], 'heading')
for q_ in ('1/4', '1/2', '1'):
    raw = '%s teaspoon cloves' % q_
    check('v14c 9.4 %s: stored amount, food cloves (spice row), not a heading' % raw,
          a14(raw, quantity=q_, unit='teaspoon')[:4], (None, 'cloves', 'cloves', 'teaspoon'))
check('v14c 9.4 1/4 teaspoon cinnamon unchanged', a14('1/4 teaspoon cinnamon', quantity='1/4', unit='teaspoon')[1], 'cinnamon')
check('v14c 9.4 1/4 teaspoon salt unchanged', a14('1/4 teaspoon salt', quantity='1/4', unit='teaspoon')[1], 'salt')
check('v14c 9.4 2 cloves unchanged', a14('2 cloves', quantity='2')[1], 'cloves')
check('v14c 9.4 1/4 teaspoon whole cloves unchanged', a14('1/4 teaspoon whole cloves', quantity='1/4', unit='teaspoon')[1], 'whole cloves')
check('v14c 9.4 1/4 teaspoon cloves* : food cloves', a14('1/4 teaspoon cloves*', quantity='1/4', unit='teaspoon')[1], 'cloves')
_j, _s = lv('1/4 teaspoon cloves or allspice', quantity='1/4', unit='teaspoon')
check('v14c 9.4 1/4 teaspoon cloves or allspice: foods cloves, allspice',
      [f.get('master_food') for f in _j.get('foods') or []], ['cloves', 'allspice'])
check('v14c 9.4 2 garlic cloves unchanged (named exception)', a14('2 garlic cloves', quantity='2', unit='cloves')[1:4:2],
      ('garlic', 'cloves'))
for raw in ('Seasonings', 'Olive Oil'):
    check('v14c 9 %s: still a heading' % raw, a14(raw)[0], 'heading')
# ---------- v14c spec section 11 (PO 13 Dec 13:10-13:28): spice cloves order, count-after-food JSON ----------
def j11(raw, **ln):
    j, s_ = lv(raw, **ln)
    return {k: j.get(k) for k in ('no_food_reason', 'quantity', 'unit', 'phrase', 'food', 'master_food')}


for raw, q_, u_ in (('1/4 teaspoon cloves', '1/4', 'teaspoon'), ('1/2 teaspoon cloves', '1/2', 'teaspoon'),
                    ('1 teaspoon cloves', '1', 'teaspoon'), ('1 tsp cloves', '1', 'tsp'), ('1 tbsp cloves', '1', 'tbsp')):
    _r = j11(raw, quantity=q_, unit=u_)
    check('v14c 11 %s: not a heading, food cloves, stored unit kept' % raw,
          (_r['no_food_reason'], _r['food'], _r['master_food'], _r['unit']), (None, 'cloves', 'cloves', u_))
_r = j11('1/4 teaspoon clove', quantity='1/4', unit='teaspoon')
check('v14c 11 1/4 teaspoon clove: food clove, unit teaspoon', (_r['no_food_reason'], _r['food'], _r['unit']), (None, 'clove', 'teaspoon'))
check('v14c 11 spice_clove_after_amount: stored unit cloves is not the spice path',
      (C.spice_clove_after_amount(['cloves'], {'quantity': '1/4', 'unit': 'teaspoon'}, LIVE.M),
       C.spice_clove_after_amount(['cloves'], {'quantity': '3', 'unit': 'cloves'}, LIVE.M),
       C.spice_clove_after_amount(['cloves'], {}, LIVE.M),
       C.spice_clove_after_amount(['cinnamon'], {'quantity': '1', 'unit': 'tsp'}, LIVE.M)), (True, False, False, False))
for raw, q_, food, master in (('chicken 1', '1', 'chicken', 'chicken'), ('Chicken 1', '1', 'Chicken', 'chicken'),
                              ('Salt 1', '1', 'Salt', 'salt'), ('salt 1', '1', 'salt', 'salt')):
    _r = j11(raw)
    check('v14c 11 %s: not a heading, quantity 1, food %s' % (raw, food),
          (_r['no_food_reason'], _r['quantity'], _r['food'], _r['master_food']), (None, q_, food, master))
check('v14c 11 2 garlic cloves: food garlic, unit cloves', a14('2 garlic cloves', quantity='2', unit='cloves')[1:4:2], ('garlic', 'cloves'))
check('v14c 11 2 cloves: food cloves', a14('2 cloves', quantity='2')[1], 'cloves')
check('v14c 11 1/4 teaspoon cinnamon: food cinnamon', a14('1/4 teaspoon cinnamon', quantity='1/4', unit='teaspoon')[1], 'cinnamon')
for raw, want in (('onion 1', {'quantity': '1', 'unit': None, 'phrase': 'onion', 'food': 'onion', 'master_food': 'onion'}),
                  ('onion 2', {'quantity': '2', 'unit': None, 'phrase': 'onion', 'food': 'onion', 'master_food': 'onion'}),
                  ('Onion 1-2', {'quantity': '1-2', 'unit': None, 'food': 'Onion', 'master_food': 'onion'}),
                  ('Eggs x 2', {'quantity': '2', 'unit': None, 'food': 'Eggs', 'master_food': 'eggs'})):
    _r = j11(raw)
    check('v14c 11 %s: JSON %s' % (raw, want), {k: _r[k] for k in want}, want)
_r = j11('1 onion', quantity='1')
check('v14c 11 1 onion: quantity 1, phrase onion, unchanged', (_r['quantity'], _r['phrase'], _r['food']), ('1', 'onion', 'onion'))
_r = j11('Egg Whole 1 medium')
check('v14c 11 Egg Whole 1 medium: not a heading, master egg', (_r['no_food_reason'], _r['master_food']), (None, 'egg'))
_r = j11('Garlic 2 cloves')
check('v14c 11 Garlic 2 cloves: unit after the count, no count quantity written (T11 path unchanged)',
      (_r['quantity'], _r['food']), (None, 'Garlic'))
for raw in ('Seasonings', 'Olive Oil'):
    check('v14c 11 %s: still a heading' % raw, a14(raw)[0], 'heading')
# ---------- v14c spec section 12 (PO 13 Dec 14:42-15:13): last heading-gate unit reading, live masters ----------
_r = j11('About 24 sage leaves')
check('v14c 12.1 About 24 sage leaves: not a heading, master sage leaves', (_r['no_food_reason'], _r['master_food']), (None, 'sage leaves'))
check('v14c 12.1 about 10 fresh strawberries, or berries of your choice: not a heading',
      lv('about 10 fresh strawberries, or berries of your choice')[0].get('no_food_reason'), None)
check('v14c 12.1 Makes about 6 servings.: capture unknown (leftover Y1 heading stays)', a14('Makes about 6 servings.')[::4], (None, 'unknown'))
check('v14c 12.1 approx_quantity_start: word then quantity only',
      (C.approx_quantity_start('About 24 sage leaves'), C.approx_quantity_start('around 1kg potato'),
       C.approx_quantity_start('About the recipe'), C.approx_quantity_start('Makes about 6 servings.')), (True, True, False, False))
for raw, master in (('Baking powder 1 tea spoon', 'baking powder'), ('Dijon mustard 1 table spoon', 'dijon mustard'),
                    ('Classic Arana Silky Sponge Mix 15kg 1.000kg', 'silky sponge mix')):
    _r = j11(raw)
    check('v14c 12.2/12.3 %s: not a heading, master %s' % (raw, master), (_r['no_food_reason'], _r['master_food']), (None, master))
check('v14c 12.2 amount_after_food: T10 join, UNITS.csv phrase, glued STD_UNIT; gr not STD_UNIT',
      (C.amount_after_food('Baking powder 1 tea spoon'), C.amount_after_food('Dijon mustard 1 table spoon'),
       C.amount_after_food('Mix 15kg'), C.amount_after_food('Mix 15gr'), C.amount_after_food('Seasonings')), (True, True, True, False, False))
_r = j11('1 tea spoon ginger powder', quantity='1', unit='tea spoon')
check('v14c 12 1 tea spoon ginger powder: still food ginger powder', (_r['no_food_reason'], _r['master_food']), (None, 'ginger powder'))
_r = j11('1kg potato', quantity='1', unit='kg')
check('v14c 12 1kg potato: still food potato, unit kg', (_r['no_food_reason'], _r['master_food'], _r['unit']), (None, 'potato', 'kg'))
_r = j11('1/4 teaspoon ground cloves', quantity='1/4', unit='teaspoon')
check('v14c 12 1/4 teaspoon ground cloves: still food ground cloves', (_r['no_food_reason'], _r['master_food']), (None, 'ground cloves'))
check('v14c 12 0.25 tsp cloves ground: still a heading', a14('0.25 tsp cloves ground', quantity='0.25', unit='tsp')[0], 'heading')
check('v14c 12 1 cup vegetable oil (for frying): still a food',
      a14('1 cup vegetable oil (for frying)', quantity='1', unit='cup')[0:3:2], (None, 'vegetable oil'))
_j, _s = lv('Salt to taste')
check('v14c 12 Salt to taste: still food, optional false', (_j.get('no_food_reason'), _j.get('master_food'), _j.get('optional')), (None, 'salt', False))
for raw in ('Seasonings', 'Olive Oil'):
    check('v14c 12 %s: still a heading' % raw, a14(raw)[0], 'heading')
# ---------- v15 spec section 10 (PO 14 Dec 07:07 / 07:36): PART_OF words, live masters ----------
import re as _re
_V14C_PART_OF = _re.compile(r'\b(zest|juice|rind|peel)\s+(?:of|from)\s+(.+)$', _re.I)   # v14c pattern, compare only
check('v15 10 part words read = QUALIFIERS.csv kind=part en = the ruled four', sorted(C.PART_WORDS),
      ['juice', 'peel', 'rind', 'zest'])
check('v15 10 links = of, from (not SMALL-WORDS.csv)', C.PART_OF_LINKS, ('of', 'from'))
_src15 = open(H + 'CC__capture_body_v3_15.py', encoding='utf-8').read()
check('v15 10 part words no longer written in the PART_OF pattern', 'zest|juice|rind|peel' in _src15, False)
check('v15 10 no SMALL-WORDS.csv read for PART_OF', 'SMALL-WORDS' in _src15.split('PART_OF_LINKS =', 1)[1][:400], False)
for raw in ('Juice of 1 lime', 'Juice from 1 lemon', 'juice from the jar', 'zest of 1 lemon', '- Zest of 1 lemon',
            'peel from 2 oranges', 'rind of 1 orange', 'Juice only of 1 lime', 'juiced from 1 lime', 'zested of 1 lemon',
            'Grated zested of 1 lemon', 'zest in strips', 'juice with ice', 'JUICE OF 2 LEMONS', 'lemonjuice of 1 lemon'):
    _a, _b = _V14C_PART_OF.search(raw), C.PART_OF.search(raw)
    check('v15 10 PART_OF result equals v14c: %s' % raw, _b and _b.groups(), _a and _a.groups())
for raw, ln, want in (('Juice of 1 lime', dict(quantity='1'), (None, 'lime', 'lime juice')),
                      ('Juice from 1 lemon', dict(quantity='1'), (None, 'lemon', 'lemon juice'))):
    check('v15 10 %s: food / master' % raw, a14(raw, **ln)[0:3], want)
# ---------- v15 spec section 12 (PO 14 Dec 07:49): container leftover keeps the printed food, live masters ----------
for raw, ln, food in (('2 tablespoons pickle juice from the jar', dict(quantity='2', unit='tablespoons'), 'pickle juice'),
                      ('3 oz pineapple juice from the can', dict(quantity='3', unit='oz'), 'pineapple juice')):
    _r = a14(raw, **ln)
    check('v15 12 %s: food %s, not a heading, container not the food' % (raw, food),
          (_r[0], (_r[1] or '').lower(), 'jar' in (_r[2] or '') or 'can' in (_r[1] or '').lower().split()), (None, food, False))
check('v15 12 Juice of 1 lime: lime / lime juice', a14('Juice of 1 lime', quantity='1')[0:3], (None, 'lime', 'lime juice'))
check('v15 12 tinned sardines: stays tinned sardines', (a14('tinned sardines', quantity='1')[1] or '').lower(), 'tinned sardines')
check('v15 12 container words kept', C.PART_OF_CONTAINER.pattern, __import__('re').compile(r'(?i)^\s*(?:the\s+)?(?:jar|can|tin|bottle|packet|package|tub|pot)\s*$').pattern)
# ---------- v15 spec section 11 (#626, PO 14 Dec 07:40): digit or fraction after the first word, live masters ----------
for raw, want in (('Chili powder (1 teaspoon)', (None, 'chili powder')), ('Cannellini beans, 500 g;', (None, 'cannellini beans')),
                  ('lemon zest from 1 lemon', (None, 'lemon zest'))):
    check('v15 11 %s: not a heading, master %s' % (raw, want[1]), a14(raw)[0:3:2], want)
check('v15 11 lemon zest from 1 lemon: food lemon', a14('lemon zest from 1 lemon')[1], 'lemon')
check('v15 11 Grated zested of 1 lemon: no longer a heading', a14('Grated zested of 1 lemon')[0] != 'heading', True)
for raw in ('Step 4:', 'Seasonings', 'Olive Oil', 'Condiments'):
    check('v15 11 %s: still a heading' % raw, a14(raw)[0], 'heading')
check('v15 11 mid_line_quantity: after the first word only',
      [C.mid_line_quantity(r) for r in ('Chili powder (1 teaspoon)', 'Onion, chopped- 1', 'brown sugar (15 ml)',
                                        'salt ½', '1 cup flour', 'Seasonings', 'Step four', '2 eggs')],
      [True, True, True, True, False, False, False, False])
# ---------- 19 Dec (cc-prompt-u0096-glued-dash-19DEC2026.md 8.2): U+0096 and a dash glued to the amount ----------
for raw, food in (('Water \x963/4 cup', 'Water'), ('Cornflour \x961 tbsp', 'Cornflour'), ('Sugar \x96 1cup', 'Sugar'),
                  ('Lemon juice \u2013 1 tsp', 'Lemon juice'), ('Water\u20133/4 cup', 'Water'), ('Water-3/4 cup', 'Water'),
                  ('Water\u20143/4 cup', 'Water'), ('Water\x96 3/4 cup', 'Water'), ('Flour 1-1/2 cups', 'Flour'),
                  ('Cardamom pods \x96 2-3', 'Cardamom pods'), ('Cinnamon stick\x961', 'Cinnamon stick')):
    for ln in ({}, dict(quantity='1', unit='cup')) if 'Sugar' in raw else ({},):
        _g = a14(raw, **ln)
        check('u0096 %a: not a heading, food %s, approved' % (raw, food), (_g[0], _g[1], _g[4]), (None, food, 'approved'))
check('u0096 stored raw stays printed', lv('Water \x963/4 cup')[0]['raw'], 'Water \x963/4 cup')
for raw in ('Ghee \x96 for deep frying', 'Seasonings', 'semi-sweet chocolate'):
    check('u0096 %a: no amount, still a heading' % raw, a14(raw)[0], 'heading')
check('u0096 semi-sweet chocolate with an amount: hyphen kept, one food',
      (lv('1 cup semi-sweet chocolate', quantity='1', unit='cup')[0].get('foods'),
       'semi-sweet' in lv('1 cup semi-sweet chocolate', quantity='1', unit='cup')[0]['phrase']), (None, True))
check('u0096 8 oz V-8 juice: the name is not split', a14('8 oz V-8 juice', quantity='8', unit='oz')[2], 'v-8')
# ---------- v15 spec section 14 (14 Dec 08:17): salt comma foods, live masters ----------
def _fq(raw, **ln):
    j, st = lv(raw, **ln)
    fs = j.get('foods') or [j]
    return (j.get('no_food_reason'), [((f.get('food') or ''), (f.get('master_food') or '').lower(),
                                       [q['word'] for q in f.get('qualifiers') or []]) for f in fs])
# 1. first comma piece a whole QUALIFIERS.csv phrase
_r = _fq('400g can no added salt, chopped tomatoes', quantity='400', unit='g')
check('v15 14.1 no added salt, chopped tomatoes: master chopped tomatoes, qualifier no added salt, food not salt',
      (_r[1][0][1], 'no added salt' in _r[1][0][2], _r[1][0][0].lower() != 'salt'), ('chopped tomatoes', True, True))
check('v15 14.1 low fat, buttermilk: buttermilk, qualifier low fat', _fq('1/4 cup low fat, buttermilk', quantity='1/4', unit='cup')[1],
      [('buttermilk', 'buttermilk', ['low fat'])])
_r = _fq('2 cups low fat, low sodium chicken broth', quantity='2', unit='cups')
check('v15 14.1 low fat, low sodium chicken broth: chicken broth, not fat', (_r[1][0][1].endswith('chicken broth'), _r[1][0][1] != 'fat'), (True, True))
check('v15 14.1 tin no added salt chopped tomatoes stays', _fq('1 400g tin no added salt chopped tomatoes', quantity='1', unit='tin')[1][0][1], 'chopped tomatoes')
check('v15 14.1 tinned no added salt chickpeas stays', _fq('1 cup tinned no added salt chickpeas, rinsed and drained', quantity='1', unit='cup')[1][0][1], 'tinned chickpeas')
check('v15 14.1 low sodium, fat-free chicken broth stays', _fq('1 1/2 cups low sodium, fat-free chicken broth', quantity='1 1/2', unit='cups')[1][0][:2],
      ('low sodium fat-free chicken broth', 'chicken broth'))
# 2. heading gate and 3. later comma foods after a salt
for raw, want in (('Kosher salt, freshly ground pepper', ['kosher salt', 'ground pepper']),
                  ('fine salt, white pepper', ['salt', 'white pepper']),
                  ('Salt, pepper, garlic to taste', ['salt', 'pepper', 'garlic']),
                  ('Salt, pepper, garlic powder to taste', ['salt', 'pepper', 'garlic powder']),
                  ('Kosher salt, to taste', ['kosher salt']),
                  ('Kosher salt, freshly cracked black pepper, to taste', ['kosher salt', 'freshly cracked black pepper']),
                  ('¼ teaspoon EACH: salt, garlic powder, dry dill weed, freshly cracked pepper',
                   ['salt', 'garlic powder', 'dry dill weed', 'cracked pepper']),
                  ('½ teaspoon EACH: salt, black pepper, garlic salt, celery salt, onion powder',
                   ['salt', 'black pepper', 'garlic salt', 'celery salt', 'onion powder']),
                  ('Kosher salt and freshly ground black pepper', ['kosher salt', 'black pepper']),
                  ('freshly ground black pepper', ['black pepper'])):
    _r = _fq(raw)
    check('v15 14 %s: not a heading, masters %s' % (raw, want), (_r[0], [x[1] for x in _r[1]]), (None, want))
check('v15 14 Step 4: stays a heading', _fq('Step 4:')[0], 'heading')
check('v15 14 first food not a salt: later pepper piece dropped',
      [x[1] for x in _fq('2 cups chicken broth, freshly ground pepper', quantity='2', unit='cups')[1]], ['chicken broth'])
check('v15 14 qualifier tails stay tails: butter, unsalted', _fq('12 tablespoons butter, unsalted', quantity='12', unit='tablespoons')[1],
      [('butter, unsalted', 'butter', ['unsalted'])])
check('v15 14 qualifier tails stay tails: salt, divided', _fq('1 tsp salt, divided', quantity='1', unit='tsp')[1], [('salt', 'salt', ['divided'])])
check('v15 14 SECOND_PEPPER removed', hasattr(C, 'SECOND_PEPPER'), False)
import importlib.util as _ilu
_s14 = _ilu.spec_from_file_location('c314c_cmp', H + 'CC__capture_body_v3_14c.py')
_A = _ilu.module_from_spec(_s14); _s14.loader.exec_module(_A)
import inspect as _insp
check('v15 11 printed_quantity_start unchanged from v14c', _insp.getsource(C.printed_quantity_start),
      _insp.getsource(_A.printed_quantity_start))
check('v15 11 approx_quantity_start unchanged from v14c', _insp.getsource(C.approx_quantity_start),
      _insp.getsource(_A.approx_quantity_start))
# ---------- #619 (PO 14 Dec): group C moves, words read equal today's words, pattern result equal ----------
check('#619 CLOVE_WORDS read from UNITS.csv = clove, cloves', C.CLOVE_WORDS, ('clove', 'cloves'))
from phase5 import line_rules_v15 as _LR, line_optional_v15 as _LO
check('#619 COUNT_AFTER word read from UNITS.csv = count', _LR.COUNT_WORD, ['count'])
_old_ca = _re.compile(r"^\s*(?P<food>\S.*?)\s+(?P<n>\d+(?:\.\d+)?|[½¼¾⅓⅔])\s+count\s*$", _re.I)
for raw in ('Onion 1 Count', 'Onion (finely chopped) 2 Count', 'Garlic ½ count', 'Avocado – 1 each', '1 onion', 'Count Chocula 1'):
    check('#619 COUNT_AFTER result equals v14c: %s' % raw, _LR.count_after(raw),
          (lambda m: '%s %s' % (m.group('n'), m.group('food')) if m else raw)(_old_ca.match(raw)))
check('#619 START words = OPTIONAL-WORDS.csv kind=optional', sorted(_LO.START_WORDS),
      ['optional', 'optionally', 'suggested', 'suggestion', 'suggestions'])
_old_st = _re.compile(r'^\s*(?:\(\s*)?optionally\b|^\s*suggest(?:ed|ions?)\b', _re.I)
for raw in ('Optionally: chopped nuts', '(optionally toasted) 4 buns', 'Suggested toppings: cream', 'Suggestions: salt',
            '4 buns, optionally toasted', '1 cup flour', 'Suggest 2 eggs'):
    check('#619 START result equals v14c: %s' % raw, bool(_LO.START.search(raw)), bool(_old_st.search(raw)))
# ---------- v15 dairy-free (PO 15 Dec, CURSOR-STEP7-PLAN-v3-15DEC2026.md 8d): marker + DAIRY master -> unknown ----------
def _df(j, s):
    return s, [(i.get('food'), i.get('master_food'), i.get('classification')) for i in (j.get('foods') or [j])]
check('dairy-free: Kite Hill cream cheese -> unknown, no DAIRY master kept',
      _df(*lv('2 oz. dairy-free, soy-free nut-based cream cheese (such as Kite Hill)', quantity='2', unit='oz.')),
      ('unknown', [('dairy-free cream cheese', '', '')]))
check('dairy-free: non-dairy sour cream -> unknown',
      _df(*lv('1 cup non-dairy sour cream', quantity='1', unit='cup')), ('unknown', [('sour cream', '', '')]))
check('dairy-free: dairy free milk stays the VEGGIES master',
      _df(*lv('1 cup dairy free milk', quantity='1', unit='cup')),
      ('approved', [('dairy free milk', 'dairy free milk', 'VEGGIES')]))
check('dairy-free: non-dairy milk stays the VEGGIES master',
      _df(*lv('1 cup non-dairy milk', quantity='1', unit='cup')),
      ('approved', [('non-dairy milk', 'non-dairy milk', 'VEGGIES')]))
check('dairy-free: marker only in the () note, phrase milk -> DAIRY:MILK kept',
      _df(*lv('1 cup milk (or dairy-free alternative)', quantity='1', unit='cup')),
      ('approved', [('milk', 'milk', 'DAIRY:MILK')]))
check('dairy-free: marker on a JUNK master is kept', _df(*lv('2 cups nondairy whipped topping', quantity='2', unit='cups')),
      ('approved', [('whipped topping', 'whipped topping', 'JUNK')]))
check('dairy-free: plain cream cheese keeps DAIRY', _df(*lv('2 oz cream cheese', quantity='2', unit='oz'))[1][0][2],
      'DAIRY:CHEESE')
_DFX = C.Ctx(LIVE.M, {'2 cups dairy-free cream cheese and 1 cup butter': (['dairy-free cream cheese', 'butter'], 'AND', '', False)})
_dj, _ds = C.build('2 cups dairy-free cream cheese and 1 cup butter', {'quantity': '2', 'unit': 'cups'}, _DFX)
check('dairy-free: multi-food, only the marker arm demotes', _df(_dj, _ds)[1],
      [('dairy-free cream cheese', '', ''), ('butter', 'butter', _dj['foods'][1]['classification'])])
check('dairy-free: multi-food, butter arm keeps its DAIRY master', _dj['foods'][1]['classification'].startswith('DAIRY'), True)
check('dairy-free: multi-food AND line is unknown', _ds, 'unknown')
check('dairy-free: marker forms', [C.has_dairy_free(x) for x in
      ('Dairy-Free', 'dairy  free', 'NON-DAIRY', 'non dairy', 'Nondairy', 'dairyfree', 'non-dairy-ish', 'dairy')],
      [True, True, True, True, True, False, False, False])
import json as _json
_s6 = _ilu.spec_from_file_location('btc15_df', H + 'build_to_classify_v15.py')
_B6 = _ilu.module_from_spec(_s6); _s6.loader.exec_module(_B6)
_run6 = tempfile.mkdtemp(prefix='c315-df-step6-')
_kj, _ks = lv('2 oz. dairy-free, soy-free nut-based cream cheese (such as Kite Hill)', quantity='2', unit='oz.')
with open(os.path.join(_run6, 'lines.jsonl'), 'w', encoding='utf-8') as _fh:
    _fh.write(_json.dumps(dict(_kj, state=_ks, occurrences=1)) + '\n')
_g6, _p6, _, _ = _B6.classify(_run6)
check('dairy-free: step 6 bins the Kite Hill food on TO-CLASSIFY', (_p6['TO-CLASSIFY'], list(_g6)),
      (1, ['dairy-free, soy-free nut-based cream cheese']))
C.TESTS.clear(); C.TESTS.update(_saved_tests)

print('fails', fails)


def test_ship_gates():
    assert fails == 0


if __name__ == '__main__':
    raise SystemExit(fails)
