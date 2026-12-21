"""Fix round without the loop: one fix session per domain, the most template-fixable pages first.

    /usr/bin/python3 phase4/cc-headless/fix_round.py [--limit N] [--model opus] [--timeout 1800] [--dry-run]
    /usr/bin/python3 phase4/cc-headless/fix_round.py --domains D ... [--parallel N] [--note TEXT]

Uses cc_loop's pacing (/usage, loop/inflight.json), fix gate and run worker. Runs alongside cc_loop.py: both write
loop/state.json, and cc_loop.save_state keeps the other process's records (PO 21-OCT). Each saved fix is followed by a full domain run and status line.
Never: git push, network fetch, edits to checks.py / apply.py.

B34 (21-OCT): with --domains, domains already recorded fix_saved or fix_rejected in loop/state.json
are skipped unless --force. The eligible (no --domains) path already skips any domain in _fix.
"""
import argparse
import queue
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cc_loop as L  # noqa: E402

# B34: overnight re-ran the same --domains list after ec=0 and burned week % on known rejects.
DONE_STATUSES = frozenset({'fix_saved', 'fix_rejected'})


def already_done(st, domain):
    """True when loop/state.json _fix already has a terminal outcome for this domain."""
    rec = st.get('_fix', {}).get(domain) or {}
    return rec.get('status') in DONE_STATUSES


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--limit', type=int, default=0, help='stop after N fix sessions (0 = all eligible domains)')
    a.add_argument('--model', default='opus')
    a.add_argument('--timeout', type=int, default=1800)
    a.add_argument('--dry-run', action='store_true', help='list the eligible domains, run nothing')
    a.add_argument('--domains', nargs='*', default=[], help='fix these domains only, eligible or not')
    a.add_argument('--note', default='', help='a cause the checks do not see, added to the failures (with --domains)')
    a.add_argument('--start-from-fix', action='store_true', help='start each session from the previous fix template in loop/work (follow-ups)')
    a.add_argument('--parallel', type=int, default=1, help='fix sessions at once for --domains (paced on /usage)')
    a.add_argument('--since', default='', help="'YYYY-MM-DD HH:MM': only domains whose last run finished after it")
    a.add_argument('--force', action='store_true',
                   help='with --domains: re-run even if _fix already has fix_saved or fix_rejected (B34 default is skip)')
    a = a.parse_args()
    if a.since:
        import datetime as dt
        L.FIX_SINCE = dt.datetime.strptime(a.since, '%Y-%m-%d %H:%M').timestamp()
    st, q = L.load_state(), queue.Queue()
    if a.dry_run:
        claimed = set()
        while True:
            fx = L.fix_next(st, claimed)
            if not fx:
                break
            d, n, k, causes = fx
            claimed.add(d)
            print(f'{d}: {k} of {n} pages; ' + '; '.join(f'{c} {len(us)}' for c, us in sorted(causes.items(), key=lambda x: -len(x[1]))[:3]))
        print(f'{len(claimed)} domains eligible')
        return
    threading.Thread(target=L.run_worker, args=(q, st), daemon=True).start()
    L.log(f'fix round start model={a.model} limit={a.limit}')
    todo = queue.Queue()
    skipped = 0
    for d in a.domains:
        if not a.force and already_done(st, d):
            status = (st.get('_fix', {}).get(d) or {}).get('status')
            L.log(f'{d}: skip (already {status} in state.json; pass --force to re-run)')
            skipped += 1
            continue
        todo.put(d)
    if a.domains:
        L.log(f'named list: {todo.qsize()} to run, {skipped} skipped as already done')

    def named(slot):   # named domains: one session each, with the note as an extra cause
        while True:
            try:
                d = todo.get_nowait()
            except queue.Empty:
                return
            try:
                n, k, causes = L.fix_failures(d)
                if a.note:
                    causes = {f'note: {a.note}': [], **causes}
                L.fix_session(slot, st, q, a, d, n, (k, causes))
            except L.WeekCapReached:   # H-27: end, never wait for the weekly reset
                return
            except Exception as e:
                L.log(f'{d}: fix round error: {type(e).__name__}: {e}')

    workers = [threading.Thread(target=named, args=(i,)) for i in range(max(1, a.parallel) if a.domains else 0)]
    for w in workers:
        w.start()
        time.sleep(5)   # each start reads /usage after the previous one counted its session
    for w in workers:
        w.join()
    if a.domains:
        q.join()
        L.log(f'fix round end: named list complete ({skipped} skipped)')
        return
    done = 0
    while not a.limit or done < a.limit:
        with L.STATE_LOCK:
            fx = L.fix_next(st, set())
        if not fx:
            break
        d, n, k, causes = fx
        try:
            L.fix_session(0, st, q, a, d, n, (k, causes))
        except L.WeekCapReached:   # H-27: end, never wait for the weekly reset
            break
        except Exception as e:   # one domain's error never stops the round
            L.log(f'{d}: fix round error: {type(e).__name__}: {e}')
            with L.STATE_LOCK:
                st.setdefault('_fix', {})[d] = {'status': 'fix_failed', 'reason': f'{type(e).__name__}: {e}'[:300]}
                L.save_state(st)
        done += 1
    q.join()
    L.log(f'fix round end: {done} sessions')


if __name__ == '__main__':
    main()
