"""Freeze a pilot manifest: per domain 20 learning + 100 test pages, seeded random. Read-only on sources.

Each page carries its phase4.db page row (path to saved HTML, any JSON-LD values) and the stored join.db
values (ingredient lines, name, author, servings, image, times) as independent evidence.

    python3 phase4/cc-templates/make_manifest.py OUT_DIR DOMAIN [DOMAIN ...] [--seed 20261013]
"""
import argparse
import gzip
import hashlib
import json
import random
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JOIN = ROOT / 'state/legacy-join.db'
STORED = ('recipe_name', 'author_name', 'servings', 'image_url', 'prep_time', 'cook_time', 'total_time',
          'recipe_category', 'recipe_cuisine', 'source_store')


def ro(path):
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    return c


def stored_rows(j):
    for col in ('rgd_ingredients', 'srp_ingredients_orig'):
        v = j[col]
        if not v:
            continue
        try:
            data = json.loads(v)
        except ValueError:
            return [x for x in v.splitlines() if x.strip()]
        return [(x.get('raw') if isinstance(x, dict) else x) for x in data if (x.get('raw') if isinstance(x, dict) else x)]
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('domains', nargs='+')
    ap.add_argument('--seed', type=int, default=20261013)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'manifest.json').exists():
        raise FileExistsError('manifest is frozen')
    pages, summary = [], []
    with ro(ROOT / 'state/phase4.db') as c, ro(JOIN) as j:
        for di, dom in enumerate(a.domains):
            rows = {}
            for r in c.execute('SELECT * FROM page WHERE domain IN (?,?) AND missing=0', (dom, 'www.' + dom)):
                rows.setdefault(r['url'], dict(r))
            cand = sorted(rows.values(), key=lambda r: r['url'])
            random.Random(a.seed + di).shuffle(cand)
            chosen, seen, reasons = [], set(), {}
            for r in cand:
                if len(chosen) == 120:
                    break
                jr = j.execute('SELECT * FROM recipe WHERE url=?', (r['url'],)).fetchone()
                if not jr or jr['language'] != 'en':
                    reasons['not_english'] = reasons.get('not_english', 0) + 1
                    continue
                path = (ROOT / 'mirror' / r['object_path']).resolve()
                try:
                    data = gzip.open(path).read()
                except (OSError, EOFError):
                    reasons['unreadable'] = reasons.get('unreadable', 0) + 1
                    continue
                sha = hashlib.sha256(data).hexdigest()
                if sha in seen:
                    reasons['duplicate_html'] = reasons.get('duplicate_html', 0) + 1
                    continue
                seen.add(sha)
                r.update(path=str(path), html_sha256=sha, html_bytes=len(data),
                         stored={k: jr[k] for k in STORED}, stored_rows=stored_rows(jr),
                         split='discovery' if len(chosen) < 20 else 'evaluation')
                r['ingredient_evidence'] = [{'stored_n': len(r['stored_rows'])}]
                chosen.append(r)
            pages += chosen
            summary.append({'domain': dom, 'page_rows': len(rows), 'chosen': len(chosen), 'skipped': reasons})
    json.dump({'seed': a.seed, 'domains': a.domains, 'summary': summary, 'pages': pages}, open(out / 'manifest.json', 'w'), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
