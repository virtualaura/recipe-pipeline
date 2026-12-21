"""B37 re-measure loop (PO 21-OCT: "add the piece that will check for new pages, then run domain_run.py for domains
that already have a template"). Python only: no model session, no week %.

Every --interval seconds, until --hours have passed:
  1. A templated domain is due when its phase4.db page count (missing=0, domain and www.domain) differs from the count
     recorded at its last re-measure (loop/remeasure-state.json). A domain not yet in that file is due when it has
     store='new' pages that its last domain run did not cover, or when it has pages and no run at all.
  2. One due domain runs `domain_run.py run DOMAIN` (B30 reuse: only new or changed pages are extracted): the largest
     new-page count. The ready list is rewritten before the next site, so a one-page update cannot hold a site that
     just received a large upload. A domain already running in another process is left for the next cycle.
  3. Each finished run gets its OVERNIGHT-STATUS line (overnight.py line) and a local commit, as rerun_all.sh / cc_loop.
  4. After a cycle with at least one finished run: category_report.py (D → E: the push-checkable list) and
     po_pipeline_dashboard.py.

    /usr/bin/python3 phase4/cc-headless/remeasure_loop.py --hours 9            # background: nohup … &
    /usr/bin/python3 phase4/cc-headless/remeasure_loop.py --dry-run            # list due domains, run nothing

Log: phase4/cc-headless/loop/remeasure.log (one line per run and per cycle).
"""
import argparse
import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TPL = ROOT / 'phase4/cc-templates'
sys.path.insert(0, str(TPL))
from domain_run import ro   # read-only open with the H-1 immutable fallback (17-OCT)
LOOP = HERE / 'loop'
STATE = LOOP / 'remeasure-state.json'
LOG = LOOP / 'remeasure.log'
PY = '/usr/bin/python3'   # the interpreter rerun_all.sh and cc_loop use for domain_run.py
GIT_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()
OUT_OF_SCOPE = re.compile(r'(^|\.)tastelist\.|(^|\.)cookbooks\.com$')   # domain_run refuses these (PO 13-OCT)


def log(msg):
    line = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {msg}'
    print(line, flush=True)
    with open(LOG, 'a') as f:
        f.write(line + '\n')


def bare(d):
    return re.sub(r'^www\.', '', d or '')


def load_state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(st):
    with STATE_LOCK:   # 22-OCT 00:28: two run threads shared the .tmp file; one rename failed and ended the cycle
        tmp = STATE.with_suffix('.tmp')
        tmp.write_text(json.dumps(st, indent=1, sort_keys=True))
        tmp.replace(STATE)


def due(st):
    """[(domain, phase4 count, new pages)] for templated domains whose saved pages changed, largest new first."""
    with ro(ROOT / 'state/cc-templates.db') as cc:
        templated = {r[0] for r in cc.execute('SELECT DISTINCT domain FROM template_version')}
        last = {r[0]: (r[1], r[2] or 0) for r in cc.execute('SELECT domain, last_run, pages FROM domain')}
    count, new_urls = {}, {}
    with ro(ROOT / 'state/phase4.db') as p:
        for d, n in p.execute('SELECT domain, COUNT(*) FROM page WHERE missing=0 GROUP BY domain'):
            count[bare(d)] = count.get(bare(d), 0) + n
        unseen = [d for d in templated if d not in st and count.get(d)]
        for d, u in p.execute("SELECT domain, url FROM page WHERE store='new' AND missing=0"):
            if bare(d) in unseen:
                new_urls.setdefault(bare(d), set()).add(u)
    out = []
    with ro(ROOT / 'state/cc-templates.db') as cc:
        for d in templated:
            n = count.get(d, 0)
            if not n or OUT_OF_SCOPE.search(d):
                continue
            if d in st:
                if n != st[d]['count']:
                    out.append((d, n, n - st[d]['count']))
                continue
            run_id = last.get(d, (None, 0))[0]
            if not run_id:
                out.append((d, n, n))
                continue
            urls = new_urls.get(d, set())
            if urls:
                have = {r[0] for r in cc.execute('SELECT url FROM page WHERE run_id=?', (run_id,))}
                k = len(urls - have)
                if k:
                    out.append((d, n, k))
                    continue
            st[d] = {'count': n, 'at': None, 'ok': None, 'note': 'seeded: last run covers every store=new page'}
    return sorted(out, key=lambda x: -x[2])


def busy(domain):
    return subprocess.run(['pgrep', '-f', f'domain_run.py run {domain} '], capture_output=True).returncode == 0


def git_commit(paths, msg):
    """Commit only these paths (never the rest of the index), retrying while another process holds index.lock."""
    paths = [str(p) for p in paths if Path(p).exists()]
    if not paths:
        return
    with GIT_LOCK:   # 21-OCT 23:51: two runs finishing together raced on index.lock; the add failed, then the commit
        for _ in range(10):
            subprocess.run(['git', 'add', '-f', *paths], cwd=ROOT, capture_output=True)
            p = subprocess.run(['git', 'commit', '-q', '-m', msg + '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>',
                                '--', *paths], cwd=ROOT, capture_output=True, text=True)
            if not re.search(r'index\.lock|did not match any file', p.stdout + p.stderr):
                break
            time.sleep(3)
    if p.returncode and 'nothing to commit' not in p.stdout + p.stderr:
        log(f'git commit failed ({msg}): {(p.stdout + p.stderr).strip()[-300:]}')


