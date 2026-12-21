"""ingredient_json_write_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of ingredient_json_write_v14.py; imports point at the v15 copies.
15 Dec (PO, CURSOR-STEP7-PLAN-v3-15DEC2026.md 8c.3): column `lines_heading` = lines with no_food_reason 'heading'
(line_state_v15.heading_lines), set by write next to lines_*, NULL on rollback; the dry run counts recipes whose
heading share is over 0.30 (line_state_v15.heading_overload) and puts lines_heading on sample-recipes.jsonl.
Stage 7 write tool, v14 (12 Dec 2026): one file, without the W4 to W12 chain
(CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 3.2, 4.6, 6.2).

Copy of ingredient_json_write_v13.py with the v4 to v12 functions it reaches at run time copied in, as they run after
the v13 setup:
  - v4: constants, nn, check_line, amounts_of, is_count_word, unit_from_capture_food, refuse, loaded_loops, guard,
    ensure_tables, rollback;
  - v5 non_ingredient_words and master_index now in phrase_scan_v14.index; v6: AmountReader (v14 copies);
  - v7: fix_standards (build_line ends with it; unit_from_capture_food uses the UNITS.csv standard directly);
  - v13: stored_key, build_line, load_capture, line_of, dry_run, new_lines, write, main.
Changes against v13:
  1. Masters through phase5/masters_io_v14.py (capture and writer read the same rows), not CC__capture_body_v3_8.
  2. build_item and one-food lines write `classification_3` from the capture record (v13 wrote null).
  3. food_state from phase5/line_state_v14.writer_food_state (moved unchanged).
  4. Dry-run checks of spec 6.2 added to the v13 checks (each a FAILED row in summary.csv).
  5. Paths from phase5/paths_v14.py.
Fix round 12 Dec: the amount reader is the v14 copies (phase5/lines_v14, ingredient_lines_v14, item_amounts_v14,
rule_score_v14, word_sets_v14, phrase_scan_v14, line_rules_v14, quantities_v14). They read UNITS.csv, NUMBER-WORDS.csv,
QUALIFIERS.csv and the masters themselves. `setup()` assigns into no other module (spec 6.1).

Dry run (no --write: writes only OUTDIR):
  venv/bin/python -I phase5/ingredient_json_write_v14.py OUTDIR/leftover OUTDIR-writer-v14
Test: phase5/test_ingredient_json_write_v14.py
"""
import argparse, collections, csv, hashlib, json, os, random, re, sqlite3, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5.paths_v15 import CAPTURE, DB, MASTERS                       # noqa: E402
if CAPTURE not in sys.path:
    sys.path.insert(0, CAPTURE)
from phase5 import helper_lists as HL                                   # noqa: E402
from phase5 import masters_io_v15 as MIO                                # noqa: E402
from phase5.line_state_v15 import writer_food_state as food_state       # noqa: E402
from phase5.line_state_v15 import heading_lines, heading_overload       # noqa: E402  15 Dec: lines_heading
from phase5.raw_clean_v15 import clean_raw, needs_clean_raw                 # noqa: E402
from phase5.quantities_v15 import parse_quantity                       # noqa: E402  v14: NUMBER-WORDS.csv
from phase5.item_amounts_v15 import item_amounts                        # noqa: E402  v14 copy of item_amounts_v4
from phase5.ingredient_lines_v15 import COUNT_UNIT                      # noqa: E402  stays in code (spec 4.3.5); same
                                                                         # pattern as ingredient_lines_v3 (test)
from phase5.line_optional_v15 import line_optional                      # noqa: E402  v14 copy
from phase5.optional_line_key_v15 import line_key, record_key               # noqa: E402
from CC__capture_body_v3_15 import run_key, TOK, T30_KEYS, SALT_O23     # noqa: E402

# ---------- v4 constants ----------
LINE_KEYS = ('raw', 'raw_clean', 'quantity', 'quantity_min', 'quantity_max', 'unit', 'unit_standard', 'amounts',
             'alt_quantity', 'alt_unit', 'alt_unit_standard', 'alt2_quantity', 'alt2_unit', 'alt2_unit_standard',
             'group', 'optional', 'phrase', 'food', 'qualifiers', 'master_food', 'classification', 'classification_2',
             'classification_3', 'foods', 'food_relation', 'structure', 'no_food_reason', 'food_state', 'line_state')
ITEM_KEYS = ('quantity', 'quantity_min', 'quantity_max', 'unit', 'unit_standard', 'phrase', 'food', 'qualifiers',
             'master_food', 'classification', 'classification_2', 'classification_3', 'food_state')
