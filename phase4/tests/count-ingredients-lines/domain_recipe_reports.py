#!/usr/bin/env python3
"""PO-run domain size and recipe coverage reports. Source databases are read-only.

Population: ALL live English recipes with usable saved HTML, excluding
cookbooks.com and its subdomains. Same criteria as count_ingredients_lines.py
--usable-html --exclude-cookbooks; not restricted to count-good ingredient rows.
Domain = lower-case URL hostname, stripping www. and trailing dot; other
subdomains remain separate. Every selected recipe URL counts once.

PYTHONDONTWRITEBYTECODE=1 ./venv/bin/python phase4/tests/count-ingredients-lines/domain_recipe_reports.py 

Writes two CSVs in reports/phase4, replacing earlier reports of these names.
Deciles: minimum number of largest domains needed to reach 10%,20%,...,100%
of selected recipes. Whole domains are included, so coverage can exceed a target.
"""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

from count_ingredients_lines import eligible_rows, is_cookbooks


BANDS = [
    ('5000+', 5000, None),
    ('1000-4999', 1000, 4999),
    ('500-999', 500, 999),
    ('251-499', 251, 499),
    ('100-250', 100, 250),
    ('50-99', 50, 99),
    ('20-49', 20, 49),
    ('under 20', 1, 19),
]
POPULATION = 'live English; usable saved HTML; cookbooks.com/subdomains excluded; all ingredient-count outcomes'


def domain(url):
    host = (urlsplit(url).hostname or '').lower().rstrip('.')
    if not host:
        raise ValueError(f'Selected URL has no hostname: {url}')
    return host.removeprefix('www.')


def percent(n, total):
    return round(100 * n / total, 6) if total else 0


def bands(counts):
    total, domains = sum(counts.values()), len(counts)
    out = []
    for label, low, high in BANDS:
        values = [n for n in counts.values() if n >= low and (high is None or n <= high)]
        out.append({'recipes_per_domain': label, 'domains': len(values),
                    'recipes': sum(values), 'percent_of_domains': percent(len(values), domains),
                    'percent_of_recipes': percent(sum(values), total)})
    assert sum(r['domains'] for r in out) == domains
    assert sum(r['recipes'] for r in out) == total
    out.append({'recipes_per_domain': 'TOTAL', 'domains': domains, 'recipes': total,
                'percent_of_domains': 100 if domains else 0, 'percent_of_recipes': 100 if total else 0})
    return out


def deciles(counts):
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    total = sum(counts.values())
    cumulative = index = 0
    out = []
    for target in range(10, 101, 10):
        while index < len(ranked) and cumulative * 100 < total * target:
            cumulative += ranked[index][1]
            index += 1
        out.append({'target_percent_of_recipes': target, 'domains_needed': index,
                    'percent_of_domains': percent(index, len(ranked)),
                    'recipes_covered': cumulative, 'actual_percent_of_recipes': percent(cumulative, total),
                    'last_domain_included': ranked[index-1][0] if index else '',
                    'last_domain_recipe_count': ranked[index-1][1] if index else 0})
    return out


def write_report(path, rows, totals, stamp):
    metadata = {'total_domains': totals[0], 'total_recipes': totals[1],
                'population': POPULATION, 'generated_at_utc': stamp}
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=[*rows[0], *metadata])
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, **metadata})


def run(db, phase4_db, repo, output):
    counts = Counter()
    with sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True) as con:
        con.execute('PRAGMA query_only=ON')
        for url, _, _ in eligible_rows(con, phase4_db, repo):
            if not is_cookbooks(url):
                counts[domain(url)] += 1
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat()
    totals = (len(counts), sum(counts.values()))
    reports = [
        (output / 'domain-recipe-bands-12OCT2026.csv', bands(counts)),
        (output / 'domain-recipe-deciles-12OCT2026.csv', deciles(counts)),
    ]
    for path, rows in reports:
        write_report(path, rows, totals, stamp)
    print(f'{totals[0]:,} domains; {totals[1]:,} recipes. {POPULATION}')
    for path, _ in reports:
        print(path)


def main():
    repo = Path(__file__).resolve().parents[3]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--db', type=Path, default=repo.parent / 'supabase-recipe-processing/state/join.db')
    ap.add_argument('--phase4-db', type=Path, default=repo / 'state/phase4.db')
    ap.add_argument('--output', type=Path, default=repo / 'reports/phase4')
    args = ap.parse_args()
    run(args.db, args.phase4_db, repo, args.output)


if __name__ == '__main__':
    main()
