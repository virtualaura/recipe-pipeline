"""CC__capture_body_v3_15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of CC__capture_body_v3_14c.py; imports point at the v15 copies. Two v15 changes, marked `v15`: spec 10 PART_OF part words from QUALIFIERS.csv kind=part (links of / from stay in code); spec 11 (#626) mid_line_quantity refuses the heading. Spec 12: a PART_OF leftover that is only a container keeps the printed food before it (no heading, container not the food). Spec 14: a first comma piece that is a whole QUALIFIERS.csv phrase is a qualifier; a no-amount salt-first comma list is not a heading (salt_first_comma_list); after a salt every later comma food is kept (SECOND_PEPPER removed).
CC__capture_body_v3_14c.py (13 Dec 2026): v14c build (CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md), a copy of
CC__capture_body_v3_14a.py. Changes, each marked `v3_14c` in the code:
  - 4.1 heading gate: the v3_14a no-amount heading is refused when salt_pepper_line (PO 13 Dec 10:44: the printed
    food words are salt and/or pepper foods, read from the loaded SPICES.csv rows labelled SPICES:SALT or
    SPICES:SPICY:PEPPER) or amount_after_food (PO 13 Dec 10:46: after the first word, an is_number token followed by a
    second_measure_unit word) is true. Both run before the heading return. T11 stays where it is (spec 4.2).
  - 9.1 salt_pepper_line drops each `(...)` clause before the and/or split (`Coarse salt (kosher or sea) and ...`).
  - 9.2 the heading gate is also refused by count_after_food (PO 13 Dec 12:42 / 12:44; PO 1 Dec: a quantity is
    enough): a printed count after the first word, and the words left without counts and `x` are a food-master row
    (food_master_keys), whole or after QUALIFIERS.csv words. `onion 1`, `Eggs x 1`.
  - 9.4 item_of P6: when the head's strip_amount leaves no word and the head is a food-master row (spice `cloves`, also
    a UNITS.csv word), the head is kept. `1/4 teaspoon cloves` -> food cloves.
  - 11 (PO 13 Dec 13:10-13:28): the 9.4 recover is replaced by spice_clove_after_amount, read before the P6
    strip_amount: stored amount, stored unit not clove(s), remaining food word only clove / cloves -> the SPICES.csv
    food, stored unit kept. Count-after-food lines (stored quantity empty, count_after_food true, no unit after the
    count): count_split writes the printed count to JSON quantity and takes it out of phrase and food.
  - 12 (PO 13 Dec 15:13): the heading gate is also refused by approx_quantity_start (about / approx / approximately /
    around, then a quantity). amount_after_food also reads a T10 two-token join, a loaded UNITS.csv two-word phrase
    (MEASURE_PHRASES) and a glued STD_UNIT amount after the first word (unit_after, glued_unit).

CC__capture_body_v3_14a.py (13 Dec 2026): v14a build (CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md), a copy of
CC__capture_body_v3_14.py. Changes, each marked `v3_14a` in the code:
  - 4.1 heading by the line (PO 13 Dec 09:13; Controller review 13 Dec 10:03): after Decision 6 and is_heading, a
    line whose loader stored no quantity and no unit (no_amount) and whose printed line does not start with a quantity
    (printed_quantity_start: first printed word holds a digit or fraction sign, or is a NUMBER-WORDS.csv word) is a
    heading. No NON-INGREDIENT:SUB-HEADER match is needed; the v3_14 SUB-HEADER test
    after it is kept as dead code.
  - 4.2 master food before a unit word (PO 13 Dec 08:26): item_of offers the phrase that still holds a trailing or
    stored unit word to the masters (keep_unit_food); when a master run covers that word and is longer than the food
    after the cut, the word stays in the food. Named exception: garlic with clove/cloves (garlic_clove_line).
  - 4.3 F1 revert (PO 13 Dec 09:28): drop_loader_amount drops the printed stored unit word from the food also when
    UNITS.csv has no standard for it (unit_tok_match); std_unit keeps no fallback.

CC__capture_body_v3_14.py (12 Dec 2026): v14 build (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md), a copy of
CC__capture_body_v3_12.py. Changes, each marked `v3_14` in the code:
  - 4.1 masters through phase5/masters_io_v14.py: every row of a word kept across files, labels up to three
    (classification, classification_2, classification_3), JUNK overrides, mapped/ first; T30 rows unchanged.
  - 4.1.4 headings by the line: a line with no quantity and no unit whose food is a NON-INGREDIENT:SUB-HEADER word is
    a heading; such a word does not cut a longer food on that line; an amount line takes the food rows (T36 unchanged).
  - 3.1 RANK, combine and food_state from phase5/line_state_v14.py.
  - AND-OR-PHRASES.csv (renamed by the PO 11 Dec).
  - 4.7 O23: a salt qualifier not part of the matched master is printed back into `food` (SALT_O23, o23_food).
  - 4.4.2 FOR_TAIL_T26 from CONNECTORS.csv kind=for-tail rows (for_tail_from_connectors).
  - 4.2 units from UNITS.csv only: `STD_UNIT` membership = capture_strips=yes (helper_lists.is_unit); `std_unit` =
    helper_lists.unit_standard; phase5/units.py is not imported.
Everything else is v3_12 as built.
"""
"""CC__capture ship body (v3_12). #580 lineage; UNITS + QUALIFIERS + SITE-RULES + word-list CSVs.

v3_12 (11 Dec 2026, ingredient-cleanup/CC-PROMPT-optional-align-v3_12-11DEC2026.md): copy of
CC__capture_body_v3_9.py; only optional management changes.
  1. build_core: opt = phase5.line_optional.line_optional(raw, group) of the stored printed line, set first, before
     every early return; out['optional'] is true or false on every line. The loader `optional` flag and
     OPTIONAL_LINE are not inputs. A leftover rewrite passes shorter text; optional still comes from ln['raw'].
  2. One reading per key: phase5.optional_line_key_v15.line_key = (printed line, optional), or (printed line, site,
     optional) on the `Header,` shape (T32_HEADER). The site is stored on that record as `domain`.
  3. ctx.t.mixed / ctx.t.unclear keyed the same way; MIXED.csv and UNCLEAR-LINES.csv gain `optional` and
     `domain` columns and count recipe lines of that key.

Ship path loads masters/helper-files/ (QUALIFIERS.csv, Stage 3, brand-decisions, UNITS.csv,
CONNECTORS / OPTIONAL-WORDS / NON-ENGLISH-MARKERS / SMALL-WORDS / NUMBER-WORDS via helper_lists).
PLURALS.csv not read (PO 9 Dec). No _make regenerate.

vs v3_4 / early v3_6:
  1. Masters: mapped first, then top-level.
  2. T37: QUAL_37 from QUALIFIERS.csv; food = qualifier words + master words.
  3. No T1 / JUNK-CHECK on ship.
  4. Tie clears: QUAL strip, ALCOHOL-all, JUNK-all, IGNORE-all.
  5. Title Case refuse-gate; WHOLE → product_key on masters (JUNK).
  6. Qualifier-only phrase → ignore; non-Latin/binomial → skip + NON-LATIN.
  7. Equipment / header chrome → masters (`NON-INGREDIENT:NOT-FOOD` / `SUB-HEADER`), not a pretag ignore list.

v3_9d: two_amounts uses second_measure_unit (UNITS.csv kind=count incl. stick + lead + STD_UNIT).
T11 keeps amount_unit / COUNT_UNITS = count_after only (clove/piece/…; not stick/cube).
v3_9e: QUALIFIERS.csv (not .txt); strip_such_as before Stage 3; qualifier commas join like CUT_ADJ.
v3_10: SITE-RULES.csv for T32 heading; label strings added to NON-INGREDIENT masters.
v3_11: connectors / optional / non-EN markers / small words / number words from helper CSVs.
  FOR_TAIL* marker regexes stay in code (shape + long marker alts); for-tail rows in CONNECTORS.csv
  are SSOT seed only until a later wire. PLURALS.csv unwired.
PO 9 Dec: NON-LATIN items stamp no_food_reason; ties stamp match_note=tie; NON-EN-RECIPES.csv from recipe_ids.
PO 9 Dec #610: JUNK-BRANDS.csv — D15 WHOLE with no product master → JUNK when product_key matches a listed brand.

Does not implement Option B (separate builder). Reads masters/ and masters/helper-files/ only (PO 6 Dec).
"""
import argparse, collections, csv, datetime, glob, json, os, re, sqlite3, sys, unicodedata

H = os.path.dirname(os.path.abspath(__file__)) + '/'
IC = H + '../'
ROOT = os.path.abspath(H + '../../')
sys.path.insert(0, ROOT)
sys.path.insert(0, H.rstrip('/'))  # -I omits script dir; helpers_ship lives here
from phase5.line_heading_v15 import is_heading, AMOUNT_ONLY  # noqa: E402  header rules; Decision 6 uses AMOUNT_ONLY
from phase5.brand_split_v15 import split_brand, product_key    # noqa: E402  existing ® / ™ split (R95)
from phase5.raw_clean_v15 import clean_raw                     # noqa: E402  point 4
from phase5.helper_lists import is_unit, unit_standard      # noqa: E402  v3_14 (spec 4.2): UNITS.csv only
from phase5.helper_lists import number_word_map  # noqa: E402  v3_14a (spec 4.1): NUMBER-WORDS.csv start test
from phase5.helper_lists import qualifiers as _qualifier_table  # noqa: E402  v15 spec 10: QUALIFIERS.csv kind=part
from phase5.helper_lists import read_rows as _read_rows, UNITS_CSV as _UNITS_CSV  # noqa: E402  #619: CLOVE_WORDS
from phase5.helper_lists import (                          # noqa: E402  UNITS + SITE-RULES + v3_11 word lists
    capture_unit_lists, capture_word_lists, connector_texts, site_heading_match)
from helpers_ship_v15 import HELPER as _HELPER, YIELD, load_qualifiers  # noqa: E402  helper-files SSOT
from phase5.line_optional_v15 import line_optional          # noqa: E402  v3_14: copy, JUNK from lines_v15
from phase5.optional_line_key_v15 import line_key, csv_flag     # noqa: E402  v3_12: reading key
from phase5 import masters_io_v15 as MIO                    # noqa: E402  v3_14: 4.1 masters
from phase5.line_state_v15 import RANK, combine, food_state  # noqa: E402  v3_14: 3.1 state functions

DB = ROOT + '/state/phase5.db'
MASTERS = str(__import__('pathlib').Path(__file__).resolve().parents[2]) + '/input/masters/'
STEP3 = _HELPER + 'AND-OR-PHRASES.csv'                                     # v3_14: PO rename 11 Dec
OVERRIDES = ''
BRAND_DECISIONS = os.environ.get('CAPTURE_BRAND_DECISIONS') or (_HELPER + 'brand-decisions-applied.csv')
JUNK_BRANDS_CSV = os.environ.get('CAPTURE_JUNK_BRANDS') or (_HELPER + 'JUNK-BRANDS.csv')
ws = lambda s: ' '.join((s or '').split())
_WORDS = capture_word_lists()
CONN = _WORDS['conn']                                      # and/or from CONNECTORS.csv; & + / stay shapes
BRACKET = re.compile(r'\(([^)]*)\)?')                                 # the Stage 3 line test (unclosed to end)
CLOSED = re.compile(r'\(([^()]*)\)')                                  # P1: closed () only
TOK = re.compile(r',|[^\s,]+')                                        # a comma is its own token
NUM = re.compile(r'^[\d½¼¾⅓⅔⅛⅜⅝⅞/.,\-–⁄~]+$')
# §9.1 step 2 / point 17 rule 4. Applied on the full phrase (not only inside comma_split).
SUCH_AS_PAREN = _WORDS['such_as_paren']                              # CONNECTORS kind=example
SUCH_AS_TAIL = _WORDS['such_as_tail']
# v15 spec 10 (PO 14 Dec 07:07 Arm 1, 07:36 Arm 2): the part words are QUALIFIERS.csv kind=part, language en
# (juice, peel, rind, zest); the links stay of / from (not SMALL-WORDS.csv; a helper-file home needs a PO write go).
# The pattern shape stays in code. §11, §18.1 cases 1-2.
PART_OF_LINKS = ('of', 'from')
PART_WORDS = tuple(sorted({r['word'] for r in _qualifier_table().rows
                           if r['kind'] == 'part' and r['language'] == 'en'}, key=lambda w: (-len(w), w)))
if not PART_WORDS:
    raise ValueError('v15 spec 10: QUALIFIERS.csv has no kind=part, language=en row')
PART_OF = re.compile(r'\b(%s)\s+(?:%s)\s+(.+)$' % ('|'.join(re.escape(w).replace(r'\ ', r'\s+') for w in PART_WORDS),
                                                  '|'.join(PART_OF_LINKS)), re.I)
# PO 9 Dec: "juice from the jar" → not food "the jar" (container, not a produce source)
PART_OF_CONTAINER = re.compile(
    r'(?i)^\s*(?:the\s+)?(?:jar|can|tin|bottle|packet|package|tub|pot)\s*$'
)
# v15 spec 14: SECOND_PEPPER removed; after a salt every later comma food is kept (salt_comma_food, item_of P5).
# PO 15 Dec: bare `page N` = `see page N`. A pointer clause in () is chrome, not a whole-line veto:
# match food first; if no master (tie / no row), then no_food pointer.
POINTER = re.compile(r'^(?:(?:see\s+)?page\s+\d+|above|recipe follows)$', re.I)  # §17 reader rule 2; PO 15 Dec
# PO 9 Dec prefixes (… = rest of line). Not food "… mix". Not mid-line "recipe".
# Number words in "N recipe" from NUMBER-WORDS.csv; digits / fraction glyphs stay shapes.
LINE_CHROME = re.compile(
    r'(?i)^\s*(?:\d+[.)]\s*)?(?:'
    r'mix\s+(?:well|together|until|everything)\b'
    r'|this\s+(?:is|makes)\b'
    r'|to\s+make\b'
    r'|for\s+the\b'
    r'|(?:\d+\s*/\s*\d+|\d+[.,]?\d*|[½⅓⅔¼¾⅛]|' + _WORDS['line_chrome_num'] + r')\s+recipe\b'
    r'|recipe\s+\S'
    r')'
)
OPTIONAL = _WORDS['optional_bare']                                   # OPTIONAL-WORDS.csv
# v3_4 (PO 1 Dec, #580): "optional is an OR for all foods"; suggested / suggestions from the same file.
OPTIONAL_LINE = _WORDS['optional_line']


def _line_start_patterns():
    """CONNECTORS.csv kind=line-start, longest text first."""
    rows = connector_texts(_HELPER + 'CONNECTORS.csv', ('en', 'ALL'), kinds=frozenset({'line-start'}))
    pats = []
    for text, is_re in rows.get('line-start', ()):
        body = text if is_re else re.escape(text).replace(r'\ ', r'\s+')
        tail = '' if is_re else r'(?!\w)'
        pats.append((text.lower(), re.compile(r'(?i)^\s*(?:[-–—*•]+\s*)?(?:' + body + r')' + tail)))
    pats.sort(key=lambda x: -len(x[0]))
    return pats


LINE_START = _line_start_patterns()
LINE_START_KEEP_FOOD = {'optional', 'optionally', 'to taste', 'add to taste', 'serve', 'serve with', 'to serve'}


def line_start_ignore(text, masters):
    """True when the line starts with a CONNECTORS kind=line-start text and should be ignored.
    optional / serve starts stay when the rest matches a food master."""
    for name, pat in LINE_START:
        m = pat.match(text or '')
        if not m:
            continue
        keep_food = name in LINE_START_KEEP_FOOD or (
            name.startswith('to ') and ('serve' in name or 'garnish' in name))
        if keep_food:
            rest = TOK.findall((text or '')[m.end():])
            run = longest_run(rest, masters) if rest else None
            if run:
                i, L, _n = run
                row = masters.get(run_key(rest[i:i + L])) or {}
                food_row = not str(row.get('classification') or '').upper().startswith(
                    ('NON-INGREDIENT', 'IGNORE', 'NOT FOOD', 'NON-FOOD'))
                if food_row:
                    return False
        return True
    return False

# Closed lists from helper-files. QUALIFIERS.csv is SSOT (writer v9 + capture v3_9e); no invented list words.
QUALIFIERS, QUAL_37, QUAL_37_MAX = load_qualifiers(_HELPER)
CUT_ADJ = {'boneless', 'skinless'}                                             # §9.1 row `boneless, skinless chicken`
OR_SPLIT = _WORDS['or_split']
ROLE_LABELS = {'optional', 'garnish', 'accompaniment', 'accompaniments', 'toppings', 'topping', 'to serve',
               'to garnish', 'optional garnish'}
META_LABELS = {'note', 'notes', 'ingredient info', 'prep time', 'cook time', 'serves', 'cholesterol', 'total fat',
               'saturated fat', 'carbohydrates', 'calcium', 'iron', 'instructions', 'yield'}
STEP_LABEL = re.compile(r'^step \d+$', re.I)
HEADING = re.compile(r'^for\b', re.I)


