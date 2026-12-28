"""Stage 7 write tool (backlog #180, INV-0293): the agreed line JSON for every English recipe (v8 §6.7.3 item 1).

v4 (PO 7 Dec, "build that"; CURSOR-STRING-CONSOLIDATION-06DEC2026.md §5.2). Copy of ingredient_json_write_v3.py with:
  - AmountReader `known` = the master foods (the capture's load_masters, the same rows the capture reads), not the
    Phase 3 dictionary (recipes.db ingredients / recipe_ingredients, phase4.db phrase_memory);
  - unit_from_capture_food: the unit is a printed word that is not part of the capture's food.
    `2 bay leaves` (capture food `bay leaves`): no unit. `12 asparagus stalks` (capture food `asparagus`): unit `stalks`.
Still read at run time by ingredient_lines_v3 (consolidation step 1, not in this version): app_foods, approved_foods,
food_counts, phrase_scan_v3.index.

Builds each stored ingredient line in the shape of ingredient-cleanup/CC-INGREDIENT-JSON-STRUCTURE-13NOV2026.md §2
(agreed 22 Nov) from two inputs:
  - state/phase5.db `recipes` (read-only): the loader keys of each line (raw, amounts, group, optional);
  - one capture run folder (lines.jsonl keyed by the whitespace-normalised raw; recipes.tsv with the line counts).

DRY RUN (default): nothing is written to any database. It writes, into OUTDIR:
  summary.csv           counts: recipes, lines, states, and every check below
  problems.csv          up to 20 examples per failed check
  sample-recipes.csv    every line of 40 recipes drawn at random (seed 22), one row per line, to read
  sample-recipes.jsonl  the same 40 recipes as the full new JSON
  recipe-hashes.csv     id, sha256 of the new ingredients JSON (for the later --real run to compare against)

Checks, per line: the key set equals §2 (and per item of `foods`); no empty string; none of the removed keys;
a capture line exists for the raw. Per recipe: lines_* counts equal the capture recipes.tsv.

Amounts (#537, route B): the amount keys of each line come from the current loader code run on `raw` (AmountReader),
not from the stored line, which was loaded before that code; the stored amounts are kept only where the current code
reads none (#546).

`amounts` (sums) comes from loader v2 (#541). Amounts on food items: set when every food of the line prints its own amount (`phase5/item_amounts.py`, 25 Nov); otherwise null,
and the line keeps the loader's stored amount. `classification_3` is null (the masters have no such column yet,
#166). `unclear` is never set (the capture does not read not-main/UNCLEAR.csv).

WRITE (--write, v8 §6.7.3 item 1, modelled on phase5/cleanup_write.py): writes the database given with --db.
  Refuses unless: --backup exists and holds as many recipes as --db; --hashes (the dry run's recipe-hashes.csv)
  exists; for state/phase5.db, --real is given (the PO's write go) and no launchd loop is loaded.
  In one transaction, per recipe of the capture run: the new JSON is rebuilt and must hash to the dry run's value
  (else the recipe is skipped and listed); the stored ingredients are kept in `stage7_before_image`; the recipe gets
  `ingredients`, `lines_total`, `lines_approved`, `lines_unknown`, `lines_reject`, `lines_pending`, `valued_at`.
  `unread` and the line count are not changed. written + skipped must equal the run's recipes, else all is rolled
  back. One row in `stage7_runs` (stamp, valued_at, capture run, sha256 of its inputs.csv, counts).
ROLLBACK (--rollback STAMP): puts back `ingredients` from `stage7_before_image` and clears the new columns, only where
  `valued_at` still equals the write's; others are listed in OUTDIR/rollback-skipped.csv.

Dry run (~7 GB memory; reads the 1.5 GB lines.jsonl):
  venv/bin/python -I phase5/ingredient_json_write_v4.py ingredient-cleanup/capture-v3/OUT/run-06DEC-v3_8/leftover \\
      ingredient-cleanup/stage7-dry-run-07DEC-v4
"""
import argparse, collections, csv, hashlib, json, os, random, re, sqlite3, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
CAPTURE = os.path.join(ROOT, 'ingredient-cleanup', 'capture-v3')
from phase5.raw_clean import clean_raw, needs_clean_raw                 # noqa: E402
from phase5.quantities import parse_quantity                           # noqa: E402
from phase5.item_amounts_v3 import item_amounts                         # noqa: E402  #541
from phase5.ingredient_lines_v3 import COUNT_UNIT                       # noqa: E402  P5-R63 count words
from phase5.lines_v3 import std_unit                                    # noqa: E402

