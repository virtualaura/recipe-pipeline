"""Run a domain's template over its saved pages and record every page and field in state/cc-templates.db.

Read-only on sources (phase4.db, join.db, saved HTML). Writes only state/cc-templates.db and the domain CSV under
reports/phase4/cc-templates/. No model call.

    python3 phase4/cc-templates/domain_run.py run DOMAIN [--limit N] [--workers 6]
    python3 phase4/cc-templates/domain_run.py status [DOMAIN]
    python3 phase4/cc-templates/domain_run.py set-status DOMAIN running|in_review|done --note '...'

Field states:
  captured            the template returned a value
  absent_confirmed    not on the page: the page's JSON-LD also lacks it, or the template records the site never shows it
  absent_no_label     nothing captured and no label for the field in the page text (inferred absent)
  not_captured        nothing captured, but the page's JSON-LD or a label in the page text shows the field is there
Domain status: running (a run is in progress), in_review (run finished), done (set by the PO only).
"""
import argparse
import ast
import csv
import gzip
import hashlib
import json
import re
import sqlite3
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup

import apply as ap
import checks as ck
import score as sc
from make_manifest import STORED, stored_rows

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DB = ROOT / 'state/cc-templates.db'
JOIN = ROOT / 'state/legacy-join.db'
VERIFY = ROOT / 'state/legacy-verify.db'
REPORTS = ROOT / 'reports/phase4/cc-templates'
TEMPLATE_DIRS = (HERE / 'templates', HERE / 'pilot2/templates')
OUT_OF_SCOPE = re.compile(r'(^|\.)(cookbooks\.com|tastelist\.[a-z.]+)$')   # PO 13-OCT

# A label in the visible page text showing the field is on the page.
LABEL = {
    'author_name': r'\bby\s+[A-Z][a-z]',
    'servings': r'\b(serves|servings?|yield)\s*:?\s*(about\s+)?\d|\bmakes\s*:?\s*(about\s+)?\d',
    'prep_time': r'\bprep(aration)?\s*(time)?\s*:',
    'cook_time': r'\b(cook|cooking|bake|baking)( time)?\s*:',
    'total_time': r'\btotal( time)?\s*:',
    'recipe_cuisine': r'\bcuisine\s*:',
    'recipe_category': r'\b(category|course)\s*:',
    'image_credit': r'\b(photo(graph|graphy)? by|photo:|image credit|credit:)',
    'recipe_source': r'\b(recipe from|adapted from|recipe courtesy of|courtesy of)\b',
    'recipe_book': r'\b(reprinted (with permission )?from|excerpted (with permission )?from|from the (cook)?book)\b',
}
# A credit label that starts a line or block element, after an optional note number or label ("3.", "Note:",
# "Source –"), or "Recipe adapted from" / "Recipe courtesy of" / "Adapted from" capitalised anywhere in a line ("3g fiber
# — Recipe adapted from Moosewood"), or "recipe (below) is/was adapted from" or "(adapted from" anywhere in a line;
# outside comment threads, related-post lists and figure captions (H-20, PO go 20-OCT): LABEL['recipe_source'] anywhere
# in the text also matched prose ("I got this recipe from a coworker"), reader comments and other recipes' excerpts.
# Used in place of LABEL for these fields.
CREDIT = {'recipe_source': (
    re.compile(r'^\W*(\d+\s*[.)]\s*)?((notes?|source|tips?)\s*[:–—-]\s*)?(recipe credits?\s*[:–—-]|'
               r'((primarily|lightly|slightly|loosely) )?(based on (a |the |this )?recipe from|recipe (adapted )?from|'
               r'adapted from|(recipe )?courtesy of))', re.I),
    re.compile(r'\b(Recipe (adapted from|courtesy of)|Adapted from)\b|'
               r'(?i:\brecipe( below)?( is| was)?( \w+ly)? adapted from\b|\((recipe )?adapted from\b)'))}
BLOCK = ('p', 'div', 'li', 'td', 'th', 'dd', 'dt', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'article', 'aside',
         'header', 'footer', 'blockquote', 'figcaption', 'tr', 'ul', 'ol', 'table', 'main', 'nav', 'form', 'pre')
SKIP_TOKEN = re.compile(r'^(comments?|.*[-_]comments?|comments?[-_].*|commentlist|respond|disqus_thread|wpdiscuz.*|'
                        r'.*related.*|yarpp.*)$', re.I)


