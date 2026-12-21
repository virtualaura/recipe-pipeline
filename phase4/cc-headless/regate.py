"""Re-test rejected fix templates on the pages they target, not only the 150-page sample (PO, 17-OCT).

    /usr/bin/python3 phase4/cc-headless/regate.py [--domains D ...]              # verdicts only, writes loop/regate.json
    /usr/bin/python3 phase4/cc-headless/regate.py --install D ... [--replace-fixtures D ...] [--allow-down URL ...]
                                                  [--allow-down-file FILE]

The fix gate in cc_loop.py compares levels on 150 random pages, so a fix for a layout those pages lack ties and is
rejected. Here the old and the new template are applied to every page the fix session was given as a failure (up to
MAX_TARGET) plus the same 150 sample pages. A fix passes when no page drops a level, at least one page rises and no page
errors. A pass whose fixtures fail is listed with expected and new values; --replace-fixtures re-records those fixtures
from the new template after review. --install saves the template, runs the domain and commits, as a kept fix does.
Does not write loop/state.json (fix_round.py may be running); verdicts and installs go to loop/regate.json.
"""
import argparse
import json
import queue
import random
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cc_loop as L  # noqa: E402

RANK = {'unqualified': 0, '1': 1, '1-2': 2, '1-2-3': 3}
MAX_TARGET = 400
OUT = L.LOOP / 'regate.json'
ROUND2_START = '2026-10-17 19:31'


def candidates():
    """Rejected fixes whose template is still on disk; a round-2 domain only once round 2 has processed it."""
    st = L.load_state().get('_fix', {})
    round2 = set((L.LOOP / 'fix-round-2-domains.txt').read_text().split())
    out = []
    for d, rec in st.items():
        if rec.get('status') != 'fix_rejected' or not (L.LOOP / 'work' / f'{d}.fix' / 'template.json').exists():
            continue
        if d in round2 and rec.get('at', '') < ROUND2_START:
            continue
        out.append(d)
    return sorted(out)


def levels(pages, t):
    """{url: level} and {url: ingredient row texts} of template t; levels.pages holds tool._one's record per URL."""
    import tool
    res, rows, full = {}, {}, {}
    for p in pages:
        p = dict(p, html_sha256=None)
        r = tool._one((p, t))
        full[p['url']] = r
        res[p['url']] = 'err' if 'err' in r else r.get('level')
        if 'err' not in r:
            try:
                rows[p['url']] = [x['text'] for x in tool.ap.apply(dict(p, split='full'), t)['fields']['ingredients']]
            except Exception:
                rows[p['url']] = []
    levels.pages = full
    return res, rows


def split_off(row, new):
    """The old row was a row plus a heading the new template splits off ('1/2 cup dried cranberries Dressing' ->
    '1/2 cup dried cranberries' + heading 'Dressing', bravabod.com 18-OCT): kept, not lost."""
    return any(row.startswith(n) and 0 < len(row[len(n):].split()) <= 5 for n in new if n)


def rows_lost(old_rows, new_rows):
    """Amount-led rows the old template captured and the new one does not (17-OCT: a page that already fails Cat1 cannot
    drop a level, so lost ingredient rows there were invisible to the level comparison)."""
    from phase4.extract_all import AMOUNT
    from phase4.lines import normalise
    out = {}
    for u, old in old_rows.items():
        new = {normalise(x) for x in new_rows.get(u, [])}
        lost = [x for x in old if AMOUNT.match(normalise(x)) and normalise(x) not in new and not split_off(normalise(x), new)]
        if lost:
            out[u] = lost[:5]
    return out


def verdict(d):
    work = L.LOOP / 'work' / f'{d}.fix'
    new = json.loads((work / 'template.json').read_text())
    old = json.loads(L.dr.template_for(d).read_text())
    ps = L.dr.pages_for(d, None)
    random.seed(16)
    sample = random.sample(ps, min(L.FIX_SAMPLE, len(ps)))
    _, _, causes = L.fix_failures(d)
    target = {u for us in causes.values() for u in us}
    target = set(sorted(target)[:MAX_TARGET])
    pages = {p['url']: p for p in sample}
    pages.update({p['url']: p for p in ps if p['url'] in target})
    (a, ra) = levels(pages.values(), old)
    pa = levels.pages
    (b, rb) = levels(pages.values(), new)
    gains, losses = L.field_gain(pa, levels.pages)   # a fix that adds data with no level rise is kept (PO 19-OCT)
    lost = rows_lost(ra, rb)
    up = sum(1 for u in pages if RANK.get(b[u], -1) > RANK.get(a[u], -1))
    down = [u for u in pages if RANK.get(b[u], -1) < RANK.get(a[u], -1)]
    errs = sum(1 for u in pages if b[u] == 'err' and a[u] != 'err')   # a page the old template also fails on is not the fix's error
    with sqlite3.connect(f"file:{L.ROOT / 'state/cc-templates.db'}?mode=ro", uri=True) as db:
        import kit
        _, fails = kit.run_fixtures(db, d, new)
    ok = not errs and not down and not lost and (up > 0 or (gains and not losses))
    # every drop and lost row is listed: an install needs each one reviewed (PO go 20-OCT; it was cut to 5)
    down_detail = {u: {'level': f'{a[u]} -> {b[u]}', 'checks': {k: f"{pa[u]['checks'].get(k)} -> {levels.pages[u]['checks'].get(k)}"
                                                              for k in pa[u].get('checks', {})
                                                              if pa[u]['checks'].get(k) != levels.pages[u].get('checks', {}).get(k)}}
                   for u in down if 'err' not in pa[u] and 'err' not in levels.pages[u]}
    return {'domain': d, 'pages': len(pages), 'up': up, 'down': len(down), 'down_urls': down, 'down_detail': down_detail,
            'errors': errs, 'pass': ok, 'field_gains': len(gains), 'field_losses': len(losses), 'gain_examples': gains[:3],
            'loss_examples': losses, 'rows_lost': len(lost), 'rows_lost_pages': lost,
            'fixtures_failing': [{'url': u, 'field': f, 'expected': str(e)[:300], 'new': str(g)[:300]} for u, f, e, g in fails],
            'at': time.strftime('%Y-%m-%d %H:%M')}


