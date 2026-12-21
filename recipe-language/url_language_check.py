"""URL language against stored and read language, per recipe and per domain (PO 22 Nov: "consider /en/recipe as
english. /recettes/ in URL = french this should already be in the pipeline ... where is this not happening?").
Python, read-only.

URL language = phase3.recipe_lang.path_folder_lang (a whole folder `/en/`, `/fr-ca/`, first 4 segments), else a
whole path token in phase3.recipe_lang.OTHER_PATH_MARKERS (`recettes` -> fr, `rezepte` -> de ...). Host TLD is not
used here. Read language = recipe-language/out-22NOV2026 (non-en / mixed / undecided files; every other recipe en).
Writes OUT_DIR/url-language-recipes.csv (one row per recipe whose URL names a language that the stored or the read
language contradicts) and OUT_DIR/url-language-domains.csv (counts per domain).
Usage: venv/bin/python -I recipe-language/url_language_check.py READ_DIR OUT_DIR"""
import collections
import csv
import os
import sqlite3
import sys
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from phase3.recipe_lang import OTHER_PATH_MARKERS, path_folder_lang  # noqa: E402

read_dir, out = sys.argv[1], sys.argv[2]
read = {}
for f, v in (("recipes-non-en.csv", None), ("recipes-mixed.csv", "mixed"), ("recipes-undecided.csv", "undecided")):
    for r in csv.DictReader(open(os.path.join(read_dir, f), encoding="utf-8")):
        read[r["url"]] = v or r["assessed language"]


def url_language(url):
    folder = path_folder_lang(url)
    if folder:
        return folder, "folder"
    for seg in urlsplit(url).path.lower().split("/"):
        for tok in seg.replace("_", "-").split("-"):
            if tok in OTHER_PATH_MARKERS:
                return OTHER_PATH_MARKERS[tok], "path word " + tok
    return None, ""


con = sqlite3.connect(f"file:{os.path.join(ROOT, 'state', 'phase5.db')}?mode=ro", uri=True)
dom = collections.defaultdict(collections.Counter)
rows = []
for url, domain, stored in con.execute("select url, domain, coalesce(language, '') from recipes"):
    ul, how = url_language(url)
    if not ul:
        continue
    rd = read.get(url, "en")
    c = dom[(domain, ul)]
    c["recipes"] += 1
    c["stored agrees"] += stored == ul
    c["read agrees"] += rd == ul
    if stored != ul or rd != ul:
        rows.append([url, domain, ul, how, stored, rd, "yes" if stored == ul else "no", "yes" if rd == ul else "no"])
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "url-language-recipes.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["url", "domain", "URL language", "URL evidence", "stored language", "read language (22 Nov)",
                "stored = URL", "read = URL"])
    w.writerows(sorted(rows, key=lambda r: (r[1], r[0])))
with open(os.path.join(out, "url-language-domains.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["domain", "URL language", "recipes", "stored = URL", "read = URL"])
    for (d, ul), c in sorted(dom.items(), key=lambda kv: -(kv[1]["recipes"] - kv[1]["stored agrees"])):
        w.writerow([d, ul, c["recipes"], c["stored agrees"], c["read agrees"]])
tot = collections.Counter()
for (d, ul), c in dom.items():
    k = "en" if ul == "en" else "non-en"
    tot[k + " recipes"] += c["recipes"]
    tot[k + " stored = URL"] += c["stored agrees"]
    tot[k + " read = URL"] += c["read agrees"]
print(dict(tot), "rows", len(rows))