def credit_match(name, lines):
    start, inline = CREDIT[name]
    return any(start.match(s) or inline.search(s) for s in lines)


def credit_lines(soup):
    """Visible text as lines, one per block element or <br>, without comment threads, related-post lists or figure
    captions. Changes soup."""
    for t in soup.find_all(lambda t: t.name == 'figcaption' or (t.name not in ('html', 'body', 'main', 'article') and any(
            SKIP_TOKEN.match(k) for k in (t.get('class') or []) + [t.get('id') or '']))):
        if not t.decomposed:
            t.decompose()
    for t in soup.find_all('br'):
        t.replace_with('\n')
    for t in soup.find_all(BLOCK):
        t.insert_before('\n')
        t.append('\n')
    return [ap.clean(s) for s in soup.get_text('').split('\n') if s.strip()]


# JSON-LD columns (phase4.db page row) that show the field is on the page.
LD = {'author_name': 'ld_author', 'servings': 'ld_yield', 'prep_time': 'ld_prep', 'cook_time': 'ld_cook',
      'total_time': 'ld_total', 'recipe_cuisine': 'ld_cuisine', 'recipe_category': 'ld_category'}
CAT = {'recipe_name': 1, 'ingredients': 1, 'ingredient_group': 1, 'image_url': 1, 'author_name': 2, 'servings': 2,
       'image_credit': 2, 'prep_time': 3, 'cook_time': 3, 'additional_time': 3, 'total_time': 3, 'recipe_cuisine': 3,
       'meal_type': 3, 'recipe_category': 3, 'image_alt': 3, 'is_raw': 1,
       'recipe_source': 3, 'recipe_book': 3}   # Cat3 (PO 20-OCT); neither is a level gate   # is_raw: Cat1 provisional (PO 13-OCT), not a gate

SCHEMA = """
CREATE TABLE IF NOT EXISTS domain (
  domain TEXT PRIMARY KEY, status TEXT NOT NULL CHECK (status IN ('running','in_review','done')),
  template_path TEXT, template_version INTEGER, template_sha256 TEXT, last_run INTEGER,
  pages INTEGER, levels_json TEXT, updated_at REAL, note TEXT);
CREATE TABLE IF NOT EXISTS run (
  run_id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT NOT NULL, template_version INTEGER, template_sha256 TEXT,
  code_sha256 TEXT, started_at REAL, finished_at REAL, pages INTEGER, page_limit INTEGER, errors INTEGER,
  results_sha256 TEXT);
CREATE TABLE IF NOT EXISTS page (
  run_id INTEGER NOT NULL, url TEXT NOT NULL, domain TEXT NOT NULL, html_sha256 TEXT, level TEXT, checks_json TEXT,
  error TEXT, PRIMARY KEY (run_id, url));
CREATE TABLE IF NOT EXISTS field (
  run_id INTEGER NOT NULL, url TEXT NOT NULL, field TEXT NOT NULL, category INTEGER, state TEXT NOT NULL,
  value_json TEXT, check_result TEXT, template_alternative INTEGER, PRIMARY KEY (run_id, url, field));
CREATE TABLE IF NOT EXISTS spot_check (
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL, url TEXT NOT NULL, field TEXT, checker TEXT NOT NULL,
  verdict TEXT NOT NULL, note TEXT, checked_at REAL);
CREATE VIEW IF NOT EXISTS current_page AS
  SELECT p.* FROM page p JOIN domain d ON d.domain = p.domain AND d.last_run = p.run_id;
CREATE VIEW IF NOT EXISTS current_field AS
  SELECT f.* FROM field f JOIN page p ON p.run_id = f.run_id AND p.url = f.url
  JOIN domain d ON d.domain = p.domain AND d.last_run = p.run_id;
"""


def ro(path):
    """Read-only connection to a source DB (phase4.db, join.db). A WAL database whose -wal and -shm files were deleted
    when its last writer closed cannot be opened mode=ro ("unable to open database file", 17-OCT 21:28); with no -wal
    file nothing is pending, so it is opened immutable instead."""
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        c.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchall()
    except sqlite3.OperationalError as e:
        if 'unable to open' not in str(e) or Path(f'{path}-wal').exists():
            raise
        c.close()
        c = sqlite3.connect(f'file:{path}?mode=ro&immutable=1', uri=True)
    c.row_factory = sqlite3.Row
    return c


