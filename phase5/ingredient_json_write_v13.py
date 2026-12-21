"""Stage 7 write tool, v13 — optional align (11 Dec 2026).

Build prompt: ingredient-cleanup/CC-PROMPT-optional-align-v3_12-11DEC2026.md. Capture of this change: v3_12
(CC__capture_v3_12.py, leftover_pass_v10.py). Writer v12 stays the writer for older runs; v4, v12 and
`json_optional` are not edited and not called on this path.

v12 setup (word lists, UNITS, QUALIFIERS, masters only, Phase 3 dictionary killed), then:
  1. JSON `optional` = phase5.line_optional.line_optional(stored raw, stored group). The loader flag is not an input.
  2. The capture reading is looked up by phase5.optional_line_key.line_key: whitespace-normalised printed line plus
     that recipe line's optional mark; on a `Header,` line also the recipe's site (`domain` of the stored recipe
     row). A boarshead.com `Header,` reading stays on boarshead.com.
  3. That lookup is used when readings are loaded (load_capture), in the dry run, and in new_lines for a later
     --write. The v4 amount, unit, hash, key-set and recipes.tsv count checks are kept.
  4. Dry-run checks over every recipe line: JSON `optional` equals line_optional(raw, group); JSON `optional`
     equals the looked-up capture record's `optional`; every capture record carries `optional` true or false.

The functions below are copies of v4 `build_line`, `load_capture`, `dry_run`, `new_lines` and `write` with only
those changes. Every other v4 helper is read from the v4 module at call time, so the v6 / v7 / v11 / v12 patches
(AmountReader, item_amounts, build-line unit standards, std_unit, masters) apply as they do under v12.

Dry run (no --write: writes only OUTDIR):
  venv/bin/python -I phase5/ingredient_json_write_v13.py \\
      ingredient-cleanup/capture-v3/run-11DEC-v3_12-optional-align/leftover \\
      ingredient-cleanup/stage7-dry-run-11DEC-v13-optional-align
Test: phase5/test_ingredient_json_write_v13.py
"""
import argparse, collections, csv, hashlib, json, os, random, sqlite3, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from phase5 import ingredient_json_write_v4 as W4                       # noqa: E402
from phase5 import ingredient_json_write_v7 as W7                       # noqa: E402
from phase5 import ingredient_json_write_v11 as W11                     # noqa: E402
from phase5 import ingredient_json_write_v12 as W12                     # noqa: E402
from phase5.line_optional import line_optional                          # noqa: E402
from phase5.optional_line_key import line_key, record_key               # noqa: E402

DB = W4.DB
OPT_RULE = 'JSON optional differs from line_optional(raw, group)'
OPT_CAP = 'JSON optional differs from the looked-up capture record'
NO_CAP = 'no capture line for the raw'
CHECKS = ('line key set differs from JSON SSOT §2', 'food item key set differs from JSON SSOT §2',
          'removed key present', 'empty string value', 'line_state not one of approved/unknown/reject/pending',
          NO_CAP, 'recipe counts differ from recipes.tsv', OPT_RULE, OPT_CAP,
          'capture records without optional true or false')


def stored_key(stored, domain):
    """The capture key of one stored recipe line: printed line + its own optional mark (+ site on `Header,`)."""
    opt = line_optional(stored.get('raw'), stored.get('group'))
    return line_key(stored.get('raw'), opt, domain), opt


def build_line(stored, cap, fresh=None):
    """v4 build_line with JSON `optional` = line_optional(raw, group); then v7 fix_standards (as v12)."""
    raw = stored.get('raw')
    amt = W4.unit_from_capture_food(W4.amounts_of(stored, fresh), raw, cap)
    qmin, qmax = W4.parse_quantity(amt['quantity'])
    out = {'raw': raw, 'raw_clean': W4.nn(W4.clean_raw(raw)) if raw and W4.needs_clean_raw(raw) else None,
           'quantity_min': qmin, 'quantity_max': qmax,
           'optional': line_optional(raw, stored.get('group')), 'group': W4.nn(stored.get('group')), **amt}
    line_state = cap.get('state')
    no_food = cap.get('no_food_reason') or None
    if cap.get('foods'):
        out.update({k: None for k in W4.FOOD_KEYS}, qualifiers=[], classification_3=None, food_state=None,
                   foods=[W4.build_item(c) for c in cap['foods']], food_relation=W4.nn(cap.get('food_relation')),
                   structure=W4.nn(cap.get('structure')))
        per = W4.item_amounts(raw, [c.get('phrase') for c in cap['foods']])
        if per:
            for it, (q, u, us) in zip(out['foods'], per):
                lo, hi = W4.parse_quantity(q)
                it.update(quantity=q, unit=u, unit_standard=us, quantity_min=lo, quantity_max=hi)
            out.update(quantity=None, unit=None, unit_standard=None, quantity_min=None, quantity_max=None)
    else:
        out.update({k: W4.nn(cap.get(k)) for k in W4.FOOD_KEYS}, qualifiers=list(cap.get('qualifiers') or []),
                   classification_3=None, foods=None, food_relation=None, structure=None,
                   food_state=None if (no_food or line_state == 'pending') else W4.food_state(cap))
        if no_food:
            out.update(phrase=None, food=None, master_food=None)
    out.update(no_food_reason=no_food, line_state=line_state)
    return W7.fix_standards({k: out[k] for k in W4.LINE_KEYS})