TESTS = set()     # departures under test, off by default (--test NAME); see the register in the docstring
PO_ON = {'T30', 'T32', 'T36', 'T37'}   # on by default in a run (PO 25 Nov, JSON SSOT §8.1, §8.2, §8.8); --off NAME turns one off
LAST_HITS = []
# v3_9: measure/count/T27 from UNITS.csv via helper_lists (role-split by kind; no private word copies).
_CAP = capture_unit_lists()
# T11: after-food counts only (clove/piece/…). Not stick/cube — those are real units on UNITS.csv but T11 must not
# treat "butter 1 stick of …" as garlic-cloves style. two_amounts uses second_measure_unit (full file count + lead).
COUNT_UNITS = _CAP['count_after']
COUNT_ALL = _CAP['count']  # kind=count from UNITS.csv (includes stick); for two_amounts only
# test T11: count words after a number after the food.
# Test T10 (PO 19 Nov chat, items e / f): in a tie, a candidate on these words of these master files is dropped.
IGNORE_IN_TIES = {
    'JUNK.csv': {'green', 'gold', 'fillets', 'flakes', 'flake', 'spray', 'sprinkle', 'drizzle', 'whipped'},   # PO list
    'NON-INGREDIENT.csv': {'count', 'to garnish', 'pan', 'ingredients', 'brine', 'notes', 'decoration',       # CC read of
                           'to decorate', 'glaze', 'toppings', 'to finish'}}                                  # top NI ties
IGNORE_IN_TIES_ANY_FILE = {'water',                                       # T10 (PO 19 Nov chat)
                           'roses', 'ice', 'bold', 'cold water', 'grate'}   # T10 (PO 20 Nov chat: "more words to ignore
                                                                            # if they confuse the classification")


def key(tok):
    """Compare form of one token: lower case (§7a); ’ and ' equal (point 7, PO 19 Nov). A comma compares as nothing
    (§9.1 cut-adjective row, §18.2). Trailing `.` always stripped (PO 9 Dec; was T2-only and ship runs omitted T2).
    Test T2: also a final `-`. Test T4: trailing dash."""
    if tok == ',': return ''
    k = tok.lower().replace('’', "'")
    if len(k) > 1:
        k = k.rstrip('.')
    if 'T2' in TESTS and len(k) > 1: k = k.rstrip('.-–')
    if 'T4' in TESTS and len(k) > 1: k = k.rstrip('-–')
    return k


def run_key(toks): return ' '.join(k for k in map(key, toks) if k)
def clause_text(s): return ws((s or '').lower().replace('’', "'")).strip(' .;:,*-–')
def printed(toks):
    """Join tokens for JSON; strip trailing `.` on each token (PO 9 Dec: butter. / lemon.)."""
    return re.sub(r'\s+,', ',', ' '.join(t.rstrip('.') for t in toks)).strip(' ,')


# Non-Latin / scientific binomial / SKU — NON-ENGLISH-MARKERS.csv via helper_lists (PO 4 Dec → skip + NON-LATIN)
_BINOMIAL_HINT = _WORDS['non_en']['binomial']
_SKU_G0SX = _WORDS['non_en']['sku']
_NON_EN_CRUMB = _WORDS['non_en']['crumb']


def non_latin_reason(phrase):
    """-> reason string when phrase should be skipped as non-EN / non-Latin, else ''."""
    p = (phrase or '').strip()
    if not p:
        return ''
    for ch in p:
        if ch.isalpha() and 'LATIN' not in unicodedata.name(ch, ''):
            return 'non-Latin script (EN flag fail)'
    if _SKU_G0SX.search(p) or _NON_EN_CRUMB.search(p):
        return 'non-EN crumb / SKU code'
    if _BINOMIAL_HINT.search(p) and re.match(r'^[A-Z][a-z]+ [a-z]+', p):
        return 'scientific binomial'
    return ''


class Tally:
    """Counts for the review CSVs (distinct printed lines)."""
    def __init__(self):
        self.ties, self.ignored, self.leftover = collections.Counter(), collections.Counter(), collections.Counter()
        self.part_no_row, self.no_master, self.brand = collections.Counter(), collections.Counter(), collections.Counter()
        self.raw = ''                                                         # printed line being read
        self.ln = {}                                                          # its loader keys
        self.no_master_ex = collections.defaultdict(list)                     # phrase -> printed lines
        self.mixed = {}                                                       # v3_12: line_key -> (structure, reason)
        self.cur_mixed = None                                                 # v3_4: set by the last build_core
        self.unclear = {}                                                     # v3_12: line_key -> joined phrase
        self.cur_opt = False                                                  # v3_12: optional of the last build_core
        self.cur_unclear = None                                               # v3_4: set by the last build_core


def load_junk_brands(path=JUNK_BRANDS_CSV):
    """All-JUNK brand keys from JUNK-BRANDS.csv, longest first (#610). Missing file → []."""
    if not os.path.isfile(path):
        return []
    brands = []
    with open(path, encoding='utf-8-sig', newline='') as fh:
        for r in csv.DictReader(fh):
            b = product_key(r.get('brand') or '')
            if b:
                brands.append(b)
    brands.sort(key=lambda b: (-len(b), b))
    return brands


def junk_brand_match(pk, brands):
    """-> brand key when product_key equals or starts with brand + space; else None."""
    pk = (pk or '').strip()
    if not pk:
        return None
    for b in brands:
        if pk == b or pk.startswith(b + ' '):
            return b
    return None


def junk_brands_row(food):
    """Synthetic master row for a D15 WHOLE hit on JUNK-BRANDS (#610)."""
    return {'food': food, 'classification': 'JUNK', 'classification_2': '', 'file': 'JUNK-BRANDS.csv'}


def product_pick(a, b):
    """#619 (PO 14 Dec): one of two master rows sharing a product_key. JUNK wins; then the class that extends the
    other (FRUIT:STONE over FRUIT); then the smaller food string, so every run picks the same row."""
    ca, cb = a.get('classification') or '', b.get('classification') or ''
    ja, jb = ca.startswith('JUNK'), cb.startswith('JUNK')
    if ja != jb: return a if ja else b
    if ca != cb and cb.startswith(ca + ':'): return b
    if ca != cb and ca.startswith(cb + ':'): return a
    return min(a, b, key=lambda r: (r.get('food') or '', ca if r is a else cb))


class Ctx:
    """Inputs for one run: masters, Stage 3, D15 brand decisions, tallies."""
    def __init__(self, masters, s3, brand_dec=None, tally=None, junk_brands=None):
        self.M, self.s3, self.dec, self.t = masters, s3, brand_dec or {}, tally or Tally()
        self.junkcheck = {}                                                    # test T1: product_key -> row
        self.words = {w for k in masters for w in k.split()}                   # T14 dash exception: words on master rows
        # D15 WHOLE → look up full brand string on masters (incl JUNK), by product_key (PO 4 Dec)
        # #619 (PO 14 Dec): two master rows on one product_key -> JUNK wins; else the more detailed class
        # (FRUIT:STONE over FRUIT); else the same row every run (smallest food string). Was setdefault (set order).
        self.by_product = {}
        for row in masters.values():
            pk = product_key(row.get('food') or '')
            old = self.by_product.get(pk)
            self.by_product[pk] = row if old is None else product_pick(old, row)
        self.junk_brands = junk_brands if junk_brands is not None else load_junk_brands()
        self.rid = ''                                                          # recipe id for NON-LATIN log
        self.non_latin = []                                                    # (rid, raw, phrase, reason)
        self.title_case_refused = []                                           # (raw, phrase, refused_hint)


# ---------- inputs ----------

class _CaptureUnits:
    """v3_14 (spec 4.2.2): `word in STD_UNIT` reads UNITS.csv rows with capture_strips=yes (helper_lists.is_unit);
    phase5/units.py is not imported. The name STD_UNIT is kept so every v3_12 test site reads unchanged."""
    def __contains__(self, word):
        return is_unit(word, 'capture_strips')


STD_UNIT = _CaptureUnits()


def std_unit(u):
    """v3_14 (spec 4.2.1): the UNITS.csv standard of a unit word (helper_lists.unit_standard). A word with no
    UNITS.csv standard has none. The JSON standard is written with unit_standard only (build_core, T11q)."""
    if not u: return None
    return unit_standard(u)


SAME_STRING = {}                                                                 # T30: run key -> {file: row}
T30_KEYS = ('coriander', 'fenugreek')
SUB_HEADER = 'NON-INGREDIENT:SUB-HEADER'


def load_masters(folder=MASTERS):
    """v3_14 (spec 4.1): phase5/masters_io_v15.load_masters: every row of a word kept across files (capital-letter
    variants in one file collapse to the most recipes), labels up to three, JUNK overrides, mapped/ first.
    not-main never read. T30 rows (HERBS.csv / SPICES.csv for coriander, fenugreek) as v3_12."""
    SAME_STRING.clear()
    m, t30 = MIO.load_masters(folder, run_key, TOK, T30_KEYS)
    SAME_STRING.update(t30)
    return m


def no_amount(ln):
    """v3_14 (spec 4.1.4): the loader read no quantity and no unit for the line."""
    return not str(ln.get('quantity') or '').strip() and not str(ln.get('unit') or '').strip()


# PO 26 Nov (#541, #579): every MIXED and/or line (override_case TO-CLASSIFY:MIXED in the and/or file) keeps its
# foods but gets the state unknown and a TO-CLASSIFY:MIXED row (the whole printed line). OR(AND) lines are not MIXED.
SEVERAL_CASE = 'TO-CLASSIFY:MIXED'
SEVERAL_LINES = set()


def load_step3(step3=STEP3, overrides=OVERRIDES):
    """Same reading as capture_v2.py load_step3(): printed line -> (phrases, relation, structure, header).
    Also fills SEVERAL_LINES (PO 26 Nov). Relation `OR(AND)` (PO 26 Nov): X or (Y + Z), read by its structure."""
    s3 = {}
    SEVERAL_LINES.clear()
    with open(step3, encoding='utf-8', newline='') as fh:
        for r in csv.DictReader(fh):
            if (r.get('override_case') or '') == SEVERAL_CASE: SEVERAL_LINES.add(ws(r['printed_line']))
            cols = sorted((k for k in r if k.startswith('phrase_')), key=lambda k: int(k.split('_')[1]))
            s3[ws(r['printed_line'])] = ([r[k] for k in cols if (r[k] or '').strip()], r['relation'],
                                         r.get('structure', ''), (r.get('header') or '').strip().lower() == 'yes')
    if overrides:
        with open(overrides, encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh):
                s3[ws(r['printed_line'])] = ([r[k] for k in ('phrase_1', 'phrase_2', 'phrase_3') if r[k]],
                                             r['relation'], r.get('structure', ''), False)
    return s3


def load_brand_decisions(path=BRAND_DECISIONS):
    """D15: product_key(whole) -> 'WHOLE' or 'FOOD'."""
    with open(path, encoding='utf-8', newline='') as fh:
        return {product_key(r['whole']): r['choice'] for r in csv.DictReader(fh)}



# ---------- delimiters ----------

def find_outside(text, ch):
    """Index of the first `ch` outside (), else -1."""
    depth = 0
    for i, c in enumerate(text):
        if c == '(': depth += 1
        elif c == ')': depth = max(0, depth - 1)
        elif c == ch and depth == 0: return i
    return -1


def is_amount_tok(tok, loader_words):
    k = key(tok)
    if NUM.match(tok) or k in loader_words or k in ('of', 'x'): return True             # point 4, capture_v2 phrase_of
    u = std_unit(re.sub(r'(?<=[a-z])\((e?s)\)', r'\1', tok, flags=re.I))            # loader's own unit form
    return bool(u) and ('~' + u) in loader_words                                        # (lines.py:96, :144)


# Test T13 (PO 20 Nov chat): no-salt qualifiers are taken out of a phrase that is not itself a master row and stored
# as a qualifier. PO list + spellings with `-`; sodium forms added by CC as "similar variants".
NO_SALT = re.compile(r'\b(?:no[- ]added[- ]salt|no[- ]salt(?:[- ]added)?(?![- ]substitute)|salt[- ]free|without[- ]salt|'
                     r'sodium[- ]free|no[- ]sodium)\b', re.I)
# T13 mined forms (PO 20 Nov: lists are examples; lists-20NOV2026/salt-qualifiers-mined.csv, measure_salt_mine.py):
# low / lower / reduced / less / zero + salt / sodium, salt-reduced, saltfree.
NO_SALT_MINED = re.compile(NO_SALT.pattern[:-3] + r'|(?:low|lower|reduced|less|zero)[- ](?:salt|sodium)|'
                           r'(?:salt|sodium)[- ]reduced|saltfree)\b', re.I)
# v3_14 O23 (spec 4.7, PO 6 + 12 Dec): the salt words printed back into `food` when not part of the matched master:
# the T13 forms (NO_SALT_MINED) and `unsalted` (the set o23_salt_food_v14.py measured).
SALT_O23 = re.compile(NO_SALT_MINED.pattern[:-3] + r'|unsalted)\b', re.I)


def o23_food(food, before, after, comma):
    """v3_14 O23: print salt qualifiers back into the food where they were printed. `before`: T13 cut at the front
    of the phrase, or a bracket / `;` clause (`1 stick of butter (unsalted)` -> `unsalted butter`); `after`: T13 cut
    behind the food; `comma`: a comma tail (JSON SSOT 2a: `Butter, unsalted`). A word already in the food is skipped."""
    def new(ws):
        out = []
        for w in ws:
            w = w.strip(' ,;-')
            if w and w.lower() not in food.lower() and w.lower() not in [x.lower() for x in out]: out.append(w)
        return out
    b, a, c = new(before), new(after), new(comma)
    if not (b or a or c): return food
    return ' '.join(b + [food] + a) + ''.join(', ' + w for w in c)


TITLE_SMALL = set(_WORDS['title_small'])   # SMALL-WORDS.csv (same set as build_to_classify.py historically)
# Title Case refuse-gate (early v3 / cursor_capture_v3; PO 4 Dec restore): leftovers allowed outside the match
PREP_OUTSIDE = {
    'chopped', 'minced', 'diced', 'sliced', 'divided', 'softened', 'melted', 'grated', 'optional', 'halved',
    'crushed', 'drained', 'shredded', 'beaten', 'cubed', 'peeled', 'crumbled', 'toasted', 'thawed', 'quartered',
    'packed', 'sifted', 'trimmed', 'rinsed', 'julienned', 'undrained', 'chilled', 'separated', 'mashed',
    'pitted', 'smashed', 'warmed', 'cold', 'torn', 'washed', 'split', 'whisked', 'pressed', 'undiluted', 'whole',
    'defrosted', 'unpeeled', 'scrubbed', 'garnish', 'cooled', 'cleaned', 'seeded', 'cored', 'deveined',
    'hulled', 'stemmed', 'snipped', 'blanched', 'shucked', 'husked', 'lukewarm', 'soft', 'soaked',
    'finely', 'thinly', 'roughly', 'coarsely', 'lightly', 'freshly'}
SIZE_OUTSIDE = {'small', 'medium', 'large', 'extra-large', 'extra large', 'big', 'jumbo', 'xlarge'}
FORM_OUTSIDE = {
    'organic', 'raw', 'heavy', 'light', 'pure', 'natural', 'smoked', 'extra', 'virgin',
    'unsweetened', 'sweetened', 'salted', 'unsalted', 'dried', 'fresh', 'frozen', 'ground',
    'whole', 'boneless', 'skinless'}
# Food-part leftovers on Title Case lines (not brand crumbs) — from TITLE-CASE-REFUSED over-fires
FOOD_PART_OUTSIDE = {
    'flour', 'stick', 'sticks', 'fillet', 'fillets', 'cutlet', 'cutlets', 'chips', 'chip',
    'steak', 'steaks', 'breast', 'breasts', 'thigh', 'thighs', 'wing', 'wings', 'juice',
    'oil', 'sauce', 'sugar', 'syrup', 'paste', 'powder', 'milk', 'cream', 'butter', 'cheese',
    'tomato', 'tomatoes', 'pepper', 'peppers', 'onion', 'onions', 'salt', 'peppercorns',
    'whipping', 'granulated', 'powdered', 'confectioners', 'brown', 'caster', 'molasses',
    'raising', 'purpose', 'self', 'all', 'semi-sweet', 'semisweet', 'dark', 'white', 'milk',
    'extra-virgin', 'extravirgin'}
OK_OUTSIDE = PREP_OUTSIDE | SIZE_OUTSIDE | FORM_OUTSIDE | FOOD_PART_OUTSIDE | TITLE_SMALL | QUAL_37


def title_case(s):
    """Every word that starts with a letter, other than TITLE_SMALL, starts with a capital (build_to_classify.py
    all_caps(); PO 19 Nov: a Title Case string is a named product)."""
    words = [w for w in s.split() if w[:1].isalpha() and w.lower() not in TITLE_SMALL]
    return bool(words) and all(w[0].isupper() for w in words)


