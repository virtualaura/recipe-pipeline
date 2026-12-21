"""Pages per category, per domain, and the pages that can be pushed (PO 19-OCT: "the total count then the share and
count that are 100% on cat1, 100% on cat 2, and 100% on cat 3. then share and count of those that can be pushed e.g.
100% on cat1 and 100% on cat2 - and this needs to include the new author fields too").

    /usr/bin/python3 phase4/cc-headless/category_report.py

Per page, from each domain's last run in state/cc-templates.db (redirected URLs are already out, G-14):
  Cat1   name, ingredient rows and image checks pass (level 1, 1-2 or 1-2-3)
  Cat2   author, servings and photo-credit checks pass (score.py sets), counted on their own
  Cat2+  Cat2, and every author the page's JSON-LD names is captured (site, team and editorial names aside, and names
         the page's visible text does not print, H-19)
  Cat3   times, category/cuisine and image-alt checks pass, and recipe_source / recipe_book are not printed-but-missed
         (state not_captured; measured only in runs made after 19-OCT 11:00). Cat3 since PO 20-OCT
  Pushable = Cat1 and Cat2+.
Checks passed, not validated. Output: reports/phase4/cc-templates/category-report-19oct/ (category-report.csv, .md).

Per-page list for the Phase 5 load (20-OCT), same folder:
  pushable-pages.csv    one row per recipe page of each domain's last run: run_id, level, cat1, cat2, cat2plus, cat3,
                        pushable, fail_reason (empty when pushable), generated_at
  pushable-domains.csv  one row per domain: run_id, run finish time, template version, pages, pushable, h10_status
                        (author fix saved / retrofit held / not done), redirected pages excluded, generated_at
Redirected URLs (G-14) are re-read from verify.db at report time (domain_run.redirected), so a run made before the
G-14 change cannot let one through; they are listed with fail_reason "redirected (G-14)".

    /usr/bin/python3 phase4/cc-headless/category_report.py --stale   # domains whose last run is newer than the files
"""
import argparse
import csv
import html
import json
import re
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'reports/phase4/cc-templates/category-report-19oct'
FIELDS_FROM = time.mktime(time.strptime('2026-10-19 11:00', '%Y-%m-%d %H:%M'))   # runs with recipe_source / recipe_book states
OK2 = {'author': {'agrees_jsonld', 'captured', 'absent_confirmed', 'site_name', 'not_found'},
       'servings': {'captured', 'absent_confirmed', 'not_found'},
       'image_credit': {'captured', 'not_needed_no_image', 'absent_confirmed', 'not_found'}}
OK3 = {'times': {'captured', 'absent_confirmed', 'not_found'}, 'category_cuisine': {'captured', 'not_found'},
       'image_alt': {'captured', 'not_needed_no_image', 'not_found'}}
H10_FROM = time.mktime(time.strptime('2026-10-19 17:00', '%Y-%m-%d %H:%M'))   # author retrofit 92365ee9 (17:29)
H10_SESSIONS_FROM = time.mktime(time.strptime('2026-10-19 18:33', '%Y-%m-%d %H:%M'))   # author causes in fix sessions, d968a206
SITE_WORDS = re.compile(r'\b(team|editorial|editors?|test kitchen|staff|kitchen)\b', re.I)


def ld_names(v, site):
    try:
        v = json.loads(v) if isinstance(v, str) and v[:1] in '[{"' else v
    except ValueError:
        pass
    out = []
    for x in (v if isinstance(v, list) else [v]):
        n = x.get('name') if isinstance(x, dict) else x
        if isinstance(n, str) and n.strip():
            n = ' '.join(html.unescape(n).split())   # 'Cyndi O&#039;Meara' as printed (changinghabits.com.au)
            if site not in n.lower().replace(' ', '') and not SITE_WORDS.search(n):
                out.append(n.lower())
    return out


