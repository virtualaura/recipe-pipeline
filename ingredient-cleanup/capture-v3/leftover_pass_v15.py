"""leftover_pass_v15.py (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of leftover_pass_v14c.py; imports point at the v15 copies.
leftover_pass_v14c.py (13 Dec 2026, CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md section 5): a copy of
leftover_pass_v14a.py. One change, marked `v14c`: capture is CC__capture_body_v3_14c (imported by name).

leftover_pass_v14a.py (13 Dec 2026, CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md section 5): a copy of
leftover_pass_v14.py. One change, marked `v14a`: capture is CC__capture_body_v3_14a (imported by name).

leftover_pass_v14.py (12 Dec 2026): v14 build (CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md 4.5), a copy of
leftover_pass_v10.py. Changes, each marked `v14`:
  - capture is CC__capture_body_v3_14 (imported by name);
  - the six rules that change food text are dropped (PO 11 Dec): D1 (cut at `.`), C1 (one comma part kept), MT
    (`meat from`), GF (gluten free removed), BD (brand before a dash), N4 (`&` rewritten). Those lines stay unread;
  - SECTION is removed: H1 and H2 read the NON-INGREDIENT.csv SUB-HEADER foods and the OPTIONAL-WORDS.csv
    kind=heading texts (heading_words);
  - item_state from phase5/line_state_v14.py.
Rules kept: T27, N3, PS, SP, TG, H1, H2, Y1, P1, HD, M0.

leftover_pass_v10.py (11 Dec 2026, optional align; ingredient-cleanup/CC-PROMPT-optional-align-v3_12-11DEC2026.md).
A full copy of leftover_pass_v2.py (v2, v8, v9 stay unchanged), with the three v9 replacements written in
(capture import, T1 off, no JUNK-CHECK) and these optional changes only:
  a. imports CC__capture_v3_12, so a re-read calls the v3_12 build: optional from the stored printed line;
  b. state is stored by phase5.optional_line_key.record_key: printed line + the record's own `optional`, and
     the site (`domain`) on a `Header,` record;
  c. a line is not re-read when that same key is on RUN/MIXED.csv or RUN/UNCLEAR-LINES.csv (csv_key);
  d. recipes.tsv is recounted by line_key(printed line, line_optional(raw, group), domain) of each stored line;
  e. after a re-read the record keeps its original `optional` and `domain`; a record whose whitespace-normalised
     printed line gives another line_optional than its own mark is not re-read (counted in summary.csv);
  f. the several-food roll-up reads the record's own `optional` (as v2).
  g. rule HD marks a `Header, ` line as a heading only when site_heading_match(domain, raw) is true.
     SITE-RULES.csv makes that heading a boarshead.com rule, not a rule for every site.
Usage: python3 -I leftover_pass_v10.py RUN MASTERS UNCLEAR_CSV OUTDIR [--db state/phase5.db]

(v2 text below kept.) leftover_pass_v2.py (1 Dec 2026, #580; build plan ingredient-cleanup/cursor-step6-refactor-v2-01DEC2026.md §5,
12.2). A copy of leftover_pass.py, which stays unchanged for comparison. v2 changes:
  1. imports CC__capture_v3_4 (v1: v3_3);
  2. the SEVERAL_LINES skip is removed: a MIXED line has a state from its structure and, when unknown, is re-read like
     any other line;
  3. a line on RUN/MIXED.csv (the capture could not state it) is not re-read;
  4. a re-read MIXED / OR(AND) line is combined again only when cap.structure_ok() accepts its structure (12.2:
     combine() alone gives a silent state to a structure it reads in part); otherwise the line is left as it was;
  6. a line with `optional` true (set by capture v3_4) is combined again as OR over all its foods (PO 1 Dec);
  5b. (1 Dec, #580) a line on RUN/UNCLEAR-LINES.csv (capture: two amounts, two foods, no and/or) is not re-read
      either; the file is copied to OUTDIR/UNCLEAR-LINES.csv unchanged.
  5. RUN/MIXED.csv is copied to OUTDIR/MIXED.csv unchanged (missing in RUN: not written; Step 6 reads a missing file as
     empty), so the Step 6 builder reads one folder.
Usage: python3 -I leftover_pass_v2.py RUN MASTERS UNCLEAR_CSV OUTDIR [--db state/phase5.db]

(v1 text below kept.) Leftover pass (plan: ingredient-cleanup/CC-leftover-candidates.plan-21NOV2026.md; PO 21 Nov go: build and dry run,
files only). Python. Reads only the lines a capture run left unknown (P0); approved, reject and
pending lines are copied unchanged. Since 26 Nov CC__capture_v3_3.py is imported (was the frozen v3_2), never edited here;
its matcher, with the v3_3 rules on by default (PO_ON: T30, T32, T36), does every re-read.

Scope: an unknown item whose phrase is a food in masters/not-main/UNCLEAR.csv is left as it is (PO 21 Nov: "we are
only looking at these leftover lines, not in UNCLEAR"); a line whose every unknown item is such a food is skipped.

Rules, in this order; the first that gives a state other than unknown / pending is kept:
  Slip-through headers (PO 21 Nov: classified NON-INGREDIENT:SUB-HEADER; line JSON: no food, no_food_reason
  heading / pointer, classification NON-INGREDIENT:SUB-HEADER, phrase = printed line, state approved):
    H2  printed line, no digit, <= 3 words, a bare section word (+ `rub`), optional final : or -     `Rub`, `Spice Rub`
    Y1  printed line starts `makes` / `yield(s)` / `serves`                                          `Makes about 1 cup`
    P1  printed line points to a sub-recipe: `(see below)`, `(see above)`, `(see recipe ...)`,
        `recipe below / above`. NOT `(homemade or store-bought)`, `(see notes)` (PO 21 Nov)         `Stellino Rub (See Below)`
    H1  the item phrase left by the capture is a bare section word (the H2 list + `ingredient(s)`); one-food
        lines only; printed line with no digit; not on a phrase next to a comma; only `optional` before it; no
        text after a colon; not `rub` (H2 takes a bare `Rub` line; `Spice rub (...)`, `rib rub` are ingredients)                                                                `Optional Garnish`
    HD  printed line starts `Header, ` and site_heading_match is true for that record's site         `Header, Cheddar Waffles`
  Re-read with the current masters (PO rows of 21 Nov added since the frozen run):
    M0  the line (or the unknown item) read again as printed
  Tie rules (PO 21 Nov review of the tie families, plan §6):
    PS  `seed(s) from / of (N / a / half ...) pomegranate(s)` -> pomegranate seeds                 `Seeds from 1 pomegranate`
    MT  `X meat from ...` -> `X meat`; `meat from / of (N) X` -> `X meat` when a master row, else X  `meat from 2-3 lobsters`
    GF  `gluten free` / `gluten-free` / `GF` removed, the rest read, qualifier `gluten-free` added; kept only when the
        master food's last word is the last word of the text after `gluten free`                     `gluten free 1 to 1 flour`
    BD  `BRAND - food` (left side all capitals) or `... Pasta - shape` -> the food after the dash
                                                                                                   `GAY LEA - Lactose Free Sour Cream`
    SP  `Salt - Pepper` -> salt and pepper (two foods)
    TG  `X - To Grease` -> X                                                                       `Ghee [घी] - To Grease`
  Text clean-ups, then the frozen matcher reads again:
    D1  `. ` inside the line, outside ( ), ends the food (abbreviations `oz.` `no.` `gr.` ... excluded)          `black pepper. to taste`
    C1  comma chain: the comma parts after the first are tried in turn as the food; each part skipped (the first
        after its amount) is at most 2 words with no digit                                          `5 Peeled, Whole, Small Onions`
    T27 the frozen T27 (amount at the end removed) switched on for this re-read only               `Lemon 1 uni`
    N3  `;` `!` and quotes at a word edge removed (not next to a digit: `8”`; no line with `?`)                                            `'Salt to taste'`
    N4  ` & ` read as ` and ` (Stage 3 phrases only; the food keeps `&` as printed)                 `dill & parsley mayonnaise`
One-food lines: the rule rewrites the printed line and build() reads it with the run's loader keys; the printed line
in the output stays as printed. Several-food lines (Stage 3): the rule rewrites the unknown item's phrase and
read_phrase(stage3=True) reads it; the line state is combined again with the frozen combine().

Usage: python3 -I leftover_pass.py RUN MASTERS UNCLEAR_CSV OUTDIR [--db state/phase5.db]
Writes OUTDIR/lines.jsonl (same keys as the run), changes.csv, rules-result.csv, summary.csv, recipes.tsv (recipes
read-only from the DB, same filter as the run: language = 'en'; T29 removed 26 Nov)."""
import argparse, collections, csv, json, os, re, shutil, sqlite3, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import CC__capture_body_v3_15 as cap  # noqa: E402  v14c: capture v3_14c by name. v14a: capture v3_14a by name. v14: capture v3_14 by name. Earlier:  v10: v3_12 (optional align). v2: v3_4 (#580). v1 note: read only. 26 Nov (PO: "fix the leftover pass to use v3_3"): was the frozen v3_2,
                                 # whose matcher undid the v3_3 rules (T30, T36) on the lines it re-reads