def ok_outside_food(tok):
    """True when a leftover token may sit outside the master run on a Title Case line (PO 4 Dec refuse-gate)."""
    k = key(tok).strip('.,')
    if not k or k in OK_OUTSIDE:
        return True
    if re.match(r'^[a-z]*\d+[a-z0-9]*$', k):  # SKU crumbs No18, 80/20
        return True
    return False


# Title Case refuse variants. Ship/isolate: 'off' = 6e behaviour (gate was not in 6e).
# off | current | single_token | single_or_brandish
_TC_VARIANT = 'off'


def _tc_brandish(tok):
    """Leftover token looks like a brand crumb (not a master food word, not ok_outside)."""
    k = key(tok).strip('.,')
    if not k or ok_outside_food(tok):
        return False
    if k in T25_M:
        return False
    if tok.isupper() and len(k) > 2:
        return True
    if re.search(r"[®™']", tok) or re.search(r'\d', tok):
        return True
    if tok[:1].isupper() and k not in T25_M:
        return True
    return False


def tc_should_refuse(sub, i, L, note, odd):
    """Whether to refuse a Title Case short-master hit. Variant from _TC_VARIANT."""
    v = _TC_VARIANT
    if v == 'off' or note == 'brand D15 FOOD':
        return False
    words = [w for w in sub if re.search(r'[A-Za-z]', w)]
    title = len(words) >= 2 and all(w[0].isupper() for w in words if key(w) not in TITLE_SMALL)
    if not title:
        return False
    if not odd and not any(t == '&' for t in sub):
        return False
    if v == 'current':
        return True
    if v == 'single_token':
        return L == 1
    if v == 'single_or_brandish':
        return L == 1 or any(_tc_brandish(w) for w in odd)
    return True


# test T14 (PO 20 Nov): usage / substitution tails; optional `also` / `can` / `or` / `you can` before the marker;
# `substitute` only when words follow it (`liquid egg substitute` is the product)
FOR_TAIL = re.compile(r'\s+(?:(?:also|can|or|you can)\s+)?(?:for|plus more|plus|sub in|sub with|substitute(?=\s+\w)|'
                      r'i use|including|if using|alternatively|drained well|preferably|preferrably|can be|to garnish|aka)\b', re.I)
FOR_TAIL_T20 = re.compile(FOR_TAIL.pattern.replace('i use|', 'i use|i used|you can|to cover|to roll|to spread|'), re.I)
T21_MARKERS = (r'to (?:grease|fry|make|brush|coat|roast|dip|sprinkle|cook|mix|dust|soak|saut[eé]|top|toast|rub|shallow|'
               r'thin|brown|squeeze|dot|sweeten|drizzle|flavou?r|pickle|serve|work|melt|help|bread|poach|whisk|activate|'
               r'balance|taste)|use|can (?:sub|replace|swap|also)|you could|if (?:you|not|making|needed)|'
               r'i (?:like|prefer|have|take|love|had|keep|also)|we (?:used|use|love)|sub(?!\s+(?:rolls?|buns?|sandwich))|'
               r'depending on|see notes?|which is|as needed|approx(?:imately)?|ideally|mixed with|dissolved in|'
               r'beaten with|made with|soaked in|reserved from|packed in|\S+\s+removed')
FOR_TAIL_T21 = re.compile(FOR_TAIL_T20.pattern.replace('i use|', 'i use|' + T21_MARKERS + '|'), re.I)
# test T26 (PO 21 Nov: "you... use... (verb that is not food)... your..."; examples): markers counted in the R9 lists
# (TO-CLASSIFY, JUNK, no-hit food strings): `your prepared chili oil`, `neutral oil like vegetable oil`, `penne I’m using`,
# `brioche is my preference`, `Fresh lime works in a pinch`, `any kind will work`, `also known as`, `if desired`.
T26_MARKERS = (r"you\b|your|i['’]m|i am|my|our|like|works|will work|would work|also known as|"
               r"is (?:a|an|the|my|our|best|great|optional|available|fine|ok)|available|if|whatever|whichever|"
               r"any (?:kind|type|variety|colou?r|brand)")
FOR_TAIL_T26_V3_12 = re.compile(FOR_TAIL_T21.pattern.replace('i use|', 'i use|' + T26_MARKERS + '|'), re.I)


def for_tail_from_connectors():
    """v3_14 (spec 4.4.2, #617): the T26 tail pattern from the CONNECTORS.csv kind=for-tail rows (60 rows), with the
    v3_12 head (optional also / can / or / you can). 11 Dec compare (for_tail_compare_v14.py): cut position equal to
    the v3_12 FOR_TAIL_T26 on 3,070,915 printed lines."""
    from phase5.helper_lists import CONNECTORS_CSV, _alt_fragment, _is_regex_row, read_rows
    arms = []
    for r in read_rows(CONNECTORS_CSV):
        if (r.get('kind') or '').strip() != 'for-tail':
            continue
        arm = _alt_fragment(r.get('text'), _is_regex_row(r))
        if arm:
            arms.append(arm)
    p = FOR_TAIL_T21.pattern
    return re.compile(p[:p.index('(?:for|')] + '(?:' + '|'.join(arms) + r')\b', re.I)


FOR_TAIL_T26 = for_tail_from_connectors()                              # v3_14: CONNECTORS.csv for-tail rows
def lead_t26_from_connectors():
    """v3_14 (spec 4.4.1, fix round 12 Dec): T26 lead words from CONNECTORS.csv kind=lead-t26. The 5 rows equal the
    v3_12 code set {'your', 'use', 'using', 'my', 'our'} (test)."""
    from phase5.helper_lists import connector_texts
    words = {t.lower() for t, _ in connector_texts(kinds=frozenset({'lead-t26'})).get('lead-t26', ())}
    if not words:
        raise ValueError('CONNECTORS.csv: no kind=lead-t26 rows')
    return words


LEAD_T26 = lead_t26_from_connectors()                                  # T26: removed at the start (`Use tuna stored in oil`)
# test T21 (PO 20 Nov: the PO lists are examples; markers mined from the unknown lines of run-20NOV6-ALL, words after a
# master food: lists-20NOV2026/tail-markers-mined.csv, tail_marker_mine.py). Not: `or` (and/or step), `from`
# (`juice from 1 lime`), `in syrup` (PO: syrup = SUGAR).
# test T20 (PO 20 Nov chat: "you can ... I used ... to cover ... to roll ... to spread ..."); `ready to roll` kept
DASH_SEP = re.compile(r'(\S*)(\s+[-–—]\s*|(?<=\w)[-–—]\s+)(\S*)')   # T14 dash; a hyphen inside a word is not one
STAR_EDGE = re.compile(r'(?<!\w)\*+|\*+(?!\w)')   # T15: `*` at a word edge only (`m*lk` = milk, PO 20 Nov)
# T12 / T22 / T25: lead words/phrases from file (not volume/weight/length/quantity — those use STD_UNIT / T27).
MEASURE_WORDS = _CAP['lead']
MEASURE_WORDS_MINED = _CAP['lead']
MEASURE_WORDS_T25 = _CAP['lead']
MEASURE_PHRASES = _CAP['phrases']
MEASURE_PHRASES_T25 = list(_CAP['phrases'])


def _measure_phrase_len(toks):
    """Longest MEASURE_PHRASES match at the start of toks, or 0. Master-row guard (`grains of paradise`)."""
    kk = [key(t).strip('.') for t in toks[:4]]
    n = next((len(p) for p in sorted(MEASURE_PHRASES, key=len, reverse=True) if tuple(kk[:len(p)]) == p), 0)
    if not n:
        return 0
    sk = [key(t).strip('.-–:,*') for t in toks]
    if any(' '.join(x for x in sk[:m] if x) in T25_M for m in range(n + 1, len(toks) + 1)):
        return 0
    return n


def is_unit_word(tok, loader_words):
    """True when tok is a unit word (tsp, cup, g, …), not a bare number / of / x.

    Used so strip_amount stops once quantity→measurement is done; what follows is food.
    """
    if tok == ',' or is_number(tok):
        return False
    k = key(tok).rstrip('.')
    if k in ('of', 'x', '×'):
        return False
    if k in STD_UNIT:
        return True
    u = std_unit(re.sub(r'(?<=[a-z])\((e?s)\)', r'\1', tok, flags=re.I))
    if u and ('~' + u) in loader_words:
        return True
    # loader stored this as unit / alt_unit text (not the quantity digits)
    if k in loader_words and not NUM.match(tok):
        return True
    return False


def strip_amount(toks, loader_words):
    """P3: leading amount / unit tokens and commas between them removed. Test T10 (PO 19 Nov chat): a unit split in
    two words (`Tea spoon`, `table spoon`; their join is a loader unit, phase5/lines.py STD_UNIT) and `sprinkle of`
    (a measurement, item g) are amount words too.

    Flow is quantity → measurement → food. Once a real unit word has been taken, stop: do not run T12/T22/T25
    against the food. Those tests only fill a missing container word after a bare number (`4 scoops protein`)."""
    toks = list(toks)
    seen_amount = False   # saw a number / amount token
    seen_unit = False     # saw a unit word — food starts after this
    while toks:
        if toks[0] == ',':
            toks.pop(0)
            continue
        if is_amount_tok(toks[0], loader_words):
            if is_unit_word(toks[0], loader_words):
                seen_unit = True
            seen_amount = True
            toks.pop(0)
            continue
        if seen_unit:
            break                                                                         # food — do not strip further measures
        # Bare number already taken, no unit yet: optional container word(s) before the food (T12/T22/T25).
        if 'T12' in TESTS and seen_amount:
            n = _measure_phrase_len(toks)
            if n and len(toks) > n: del toks[:n]; continue
            if (key(toks[0]).rstrip('.') in MEASURE_WORDS or 'T22' in TESTS and key(toks[0]).rstrip('.') in
                    MEASURE_WORDS_MINED) and len(toks) > 1 and not (       # `4 Part baked rustic
                    key(toks[0]) in ('part', 'parts') and key(toks[1]) == 'baked'):            # bread roll` (PO 20 Nov)
                toks.pop(0); continue
        if 'T25' in TESTS and seen_amount:
            n = _measure_phrase_len(toks) or (1 if key(toks[0]).strip('.') in MEASURE_WORDS_T25 else 0)
            if n == 1 and key(toks[0]).strip('.') in MEASURE_WORDS_T25:
                sk = [key(t).strip('.-–:,*') for t in toks]
                if any(' '.join(x for x in sk[:m] if x) in T25_M for m in range(2, len(toks) + 1)):
                    n = 0
            if n and len(toks) > n: del toks[:n]; continue
        if 'T10' in TESTS and len(toks) > 1 and (key(toks[0]) + key(toks[1])) in STD_UNIT:
            del toks[:2]
            seen_unit = True
            seen_amount = True
            continue
        if 'T11' in TESTS and (GLUED.match(toks[0]) and GLUED.match(toks[0]).group(1).lower() in STD_UNIT
                               or key(toks[0]) in ('x', '×') or key(toks[0]).rstrip('.') in STD_UNIT):
            toks.pop(0)
            seen_unit = True
            seen_amount = True
            continue                                                         # test T11: `1 x 200g can`
        if 'T10' in TESTS and len(toks) > 1 and key(toks[0]) in ('sprinkle', 'sprinkles') and key(toks[1]) == 'of':
            del toks[:2]
            seen_unit = True
            seen_amount = True
            continue
        break
    return toks


GLUED = re.compile(r'^[\d½¼¾⅓⅔⅛⅜⅝⅞/.,\-–]+([a-zA-Z]+)\.?$')                      # `200g`, `500ml`


AMOUNT_DIGIT = re.compile(r'[\d½¼¾⅓⅔⅛⅜⅝⅞]')


def is_number(t):
    """A number token: NUM and at least one digit or fraction sign (v3_4, #580: NUM alone also matches a bare `,` or
    `-`, so T11 read `, can sub rice vinegar` as an amount)."""
    return bool(NUM.match(t)) and bool(AMOUNT_DIGIT.search(t))


def amount_unit(t):
    """T11 only: STD_UNIT or after-food counts (clove/piece/…). Not stick/cube (see second_measure_unit)."""
    return key(t).rstrip('.') in STD_UNIT or key(t) in COUNT_UNITS


def second_measure_unit(t):
    """two_amounts second measurement: UNITS.csv count (incl. stick) + lead measure words + STD_UNIT.

    Stick is on the unit master (kind=count, capture_strips=yes). two_amounts must see it; T11 must not use this set.
    """
    k = key(t)
    return (k.rstrip('.') in STD_UNIT or k in COUNT_ALL or k.rstrip('.') in MEASURE_WORDS
            or k in MEASURE_WORDS)


def not_junk(row):
    return not (row.get('file') == 'JUNK.csv' or str(row.get('classification') or '').upper().startswith('JUNK'))


def two_amounts(toks, M):
    """v3_4 (#580; PO 1 Dec: "1cup finely shredded low-moisture part-skim mozzarella cheese 1/4 cup grated Parmesan
    cheese - that is a capture error. there are 2 quantities, 2 measurements ... and two foods with NO AND/ OR ... has to
    go to UNCLEAR"; "FIX THE CODE ... THIS IS A SYSTEM"). On the food words (after the loader amount, before T11): a
    number (is_number; not the first word, not inside brackets), a range `7 to 8` allowed as in T11, then a unit
    (second_measure_unit — file count incl. stick, not T11's narrow set); the longest non-JUNK master run before the
    number ends on the word right before it; the words after the unit up to the next `,` `;` or a word ending in `.` `;`
    hold a non-JUNK master run with another key. -> (i, j): the second amount is toks[i..j]; or None."""
    depth = 0
    for i in range(len(toks) - 1):
        depth += toks[i].count('(') - toks[i].count(')')
        if i == 0 or depth > 0 or not is_number(toks[i]): continue
        j = i + 1
        if j + 1 < len(toks) and key(toks[j]) in ('to', '-', '–', 'or') and is_number(toks[j + 1]): j += 2
        if not (j < len(toks) - 1 and second_measure_unit(toks[j]) and not toks[j].endswith((',', '.', ';'))): continue
        seg = []
        for t in toks[j + 1:]:
            if t in (',', ';'): break
            seg.append(t.rstrip('.;'))
            if t.endswith(('.', ';')): break
        b = longest_run(toks[:i], M, ok=not_junk)
        a = longest_run(seg, M, ok=not_junk) if seg else None
        if b and b[0] + b[1] == i and a and run_key(toks[b[0]:i]) != run_key(seg[a[0]:a[0] + a[1]]): return i, j
    return None


def lead_amount(raw, ln):
    """The line starts with an amount: loader `quantity` set, or the first printed word holds a digit."""
    first = (clean_raw(raw or '').replace('▢', ' ').split() or [''])[0]
    return bool(str(ln.get('quantity') or '').strip()) or bool(AMOUNT_DIGIT.search(first))


def printed_quantity_start(raw, ln):
    """v3_14a (spec 4.1, Controller reviews 13 Dec 10:03 and 10:09): the printed line starts with a quantity when its
    first word holds a digit or fraction sign (lead_amount), or when that first word is a NUMBER-WORDS.csv word
    (helper_lists.number_word_map, the words column)."""
    if lead_amount(raw, ln): return True
    first = (clean_raw(raw or '').replace('▢', ' ').split() or [''])[0]
    w = first.lower().strip('.,;:!?()[]"\'*-–—')
    return bool(w) and w in number_word_map()[1]


SALT_PEPPER_LABELS = ('SPICES:SALT', 'SPICES:SPICY:PEPPER')                          # v3_14c (spec 4.1)
SP_TASTE = re.compile(r'\b(?:or\s+)?to\s+taste\b|\bas\s+needed\b', re.I)
SP_SPLIT = re.compile(r'\s*(?:\band\b|\bor\b|&|/|,|\+)\s*', re.I)
_SP_KEYS = {}


def salt_pepper_keys(M):
    """v3_14c (spec 4.1): run keys of the loaded masters whose row is a SPICES.csv row labelled SPICES:SALT or
    SPICES:SPICY:PEPPER (mapped/ first, as load_masters). No salt/pepper word list in code."""
    if id(M) not in _SP_KEYS:
        _SP_KEYS[id(M)] = frozenset(k for k, r in M.items() if r.get('file') == 'SPICES.csv'
                                    and str(r.get('classification') or '').upper().startswith(SALT_PEPPER_LABELS))
    return _SP_KEYS[id(M)]


def salt_pepper_line(text, M):
    """v3_14c (spec 4.1, PO 13 Dec 10:44): `to taste`, `or to taste`, `as needed` dropped; the rest split at and / or /
    & / `/` / `,` / `+`; every part, punctuation dropped, is a salt or pepper food (whole, or after its QUALIFIERS.csv
    words: `Freshly ground black pepper` -> `black pepper`)."""
    keys = salt_pepper_keys(M)
    text = re.sub(r'\([^()]*\)', ' ', text or '')                                       # v3_14c spec 9.1: (...) dropped
    parts = [TOK.findall(re.sub(r"[^\w\s'’-]", ' ', p)) for p in SP_SPLIT.split(SP_TASTE.sub(' ', text))]
    parts = [t for t in parts if run_key(t)]
    return bool(parts) and all(run_key(t) in keys or run_key(strip_qual_37_toks(t)) in keys for t in parts)


