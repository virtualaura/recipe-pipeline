"""List the text after the first comma of every English ingredient line, one row per different text.

Reads state/phase5.db (read only), recipes with language 'en', the printed line (key `raw`). Lines with and, or,
&, + or / are included (the list of 19 November, comma-tails.csv in recipe-global-database, left them out).
The first comma is the first one outside brackets and not between two digits (`1,5kg`, `1,000 g`). A line whose
only commas are inside brackets or numbers is not in the list. Texts are compared without regard to capitals,
double spaces and punctuation at the end.

Writes, most recipe lines first:
  docs/results/comma-tails.csv          one row per different text
  docs/results/comma-tails-starts.csv   the same lines grouped by the first two words of the text
  docs/results/comma-tails-totals.csv   counts

Usage: venv/bin/python tools/comma_tails.py [--db state/phase5.db] [--out docs/results] [--workers 4]
"""
import argparse, collections, csv, json, re, sqlite3, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONN = re.compile(r'\b(?:and|or)\b|[&+]|(?<!\d)/|/(?!\d)', re.I)   # same test as the list of 19 November
STATES = ('approved with a food', 'heading', 'approved, other line without food', 'pending', 'unknown', 'reject')


def tail(line):
    """Text after the first comma outside brackets and numbers; None when there is no such comma or no text."""
    depth = 0
    for i, ch in enumerate(line):
        if ch == '(': depth += 1
        elif ch == ')': depth = max(0, depth - 1)
        elif ch == ',' and not depth and not (line[i-1:i].isdigit() and line[i+1:i+2].isdigit()):
            return ' '.join(line[i+1:].split()).strip(' ,;:.') or None
    return None


def connector(line):
    return bool(CONN.search(re.sub(r'\([^)]*\)?', ' ', line)))


def state(ln):
    """The stored line state; approved is split, because a heading is stored as approved without a food."""
    s = ln.get('line_state') or ''
    if s != 'approved': return s
    if ln.get('food') or ln.get('foods'): return STATES[0]
    return 'heading' if ln.get('no_food_reason') == 'heading' else STATES[2]


def part(db, lo, hi):
    lines, n = collections.Counter(), collections.Counter()
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    for (ing,) in con.execute("select ingredients from recipes where rowid >= ? and rowid < ? and language = 'en'", (lo, hi)):
        n['English recipes'] += 1
        for ln in json.loads(ing or '[]'):
            raw = ' '.join((ln.get('raw') or '').split())
            if not raw: continue
            n['English recipe lines'] += 1
            if ',' not in raw: continue
            n['lines with a comma'] += 1
            if tail(raw): lines[raw, state(ln)] += 1
            else: n['lines with commas only in brackets, in numbers or at the end'] += 1
    con.close()
    return lines, n


def write(path, head, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f); w.writerow(head); w.writerows(rows)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--db', default=str(ROOT / 'state/phase5.db')); a.add_argument('--out', default=str(ROOT / 'docs/results'))
    a.add_argument('--workers', type=int, default=4)
    a = a.parse_args()
    db, out, t0 = str(Path(a.db).resolve()), Path(a.out), time.time()
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    lo, hi = con.execute('select min(rowid), max(rowid) from recipes').fetchone(); con.close()
    step = max(1, (hi - lo) // 40 + 1)
    parts = [(x, x + step) for x in range(lo, hi + 1, step)]
    lines, n = collections.Counter(), collections.Counter()
    with ProcessPoolExecutor(a.workers) as ex:
        for i, f in enumerate(as_completed([ex.submit(part, db, *p) for p in parts]), 1):
            l, m = f.result(); lines.update(l); n.update(m)
            if i % 5 == 0 or i == len(parts): print(f'{i} / {len(parts)} parts, {time.time() - t0:.0f} s', flush=True)
    tot, conn, printed = collections.defaultdict(collections.Counter), collections.Counter(), collections.defaultdict(collections.Counter)
    for (raw, s), k in lines.items():
        t = tail(raw).lower()
        tot[t][s if s in STATES else 'other'] += k
        printed[t][raw] += k
        if connector(raw): conn[t] += k; n['listed lines with and, or, &, + or /'] += k
        n['listed lines'] += k
    order = sorted(tot, key=lambda t: (-sum(tot[t].values()), t))
    write(out / 'comma-tails.csv',
          ['text after the first comma', 'recipe lines', 'of these with and/or/&/+//', *STATES, 'other state', 'different printed lines', 'printed examples'],
          ([t, sum(tot[t].values()), conn[t], *(tot[t][s] for s in STATES), tot[t]['other'], len(printed[t]),
            ' || '.join(x for x, _ in sorted(printed[t].items(), key=lambda p: (-p[1], p[0]))[:3])] for t in order))
    st, nt = collections.defaultdict(collections.Counter), collections.Counter()
    for t in order:
        s = ' '.join(t.split()[:2]); st[s].update(tot[t]); nt[s] += 1
    write(out / 'comma-tails-starts.csv', ['first two words', 'recipe lines', 'different texts', *STATES, 'other state'],
          ([s, sum(st[s].values()), nt[s], *(st[s][x] for x in STATES), st[s]['other']] for s in sorted(st, key=lambda s: (-sum(st[s].values()), s))))
    n['different texts'] = len(order)
    n['different texts seen on a line with and, or, &, + or /'] = sum(1 for t in order if conn[t])
    for s in (*STATES, 'other'): n[f'listed lines, state {s}'] = sum(c[s] for c in tot.values())
    write(out / 'comma-tails-totals.csv', ['measure', 'value'], n.items())
    for k, v in n.items(): print(f'{k}: {v:,}')


if __name__ == '__main__':
    main()