def load_capture(run):
    """lines.jsonl keyed by record_key (printed line + optional, + site on `Header,`); recipes.tsv counts.
    Returns (cap, counts, records without a true/false optional)."""
    cap, bad = {}, 0
    with open(os.path.join(run, 'lines.jsonl'), encoding='utf-8') as fh:
        for l in fh:
            d = json.loads(l)
            bad += not isinstance(d.get('optional'), bool)
            k = record_key(d)
            if k in cap:
                sys.exit('v13: two capture records with one key %r; not a v3_12 run?' % (k,))
            cap[k] = d
    with open(os.path.join(run, 'recipes.tsv'), encoding='utf-8', newline='') as fh:
        counts = {r['id']: r for r in csv.DictReader(fh)}
    return cap, counts, bad


def line_of(stored, cap, domain, reader=None):
    """-> (JSON line, capture record) or (None, None) when no capture record has this line's key."""
    k, _ = stored_key(stored, domain)
    c = cap.get(k)
    if c is None:
        return None, None
    return build_line(stored, c, reader(domain, stored.get('raw'), stored.get('group')) if reader else None), c


def dry_run(run, outdir, db=DB, sample_n=40, seed=22):
    os.makedirs(outdir, exist_ok=True)
    cap, counts, bad_opt = load_capture(run)
    rnd = random.Random(seed)
    sample_ids = set(rnd.sample(sorted(counts), min(sample_n, len(counts))))
    tally, problems, examples = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    problems['capture records without optional true or false'] = bad_opt

    def fail(name, rid, detail):
        problems[name] += 1
        if len(examples[name]) < 20:
            examples[name].append((rid, detail))

    con = sqlite3.connect('file:%s?mode=ro' % db, uri=True)
    with open(os.path.join(outdir, 'recipe-hashes.csv'), 'w', newline='', encoding='utf-8') as hfh, \
            open(os.path.join(outdir, 'sample-recipes.jsonl'), 'w', encoding='utf-8') as sj, \
            open(os.path.join(outdir, 'sample-recipes.csv'), 'w', newline='', encoding='utf-8') as sc:
        hw, sw = csv.writer(hfh), csv.writer(sc)
        hw.writerow(['id', 'sha256'])
        sw.writerow(['recipe_id', 'url', 'line_no', 'raw', 'quantity', 'quantity_min', 'quantity_max', 'unit',
                     'food', 'master_food', 'classification', 'classification_2', 'foods', 'food_relation',
                     'no_food_reason', 'food_state', 'line_state', 'optional'])
        reader = W4.AmountReader()
        n_done = 0
        for rid, url, dom, ing in con.execute("select id, url, domain, ingredients from recipes where language = 'en'"):
            if rid not in counts:
                continue
            n_done += 1
            if n_done == 1 or n_done % 50000 == 0:
                print('dry run v13: %d / %d recipes…' % (n_done, len(counts)), flush=True)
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
                    line[k] != W4.nn(stored.get(k)) for k in W4.AMOUNT_KEYS)
                for b in W4.check_line(line):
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
            want = counts[rid]
            got = {'lines_total': len(lines), **{'lines_' + s: st[s] for s in W4.STATES}}
            if any(int(want[k]) != v for k, v in got.items()):
                fail('recipe counts differ from recipes.tsv', rid, json.dumps(got))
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
                                 l['food_relation'], l['no_food_reason'], l['food_state'], l['line_state'],
                                 l['optional']])
    con.close()
    with open(os.path.join(outdir, 'summary.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['measure', 'value'])
        w.writerow(['writer', 'ingredient_json_write_v13.py'])
        w.writerow(['capture run', run]); w.writerow(['capture recipes (recipes.tsv)', len(counts)])
        for k, v in tally.items():
            w.writerow([k, v])
        for k in CHECKS:
            w.writerow(['FAILED: ' + k, problems[k]])
    with open(os.path.join(outdir, 'problems.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['check', 'recipe_id', 'detail'])
        for k, ex in examples.items():
            for rid, d in ex:
                w.writerow([k, rid, d])
    return tally, problems


def new_lines(ing_json, cap, reader=None, domain=None):
    """The recipe's lines in the §2 shape and its state counts; None when a line has no capture record of its key."""
    lines, st = [], collections.Counter()
    for stored in json.loads(ing_json or '[]'):
        if not isinstance(stored, dict):
            continue
        line, _ = line_of(stored, cap, domain, reader)
        if line is None:
            return None, None
        lines.append(line); st[line['line_state']] += 1
    return lines, st


def write(run, db, backup, hashes, outdir, real=False, stamp=None, live=DB):
    """v4 write with the v13 lookup (load_capture / new_lines). Same refusals; not run by this build."""
    from datetime import datetime, timezone
    W4.guard(db, real, live)
    if not backup or not os.path.exists(backup):
        W4.refuse('no backup at %s' % backup)
    count = lambda p: sqlite3.connect('file:%s?mode=ro' % p, uri=True).execute('select count(*) from recipes').fetchone()[0]
    if count(backup) != count(db):
        W4.refuse('backup holds %d recipes, %s holds %d' % (count(backup), db, count(db)))
    if not hashes or not os.path.exists(hashes):
        W4.refuse('no dry-run hashes at %s' % hashes)
    with open(hashes, encoding='utf-8', newline='') as fh:
        planned = {r['id']: r['sha256'] for r in csv.DictReader(fh)}
    cap, counts, _ = load_capture(run)
    inputs = os.path.join(run, 'inputs.csv')
    inputs_sha = hashlib.sha256(open(inputs, 'rb').read()).hexdigest() if os.path.exists(inputs) else ''
    valued_at = datetime.now(timezone.utc).isoformat(); stamp = stamp or valued_at
    os.makedirs(outdir, exist_ok=True)
    written, skipped, reader = 0, [], W4.AmountReader()
    con = sqlite3.connect(db, isolation_level=None)
    con.execute('BEGIN IMMEDIATE')
    try:
        W4.ensure_tables(con)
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
            W4.refuse('written %d + skipped %d != capture recipes %d; rolled back' % (written, len(skipped), len(counts)))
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


def setup():
    """The v12 setup: word lists + UNITS + QUALIFIERS, masters only, Phase 3 dictionary killed."""
    W11.use_word_lists()
    W12.use_masters_only()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('run', help='capture run folder (lines.jsonl, recipes.tsv) of a v3_12 capture / leftover_pass_v10')
    ap.add_argument('outdir')
    ap.add_argument('--db', default=DB)
    ap.add_argument('--write', action='store_true', help='write --db (default: dry run)')
    ap.add_argument('--backup'); ap.add_argument('--hashes', help="the dry run's recipe-hashes.csv")
    ap.add_argument('--stamp'); ap.add_argument('--real', action='store_true', help='needed for state/phase5.db')
    ap.add_argument('--rollback', metavar='STAMP')
    a = ap.parse_args(argv)
    print('v13: loading word lists + UNITS + QUALIFIERS + masters; Phase 3 dictionary killed…', flush=True)
    setup()
    if a.rollback:
        W4.rollback(a.db, a.rollback, a.outdir, a.real)
    elif a.write:
        write(a.run, a.db, a.backup, a.hashes, a.outdir, a.real, a.stamp)
    else:
        print('v13: dry run (little output until summary)…', flush=True)
        tally, problems = dry_run(a.run, a.outdir, a.db)
        n, ok = tally['recipes'], tally['recipes with every line approved']
        pct = '%.1f%%' % (100.0 * ok / n) if n else 'n/a'
        print('recipes %d, lines %d; every line approved %d (%s); failed checks: %s' % (
            n, tally['lines'], ok, pct, {k: v for k, v in problems.items() if v} or 'none'))


if __name__ == '__main__':
    main()