def one(domain, workers):
    """Run domain_run for one domain; (ok, summary text)."""
    p = subprocess.run([PY, 'domain_run.py', 'run', domain, '--workers', str(workers)], cwd=TPL,
                       capture_output=True, text=True)
    if p.returncode:
        return False, ((p.stdout + p.stderr).strip().splitlines() or ['no output'])[-1][-300:]
    try:
        r = json.loads(p.stdout[p.stdout.index('{'):])
        text = (f"pages {r['pages']} extracted {r['extracted']} copied {r['copied']} errors {r['errors']} "
                f"run {r['run_id']} {r['seconds']}s")
    except (ValueError, KeyError):
        text = p.stdout.strip().splitlines()[-1][-200:] if p.stdout.strip() else 'done'
    subprocess.run([PY, 'overnight.py', 'line', domain, '--usage', 'remeasure B37: new pages'], cwd=TPL,
                   capture_output=True, text=True)
    git_commit([ROOT / 'reports/phase4/cc-templates/OVERNIGHT-STATUS.md',
                ROOT / f'reports/phase4/cc-templates/no-recipe/{domain}.txt'],
               f'CC remeasure loop: {domain} new pages run and status line')
    return True, text


def cycle(args, st):
    todo = due(st)
    if args.dry_run:
        for d, n, k in todo:
            print(f'{d}\tphase4 {n}\tnew {k}')
        print(f'{len(todo)} due, {sum(k for _, _, k in todo)} new pages')
        return 0
    save_state(st)
    ranked = [t for t in todo if not busy(t[0])]
    if not ranked:
        log('nothing due')
        return 0
    todo = ranked[:args.max_domains]
    top, _, top_n = todo[0]
    log(f'cycle: {top} +{top_n} ({len(todo)} of {len(ranked)} due)')
    finished = 0

    def go(t):
        d, n, k = t
        try:
            ok, text = one(d, args.workers)
        except Exception as e:   # one domain's error must not end the cycle and skip the category report
            ok, text = False, f'{type(e).__name__}: {e}'
        st[d] = {'count': n, 'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'ok': ok, 'note': text}
        save_state(st)
        log(f'{d}: {"ok" if ok else "FAILED"} (+{k} pages) {text}')
        return ok

    with ThreadPoolExecutor(max_workers=args.par) as ex:
        finished = sum(ex.map(go, todo))
    if finished:
        for script, label in ((HERE / 'category_report.py', 'category report'),
                              (HERE / 'summary.py', 'summary'),
                              (HERE / 'po_pipeline_dashboard.py', 'dashboard')):
            t0 = time.time()
            p = subprocess.run([PY, str(script)], cwd=ROOT, capture_output=True, text=True)
            log(f'{label}: exit {p.returncode} in {time.time() - t0:.0f}s'
                + (f' {(p.stdout + p.stderr).strip()[-200:]}' if p.returncode else ''))
        git_commit([HERE / 'SUMMARY.md', ROOT / 'reports/phase4/cc-templates/category-report-19oct/category-report.csv',
                    ROOT / 'reports/phase4/cc-templates/category-report-19oct/category-report.md'],
                   'CC remeasure loop: summary and category report after new-page runs')
    log(f'cycle done: {finished} of {len(todo)} runs ok')
    return finished


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--hours', type=float, default=9)
    a.add_argument('--forever', action='store_true',
                   help='no hour clock; keep checking for new pages')
    a.add_argument('--interval', type=int, default=600, help='seconds between checks when nothing was due')
    a.add_argument('--par', type=int, default=3, help='domain runs at once (rerun_all.sh RERUN_PAR)')
    a.add_argument('--workers', type=int, default=4, help='workers per domain run')
    a.add_argument('--max-domains', type=int, default=1,
                   help='sites per cycle, largest new-page count first, then the ready list is rewritten')
    a.add_argument('--dry-run', action='store_true')
    args = a.parse_args()
    LOOP.mkdir(exist_ok=True)
    st = load_state()
    if args.dry_run:
        cycle(args, st)
        return
    end = None if args.forever else time.time() + args.hours * 3600
    log(f"remeasure_loop start hours={'forever' if args.forever else args.hours} "
        f"interval={args.interval} par={args.par} workers={args.workers}")
    while end is None or time.time() < end:
        try:
            ran = cycle(args, st)
        except Exception as e:   # a locked or busy DB must not end the night
            log(f'cycle error: {type(e).__name__}: {e}')
            ran = 0
        if not ran:
            wait = args.interval if end is None else min(args.interval, max(0, end - time.time()))
            time.sleep(wait)
    log('remeasure_loop end (hours elapsed)')


if __name__ == '__main__':
    sys.exit(main())
