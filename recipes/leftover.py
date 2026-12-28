"""Leftover pass: reads the ingredient lines once more that the capture left unknown.

Runs right after recipes/capture.py and uses its reading functions. Approved, rejected and pending lines are copied
unchanged. A line keeps its printed text, its `optional` mark and its site.

Not read again:
- a line on RUN/MIXED.csv or RUN/UNCLEAR-LINES.csv (both are copied to OUTDIR unchanged);
- a food that is on the list UNCLEAR.csv (PO 21 Nov: "we are only looking at these leftover lines, not in UNCLEAR");
- a line whose `optional` mark would change; these are counted in summary.csv.

Rules for a line with one food, in this order. The first that gives an answer is kept.
  Headings: no food, approved, class NON-INGREDIENT:SUB-HEADER (PO 21 Nov)
    H2   at most three words, no digit, and the text is a section word               `Spice Rub`
    Y1   starts with makes, yield(s) or serves                                       `Makes about 1 cup`
    P1   points to another recipe; not `(see notes)`, not `(homemade or ...)`        `Stellino Rub (See Below)`
    HD   starts with `Header, ` on a site where SITE-RULES.csv says heading          `Header, Cheddar Waffles`
    H1   the phrase the capture left is a section word; no digit, comma or colon     `Optional Garnish`
  Reading again
    M0   the line as printed, with the current master lists
    PS   seed(s) from / of ... pomegranate -> pomegranate seeds                      `Seeds from 1 pomegranate`
    SP   `Salt - Pepper` -> salt and pepper
    TG   `X - To Grease` -> X                                                        `Ghee - To Grease`
    T27  the amount at the end is removed                                            `Lemon 1 uni`
    N3   `;`, `!` and quotation marks at a word edge are removed                     `'Salt to taste'`
The section words are the SUB-HEADER foods of NON-INGREDIENT.csv and the heading words of OPTIONAL-WORDS.csv.
In a line with several foods only the unknown foods are read again, with M0, PS, T27 and N3; the state of the line is then
combined again. An optional line takes the best state of its foods (PO 1 Dec).

Reads RUN (the output folder of the capture), the master lists, and the English recipes of --db (read only).
Writes OUTDIR/lines.jsonl (same keys as the capture), changes.csv, rules-result.csv, summary.csv, recipes.tsv, masters-files.csv.

    venv/bin/python -I recipes/leftover.py RUN MASTERS UNCLEAR_CSV OUTDIR [--db FILE]
Tests: venv/bin/python -m pytest -q tests/test_recipes_leftover.py
"""
import argparse, collections, csv, json, os, re, shutil, sqlite3, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)                                   # -I leaves the repository out of the path
from recipes import capture as cap                             # noqa: E402
from phase5.optional_line_key_v15 import line_key, record_key, csv_key                     # noqa: E402
from phase5.helper_lists import site_heading_match, optional_word_texts, read_rows         # noqa: E402
from phase5.line_state_v15 import item_state                   # noqa: E402

RUN_TESTS = {'T3', 'T10', 'T11', 'T12', 'T13', 'T14', 'T14b', 'T15', 'T16', 'T17', 'T18', 'T19', 'T19b', 'T20',
             'T21', 'T22', 'T23', 'T24', 'T25', 'T26'}   # rules of the capture switched on here
RUN_P0 = {'T5', 'T4n', 'T28'}                                   # act only on a line that is otherwise unknown
SUB = 'NON-INGREDIENT:SUB-HEADER'
LEAD = re.compile(r'^(?:(?:[\d½¼¾⅓⅔⅛/.\-–]+|a|an|the|one|two|three|four|half|whole|small|medium|large|sized|'
                  r'leftover|about|of)\s+)+', re.I)
POM = re.compile(r'^(?:the\s+)?seeds?\s+(?:from|of)\s+(.*?)\bpomegranates?\b', re.I)
BDASH = re.compile(r'^(.+?)\s+[-–—]\s+(.+)$')
GREASE = re.compile(r'\s*[-–—]\s*to grease\b.*$', re.I)


def heading_words(masters=cap.MASTERS):
    """The section words of H1 and H2, lower case: the foods of NON-INGREDIENT.csv with class NON-INGREDIENT:SUB-HEADER
    and the texts of OPTIONAL-WORDS.csv of kind `heading`."""
    sub = {' '.join((r.get('food') or '').lower().split()) for r in read_rows(os.path.join(masters, 'NON-INGREDIENT.csv'))
           if (r.get('classification') or '').strip().upper() == SUB}
    return frozenset(w for w in sub | optional_word_texts(kinds={'heading'}) if w)


