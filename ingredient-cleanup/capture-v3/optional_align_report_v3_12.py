"""optional_align_report_v3_12.py (11 Dec 2026): full-run check of the optional align build. Python, read-only.

Build prompt: ingredient-cleanup/CC-PROMPT-optional-align-v3_12-11DEC2026.md ("After the tests"). Reads a
leftover_pass_v10 folder, the writer v13 dry-run folder and state/phase5.db (read-only); checks every recipe line,
not the 40-recipe sample. Writes one CSV, OUTDIR-of-the-dry-run/optional-align-report.csv (or --out), and prints it.
It does not write masters/not-main/, any database, or the run folders' other files.

  1. `recipes with every line approved`: the dry run and the leftover summary, against the baseline leftover summary
     (default run-10DEC-v3_11-line-start: 716,073 of 778,672).
  2. JSON `optional` equals line_optional(raw, group): the writer v13 dry-run count over every line, and this
     script's own count: every stored line of every recipe in recipes.tsv, line_optional(raw, group) against the
     `optional` of the record found under phase5.optional_line_key.line_key.
  3. JSON `optional` equals the looked-up capture record: the writer v13 dry-run count, and this script's count of
     stored lines with no record under their key.
  4. MIXED.csv lines and recipe lines against the baseline MIXED.csv; this run split by optional.
  5. The step 6 change is read by the PO from masters/not-main/ (git diff) after the PO run; not read here.

Usage: venv/bin/python -I ingredient-cleanup/capture-v3/optional_align_report_v3_12.py LEFTOVER DRYRUN
         [--baseline ingredient-cleanup/capture-v3/run-10DEC-v3_11-line-start/leftover] [--db state/phase5.db] [--out CSV]
"""
import argparse, collections, csv, json, os, re, sqlite3, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, ROOT)
from phase5.line_optional import line_optional                   # noqa: E402
from phase5.optional_line_key import line_key, record_key        # noqa: E402

BASELINE = os.path.join(ROOT, 'ingredient-cleanup', 'capture-v3', 'run-10DEC-v3_11-line-start', 'leftover')
DB = os.path.join(ROOT, 'state', 'phase5.db')
OPT_RULE = 'FAILED: JSON optional differs from line_optional(raw, group)'
OPT_CAP = 'FAILED: JSON optional differs from the looked-up capture record'
csv.field_size_limit(sys.maxsize)


def read_kv(path, value_col):
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8', newline='') as fh:
        return {r['measure']: r.get(value_col, '') for r in csv.DictReader(fh)}


def lead_int(v):
    m = re.match(r'\s*(\d+)', str(v or ''))
    return int(m.group(1)) if m else None


def pct(a, b):
    return '%.1f%%' % (100.0 * a / b) if a is not None and b else ''


def mixed_counts(path):
    """-> (rows, recipe lines, Counter by optional column) of a MIXED.csv; None when missing."""
    if not os.path.exists(path):
        return None
    rows = rl = 0; by = collections.Counter()
    with open(path, encoding='utf-8', newline='') as fh:
        for r in csv.DictReader(fh):
            rows += 1; n = int(r.get('recipe lines') or 0); rl += n
            by[(r.get('optional') or 'n/a', 'rows')] += 1; by[(r.get('optional') or 'n/a', 'recipe lines')] += n
    return rows, rl, by