def connect():
    c = sqlite3.connect(DB, timeout=600)   # domain runs (several at once) and kit commands share the file
    try:
        c.execute('PRAGMA journal_mode=WAL')
    except sqlite3.OperationalError:   # another connection holds the file; set on a later connect
        pass
    c.executescript(SCHEMA)
    if 'results_sha256' not in {r[1] for r in c.execute('PRAGMA table_info(run)')}:   # B30, 20-OCT
        try:
            c.execute('ALTER TABLE run ADD COLUMN results_sha256 TEXT')
        except sqlite3.OperationalError as e:   # another process added it first
            if 'duplicate column' not in str(e):
                raise
    return c


def template_for(domain):
    for d in TEMPLATE_DIRS:
        p = d / f'{domain}.json'
        if p.exists():
            return p
    raise FileNotFoundError(f'no template for {domain}')


def site_cards(rows):
    """Share or JSON-LD images on sc.SITE_CARD_PAGES or more of the domain's pages: site cards (PO go G-1 b, 18-OCT)."""
    n = Counter()
    for r in rows:
        imgs = sc.ld(r.get('ld_image')) or []
        imgs = imgs if isinstance(imgs, list) else [imgs]
        urls = [i.get('url') if isinstance(i, dict) else i for i in imgs] + [r.get('og_image')]
        n.update({sc.image_key(u) for u in urls if isinstance(u, str) and u.strip()})
    return frozenset(k for k, v in n.items() if v >= sc.SITE_CARD_PAGES)


def url_key(u):
    """An address without scheme, leading 'www.' or trailing '/' (phase5/url_variants.key; a redirect that only adds or
    drops the trailing '/' is the same page, PO 18-OCT, P5-Def-19)."""
    return re.sub(r'^www\.', '', re.sub(r'^[a-zA-Z]+://', '', u)).rstrip('/')


def redirected(domain):
    """URLs whose verify.db redirect ends at a new address, not a scheme or 'www.' change (PO 18-OCT, SSOT G-14:
    a redirected URL cannot be imported, so it is never worked on)."""
    with ro(VERIFY) as v:
        return {u for u, to in v.execute('SELECT url, redirect_to_url FROM recipe WHERE domain IN (?,?) AND redirect_to_url IS NOT NULL',
                                         (domain, 'www.' + domain)) if to and url_key(to) != url_key(u)}


def pages_for(domain, limit):
    """Saved English pages of the domain, with phase4.db page values and stored join.db values as evidence."""
    out = []
    with ro(ROOT / 'state/phase4.db') as c, ro(JOIN) as j:
        rows = {}
        for r in c.execute('SELECT * FROM page WHERE domain IN (?,?) AND missing=0 ORDER BY url', (domain, 'www.' + domain)):
            rows.setdefault(r['url'], dict(r))
        for u in redirected(domain) & rows.keys():   # SSOT G-14
            del rows[u]
        cards = site_cards(rows.values())
        for r in rows.values():
            r['site_cards'] = cards
            jr = j.execute('SELECT * FROM recipe WHERE url=?', (r['url'],)).fetchone()
            if jr:
                if jr['language'] != 'en':
                    continue
                stored, rows_ = {k: jr[k] for k in STORED}, stored_rows(jr)
            elif r.get('store') == 'new':
                # a page of the new pipeline (pages-new.db → crawl-new.db → GCS new/) has no join.db row and no old
                # stored values (SSOT "Seed and fetch backlog", gap 2). English by default (PO 20-OCT: "the default for
                # all new fetch and capture is english"); a language check is due once work goes beyond the seeds
                stored, rows_ = dict.fromkeys(STORED), []
            else:
                continue
            r.update(path=str((ROOT / 'mirror' / r['object_path']).resolve()), split='full',
                     stored=stored, stored_rows=rows_)
            r['ingredient_evidence'] = [{'stored_n': len(r['stored_rows'])}]
            out.append(r)
            if limit and len(out) >= limit:
                break
    return out