HEADING = heading_words()
POINT = re.compile(r'\(\s*see\s+(?:the\s+)?(?:recipe\b[^)]*|below|above)\s*\)|\brecipe (?:below|above)\b', re.I)
EDGE = re.compile(r'(?:(?<=\s)|^)[;!"“”\'‘’]+(?!\d)|(?<![\d?])[;!"“”\'‘’]+(?=\s|$)')


def text_variants(text):
    """-> [(rule, new text, extra tests)] for the text clean-ups, in order."""
    out = [('T27', text, {'T27'})]
    if EDGE.search(text) and '?' not in text: out.append(('N3', cap.ws(EDGE.sub('', text)), set()))
    return out


def read_item(text, ctx):
    """-> one item dict with master food, or None. Reads one food only: no split at `or`, no second food."""
    kind, got, _ = cap.read_phrase(text, ctx, set(), stage3=True)
    if kind != 'items' or len(got) != 1: return None
    g = dict(got[0]); row = g.pop('_row', None)
    return g if row is not None else None


def tie_rules(ph, ctx):
    """PS and SP on one unknown phrase. -> (rule, [items]) or None."""
    m = POM.match(ph)
    if m and not re.search(r'\w', LEAD.sub('', m.group(1) + ' ').strip()):
        g = read_item('pomegranate seeds', ctx)
        if g: g['phrase'] = ph; g['food'] = 'pomegranate'; return 'PS', [g]
    m = BDASH.match(ph)
    if m:
        left, right = m.group(1).strip(), m.group(2).strip()
        if re.fullmatch(r'salt', left, re.I) and re.fullmatch(r'pepper', right, re.I):
            a, b = read_item('salt', ctx), read_item('pepper', ctx)
            if a and b: a['phrase'] = b['phrase'] = ph; a['food'], b['food'] = left, right; return 'SP', [a, b]
    return None


def sub_header(j, reason):
    """The line as a heading: no food, the phrase is the printed line."""
    out = {k: j.get(k) for k in cap.LOADER}
    out.update(cap.EMPTY, no_food_reason=reason, phrase=j['raw'], classification=SUB)
    return out


def with_tests(extra, fn, *a, **k):
    """fn(*a, **k) with the capture rules `extra` switched on for this one call."""
    add = extra - cap.TESTS
    cap.TESTS.update(add)
    try: return fn(*a, **k)
    finally: cap.TESTS.difference_update(add)


def one_food(j, ctx, unclear):
    """-> (rule, new line JSON, state) or None."""
    raw, ph = j['raw'], (j.get('phrase') or '').strip()
    if ph.lower() in unclear: return None
    bare = re.sub(r'[\s:\-–—*]+$', '', re.sub(r'^[\s\-–—*]+', '', raw)).lower()
    if not re.search(r'\d', raw) and len(raw.split()) <= 3 and bare in HEADING: return 'H2', sub_header(j, 'heading'), 'approved'
    if re.match(r'\s*(?:makes|yields?|serves)\b', raw, re.I): return 'Y1', sub_header(j, 'heading'), 'approved'
    if POINT.search(raw): return 'P1', sub_header(j, 'pointer'), 'approved'
    if raw.startswith('Header, ') and site_heading_match(j.get('domain'), raw):
        return 'HD', sub_header(j, 'heading'), 'approved'
    phb = re.sub(r'[\s:\-–—*.]+$', '', re.sub(r'^[\s\-–—*]+', '', ph)).lower()
    if (ph != raw.strip() and not re.search(r'[\d½¼¾⅓⅔⅛⅜⅝⅞]', raw) and phb in HEADING | {'ingredient', 'ingredients'}
            and not re.search(r',\s*' + re.escape(ph) + r'|' + re.escape(ph) + r'\s*,', raw)
            and 'rub' not in phb.split() and not re.search(r':\s*\w', raw)
            and not re.sub(r'(?i)\boptional\b|[\W_]+', '', raw[:raw.find(ph)] if ph in raw else 'x')):
        return 'H1', sub_header(j, 'heading'), 'approved'
    ln = {k: j.get(k) for k in cap.LOADER}
    got, st = cap.build(raw, ln, ctx)                                                      # M0
    if st in ('approved', 'reject'): return 'M0', got, st
    if ph:
        t = tie_rules(ph, ctx)
        if t:
            rule, its = t
            out = {k: j.get(k) for k in cap.LOADER}; out['raw'] = raw
            if len(its) == 1: out.update(its[0]); return rule, out, item_state(its[0])
            out['food_relation'] = 'and'; out['foods'] = its
            return rule, out, cap.combine([item_state(i) for i in its], 'AND', '')
    if GREASE.search(raw):
        got, st = cap.build(GREASE.sub('', raw), ln, ctx)
        if st in ('approved', 'reject') and got.get('master_food'):
            got = dict(got); got['raw'] = raw; return 'TG', got, st
    for rule, new, extra in text_variants(raw):
        if rule != 'T27' and new == raw: continue
        got, st = with_tests(extra, cap.build, new, ln, ctx)
        if st in ('approved', 'reject') and got.get('master_food'):
            got = dict(got); got['raw'] = raw
            return rule, got, st
    return None