DB = os.path.join(ROOT, 'state', 'phase5.db')

LINE_KEYS = ('raw', 'raw_clean', 'quantity', 'quantity_min', 'quantity_max', 'unit', 'unit_standard', 'amounts',
             'alt_quantity', 'alt_unit', 'alt_unit_standard', 'alt2_quantity', 'alt2_unit', 'alt2_unit_standard',
             'group', 'optional', 'phrase', 'food', 'qualifiers', 'master_food', 'classification', 'classification_2',
             'classification_3', 'foods', 'food_relation', 'structure', 'no_food_reason', 'food_state', 'line_state')
ITEM_KEYS = ('quantity', 'quantity_min', 'quantity_max', 'unit', 'unit_standard', 'phrase', 'food', 'qualifiers',
             'master_food', 'classification', 'classification_2', 'classification_3', 'food_state')
LOADER_KEYS = ('quantity', 'unit', 'unit_standard', 'alt_quantity', 'alt_unit', 'alt_unit_standard',
               'alt2_quantity', 'alt2_unit', 'alt2_unit_standard', 'group')
AMOUNT_KEYS = LOADER_KEYS[:-1]                                                   # all but group
FOOD_KEYS = ('phrase', 'food', 'master_food', 'classification', 'classification_2')
REMOVED = ('prep', 'word', 'phrases', 'pile', 'value', 'decided_by', 'state', 'occurrences')
STATES = ('approved', 'unknown', 'reject', 'pending')
NOT_FOOD_FILES = ('NON-INGREDIENT.csv', 'IGNORE.csv')

ws = lambda s: ' '.join((s or '').split())                                      # same key as the capture

# PO 10 Dec: JSON optional is true when the line is optional. A preparation that is optionally done,
# or a note that only points at suggestions, does not make the food optional.
_OPTIONAL_WORD = re.compile(r'\boptional\b', re.I)
_START_OPTIONAL = re.compile(r'^\s*[\(\[]?\s*(?:optionally|suggested|suggestions?)\b', re.I)
_SUGGESTED_ROLE = re.compile(r'\bsuggested\s+(?:toppings?|additions?|accompaniments?|garnishes?)\b', re.I)
_OMITTED = re.compile(r'\b(?:can\s+)?optionally\s+(?:be\s+)?omitted\b', re.I)
_SERVING_MORE = re.compile(r'\bplus more\b.*\boptional\b', re.I)


def json_optional(stored):
    """JSON optional: stored flag, the word optional, or a line that marks the food itself optional.
    A required food stays required when optionally changes only its preparation or adds another food,
    and when optional applies only to more of the same food for serving."""
    raw = stored.get('raw') or ''
    if _SERVING_MORE.search(raw):
        return False
    if stored.get('optional') or _OPTIONAL_WORD.search(raw):
        return True
    if _OMITTED.search(raw) or _START_OPTIONAL.search(raw) or _SUGGESTED_ROLE.search(raw):
        return True
    return False


def nn(v):
    """Empty string -> null (JSON SSOT §2: never "")."""
    return None if v == '' else v


def food_state(item):
    """The capture's food_state() (CC__capture_v3_2.py:979) read from the item's own keys: no master row -> unknown;
    a NOT FOOD row -> reject; any other master row -> approved."""
    if not item.get('master_food'):
        return 'unknown'
    if (item.get('classification') or '').upper().startswith(('NOT FOOD', 'NON-FOOD')):
        return 'reject'
    return 'approved'


def build_item(c):
    out = {'quantity': None, 'quantity_min': None, 'quantity_max': None, 'unit': None, 'unit_standard': None,
           **{k: nn(c.get(k)) for k in FOOD_KEYS}, 'qualifiers': list(c.get('qualifiers') or []),
           'classification_3': None, 'food_state': food_state(c)}
    return {k: out[k] for k in ITEM_KEYS}


def master_foods():
    """Food name -> food name, lower case, from the masters the capture reads (load_masters: mapped first, then
    top level). Rows of NON-INGREDIENT.csv, IGNORE.csv and the NOT FOOD / NON-FOOD / NON-INGREDIENT classes are left out."""
    if CAPTURE not in sys.path:
        sys.path.insert(0, CAPTURE)
    from CC__capture_body_v3_8 import load_masters
    known = {}
    for r in load_masters().values():
        cl = str(r.get('classification') or '').upper()
        if r.get('file') in NOT_FOOD_FILES or cl.startswith(('NOT FOOD', 'NON-FOOD', 'NON-INGREDIENT')):
            continue
        f = ws(r.get('food')).lower()
        if f:
            known[f] = f
    return known