def field_states(page, rec, checks, text, credits=frozenset()):
    """One state per field: captured / absent_confirmed / absent_no_label / not_captured. credits: the CREDIT fields
    whose label starts a line of the page (credit_lines)."""
    f, declared = rec['fields'], set(rec.get('absent_on_page', []))
    states = {}
    for name in CAT:
        if name == 'ingredient_group':
            v = sorted({r['group'] for r in f['ingredients'] if r['group']}) or None
        else:
            v = f.get(name)
        if v:
            states[name] = ('captured', v)
            continue
        ld_has = bool(page.get(LD[name])) if name in LD else False
        if name == 'ingredients':
            st = 'not_captured' if (page.get('ld_ingredients') or page.get('stored_rows')) else 'absent_no_label'
        elif name == 'ingredient_group':
            st = 'absent_no_label'   # no group headings found; ungrouped lists are normal
        elif name in ('image_url', 'image_alt'):
            st = 'absent_confirmed' if checks.get('image') == 'absent_confirmed' else 'not_captured'
        elif name == 'image_credit':
            st = ('absent_confirmed' if name in declared or checks.get('image') == 'absent_confirmed'
                  else 'not_captured' if re.search(LABEL[name], text, re.I) else 'absent_no_label')
        elif name in declared:
            st = 'absent_confirmed'
        elif ld_has:
            st = 'not_captured'
        elif name in CREDIT:
            st = 'not_captured' if name in credits else 'absent_no_label'
        elif name in LABEL and re.search(LABEL[name], text, re.I):
            st = 'not_captured'
        elif page.get('markup') == 'jsonld' and name in LD:
            st = 'absent_confirmed'
        else:
            st = 'absent_no_label'
        states[name] = (st, None)
    return states


def work(args):
    page, template = args
    page.setdefault('html_sha256', None)
    try:
        rec = ap.apply(page, template)
        raw = gzip.open(page['path']).read().decode('utf-8', 'replace')
        checks = sc.check(page, rec, ck.run(page, rec, raw))
        soup = BeautifulSoup(raw, 'lxml')
        for t in soup(ap.DROP):
            t.decompose()
        text = ap.clean(soup.get_text(' '))
        lines = credit_lines(soup)
        states = field_states(page, rec, checks, text, {n for n in CREDIT if credit_match(n, lines)})
        states['is_raw'] = ('captured' if checks['is_raw'] is not None else 'absent_no_label',
                            {'is_raw': checks['is_raw'], 'basis': checks['is_raw_basis']})
        checks['ingredients_check'] = json.dumps({k: checks[k] for k in (
            'ingredients_pass', 'end_check', 'end_detail', 'method_check', 'method_source', 'method_unlisted',
            'method_unlisted_on_page', 'method_unlisted_beyond_seasoning',
            'title_foods_missing', 'possible_heading_rows')}, ensure_ascii=False)
        alts = rec['alternative']
        return {'url': page['url'], 'sha': hashlib.sha256(raw.encode()).hexdigest(), 'level': checks['level'],
                'checks': checks, 'fields': {k: (s, v, alts.get(k)) for k, (s, v) in states.items()}}
    except Exception as e:   # recorded per page; the run continues
        return {'url': page['url'], 'error': f'{type(e).__name__}: {e}'}


def _has_kit():
    return connect().execute("SELECT 1 FROM sqlite_master WHERE name='template_version'").fetchone() is not None


# Functions of this file that only start, copy, record or report a run; a change to them leaves every page's result
# the same, so results_sha leaves them out (B30, PO 20-OCT: "we need to NOT extract everything over and over again").
RUN_ONLY = {'run', 'reusable_run', 'copy_forward', 'pages_to_keep', 'results_sha', 'export', 'status', 'set_status', 'main',
            '_has_kit', 'connect'}


def results_sha():
    """Hash of the code that decides a page's result: every project module loaded (apply, checks, score, make_manifest,
    phase4.extract_all, phase4.lines, count_ingredients_lines ...) and this file without RUN_ONLY and comments. Two
    runs with the same hash and template give the same result for a page with the same HTML."""
    me, venv = Path(__file__).resolve(), ROOT / 'venv'
    files = sorted({p for m in list(sys.modules.values()) if getattr(m, '__file__', None)
                    for p in [Path(m.__file__).resolve()]
                    if p.is_relative_to(ROOT) and not p.is_relative_to(venv) and p != me})
    tree = ast.parse(me.read_text())
    tree.body = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name in RUN_ONLY)]
    h = hashlib.sha256(ast.dump(tree).encode())
    for p in files:
        h.update(str(p.relative_to(ROOT)).encode() + b'\0' + p.read_bytes())
    return h.hexdigest()