def several_foods(j, ctx, unclear):
    """-> (rules, new line JSON, state) or None. Only the unknown items are read again."""
    items = [dict(i) for i in j['foods']]
    rules = []
    for n, it in enumerate(items):
        if it.get('master_food'): continue
        ph = (it.get('phrase') or '').strip()
        if not ph or ph.lower() in unclear: continue
        g = read_item(ph, ctx)                                                             # M0
        if g: g['phrase'] = ph; items[n] = g; rules.append('M0'); continue
        t = tie_rules(ph, ctx)
        if t and len(t[1]) == 1: items[n] = t[1][0]; rules.append(t[0]); continue
        vs = text_variants(ph)
        for rule, new, extra in vs:
            if rule != 'T27' and new == ph: continue
            kind, got, _ = with_tests(extra, cap.read_phrase, new, ctx, set(), stage3=True)
            if kind != 'items' or len(got) != 1: continue
            g = dict(got[0]); row = g.pop('_row', None)
            if row is None: continue
            items[n] = g; rules.append(rule); break
    if not rules: return None
    rel = {'and': 'AND', 'or': 'OR', 'mixed': 'MIXED', 'or(and)': 'OR(AND)'}.get(j.get('food_relation') or '', 'none')
    if j.get('optional'):                                                # optional line = OR over all foods (PO 1 Dec)
        st = max((item_state(i) for i in items), key=cap.RANK.get)
    else:
        if rel in ('MIXED', 'OR(AND)') and not cap.structure_ok(j.get('structure', ''), len(items)): return None   # structure not readable
        st = cap.combine([item_state(i) for i in items], rel, j.get('structure', ''))
    out = dict(j); out['foods'] = items; out.pop('occurrences', None); out.pop('state', None)
    return '+'.join(rules), out, st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run'); ap.add_argument('masters'); ap.add_argument('unclear'); ap.add_argument('outdir')
    ap.add_argument('--db', default=cap.DB)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    cap.TESTS.update(RUN_TESTS | cap.PO_ON); cap.P0_ON.update(RUN_P0)               # PO_ON: on by default (PO 25 Nov)
    ctx = cap.make_ctx(a.masters)
    cap.MIO.write_file_hashes(a.outdir, a.masters)                              # checked by the line writer
    ctx.junkcheck = {}                                                          # no JUNK-CHECK list
    unclear = set()
    if os.path.isfile(a.unclear):
        with open(a.unclear, encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh):
                if (r.get('food') or '').strip(): unclear.add(r['food'].strip().lower())

    mixed = set()                                                                   # lines not read again
    mpath = os.path.join(a.run, 'MIXED.csv')
    if os.path.exists(mpath):
        with open(mpath, encoding='utf-8', newline='') as fh: mixed = {csv_key(r) for r in csv.DictReader(fh)}
        shutil.copyfile(mpath, os.path.join(a.outdir, 'MIXED.csv'))
    upath = os.path.join(a.run, 'UNCLEAR-LINES.csv')                              # two amounts, two foods,
    if os.path.exists(upath):                                                      # no and/or (#580)
        with open(upath, encoding='utf-8', newline='') as fh: mixed |= {csv_key(r) for r in csv.DictReader(fh)}
        shutil.copyfile(upath, os.path.join(a.outdir, 'UNCLEAR-LINES.csv'))
    state, changes = {}, []
    not_reread_mark = [0, 0]                                                        # lines, recipe lines
    res_d, res_r, before, after = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    with open(os.path.join(a.run, 'lines.jsonl'), encoding='utf-8') as fin, \
            open(os.path.join(a.outdir, 'lines.jsonl'), 'w', encoding='utf-8') as fout:
        for line in fin:
            j = json.loads(line); o = j['occurrences']; st = j['state']; before[st] += o
            nread = len(state) + 1
            if nread % 500000 == 0: print('leftover: %d lines read' % nread, flush=True)
            jk = record_key(j)                                                              # line + optional (+ site)
            if st == 'unknown' and jk not in mixed and \
                    cap.line_optional(j['raw'], j.get('group')) != bool(j.get('optional')):  # the mark would change
                not_reread_mark[0] += 1; not_reread_mark[1] += o
            elif st == 'unknown' and jk not in mixed:
                got = (several_foods if j.get('foods') else one_food)(j, ctx, unclear)
                if got and got[2] != 'unknown':
                    rule, new, nst = got
                    old = ' | '.join(i.get('phrase', '') for i in (j.get('foods') or [j]))
                    newf = ' | '.join('%s -> %s' % (i.get('food', ''), i.get('master_food', '')) for i in (new.get('foods') or [new]))
                    cls = ' | '.join(i.get('classification', '') for i in (new.get('foods') or [new]))
                    changes.append([rule, j['raw'], old, newf, cls, nst, o])
                    res_d[(rule, nst)] += 1; res_r[(rule, nst)] += o
                    keep = {'optional': bool(j.get('optional'))}                          # original mark
                    if 'domain' in j: keep['domain'] = j['domain']                         # site of a `Header,` line
                    j = dict(new, **keep, occurrences=o, state=nst); st = nst
            if record_key(j) != jk: raise SystemExit('leftover: key changed on re-read: %r' % (jk,))
            if jk in state: raise SystemExit('leftover: two records with one key: %r' % (jk,))
            after[st] += o; state[jk] = st
            fout.write(json.dumps(j, ensure_ascii=False) + '\n')

    cap.write_csv(os.path.join(a.outdir, 'changes.csv'),
                  ['rule', 'printed line', 'phrase before', 'food -> master food', 'classification', 'state', 'recipe lines'],
                  sorted(changes, key=lambda r: (r[0], -r[6])))
    cap.write_csv(os.path.join(a.outdir, 'rules-result.csv'), ['rule', 'new state', 'lines', 'recipe lines'],
                  [[r, s, res_d[(r, s)], res_r[(r, s)]] for (r, s) in sorted(res_d)])

    rec, n_all = [], 0
    con = sqlite3.connect(f'file:{os.path.abspath(a.db)}?mode=ro', uri=True)
    for rid, ing, dom in con.execute("select id, ingredients, domain from recipes where language = 'en'"):
        try: lns = json.loads(ing or '[]')
        except json.JSONDecodeError: continue
        if not isinstance(lns, list) or not lns: continue
        c = collections.Counter(state.get(line_key(ln.get('raw'), cap.line_optional(ln.get('raw'), ln.get('group')), dom),
                                          'missing') for ln in lns if isinstance(ln, dict))   # same key as the capture
        rec.append((rid, sum(c.values()), c['approved'], c['unknown'], c['reject'], c['pending'], c['missing']))
        n_all += sum(c.values()) > 0 and c['approved'] == sum(c.values())
    con.close()
    cap.write_csv(os.path.join(a.outdir, 'recipes.tsv'), ['id', 'lines_total', 'lines_approved', 'lines_unknown',
                  'lines_reject', 'lines_pending', 'lines_not_in_run'], rec)
    cap.write_csv(os.path.join(a.outdir, 'summary.csv'), ['measure', 'run (before)', 'after leftover pass'],
                  [['recipe lines %s' % s, before[s], after[s]] for s in ('approved', 'unknown', 'reject', 'pending')]
                  + [['english recipes', '', len(rec)],
                     ['recipes with every line approved', '', '%d (%.1f%%)' % (n_all, 100 * n_all / max(len(rec), 1))],
                     ['recipes with a line not in the run lines.jsonl', '', sum(1 for r in rec if r[6])],
                     ['v10: unknown lines not re-read, optional of the normalised line differs (lines / recipe lines)',
                      '', '%d / %d' % tuple(not_reread_mark)]])
    print(open(os.path.join(a.outdir, 'summary.csv')).read()); print(open(os.path.join(a.outdir, 'rules-result.csv')).read())


if __name__ == '__main__':
    main()