class AmountReader:
    """The amount keys the current loader code gives for a printed line (#537, route B): phase5.line_rules.apply then
    phase5.ingredient_lines.extract, as phase5/loader.py does (loader.py:463-468). Cached by (domain rules, text, group).
    v4: `known` = master_foods()."""

    def __init__(self, known=None):
        from phase5.ingredient_lines_v3 import extract          # loader v2 copy, versioned 6 Dec
        from phase5 import line_rules_v3 as line_rules           # loader v2 (#97), copy 6 Dec
        self.known = master_foods() if known is None else known
        self.extract, self.rules, self.cache = extract, line_rules, {}

    def __call__(self, domain, raw, group):
        text, _ = self.rules.apply(domain or '', raw or '')
        key = (text, group)
        if key not in self.cache:
            e = self.extract(text, group, self.known)
            self.cache[key] = {**{k: e.get(k) for k in AMOUNT_KEYS}, 'amounts': e.get('amounts')}
        return self.cache[key]


def amounts_of(stored, fresh):
    """All amount keys from one source: the current loader reading when it reads any amount on the line (#537),
    else the stored line (the store keeps an amount the current code loses: #546)."""
    src = fresh if fresh and (any(nn(fresh.get(k)) for k in AMOUNT_KEYS) or fresh.get('amounts')) else stored
    return {**{k: nn(src.get(k)) for k in AMOUNT_KEYS}, 'amounts': (fresh or {}).get('amounts') if src is fresh else None}


def is_count_word(w):
    return bool(w) and COUNT_UNIT.fullmatch(' ' + w) is not None


def unit_from_capture_food(amt, raw, cap):
    """PO 7 Dec: the unit is a printed word that is not part of the capture's food (one-food lines only).
    A count-word unit that is the last word of the capture's food and printed once on the line is dropped:
    `2 bay leaves`, food `bay leaves` -> no unit. Printed twice, the first is the unit: `2 leaves bay leaves` keeps
    `leaves`. Not the last word, the unit stays: `small bunch coriander` keeps `bunch`.
    No unit and a count word printed right after the capture's food -> that word is the unit:
    `12 asparagus stalks`, food `asparagus` -> unit `stalks`."""
    food = ws(cap.get('food') or cap.get('phrase')).lower()       # `food`: the capture already took the unit off
    if not food or cap.get('foods') or cap.get('no_food_reason'):  # (`small bunch coriander` -> `small coriander`)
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
        return {**amt, 'unit': m.group(1), 'unit_standard': std_unit(m.group(1))}
    return amt


def build_line(stored, cap, fresh=None):
    """One line in the JSON SSOT §2 shape. stored: the line as in phase5.db; cap: its capture line (lines.jsonl);
    fresh: the current loader reading of its amounts (AmountReader), or None to keep the stored amounts."""
    raw = stored.get('raw')
    amt = unit_from_capture_food(amounts_of(stored, fresh), raw, cap)
    qmin, qmax = parse_quantity(amt['quantity'])
    out = {'raw': raw, 'raw_clean': nn(clean_raw(raw)) if raw and needs_clean_raw(raw) else None,   # *** -> '' -> null
           'quantity_min': qmin, 'quantity_max': qmax,
           'optional': json_optional(stored), 'group': nn(stored.get('group')), **amt}     # amt holds amounts (#541)
    line_state = cap.get('state')
    no_food = cap.get('no_food_reason') or None
    if cap.get('foods'):
        out.update({k: None for k in FOOD_KEYS}, qualifiers=[], classification_3=None, food_state=None,
                   foods=[build_item(c) for c in cap['foods']], food_relation=nn(cap.get('food_relation')),
                   structure=nn(cap.get('structure')))
        per = item_amounts(raw, [c.get('phrase') for c in cap['foods']])          # #541: each food its own amount
        if per:                                                                   # JSON SSOT §2: on the items, the
            for it, (q, u, us) in zip(out['foods'], per):                         # line's quantity / unit null
                lo, hi = parse_quantity(q)
                it.update(quantity=q, unit=u, unit_standard=us, quantity_min=lo, quantity_max=hi)
            out.update(quantity=None, unit=None, unit_standard=None, quantity_min=None, quantity_max=None)
    else:
        out.update({k: nn(cap.get(k)) for k in FOOD_KEYS}, qualifiers=list(cap.get('qualifiers') or []),
                   classification_3=None, foods=None, food_relation=None, structure=None,
                   food_state=None if (no_food or line_state == 'pending') else food_state(cap))
        if no_food:
            out.update(phrase=None, food=None, master_food=None)
    out.update(no_food_reason=no_food, line_state=line_state)
    return {k: out[k] for k in LINE_KEYS}