LOADER_KEYS = ('quantity', 'unit', 'unit_standard', 'alt_quantity', 'alt_unit', 'alt_unit_standard',
               'alt2_quantity', 'alt2_unit', 'alt2_unit_standard', 'group')
AMOUNT_KEYS = LOADER_KEYS[:-1]
FOOD_KEYS = ('phrase', 'food', 'master_food', 'classification', 'classification_2', 'classification_3')  # v14: _3
REMOVED = ('prep', 'word', 'phrases', 'pile', 'value', 'decided_by', 'state', 'occurrences')
STATES = ('approved', 'unknown', 'reject', 'pending')
PAIRS = (('unit', 'unit_standard'), ('alt_unit', 'alt_unit_standard'), ('alt2_unit', 'alt2_unit_standard'))

ws = lambda s: ' '.join((s or '').split())

OPT_RULE = 'JSON optional differs from line_optional(raw, group)'
OPT_CAP = 'JSON optional differs from the looked-up capture record'
NO_CAP = 'no capture line for the raw'
# v14 (spec 6.2)
STD_DIFF = 'JSON unit_standard differs from helper_lists.unit_standard of the printed unit'
FEWER_LABELS = 'food carries fewer labels than its master rows hold (JUNK and T30 excepted)'
NO_THIRD = 'food with three labels has classification_3 empty'
SALT_OUT = 'salt word in qualifiers that food does not contain, not part of the master'
MASTER_ROWS = 'capture and writer loaded different master rows (rows + sha256 per file, masters_io_v15)'
CHECKS = ('line key set differs from JSON SSOT §2', 'food item key set differs from JSON SSOT §2',
          'removed key present', 'empty string value', 'line_state not one of approved/unknown/reject/pending',
          NO_CAP, 'recipe counts differ from recipes.tsv', OPT_RULE, OPT_CAP,
          'capture records without optional true or false', STD_DIFF, FEWER_LABELS, NO_THIRD, SALT_OUT)

_TABLE = None                                                           # UNITS.csv UnitTable, set by setup()
_KNOWN = None                                                           # master foods, set by setup()


def nn(v):
    """Empty string -> null (JSON SSOT §2: never "")."""
    return None if v == '' else v


def table():
    return _TABLE or HL.units()


# ---------- masters (v14: masters_io_v15) ----------

def master_foods(folder=MASTERS):
    """Food name -> food name, lower case: masters_io_v15.master_foods, the rows capture v3_14 reads."""
    return MIO.writer_foods(folder)


def capture_map(folder=MASTERS):
    return MIO.writer_capture_map(folder)


class AmountReader:
    """v4 AmountReader with the loader v4 `extract` (v6), v14 copies: line_rules_v15.apply, then ingredient_lines_v15.extract;
    cached by (text, group). `known` = the master foods. 19 Dec: `extract` reads raw_clean_v15.clean_raw of the line."""

    def __init__(self, known=None):
        from phase5.ingredient_lines_v15 import extract                  # v14 copies
        from phase5 import line_rules_v15 as line_rules
        self.known = (_KNOWN if _KNOWN is not None else master_foods()) if known is None else known
        self.extract, self.rules, self.cache = extract, line_rules, {}

    def __call__(self, domain, raw, group):
        text, _ = self.rules.apply(domain or '', raw or '')
        text = clean_raw(text, keep='°')                                 # 19 Dec: the reading copy capture v15 reads;
                                                                         # ° kept: `111° C` is not 111 cups
        key = (text, group)
        if key not in self.cache:
            e = self.extract(text, group, self.known)
            self.cache[key] = {**{k: e.get(k) for k in AMOUNT_KEYS}, 'amounts': e.get('amounts')}
        return self.cache[key]


# ---------- setup ----------

def setup():
    """The writer v13 setup without assignment: the v14 amount copies read the helper files and the masters at import;
    here the writer only reads its own UNITS.csv table and the master foods."""
    global _TABLE, _KNOWN
    from phase5 import ingredient_lines_v15  # noqa: F401  loads the amount reader (UNITS.csv, QUALIFIERS.csv)
    _TABLE = HL.units()
    _KNOWN = master_foods()
    return _KNOWN


# ---------- one line ----------

def build_item(c):
    out = {'quantity': None, 'quantity_min': None, 'quantity_max': None, 'unit': None, 'unit_standard': None,
           **{k: nn(c.get(k)) for k in FOOD_KEYS}, 'qualifiers': list(c.get('qualifiers') or []),
           'food_state': food_state(c)}                                 # v14: classification_3 from the capture
    return {k: out[k] for k in ITEM_KEYS}


