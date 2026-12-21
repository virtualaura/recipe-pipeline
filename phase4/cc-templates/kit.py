"""Template toolkit: template history, learning record, regression fixtures and platform library in state/cc-templates.db.

    python3 phase4/cc-templates/kit.py inspect DOMAIN URL [URL ...]          # DOM paths of known values; stored as a learning note
    python3 phase4/cc-templates/kit.py probe DOMAIN 'css' [--urls ...]       # selector matches; stored as a learning note
    python3 phase4/cc-templates/kit.py note DOMAIN --kind finding --note '...' [--url URL]
    python3 phase4/cc-templates/kit.py add-fixture DOMAIN URL FIELD [FIELD ...] --reason '...'   # expected = current template output
    python3 phase4/cc-templates/kit.py test DOMAIN [--template FILE]         # run the domain's fixtures
    python3 phase4/cc-templates/kit.py save-template DOMAIN --reason '...' [--evidence URL ...]  # refuses if a fixture fails
    python3 phase4/cc-templates/kit.py history DOMAIN
    python3 phase4/cc-templates/kit.py fingerprint URL                       # which known platforms a saved page matches
    python3 phase4/cc-templates/kit.py platforms

Read-only on sources. Writes only state/cc-templates.db.
"""
import argparse
import contextlib
import hashlib
import io
import json
import sqlite3
import subprocess
import time
from pathlib import Path

import apply as ap
import checks as ck
import domain_run as dr

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

SCHEMA = """
CREATE TABLE IF NOT EXISTS template_version (
  domain TEXT NOT NULL, version INTEGER NOT NULL, template_json TEXT NOT NULL, sha256 TEXT NOT NULL,
  parent_version INTEGER, reason TEXT NOT NULL, evidence_json TEXT, source TEXT, created_at REAL,
  PRIMARY KEY (domain, version));
CREATE TABLE IF NOT EXISTS learning_note (
  id INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT NOT NULL, url TEXT, kind TEXT NOT NULL
  CHECK (kind IN ('inspect','probe','diff','review','finding','decision')), command TEXT, output TEXT, note TEXT,
  template_version INTEGER, created_at REAL);
CREATE TABLE IF NOT EXISTS fixture (
  domain TEXT NOT NULL, url TEXT NOT NULL, field TEXT NOT NULL, expected_json TEXT, reason TEXT NOT NULL,
  added_in_version INTEGER, created_at REAL, PRIMARY KEY (domain, url, field));
CREATE TABLE IF NOT EXISTS platform (
  name TEXT PRIMARY KEY, fingerprint_json TEXT NOT NULL, starter_domain TEXT, tested INTEGER NOT NULL DEFAULT 0, notes TEXT);
CREATE TABLE IF NOT EXISTS domain_platform (domain TEXT PRIMARY KEY, platform TEXT NOT NULL, note TEXT);
"""


def connect():
    db = dr.connect()
    db.executescript(SCHEMA)
    return db


def page_record(url):
    """The same page dict a domain run builds, for one URL."""
    with dr.ro(ROOT / 'state/phase4.db') as c, dr.ro(dr.JOIN) as j:
        r = c.execute('SELECT * FROM page WHERE url=? AND missing=0', (url,)).fetchone()
        jr = j.execute('SELECT * FROM recipe WHERE url=?', (url,)).fetchone()
    if r is None:
        raise SystemExit(f'no saved page for {url}')
    r = dict(r)
    r.update(path=str((ROOT / 'mirror' / r['object_path']).resolve()), split='kit', html_sha256=None,
             stored={k: jr[k] for k in dr.STORED} if jr else {}, stored_rows=dr.stored_rows(jr) if jr else [])
    r['ingredient_evidence'] = [{'stored_n': len(r['stored_rows'])}]
    return r


def field_value(rec, field, page=None):
    """A template field, or 'check:NAME' for a checks.run value (end_check, method_check, is_raw, ...)."""
    if field.startswith('check:'):
        return ck.run(page, rec)[field[6:]]
    if field == 'ingredients':
        return rec['fields']['ingredients']
    if field == 'ingredient_group':
        return sorted({r['group'] for r in rec['fields']['ingredients'] if r['group']})
    return rec['fields'].get(field)


def current_version(db, domain):
    row = db.execute('SELECT MAX(version) FROM template_version WHERE domain=?', (domain,)).fetchone()
    return row[0]


