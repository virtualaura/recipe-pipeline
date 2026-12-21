"""headings_caught_v14a.py (13 Dec 2026, CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md section 6): the INV-0864 catch CSV.

Reads two leftover lines.jsonl files: leftover run-12DEC-v14 and a v14a leftover folder. Writes one CSV of the lines
whose v14a leftover `no_food_reason` is `heading` and whose leftover v14 row (same record key: printed line, optional,
and the site on a `Header,` record; phase5/optional_line_key.record_key) was not a heading.

Columns: raw, occurrences (v14a row), v14_food, v14_master_food, v14_classification, v14_state, v14_no_food_reason,
master_file, master_kind. master_file / master_kind look up v14_master_food on the current masters (mapped/ first,
as capture; phase5/masters_io_v14.load_masters), then on masters/not-main/*.csv (`food` column). master_kind is
`food`, `NON-INGREDIENT`, `JUNK`, `not-main` or `none`. A food-master hit is not a keep-as-food ruling.
A several-food v14 row has empty top-level food fields; its per-food values are joined with ` | `.

Writes only the CSV path named on the command line. Writes no masters. Prints counts to stdout.
Usage: python3 -I headings_caught_v14a.py V14_LINES_JSONL V14A_LINES_JSONL OUT_CSV [--masters DIR]
The corpus run is a later PO command.
"""
import argparse, csv, glob, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, ROOT)
from phase5.optional_line_key import record_key  # noqa: E402
from phase5 import masters_io_v14 as MIO  # noqa: E402
from phase5.paths_v14 import MASTERS  # noqa: E402

COLS = ['raw', 'occurrences', 'v14_food', 'v14_master_food', 'v14_classification', 'v14_state', 'v14_no_food_reason',
        'master_file', 'master_kind']


def read_jsonl(path):
    with open(path, encoding='utf-8') as fh:
        return [json.loads(l) for l in fh if l.strip()]


def masters_lookup(folder):
    """-> (key function, {key: row} of the masters, {key: not-main file name})."""
    sys.path.insert(0, os.path.join(ROOT, 'ingredient-cleanup', 'capture-v3'))
    import CC__capture_body_v3_14a as cap                                        # the v14a capture key and tokens
    rows, _ = MIO.load_masters(folder, cap.run_key, cap.TOK, cap.T30_KEYS)
    k = lambda s: cap.run_key(cap.TOK.findall(s or ''))
    nm = {}
    for p in sorted(glob.glob(os.path.join(folder, 'not-main', '*.csv'))):
        with open(p, encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh):
                f = k(r.get('food'))
                if f: nm.setdefault(f, 'not-main/' + os.path.basename(p))
    return k, rows, nm


def kind_of(mf, k, rows, nm):
    """-> (master_file, master_kind) of one master food."""
    key = k(mf)
    if not key: return 'none', 'none'
    r = rows.get(key)
    if r is not None:
        cl = str(r.get('classification') or '').upper()
        kind = 'NON-INGREDIENT' if cl.startswith('NON-INGREDIENT') else 'JUNK' if cl.startswith('JUNK') else 'food'
        return r.get('file') or 'none', kind
    if key in nm: return nm[key], 'not-main'
    return 'none', 'none'


def field(r, name):
    """Top-level value, or the per-food values joined with ` | ` on a several-food row."""
    if r.get('foods'): return ' | '.join(str(f.get(name) or '') for f in r['foods'])
    return str(r.get(name) or '')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('v14'); ap.add_argument('v14a'); ap.add_argument('out')
    ap.add_argument('--masters', default=MASTERS)
    a = ap.parse_args(argv)
    v14 = {record_key(r): r for r in read_jsonl(a.v14)}
    k, rows, nm = masters_lookup(a.masters.rstrip('/') + '/')
    out, heads, no_v14 = [], 0, 0
    for r in read_jsonl(a.v14a):
        if r.get('no_food_reason') != 'heading': continue
        heads += 1
        o = v14.get(record_key(r))
        if o is None: no_v14 += 1; continue
        if o.get('no_food_reason') == 'heading': continue
        mfs = [str(f.get('master_food') or '') for f in o['foods']] if o.get('foods') else [str(o.get('master_food') or '')]
        kinds = [kind_of(mf, k, rows, nm) for mf in mfs]
        out.append({'raw': r.get('raw'), 'occurrences': r.get('occurrences'), 'v14_food': field(o, 'food'),
                    'v14_master_food': field(o, 'master_food'), 'v14_classification': field(o, 'classification'),
                    'v14_state': o.get('state') or '', 'v14_no_food_reason': o.get('no_food_reason') or '',
                    'master_file': ' | '.join(x[0] for x in kinds), 'master_kind': ' | '.join(x[1] for x in kinds)})
    out.sort(key=lambda x: (-(x['occurrences'] or 0), x['raw'] or ''))
    with open(a.out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(out)
    print('v14a heading records: %d; not a heading in v14: %d; no v14 record under the key: %d' % (heads, len(out), no_v14))
    print('wrote %s' % a.out)


if __name__ == '__main__':
    main()
