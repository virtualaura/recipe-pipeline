#!/usr/bin/env python3
"""PO-run ingredient count audit. Reads inputs only; writes two CSV reports.

DEFAULT POPULATION: every join.db recipe row with language='en', including dead,
redirected, failed-fetch and missing/unusable-HTML rows. No domain exclusions.
This corresponds to README-MIRROR section 2, not sections 3 or 4.

python3 /Users/laura/GitHub-mini2025/recipe-global-database/phase4/tests/count-ingredients-lines/count_ingredients_lines.py --usable-html --exclude-cookbooks

--usable-html restricts to README-MIRROR section 4 'saved page with visible text':
English, live at its own address, saved page recorded as present in phase4.db,
no challenge/block title, and at least 200 visible characters. The README's
1,880,246 is the 05-Oct-2026 snapshot, not a fixed target for later database states.
The saved-page census is used; HTML files are not rescanned by this script.
--exclude-cookbooks excludes cookbooks.com and its subdomains based on URL host.
Both flags may be combined; excluding that host further narrows the population.

Uses the project's RGD-first, SRP-original fallback for each selected English URL.
Lines are nonblank physical lines in stored JSON string/raw entries or plain text.
Ingredient count is case-insensitive dictionary occurrences with word boundaries,
longest match first, no overlapping matches; repetitions count separately.
This is a count check, not proof of ingredient accuracy.
"""
import argparse
import csv
import json
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata
from urllib.parse import urlsplit