def run_fixtures(db, domain, template):
    """Return (passed, failures). A fixture fails when the template's value differs from the expected value. Fixtures
    on URLs verify.db records as redirected are skipped (SSOT G-14; bonappetit.com cherry_smash blocked every save, 20-OCT)."""
    import domain_run
    gone = domain_run.redirected(domain)
    fails, n = [], 0
    for url, field, expected in db.execute('SELECT url, field, expected_json FROM fixture WHERE domain=?', (domain,)).fetchall():
        if url in gone:
            continue
        n += 1
        page = page_record(url)
        got = field_value(ap.apply(page, template), field, page)
        if json.dumps(got, sort_keys=True, ensure_ascii=False) != json.dumps(json.loads(expected), sort_keys=True, ensure_ascii=False):
            fails.append((url, field, json.loads(expected), got))
    return n - len(fails), fails


def note(db, domain, kind, url=None, command=None, output=None, text=None):
    db.execute('INSERT INTO learning_note (domain, url, kind, command, output, note, template_version, created_at) VALUES (?,?,?,?,?,?,?,?)',
               (domain, url, kind, command, output, text, current_version(db, domain), time.time()))
    db.commit()


def cmd_inspect(db, a):
    import inspect_page
    for url in a.urls:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            inspect_page.show(page_record(url))
        out = buf.getvalue()
        print(out)
        note(db, a.domain, 'inspect', url, f'inspect {url}', out)


def cmd_probe(db, a):
    urls = a.urls or [r[0] for r in db.execute('SELECT url FROM current_page WHERE domain=? LIMIT 20', (a.domain,))]
    lines = []
    for url in urls:
        soup = ap.load(page_record(url))
        cells = []
        for css in a.css:
            els = soup.select(css)
            v = ap.take(els[0], a.take) if els else ''
            cells.append(f'{len(els):>3} {(v or "")[:60]!r}')
        lines.append(f'{url[-45:]:45} | ' + ' | '.join(cells))
    out = '\n'.join(lines)
    print(out)
    note(db, a.domain, 'probe', None, f"probe {' '.join(a.css)} --take {a.take}", out)


def cmd_add_fixture(db, a):
    path = dr.template_for(a.domain)
    template = json.load(open(path))
    page = page_record(a.url)
    rec = ap.apply(page, template)
    for field in a.fields:
        v = field_value(rec, field, page)
        db.execute('INSERT OR REPLACE INTO fixture (domain, url, field, expected_json, reason, added_in_version, created_at) VALUES (?,?,?,?,?,?,?)',
                   (a.domain, a.url, field, json.dumps(v, ensure_ascii=False), a.reason, template['version'], time.time()))
        print(f'fixture {a.domain} {field}: {json.dumps(v, ensure_ascii=False)[:150]}')
    db.commit()


def cmd_test(db, a):
    template = json.load(open(a.template or dr.template_for(a.domain)))
    ok, fails = run_fixtures(db, a.domain, template)
    print(f'{a.domain}: {ok} fixtures pass, {len(fails)} fail')
    for url, field, exp, got in fails:
        print(f'  FAIL {url} {field}\n    expected {json.dumps(exp, ensure_ascii=False)[:200]}\n    got      {json.dumps(got, ensure_ascii=False)[:200]}')
    return not fails


def cmd_save(db, a):
    path = dr.template_for(a.domain)
    raw = path.read_bytes()
    template = json.loads(raw)
    last = current_version(db, a.domain)
    if last is not None and template['version'] <= last:
        raise SystemExit(f'template version {template["version"]} is not above saved version {last}; bump "version" first')
    ok, fails = run_fixtures(db, a.domain, template)
    if fails and last is not None:   # a fixture the saved version also fails under the current checks is stale, not a regression
        prev = json.loads(db.execute('SELECT template_json FROM template_version WHERE domain=? AND version=?', (a.domain, last)).fetchone()[0])
        _, prev_fails = run_fixtures(db, a.domain, prev)
        stale = {(u, f) for u, f, _, _ in prev_fails}
        for url, field, exp, got in fails:
            if (url, field) in stale:
                print(f'  STALE {url} {field}: expected {json.dumps(exp)[:80]} (the saved v{last} fails it too)')
        fails = [x for x in fails if (x[0], x[1]) not in stale]
    if fails:
        for url, field, exp, got in fails:
            print(f'  FAIL {url} {field}: expected {json.dumps(exp)[:120]} got {json.dumps(got)[:120]}')
        raise SystemExit(f'not saved: {len(fails)} fixture(s) fail')
    db.execute('INSERT INTO template_version (domain, version, template_json, sha256, parent_version, reason, evidence_json, source, created_at) VALUES (?,?,?,?,?,?,?,?,?)',
               (a.domain, template['version'], raw.decode(), hashlib.sha256(raw).hexdigest(), last, a.reason,
                json.dumps(a.evidence or []), 'kit save-template', time.time()))
    db.commit()
    print(f'saved {a.domain} v{template["version"]} ({ok} fixtures pass)')