_SALT_KEYS = {}


def salt_keys(M):
    """v15 spec 14: the SPICES:SALT half of salt_pepper_keys (loaded SPICES.csv rows labelled SPICES:SALT)."""
    if id(M) not in _SALT_KEYS:
        _SALT_KEYS[id(M)] = frozenset(k for k in salt_pepper_keys(M)
                                      if str(M[k].get('classification') or '').upper().startswith('SPICES:SALT'))
    return _SALT_KEYS[id(M)]


def _piece_toks(p):
    """v15 spec 14: one comma piece as tokens, punctuation dropped (as salt_pepper_line)."""
    return TOK.findall(re.sub(r"[^\w\s'’-]", ' ', p or ''))


def qualifier_phrase(text, loader_words=()):
    """v15 spec 14: the piece, its amount stripped, is as a whole a QUALIFIERS.csv word or phrase (`no added salt`,
    `low fat`)."""
    t = clause_text(printed(strip_amount(TOK.findall(text or ''), loader_words)))
    return bool(t) and t in QUALIFIERS


def salt_comma_food(text, M):
    """v15 spec 14: the comma piece, `to taste` / `as needed` dropped (SP_TASTE), is a food-master row (food_master_keys),
    whole or after its QUALIFIERS.csv words (strip_qual_37_toks)."""
    toks = _piece_toks(SP_TASTE.sub(' ', text or ''))
    if not run_key(toks): return False
    keys = food_master_keys(M)
    return run_key(toks) in keys or run_key(strip_qual_37_toks(toks)) in keys


def salt_first_comma_list(text, M):
    """v15 spec 14 (heading gate): after the salt_pepper_line `to taste` / `as needed` drop and (...) drop, the line
    holds a comma and no and/or; the first piece is not a whole QUALIFIERS.csv phrase and is a SPICES:SALT food, whole or
    after QUALIFIERS.csv words; every later piece is a qualifier tail or a food-master row after QUALIFIERS.csv words."""
    text = re.sub(r'\([^()]*\)', ' ', text or '')
    if ',' not in text or CONN.search(text): return False
    pieces = [p.strip() for p in SP_TASTE.sub(' ', text).split(',')]
    pieces = [p for p in pieces if run_key(_piece_toks(p))]
    if len(pieces) < 2 or qualifier_phrase(pieces[0]): return False
    ft, sk = _piece_toks(pieces[0]), salt_keys(M)
    if not (run_key(ft) in sk or run_key(strip_qual_37_toks(ft)) in sk): return False
    return all(clause_role(p) in ('qualifier', 'yield') or salt_comma_food(p, M) for p in pieces[1:])


def glued_unit(t):
    """v3_14c (spec 12): a glued amount whose unit part is in STD_UNIT (`15kg`, `1.000kg`). `gr` stays out while its
    UNITS.csv capture_strips is empty."""
    m = GLUED.match(t or '')
    return bool(m) and m.group(1).lower() in STD_UNIT


def unit_after(toks, j):
    """v3_14c (spec 12): toks[j:] starts with a unit: second_measure_unit, or two tokens whose join is in STD_UNIT (T10:
    `tea`+`spoon`), or two tokens that are a loaded UNITS.csv phrase (MEASURE_PHRASES: `table spoon`, `soup spoon`)."""
    if j >= len(toks): return False
    if second_measure_unit(toks[j]): return True
    if j + 1 < len(toks):
        a, b = key(toks[j]).strip('.'), key(toks[j + 1]).strip('.')
        return (a + b) in STD_UNIT or (a, b) in MEASURE_PHRASES
    return False


def amount_after_food(text):
    """v3_14c (spec 4.1, PO 13 Dec 10:46): after the first word, a number token (is_number) followed by a unit word
    (second_measure_unit: UNITS.csv count words, lead measure words, STD_UNIT). `Cherry tomatoes 1 cup, halved`.
    Spec 12 (PO 13 Dec 15:13): the unit may also be a T10 join or a loaded two-word UNITS.csv phrase
    (`Baking powder 1 tea spoon`), and a glued STD_UNIT amount after the first word counts (`... Mix 15kg`)."""
    toks = [t for t in TOK.findall(text or '') if t not in ('(', ')', ',')]
    return any(is_number(toks[i]) and unit_after(toks, i + 1) or glued_unit(toks[i]) for i in range(1, len(toks)))


MID_LINE_NUM = re.compile(r'^[\d½¼¾⅓⅔⅛⅜⅝⅞][\d½¼¾⅓⅔⅛⅜⅝⅞/.,\-–⁄]*$')                    # v15 spec 11: shape, in code


def mid_line_quantity(raw):
    """v15 spec 11 (#626, PO 14 Dec 07:40): after the first printed word, a token (outer ( ) [ ] , ; : dropped) that
    is a digit or fraction sign run. Refuses the heading only; printed_quantity_start is unchanged. Same test as
    backlog-issues/626-mid-line-amount-heading/test_mid_line_heading.py mid_line_number."""
    toks = clean_raw(raw or '').replace('▢', ' ').split()
    return any(i > 0 and MID_LINE_NUM.match(t.strip('()[],;:')) for i, t in enumerate(toks))


APPROX_START = ('about', 'approx', 'approximately', 'around')                            # v3_14c spec 12 (PO 15:13)


def approx_quantity_start(raw):
    """v3_14c (spec 12): the first printed word is about / approx / approximately / around and the next printed word
    starts a quantity (printed_quantity_start on the rest, or a glued STD_UNIT amount). `About 24 sage leaves`.
    The word stays in the text; it is not a unit."""
    words = clean_raw(raw or '').replace('▢', ' ').split()
    if len(words) < 2 or words[0].lower().strip('.,:;') not in APPROX_START: return False
    rest = ' '.join(words[1:])
    return printed_quantity_start(rest, {}) or glued_unit(words[1].strip('.,;'))


NOT_FOOD_LABELS = ('NOT FOOD', 'NON-FOOD', 'NON-INGREDIENT')                         # v3_14c (spec 9.2), as
_FOOD_KEYS = {}                                                                          # masters_io_v15.master_foods


def food_master_keys(M):
    """v3_14c (spec 9.2): run keys of the loaded rows that are food masters: not JUNK (not_junk), not on
    masters_io_v15.NOT_FOOD_FILES (NON-INGREDIENT.csv, IGNORE.csv), not NON-FOOD.csv, label not NOT FOOD / NON-FOOD /
    NON-INGREDIENT."""
    if id(M) not in _FOOD_KEYS:
        _FOOD_KEYS[id(M)] = frozenset(
            k for k, r in M.items() if not_junk(r) and r.get('file') not in MIO.NOT_FOOD_FILES + ('NON-FOOD.csv',)
            and not str(r.get('classification') or '').upper().startswith(NOT_FOOD_LABELS))
    return _FOOD_KEYS[id(M)]


def count_after_food(text, M):
    """v3_14c (spec 9.2, PO 13 Dec 12:42 / 12:44; PO 1 Dec: a quantity is enough, the unit is optional): after the
    first word a printed count (is_number) stands; with every count and `x` dropped, the remaining words (punctuation
    dropped) are a current food-master row, whole or after their QUALIFIERS.csv words (strip_qual_37_toks, as
    salt_pepper_line). `onion 1`, `Eggs x 1`, `Egg Whole 1 medium` -> `egg`. No food word list in code."""
    toks = [t for t in TOK.findall(text or '') if t not in ('(', ')', ',')]
    if not any(is_number(t) for t in toks[1:]): return False
    rest = TOK.findall(re.sub(r"[^\w\s'’-]", ' ', printed([t for t in toks if not is_number(t) and key(t) not in ('x', '×')])))
    keys = food_master_keys(M)
    return bool(run_key(rest)) and (run_key(rest) in keys or run_key(strip_qual_37_toks(rest)) in keys)


# #619 (PO 14 Dec): CLOVE_WORDS reads UNITS.csv language=en, standard_unit=clove (clove, cloves). v3_14c spec 11.
CLOVE_WORDS = tuple(sorted({' '.join(r['word'].lower().split()) for r in _read_rows(_UNITS_CSV)
                            if r.get('language') == 'en' and r.get('standard_unit') == 'clove' and r.get('word')}))
if not CLOVE_WORDS:
    raise ValueError('#619: UNITS.csv has no language=en, standard_unit=clove row')


def spice_clove_after_amount(head, ln, M):
    """v3_14c (spec 11, PO 13 Dec 13:10-13:14): the loader stored an amount, its unit is not clove / cloves, and the
    food words left after that amount are only `clove` or `cloves`: that word is the SPICES.csv food and is not cut as
    a unit (`1/4 teaspoon cloves`, `1 tbsp cloves`, `1/4 teaspoon clove`). The stored unit stays. No rule for other
    UNITS.csv words that are also foods."""
    if not (str(ln.get('quantity') or '').strip() or str(ln.get('unit') or '').strip()): return False
    if key(ln.get('unit') or '').strip('.') in CLOVE_WORDS: return False
    words = [key(t).strip('.,*') for t in head if t != ',']
    return len(words) == 1 and words[0] in CLOVE_WORDS and (M.get(words[0]) or {}).get('file') == 'SPICES.csv'


def count_split(text):
    """v3_14c (spec 11, PO 13 Dec 13:28): for a count-after-food line (count_after_food true, stored quantity empty):
    -> (printed count, text without the counts and `x`). Every count after the first word, as count_after_food drops
    them, joined by a space (`onion 1` -> ('1', 'onion'); `Onion 1-2` -> ('1-2', 'Onion'); `Eggs x 2` -> ('2', 'Eggs'))."""
    toks = TOK.findall(text or '')
    cnt = [t for i, t in enumerate(toks) if i and is_number(t)]
    rest = [t for i, t in enumerate(toks) if not (i and is_number(t)) and key(t) not in ('x', '×')]
    return ' '.join(cnt), printed(rest)


def drop_after_food_amount(toks, rec=None):
    """Test T11: after the food, a number followed by a loader unit word (phase5/lines.py STD_UNIT) or by
    `clove(s)`-style count words the loader stores as units is removed when the loader stored no amount
    (`Garlic 2 cloves` -> `Garlic`). Only when the number is not the first word. v3_4: the number holds a digit
    (is_number)."""
    unit = amount_unit
    for i in range(1, len(toks) - 1):
        if not is_number(toks[i]): continue
        j = i + 1
        if j + 1 < len(toks) and key(toks[j]) in ('to', '-', '–', 'or') and is_number(toks[j + 1]): j += 2   # range
        if j < len(toks) and unit(toks[j]):                                               # `garlic 7 to 8 cloves`
            if rec is not None: rec.append((' '.join(toks[i:j]), toks[j].rstrip('.,')))   # T11q: amount kept
            return [t for t in toks[:i] if t not in ('-', '–', '—')] + toks[j + 1:]
    return toks


T27_UNITS = _CAP['trail']   # v3_9: capture_strips rows (incl. quantity uni/nos/x)


def drop_trailing_amount(toks):
    """Test T27 (PO 21 Nov: "how can the script remove */* uni and * uni and all of the other measurements THAT ARE
    CLEAR IN THE STRINGS"): an amount at the END of the phrase is removed: number + unit / measure word (`Lemon 1/2
    uni`, `Garlic 2 cloves`), a number glued to a unit (`Penne 250g`), or a final bare number. `%` is kept (`Sour Cream
    14%`, `1% fat milk`: nutrition words). Only when words remain before it."""
    unit = lambda t: (key(t).rstrip('.') in STD_UNIT or key(t).rstrip('.') in T27_UNITS
                      or key(t) in T27_UNITS or key(t) in COUNT_UNITS or key(t).rstrip('.') in MEASURE_WORDS)
    t = list(toks)
    while t and t[-1] in (',', '-', '–'): t.pop()
    if len(t) > 2 and NUM.match(t[-2]) and unit(t[-1]): t = t[:-2]
    elif len(t) > 1 and GLUED.match(t[-1]) and GLUED.match(t[-1]).group(1).lower() in STD_UNIT: t = t[:-1]
    elif len(t) > 1 and NUM.match(t[-1]) and '%' not in t[-1]: t = t[:-1]
    else: return toks
    while t and t[-1] in (',', '-', '–', 'x', '×'): t.pop()
    return t or toks


def drop_after_food_unit(toks):
    """Test T10 (item c): after the loader's amount is removed from after the food, a split unit left there
    (`Butter - 1 tea spoon` -> `Butter - tea spoon`) is removed too."""
    for i in range(len(toks) - 1):
        if (key(toks[i]) + key(toks[i + 1])) in STD_UNIT: return [t for t in toks[:i] if t not in ('-', '–', '—')] + toks[i + 2:]
    return toks


def clause_role(text):
    """P5, one test for comma tails, `;` clauses and () clauses: 'yield' | 'qualifier' | 'ignore'."""
    t = clause_text(text)
    if not t: return 'ignore'
    if t in YIELD: return 'yield'
    if t in QUALIFIERS: return 'qualifier'
    bits = [b for b in OR_SPLIT.split(t) if b]
    return 'ignore'


def or_options(text):
    """P1: `fresh or frozen` / `Fresh Or Canned` -> ['fresh', 'frozen'] when the () is an or-list of closed-list
    words, else None."""
    t = clause_text(text)
    if not re.search(r'\bor\b|/', t): return None
    bits = [b for b in OR_SPLIT.split(ws(text).strip(' .;:,')) if b]
    return bits if len(bits) > 1 and all(clause_text(b) in QUALIFIERS for b in bits) else None


def colon_pick(raw, ctx, loader_words):
    """L4 (§9.3 granular rules 1-6). -> ('span', text) or ('none', no_food_reason)."""
    i = find_outside(raw, ':')
    if i < 0: return 'span', raw
    a, b = raw[:i].strip(), raw[i + 1:].strip()
    if not a: return 'span', b
    al = clause_text(a)
    if al in META_LABELS or STEP_LABEL.match(al): return 'none', 'metadata'
    if al in ROLE_LABELS or HEADING.match(al): return ('span', b) if b else ('none', 'heading')
    if all(is_amount_tok(t, loader_words) or key(t) == 'each' for t in TOK.findall(a)): return 'span', b
    if not b: return 'span', a
    b_toks = strip_amount(TOK.findall(BRACKET.sub(' ', b)), loader_words)
    if b_toks and key(b_toks[0]) in ('juice', 'zest', 'rind', 'peel') and longest_run(TOK.findall(a), ctx.M):
        return 'span', a + ', ' + b_toks[0]
    if not b_toks or not longest_run(b_toks, ctx.M):
        rest = printed(b_toks)
        return 'span', a + (', ' + rest if rest else '')
    return 'span', b


def strip_such_as(text):
    """Drop example lists: (such as …) and trailing such as … (PO: already rule; was only in comma_split)."""
    text = SUCH_AS_PAREN.sub(' ', text or '')
    text = SUCH_AS_TAIL.sub('', text)
    return ws(text)


def comma_split(text, loader_words, M, first_qual=True):
    """P4: `, such as` dropped, cut-adjective commas kept; the food part is the first part with a master run.
    v15 spec 14: a first part that is as a whole a QUALIFIERS.csv phrase is a qualifier tail; the food is the next part
    (not on Stage 3 arms: first_qual=False). -> (head, tails)."""
    text = strip_such_as(text)
    segs = [s.strip() for s in text.split(',')]
    parts, i = [segs[0]], 1
    while i < len(segs):                                                   # cut-adjective / qualifier commas join
        words = [w for w in parts[-1].split(', ')[-1].split() if not is_amount_tok(w, loader_words)]
        # boneless, skinless … and organic, unbleached … (QUALIFIERS.csv) stay with the food
        if words and all(key(w) in CUT_ADJ or key(w) in QUALIFIERS for w in words) and segs[i]:
            parts[-1] += ', ' + segs[i]
        else:
            parts.append(segs[i])
        i += 1
    parts = [p for p in parts if p]
    if not parts: return '', []
    if 'T3' in TESTS and len(parts) > 1 and not longest_run(strip_amount(TOK.findall(parts[0]), loader_words), M) \
            and longest_run(strip_amount(TOK.findall(parts[0] + ' ' + parts[1]), loader_words), M):     # test T3
        return parts[0] + ', ' + parts[1], parts[2:]
    if first_qual and len(parts) > 1 and qualifier_phrase(parts[0], loader_words):      # v15 spec 14: `no added salt,
        q = printed(strip_amount(TOK.findall(parts[0]), loader_words))                   # chopped tomatoes`: the phrase,
        return parts[1], [q] + parts[2:]                                                 # amount stripped, is a tail
    return parts[0], parts[1:]


# ---------- food ----------