def pages_to_keep(pages, already_measured):
    """URLs already measured with no error. The saved file is not opened.

    A recipe page is not downloaded again, so the saved file is not compared.
    Only a page missing from the last measure, or one whose last result was an
    error, is left out of this list and measured.
    """
    return [p['url'] for p in pages if p['url'] in already_measured]


def reusable_run(db, domain, tsha, rsha):
    """The domain's last run, when its template and results_sha equal this run's; else None (a new domain, a new
    template version or changed checks need every page extracted)."""
    r = db.execute('SELECT r.run_id, r.template_sha256, r.results_sha256, r.page_limit FROM domain d JOIN run r ON r.run_id = d.last_run'
                   ' WHERE d.domain=?', (domain,)).fetchone()
    if r and r[1] == tsha and r[3] is None and r[2] == rsha:
        return r[0]
    return None


def copy_forward(db, prev, rid, urls):
    """Page and field rows of the URLs already extracted in run prev, copied into run rid unchanged."""
    with db:
        db.execute('CREATE TEMP TABLE IF NOT EXISTS keep_url (url TEXT PRIMARY KEY)')
        db.execute('DELETE FROM keep_url')
        db.executemany('INSERT INTO keep_url VALUES (?)', ((u,) for u in urls))
        db.execute('INSERT INTO page (run_id, url, domain, html_sha256, level, checks_json, error) SELECT ?, url, domain,'
                   ' html_sha256, level, checks_json, error FROM page WHERE run_id=? AND url IN keep_url', (rid, prev))
        db.execute('INSERT INTO field (run_id, url, field, category, state, value_json, check_result, template_alternative)'
                   ' SELECT ?, url, field, category, state, value_json, check_result, template_alternative FROM field'
                   ' WHERE run_id=? AND url IN keep_url', (rid, prev))


def run(domain, limit, workers, full=False):
    if OUT_OF_SCOPE.search(domain):
        raise SystemExit(f'{domain} is out of scope (PO 13-OCT)')
    tpath = template_for(domain)
    template = json.load(open(tpath))
    tsha = hashlib.sha256(tpath.read_bytes()).hexdigest()
    saved = connect().execute('SELECT 1 FROM template_version WHERE domain=? AND version=? AND sha256=?',
                              (domain, template['version'], tsha)).fetchone() if _has_kit() else None
    if not saved:   # every run's template is in the history
        raise SystemExit(f'{domain} v{template["version"]} is not saved; run kit.py save-template first')
    code = hashlib.sha256(b''.join((HERE / n).read_bytes() for n in ('apply.py', 'score.py', 'checks.py', 'domain_run.py'))).hexdigest()
    rsha = results_sha()
    db = connect()
    prev = None if (full or limit) else reusable_run(db, domain, tsha, rsha)
    started = time.time()
    rid = db.execute('INSERT INTO run (domain, template_version, template_sha256, code_sha256, started_at, page_limit, results_sha256)'
                     ' VALUES (?,?,?,?,?,?,?)', (domain, template['version'], tsha, code, started, limit, rsha)).lastrowid
    db.execute("""INSERT INTO domain (domain, status, template_path, template_version, template_sha256, updated_at) VALUES (?,?,?,?,?,?)
                  ON CONFLICT(domain) DO UPDATE SET status='running', template_path=excluded.template_path,
                  template_version=excluded.template_version, template_sha256=excluded.template_sha256, updated_at=excluded.updated_at""",
               (domain, 'running', str(tpath.relative_to(ROOT)), template['version'], tsha, started))
    db.commit()
    pages = pages_for(domain, limit)
    todo, copied = pages, 0
    if prev:   # pages already measured are copied; a page missing from that run, or an error page, is measured
        done = {row[0] for row in db.execute(
            'SELECT url FROM page WHERE run_id=? AND error IS NULL', (prev,))}
        keep = pages_to_keep(pages, done)
        kept = set(keep)
        todo = [p for p in pages if p['url'] not in kept]
        copy_forward(db, prev, rid, keep)
        copied = len(keep)
    errors, buf = 0, []

    def flush():
        """One short write transaction per batch. Results are buffered while the workers run, so the write lock is not
        held while waiting (18-OCT: 4 parallel runs held it for up to 100 pages each and the others failed 'database is
        locked')."""
        with db:
            for res in buf:
                if 'error' in res:
                    db.execute('INSERT INTO page (run_id, url, domain, error) VALUES (?,?,?,?)', (rid, res['url'], domain, res['error']))
                    continue
                db.execute('INSERT INTO page (run_id, url, domain, html_sha256, level, checks_json) VALUES (?,?,?,?,?,?)',
                           (rid, res['url'], domain, res['sha'], res['level'], json.dumps(res['checks'])))
                db.executemany('INSERT INTO field (run_id, url, field, category, state, value_json, check_result, template_alternative) VALUES (?,?,?,?,?,?,?,?)',
                               [(rid, res['url'], k, CAT[k], s, json.dumps(v, ensure_ascii=False) if v is not None else None,
                                 res['checks'].get('ingredients_check' if k == 'ingredients' else k), alt)
                                for k, (s, v, alt) in res['fields'].items()])
        buf.clear()

    with ProcessPoolExecutor(max_workers=workers) as pool:
        for res in pool.map(work, [(p, template) for p in todo], chunksize=8):
            errors += 'error' in res
            buf.append(res)
            if len(buf) >= 100:
                flush()
    flush()
    levels = dict(db.execute('SELECT level, COUNT(*) FROM page WHERE run_id=? GROUP BY level', (rid,)).fetchall())
    db.execute('UPDATE run SET finished_at=?, pages=?, errors=? WHERE run_id=?', (time.time(), len(pages), errors, rid))
    db.execute("UPDATE domain SET status='in_review', last_run=?, pages=?, levels_json=?, updated_at=? WHERE domain=?",
               (rid, len(pages), json.dumps(levels), time.time(), domain))
    db.commit()
    export(db, domain)
    print(json.dumps({'domain': domain, 'run_id': rid, 'pages': len(pages), 'extracted': len(todo), 'copied': copied,
                      'copied_from_run': prev, 'errors': errors, 'levels': levels,
                      'seconds': round(time.time() - started, 1)}, indent=1))