def h10_status(cc, retro):
    """{domain: (status, version, saved_at)}: 'author fix saved' when a template version was saved by the author
    retrofit (from 19-OCT 17:00) or by a fix session or regate install with the author causes (from 19-OCT 18:33);
    'retrofit held' when retrofit_authors.py held the domain; else 'not done'."""
    out = {}
    for d, v, reason, at in cc.execute('SELECT domain, version, reason, created_at FROM template_version WHERE created_at >= ? '
                                       'ORDER BY created_at', (H10_FROM,)):
        if reason.startswith('retrofit: author_name') or (at >= H10_SESSIONS_FROM and reason.startswith(('headless', 'regate'))):
            out[d] = ('author fix saved', v, time.strftime('%Y-%m-%d %H:%M', time.localtime(at)))
    for d, r in retro.items():
        if d not in out and isinstance(r, dict) and r.get('status') == 'held':
            out[d] = ('retrofit held', None, None)
    return out


def stale():
    """Domains whose last run differs from the run in pushable-domains.csv: those rows are out of date."""
    f = OUT / 'pushable-domains.csv'
    if not f.exists():
        print('no pushable-domains.csv; run category_report.py')
        return 1
    rows = list(csv.DictReader(open(f)))
    cc = sqlite3.connect(f"file:{ROOT / 'state/cc-templates.db'}?mode=ro", uri=True)
    now = dict(cc.execute('SELECT domain, last_run FROM domain WHERE last_run IS NOT NULL'))
    old = [r['domain'] for r in rows if str(now.get(r['domain'])) != r['run_id']]
    new = sorted(set(now) - {r['domain'] for r in rows})
    print(f"generated {rows[0]['generated_at'] if rows else '?'}; {len(old)} of {len(rows)} domains have a newer run"
          f"{': ' + ', '.join(old[:20]) if old else ''}; {len(new)} domains not in the file")
    return 1 if old or new else 0


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--stale', action='store_true', help='list domains rerun since the files were written; exit 1 if any')
    if a.parse_args().stale:
        sys.exit(stale())
    sys.path.insert(0, str(ROOT / 'phase4/cc-templates'))
    import domain_run as dr
    sys.path.insert(0, str(ROOT / 'phase4/cc-headless'))
    global L
    import cc_loop as L
    generated = time.strftime('%Y-%m-%d %H:%M:%S')
    cc = sqlite3.connect(f"file:{ROOT / 'state/cc-templates.db'}?mode=ro", uri=True)
    p4 = sqlite3.connect(f"file:{ROOT / 'state/phase4.db'}?mode=ro", uri=True)
    try:
        p4.execute('SELECT 1 FROM sqlite_master LIMIT 1').fetchall()
    except sqlite3.OperationalError:   # WAL file gone after the last writer closed: nothing pending (domain_run.ro)
        if (ROOT / 'state/phase4.db-wal').exists():
            raise
        p4 = sqlite3.connect(f"file:{ROOT / 'state/phase4.db'}?mode=ro&immutable=1", uri=True)
    rows = []
    retro_f = ROOT / 'phase4/cc-headless/loop/retrofit-authors.json'
    h10 = h10_status(cc, json.loads(retro_f.read_text()) if retro_f.exists() else {})
    OUT.mkdir(parents=True, exist_ok=True)
    pf = open(OUT / 'pushable-pages.csv', 'w', newline='')
    pw = csv.writer(pf)
    pw.writerow(['domain', 'url', 'run_id', 'level', 'cat1', 'cat2', 'cat2plus', 'cat3', 'pushable', 'fail_reason', 'generated_at'])
    doms = []
    for d, run, fin, tv in cc.execute('SELECT d.domain, d.last_run, r.finished_at, r.template_version FROM domain d '
                                      'JOIN run r ON r.run_id=d.last_run').fetchall():
        redir = dr.redirected(d)
        site = d.split('.')[0].replace('-', '')
        ld = {u: a for u, a in p4.execute("SELECT url, ld_author FROM page WHERE domain IN (?,?) AND ld_author IS NOT NULL AND ld_author!=''",
                                          (d, 'www.' + d))}
        fv = defaultdict(dict)
        for u, f, st, v in cc.execute("SELECT url, field, state, value_json FROM field WHERE run_id=? AND field IN ('author_name','recipe_source','recipe_book')", (run,)):
            fv[u][f] = (st, v)
        measured = (fin or 0) >= FIELDS_FROM
        c = defaultdict(int)
        for u, lvl, cj in cc.execute("SELECT url, level, checks_json FROM page WHERE run_id=? AND level!='none_no_recipe'", (run,)):
            k = json.loads(cj or '{}')
            if u in redir:   # G-14, re-read from verify.db
                c['redirected'] += 1
                pw.writerow([d, u, run, lvl, 0, 0, 0, 0, 0, 'redirected (G-14)', generated])
                continue
            c['pages'] += 1
            c1 = lvl in ('1', '1-2', '1-2-3')
            c2 = all(k.get(x) in s for x, s in OK2.items())
            c3 = all(k.get(x) in s for x, s in OK3.items())   # recipe_source / recipe_book added below (Cat3, PO 20-OCT)
            cap = (fv[u].get('author_name') or (None, None))[1]
            cap = ' | '.join(json.loads(cap) if cap and cap.startswith('[') else [json.loads(cap)] if cap else []).lower() if cap else ''
            missing = [n for n in ld_names(ld.get(u), site) if n not in cap]
            if missing:   # a JSON-LD author the page never prints ('mdmadmin', 'admin') is not a gap (H-19, as cc_loop)
                vis = L._visible_text(d, u)
                missing = [n for n in missing if n in vis]
            authors_ok = not missing
            src_ok = all((fv[u].get(f) or ('',))[0] != 'not_captured' for f in ('recipe_source', 'recipe_book'))
            c3 = c3 and (src_ok if measured else True)
            c2p = c2 and authors_ok
            c['cat1'] += c1
            c['cat2'] += c2
            c['cat3'] += c3
            c['cat2_authors_incomplete'] += c2 and not authors_ok
            c['cat3_source_or_book_missed'] += measured and not src_ok
            c['cat2plus'] += c2p
            c['cat1_cat2'] += c1 and c2
            c['pushable'] += c1 and c2p
            c['cat1_cat2_cat3'] += c1 and c2p and c3
            why = ([] if c1 else [f'cat1: level {lvl}']) + \
                  [f'cat2: {x} {k.get(x)}' for x, s in OK2.items() if k.get(x) not in s] + \
                  ([f"authors not captured: {'; '.join(missing[:3])}"] if c2 and not authors_ok else [])
            pw.writerow([d, u, run, lvl, int(c1), int(c2), int(c2p), int(c3), int(c1 and c2p), ' | '.join(why), generated])
        if c['pages']:
            rows.append({'domain': d, **c, 'source_book_measured': 'yes' if measured else 'no'})
        hs, hv, ha = h10.get(d, ('not done', None, None))
        doms.append([d, run, time.strftime('%Y-%m-%d %H:%M', time.localtime(fin)) if fin else '', tv, c['pages'],
                     c['pushable'], c['redirected'], hs, hv or '', ha or '', generated])
    pf.close()
    with open(OUT / 'pushable-domains.csv', 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['domain', 'run_id', 'run_finished', 'template_version', 'pages', 'pushable', 'redirected_excluded',
                    'h10_status', 'h10_template_version', 'h10_saved_at', 'generated_at'])
        w.writerows(doms)
    rows.sort(key=lambda r: -r['pushable'])
    cols = ['domain', 'pages', 'cat1', 'cat2', 'cat3', 'cat2plus', 'cat2_authors_incomplete', 'cat3_source_or_book_missed',
            'cat1_cat2', 'pushable', 'cat1_cat2_cat3', 'source_book_measured']
    with open(OUT / 'category-report.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows({k: r.get(k, 0) for k in cols} for r in rows)
    T = {k: sum(r.get(k, 0) for r in rows) for k in cols[1:-1]}
    val = defaultdict(lambda: defaultdict(dict))   # validation sample 18-OCT: domain -> category -> url -> right?
    for x in csv.DictReader(open(ROOT / 'reports/phase4/cc-templates/validation-sample-18oct/items.csv')):
        if x['verdict'] != 'cannot_judge':
            v = val[x['domain']][x['category']]
            v[x['url']] = v.get(x['url'], True) and x['verdict'] == 'right'
    def vr(d, cat):
        v = val[d][cat] if d else {u: ok for dd in val.values() for u, ok in dd[cat].items()}
        return f'{sum(v.values())} / {len(v)}' if v else '—'
    md = ['# Pages that pass every check, per category, and pages that can be pushed — 19-OCT', '',
          'Source: each domain\'s last run in `state/cc-templates.db`; JSON-LD authors from `state/phase4.db`. Script: '
          '`phase4/cc-headless/category_report.py`. Redirected URLs are already out (G-14).', '',
          '**(100%)** = every check of that category passes on the page. A check pass is not a validation. '
          '**Validated correct** = pages an Opus reviewer read on 18-OCT and found right in every field of the category, '
          'out of the pages it judged.', '',
          '- **Cat1:** name, ingredient rows, image.',
          '- **Cat2:** author, servings, photo credit. **Cat2+:** Cat2, with every JSON-LD author captured.',
          '- **Cat3:** times, category or cuisine, image alt, and no printed recipe source or book title missed (PO 20-OCT; '
          'measured only on domains rerun after 19-OCT 11:00).', '',
          f'**All {len(rows)} domains: {T["pages"]:,} recipe pages.**', '',
          '| | Pages | Validated correct |', '|---|---:|---:|',
          f'| Cat1 (100%) | {T["cat1"]:,} | {vr(None, "cat1")} |',
          f'| Cat2 (100%) | {T["cat2"]:,} | {vr(None, "cat2")} |',
          f'| Cat2+ (100%) | {T["cat2plus"]:,} | |',
          f'| Cat3 (100%) | {T["cat3"]:,} | not reviewed |',
          f'| **Pushable (Cat1 + Cat2+ both 100%)** | **{T["pushable"]:,}** | |',
          f'| Cat1 + Cat2+ + Cat3 (all 100%) | {T["cat1_cat2_cat3"]:,} | |', '',
          f'Cat2 pages with JSON-LD authors not captured: {T["cat2_authors_incomplete"]:,}. Pages with a printed source or book '
          f'title missed: {T["cat3_source_or_book_missed"]:,}. Measured on '
          f'{sum(r["source_book_measured"] == "yes" for r in rows)} of {len(rows)} domains.', '',
          '## Per domain, by pushable pages', '',
          '| # | Domain | Pages | Cat1 (100%) | Cat2+ (100%) | Cat3 (100%) | Pushable (Cat1 + Cat2+ both 100%) | Validated correct Cat1 | Validated correct Cat2 |',
          '|---:|---|---:|---:|---:|---:|---:|---:|---:|']
    for i, r in enumerate(rows[:150], 1):
        md.append(f"| {i} | {r['domain']} | {r['pages']:,} | {r['cat1']:,} | {r['cat2plus']:,} | {r['cat3']:,} | "
                  f"**{r['pushable']:,}** | {vr(r['domain'], 'cat1')} | {vr(r['domain'], 'cat2')} |")
    md += ['', f'Top 150 of {len(rows)} domains; all, with every column, in `category-report.csv`.']
    (OUT / 'category-report.md').write_text('\n'.join(md) + '\n')
    print('\n'.join(md[:28]))


if __name__ == '__main__':
    main()