from phase5.optional_line_key_v15 import line_key, record_key, csv_key  # noqa: E402  v10: one key definition
from phase5.helper_lists import site_heading_match  # noqa: E402  HD only where SITE-RULES says heading
from phase5.helper_lists import optional_word_texts, read_rows  # noqa: E402  v14: H1/H2 words
from phase5.line_state_v15 import item_state  # noqa: E402  v14: moved unchanged

RUN_TESTS = {'T3', 'T10', 'T11', 'T12', 'T13', 'T14', 'T14b', 'T15', 'T16', 'T17', 'T18', 'T19', 'T19b', 'T20',
             'T21', 'T22', 'T23', 'T24', 'T25', 'T26'}                 # run_round14.sh, P0 tests apart (T29 removed 1 Dec)
RUN_P0 = {'T5', 'T4n', 'T28'}
SUB = 'NON-INGREDIENT:SUB-HEADER'
LEAD = re.compile(r'^(?:(?:[\d½¼¾⅓⅔⅛/.\-–]+|a|an|the|one|two|three|four|half|whole|small|medium|large|sized|'
                  r'leftover|about|of)\s+)+', re.I)
POM = re.compile(r'^(?:the\s+)?seeds?\s+(?:from|of)\s+(.*?)\bpomegranates?\b', re.I)
BDASH = re.compile(r'^(.+?)\s+[-–—]\s+(.+)$')
GREASE = re.compile(r'\s*[-–—]\s*to grease\b.*$', re.I)