def amounts_of(stored, fresh):
    """v4: all amount keys from one source: the current loader reading when it reads any amount on the line (#537),
    else the stored line (#546)."""
    src = fresh if fresh and (any(nn(fresh.get(k)) for k in AMOUNT_KEYS) or fresh.get('amounts')) else stored
    return {**{k: nn(src.get(k)) for k in AMOUNT_KEYS}, 'amounts': (fresh or {}).get('amounts') if src is fresh else None}


def is_count_word(w):
    return bool(w) and COUNT_UNIT.fullmatch(' ' + w) is not None


def unit_from_capture_food(amt, raw, cap):
    """v4 (PO 7 Dec): the unit is a printed word that is not part of the capture's food (one-food lines only).
    v14: the standard of a unit taken after the food is the UNITS.csv standard (v7 set W4.std_unit to it)."""
    food = ws(cap.get('food') or cap.get('phrase')).lower()
    if not food or cap.get('foods') or cap.get('no_food_reason'):
        return amt
    u = (amt.get('unit') or '').lower()
    if u:
        printed = len(re.findall(r'(?<!\w)' + re.escape(u) + r'(?!\w)', raw or '', re.I))
        if is_count_word(u) and food.split()[-1] == u and printed == 1:
            return {**amt, 'unit': None, 'unit_standard': None}
        return amt
    if not amt.get('quantity'):
        return amt
    m = re.search(r'(?<!\w)' + re.escape(food) + r'\s+(\w+)', ws(raw), re.I)
    if m and is_count_word(m.group(1).lower()):
        return {**amt, 'unit': m.group(1), 'unit_standard': table().standard(m.group(1))}
    return amt


def fix_standards(line, tbl=None):
    """v7: every unit_standard recomputed from its printed unit (UNITS.csv)."""
    tbl = tbl or table()
    for obj in [line] + list(line.get('foods') or []):
        for unit, std in PAIRS:
            if unit in obj:
                obj[std] = tbl.standard(obj[unit])
    if isinstance(line.get('amounts'), list):
        line['amounts'] = [{**a, 'unit_standard': tbl.standard(a.get('unit'))} if isinstance(a, dict) and 'unit' in a
                           else a for a in line['amounts']]
    return line


def stored_key(stored, domain):
    """v13: the capture key of one stored recipe line: printed line + its own optional mark (+ site on `Header,`)."""
    opt = line_optional(stored.get('raw'), stored.get('group'))
    return line_key(stored.get('raw'), opt, domain), opt


def build_line(stored, cap, fresh=None):
    """v13 build_line; v14: classification_3 from the capture record."""
    raw = stored.get('raw')
    amt = unit_from_capture_food(amounts_of(stored, fresh), raw, cap)
    qmin, qmax = parse_quantity(amt['quantity'])
    out = {'raw': raw, 'raw_clean': nn(clean_raw(raw)) if raw and needs_clean_raw(raw) else None,
           'quantity_min': qmin, 'quantity_max': qmax,
           'optional': line_optional(raw, stored.get('group')), 'group': nn(stored.get('group')), **amt}
    line_state = cap.get('state')
    no_food = cap.get('no_food_reason') or None
    if cap.get('foods'):
        out.update({k: None for k in FOOD_KEYS}, qualifiers=[], food_state=None,
                   foods=[build_item(c) for c in cap['foods']], food_relation=nn(cap.get('food_relation')),
                   structure=nn(cap.get('structure')))
        per = item_amounts(raw, [c.get('phrase') for c in cap['foods']])
        if per:
            for it, (q, u, us) in zip(out['foods'], per):
                lo, hi = parse_quantity(q)
                it.update(quantity=q, unit=u, unit_standard=us, quantity_min=lo, quantity_max=hi)
            out.update(quantity=None, unit=None, unit_standard=None, quantity_min=None, quantity_max=None)
    else:
        out.update({k: nn(cap.get(k)) for k in FOOD_KEYS}, qualifiers=list(cap.get('qualifiers') or []),
                   foods=None, food_relation=None, structure=None,
                   food_state=None if (no_food or line_state == 'pending') else food_state(cap))
        if no_food:
            out.update(phrase=None, food=None, master_food=None)
    out.update(no_food_reason=no_food, line_state=line_state)
    return fix_standards({k: out[k] for k in LINE_KEYS})


# ---------- checks ----------