def longest_run(toks, M, tally=None, phrase='', ok=None):
    """-> (start, length) of the longest run that is a master row (ok(row) true), or None. Ties -> nearer the end."""
    keys = [key(t) for t in toks]
    n = len(toks)
    for L in range(n, 0, -1):
        hits = []
        for i in range(n - L + 1):
            if not (keys[i] and keys[i + L - 1]): continue
            k = ' '.join(x for x in keys[i:i + L] if x)
            if k in M and (ok is None or ok(M[k])): hits.append(i)
        if hits:
            if len(hits) > 1 and 'T23' in TESTS and len({' '.join(x for x in keys[h:h + L] if x) for h in hits}) == 1:
                hits = hits[-1:]                                                         # test T23: the same food
                                                                                         # twice is not a tie
            if len(hits) > 1 and tally is not None: tally.ties[phrase] += 1
            global LAST_HITS; LAST_HITS = [(h, L) for h in hits]
            return hits[-1], L, len(hits)
    return None



def match_food(toks, ctx):
    """P7. -> (food tokens, master row or None, run (start, length) in toks or None, note)."""
    M, t = ctx.M, ctx.t
    phrase = printed(toks)
    if run_key(toks) in M: return toks, M[run_key(toks)], (0, len(toks)), ''              # a) whole phrase
    start, note = 0, ''
    sb = split_brand(phrase)                                                             # b) ® / ™
    if sb:
        whole, after = sb
        dec = ctx.dec.get(product_key(whole))
        if dec == 'WHOLE' and 'T1' in TESTS and product_key(whole) in ctx.junkcheck:   # test T1
            t.brand[('D15 WHOLE, JUNK-CHECK row (T1)', phrase, phrase)] += 1
            return toks, ctx.junkcheck[product_key(whole)], (0, len(toks)), 'brand'
        if dec == 'WHOLE':
            # PO 4 Dec: WHOLE = keep full ® string and match it on masters (usually JUNK), not empty-master park
            # PO 9 Dec #610: no product row → JUNK-BRANDS brand prefix still counts as JUNK (not plain-food strip)
            pk = product_key(whole)
            row = ctx.by_product.get(pk) or M.get(run_key(toks)) or M.get(run_key(TOK.findall(whole)))
            if row:
                t.brand[('D15 WHOLE', phrase, row.get('food') or phrase)] += 1
                return toks, row, (0, len(toks)), 'brand'
            hit = junk_brand_match(pk, getattr(ctx, 'junk_brands', ()) or ())
            if hit:
                row = junk_brands_row(whole)
                t.brand[('D15 WHOLE, JUNK-BRANDS', phrase, hit)] += 1
                return toks, row, (0, len(toks)), 'brand'
            t.brand[('D15 WHOLE, no master', phrase, phrase)] += 1
            return toks, None, None, 'brand'
        a = TOK.findall(after)
        start, note = (len(toks) - len(a), 'brand') if a and toks[-len(a):] == a else (start, note)
        if not a:                                                                        # mark on the food itself
            toks, start, note = TOK.findall(whole), 0, 'brand'                          # (`Broccolini®` -> `Broccolini`)
            if run_key(toks) in M:
                t.brand[(note, phrase, printed(toks))] += 1
                return toks, M[run_key(toks)], (0, len(toks)), note
        if dec == 'FOOD': note = 'brand D15 FOOD'
    sub = toks[start:]
    if not sub: return toks, None, None, note
    run = longest_run(sub, M, t, printed(sub))                                           # c) point 10
    if run is None:                                                                      # point 13
        if note: t.brand[(note + ', no master', phrase, '')] += 1
        return toks, None, None, note
    i, L, n_hits = run
    if n_hits > 1 and 'T10' in TESTS:                                                    # test T10, items e / f
        keep = [h for h, _ in LAST_HITS if run_key(sub[h:h + L]) not in IGNORE_IN_TIES.get(M[run_key(sub[h:h + L])]['file'], ())
                and run_key(sub[h:h + L]) not in IGNORE_IN_TIES_ANY_FILE]
        if len(keep) == 1: i, n_hits, note = keep[0], 1, note or 'tie, ignore word dropped (T10)'
    if n_hits > 1 and 'T19' in TESTS:                                                    # test T19 (PO 20 Nov: "ignore
        drop = ('NON-INGREDIENT.csv', 'IGNORE.csv') if 'T19b' in TESTS else ('NON-INGREDIENT.csv',)   # T19b (21 Nov:
        keep = [h for h, _ in LAST_HITS if M[run_key(sub[h:h + L])]['file'] not in drop]   # `cubes` IGNORE row tied
                                                                                            # `watermelon cubes`, -1,925)   # anything in
        if len(keep) == 1: i, n_hits, note = keep[0], 1, note or 'tie, NON-INGREDIENT dropped (T19)'   # NON-INGREDIENT")
    if n_hits > 1:                                                                       # strip / ALCOHOL / JUNK / IGNORE
        cleared = match_after_qual_strip(sub, M, start, phrase, t, note)
        if cleared is not None:
            return cleared
        alcohol = match_after_alcohol_tie(sub, M, start, phrase, t, note)
        if alcohol is not None:
            return alcohol
        junk = match_after_junk_tie(sub, M, start, phrase, t, note)
        if junk is not None:
            return junk
        ignore = match_after_ignore_tie(sub, M, start, phrase, t, note)
        if ignore is not None:
            return ignore
        return toks, None, None, 'tie'
    food_toks = sub[i:i + L]
    # PO 4 Dec: Title Case refuse-gate — do not take a short master when leftovers look like brand crumbs
    words = [w for w in sub if re.search(r'[A-Za-z]', w)]
    title = len(words) >= 2 and all(w[0].isupper() for w in words if key(w) not in TITLE_SMALL)
    if title and note != 'brand D15 FOOD':
        used = set(range(i, i + L))
        odd = [w for j, w in enumerate(sub) if j not in used and key(w) and not ok_outside_food(w)]
        if tc_should_refuse(sub, i, L, note, odd):
            hint = printed(food_toks)
            t.brand[('Title Case short master refused', phrase, hint)] += 1
            ctx.title_case_refused.append((ctx.t.raw, phrase, hint))
            return toks, None, None, 'named'
    if note: t.brand[(note, phrase, printed(food_toks))] += 1
    return food_toks, M[run_key(food_toks)], (start + i, L), note


def strip_qual_37_toks(toks):
    """Drop QUAL_37 list words from toks (tie rematch; same vocab as food_no_quals / T37)."""
    keys = [key(t).strip('.,') for t in toks]
    drop, i = set(), 0
    while i < len(toks):
        n = next((n for n in range(QUAL_37_MAX, 0, -1) if i + n <= len(toks)
                  and not (drop & set(range(i, i + n)))
                  and ' '.join(keys[i:i + n]) in QUAL_37), 0)
        if n:
            drop |= set(range(i, i + n)); i += n
        else:
            i += 1
    return [t for i, t in enumerate(toks) if i not in drop]


def find_run_in(toks, food_toks):
    """First start index of food_toks (by run_key) in toks, or None."""
    if not food_toks:
        return None
    L, want = len(food_toks), run_key(food_toks)
    for i in range(0, len(toks) - L + 1):
        if run_key(toks[i:i + L]) == want:
            return i
    return None


def match_after_qual_strip(sub, M, start, phrase, t, note):
    """On a longest-run tie: strip QUAL_37, rematch; if one master wins, return that match (PO 3 Dec).

    Saves/restores LAST_HITS: the rematch calls longest_run and must not leave a single-hit LAST_HITS when
    this returns None (else propose_option_b / alcohol-tie see a fake one-candidate 'tie')."""
    global LAST_HITS
    stripped = strip_qual_37_toks(sub)
    if not stripped or stripped == list(sub):
        return None
    saved = list(LAST_HITS)
    run_s = longest_run(stripped, M, None, printed(stripped))
    if run_s is None or run_s[2] != 1:
        LAST_HITS = saved
        return None
    i_s, L_s, n_s = run_s
    food_toks = stripped[i_s:i_s + L_s]
    j = find_run_in(sub, food_toks)
    if j is None or run_key(food_toks) not in M:
        LAST_HITS = saved
        return None
    note2 = (note + '; ' if note else '') + 'tie, QUAL_37 stripped'
    t.brand[(note2, phrase, printed(food_toks))] += 1
    return food_toks, M[run_key(food_toks)], (start + j, len(food_toks)), note2


def _is_alcohol_row(row):
    cl = (row.get('classification') or '').upper()
    fn = (row.get('file') or '').upper()
    return cl.startswith('ALCOHOL') or fn.startswith('ALCOHOL')


def _is_junk_row(row):
    cl = (row.get('classification') or '').upper()
    fn = (row.get('file') or '').upper()
    return cl.startswith('JUNK') or fn.startswith('JUNK')


def _is_ignore_row(row):
    cl = (row.get('classification') or '').upper()
    fn = (row.get('file') or '').upper()
    return cl.startswith('IGNORE') or fn.startswith('IGNORE')


def combined_tie_span(sub):
    """Contiguous token span covering all LAST_HITS, or None if gapped."""
    if not LAST_HITS:
        return None
    pos = sorted({x for h, L in LAST_HITS for x in range(h, h + L)})
    if not pos or pos != list(range(pos[0], pos[-1] + 1)):
        return None
    return sub[pos[0]:pos[-1] + 1], pos[0], len(pos)


def _match_after_all_class_tie(sub, M, start, phrase, t, note, pred, classification, file_name, label):
    """All tied candidates match pred → food = master_food = combined span, that classification."""
    if not LAST_HITS:
        return None
    rows = []
    for h, L in LAST_HITS:
        k = run_key(sub[h:h + L])
        if k not in M:
            return None
        rows.append(M[k])
    if not rows or not all(pred(r) for r in rows):
        return None
    span = combined_tie_span(sub)
    if span is None:
        return None
    food_toks, j, L = span
    syn = {
        'food': printed(food_toks),
        'classification': classification,
        'classification_2': '',
        'file': file_name,
    }
    note2 = (note + '; ' if note else '') + 'tie, all ' + label
    t.brand[(note2, phrase, syn['food'])] += 1
    return food_toks, syn, (start + j, L), note2


def match_after_alcohol_tie(sub, M, start, phrase, t, note):
    """All tied candidates ALCOHOL*: food = master_food = combined span, class ALCOHOL (PO 3 Dec)."""
    return _match_after_all_class_tie(
        sub, M, start, phrase, t, note, _is_alcohol_row, 'ALCOHOL', 'ALCOHOL.csv', 'ALCOHOL')


def match_after_junk_tie(sub, M, start, phrase, t, note):
    """All tied candidates JUNK*: food = master_food = combined span, class JUNK (PO 3 Dec)."""
    return _match_after_all_class_tie(
        sub, M, start, phrase, t, note, _is_junk_row, 'JUNK', 'JUNK.csv', 'JUNK')


def match_after_ignore_tie(sub, M, start, phrase, t, note):
    """All tied candidates IGNORE*: food = master_food = combined span, class IGNORE (PO 3 Dec)."""
    return _match_after_all_class_tie(
        sub, M, start, phrase, t, note, _is_ignore_row, 'IGNORE', 'IGNORE.csv', 'IGNORE')


def list_words(toks, run):
    """T37: [(positions, printed words)] of QUAL_37 hits outside the matched run, left-to-right, longest first."""
    used, keys, out, i = set(range(run[0], run[0] + run[1])), [key(t).strip('.,') for t in toks], [], 0
    while i < len(toks):
        n = next((n for n in range(QUAL_37_MAX, 0, -1) if i + n <= len(toks) and not used & set(range(i, i + n))
                  and ' '.join(keys[i:i + n]) in QUAL_37), 0)
        if n:
            out.append((list(range(i, i + n)), ' '.join(t.strip('.,') for t in toks[i:i + n])))
            used |= set(range(i, i + n))
        i += n or 1
    return out


def leftover_qualifiers(toks, used, tally, food):
    """Words outside the food run are not qualifiers (§9.1 in-name row, point 12); counted for point 10."""
    for j, w in enumerate(toks):
        if j not in used and w != ',': tally.leftover[(food, w)] += 1
    return []


def yield_master(food_toks, part, M, tally):
    """P8: master row `<fruit> <part>`, singular form tried first (§18.1 plural note)."""
    f = run_key(food_toks)
    cands = ([f[:-1]] if f.endswith('s') else []) + ([f[:-2]] if f.endswith('es') else []) + [f]
    for c in cands:
        if c and (c + ' ' + part) in M: return M[c + ' ' + part]
    tally.part_no_row[f + ' ' + part] += 1
    return None


def take_clause(c, quals, ctx, part):
    """P5 on one clause; -> part (yield) found so far."""
    r = clause_role(c)
    if r == 'yield': part = part or YIELD[clause_text(c)]
    if r in ('yield', 'qualifier'): quals.append(ws(c).strip(' .;:'))
    elif clause_text(c): ctx.t.ignored[clause_text(c)] += 1
    return part


def unit_tok_match(tok, u, stored):
    """v3_14a (spec 4.3): tok is the loader's stored unit. With a UNITS.csv standard `u`, the standards are compared
    (v8 10.23). With no standard (F1 revert, PO 13 Dec 09:28), the printed word is compared with the stored word itself,
    same `(s)` form; no standard is invented."""
    t = re.sub(r'(?<=[a-z])\((e?s)\)', r'\1', tok, flags=re.I)
    if u: return std_unit(t) == u
    sk = key(re.sub(r'(?<=[a-z])\((e?s)\)', r'\1', stored or '', flags=re.I)).strip('.')
    return bool(sk) and ' ' not in sk and key(t).strip('.') == sk


def drop_loader_amount(toks, ln):
    """v8 10.23: the loader's quantity and unit are removed where they stand: printed after the food
    (`Garlic – 1 clove`, `Salt- ½ tsp`), or the unit word after a size word (`2 large cloves garlic`,
    `4 salmon fillets`); the unit is compared in the loader's std_unit() form; a one-word phrase is kept.
    v3_14a (spec 4.3): a stored unit with no UNITS.csv standard is compared as the stored word (unit_tok_match)."""
    q, stored = (ln.get('quantity') or '').split(), (ln.get('unit') or '').strip()
    u = std_unit(stored)
    has_u = bool(stored)                                                                # v3_14a: was bool(u)
    rt = (ln.get('raw') or '').split()
    if q and rt[:len(q)] == q:                                                          # amount printed first:
        nxt = rt[len(q)] if len(rt) > len(q) else ''
        unit_next = has_u and unit_tok_match(nxt, u, stored)
        if has_u and not unit_next and len(toks) > 1:                                   # its unit word may still sit
            for i, t in enumerate(toks):                                                # after a size word
                if t != ',' and unit_tok_match(t, u, stored):
                    return toks[:i] + toks[i + 1:]                                      # (`large cloves garlic`)
        return toks
    if not q: return toks
    for i in range(len(toks) - len(q) + 1):
        if toks[i:i + len(q)] != q: continue
        j = i + len(q)
        if has_u and j < len(toks) and unit_tok_match(toks[j], u, stored): j += 1
        if i > 0: return [t for t in toks[:i] if t not in ('-', '–', '—')] + toks[j:]
    return toks


def strip_quantity(toks, loader_words):
    """v3_14a (spec 4.2): leading amount tokens removed up to the first unit word; the unit word stays."""
    toks = list(toks)
    while toks and (toks[0] == ',' or is_amount_tok(toks[0], loader_words) and not is_unit_word(toks[0], loader_words)):
        toks.pop(0)
    return toks


def garlic_clove_line(toks, ln):
    """v3_14a (spec 4.2.3, named exception): printed `garlic` with `clove(s)`, or a stored unit clove/cloves, keeps
    food `garlic`, unit cloves. The VEGGIES.csv row `garlic cloves` does not win this line."""
    kk = {key(t).strip('.,') for t in toks}
    return 'garlic' in kk and bool(kk & {'clove', 'cloves'} or
                                   key(ln.get('unit') or '').strip('.') in ('clove', 'cloves'))


def keep_unit_food(full, cut, ln, loader_words, M):
    """v3_14a (spec 4.2, PO 13 Dec 08:26): a unit comes only when that word is not part of the master food.
    `full` = the phrase with only the quantity removed (the unit word still in it); `cut` = the v14 tokens after the
    unit cut. Returns the master run key to keep (and `full` is then read), or None (the cut stands).
    The word must be the stored unit or the last word before a comma; the master run on `full` must cover it and be
    longer than the master run on the cut food. Garlic + clove(s) is the named exception. No general unit rule."""
    if full == cut or garlic_clove_line(full, ln): return None
    head = full[:full.index(',')] if ',' in full else full
    chead = cut[:cut.index(',')] if ',' in cut else cut
    if not head: return None
    stored = (ln.get('unit') or '').strip()
    u = std_unit(stored)
    marks = {len(head) - 1} | {i for i, t in enumerate(head) if stored and unit_tok_match(t, u, stored)}
    r = longest_run(head, M)
    if r is None: return None
    i, L, _ = r
    if not any(i <= m < i + L for m in marks): return None
    rc = longest_run(chead, M) if chead else None
    if rc is not None and rc[1] >= L: return None
    k = run_key(head[i:i + L])
    ck = [key(t) for t in chead]
    if any(' '.join(x for x in ck[a:a + L] if x) == k for a in range(len(ck) - L + 1)): return None
    return k


def holds_run(toks, k):
    """v3_14a: the kept master run key is still a run of toks."""
    if not k: return True
    kk = [key(t) for t in toks]
    return any(run_key(toks[a:b]) == k for a in range(len(kk)) for b in range(a + 1, len(kk) + 1))


