"""masters_io_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of masters_io_v14.py; imports point at the v15 copies.
v14 masters reader (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md section 4.1). Capture v3_14 and writer v14 both call it.

Two maps:
- `load_masters(folder, run_key, tok, t30_keys)` -> (capture map keyed by run_key, T30 rows): the row capture matches.
- `master_foods(folder, run_key, tok)` -> {lower-case food name: food name}: the writer's amount-reader food map
  (the rows writer v4 `master_foods()` kept: no NON-INGREDIENT.csv / IGNORE.csv file, no NOT FOOD / NON-FOOD /
  NON-INGREDIENT class).

Rules (spec 4.1):
1. Within one file, rows that differ only by capital letters collapse to the row with the most recipes (first row on a
   tie), as `add_master` did. Rows of different files are all kept.
2. Labels: every label of every kept row of the word, no repeats, a parent beside its child dropped
   (`SPICES:SPICY` beside `SPICES:SPICY:CHILI-PEPPER`), at most three (`classification`, `classification_2`,
   `classification_3`). The row capture keeps today (most recipes, first file on a tie) gives the first label(s)
   and the printed master food; the other rows follow in file-name order. PO 12 Dec: label order does not matter.
3. JUNK overrides: a word with any row on JUNK.csv, in `mapped/` or the top level, carries JUNK only.
4. NON-INGREDIENT:SUB-HEADER rows of a word that is also on a food file are kept apart as `sub_header_row`; capture
   decides heading or food from the line (spec 4.1.4). A word on NON-INGREDIENT.csv only keeps that row.
5. `mapped/` before the top level for the same word (3 Dec), except rule 3.
T30 (`coriander`, `fenugreek` only, PO 12 Dec: do not generalize): the HERBS.csv and SPICES.csv rows are returned
apart, one row each, as capture v3_12 `SAME_STRING` held them; capture picks one and uses only its labels.
Reads the master CSVs only (never not-main/). No module is patched.
"""
import csv
import glob
import os

from phase5.paths_v15 import MASTERS  # noqa: E402  v14: one masters folder
SUB = 'NON-INGREDIENT:SUB-HEADER'
JUNK_FILE = 'JUNK.csv'
NOT_FOOD_FILES = ('NON-INGREDIENT.csv', 'IGNORE.csv')       # as ingredient_json_write_v4.NOT_FOOD_FILES


def _recipes(r):
    try:
        return int(r.get('recipes') or 0)
    except ValueError:
        return 0


def _row(r, fname):
    return {'food': r.get('food') or '', 'classification': (r.get('classification') or '').strip(),
            'classification_2': (r.get('classification_2') or '').strip(), 'file': fname, 'recipes': _recipes(r)}


def read_folder_rows(folder, run_key, tok):
    """{run key: [row, ...]} for one folder level (*.csv only), one row per file after the capital-letter collapse,
    files in sorted order."""
    out = {}
    for f in sorted(glob.glob(os.path.join(folder, '*.csv'))):
        fname = os.path.basename(f)
        best, spell = {}, {}
        with open(f, encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh):
                k = run_key(tok.findall(r.get('food') or ''))
                if not k:
                    continue
                row = _row(r, fname)
                spell.setdefault(k, []).append((row['food'], row['recipes']))
                if k not in best or row['recipes'] > best[k]['recipes']:
                    best[k] = row
        for k, row in best.items():
            row['spellings'] = spell[k]                             # every printed spelling (master_foods)
        for k, row in best.items():
            out.setdefault(k, []).append(row)
    return out


def labels_of(rows):
    """Every label of the rows, in row order, no repeats, a parent beside its child dropped."""
    seen = []
    for r in rows:
        for lab in (r['classification'], r['classification_2']):
            if lab and lab not in seen:
                seen.append(lab)
    return [l for l in seen if not any(o != l and o.startswith(l + ':') for o in seen)]


def merge(rows, junk_row=None):
    """One capture row for a word from its rows (rules 1 to 4). -> row dict, plus `labels_over_three` when cut."""
    subs = [r for r in rows if r['file'] == 'NON-INGREDIENT.csv' and r['classification'].upper().startswith(SUB)]
    food_rows = [r for r in rows if r not in subs]
    if junk_row is not None:
        kept = {'food': junk_row['food'], 'classification': 'JUNK', 'classification_2': '', 'classification_3': '',
                'file': JUNK_FILE}
    elif food_rows:
        first = None
        for r in food_rows:                                         # add_master: first row, then more recipes
            if first is None or r['recipes'] > first['recipes']:
                first = r
        ordered = [first] + [r for r in food_rows if r is not first]
        labs = labels_of(ordered)
        kept = {'food': first['food'], 'classification': labs[0] if labs else '',
                'classification_2': labs[1] if len(labs) > 1 else '',
                'classification_3': labs[2] if len(labs) > 2 else '', 'file': first['file']}
        if len(labs) > 3:
            kept['labels_over_three'] = labs[3:]
    else:
        s = max(subs, key=lambda r: r['recipes'])
        return {'food': s['food'], 'classification': s['classification'], 'classification_2': s['classification_2'],
                'classification_3': '', 'file': s['file']}
    if subs:
        s = subs[0]
        kept['sub_header_row'] = {'food': s['food'], 'classification': s['classification'],
                                  'classification_2': s['classification_2'], 'classification_3': '',
                                  'file': s['file']}
    return kept