def check_line(line):
    """v4: names of the checks this line fails ([] when none)."""
    bad = []
    if tuple(line) != LINE_KEYS:
        bad.append('line key set differs from JSON SSOT §2')
    if any(k in line for k in REMOVED):
        bad.append('removed key present')
    vals = [line] + list(line.get('foods') or [])
    if any(v == '' for d in vals for k, v in d.items() if k != 'raw'):
        bad.append('empty string value')
    if any(tuple(it) != ITEM_KEYS for it in line.get('foods') or []):
        bad.append('food item key set differs from JSON SSOT §2')
    if line['line_state'] not in STATES:
        bad.append('line_state not one of %s' % '/'.join(STATES))
    return bad


def _labels(d):
    return [d.get(k) for k in ('classification', 'classification_2', 'classification_3') if d.get(k)]


def check_line_v14(line, cmap):
    """v14 (spec 6.2): names of the v14 checks this line fails. `cmap`: masters_io_v15 capture map."""
    bad = []
    objs = [line] + list(line.get('foods') or [])
    if any(o.get(std) != HL.unit_standard(o.get(u)) for o in objs for u, std in PAIRS if u in o):
        bad.append(STD_DIFF)
    items = list(line.get('foods') or []) or ([line] if line.get('master_food') else [])
    for it in items:
        mf = it.get('master_food')
        if not mf:
            continue
        k = run_key(TOK.findall(mf))
        row = cmap.get(k)
        if row is not None and row.get('classification') != 'JUNK' and k not in T30_KEYS:
            if len(_labels(it)) < len(_labels(row)) and FEWER_LABELS not in bad:
                bad.append(FEWER_LABELS)
            if row.get('classification_3') and not it.get('classification_3') and NO_THIRD not in bad:
                bad.append(NO_THIRD)
        for q in it.get('qualifiers') or []:
            w = ws(q.get('word') if isinstance(q, dict) else q)
            if w and SALT_O23.fullmatch(w) and w.lower() not in (it.get('food') or '').lower() \
                    and w.lower() not in mf.lower() and SALT_OUT not in bad:
                bad.append(SALT_OUT)
    return bad


def masters_rows_differ(run, folder=MASTERS):
    """v14 (spec 6.2): files whose row count or sha256 differ between the writer's masters and the masters-files.csv
    of the run (leftover) and of its capture folder (../capture). A missing masters-files.csv counts."""
    mine = MIO.file_hashes(folder)
    out = []
    for path in (os.path.join(run, MIO.MASTERS_FILES_CSV),
                 os.path.join(os.path.dirname(os.path.abspath(run)), 'capture', MIO.MASTERS_FILES_CSV)):
        got = MIO.read_file_hashes(path)
        if got is None:
            if path.endswith(os.path.join('capture', MIO.MASTERS_FILES_CSV)) and not os.path.isdir(os.path.dirname(path)):
                continue                                                # no capture folder beside the run
            out.append((path, 'missing'))
            continue
        out += [(path, f) for f in sorted(set(mine) | set(got)) if mine.get(f) != got.get(f)]
    return out


# ---------- run ----------

def load_capture(run):
    """v13: lines.jsonl keyed by record_key; recipes.tsv counts. -> (cap, counts, records without true/false optional)."""
    cap, bad = {}, 0
    with open(os.path.join(run, 'lines.jsonl'), encoding='utf-8') as fh:
        for l in fh:
            d = json.loads(l)
            bad += not isinstance(d.get('optional'), bool)
            k = record_key(d)
            if k in cap:
                sys.exit('v14: two capture records with one key %r; not a v3_14 run?' % (k,))
            cap[k] = d
    with open(os.path.join(run, 'recipes.tsv'), encoding='utf-8', newline='') as fh:
        counts = {r['id']: r for r in csv.DictReader(fh)}
    return cap, counts, bad


def line_of(stored, cap, domain, reader=None):
    k, _ = stored_key(stored, domain)
    c = cap.get(k)
    if c is None:
        return None, None
    return build_line(stored, c, reader(domain, stored.get('raw'), stored.get('group')) if reader else None), c