def salt_in_master_row(toks, words, M):
    """T13 (PO 20 Nov): True when the salt words sit inside a master row longer than them in this phrase."""
    w = run_key(TOK.findall(words)); n = len(toks)
    for L in range(n, len(TOK.findall(words)), -1):
        for i in range(n - L + 1):
            k = run_key(toks[i:i + L])
            if k in M and (' ' + w + ' ') in (' ' + k + ' '): return True
    return False


# T30 (#542; PO 22 Nov, doc backlog-issues/docs/167-21NOV2026.md): which same-string row a bare coriander /
# fenugreek line takes, read from the printed line. Coriander: the CC proposal the PO accepted; fenugreek: leaves ->
# herb, else spice when seeds / ground / bare tsp-tbsp, else TO-CLASSIFY (no row: unknown).
T30_SPICE_W = re.compile(r'\b(powder|ground|seeds?)\b', re.I)
T30_HERB_C = re.compile(r'\b(handfuls?|pcs?|bgs?|bags?|chopped|chop|cut|diced|minced|sliced|torn|bunch(es)?|sprigs?|'
                        r'packs?|cups?|leaves|leaf|fresh|stems?|stalks?|roots?|cilantro|garnish(ing)?|to serve)\b', re.I)   # + chop/diced/minced/
                                                                                # torn/stalk (CC, 23 Nov: prep of the fresh herb)
T30_SPOON = re.compile(r'\b(tsps?|teaspoons?|tbsps?|tablespoons?|tbs|tbl|tb|pinch(es)?|dash(es)?)\b|\bt\b', re.I)
T30_F_SEED = re.compile(r'\b(seeds?|whole)\b', re.I)
T30_F_GROUND = re.compile(r'\b(ground|powder)\b', re.I)
T30_F_LEAF = re.compile(r'\b(leaves|leaf|methi|kasuri|kasoori|fresh|bunch(es)?|flakes|dried green|sprigs?|cups?)\b', re.I)
T30_F_LEAF_STRONG = re.compile(r'\b(leaves|leaf|kasuri|kasoori|fresh|bunch(es)?|flakes|dried green|sprigs?|cups?)\b', re.I)


# T32 (#84): domain heading patches from SITE-RULES.csv action=heading (was hardcoded boarshead Header,).
T32_HEADER = re.compile(r'^\s*Header\s*,\s', re.I)  # legacy shape; site_heading_match is the gate (= optional_line_key.HEADER_SHAPE)

# T36 (#549; PO 25 Nov: "a string that matches (quantity) (measurement) (phrase) is not a header"): a master row
# labelled NON-INGREDIENT:SUB-HEADER (`Sauce`, `dressing`, `Base`, `brine`) is not used on a line whose loader keys hold
# a quantity (or a sum) and a measurement.
# On a line with an amount the phrase keeps its printed food, with no master row: unknown, the default route.
# `1 Teaspoon Chili-Garlic Sauce` -> food `Chili-Garlic Sauce`, no master (was `Sauce`, section title, approved).

def t36_amount(ln, raw):
    """T36 (PO 25 Nov: "a string that matches (quantity) (measurement) (phrase) is not a header"): the loader read a
    quantity (or a sum) and a measurement at the start of the line. `Makes about 1 cup` is a title: the loader reads no
    quantity there."""
    q = str(ln.get('quantity') or '').strip() or ln.get('amounts')
    return bool(q and str(ln.get('unit') or '').strip() or ln.get('amounts'))

# T34 / T35 (#536 follow-up, PO 23 Nov: data before a decision): v3_2 does not read a phrase that still holds a digit
# (PO 19 Nov). T34: square brackets are read as round brackets, so `[about 12 walnut halves]` is a clause, not part of
# the phrase. T35: a percentage token in the phrase (`2%`, `0%`, `100%`) is kept as a qualifier and taken out of the
# phrase, only when the phrase is not itself a master row (`2% milk` is a row and stays).
T35_PCT = re.compile(r'^\d+(?:[.,]\d+)?%$')

# T31 (#536): a printed line that starts with a sum `<qty> <unit> plus|+|and <qty> <unit>`; the joiner left at the
# start of the phrase is removed (`1 cup plus 2 tablespoons granulated sugar` -> phrase `granulated sugar`).
T31_SUM = re.compile(r'^\s*(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?|[½⅓⅔¼¾⅛⅜⅝⅞])\s*[A-Za-z]+\.?\s+(?:plus|\+|and)\s+'
                     r'(?:\d|[½⅓⅔¼¾⅛⅜⅝⅞])', re.I)


T30_HERB_NEIGHBOUR = re.compile(r'\b(cilantro|parsley|mint|basil|dill|chives|herbs?)\b', re.I)


def t30_verdict(key_, raw, own=None):
    """'herb' / 'spice' / 'TO-CLASSIFY' for a food that is the bare string key_ (23 Nov).
    One food on the line (own None): every word of the printed line counts.
    Several foods (own = this food's Stage 3 phrase): spice words count only in its own phrase (`sesame seeds, coriander`:
    the seeds are the sesame's); herb words, and herbs named next to it (cilantro, parsley, mint ...), count anywhere on
    the line (`1/2 bunch coriander (cilantro), leaves and stalks chopped`). Then tsp / tbsp / pinch / dash on the line ->
    spice; else TO-CLASSIFY."""
    sp = own if own is not None else raw
    herb_line = T30_HERB_C.search(raw) or (own is not None and T30_HERB_NEIGHBOUR.search(raw))
    if key_ == 'coriander':
        if T30_SPICE_W.search(sp): return 'spice'
        if herb_line: return 'herb'
        return 'spice' if T30_SPOON.search(raw) else 'TO-CLASSIFY'
    seed, ground = T30_F_SEED.search(sp), T30_F_GROUND.search(sp)
    w = raw if own is None else raw
    leaf = T30_F_LEAF_STRONG.search(w) or (T30_F_LEAF.search(w) and not seed)
    if leaf and not seed: return 'herb'
    if (seed or ground) and not leaf: return 'spice'
    if not (seed or ground or leaf) and T30_SPOON.search(raw): return 'spice'
    return 'TO-CLASSIFY'


def t30_row(food_toks, row, raw, own=None):
    """T30: the HERBS.csv / SPICES.csv row for a bare coriander / fenugreek food; None for TO-CLASSIFY; row unchanged
    for every other food."""
    k = run_key(food_toks)
    if 'T30' not in TESTS or k not in T30_KEYS or not row or k not in SAME_STRING: return row
    multi = bool(CONN.search(BRACKET.sub(' ', raw or '')))                             # several foods (Stage 3 split)
    v = t30_verdict(k, raw or '', own if multi else None)
    if v == 'TO-CLASSIFY': return None
    return SAME_STRING[k].get('HERBS.csv' if v == 'herb' else 'SPICES.csv') or row


def item_of(text, ctx, loader_words, extra_quals=(), part=None, allow_second=True):
    """P3-P9 for one phrase. -> list of items (one; two for salt, pepper) or [] (no food)."""
    own_text = text                                                                      # T30: the food's own text
    _all = TOK.findall(text)
    toks = drop_loader_amount(strip_amount(_all, loader_words), ctx.t.ln)               # P3 first
    _full = strip_quantity(_all, loader_words)                                           # v3_14a (spec 4.2): the
    kept = keep_unit_food(_full, toks, ctx.t.ln, loader_words, ctx.M)                    # master food that holds a
    if kept: toks = _full                                                                # unit word is not cut
    if 'T10' in TESTS:
        _t = drop_after_food_unit(toks)
        if holds_run(_t, kept): toks = _t                                                # v3_14a: T10 keeps the master
    sp = two_amounts(toks, ctx.M) if lead_amount(ctx.t.raw, ctx.t.ln) else None          # v3_4 (#580): two
    if sp:                                                                               # amounts, two foods, no
        joined = printed(toks[:sp[0]] + toks[sp[1] + 1:])                                # and/or -> UNCLEAR
        ctx.t.cur_unclear = joined
        return [{'phrase': joined, 'food': joined, 'qualifiers': [], 'master_food': '', 'classification': '',
                 'classification_2': '', 'classification_3': '', '_row': None}]
    if 'T11' in TESTS and not (ctx.t.ln.get('quantity') or '').strip():
        rec = []; _t = drop_after_food_amount(toks, rec)
        if holds_run(_t, kept):                                                          # v3_14a: T11 keeps the master
            toks = _t
            if rec: ctx.t.after_amt = rec[0]                                             # T11q
    if 'T27' in TESTS:                                                                   # test T27 (PO 21 Nov)
        _t = drop_trailing_amount(toks)
        if holds_run(_t, kept): toks = _t                                                # v3_14a: T27 keeps the master
    text = printed(toks)
    head, tails = comma_split(text, loader_words, ctx.M, first_qual=allow_second)        # P4
    quals, seconds = list(extra_quals), []                                               # v15 spec 14
    salt_before = [q for q in extra_quals if SALT_O23.fullmatch(clause_text(q) or '')]   # v3_14 O23: bracket / `;`
    salt_after, salt_comma = [], []
    for tl in tails:                                                                     # P5
        if SALT_O23.fullmatch(clause_text(tl) or ''): salt_comma.append(ws(tl))          # v3_14 O23: comma tail
        if allow_second and clause_role(tl) not in ('yield', 'qualifier') and salt_comma_food(tl, ctx.M):
            seconds.append(tl); continue                                                 # v15 spec 14: later food
        part = take_clause(tl, quals, ctx, part)
    m = PART_OF.search(head)                                                             # P6
    if m:
        src = (m.group(2) or '').strip()
        if PART_OF_CONTAINER.match(src):                                                 # v15 spec 12 (PO 14 Dec 07:49):
            head = head[:m.end(1)].rstrip()                                              # leftover only a container: keep
        else:                                                                            # the printed food before it
            part = part or m.group(1).lower(); quals.insert(0, m.group(1)); head = src  # (`pickle juice from the jar`)
    _head = TOK.findall(head)
    if spice_clove_after_amount(_head, ctx.t.ln, ctx.M): toks = _head                    # v3_14c spec 11: spice
    else: toks = strip_amount(_head, loader_words)                                       # clove(s), not cut as a unit
    if kept and not holds_run(toks, kept): toks = strip_quantity(TOK.findall(head), loader_words)   # v3_14a: the
                                                                                         # kept unit word is not stripped
    if 'T33' in TESTS and len(toks) > 1 and not kept:                                                # T33 (#94): the loader's unit
        uw = {key(w).strip('.,') for k in ('unit', 'alt_unit') for w in str(ctx.t.ln.get(k) or '').split()} - {''}
        kept = [t for t in toks if key(t).strip('.,') not in uw]                       # word left in the phrase
        if kept and len(kept) < len(toks) and run_key(kept) in ctx.M: toks = kept      # only when the rest is a
                                                                                         # whole master row (23 Nov)
    if 'T35' in TESTS and run_key(toks) not in ctx.M:                                   # T35: a percentage
        pc = [t for t in toks if T35_PCT.match(t)]                                       # (`2%`, `0%`) is a qualifier,
        if pc and len(pc) < len(toks):                                                   # not a number that blocks
            quals.extend(pc); toks = [t for t in toks if not T35_PCT.match(t)]          # the line
    if 'T31' in TESTS and T31_SUM.match(ctx.t.raw or ''):                              # T31 (#536): sum line
        while toks and key(toks[0]).strip('.,') in ('plus', '+', 'and'):
            toks = strip_amount(toks[1:], loader_words)
    while toks and toks[-1] == ',': toks.pop()
    if 'T5' in TESTS and toks and len(toks[-1]) > 1 and toks[-1].endswith('.') and not NUM.match(toks[-1]):
        toks = toks[:-1] + [toks[-1][:-1]]                                              # test T5 (`olive oil.`)
    if not toks: return []
    phrase = printed(toks)
    if 'T15' in TESTS and any('*' in t for t in toks):                                  # test T15 (PO 20 Nov)
        toks = [x for x in (STAR_EDGE.sub('', t) for t in toks) if x]; phrase = printed(toks)   # `m*lk` kept
    if 'T13' in TESTS and run_key(toks) not in ctx.M and not title_case(printed(toks)):  # T13; Title Case product kept
        pt = printed(toks)
        for m in (NO_SALT_MINED if 'T22' in TESTS else NO_SALT).finditer(pt):         # PO 20 Nov: two steps; a salt
            if salt_in_master_row(toks, m.group(0), ctx.M): continue                     # word inside a longer master
            rest = (pt[:m.start()] + ' ' + pt[m.end():]).strip(' ,-')                    # row stays (`low-sodium soy
            if not rest: continue                                                        # sauce`); only this
            quals.append(m.group(0).strip())                                             # occurrence is removed
            (salt_before if not pt[:m.start()].strip(' ,-') else salt_after).append(m.group(0).strip())  # v3_14 O23
            toks = TOK.findall(ws(rest)); phrase = printed(toks)
            break
    kk = {key(t).strip('.,') for t in toks}
    if 'T16' in TESTS and 'garlic' in kk and (kk & {'clove', 'cloves'} or                # test T16 (PO 20 Nov: "clove
            key(ctx.t.ln.get('unit') or '').strip('.') in ('clove', 'cloves')):         # with garlic in string =
        nt, after = [], False                                                            # measurement", all forms)
        for i, t in enumerate(toks):
            k = key(t).strip('.,')
            if k in ('clove', 'cloves'): after = True; continue
            if k == 'fat' and i + 1 < len(toks) and key(toks[i + 1]).strip('.,') in ('garlic', 'clove', 'cloves'):
                continue                                                                 # `2 fat garlic cloves` (PO 20 Nov)
            if after and k == 'of': after = False; continue
            after = False; nt.append(t)
        if nt and nt[-1].endswith('.') and len(nt[-1]) > 1: nt[-1] = nt[-1][:-1]       # `2 cloves of garlic.`
        if nt: toks = nt; phrase = printed(toks)
    if 'T17' in TESTS and allow_second and len(toks) > 1 and \
            key(toks[0]) == 'salt' and key(toks[1]).strip('.,') == 'pepper':           # test T17 (PO 20 Nov: "salt
        seconds.insert(0, toks[1].strip('.,')); toks = toks[:1] + toks[2:]; phrase = printed(toks)  # pepper" = salt and pepper)
    if 'T18' in TESTS and toks:                                                          # test T18 (PO 20 Nov: starts
        sk = [key(t).strip('.-–:,') for t in toks]                                       # with `salt`: erase the rest;
        n = next((n for n in range(len(toks), 0, -1) if ' '.join(x for x in sk[:n] if x) in ctx.M), 0)
        cut = {'salt', 'sugar', 'honey', 'flour'} if 'T24' in TESTS else {'salt'}         # test T24 (PO 20 Nov: "strip
        if n and sk[n - 1] in cut and n < len(toks) or (n and sk[n - 1] in cut and toks[n - 1] != toks[n - 1].strip('.-–:,')):  # after sugar, honey, flour")
            toks = toks[:n - 1] + [toks[n - 1].strip('.-–:,')]; phrase = printed(toks)  # also `sea salt ...`, `kosher
                                                                                         # salt ...`; `salt cod` kept)
    while 'T26' in TESTS and len(toks) > 1 and key(toks[0]) in LEAD_T26 and run_key(toks) not in ctx.M:
        toks = toks[1:]; phrase = printed(toks)                                          # test T26 lead words
    if 'T14' in TESTS and run_key(toks) not in ctx.M:                                   # test T14 (PO 20 Nov)
        pt = printed(toks)
        cuts = []
        for f in (FOR_TAIL_T26 if 'T26' in TESTS else FOR_TAIL_T21 if 'T21' in TESTS else FOR_TAIL_T20 if 'T20' in TESTS else FOR_TAIL).finditer(pt):
            if f.group(0).strip().lower() == 'to roll' and pt[:f.start()].lower().endswith('ready'): continue                                                  # `plus` + number + measure
            if f.start() == 0: continue                                                  # joins two amounts (PO 20 Nov)
            nxt = pt[f.end():].split()
            if f.group(0).strip().lower().endswith('plus') and len(nxt) > 1 and NUM.match(nxt[0]) and \
                    (key(nxt[1]).rstrip('.') in STD_UNIT or key(nxt[1]).rstrip('.') in MEASURE_WORDS or key(nxt[1]) in COUNT_UNITS):
                continue
            cuts.append(f.start()); break
        dash = None
        for d in DASH_SEP.finditer(pt):                                                  # separating dash, except a
            if d.start(2) == 0: continue
            if (d.group(1) + '-' + d.group(3)).lower().strip('.,') in ctx.words: continue   # broken hyphen
            if d.group(1)[-1:].isdigit() or d.group(3)[:1].isdigit(): continue          # `7- by`, `10- to` (PO 20 Nov)
            dash = d; cuts.append(d.start(2)); break
        m = min(cuts) if cuts else None
        if m and not title_case(pt):                                                     # Title Case: not cut (PO 20 Nov)
            head = TOK.findall(pt[:m].strip(' ,-–—'))
            tail = TOK.findall(pt[dash.end(2):]) if dash is not None and dash.start(2) == m else []
            hs = pt[:m].strip(' ,-–—')
            if tail and (hs.isupper() or title_case(hs)) and longest_run(tail, ctx.M):  # brand - food (`HEWITT'S - milk`)
                ctx.t.brand[('brand before dash (T14)', pt, printed(tail))] += 1
                toks = tail; phrase = printed(toks)
            elif head and ('T14b' not in TESTS or longest_run(head, ctx.M)):             # T14b: cut only when the head
                ctx.t.ignored[clause_text(pt[m:])] += 1                                  # holds a master row
                toks = head; phrase = printed(toks)
    # PO 4 Dec: non-Latin / binomial / SKU → logged to NON-LATIN. PO 6 Dec: the line is then unknown, not an approved heading.
    # PO 9 Dec: stamp no_food_reason so step 6 does not treat these as TIES; recipe ids → NON-EN-RECIPES.csv.
    nl_reason = non_latin_reason(phrase)
    if nl_reason:
        ctx.non_latin.append((getattr(ctx, 'rid', '') or '', ctx.t.raw, phrase, nl_reason))
        return [{'phrase': phrase, 'food': '', 'qualifiers': [], 'master_food': '', 'classification': '',
                 'classification_2': '', 'classification_3': '', 'no_food_reason': nl_reason, '_row': None}]
    food_toks, row, run, note = match_food(toks, ctx)                                    # P7
    if note == 'tie':                                                                    # §18.8: no food, unknown; stamp match_note for step 6
        return [{'phrase': phrase, 'food': '', 'qualifiers': [], 'master_food': '', 'classification': '',
                 'classification_2': '', 'classification_3': '', 'match_note': 'tie', '_row': None}]
    if run is None:                                                                      # P9
        # PO 4 Dec: whole phrase is only QUAL_37 list words → ignore (not TO-CLASSIFY)
        if toks and not strip_qual_37_toks(toks):
            ctx.t.ignored[clause_text(phrase) or phrase] += 1
            return []
        ctx.t.no_master[phrase] += 1
        if len(ctx.t.no_master_ex[phrase]) < 5: ctx.t.no_master_ex[phrase].append(ctx.t.raw)
        inname = []
        if part and note not in ('named', 'brand'): row = yield_master(food_toks, part, ctx.M, ctx.t)
    else:
        inname = leftover_qualifiers(toks, set(range(run[0], run[0] + run[1])), ctx.t, printed(food_toks))
        if part: row = yield_master(food_toks, part, ctx.M, ctx.t) or row               # P8
        row = t30_row(food_toks, row, ctx.t.raw, own_text)                              # T30 (#542)
        if 'T36' in TESTS and row and str(row.get('classification') or '').upper().startswith('NON-INGREDIENT:SUB-HEADER') \
                and t36_amount(ctx.t.ln, ctx.t.raw):                                    # T36 (#549): no section
            row, food_toks = None, toks                                                  # title on an amount line
        if row is not None and no_amount(ctx.t.ln):                                     # v3_14 (spec 4.1.4):
            whole = run_key(food_toks) == run_key(toks)                                  # no quantity, no unit
            if row.get('sub_header_row') and whole: row = row['sub_header_row']          # the heading word alone
            elif str(row.get('classification') or '').upper().startswith(SUB_HEADER) and not whole:
                row, food_toks = None, toks                                              # inside a longer food: no master
    food = printed(food_toks)
    if 'T37' in TESTS and run is not None and row is not None and toks[run[0]:run[0] + run[1]] == food_toks:
        lw = list_words(toks, run)
        if lw:
            seen, q_strs = set(), []
            for _, w in lw:                                          # phrase order; no duplicate list hits
                ck = clause_text(w)
                if ck in seen: continue
                seen.add(ck); q_strs.append(w)
            if q_strs:
                food = ' '.join(q_strs + [printed(food_toks)])       # qualifiers then master (PO: fresh blueberries)
                have = {clause_text(q) for q in quals}
                inname = inname + [w for w in q_strs if clause_text(w) not in have]
    if 'T13' in TESTS and food:                                                          # v3_14 O23 (spec 4.7):
        food = o23_food(food, salt_before, salt_after, salt_comma)                       # salt word printed back
    out = [{'phrase': phrase, 'food': food, 'qualifiers': [{'word': q} for q in inname + quals],
            'master_food': row['food'] if row else '', 'classification': row['classification'] if row else '',
            'classification_2': row['classification_2'] if row else '',
            'classification_3': (row.get('classification_3') or '') if row else '', '_row': row}]   # v3_14
    if seconds and run is not None and run_key(food_toks).endswith('salt'):             # v15 spec 14: after a salt,
        for sec in seconds: out += item_of(sec, ctx, loader_words, allow_second=False)  # every later comma food
    else:
        for sec in seconds: ctx.t.ignored[clause_text(sec)] += 1
    return out