def heading_words(masters=cap.MASTERS):
    """v14 (spec 4.5): the H1 / H2 words: NON-INGREDIENT.csv foods with classification NON-INGREDIENT:SUB-HEADER and
    OPTIONAL-WORDS.csv kind=heading texts, lower case. Replaces SECTION (PO: SECTION goes; code reads master data)."""
    sub = {' '.join((r.get('food') or '').lower().split()) for r in read_rows(os.path.join(masters, 'NON-INGREDIENT.csv'))
           if (r.get('classification') or '').strip().upper() == SUB}
    return frozenset(w for w in sub | optional_word_texts(kinds={'heading'}) if w)


HEADING = heading_words()
POINT = re.compile(r'\(\s*see\s+(?:the\s+)?(?:recipe\b[^)]*|below|above)\s*\)|\brecipe (?:below|above)\b', re.I)
EDGE = re.compile(r'(?:(?<=\s)|^)[;!"“”\'‘’]+(?!\d)|(?<![\d?])[;!"“”\'‘’]+(?=\s|$)')


def text_variants(text, allow_comma=True):
    """-> [(rule, new text, extra tests)] for the text clean-ups, in order."""
    out = []                                                     # v14: D1 and C1 dropped (spec 4.5)
    out.append(('T27', text, {'T27'}))
    if EDGE.search(text) and '?' not in text: out.append(('N3', cap.ws(EDGE.sub('', text)), set()))
    return out


def read_item(text, ctx):
    """-> one item dict with master food, or None (frozen read_phrase, Stage 3 reading: no or-split, no second food)."""
    kind, got, _ = cap.read_phrase(text, ctx, set(), stage3=True)
    if kind != 'items' or len(got) != 1: return None
    g = dict(got[0]); row = g.pop('_row', None)
    return g if row is not None else None


def tie_rules(ph, ctx):
    """PS SP on one unknown item phrase (v14: MT GF BD dropped). -> (rule, [items]) or None."""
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
                                                                 # v14: MT, GF, BD dropped (spec 4.5)
    return None


def sub_header(j, reason):
    out = {k: j.get(k) for k in cap.LOADER}
    out.update(cap.EMPTY, no_food_reason=reason, phrase=j['raw'], classification=SUB)
    return out


# v14: item_state from phase5/line_state_v15.py.