def load_masters(folder=MASTERS, run_key=None, tok=None, t30_keys=()):
    """-> (capture map {run key: row}, T30 rows {run key: {'HERBS.csv': row, 'SPICES.csv': row}})."""
    out, t30, _ = _load(folder, run_key, tok, t30_keys)
    return out, t30


def _load(folder, run_key, tok, t30_keys=()):
    """load_masters, plus {run key: the rows merged} (master_foods reads every spelling of a kept word)."""
    top = read_folder_rows(folder, run_key, tok)
    mapped = read_folder_rows(os.path.join(folder, 'mapped'), run_key, tok)
    t30 = {}
    for level in (top, mapped):                                     # mapped read last, as capture v3_12
        for k in t30_keys:
            for r in level.get(k, []):
                if r['file'] in ('HERBS.csv', 'SPICES.csv'):
                    t30.setdefault(k, {})[r['file']] = {'food': r['food'], 'classification': r['classification'],
                                                        'classification_2': r['classification_2'],
                                                        'classification_3': '', 'file': r['file']}
    out, used = {}, {}
    for k in set(top) | set(mapped):
        junk = next((r for r in top.get(k, []) + mapped.get(k, []) if r['file'] == JUNK_FILE), None)
        rows = mapped[k] if k in mapped else top[k]                  # rule 5: mapped before the top level
        out[k] = merge(rows, junk)
        used[k] = rows
    return out, t30, used


def master_foods(folder=MASTERS, run_key=None, tok=None):
    """Writer amount-reader food map {lower-case food name: same}, from the rows capture reads. A word whose capture
    row is kept (not NON-INGREDIENT.csv / IGNORE.csv, not a NOT FOOD / NON-FOOD / NON-INGREDIENT class) gives the
    lower-case name of each of its rows, so spellings capture reads as one word (`dr pepper`, `Dr. Pepper`) stay
    separate names, as writer v4 master_foods() held them."""
    out, _, used = _load(folder, run_key, tok)
    known = {}
    for k, r in out.items():
        cl = str(r.get('classification') or '').upper()
        if r.get('file') in NOT_FOOD_FILES or cl.startswith(('NOT FOOD', 'NON-FOOD', 'NON-INGREDIENT')):
            continue
        best = {}                                                   # writer v4 key: lower case, ’ = ', no comma,
        for x in used[k]:                                           # trailing `.` kept (CC__capture_body_v3_8.key)
            if x.get('file') in NOT_FOOD_FILES:
                continue
            for name, n in x['spellings']:
                v8 = ' '.join(t.lower().replace('\u2019', "'") for t in (tok.findall(name) if tok else name.split()) if t != ',')
                if v8 and (v8 not in best or n > best[v8][1]):
                    best[v8] = (name, n)
        for name in [r.get('food')] + [b[0] for b in best.values()]:
            f = ' '.join(str(name or '').split()).lower()
            if f:
                known[f] = f
    return known


MASTERS_FILES_CSV = 'masters-files.csv'


def file_hashes(folder=MASTERS):
    """{path under the masters folder: (data rows, sha256 of the file bytes)} for every master CSV capture reads
    (top level and mapped/; never not-main/). Spec 6.2: capture and writer must load the same master rows."""
    import hashlib
    out = {}
    for sub in ('', 'mapped'):
        for f in sorted(glob.glob(os.path.join(folder, sub, '*.csv'))):
            data = open(f, 'rb').read()
            with open(f, encoding='utf-8', newline='') as fh:
                n = sum(1 for _ in csv.DictReader(fh))
            out[os.path.join(sub, os.path.basename(f)) if sub else os.path.basename(f)] = (n, hashlib.sha256(data).hexdigest())
    return out


def write_file_hashes(outdir, folder=MASTERS):
    """Write masters-files.csv (file, rows, sha256) into a run folder."""
    with open(os.path.join(outdir, MASTERS_FILES_CSV), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['file', 'rows', 'sha256'])
        for f, (n, h) in sorted(file_hashes(folder).items()):
            w.writerow([f, n, h])


def read_file_hashes(path):
    """masters-files.csv -> {file: (rows, sha256)}; None when the file is missing."""
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8', newline='') as fh:
        return {r['file']: (int(r['rows']), r['sha256']) for r in csv.DictReader(fh)}


# ---------- writer side (fix round 12 Dec): the amount-code v14 copies read these; nothing is assigned into them ----

_WRITER = {}


def capture_keys():
    """(run_key, TOK) of capture body v3_14: the key the capture map and the writer food map use."""
    import sys
    from phase5.paths_v15 import CAPTURE
    if CAPTURE not in sys.path:
        sys.path.insert(0, CAPTURE)
    from CC__capture_body_v3_15 import TOK, run_key
    return run_key, TOK


def writer_capture_map(folder=MASTERS):
    """masters_io_v15 capture map of `folder`, read once per folder."""
    k = ('map', folder)
    if k not in _WRITER:
        run_key, tok = capture_keys()
        _WRITER[k] = load_masters(folder, run_key, tok)[0]
    return _WRITER[k]


def writer_foods(folder=MASTERS):
    """master_foods of `folder` (the writer amount reader's food map), read once per folder."""
    k = ('foods', folder)
    if k not in _WRITER:
        run_key, tok = capture_keys()
        _WRITER[k] = master_foods(folder, run_key, tok)
    return _WRITER[k]