def read_phrase(text, ctx, loader_words, stage3=False):
    """P1-P2 then item_of. -> ('items', items, relation) or ('none', reason, '')."""
    text = strip_such_as(OPTIONAL.sub(' ', text))                                        # before (); Stage 3 arms too
    quals, part, options = [], None, None
    had_pointer = False                                                                  # PO 15 Dec: food first
    for b in CLOSED.findall(text):                                                       # P1
        clauses = b.split(';')
        for c in clauses:
            if POINTER.match(clause_text(c)):                                            # drop page / recipe-follows chrome
                had_pointer = True
                continue
            for piece in c.split(','):
                opts = None if stage3 else or_options(piece)                            # point 3
                if opts and options is None: options = opts; continue
                part = take_clause(piece, quals, ctx, part)
    text = ws(CLOSED.sub(' ', text).replace('(', ' ').replace(')', ' '))
    clauses = re.split(r';\s+', text)                                                    # P2
    for c in clauses[1:]:
        for piece in c.split(','): part = take_clause(piece, quals, ctx, part)
    items = item_of(clauses[0], ctx, loader_words, quals, part, allow_second=not stage3)
    # PO 15 Dec: pointer wins only when no master row (tie / no_master / empty). Coconut keeps FRUIT.
    if had_pointer and (not items or not any(i.get('_row') for i in items)):
        return 'none', 'pointer', ''
    if not items: return 'none', 'heading', ''
    if options and len(items) == 1:                                                      # P1 or-list -> OR foods
        base = items[0]
        items = []
        for o in options:
            it = dict(base, qualifiers=list(base['qualifiers']) + [{'word': o}])
            # T37: () options like fresh/frozen are list qualifiers; food = qualifier then master (PO locked rule)
            if 'T37' in TESTS and base.get('_row') and clause_text(o) in QUAL_37 and (base.get('food') or ''):
                seen, q_strs = set(), []
                for w in [x['word'] for x in it['qualifiers'] if clause_text(x['word']) in QUAL_37]:
                    ck = clause_text(w)
                    if ck in seen: continue
                    seen.add(ck); q_strs.append(w)
                if q_strs:
                    it['food'] = ' '.join(q_strs + [base['food']])
            items.append(it)
        return 'items', dairy_free_demote(items), 'OR'
    return 'items', dairy_free_demote(items), ('AND' if len(items) == 2 else 'none')


# v15 dairy-free (PO 15 Dec, CURSOR-STEP7-PLAN-v3-15DEC2026.md 8c.4 / 8d): the markers, read on clause_text (the
# compare form the QUALIFIERS path uses: lower case, ’ = ').
DAIRY_FREE = re.compile(r'(?<![\w-])(?:dairy-free|dairy free|non-dairy|non dairy|nondairy)(?![\w-])')


def has_dairy_free(s):
    return bool(DAIRY_FREE.search(clause_text(s)))


def dairy_free_demote(items):
    """v15 dairy-free: a food item whose phrase or food holds a marker, matched to a DAIRY* master whose food holds no
    marker, keeps its printed phrase and food and loses the master row (master_food and labels empty, _row None), so
    it is unknown and step 6 puts it on TO-CLASSIFY (quantity) / LEFTOVERS (none). Non-DAIRY rows and explicit
    marker masters (`dairy free milk`, `non-dairy milk`) are kept. No class is written in code."""
    for it in items:
        row = it.get('_row')
        if row is None or not str(row.get('classification') or '').upper().startswith('DAIRY'): continue
        if not (has_dairy_free(it.get('phrase') or '') or has_dairy_free(it.get('food') or '')): continue
        if has_dairy_free(row.get('food') or ''): continue
        it.update(master_food='', classification='', classification_2='', classification_3='', _row=None)
    return items


# ---------- state ----------

# v3_14: RANK, food_state and combine come from phase5/line_state_v15.py (moved unchanged).


STRUCT_TOK = re.compile(r'\s*(\d+|\(|\)|AND|OR)')


def structure_ok(structure, n):
    """v3_4 (plan 12.1 as amended): True when `structure` can be read for a line of n and/or phrases: only numbers,
    AND, OR and brackets; brackets close; numbers in 1..n, each at least once (repeats allowed); whole string used.
    The grammar is combine()'s: term ((AND|OR) term)*, term = number | ( expr )."""
    s, toks, pos = structure or '', [], 0
    while pos < len(s):
        m = STRUCT_TOK.match(s, pos)
        if not m:
            if s[pos:].strip(): return False
            break
        toks.append(m.group(1)); pos = m.end()
    if not toks: return False
    i = [0]
    def term():
        if i[0] >= len(toks): raise ValueError
        t = toks[i[0]]; i[0] += 1
        if t == '(':
            expr()
            if i[0] >= len(toks) or toks[i[0]] != ')': raise ValueError
            i[0] += 1; return
        if not t.isdigit(): raise ValueError
    def expr():
        term()
        while i[0] < len(toks) and toks[i[0]] in ('AND', 'OR'):
            i[0] += 1; term()
    try: expr()
    except ValueError: return False
    if i[0] != len(toks): return False
    nums = {int(t) for t in toks if t.isdigit()}
    return nums == set(range(1, n + 1))


# ---------- one line ----------

LOADER = ('raw', 'quantity', 'unit', 'unit_standard', 'alt_quantity', 'alt_unit', 'alt_unit_standard', 'group', 'optional')
EMPTY = {'phrase': '', 'food': '', 'qualifiers': [], 'master_food': '', 'classification': '', 'classification_2': '',
         'classification_3': ''}   # v3_14


def no_food(out, reason, raw):
    out.update(EMPTY, no_food_reason=reason)
    if reason == 'pointer': out.update(phrase=raw, classification='NON-INGREDIENT')     # PO 19 Nov
    return out, 'approved'


P0_TESTS = {'T5', 'T4n', 'T28', 'T33'}   # T33 (v3_3, #94): unknown lines only, as the other P0 clean-ups   # PO 21 Nov: clean-ups that act ONLY on a line the other steps leave unknown
P0_ON = set()                      # the P0 tests asked for in this run (main() moves them out of TESTS)
T4N = re.compile(r'(?<=[A-Za-z])-(?=\s+[\d½¼¾⅓⅔⅛⅜⅝⅞])')            # T4n: `Oil- 1 tbsp` (PO: food- amount only)
T28_HEAD = re.compile(r'\s*[-–]*\s*[^\d:\-–]{1,40}?\s*[-–:]+\s*')   # T28: `Dressing-`, `Filling:`, `-DOUGH-`


# PO 10 Dec: on MEAT, `% fat` is the qualifier. Dairy stays as it is. `fat free` stays as it is.
FAT_QUAL = re.compile(
    r'(?:\d+(?:[.,]\d+)?\s*%\s*(?:to|-|–)\s*)?\d+(?:[.,]\d+)?\s*%\s*fat\b(?![\s-]*free)',
    re.I)
# PO 10 Dec: on chocolate, `X% Cocoa` is the qualifier. A master that already holds `%` stays.
# PO 11 Dec: add cacao like cocoa.
COCOA_QUAL = re.compile(
    r'(?:\d+(?:[.,]\d+)?\s*(?:to|-|–)\s*)?\d+(?:[.,]\d+)?\s*%\s*(?:cocoa|cacao)(?:\s+solids)?\b(?!\s+butter)',
    re.I)


def _qual_word(q):
    return q.get('word') if isinstance(q, dict) else str(q)


def add_percent_qualifiers(item, raw):
    """Store `% fat` on MEAT and `X% Cocoa` or `X% cacao` on chocolate. Master and state stay."""
    if not item or item.get('no_food_reason'):
        return item
    quals = list(item.get('qualifiers') or [])
    have = {clause_text(_qual_word(q)) for q in quals}
    cl = (item.get('classification') or '').upper()
    cl2 = (item.get('classification_2') or '').upper()
    if cl.startswith('MEAT') or cl2.startswith('MEAT'):
        found = [ws(m.group(0)) for m in FAT_QUAL.finditer(raw or '')]
        if found:
            quals = [q for q in quals if clause_text(_qual_word(q)) != 'fat']
            have = {clause_text(_qual_word(q)) for q in quals}
            for w in found:
                if clause_text(w) not in have:
                    quals.append({'word': w})
                    have.add(clause_text(w))
            food = item.get('food') or ''
            master = item.get('master_food') or ''
            if food.lower().startswith('fat ') and not master.lower().startswith('fat'):
                item['food'] = food[4:]
            item['qualifiers'] = quals
    named = ' '.join([item.get('food') or '', item.get('master_food') or '',
                      item.get('phrase') or '', raw or ''])
    if re.search(r'\bchocolate\b', named, re.I) and '%' not in (item.get('master_food') or ''):
        found = [ws(m.group(0)) for m in COCOA_QUAL.finditer(raw or '')]
        for w in found:
            if clause_text(w) not in have:
                quals.append({'word': w})
                have.add(clause_text(w))
        if found:
            item['qualifiers'] = quals
    return item


def apply_percent_qualifiers(out, raw):
    if not out or out.get('no_food_reason'):
        return out
    if out.get('foods'):
        for it in out['foods']:
            add_percent_qualifiers(it, raw)
    else:
        add_percent_qualifiers(out, raw)
    return out


def build(raw, ln, ctx):
    """-> (line JSON, state). Rule P0 (PO 21 Nov: "why would we UNAPPROVE anything that has been approved?"): the line
    is read with the normal steps; only when it is unknown is it read again with the P0 tests on (T5 final `.`, T4n
    `-` before an amount removed so the amount steps take the amount, T28 bare `words-` / `words:` = heading); the
    second reading is kept only when it is not unknown. An approved line is never read twice."""
    res = build_core(raw, ln, ctx); mixed, unc = ctx.t.cur_mixed, ctx.t.cur_unclear
    if res[1] == 'unknown' and P0_ON:
        TESTS.update(P0_ON)
        try: res2 = build_core(raw, ln, ctx)
        finally: TESTS.difference_update(P0_ON)
        if res2[1] != 'unknown': res, mixed, unc = res2, ctx.t.cur_mixed, ctx.t.cur_unclear
    k = line_key(raw, ctx.t.cur_opt, getattr(ctx, 'dom', None))                          # v3_12: printed line + optional
    if mixed: ctx.t.mixed[k] = mixed                                                     # v3_4: MIXED.csv
    else: ctx.t.mixed.pop(k, None)
    if unc: ctx.t.unclear[k] = unc                                                       # v3_4: UNCLEAR-LINES.csv
    else: ctx.t.unclear.pop(k, None)
    apply_percent_qualifiers(res[0], raw)
    return res


