"""cc_loop.py with the #597 re-screen (Ship 4, O3/O4, PO 07-DEC). cc_loop.py is imported unchanged; only its
module-level candidates() is replaced, so sessions, pacing (loop/pace.json week_target), install and the
domain_run.py subprocess runs are cc_loop's own. domain_run.py runs in its own process (cc_loop.py run_worker), so
results_sha() does not change.

The re-screen: a loop/state.json entry with status 'skipped_screen' and a reason 'N English pages (< F)' (both
F = 50, today's MIN_PAGES, and F = 103, the floor before PO 3-NOV) is screened again with cc_loop.screen() (Python,
no model):
  - passes: the entry is removed from state.json, so the domain is a candidate again (cc_loop's claim screens it
    once more and starts its session);
  - fails: the entry is rewritten with the new reason and English count and `p4_count`, the domain's phase4.db
    page count (missing=0) at that moment.
An entry with `p4_count` is re-screened only after the phase4.db count has grown past it; an entry without one (all
156 on 07-DEC) is re-screened once. A domain whose phase4.db count is below its screen floor is not screened (it
cannot pass) and gets `p4_count`. Bot-check and thin-page skips are never re-screened.

    /usr/bin/python3 phase4/cc-headless/cc_loop_v2.py --dry-run       # re-screen on a copy of state.json, print, write nothing
    caffeinate -is nohup /usr/bin/python3 phase4/cc-headless/cc_loop_v2.py --templates-only [--limit N] > phase4/cc-headless/loop/stdout.txt 2>&1 &

All other options are cc_loop.py's.
"""
import argparse
import copy
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cc_loop as cl  # noqa: E402

COUNT_SKIP = re.compile(r'^\d+ English pages \(< \d+\)$')
_candidates_v1 = cl.candidates


def phase4_counts():
    """{bare domain: phase4.db page rows with missing=0}, 'www.' merged (as cc_loop.candidates)."""
    with cl.dr.ro(cl.ROOT / 'state/phase4.db') as c:
        rows = c.execute('SELECT domain, COUNT(*) FROM page WHERE missing=0 GROUP BY domain').fetchall()
    out = {}
    for d, n in rows:
        d = re.sub(r'^www\.', '', d or '')
        out[d] = out.get(d, 0) + n
    return out


def due_for_rescreen(st, counts):
    """Domains whose state entry is a page-count skip that may be screened again."""
    out = []
    for d, v in st.items():
        if not (isinstance(v, dict) and v.get('status') == 'skipped_screen' and COUNT_SKIP.match(v.get('reason', ''))):
            continue
        if 'p4_count' in v and counts.get(d, 0) <= v['p4_count']:
            continue
        out.append(d)
    return sorted(out)


def rescreen(st, counts=None, save=True, log=None):
    """Re-screen the due page-count skips in st (changed in place). Returns {'passed': [...], 'failed': [...]}."""
    log = log or cl.log
    counts = phase4_counts() if counts is None else counts
    seeds = set(cl.seed_domains())
    res = {'passed': [], 'failed': []}
    for d in due_for_rescreen(st, counts):
        floor = 1 if d in seeds else cl.MIN_PAGES
        n4 = counts.get(d, 0)
        if n4 < floor:
            ok, reason, n = False, st[d]['reason'], st[d].get('pages', 0)
        else:
            ok, reason, n = cl.screen(d, floor)
        if ok:
            del st[d]
            res['passed'].append(d)
            log(f'{d}: re-screen passed ({n} English pages); candidate again (#597)')
        else:
            st[d] = {'status': 'skipped_screen', 'reason': reason, 'pages': n, 'p4_count': n4}
            res['failed'].append(d)
    if save and (res['passed'] or res['failed']):
        cl.save_state(st)
    return res


def candidates(st):
    """cc_loop.candidates after the re-screen. Called under cc_loop.STATE_LOCK by Slots.claim."""
    rescreen(st)
    return _candidates_v1(st)


def dry_run():
    st = copy.deepcopy(cl.load_state())
    counts = phase4_counts()
    skips = [d for d, v in st.items() if isinstance(v, dict) and v.get('status') == 'skipped_screen']
    count_skips = [d for d in skips if COUNT_SKIP.match(st[d].get('reason', ''))]
    due = due_for_rescreen(st, counts)
    print(f'skipped_screen entries: {len(skips)} (page count {len(count_skips)}, bot-check/thin '
          f'{len(skips) - len(count_skips)}); due for re-screen: {len(due)}', flush=True)
    res = rescreen(st, counts, save=False, log=lambda m: print(m, flush=True))
    print(f're-screen: passed {len(res["passed"])}, still failing {len(res["failed"])}', flush=True)
    cands = _candidates_v1(st)
    print(f'candidates after re-screen: {len(cands)}; first 20:', flush=True)
    for d in cands[:20]:
        print(f'  {d} {counts.get(d, 0)}', flush=True)
    print('dry-run: state.json not written, no session started', flush=True)


def main():
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument('--dry-run', action='store_true')
    a, rest = pre.parse_known_args()
    if a.dry_run:
        dry_run()
        return
    cl.candidates = candidates   # Slots.claim looks candidates up in cc_loop's module globals at call time
    sys.argv = [sys.argv[0], *rest]
    cl.main()


if __name__ == '__main__':
    main()
