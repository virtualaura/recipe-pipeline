"""is_raw full re-read, read-only (PO 24 Nov: "go, run it on all 780,950").

For every English recipe in state/phase5.db: open its saved page (mirror/<object_path>), apply the domain's current
template (phase4/cc-templates/apply.py), take the method text exactly as phase4/cc-templates/checks.py run() does
(template method selector, else JSON-LD recipeInstructions, else page text after the confirmed end of the ingredient
list; NON_FOOD removed), then:
  - today's rule again: phase4.extract_all.raw_flag (to compare with the stored value),
  - check 1: whole cooking verbs (is_raw_check1.VERB), plus the hints found (tools, smoked, cookie, pressure).
Nothing is written to any database. Per-recipe rows: reports/is-raw-full-24NOV2026/recipes.tsv (resumable).
Summaries: is-raw-cleanup-24NOV2026/full-reread-*.csv.

Limitation: the template used is today's file; the stored value came from the template of the last run.
The recomputed-vs-stored agreement shows how far that matters.

Run: venv/bin/python is-raw-cleanup-24NOV2026/is_raw_full.py [--workers 10]
"""
import argparse
import csv
import gzip
import json
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'phase4/cc-templates'))
sys.path.insert(0, str(HERE))
OUTDIR = ROOT / 'reports/is-raw-full-24NOV2026'
TSV = OUTDIR / 'recipes.tsv'
COLS = ['id', 'domain', 'stored', 'recomputed', 'recomputed_basis', 'method_source', 'method_chars', 'check1',
        'check1_verbs', 'hints', 'error']
HINT = re.compile(r"(?<![\w-])(slow[- ]cookers?|instant pots?|ovens?|microwaves?|smoked|cookies?|pressure|air fryers?|"
                  r"fryers?|steamers?|smokers?|grills?)(?![\w-])", re.I)

_P4 = None


def p4():
    global _P4
    if _P4 is None:
        _P4 = sqlite3.connect(f"file:{ROOT / 'state/phase4.db'}?immutable=1", uri=True)
        _P4.row_factory = sqlite3.Row
    return _P4


def method_of(page, rec, raw):
    """checks.run() method selection, unchanged."""
    import checks as ck
    rows = rec['fields']['ingredients']
    texts = [r['text'] for r in rows]
    lines = ck.page_text(raw)
    start = ck.end_check(texts, lines)[2] if texts else None
    if texts and all(r.get('source') == 'jsonld' for r in rows):
        start = None
    method, source = rec.get('method_text') or '', 'template'
    if not method:
        method, source = ck.ld_method(page), 'jsonld'
    if not method:
        method, source = (ck.text_method(lines, start), 'page_text') if start is not None else ('', 'none')
    return ck.NON_FOOD.sub(' ', method), source