def own_check(leftover, db):
    """Every stored line of every recipe in recipes.tsv: record under its key; record optional = line_optional."""
    t0 = time.time()
    rec_opt = {}
    with open(os.path.join(leftover, 'lines.jsonl'), encoding='utf-8') as fh:
        for n, l in enumerate(fh, 1):
            d = json.loads(l)
            rec_opt[record_key(d)] = d.get('optional')
            if n % 500000 == 0:
                print('report: %d records read, %.0fs' % (n, time.time() - t0), flush=True)
    with open(os.path.join(leftover, 'recipes.tsv'), encoding='utf-8', newline='') as fh:
        ids = {r['id'] for r in csv.DictReader(fh)}
    c = collections.Counter()
    c['capture records'] = len(rec_opt)
    c['capture records without optional true or false'] = sum(not isinstance(v, bool) for v in rec_opt.values())
    con = sqlite3.connect('file:%s?mode=ro' % os.path.abspath(db), uri=True)
    n = 0
    for rid, dom, ing in con.execute("select id, domain, ingredients from recipes where language = 'en'"):
        if rid not in ids:
            continue
        n += 1
        if n % 50000 == 0:
            print('report: %d / %d recipes, %.0fs' % (n, len(ids), time.time() - t0), flush=True)
        try: lns = json.loads(ing or '[]')
        except json.JSONDecodeError: continue
        for ln in lns if isinstance(lns, list) else []:
            if not isinstance(ln, dict):
                continue
            opt = line_optional(ln.get('raw'), ln.get('group'))
            c['recipe lines'] += 1; c['recipe lines optional true'] += opt
            k = line_key(ln.get('raw'), opt, dom)
            if k not in rec_opt:
                c['recipe lines with no capture record under their key'] += 1
            elif rec_opt[k] is not opt:
                c['recipe lines whose record optional differs from line_optional'] += 1
    con.close()
    c['recipes read'] = n
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('leftover'); ap.add_argument('dryrun')
    ap.add_argument('--baseline', default=BASELINE); ap.add_argument('--db', default=DB); ap.add_argument('--out')
    a = ap.parse_args()
    out = a.out or os.path.join(a.dryrun, 'optional-align-report.csv')
    rows = []
    add = lambda check, measure, value, baseline='', note='': rows.append([check, measure, value, baseline, note])

    base = read_kv(os.path.join(a.baseline, 'summary.csv'), 'after leftover pass')
    left = read_kv(os.path.join(a.leftover, 'summary.csv'), 'after leftover pass')
    dry = read_kv(os.path.join(a.dryrun, 'summary.csv'), 'value')
    b_ok, b_n = lead_int(base.get('recipes with every line approved')), lead_int(base.get('english recipes'))
    l_ok, l_n = lead_int(left.get('recipes with every line approved')), lead_int(left.get('english recipes'))
    d_ok, d_n = lead_int(dry.get('recipes with every line approved')), lead_int(dry.get('recipes'))
    bl = '%s of %s (%s)' % (b_ok, b_n, pct(b_ok, b_n))
    add('1', 'recipes with every line approved (leftover summary)', '%s of %s (%s)' % (l_ok, l_n, pct(l_ok, l_n)), bl)
    add('1', 'recipes with every line approved (writer v13 dry run)', '%s of %s (%s)' % (d_ok, d_n, pct(d_ok, d_n)), bl)
    add('1', 'difference, dry run minus baseline', (d_ok - b_ok) if None not in (d_ok, b_ok) else '', '')
    for k in ('lines optional true', 'lines optional true, loader flag false', 'lines optional false, loader flag true'):
        add('1', 'dry run: ' + k, dry.get(k, ''))

    own = own_check(a.leftover, a.db)
    add('2', 'writer v13 dry run: ' + OPT_RULE, dry.get(OPT_RULE, 'missing'), '', 'over every recipe line; must be 0')
    add('2', 'this script: recipe lines whose record optional differs from line_optional',
        own['recipe lines whose record optional differs from line_optional'], '', 'must be 0')
    add('3', 'writer v13 dry run: ' + OPT_CAP, dry.get(OPT_CAP, 'missing'), '', 'over every recipe line; must be 0')
    add('3', 'writer v13 dry run: FAILED: no capture line for the raw', dry.get('FAILED: no capture line for the raw', 'missing'), '', 'must be 0')
    add('3', 'writer v13 dry run: FAILED: recipe counts differ from recipes.tsv', dry.get('FAILED: recipe counts differ from recipes.tsv', 'missing'), '', 'must be 0')
    add('3', 'this script: recipe lines with no capture record under their key',
        own['recipe lines with no capture record under their key'], '', 'must be 0')
    add('3', 'this script: capture records without optional true or false',
        own['capture records without optional true or false'], '', 'must be 0')
    for k in ('recipes read', 'recipe lines', 'recipe lines optional true', 'capture records'):
        add('2-3', 'this script: ' + k, own[k])

    now, then = mixed_counts(os.path.join(a.leftover, 'MIXED.csv')), mixed_counts(os.path.join(a.baseline, 'MIXED.csv'))
    add('4', 'MIXED.csv lines', now[0] if now else 'missing', then[0] if then else 'missing')
    add('4', 'MIXED.csv recipe lines', now[1] if now else 'missing', then[1] if then else 'missing')
    if now:
        for (o, m), v in sorted(now[2].items()):
            add('4', 'MIXED.csv %s, optional %s' % (m, o), v)
    add('5', 'step 6 change', '', '', 'PO reads git diff of masters/not-main/ after the PO run; not read here')

    with open(out, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['check', 'measure', 'value', 'baseline', 'note']); w.writerows(rows)
    for r in rows:
        print(' | '.join(str(x) for x in r))
    print('wrote', out)


if __name__ == '__main__':
    main()