def cmd_history(db, a):
    for v, parent, reason, ev, src, at in db.execute(
            'SELECT version, parent_version, reason, evidence_json, source, created_at FROM template_version WHERE domain=? ORDER BY version', (a.domain,)):
        print(f'v{v} (from v{parent}) [{src}] {time.strftime("%Y-%m-%d %H:%M", time.localtime(at))}: {reason}')
        for u in json.loads(ev or '[]'):
            print(f'     evidence: {u}')
    n = db.execute('SELECT COUNT(*) FROM fixture WHERE domain=?', (a.domain,)).fetchone()[0]
    notes = db.execute('SELECT kind, COUNT(*) FROM learning_note WHERE domain=? GROUP BY kind', (a.domain,)).fetchall()
    plat = db.execute('SELECT platform FROM domain_platform WHERE domain=?', (a.domain,)).fetchone()
    print(f'fixtures: {n}; learning notes: {dict(notes)}; platform: {plat[0] if plat else "-"}')


def fingerprints(db, soup):
    hits = []
    for name, fp, starter, tested in db.execute('SELECT name, fingerprint_json, starter_domain, tested FROM platform'):
        if any(soup.select_one(css) is not None for css in json.loads(fp)):
            hits.append((name, starter, tested))
    return hits


def cmd_fingerprint(db, a):
    soup = ap.load(page_record(a.url))
    hits = fingerprints(db, soup)
    for name, starter, tested in hits:
        print(f'{name}: starter template {starter or "-"} ({"tested" if tested else "untested"})')
    if not hits:
        print('no known platform')


def cmd_platforms(db, a):
    for name, fp, starter, tested, notes in db.execute('SELECT name, fingerprint_json, starter_domain, tested, notes FROM platform ORDER BY name'):
        doms = [r[0] for r in db.execute('SELECT domain FROM domain_platform WHERE platform=?', (name,))]
        print(f'{name} [{"tested" if tested else "untested"}] starter={starter or "-"} domains={doms}\n   fingerprint {fp}\n   {notes or ""}')


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest='cmd', required=True)
    x = s.add_parser('inspect'); x.add_argument('domain'); x.add_argument('urls', nargs='+')
    x = s.add_parser('probe'); x.add_argument('domain'); x.add_argument('css', nargs='+'); x.add_argument('--urls', nargs='*'); x.add_argument('--take', default='text')
    x = s.add_parser('note'); x.add_argument('domain'); x.add_argument('--kind', default='finding'); x.add_argument('--note', required=True); x.add_argument('--url')
    x = s.add_parser('add-fixture'); x.add_argument('domain'); x.add_argument('url'); x.add_argument('fields', nargs='+'); x.add_argument('--reason', required=True)
    x = s.add_parser('test'); x.add_argument('domain'); x.add_argument('--template')
    x = s.add_parser('save-template'); x.add_argument('domain'); x.add_argument('--reason', required=True); x.add_argument('--evidence', nargs='*')
    x = s.add_parser('history'); x.add_argument('domain')
    x = s.add_parser('fingerprint'); x.add_argument('url')
    s.add_parser('platforms')
    a = p.parse_args()
    db = connect()
    if a.cmd == 'note':
        note(db, a.domain, a.kind, a.url, None, None, a.note)
    elif a.cmd == 'test':
        raise SystemExit(0 if cmd_test(db, a) else 1)
    else:
        {'inspect': cmd_inspect, 'probe': cmd_probe, 'add-fixture': cmd_add_fixture, 'save-template': cmd_save,
         'history': cmd_history, 'fingerprint': cmd_fingerprint, 'platforms': cmd_platforms}[a.cmd](db, a)


if __name__ == '__main__':
    main()