def build_core(raw, ln, ctx):
    """-> (line JSON, state)."""
    out = {k: ln.get(k) for k in LOADER}; out['raw'] = raw; ctx.t.raw = raw; ctx.t.ln = dict(ln, raw=raw)
    # v3_12: optional from the stored printed line and its heading, before every early return (not the loader flag)
    opt = line_optional(ln.get('raw') if ln.get('raw') is not None else raw, ln.get('group'))
    out['optional'] = opt; ctx.t.cur_opt = opt
    ctx.t.cur_mixed = None                                                               # v3_4
    ctx.t.cur_unclear = None                                                             # v3_4: two amounts
    ctx.t.after_amt = None                                                               # T11q: amount T11 removed
    loader_words = {key(w) for k in ('quantity', 'unit', 'alt_quantity', 'alt_unit') for w in str(ln.get(k) or '').split()} - {''}
    loader_words |= {'~' + s for k in ('unit', 'alt_unit') if ln.get(k) and (s := std_unit(ln.get(k)))}
    text = clean_raw(raw)                                                                # L0, point 4
    if 'T34' in TESTS: text = text.replace('[', '(').replace(']', ')')                  # T34: [ ] read as ( )
    if 'T4n' in TESTS: text = T4N.sub('', text)                                         # P0 retry only
    # Before Stage 3: drop such as … (and/or inside the example list must not split the line).
    text = strip_such_as(text)
    if 'T28' in TESTS and T28_HEAD.fullmatch(text): return no_food(out, 'heading', raw)  # P0 retry only
    if 'T32' in TESTS and site_heading_match(getattr(ctx, 'dom', None), text):            # T32 / SITE-RULES
        return no_food(out, 'heading', raw)
    # Decision 6 (PO 7 Dec): bare amount (`1 cup`, `2 tbsp`) → unknown, not an approved heading.
    if AMOUNT_ONLY.match(text):
        out.update(EMPTY, phrase=text)
        return out, 'unknown'
    if is_heading(text): return no_food(out, 'heading', raw)                             # L1, point 5
    if no_amount(ln) and not printed_quantity_start(raw, ln) \
            and not salt_pepper_line(text, ctx.M) and not amount_after_food(text) \
            and not count_after_food(text, ctx.M) \
            and not approx_quantity_start(raw) \
            and not mid_line_quantity(raw) \
            and not salt_first_comma_list(text, ctx.M):                                  # v15 spec 14: salt-first comma list
                                                                                         # v15 spec 11 (#626): a digit or
                                                                                         # fraction after the first word
                                                                                         # v3_14c spec 12 / 9.2 / 4.1: salt /
                                                                                         # pepper and amount after the
                                                                                         # food are not headings
                                                                                         # v3_14a (spec 4.1, PO 13
        return no_food(out, 'heading', raw)                                              # Dec 09:13; review 10:03): no
                                                                                         # stored quantity or unit, and
                                                                                         # the printed line does not
                                                                                         # start with a quantity =
                                                                                         # heading; no SUB-HEADER match
    ctx.t.count_qty = None                                                               # v3_14c spec 11 (PO 13:28): a
    if not str(ln.get('quantity') or '').strip() and count_after_food(text, ctx.M) \
            and not amount_after_food(text):                                             # count-after-food line: the
        ctx.t.count_qty, text = count_split(text)                                        # count goes to JSON quantity,
                                                                                         # out of phrase and food. Not
                                                                                         # when a unit follows the
                                                                                         # count (T11 path; `Garlic 2
                                                                                         # cloves` unchanged)
    if LINE_CHROME.match(text): return no_food(out, 'heading', raw)                      # PO 9 Dec narrow chrome
    if line_start_ignore(text, ctx.M): return no_food(out, 'heading', raw)               # CONNECTORS kind=line-start
    if 'T15' in TESTS and re.fullmatch(r'\s*\*{2,}[^*]+\*{2,}\s*', raw): return no_food(out, 'heading', raw)    # `***X***`
    # L2 pointer: no whole-line veto (PO 15 Dec). read_phrase drops pointer clauses; pointer only if no master.
    if CONN.search(BRACKET.sub(' ', text)):                                              # L3, points 3 / 17
        a = ctx.s3.get(raw)
        if a is None:
            out.update(EMPTY); return out, 'pending'
        ph, rel, st, header = a
        if header or not ph: return no_food(out, 'heading', raw)
        items, per_phrase = [], []
        saw_pointer = False
        for p in ph:
            kind, got, _ = read_phrase(p, ctx, set(), stage3=True)
            if kind == 'items': items += got
            elif kind == 'none' and got == 'pointer': saw_pointer = True
            per_phrase.append(len(got) if kind == 'items' else 0)                        # v3_4 phrase guard
        if not items: return no_food(out, 'pointer' if saw_pointer else 'heading', raw)
    else:
        kind, got = colon_pick(text, ctx, loader_words)                                  # L4, §9.3
        if kind == 'none': return no_food(out, got, raw)
        kind, got, rel = read_phrase(got, ctx, loader_words)
        if kind == 'none': return no_food(out, got, raw)
        items, st, per_phrase = got, '', None
    if no_amount(ln) and any(str(i.get('classification') or '').upper().startswith(SUB_HEADER)
                             and run_key(TOK.findall(i.get('food') or '')) == run_key(TOK.findall(i.get('master_food') or ''))
                             for i in items):                                            # v3_14 (spec 4.1.4): a
        o, st = no_food(out, 'heading', raw)                                             # no-amount line whose food
        o.update(phrase=raw, classification=SUB_HEADER)                                  # is a SUB-HEADER word is a
        return o, st                                                                     # heading (leftover shape)
    states = [food_state(i.pop('_row')) for i in items]
    reason = None                                                # v3_4 (#580): no SEVERAL_LINES force; a MIXED /
    if rel in ('MIXED', 'OR(AND)'):                              # OR(AND) line is stated by its structure, or it
        if per_phrase is not None and any(c == 0 for c in per_phrase): reason = 'phrase gave 0 items'   # cannot be
        elif per_phrase is not None and any(c > 1 for c in per_phrase): reason = 'phrase gave several items'  # stated
        elif not structure_ok(st, len(items)): reason = 'structure not readable'                 # -> MIXED.csv
        if opt: reason = None                                   # optional: OR over all foods, no structure needed
        if reason: ctx.t.cur_mixed = (st, reason)
    if len(items) == 1:
        out.update(items[0])
        if 'T11q' in TESTS and ctx.t.after_amt and not (out.get('quantity') or '').strip():   # test T11q (PO 21
            out['quantity'], u = ctx.t.after_amt                                              # Nov): the amount T11
            out['unit'], out['unit_standard'] = u, (unit_standard(u) or None)                 # v3_14: UNITS.csv only
        if ctx.t.count_qty and not (out.get('quantity') or '').strip():                       # v3_14c spec 11: printed
            out['quantity'] = ctx.t.count_qty                                                 # count; unit left as is
        return out, ('unknown' if reason else states[0])                                      # goes into the JSON
    out['food_relation'] = {'AND': 'and', 'OR': 'or', 'MIXED': 'mixed', 'OR(AND)': 'or(and)'}.get(rel, (rel or '').lower())
    if rel in ('MIXED', 'OR(AND)'): out['structure'] = st
    out['foods'] = items
    if opt: return out, max(states, key=RANK.get)                # v3_4: optional line = OR over all its foods
    if reason: return out, 'unknown'
    return out, combine(states, rel, st)


def load_junkcheck(path=os.path.join(MASTERS, 'not-main', 'JUNK-CHECK.csv')):
    """Test T1 only: D15 WHOLE brand products' master rows (masters/not-main/JUNK-CHECK.csv)."""
    out = {}
    with open(path, encoding='utf-8', newline='') as fh:
        for r in csv.DictReader(fh):
            out.setdefault(product_key(r['food']), {'food': r['food'], 'classification': r.get('classification', ''),
                                                    'classification_2': r.get('classification_2', ''), 'file': 'JUNK-CHECK.csv'})
    return out


T25_M = {}                                     # master keys for the T25 guard (set by make_ctx)


def make_ctx(masters=MASTERS, step3=STEP3, overrides=OVERRIDES):
    ctx = Ctx(load_masters(masters), load_step3(step3, overrides), load_brand_decisions())
    T25_M.clear(); T25_M.update(ctx.M)
    return ctx


# ---------- run ----------

def write_csv(path, header, rows):
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)


def write_tallies(outdir, t):
    write_csv(os.path.join(outdir, 'ties.csv'), ['phrase', 'distinct lines'], t.ties.most_common())
    write_csv(os.path.join(outdir, 'ignored-clauses.csv'), ['clause', 'distinct lines'], t.ignored.most_common())
    write_csv(os.path.join(outdir, 'in-name-leftovers.csv'), ['food', 'word', 'distinct lines'],
              [[f, w, n] for (f, w), n in t.leftover.most_common()])
    write_csv(os.path.join(outdir, 'part-no-row.csv'), ['missing master row', 'distinct lines'], t.part_no_row.most_common())
    write_csv(os.path.join(outdir, 'to-classify.csv'), ['food as printed', 'distinct lines', 'printed lines (up to 5)'],
              [[f, n, ' || '.join(t.no_master_ex.get(f, []))] for f, n in t.no_master.most_common()])
    write_csv(os.path.join(outdir, 'brand-review.csv'), ['why', 'phrase', 'food found / hint', 'distinct lines'],
              [[a, b, c, n] for (a, b, c), n in t.brand.most_common()])


MIXED_HEADER = ['printed_line', 'optional', 'domain', 'structure', 'reason', 'recipe lines']   # v3_12: + optional, domain


def write_mixed(outdir, t, occ):
    """v3_4: OUTDIR/MIXED.csv, the MIXED / OR(AND) lines that cannot be stated (state unknown). printed_line is the
    line's `raw` exactly as in lines.jsonl; recipe lines = English recipe lines printing it."""
    rows = sorted(([k[0], csv_flag(k[-1]), k[1] if len(k) == 3 else '', s, why, occ[k]]         # v3_12: per key
                   for k, (s, why) in t.mixed.items()), key=lambda x: (-x[5], x[0], x[1], x[2]))
    write_csv(os.path.join(outdir, 'MIXED.csv'), MIXED_HEADER, rows)


UNCLEAR_LINES_HEADER = ['printed_line', 'optional', 'domain', 'phrase', 'recipe lines']        # v3_12: + optional, domain


def write_unclear_lines(outdir, t, occ):
    """v3_4 (#580): OUTDIR/UNCLEAR-LINES.csv, the lines two_amounts() found (two amounts, two foods, no and/or).
    printed_line = the line's `raw` as in lines.jsonl; phrase = the food words with the second amount removed (the
    item's phrase, the form of the PO 21 Nov UNCLEAR rows); recipe lines = English recipe lines printing it."""
    rows = sorted(([k[0], csv_flag(k[-1]), k[1] if len(k) == 3 else '', ph, occ[k]]             # v3_12: per key
                   for k, ph in t.unclear.items()), key=lambda x: (-x[4], x[0], x[1], x[2]))
    write_csv(os.path.join(outdir, 'UNCLEAR-LINES.csv'), UNCLEAR_LINES_HEADER, rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('outdir'); ap.add_argument('--db', default=DB); ap.add_argument('--masters', default=MASTERS)
    ap.add_argument('--step3', default=STEP3); ap.add_argument('--overrides', default=OVERRIDES)
    ap.add_argument('--off', action='append', default=[], help='turn off a switch that is on by default (PO_ON)')
    ap.add_argument('--test', action='append', default=[], help='departure under test: T1, T2, T3')
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    MIO.write_file_hashes(a.outdir, a.masters)                                         # v3_14: spec 6.2
    TESTS.update(set(a.test) | (PO_ON - set(a.off)))                                    # PO 25 Nov: T30, T32, T36 on
    P0_ON.update(TESTS & P0_TESTS); TESTS.difference_update(P0_TESTS)                    # P0: retry on unknown only
    ctx = make_ctx(a.masters, a.step3, a.overrides)
    if 'T1' in TESTS: ctx.junkcheck = load_junkcheck()
    cache, occ, rec = {}, collections.Counter(), []
    con = sqlite3.connect(f'file:{os.path.abspath(a.db)}?mode=ro', uri=True)
    import time; t0 = time.time()                                                        # v3_4: progress
    n_total = con.execute("select count(*) from recipes where language = 'en'").fetchone()[0]
    for rid, ing, dom in con.execute("select id, ingredients, domain from recipes where language = 'en'"):   # §2
        if len(rec) % 50000 == 0: print('capture: %d / %d recipes, %d distinct lines, %.0fs' % (len(rec), n_total, len(cache), time.time() - t0), flush=True)
                                                                                         # code only): a recipe on a
                                                                                         # site flagged non-English is
                                                                                         # skipped (the site flag does
                                                                                         # not reach recipes.language)
        try: lns = json.loads(ing or '[]')
        except json.JSONDecodeError: continue
        if not isinstance(lns, list) or not lns: continue
        c = collections.Counter()
        for ln in lns:
            if not isinstance(ln, dict): continue
            raw = ws(ln.get('raw'))
            opt = line_optional(ln.get('raw'), ln.get('group'))                         # v3_12: this recipe line
            k = line_key(raw, opt, dom)                                                 # (raw, opt) / T32: (raw, dom, opt)
            if k not in cache:
                ctx.dom = dom; ctx.rid = rid; cache[k] = build(raw, ln, ctx)
                if cache[k][0].get('optional') is not opt:                              # v3_12: record = its key
                    raise SystemExit('v3_12: optional of %r differs from its key' % (raw,))
                if len(k) == 3: cache[k][0]['domain'] = dom                             # v3_12: site for the writer
            occ[k] += 1; c[cache[k][1]] += 1
        rec.append((rid, sum(c.values()), c['approved'], c['unknown'], c['reject'], c['pending']))
    con.close()
    with open(os.path.join(a.outdir, 'lines.jsonl'), 'w', encoding='utf-8') as fh:
        for k, (j, st) in cache.items():
            fh.write(json.dumps(dict(j, occurrences=occ[k], state=st), ensure_ascii=False) + '\n')
    write_csv(os.path.join(a.outdir, 'recipes.tsv'), ['id', 'lines_total', 'lines_approved', 'lines_unknown',
              'lines_reject', 'lines_pending'], rec)
    # NON-LATIN: run folder, and the helper copy rewritten from this run so rows of earlier runs do not stay (PO 6 Dec)
    nl_cols = ['recipe_id', 'printed_line', 'phrase', 'reason', 'occurrences', 'review', 'validated']
    nl_rows = [[r, raw, ph, reason, '', 'CC capture non-Latin skip', ''] for r, raw, ph, reason in ctx.non_latin]
    write_csv(os.path.join(a.outdir, 'NON-LATIN.csv'), nl_cols, nl_rows)
    if os.path.isdir(_HELPER):
        write_csv(_HELPER + 'NON-LATIN.csv', nl_cols, nl_rows)
    # PO 9 Dec: one row per recipe that had a NON-LATIN / SKU / binomial skip — recipe-level non-EN flag
    by_rid = collections.defaultdict(lambda: {'reasons': set(), 'hits': 0, 'phrases': set()})
    for r, raw, ph, reason in ctx.non_latin:
        if not (r or '').strip():
            continue
        e = by_rid[r]
        e['reasons'].add(reason or '')
        e['hits'] += 1
        if ph:
            e['phrases'].add(ph)
    ne_rows = [[rid, '; '.join(sorted(e['reasons'])), str(e['hits']),
                '; '.join(sorted(e['phrases'])[:5]), 'CC capture non-EN recipe']
               for rid, e in sorted(by_rid.items())]
    write_csv(os.path.join(a.outdir, 'NON-EN-RECIPES.csv'),
              ['recipe_id', 'reasons', 'hit_rows', 'example_phrases', 'review'], ne_rows)
    print('NON-EN recipes: %d -> %s/NON-EN-RECIPES.csv' % (len(ne_rows), a.outdir))
    ls, lo = collections.Counter(), collections.Counter()
    for k, (_, st) in cache.items(): ls[st] += 1; lo[st] += occ[k]
    write_csv(os.path.join(a.outdir, 'summary.csv'), ['measure', 'value'],
              [['lines %s (distinct / occurrences)' % s, '%d / %d' % (ls[s], lo[s])]
               for s in ('approved', 'unknown', 'reject', 'pending')]
              + [['english recipes', len(rec)], ['distinct phrases with a tie', len(ctx.t.ties)]])
    write_tallies(a.outdir, ctx.t)
    write_mixed(a.outdir, ctx.t, occ)                                                    # v3_4
    write_unclear_lines(a.outdir, ctx.t, occ)                                            # v3_4 (#580)
    # Title Case refusals → run folder + dated masters/not-main review (PO 4 Dec)
    # One pass over occ (do not rescan ~3M keys per refusal — that hung the 4 Dec run for hours)
    occ_by_raw = collections.Counter()
    for k, c in occ.items():
        occ_by_raw[k[0] if isinstance(k, tuple) else k] += c
    tc_rows = []
    by_ph = collections.Counter()
    ex = collections.defaultdict(list)
    for raw, ph, hint in ctx.title_case_refused:
        n = occ_by_raw.get(raw, 0)
        by_ph[(ph, hint)] += n or 1
        if len(ex[(ph, hint)]) < 3 and raw not in ex[(ph, hint)]:
            ex[(ph, hint)].append(raw)
    for (ph, hint), n in by_ph.most_common():
        e1, e2, e3 = (ex[(ph, hint)] + ['', '', ''])[:3]
        tc_rows.append([ph, hint, n, e1, e2, e3, 'Title Case short master refused',
                        'CC %s capture' % datetime.date.today().isoformat(), ''])
    write_csv(os.path.join(a.outdir, 'TITLE-CASE-REFUSED.csv'),
              ['phrase', 'refused_short_master', 'recipes', 'example_line_1', 'example_line_2', 'example_line_3',
               'note', 'review', 'validated'],
              tc_rows)
    if tc_rows:
        print('Title Case refused: %d phrases -> %s/TITLE-CASE-REFUSED.csv' % (len(tc_rows), a.outdir))
    import hashlib                                                                     # v8 §10.16: pin inputs
    files = sorted(glob.glob(os.path.join(a.masters, '*.csv'))) + sorted(glob.glob(os.path.join(a.masters, 'mapped', '*.csv'))) + [a.step3, a.overrides, BRAND_DECISIONS]
    if 'T1' in TESTS: files.append(os.path.join(MASTERS, 'not-main', 'JUNK-CHECK.csv'))
    write_csv(os.path.join(a.outdir, 'inputs.csv'), ['file', 'sha256', 'tests'],
              [[f, hashlib.sha256(open(f, 'rb').read()).hexdigest(), ' '.join(sorted(TESTS))] for f in files if f])


if __name__ == '__main__':
    main()