def install(d, replace):
    work = L.LOOP / 'work' / f'{d}.fix'
    t = json.loads((work / 'template.json').read_text())
    path = L.dr.template_for(d)
    old_raw = path.read_text()
    with sqlite3.connect(f"file:{L.ROOT / 'state/cc-templates.db'}?mode=ro", uri=True) as db:
        last = db.execute('SELECT MAX(version) FROM template_version WHERE domain=?', (d,)).fetchone()[0] or 0
    t['domain'], t['version'] = d, last + 1
    path.write_text(json.dumps(t, indent=1, ensure_ascii=False))
    for f in replace:
        L.kit('add-fixture', d, f['url'], f['field'], '--reason', 'regate: re-recorded from the fix template after review (17-OCT)')
    for _ in range(5):   # fix_round.py may hold the database
        code, out = L.kit('save-template', d, '--reason', f'regate of a rejected headless fix: kept on its target pages, v{last + 1}')
        if code == 0 or 'database is locked' not in out:
            break
        time.sleep(60)
    if code:
        path.write_text(old_raw)
        return f'not saved: {out.splitlines()[-1] if out else code}'
    q = queue.Queue()
    q.put((d, f'regate fix v{last + 1}'))
    L.git_commit([path, OUT], [], f'CC headless regate: {d} fix v{last + 1} saved')
    import threading
    threading.Thread(target=L.run_worker, args=(q, {}), daemon=True).start()
    q.join()
    return f'saved v{last + 1}'


def save(d, v):
    """Write one domain's entry, re-reading the file first: two regate.py runs at once each wrote the whole file from
    the copy loaded at their start, and the install run erased 3 verdicts (20-OCT 07:51, SSOT H-22)."""
    rec = json.loads(OUT.read_text()) if OUT.exists() else {}
    rec[d] = v
    tmp = OUT.with_suffix('.tmp')
    tmp.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    tmp.replace(OUT)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--domains', nargs='*', default=None)
    a.add_argument('--install', nargs='*', default=[])
    a.add_argument('--replace-fixtures', nargs='*', default=[], help='domains whose failing fixtures are re-recorded')
    a.add_argument('--allow-down', nargs='*', default=[], help='page URLs whose level drop or row loss was reviewed (check artifact, prose removed)')
    a.add_argument('--allow-down-file', help='file of reviewed page URLs, one per line, added to --allow-down')
    a = a.parse_args()
    if a.allow_down_file:
        a.allow_down += Path(a.allow_down_file).read_text().split()
    if a.install:
        for d in a.install:
            v = verdict(d)
            reviewed = [u for u in v.get('down_urls', []) if u in a.allow_down]
            lost_ok = all(u in a.allow_down for u in v.get('rows_lost_pages', {})) and v.get('rows_lost', 0) <= len(v.get('rows_lost_pages', {}))
            if (v['down'] or v.get('rows_lost')) and len(reviewed) == v['down'] and lost_ok and not v['errors'] and v['up']:
                v['pass'], v['down_reviewed'] = True, reviewed
            if not v['pass']:
                print(f'{d}: no longer passes ({v["up"]} up, {v["down"]} down, {v["errors"]} errors); not installed')
                continue
            if v['fixtures_failing'] and d not in a.replace_fixtures:
                print(f'{d}: {len(v["fixtures_failing"])} fixtures fail; review, then pass --replace-fixtures {d}')
                continue
            v['install'] = install(d, v['fixtures_failing'])
            save(d, v)
            print(f'{d}: {v["install"]}')
        return
    for d in a.domains or candidates():
        try:
            v = verdict(d)
        except Exception as e:
            v = {'domain': d, 'error': f'{type(e).__name__}: {e}'[:300]}
        save(d, v)
        print(f"{d}: " + (v.get('error') or f"{'PASS' if v['pass'] else 'fail'} {v['up']} up, {v['down']} down, "
                                              f"{v['errors']} errors of {v['pages']} pages; rows lost on {v['rows_lost']}; fixtures failing {len(v['fixtures_failing'])}"),
              flush=True)


if __name__ == '__main__':
    main()