def work(task):
    import apply as ap
    import checks as ck
    import domain_run as dr
    from is_raw_check1 import verbs_in
    from phase4.extract_all import raw_flag
    domain, items = task
    out = []
    try:
        template = json.load(open(dr.template_for(domain)))
    except Exception as e:
        return [[i[0], domain, i[1], '', '', '', '', '', '', '', f'template: {type(e).__name__}'] for i in items]
    for rid, stored, url, path in items:
        try:
            store = {'raw': 'rgd', 'verify': 'srp', 'new': 'new'}.get((path or '').split('/')[0])
            r = p4().execute('SELECT * FROM page WHERE url=? AND store=?', (url, store)).fetchone()
            if r is None:
                r = p4().execute('SELECT * FROM page WHERE domain IN (?,?) AND object_path=?',
                                 (domain, 'www.' + domain, path)).fetchone()
            if r is None:
                out.append([rid, domain, stored, '', '', '', '', '', '', '', 'page row not found'])
                continue
            page = dict(r)
            page.update(path=str((ROOT / 'mirror' / page['object_path']).resolve()), split='full',
                        stored={}, stored_rows=[], html_sha256=None)
            page['ingredient_evidence'] = [{'stored_n': 0}]
            rec = ap.apply(page, template)
            raw = gzip.open(page['path']).read().decode('utf-8', 'replace')
            method, source = method_of(page, rec, raw)
            title = ck.clean_title(rec['fields'].get('recipe_name') or page.get('ld_name') or page.get('title'))
            v, basis = raw_flag(method, title)
            vs = verbs_in(method)
            hints = sorted({h.lower() for h in HINT.findall(method)})
            out.append([rid, domain, stored, '' if v is None else str(int(v)), basis, source, len(method),
                        'cooked' if vs else ('none' if method else 'no method'),
                        ' '.join(sorted({w for _, w in vs})[:6]), ' '.join(hints), ''])
        except Exception as e:
            out.append([rid, domain, stored, '', '', '', '', '', '', '', f'{type(e).__name__}: {str(e)[:80]}'])
    return out


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument('--workers', type=int, default=10)
    args = ap_.parse_args()
    t0 = time.time()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    done = set()
    if TSV.exists():
        with open(TSV) as f:
            done = {l.split('\t', 1)[0] for l in f if l.strip()} - {'id'}
    p5 = sqlite3.connect(f"file:{ROOT / 'state/phase5.db'}?immutable=1", uri=True)
    rows = p5.execute("SELECT r.id, r.domain, r.is_raw, r.url, json_extract(p.page,'$.object_path') FROM recipes r"
                      " LEFT JOIN recipe_processing p ON p.recipe_id = r.id WHERE r.language='en'").fetchall()
    by_dom = defaultdict(list)
    for rid, dom, v, url, path in rows:
        if rid not in done:
            by_dom[dom].append((rid, v, url, path))
    tasks = [(d, items[i:i + 200]) for d, items in by_dom.items() for i in range(0, len(items), 200)]
    total = len(rows)
    print(f'english recipes {total:,}; already done {len(done):,}; tasks {len(tasks):,}', flush=True)
    new = not TSV.exists()
    n = len(done)
    with open(TSV, 'a', newline='') as f, ProcessPoolExecutor(max_workers=args.workers) as pool:
        w = csv.writer(f, delimiter='\t')
        if new:
            w.writerow(COLS)
        futs = [pool.submit(work, t) for t in tasks]
        last = time.time()
        for fu in as_completed(futs):
            res = fu.result()
            w.writerows(res)
            n += len(res)
            if time.time() - last > 30:
                f.flush()
                el = time.time() - t0
                print(f'  {n:,}/{total:,} recipes  {el/60:.1f} min', flush=True)
                last = time.time()
    print(f'read done {n:,} in {(time.time()-t0)/60:.1f} min', flush=True)
    summarise()


def summarise():
    tag = {'0': 'cooked', '1': 'raw', '': 'empty', None: 'empty'}
    move, src, agree, err = Counter(), Counter(), Counter(), Counter()
    byword = defaultdict(Counter)
    drops = []
    with open(TSV) as f:
        for r in csv.DictReader(f, delimiter='\t'):
            if r['error']:
                err[r['error'].split(':')[0]] += 1
                continue
            stored, recomp = tag.get(r['stored'], r['stored']), tag.get(r['recomputed'], 'empty')
            agree[('same' if stored == recomp else 'different', stored, recomp)] += 1
            move[(recomp, r['check1'])] += 1
            src[(r['method_source'], r['check1'])] += 1
            word = r['recomputed_basis'].partition(': ')[2].lower() if recomp == 'cooked' else recomp
            byword[word][r['check1']] += 1
            if recomp == 'cooked' and r['check1'] != 'cooked':
                drops.append((r['id'], r['domain'], r['recomputed_basis'], r['method_source'], r['method_chars'], r['hints']))

    def w(name, header, data):
        with open(HERE / name, 'w', newline='') as f:
            c = csv.writer(f)
            c.writerow(header)
            c.writerows(data)
        print(f'wrote {name} ({len(data)} rows)', flush=True)

    w('full-reread-read-errors.csv', ['error', 'recipes'], err.most_common())
    w('full-reread-stored-vs-recomputed.csv', ['agreement', 'stored', 'recomputed', 'recipes'], sorted([(*k, n) for k, n in agree.items()]))
    w('full-reread-value-change.csv', ['todays_rule', 'check1', 'recipes'], sorted([(*k, n) for k, n in move.items()]))
    w('full-reread-by-method-source.csv', ['method_source', 'check1', 'recipes'], sorted([(*k, n) for k, n in src.items()]))
    w('full-reread-drops-by-old-deciding-word.csv', ['todays_deciding_word', 'recipes', 'check1_cooked', 'check1_none', 'check1_no_method'],
      sorted([(k, sum(c.values()), c['cooked'], c['none'], c['no method']) for k, c in byword.items()], key=lambda x: -x[1]))
    w('full-reread-cooked-recipes-with-no-cooking-verb.csv', ['id', 'domain', 'todays_basis', 'method_source', 'method_chars', 'hints'], drops)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--summarise']:
        summarise()
    else:
        main()