def normalize(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


def dictionary(input_dir):
    files = sorted(p for p in input_dir.rglob("*.csv")
                   if p.name in {"ingredients.csv", "ingredients-master.csv"})
    if {p.name for p in files} != {"ingredients.csv", "ingredients-master.csv"}:
        raise ValueError("Both ingredients.csv and ingredients-master.csv must exist under input")
    terms = set()
    for path in files:
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            column = next((k for k in ("ingredient", "term") if k in (reader.fieldnames or [])), None)
            if not column or "lang" not in reader.fieldnames:
                raise ValueError(f"Unexpected dictionary header: {path}")
            for row in reader:
                if row["lang"].strip().lower() in {"en", "all"}:
                    term = normalize(row[column])
                    if term:
                        terms.add(term)
    if not terms:
        raise ValueError("No English/all-language dictionary terms found")
    # Trie avoids applying thousands of regular expressions per recipe.
    trie = {}
    for term in terms:
        node = trie
        for char in term:
            node = node.setdefault(char, {})
        node[None] = True
    return trie


def ingredient_count(line, trie):
    text = normalize(line)
    count = i = 0
    while i < len(text):
        if i and (text[i-1].isalnum() or text[i-1] == "_"):
            i += 1
            continue
        node, j, end = trie, i, None
        while j < len(text) and text[j] in node:
            node = node[text[j]]
            j += 1
            if None in node and (j == len(text) or not (text[j].isalnum() or text[j] == "_")):
                end = j
        if end is not None:
            count += 1
            i = end
        else:
            i += 1
    return count


def lines(value):
    if not value or not value.strip():
        return [], False
    try:
        data = json.loads(value)
    except ValueError:
        if value.lstrip().startswith(("[", "{")):
            return [], True
        data = value
    entries = data if isinstance(data, list) else [data]
    result, invalid = [], False
    for entry in entries:
        if isinstance(entry, dict):
            entry = entry.get("raw")
        if not isinstance(entry, str):
            invalid = True
            continue
        result.extend(x.strip() for x in entry.splitlines() if x.strip())
    return result, invalid


def eligible_rows(con, phase4_db, repo):
    """Match monitor.join_status.collect blocks 3/4, including both-store fallback."""
    sys.path.insert(0, str(repo))
    from monitor.join_status import saved_pages, srp_state, CHALLENGE
    with sqlite3.connect(phase4_db.resolve().as_uri() + "?mode=ro", uri=True) as p:
        p.execute("PRAGMA query_only=ON")
        pages = saved_pages(p)
    rows = con.execute("""SELECT url, rgd_ingredients, srp_ingredients_orig,
        source_store, srp_url_status, srp_url_http_code, srp_redirect_to_url,
        rgd_validation_status, srp_validation_status, recipe_name
        FROM recipe WHERE language='en'""")
    for url, rgd, srp, src, status, code, redirect, rgdv, srpv, name in rows:
        if src == "rgd":
            live = rgdv == "live"
        else:
            live = srp_state(url, status, code, redirect, srpv, name,
                             pages.get((url, "srp"))) == "live at its own address"
        if not live:
            continue
        key = (url, "rgd" if src == "rgd" else "srp")
        if src == "both" and key not in pages:
            key = (url, "rgd")
        pg = pages.get(key)
        if pg is not None and not pg[0] and not CHALLENGE.search(pg[1]) and pg[2] >= 200:
            yield url, rgd, srp


def is_cookbooks(url):
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return host == "cookbooks.com" or host.endswith(".cookbooks.com")


def audit(db, input_dir, output, usable_html=False, phase4_db=None, repo=None,
          exclude_cookbooks=False):
    trie = dictionary(input_dir)
    # mode=ro prevents database creation and all database writes.
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as con:
        con.execute("PRAGMA query_only=ON")
        if usable_html:
            if phase4_db is None or repo is None:
                raise ValueError("Usable HTML mode requires phase4.db and repository path")
            cursor = eligible_rows(con, phase4_db, repo)
        else:
            cursor = con.execute("SELECT url, rgd_ingredients, srp_ingredients_orig FROM recipe WHERE language='en'")
        print("Population: " + ("live English recipes with usable saved HTML (README section 4)"
                                if usable_html else "ALL English join.db rows (README section 2)"))
        if exclude_cookbooks:
            print("Excluding: cookbooks.com and all its subdomains")
        output.mkdir(parents=True, exist_ok=True)
        paths = [output / f"count-{kind}-12OCT2026.csv" for kind in ("good", "mismatch")]
        # PO-authorized reruns replace these two report files.
        totals = [0, 0]
        with paths[0].open("w", encoding="utf-8", newline="") as good, paths[1].open("w", encoding="utf-8", newline="") as bad:
            writers = [csv.writer(good), csv.writer(bad)]
            for writer in writers:
                writer.writerow(["URL", "count lines", "count ingredients"])
            for url, rgd, srp in cursor:
                if exclude_cookbooks and is_cookbooks(url):
                    continue
                selected, invalid = lines(rgd)
                if not selected and not invalid:
                    selected, invalid = lines(srp)
                n = len(selected)
                ingredients = sum(ingredient_count(line, trie) for line in selected)
                flagged = int(invalid or not 2 <= n <= 30 or n != ingredients)
                writers[flagged].writerow([url, n, ingredients])
                totals[flagged] += 1
        print(f"Total selected: {sum(totals):,}; good: {totals[0]:,}; flagged: {totals[1]:,}")
        for path in paths:
            print(path)


def main():
    repo = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=repo.parent / "supabase-recipe-processing/state/join.db")
    parser.add_argument("--input", type=Path, default=repo / "input")
    parser.add_argument("--output", type=Path, default=repo / "reports/phase4")
    parser.add_argument("--usable-html", action="store_true",
                        help="Only live English recipes with usable saved HTML; README section 4 population")
    parser.add_argument("--phase4-db", type=Path, default=repo / "state/phase4.db",
                        help="Read-only saved-page census for --usable-html")
    parser.add_argument("--exclude-cookbooks", action="store_true",
                        help="Exclude all cookbooks.com URLs, including subdomains")
    args = parser.parse_args()
    audit(args.db, args.input, args.output, args.usable_html, args.phase4_db, repo,
          args.exclude_cookbooks)


if __name__ == "__main__":
    main()