def export(db, domain):
    """One CSV per domain: page, level, and each field's state and value."""
    REPORTS.mkdir(parents=True, exist_ok=True)
    rows = db.execute("""SELECT p.url, p.level, p.error, f.field, f.state, f.value_json FROM current_page p
                         LEFT JOIN current_field f ON f.run_id = p.run_id AND f.url = p.url WHERE p.domain=? ORDER BY p.url""", (domain,))
    pages = {}
    for url, level, error, field, state, value in rows:
        rec = pages.setdefault(url, {'url': url, 'level': level or 'error', 'error': error or ''})
        if field:
            rec[f'{field}_state'] = state
            rec[f'{field}_value'] = (value or '')[:500]
    cols = ['url', 'level', 'error'] + [f'{f}_{k}' for f in CAT for k in ('state', 'value')]
    with open(REPORTS / f'{domain}.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(pages.values())


def status(domain):
    db = connect()
    q = 'SELECT domain, status, template_version, last_run, pages, levels_json, note FROM domain'
    for r in db.execute(q + (' WHERE domain=?' if domain else ''), ((domain,) if domain else ())):
        print(' | '.join(str(x) for x in r))
        states = db.execute("""SELECT f.field, f.state, COUNT(*) FROM current_field f JOIN current_page p USING (run_id, url)
                               WHERE p.domain=? GROUP BY 1, 2 ORDER BY 1, 2""", (r[0],)).fetchall()
        for field in CAT:
            print(f'   {field}: ' + ', '.join(f'{s} {n}' for f_, s, n in states if f_ == field))


def set_status(domain, value, note):
    db = connect()
    n = db.execute('UPDATE domain SET status=?, note=?, updated_at=? WHERE domain=?', (value, note, time.time(), domain)).rowcount
    db.commit()
    print(f'{domain}: {value}' if n else f'{domain}: not in the database')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run')
    r.add_argument('domain')
    r.add_argument('--limit', type=int)
    r.add_argument('--workers', type=int, default=6)
    r.add_argument('--full', action='store_true', help='extract every page, even when the last run can be reused')
    s = sub.add_parser('status')
    s.add_argument('domain', nargs='?')
    t = sub.add_parser('set-status')
    t.add_argument('domain')
    t.add_argument('value', choices=('running', 'in_review', 'done'))
    t.add_argument('--note', default='')
    a = p.parse_args()
    if a.cmd == 'run':
        run(a.domain, a.limit, a.workers, a.full)
    elif a.cmd == 'status':
        status(a.domain)
    else:
        set_status(a.domain, a.value, a.note)


if __name__ == '__main__':
    main()