def check_line(line):
    """Names of the checks this line fails ([] when none)."""
    bad = []
    if tuple(line) != LINE_KEYS:
        bad.append('line key set differs from JSON SSOT §2')
    if any(k in line for k in REMOVED):
        bad.append('removed key present')
    vals = [line] + list(line.get('foods') or [])
    if any(v == '' for d in vals for k, v in d.items() if k != 'raw'):                # raw is never changed (an empty printed line stays '')
        bad.append('empty string value')
    if any(tuple(it) != ITEM_KEYS for it in line.get('foods') or []):
        bad.append('food item key set differs from JSON SSOT §2')
    if line['line_state'] not in STATES:
        bad.append('line_state not one of %s' % '/'.join(STATES))
    return bad


def load_capture(run):
    cap = {}
    with open(os.path.join(run, 'lines.jsonl'), encoding='utf-8') as fh:
        for l in fh:
            d = json.loads(l)
            cap[ws(d['raw'])] = d
    with open(os.path.join(run, 'recipes.tsv'), encoding='utf-8', newline='') as fh:
        counts = {r['id']: r for r in csv.DictReader(fh)}
    return cap, counts


def dry_run(run, outdir, db=DB, sample_n=40, seed=22):
    os.makedirs(outdir, exist_ok=True)
    cap, counts = load_capture(run)
    rnd = random.Random(seed)
    sample_ids = set(rnd.sample(sorted(counts), min(sample_n, len(counts))))
    tally, problems, examples = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    con = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
    with open(os.path.join(outdir, 'recipe-hashes.csv'), 'w', newline='', encoding='utf-8') as hfh, \
            open(os.path.join(outdir, 'sample-recipes.jsonl'), 'w', encoding='utf-8') as sj, \
            open(os.path.join(outdir, 'sample-recipes.csv'), 'w', newline='', encoding='utf-8') as sc:
        hw, sw = csv.writer(hfh), csv.writer(sc)
        hw.writerow(['id', 'sha256'])
        sw.writerow(['recipe_id', 'url', 'line_no', 'raw', 'quantity', 'quantity_min', 'quantity_max', 'unit',
                     'food', 'master_food', 'classification', 'classification_2', 'foods', 'food_relation',
                     'no_food_reason', 'food_state', 'line_state'])
        reader = AmountReader()
        n_done = 0
        for rid, url, dom, ing in con.execute("select id, url, domain, ingredients from recipes where language = 'en'"):
            if rid not in counts:                                                 # not in the capture run (T29)
                continue
            n_done += 1
            if n_done == 1 or n_done % 50000 == 0:
                print('dry run: %d / %d recipes…' % (n_done, len(counts)), flush=True)
            tally['recipes'] += 1
            lines, st = [], collections.Counter()
            for stored in json.loads(ing or '[]'):
                if not isinstance(stored, dict):
                    continue
                c = cap.get(ws(stored.get('raw')))
                if c is None:
                    problems['no capture line for the raw'] += 1
                    if len(examples['no capture line for the raw']) < 20:
                        examples['no capture line for the raw'].append((rid, stored.get('raw')))
                    continue
                fresh = reader(dom, stored.get('raw'), stored.get('group'))
                line = build_line(stored, c, fresh)
                tally['amounts changed by the current loader code'] += any(
                    line[k] != nn(stored.get(k)) for k in AMOUNT_KEYS)
                for b in check_line(line):
                    problems[b] += 1
                    if len(examples[b]) < 20:
                        examples[b].append((rid, stored.get('raw')))
                lines.append(line); st[line['line_state']] += 1
                tally['lines'] += 1; tally['line_state ' + line['line_state']] += 1
                tally['raw_clean set'] += line['raw_clean'] is not None
                tally['quantity_min set'] += line['quantity_min'] is not None
                tally['several foods'] += line['foods'] is not None
            want = counts[rid]
            got = {'lines_total': len(lines), **{'lines_' + s: st[s] for s in STATES}}
            if any(int(want[k]) != v for k, v in got.items()):
                problems['recipe counts differ from recipes.tsv'] += 1
                if len(examples['recipe counts differ from recipes.tsv']) < 20:
                    examples['recipe counts differ from recipes.tsv'].append((rid, json.dumps(got)))
            tally['recipes with every line approved'] += got['lines_approved'] == got['lines_total']
            blob = json.dumps(lines, ensure_ascii=False, sort_keys=False)
            hw.writerow([rid, hashlib.sha256(blob.encode('utf-8')).hexdigest()])
            if rid in sample_ids:
                sj.write(json.dumps({'id': rid, 'url': url, **got, 'ingredients': lines}, ensure_ascii=False) + '\n')
                for n, l in enumerate(lines, 1):
                    sw.writerow([rid, url, n, l['raw'], l['quantity'], l['quantity_min'], l['quantity_max'], l['unit'],
                                 l['food'], l['master_food'], l['classification'], l['classification_2'],
                                 ' | '.join('%s -> %s (%s)' % (f['food'], f['master_food'], f['food_state'])
                                            for f in l['foods'] or []),
                                 l['food_relation'], l['no_food_reason'], l['food_state'], l['line_state']])
    con.close()
    with open(os.path.join(outdir, 'summary.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['measure', 'value'])
        w.writerow(['capture run', run]); w.writerow(['capture recipes (recipes.tsv)', len(counts)])
        for k, v in tally.items():
            w.writerow([k, v])
        for k in ('line key set differs from JSON SSOT §2', 'food item key set differs from JSON SSOT §2',
                  'removed key present', 'empty string value', 'line_state not one of approved/unknown/reject/pending',
                  'no capture line for the raw', 'recipe counts differ from recipes.tsv'):
            w.writerow(['FAILED: ' + k, problems[k]])
    with open(os.path.join(outdir, 'problems.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['check', 'recipe_id', 'detail'])
        for k, ex in examples.items():
            for rid, d in ex:
                w.writerow([k, rid, d])
    return tally, problems


# ---------- write / rollback ----------

LOOPS = ('com.recipe-global-database.capture-loop', 'com.recipe-global-database.remeasure-loop',
         'com.recipe-global-database.catalogue-loop')
NEW_COLS = (('lines_total', 'INTEGER'), ('lines_approved', 'INTEGER'), ('lines_unknown', 'INTEGER'),
            ('lines_reject', 'INTEGER'), ('lines_pending', 'INTEGER'), ('valued_at', 'TEXT'))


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


def new_lines(ing_json, cap, reader=None, domain=None):
    """The recipe's lines in the §2 shape and its state counts; None when a line has no capture line."""
    lines, st = [], collections.Counter()
    for stored in json.loads(ing_json or '[]'):
        if not isinstance(stored, dict):
            continue
        c = cap.get(ws(stored.get('raw')))
        if c is None:
            return None, None
        line = build_line(stored, c, reader(domain, stored.get('raw'), stored.get('group')) if reader else None)
        lines.append(line); st[line['line_state']] += 1
    return lines, st


def write(run, db, backup, hashes, outdir, real=False, stamp=None, live=DB):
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
    cap, counts = load_capture(run)
    inputs = os.path.join(run, 'inputs.csv')
    inputs_sha = hashlib.sha256(open(inputs, 'rb').read()).hexdigest() if os.path.exists(inputs) else ''
    valued_at = datetime.now(timezone.utc).isoformat(); stamp = stamp or valued_at   # PO 26 Nov: same form as the other dates (#212)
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
                            'lines_reject = ?, lines_pending = ?, valued_at = ? WHERE id = ?',
                            (blob, len(lines), st['approved'], st['unknown'], st['reject'], st['pending'], valued_at, rid))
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
                        'lines_unknown = NULL, lines_reject = NULL, lines_pending = NULL, valued_at = NULL '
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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('run', help='capture run folder (lines.jsonl, recipes.tsv)')
    ap.add_argument('outdir')
    ap.add_argument('--db', default=DB)
    ap.add_argument('--write', action='store_true', help='write --db (default: dry run)')
    ap.add_argument('--backup'); ap.add_argument('--hashes', help="the dry run's recipe-hashes.csv")
    ap.add_argument('--stamp'); ap.add_argument('--real', action='store_true', help='needed for state/phase5.db')
    ap.add_argument('--rollback', metavar='STAMP')
    a = ap.parse_args(argv)
    if a.rollback:
        rollback(a.db, a.rollback, a.outdir, a.real)
    elif a.write:
        write(a.run, a.db, a.backup, a.hashes, a.outdir, a.real, a.stamp)
    else:
        tally, problems = dry_run(a.run, a.outdir, a.db)
        n, ok = tally['recipes'], tally['recipes with every line approved']
        pct = '%.1f%%' % (100.0 * ok / n) if n else 'n/a'
        print('recipes %d, lines %d; every line approved %d (%s); failed checks: %s' % (
            n, tally['lines'], ok, pct, dict(problems) or 'none'))


if __name__ == '__main__':
    main()