def with_tests(extra, fn, *a, **k):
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
        vs = text_variants(ph)                                           # v14: N4 dropped (spec 4.5)
        for rule, new, extra in vs:
            if rule != 'T27' and new == ph: continue
            kind, got, _ = with_tests(extra, cap.read_phrase, new, ctx, set(), stage3=True)
            if kind != 'items' or len(got) != 1: continue
            g = dict(got[0]); row = g.pop('_row', None)
            if row is None: continue
            items[n] = g; rules.append(rule); break
    if not rules: return None
    rel = {'and': 'AND', 'or': 'OR', 'mixed': 'MIXED', 'or(and)': 'OR(AND)'}.get(j.get('food_relation') or '', 'none')
    if j.get('optional'):                                                # v2: optional line = OR over all foods (PO 1 Dec)
        st = max((item_state(i) for i in items), key=cap.RANK.get)
    else:
        if rel in ('MIXED', 'OR(AND)') and not cap.structure_ok(j.get('structure', ''), len(items)): return None   # v2, 12.2
        st = cap.combine([item_state(i) for i in items], rel, j.get('structure', ''))
    out = dict(j); out['foods'] = items; out.pop('occurrences', None); out.pop('state', None)
    return '+'.join(rules), out, st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run'); ap.add_argument('masters'); ap.add_argument('unclear'); ap.add_argument('outdir')
    ap.add_argument('--db', default=cap.DB)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    cap.TESTS.update(RUN_TESTS | cap.PO_ON); cap.P0_ON.update(RUN_P0)               # v3_3 rules on by default (PO 25 Nov)
    ctx = cap.make_ctx(a.masters)
    cap.MIO.write_file_hashes(a.outdir, a.masters)                              # v14: spec 6.2 masters check
    ctx.junkcheck = {}                                                          # v9: T1 off; JUNK-CHECK is not a master
    unclear = set()
    if os.path.isfile(a.unclear):
        with open(a.unclear, encoding='utf-8', newline='') as fh:
            for r in csv.DictReader(fh):
                if (r.get('food') or '').strip(): unclear.add(r['food'].strip().lower())

    mixed = set()                                                                   # v2: RUN/MIXED.csv
    mpath = os.path.join(a.run, 'MIXED.csv')
    if os.path.exists(mpath):
        with open(mpath, encoding='utf-8', newline='') as fh: mixed = {csv_key(r) for r in csv.DictReader(fh)}   # v10
        shutil.copyfile(mpath, os.path.join(a.outdir, 'MIXED.csv'))
    upath = os.path.join(a.run, 'UNCLEAR-LINES.csv')                              # v2 (#580): two amounts, two
    if os.path.exists(upath):                                                      # foods -> UNCLEAR; not re-read
        with open(upath, encoding='utf-8', newline='') as fh: mixed |= {csv_key(r) for r in csv.DictReader(fh)}  # v10
        shutil.copyfile(upath, os.path.join(a.outdir, 'UNCLEAR-LINES.csv'))
    state, changes = {}, []
    not_reread_mark = [0, 0]                                                        # v10: lines, recipe lines
    res_d, res_r, before, after = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    with open(os.path.join(a.run, 'lines.jsonl'), encoding='utf-8') as fin, \
            open(os.path.join(a.outdir, 'lines.jsonl'), 'w', encoding='utf-8') as fout:
        for line in fin:
            j = json.loads(line); o = j['occurrences']; st = j['state']; before[st] += o
            nread = len(state) + 1                                                          # v2: progress
            if nread % 500000 == 0: print('leftover: %d lines read' % nread, flush=True)
            jk = record_key(j)                                                              # v10: line + optional (+ site)
            if st == 'unknown' and jk not in mixed and \
                    cap.line_optional(j['raw'], j.get('group')) != bool(j.get('optional')):  # v10: mark would change
                not_reread_mark[0] += 1; not_reread_mark[1] += o
            elif st == 'unknown' and jk not in mixed:                                  # v2: not MIXED.csv lines
                got = (several_foods if j.get('foods') else one_food)(j, ctx, unclear)
                if got and got[2] != 'unknown':
                    rule, new, nst = got
                    old = ' | '.join(i.get('phrase', '') for i in (j.get('foods') or [j]))
                    newf = ' | '.join('%s -> %s' % (i.get('food', ''), i.get('master_food', '')) for i in (new.get('foods') or [new]))
                    cls = ' | '.join(i.get('classification', '') for i in (new.get('foods') or [new]))
                    changes.append([rule, j['raw'], old, newf, cls, nst, o])
                    res_d[(rule, nst)] += 1; res_r[(rule, nst)] += o
                    keep = {'optional': bool(j.get('optional'))}                          # v10: original mark
                    if 'domain' in j: keep['domain'] = j['domain']                         # v10: Header, site
                    j = dict(new, **keep, occurrences=o, state=nst); st = nst
            if record_key(j) != jk: raise SystemExit('v10: key changed on re-read: %r' % (jk,))
            if jk in state: raise SystemExit('v10: two records with one key: %r' % (jk,))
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
                                          'missing') for ln in lns if isinstance(ln, dict))   # v10: same key as capture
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