def dry_run(run, outdir, db=DB, sample_n=40, seed=22):
    os.makedirs(outdir, exist_ok=True)
    cap, counts, bad_opt = load_capture(run)
    cmap = capture_map()
    rnd = random.Random(seed)
    sample_ids = set(rnd.sample(sorted(counts), min(sample_n, len(counts))))
    tally, problems, examples = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    problems['capture records without optional true or false'] = bad_opt

    def fail(name, rid, detail):
        problems[name] += 1
        if len(examples[name]) < 20:
            examples[name].append((rid, detail))

    master_diffs = masters_rows_differ(run)
    MIO.write_file_hashes(outdir)
    con = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
    with open(os.path.join(outdir, 'recipe-hashes.csv'), 'w', newline='', encoding='utf-8') as hfh, \
            open(os.path.join(outdir, 'sample-recipes.jsonl'), 'w', encoding='utf-8') as sj, \
            open(os.path.join(outdir, 'sample-recipes.csv'), 'w', newline='', encoding='utf-8') as sc:
        hw, sw = csv.writer(hfh), csv.writer(sc)
        hw.writerow(['id', 'sha256'])
        sw.writerow(['recipe_id', 'url', 'line_no', 'raw', 'quantity', 'quantity_min', 'quantity_max', 'unit',
                     'food', 'master_food', 'classification', 'classification_2', 'classification_3', 'foods',
                     'food_relation', 'no_food_reason', 'food_state', 'line_state', 'optional'])
        reader = AmountReader()
        n_done = 0
        for rid, url, dom, ing in con.execute("select id, url, domain, ingredients from recipes where language = 'en'"):
            if rid not in counts:
                continue
            n_done += 1
            if n_done == 1 or n_done % 50000 == 0:
                print('dry run v15: %d / %d recipes…' % (n_done, len(counts)), flush=True)
            tally['recipes'] += 1
            lines, st = [], collections.Counter()
            for stored in json.loads(ing or '[]'):
                if not isinstance(stored, dict):
                    continue
                line, c = line_of(stored, cap, dom, reader)
                if line is None:
                    fail(NO_CAP, rid, stored.get('raw'))
                    continue
                tally['amounts changed by the current loader code'] += any(
                    line[k] != nn(stored.get(k)) for k in AMOUNT_KEYS)
                for b in check_line(line) + check_line_v14(line, cmap):
                    fail(b, rid, stored.get('raw'))
                if line['optional'] != line_optional(stored.get('raw'), stored.get('group')):
                    fail(OPT_RULE, rid, stored.get('raw'))
                if line['optional'] is not c.get('optional'):
                    fail(OPT_CAP, rid, stored.get('raw'))
                lines.append(line); st[line['line_state']] += 1
                tally['lines'] += 1; tally['line_state ' + line['line_state']] += 1
                tally['lines optional true'] += line['optional']
                tally['lines optional true, loader flag false'] += line['optional'] and not stored.get('optional')
                tally['lines optional false, loader flag true'] += (not line['optional']) and bool(stored.get('optional'))
                tally['raw_clean set'] += line['raw_clean'] is not None
                tally['quantity_min set'] += line['quantity_min'] is not None
                tally['several foods'] += line['foods'] is not None
                tally['classification_3 set'] += any(o.get('classification_3') for o in [line] + list(line['foods'] or []))
            want = counts[rid]
            got = {'lines_total': len(lines), **{'lines_' + s: st[s] for s in STATES}}
            if any(int(want[k]) != v for k, v in got.items()):
                fail('recipe counts differ from recipes.tsv', rid, json.dumps(got))
            tally['recipes with every line approved'] += got['lines_approved'] == got['lines_total']
            n_head = heading_lines(lines)                                     # 15 Dec: lines_heading
            tally['recipes with heading share > 0.30'] += heading_overload(n_head, len(lines))
            blob = json.dumps(lines, ensure_ascii=False, sort_keys=False)
            hw.writerow([rid, hashlib.sha256(blob.encode('utf-8')).hexdigest()])
            if rid in sample_ids:
                sj.write(json.dumps({'id': rid, 'url': url, **got, 'lines_heading': n_head, 'ingredients': lines}, ensure_ascii=False) + '\n')
                for n, l in enumerate(lines, 1):
                    sw.writerow([rid, url, n, l['raw'], l['quantity'], l['quantity_min'], l['quantity_max'], l['unit'],
                                 l['food'], l['master_food'], l['classification'], l['classification_2'],
                                 l['classification_3'],
                                 ' | '.join('%s -> %s (%s)' % (f['food'], f['master_food'], f['food_state'])
                                            for f in l['foods'] or []),
                                 l['food_relation'], l['no_food_reason'], l['food_state'], l['line_state'],
                                 l['optional']])
    con.close()
    n_recipes = tally['recipes']
    n_hold = tally['recipes with heading share > 0.30']
    hold_pct = ('%.2f%%' % (100.0 * n_hold / n_recipes)) if n_recipes else 'n/a'
    with open(os.path.join(outdir, 'summary.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['measure', 'value'])
        w.writerow(['writer', 'ingredient_json_write_v15.py'])
        w.writerow(['capture run', run]); w.writerow(['capture recipes (recipes.tsv)', len(counts)])
        for k, v in tally.items():
            w.writerow([k, v])
        # PO 15 Dec: push-hold heading share must be obvious in the dry-run summary (count + %).
        w.writerow(['PUSH HOLD heading share > 30% (recipe count)', n_hold])
        w.writerow(['PUSH HOLD heading share > 30% (percent of recipes)', hold_pct])
        w.writerow(['PUSH HOLD rule', 'lines_heading / lines_total > 0.30; same hold as push_supabase.ready'])
        w.writerow(['master files changed since capture or leftover', len(master_diffs)])
        for k in CHECKS:
            w.writerow(['FAILED: ' + k, problems[k]])
    with open(os.path.join(outdir, 'problems.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['check', 'recipe_id', 'detail'])
        for k, ex in examples.items():
            for rid, d in ex:
                w.writerow([k, rid, d])
    return tally, problems


def new_lines(ing_json, cap, reader=None, domain=None):
    lines, st = [], collections.Counter()
    for stored in json.loads(ing_json or '[]'):
        if not isinstance(stored, dict):
            continue
        line, _ = line_of(stored, cap, domain, reader)
        if line is None:
            return None, None
        lines.append(line); st[line['line_state']] += 1
    return lines, st


# ---------- write / rollback (v4, v13) ----------

LOOPS = ('com.recipe-global-database.capture-loop', 'com.recipe-global-database.remeasure-loop',
         'com.recipe-global-database.catalogue-loop')
NEW_COLS = (('lines_total', 'INTEGER'), ('lines_approved', 'INTEGER'), ('lines_unknown', 'INTEGER'),
            ('lines_reject', 'INTEGER'), ('lines_pending', 'INTEGER'), ('lines_heading', 'INTEGER'),
            ('valued_at', 'TEXT'))


def refuse(msg):
    sys.exit('NOT WRITTEN: ' + msg)


def loaded_loops():
    import subprocess
    out = subprocess.run(['launchctl', 'list'], capture_output=True, text=True).stdout
    return [l for l in LOOPS if l in out]


def guard(db, real, live=DB):
    if os.path.realpath(db) == os.path.realpath(live):
        if not real:
            refuse('state/phase5.db needs --real (the PO\'s write go)')
        loops = loaded_loops()
        if loops:
            refuse('launchd jobs still loaded: %s (no load may run during the write)' % ', '.join(loops))


def ensure_tables(con):
    have = {r[1] for r in con.execute('PRAGMA table_info(recipes)')}
    for col, kind in NEW_COLS:
        if col not in have:
            con.execute('ALTER TABLE recipes ADD COLUMN %s %s' % (col, kind))
    con.execute('CREATE TABLE IF NOT EXISTS stage7_before_image (recipe_id TEXT, url TEXT, ingredients TEXT, '
                'stamp TEXT, valued_at TEXT, PRIMARY KEY (recipe_id, stamp))')
    con.execute('CREATE TABLE IF NOT EXISTS stage7_runs (stamp TEXT PRIMARY KEY, valued_at TEXT, capture_run TEXT, '
                'inputs_sha256 TEXT, recipes_written INTEGER, recipes_skipped INTEGER)')


def write(run, db, backup, hashes, outdir, real=False, stamp=None, live=DB):
    """v13 write. Same refusals; not run by this build."""
    from datetime import datetime, timezone
    guard(db, real, live)
    if not backup or not os.path.exists(backup):
        refuse('no backup at %s' % backup)
    count = lambda p: sqlite3.connect('file:%s?mode=ro' % p, uri=True).execute('select count(*) from recipes').fetchone()[0]
    if count(backup) != count(db):
        refuse('backup holds %d recipes, %s holds %d' % (count(backup), db, count(db)))
    if not hashes or not os.path.exists(hashes):
        refuse('no dry-run hashes at %s' % hashes)
    with open(hashes, encoding='utf-8', newline='') as fh:
        planned = {r['id']: r['sha256'] for r in csv.DictReader(fh)}
    cap, counts, _ = load_capture(run)
    inputs = os.path.join(run, 'inputs.csv')
    inputs_sha = hashlib.sha256(open(inputs, 'rb').read()).hexdigest() if os.path.exists(inputs) else ''
    valued_at = datetime.now(timezone.utc).isoformat(); stamp = stamp or valued_at
    os.makedirs(outdir, exist_ok=True)
    written, skipped, reader = 0, [], AmountReader()
    con = sqlite3.connect(db, isolation_level=None)
    con.execute('BEGIN IMMEDIATE')
    try:
        ensure_tables(con)
        last = 0
        while True:
            rows = con.execute("select rowid, id, url, domain, ingredients from recipes where rowid > ? and language = 'en' "
                               "order by rowid limit 5000", (last,)).fetchall()
            if not rows:
                break
            last = rows[-1][0]
            for _, rid, url, dom, ing in rows:
                if rid not in counts:
                    continue
                lines, st = new_lines(ing, cap, reader, dom)
                if lines is None:
                    skipped.append([rid, url, 'a line has no capture line']); continue
                blob = json.dumps(lines, ensure_ascii=False)
                if hashlib.sha256(blob.encode('utf-8')).hexdigest() != planned.get(rid):
                    skipped.append([rid, url, 'new JSON differs from the dry run']); continue
                con.execute('INSERT OR REPLACE INTO stage7_before_image VALUES (?, ?, ?, ?, ?)',
                            (rid, url, ing, stamp, valued_at))
                con.execute('UPDATE recipes SET ingredients = ?, lines_total = ?, lines_approved = ?, lines_unknown = ?, '
                            'lines_reject = ?, lines_pending = ?, lines_heading = ?, valued_at = ? WHERE id = ?',
                            (blob, len(lines), st['approved'], st['unknown'], st['reject'], st['pending'],
                             heading_lines(lines), valued_at, rid))
                written += 1
        if written + len(skipped) != len(counts):
            con.execute('ROLLBACK')
            refuse('written %d + skipped %d != capture recipes %d; rolled back' % (written, len(skipped), len(counts)))
        con.execute('INSERT INTO stage7_runs VALUES (?, ?, ?, ?, ?, ?)',
                    (stamp, valued_at, run, inputs_sha, written, len(skipped)))
        con.execute('COMMIT')
    except BaseException:
        if con.in_transaction:
            con.execute('ROLLBACK')
        raise
    with open(os.path.join(outdir, 'write-skipped.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['recipe_id', 'url', 'why']); w.writerows(skipped)
    print('write %s: %d recipes written, %d skipped (%s); valued_at %s' % (
        stamp, written, len(skipped), os.path.join(outdir, 'write-skipped.csv'), valued_at))
    return written, skipped


def rollback(db, stamp, outdir, real=False, live=DB):
    guard(db, real, live)
    os.makedirs(outdir, exist_ok=True)
    n, skipped = 0, []
    con = sqlite3.connect(db, isolation_level=None)
    con.execute('BEGIN IMMEDIATE')
    try:
        for rid, url, ing, at in con.execute('select recipe_id, url, ingredients, valued_at from stage7_before_image '
                                             'where stamp = ?', (stamp,)).fetchall():
            now = con.execute('select valued_at from recipes where id = ?', (rid,)).fetchone()
            if now is None or now[0] != at:
                skipped.append([rid, url, at, now[0] if now else 'recipe gone']); continue
            con.execute('UPDATE recipes SET ingredients = ?, lines_total = NULL, lines_approved = NULL, '
                        'lines_unknown = NULL, lines_reject = NULL, lines_pending = NULL, lines_heading = NULL, valued_at = NULL '
                        'WHERE id = ?', (ing, rid))
            n += 1
        con.execute('COMMIT')
    except BaseException:
        if con.in_transaction:
            con.execute('ROLLBACK')
        raise
    with open(os.path.join(outdir, 'rollback-skipped.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['recipe_id', 'url', 'valued_at_of_the_write', 'valued_at_now']); w.writerows(skipped)
    print('rollback %s: %d recipes restored, %d not (changed since the write)' % (stamp, n, len(skipped)))
    return n, skipped


def write_sample(run, outdir, db=DB, sample_n=40, seed=22):
    """Build Stage 7 JSON for a fresh random sample only (no full-corpus hashes/summary). PO review."""
    os.makedirs(outdir, exist_ok=True)
    cap, counts, _bad = load_capture(run)
    rnd = random.Random(seed)
    sample_ids = set(rnd.sample(sorted(counts), min(sample_n, len(counts))))
    con = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
    reader = AmountReader()
    n_out = 0
    with open(os.path.join(outdir, 'sample-recipes.jsonl'), 'w', encoding='utf-8') as sj, \
            open(os.path.join(outdir, 'sample-recipes.csv'), 'w', newline='', encoding='utf-8') as sc:
        sw = csv.writer(sc)
        sw.writerow(['recipe_id', 'url', 'line_no', 'raw', 'quantity', 'quantity_min', 'quantity_max', 'unit',
                     'food', 'master_food', 'classification', 'classification_2', 'classification_3', 'foods',
                     'food_relation', 'no_food_reason', 'food_state', 'line_state', 'optional'])
        for rid, url, dom, ing in con.execute("select id, url, domain, ingredients from recipes where language = 'en'"):
            if rid not in sample_ids:
                continue
            lines, st = [], collections.Counter()
            for stored in json.loads(ing or '[]'):
                if not isinstance(stored, dict):
                    continue
                line, _c = line_of(stored, cap, dom, reader)
                if line is None:
                    continue
                lines.append(line)
                st[line['line_state']] += 1
            got = {'lines_total': len(lines), **{'lines_' + s: st[s] for s in STATES}}
            n_head = heading_lines(lines)
            sj.write(json.dumps({'id': rid, 'url': url, **got, 'lines_heading': n_head,
                                 'sample_seed': seed, 'ingredients': lines}, ensure_ascii=False) + '\n')
            for n, l in enumerate(lines, 1):
                sw.writerow([rid, url, n, l['raw'], l['quantity'], l['quantity_min'], l['quantity_max'], l['unit'],
                             l['food'], l['master_food'], l['classification'], l['classification_2'],
                             l['classification_3'],
                             ' | '.join('%s -> %s (%s)' % (f['food'], f['master_food'], f['food_state'])
                                        for f in l['foods'] or []),
                             l['food_relation'], l['no_food_reason'], l['food_state'], l['line_state'],
                             l['optional']])
            n_out += 1
    con.close()
    with open(os.path.join(outdir, 'sample-meta.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['measure', 'value'])
        w.writerow(['writer', 'ingredient_json_write_v15.py write_sample'])
        w.writerow(['capture run', run])
        w.writerow(['sample_seed', seed])
        w.writerow(['sample_n', n_out])
    print('sample: %d recipes (seed %d) -> %s' % (n_out, seed, outdir), flush=True)
    return n_out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('run', help='leftover folder (lines.jsonl, recipes.tsv, masters-files.csv) of a v3_14 run')
    ap.add_argument('outdir')
    ap.add_argument('--db', default=DB)
    ap.add_argument('--write', action='store_true', help='write --db (default: dry run)')
    ap.add_argument('--backup'); ap.add_argument('--hashes', help="the dry run's recipe-hashes.csv")
    ap.add_argument('--stamp'); ap.add_argument('--real', action='store_true', help='needed for state/phase5.db')
    ap.add_argument('--rollback', metavar='STAMP')
    ap.add_argument('--sample-only', action='store_true',
                    help='write a fresh sample JSONL/CSV only (no full dry run); use with --sample-seed')
    ap.add_argument('--sample-seed', type=int, default=22, help='RNG seed for the sample set (default 22)')
    ap.add_argument('--sample-n', type=int, default=40, help='recipes in the sample (default 40)')
    a = ap.parse_args(argv)
    print('v15: word lists + UNITS + QUALIFIERS + masters (masters_io_v15); Phase 3 dictionary cut…', flush=True)
    setup()
    if a.rollback:
        rollback(a.db, a.rollback, a.outdir, a.real)
    elif a.write:
        write(a.run, a.db, a.backup, a.hashes, a.outdir, a.real, a.stamp)
    elif a.sample_only:
        write_sample(a.run, a.outdir, a.db, sample_n=a.sample_n, seed=a.sample_seed)
    else:
        print('v15: dry run (little output until summary)…', flush=True)
        tally, problems = dry_run(a.run, a.outdir, a.db, sample_n=a.sample_n, seed=a.sample_seed)
        n, ok = tally['recipes'], tally['recipes with every line approved']
        pct = '%.1f%%' % (100.0 * ok / n) if n else 'n/a'
        hold = tally['recipes with heading share > 0.30']
        hold_pct = '%.2f%%' % (100.0 * hold / n) if n else 'n/a'
        print('recipes %d, lines %d; every line approved %d (%s); failed checks: %s' % (
            n, tally['lines'], ok, pct, {k: v for k, v in problems.items() if v} or 'none'))
        print('PUSH HOLD (heading share > 30%%): %d of %d recipes (%s) — held at push_supabase.ready' % (
            hold, n, hold_pct))


if __name__ == '__main__':
    main()
