"""Count what differs between the databases of recipe-global-database (old) and this repository (new) since the copy
of 21 December 2026. Reads only. Writes docs/results/since-move-counts.csv, and for the pages registered only in the
old phase4.db: since-move-pages-by-day.csv (day of download) and since-move-pages-by-site.csv.

Usage: venv/bin/python tools/since_move.py
"""
import csv, os, sqlite3, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

NEW = Path(__file__).resolve().parents[1]
OLD = NEW.parent / 'recipe-global-database'


def both(name):
    c = sqlite3.connect(f'file:{OLD}/state/{name}?mode=ro', uri=True, timeout=60)
    c.execute(f"attach 'file:{NEW}/state/{name}?mode=ro' as n")
    return c


def pages():
    c, out = both('phase4.db'), []
    rows = c.execute('select store, domain, object_path, missing from main.page o where not exists (select 1 from n.page p where p.url = o.url)').fetchall()
    out.append(('pages registered only in the old phase4.db', len(rows)))
    out.append(('  sites of these pages', len({r[1] for r in rows})))
    for s in sorted({str(r[0]) for r in rows}): out.append((f'  of these, store {s}', sum(str(r[0]) == s for r in rows)))
    for lab, root in (('old', OLD), ('new', NEW)):
        out.append((f'  of these, file present in the {lab} mirror/', sum(bool(r[2]) and os.path.exists(root / 'mirror' / r[2]) for r in rows)))
    out.append(('pages registered only in the new phase4.db', c.execute('select count(*) from n.page o where not exists (select 1 from main.page p where p.url = o.url)').fetchone()[0]))
    return out


def crawl():
    c, out = both('crawl-new.db'), []
    for a, b, lab in (('main', 'n', 'old'), ('n', 'main', 'new')):
        for s, k in c.execute(f'select status, count(*) from {a}.urls o where not exists (select 1 from {b}.urls p where p.url_hash = o.url_hash) group by 1'):
            out.append((f'addresses only in the {lab} crawl-new.db, state {s}', k))
    for x, y, k in c.execute('select p.status, o.status, count(*) from main.urls o join n.urls p on p.url_hash = o.url_hash where p.status is not o.status group by 1, 2 order by 3 desc'):
        out.append((f'addresses with another state: new {x}, old {y}', k))
    for a, b, lab in (('main', 'n', 'old'), ('n', 'main', 'new')):
        out.append((f'sites only in the {lab} crawl-new.db', c.execute(f'select count(*) from {a}.domains o where not exists (select 1 from {b}.domains p where p.domain = o.domain)').fetchone()[0]))
    return out



def when():
    """Pages registered only in the old phase4.db: day of download, state in the new crawl-new.db, how found, site."""
    c = both('phase4.db')
    c.execute(f"attach 'file:{OLD}/state/crawl-new.db?mode=ro' as oc"); c.execute(f"attach 'file:{NEW}/state/crawl-new.db?mode=ro' as nc")
    c.execute('pragma temp_store=memory')
    c.execute('create temp table a as select o.url, o.domain, o.object_path from main.page o where not exists (select 1 from n.page p where p.url = o.url)')
    c.execute('create index temp.ap on a(object_path)')
    c.execute('''create temp table b as select a.url, a.domain, u.fetched_at, u.discovered_via via, p.status new_state from oc.urls u
                 join a on a.url = u.url left join nc.urls p on p.url_hash = u.url_hash''')
    def save(name, head, q):
        rows = c.execute(q).fetchall()
        with open(NEW / 'docs/results' / name, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f); w.writerow(head); w.writerows(rows)
        return rows
    day = "case when typeof(fetched_at) in ('integer', 'real') then date(fetched_at, 'unixepoch', 'localtime') else substr(fetched_at, 1, 10) end"
    d = save('since-move-pages-by-day.csv', ('day of download', 'state in the new crawl-new.db', 'pages'), f'select {day}, new_state, count(*) from b group by 1, 2 order by 1, 2')
    s = save('since-move-pages-by-site.csv', ('site', 'pages', 'how the address was found'), "select domain, count(*), group_concat(distinct via) from b group by 1 order by 2 desc, 1")
    for x in d: print('  day', *x)
    for x in s[:12]: print('  site', *x)
    return [('  of the pages only in the old phase4.db, found in the old crawl-new.db', c.execute('select count(*) from b').fetchone()[0])]


def templates():
    c, out = both('cc-templates.db'), []
    for a, b, lab in (('main', 'n', 'old'), ('n', 'main', 'new')):
        r = c.execute(f'select domain, pages, finished_at from {a}.run o where not exists (select 1 from {b}.run p where p.run_id = o.run_id and p.domain = o.domain and p.started_at = o.started_at)').fetchall()
        out.append((f'template runs only in the {lab} cc-templates.db', len(r)))
        out.append((f'  sites of these runs, {lab}', len({x[0] for x in r}))); out.append((f'  pages read in these runs, {lab}', sum(x[1] or 0 for x in r)))
        out.append((f'template versions only in the {lab} cc-templates.db', c.execute(f'select count(*) from {a}.template_version o where not exists (select 1 from {b}.template_version p where p.domain = o.domain and p.sha256 = o.sha256)').fetchone()[0]))
    return out


if __name__ == '__main__':
    t = time.time()
    with ProcessPoolExecutor(4) as ex:
        res = [f.result() for f in [ex.submit(x) for x in (pages, when, templates, crawl)]]
    with open(NEW / 'docs/results/since-move-counts.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(('measure', 'value'))
        for r in res:
            w.writerows(r)
            for m, v in r: print(f'{m}: {v:,}')
    print(f'{time.time() - t:.0f} s')
