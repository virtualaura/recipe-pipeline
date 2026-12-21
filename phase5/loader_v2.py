"""Loader v2: build recipe rows from templated pages with the v2 line files only (PO 25 Nov: "have a loader_v2 that
points to these v2 files so we arent mixing old flow and new flow").

Separate from phase5/loader.py, which it does not import and does not change. Per page it does what the old loader does
for the recipe (load set, URL rules, times, servings, category, meal, language, provenance) and, per ingredient line,
writes only the keys the line JSON gives the loader (`ingredient-cleanup/CC-INGREDIENT-JSON-STRUCTURE-13NOV2026.md`
§2): `raw`, `quantity`, `unit`, `unit_standard`, `alt_*`, `alt2_*`, `amounts`, `group`, `optional`. The food, master,
states and `raw_clean` come later from the capture (`ingredient-cleanup/capture-v3/CC__capture_v3_3.py --db`) and the
Stage 7 writer (`phase5/ingredient_json_write.py --db`). Not in this loader: the old naming step (`line_food_keys`),
the plan v7 pile step (`cleanup_transform`, `VALUES_DIR`), the old `food` / `word` / `prep` / `phrase` keys.

Line reading: `phase5/line_rules_v2.py` then `phase5/ingredient_lines_v2.py` `extract`, the same calls the Stage 7
writer makes (`AmountReader`), so a line gets the same amount keys here and in Stage 7. `extract` still guesses a food
internally and needs the old phrase list (`phase5.lines.load_phrases`); its output food is dropped (#569 point 1).

Load set and rules as phase5/loader.py (C.7, C.8): `pushable` = 1 in the pushable-pages CSV; `verify.db` status and
redirects (P5-R37, R40, Def-19); one URL per recipe (B25, P5-R36); rejected domains and pages skipped (PO 5 Nov); the
language: `label_for` on the recipe's own text (the 63-site list is not used since 26 Nov). A URL already in state/phase5.db
keeps its `recipes.id` (read-only lookup).

Writes only OUT/recipes.db (tables `recipes`, `recipe_processing`, `load_skip`; the 37 columns of
phase5/sql/03-create-new-tables.sql), OUT/summary.csv and OUT/inputs.csv. Refuses an OUT inside state/. Read-only on
every store.

    venv/bin/python -m phase5.loader_v2 --out DIR --domains D [D ...]
    venv/bin/python -m phase5.loader_v2 --out DIR --urls FILE          # one URL per line
    venv/bin/python -m phase5.loader_v2 --out DIR --sample N [--seed S] # N random pushable URLs already in phase5.db
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import html
import json
import random
import re
import sqlite3
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

from common.reject_domains import not_recipe_url_keys, rejected_domains, url_key
from phase5 import line_rules_v2
from phase5.cat3_agreement import CC, P4, VERIFY, _ro, items
from phase5.category_master import COURSE, MEAL, match
from phase5.common import ROOT
from phase5.ingredient_lines_v2 import extract
from phase5.line_heading import is_heading
from phase5.recipe_language import label_for

PUSHABLE = ROOT / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv"
VARIANTS = ROOT / "reports/phase5/url-variants-18OCT2026.csv"
JOIN = ROOT / 'state/legacy-join.db'
PHASE5 = ROOT / "state/phase5.db"                 # read-only: kept ids, --sample

RECIPES = ["id", "url", "domain", "recipe_name", "ingredients", "image_url", "image_alt", "image_credit", "author_name",
           "recipe_source", "recipe_book", "source_name", "servings_text", "servings_min", "servings_max", "prep_time",
           "cook_time", "additional_time", "total_time", "total_time_calculated", "recipe_category", "recipe_cuisine",
           "meal_type", "date_published", "is_raw", "language", "avoid_cepages", "avoid_qrefs", "global_avoid",
           "url_status", "url_http_code", "url_validated_at", "redirect_to_url", "validation_status", "validated_at",
           "date_added", "updated_at"]
PROCESSING = ["recipe_id", "cat_level", "content_sha256", "validation_notes", "processed_at", "template_run",
              "template_fields", "template_checks", "page", "url_check", "url_origin"]
JSON_COLS = {"ingredients", "author_name", "recipe_source", "recipe_category", "recipe_cuisine", "meal_type",
             "avoid_cepages", "avoid_qrefs", "template_run", "template_fields", "template_checks", "page",
             "url_check", "url_origin"}
# The loader's line keys, in the order of the line JSON (CC-INGREDIENT-JSON-STRUCTURE-13NOV2026.md §2).
LINE_KEYS = ("raw", "quantity", "unit", "unit_standard", "amounts", "alt_quantity", "alt_unit", "alt_unit_standard",
             "alt2_quantity", "alt2_unit", "alt2_unit_standard", "group", "optional")
TIMES = ("prep_time", "cook_time", "additional_time", "total_time")
LD_TIME = {"prep_time": "ld_prep", "cook_time": "ld_cook", "total_time": "ld_total"}

# ---- times, servings, values: copied unchanged from phase5/loader.py (P5-R46, P5-R53, P5-O19, P5-Def-16) ----
WORD_NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "half an": 0.5,
            "half a": 0.5}
FRACTION = {"½": .5, "⅓": 1 / 3, "⅔": 2 / 3, "¼": .25, "¾": .75, "⅛": .125}
ISO = re.compile(r"p(?:\d+y)?(?:\d+m)?(?:(\d+)d)?(?:t(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m)?(?:[\d.]+s)?)?")
NUM = r"(?:\d+\s+\d+\s*/\s*\d+|\d+(?:\.\d+)?(?:\s*[½⅓⅔¼¾⅛])?|[½⅓⅔¼¾⅛]|\d+\s*/\s*\d+|half an|half a|an|a|one|two|three|four|five|six)"
UNIT = r"(days?|d|hours?|hrs?|hr|h|minutes?|mins?|min|m|seconds?|secs?|s)\b\.?"
PART = re.compile(rf"({NUM})\s*-?\s*{UNIT}", re.I)
RANGE = re.compile(rf"{NUM}\s*(?:{UNIT})?\s*(?:-|–|—|to)\s*{NUM}\s*{UNIT}", re.I)
CHOICE = re.compile(r"\b(?:or|if)\b", re.I)
PLUS = re.compile(r"\(?\s*(?:\bplus\b|\+)", re.I)


def number(s):
    s = s.strip().lower()
    if s in WORD_NUM:
        return WORD_NUM[s]
    m = re.fullmatch(r"(?:(\d+)\s+)?(\d+)\s*/\s*(\d+)", s)
    if m:                                         # "1 1/2", "3/4"
        return int(m.group(1) or 0) + int(m.group(2)) / int(m.group(3))
    total = 0.0
    for ch in list(FRACTION):
        if ch in s:
            total += FRACTION[ch]
            s = s.replace(ch, "")
    return total + (float(s) if s.strip() else 0)


def to_minutes(text):
    """Printed or ISO 8601 time -> (minutes or None, kind). kind: single, iso, plus, range, choice, unread."""
    if text is None:
        return None, None
    s = html.unescape(str(text)).strip().lower()
    if not s:
        return None, None
    m = ISO.fullmatch(s)
    if m and any(m.groups()):
        d, h, mi = (float(x or 0) for x in m.groups())
        v = round(d * 1440 + h * 60 + mi)
        return (v or None), "iso"
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)                      # "1,440 mins"
    s = re.sub(r"^(?:about|approximately|approx\.?|around)\s+", "", s)   # "About 30 minutes" (nytimes.com)
    if s.isdigit():
        return int(s), "single"
    if CHOICE.search(s):
        return None, "choice"
    kind = "single"
    pm = PLUS.search(s)
    if pm:
        s, kind = s[:pm.start()], "plus"
    if RANGE.search(s):
        return None, "range"
    parts = PART.findall(s)
    rest = PART.sub("", s).strip(" ,.;:()-")
    if not parts or (rest and not re.fullmatch(rf"(and|&|,|\s|{UNIT})*", rest, re.I)):   # "15 minutes mins"
        return None, "unread"
    unit_seen, total = set(), 0.0
    for n, u in parts:
        u = u[0]
        if u in unit_seen:                       # "15 minutes mins" (P5-Def-16): unit written twice
            continue
        unit_seen.add(u)
        total += number(n) * {"d": 1440, "h": 60, "m": 1, "s": 1 / 60}[u]
    v = round(total)
    return (v or None), kind


def servings(text):
    if not text:
        return None, None
    nums = [int(x) for x in re.findall(r"\d+", str(text))[:2]]
    if not nums or nums[0] <= 0:
        return None, None
    if len(nums) == 2 and re.search(r"\d+\s*(?:-|–|to)\s*\d+", str(text)) and nums[1] >= nums[0]:
        return nums[0], nums[1]
    return nums[0], nums[0]


def key(u):
    """URL without scheme, leading www. and trailing slash (P5-R36, P5-Def-19); letter case kept."""
    u = re.sub(r"^https?://", "", u or "")
    u = re.sub(r"^www\.", "", u)
    return u.rstrip("/")


def value(v):
    if v is None:
        return None
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return v


def text_list(v):
    """List or single string -> list of cleaned strings, or None."""
    if v is None:
        return None
    v = v if isinstance(v, list) else [v]
    out = [html.unescape(str(x)).strip() for x in v if x is not None and str(x).strip()]
    return out or None


def date_only(v):
    if not v:
        return None
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(v))
    if not m:
        return None
    try:
        return datetime.date(*map(int, m.groups())).isoformat()
    except ValueError:
        return None


def iso_time(epoch):
    return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).isoformat() if epoch else None


def variants():
    """url -> (outcome, keep_url) from B25."""
    out = {}
    for r in csv.DictReader(open(VARIANTS, newline="")):
        for a in ("address_1", "address_2", "address_3"):
            if r[a]:
                out[r[a]] = (r["outcome"], r["keep_url"])
    return out


# ---- ingredient lines: the v2 line files only ----

def read_line(domain, printed, group, known, cache):
    """One template row -> the loader's line keys, with the v2 files (the Stage 7 `AmountReader` calls)."""
    text, used = line_rules_v2.apply(domain or "", printed or "")
    k = (text, group)
    if k not in cache:
        e = extract(text, group, known)
        cache[k] = {c: e.get(c) for c in LINE_KEYS if c != "raw"}
    return {"raw": printed, **cache[k]}, used


def context():
    from phase5.lines import load_phrases       # needed by ingredient_lines_v2.extract (#569 point 1)
    return {"cc": _ro(CC), "p4": _ro(P4), "vf": _ro(VERIFY), "jn": _ro(JOIN), "known": load_phrases(),
            "var": variants(), "now": datetime.datetime.now(datetime.timezone.utc).isoformat(), "cache": {},
            "stats": Counter()}


def read_pages(pages, ctx, ids, seen):
    """Per CSV row: ("skip", load_skip row) or ("row", recipes row, recipe_processing row). The page rules are those of
    phase5/loader.py read_pages; the ingredient lines are built by `read_line`."""
    cc, p4, vf, jn, known, var = (ctx[k] for k in ("cc", "p4", "vf", "jn", "known", "var"))
    now, cache, stats = ctx["now"], ctx["cache"], ctx["stats"]
    has_method = "ld_instructions" in {row[1] for row in p4.execute("PRAGMA table_info(page)")}
    rejected, not_recipes = rejected_domains(), not_recipe_url_keys()     # PO 5-NOV
    for r in pages:
        dom, url, run = r["domain"], r["url"], int(r["run_id"])
        if dom in rejected or url_key(url) in not_recipes:
            yield ("skip", (dom, url, "not a recipe", "rejected list"))
            continue
        if r["pushable"] != "1":
            yield ("skip", (dom, url, "not pushable", r["fail_reason"]))
            continue
        v = vf.execute("SELECT url_status, url_http_code, url_validated_at, redirect_to_url FROM recipe WHERE url = ?",
                       (url,)).fetchone()
        if v:
            status, code, checked, redirect = v
            if status != "fetched":
                yield ("skip", (dom, url, "verify.db status", status))
                continue
            if redirect and key(redirect) != key(url):
                yield ("skip", (dom, url, "redirects to a new address (P5-R40)", redirect))
                continue
        outcome, keep = var.get(url, ("import", url))
        if outcome != "import":
            yield ("skip", (dom, url, "B25 not imported (P5-R40, P5-R42)", outcome))
            continue
        if keep in seen:
            yield ("skip", (dom, url, "merged spelling (P5-R36)", keep))
            continue
        seen[keep] = url
        f = {name: (cat, st, value(vj), cr, alt) for name, cat, st, vj, cr, alt in cc.execute(
            "SELECT field, category, state, value_json, check_result, template_alternative FROM field "
            "WHERE run_id = ? AND url = ?", (run, url))}
        pg = cc.execute("SELECT level, html_sha256, checks_json FROM page WHERE run_id = ? AND url = ?",
                        (run, url)).fetchone()
        if not pg:
            yield ("skip", (dom, url, "page row missing in cc-templates.db run", str(run)))
            continue
        rn = cc.execute("SELECT template_version, template_sha256, code_sha256, started_at, finished_at, pages, errors "
                        "FROM run WHERE run_id = ?", (run,)).fetchone()
        ld = p4.execute("SELECT markup, jsonld_recipes, microdata, plugin, ld_lines, ld_lines_on_page, bytes, canonical, "
                        "ld_published, ld_category, ld_prep, ld_cook, ld_total, object_path FROM page WHERE url = ? "
                        "ORDER BY store = 'rgd' LIMIT 1", (url,)).fetchone()
        ld = dict(zip(["markup", "jsonld_recipes", "microdata", "plugin", "ld_lines", "ld_lines_on_page", "bytes",
                       "canonical", "ld_published", "ld_category", "ld_prep", "ld_cook", "ld_total", "object_path"],
                      ld)) if ld else {}
        if has_method:
            instr = p4.execute("SELECT ld_instructions FROM page WHERE url = ? ORDER BY store = 'rgd' LIMIT 1",
                               (url,)).fetchone()
            ld["ld_instructions"] = instr[0] if instr else None
        j = jn.execute("SELECT source_store, source_name, date_published, language FROM recipe WHERE url = ?",
                       (url,)).fetchone()
        source_store, source_name, j_date, language = j if j else (None, None, None, None)
        language = language or "en"  # PO 26 Nov: the 63-site list is not used (not a valid list); the text decides below

        def cap(name):
            x = f.get(name)
            return x[2] if x and x[1] == "captured" else None

        tf = {}
        for name, (cat, st, val, cr, alt) in f.items():
            e = {"cat": cat, "state": st}
            if alt is not None:
                e["alternative"] = alt
            if cr is not None:
                e["check"] = cr
            tf[name] = e
        rec = {c: None for c in RECIPES}
        rec.update(id=ids.get(keep) or str(uuid.uuid4()), url=keep, domain=dom, recipe_name=cap("recipe_name"),
                   global_avoid=False, url_status="live", validation_status="valid",
                   validated_at=iso_time(rn[4] if rn else None), date_added=now, updated_at=now, language=language,
                   source_name=source_name or dom)
        if v:
            rec.update(url_http_code=code, url_validated_at=checked)
        # ingredient lines: the loader keys only (v2 line files)
        lines = cap("ingredients") or []
        ing, rules_used, headings, raw_lines = [], Counter(), [], []
        for pos, ln in enumerate(lines):
            printed = ln.get("text") or ""
            if is_heading(printed):              # PO 20-OCT: listed in recipe_processing; the line stays
                headings.append({"position": pos, "text": printed})
            else:
                raw_lines.append(printed)        # language detection reads no heading line
            line, used = read_line(dom, printed, ln.get("group"), known, cache)
            ing.append(line)
            rules_used.update(used)
        rec["ingredients"] = ing
        captured_method = cap("instructions")
        if isinstance(captured_method, list):
            captured_method = " ".join(
                item if isinstance(item, str) else (item.get("text") or "") for item in captured_method
                if isinstance(item, (str, dict)))
        label, _reason = label_for(keep, rec.get("recipe_name"), raw_lines,
                                   captured_method or ld.get("ld_instructions") or "")
        if label:                                         # the recipe's own text decides its language
            rec["language"] = label
        if "ingredients" in tf:
            tf["ingredients"]["rows"] = len(lines)
            tf["ingredients"]["reader"] = "loader_v2 (line_rules_v2, ingredient_lines_v2)"
            if headings:
                tf["ingredients"]["headings"] = headings
            if rules_used:
                tf["ingredients"]["line_rules"] = dict(rules_used)
        for c in ("image_url", "image_alt", "image_credit"):
            x = cap(c)
            rec[c] = (html.unescape(str(x)).strip() or None) if x is not None else None
        rec["author_name"] = text_list(cap("author_name"))
        rec["recipe_source"] = text_list(cap("recipe_source"))
        book = cap("recipe_book")
        rec["recipe_book"] = (text_list(book) or [None])[0] if book is not None else None
        st = cap("servings")
        rec["servings_text"] = html.unescape(str(st)).strip() if st is not None else None
        rec["servings_min"], rec["servings_max"] = servings(rec["servings_text"])
        sources = {}
        for t in TIMES:
            raw = cap(t)
            if raw is None:
                continue
            mins, kind = to_minutes(raw)
            if kind == "range" and t in LD_TIME:
                mins = to_minutes(ld.get(LD_TIME[t]))[0]
                sources[t] = "jsonld"
            elif kind == "iso":
                sources[t] = "jsonld"            # cc-templates took it from JSON-LD (G-13)
            rec[t] = mins
            tf.setdefault(t, {})["text"] = raw
            tf[t]["read_as"] = kind
            stats[f"time {kind}"] += 1
        for t, s in sources.items():
            tf[t]["source"] = s
        parts = [rec[t] for t in ("prep_time", "cook_time", "additional_time")]
        if rec["prep_time"] and rec["cook_time"] and sources.get("cook_time") != "jsonld":
            rec["total_time_calculated"] = sum(x for x in parts if x)   # left null where it could double count
        terms_cc = (items(cap("recipe_category")) or set()) | (items(cap("meal_type")) or set())
        terms_ld = items(ld.get("ld_category")) or set()
        rec["recipe_category"] = sorted(match(terms_cc | terms_ld, COURSE)) or None
        rec["meal_type"] = sorted(match(terms_cc | terms_ld, MEAL)) or None
        for name, src in (("recipe_category", cap("recipe_category")), ("meal_type", cap("meal_type"))):
            tf.setdefault(name, {})["terms"] = {"cc-templates": text_list(src) or [],
                                                "jsonld": text_list(value(ld.get("ld_category"))) or []}
        rec["recipe_cuisine"] = text_list(cap("recipe_cuisine"))
        raw_flag = cap("is_raw")
        if isinstance(raw_flag, dict):
            rec["is_raw"] = raw_flag.get("is_raw")
            tf.setdefault("is_raw", {}).update(value=raw_flag.get("is_raw"), basis=raw_flag.get("basis"))
        rec["date_published"] = date_only(ld.get("ld_published")) or date_only(j_date)
        yield ("row", rec, {
            "recipe_id": rec["id"], "cat_level": pg[0], "content_sha256": pg[1], "validation_notes": None,
            "processed_at": now,
            "template_run": {"pipeline": "cc-templates", "id": run,
                             "code": {"repo": "recipe-global-database",
                                      "paths": ["phase4/cc-templates/domain_run.py", "phase4/cc-templates/apply.py",
                                                "phase4/cc-templates/checks.py"], "code_sha256": rn[2] if rn else None},
                             "template": {"domain": dom, "version": rn[0] if rn else None, "sha256": rn[1] if rn else None},
                             "started_at": iso_time(rn[3]) if rn else None, "finished_at": iso_time(rn[4]) if rn else None,
                             "pages": rn[5] if rn else None, "error": rn[6] if rn else None,
                             "push_rule": {"file": str(PUSHABLE.relative_to(ROOT)), "generated_at": r["generated_at"]},
                             "loader": "phase5/loader_v2.py"},
            "template_fields": tf,
            "template_checks": value(pg[2]),
            "page": {"object_path": ld.get("object_path"), "html_bytes": ld.get("bytes"), "markup": ld.get("markup"),
                     "jsonld_recipes": ld.get("jsonld_recipes"), "has_microdata": ld.get("microdata"),
                     "recipe_plugin": ld.get("plugin"), "jsonld_ingredient_count": ld.get("ld_lines"),
                     "jsonld_ingredients_found_on_page": ld.get("ld_lines_on_page"), "canonical": ld.get("canonical")},
            "url_check": ({"store": "verify.db", "url_status": status, "http_code": code, "validated_at": checked,
                           "redirect_to_url": redirect} if v else {"store": None, "note": "crawl row, taken as live (P5-R39, P5-R54)"}),
            "url_origin": {"store": source_store, "stored_url": url if url != keep else None},
        })


# ---- output ----

def enc(c, v):
    return json.dumps(v, ensure_ascii=False) if c in JSON_COLS and v is not None else v


def open_out(out_dir: Path):
    out_dir = out_dir.resolve()
    if (ROOT / "state").resolve() in (out_dir, *out_dir.parents):
        sys.exit("phase5.loader_v2: --out must not be inside state/")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "recipes.db"
    if path.exists():
        sys.exit(f"phase5.loader_v2: {path} exists; give a new --out")
    db = sqlite3.connect(path)
    db.execute(f"CREATE TABLE recipes ({', '.join(c + ' TEXT' for c in RECIPES)})")
    db.execute(f"CREATE TABLE recipe_processing ({', '.join(c + ' TEXT' for c in PROCESSING)})")
    db.execute("CREATE TABLE load_skip (domain TEXT, url TEXT, reason TEXT, detail TEXT)")
    return db


def stored_ids(urls):
    """{url: id} from state/phase5.db (read-only), so a recipe keeps its id."""
    if not PHASE5.exists() or not urls:
        return {}
    con = sqlite3.connect(f"file:{PHASE5}?mode=ro", uri=True)
    out, urls = {}, list(urls)
    for i in range(0, len(urls), 500):
        chunk = urls[i:i + 500]
        out.update(con.execute(f"SELECT url, id FROM recipes WHERE url IN ({','.join('?' * len(chunk))})", chunk))
    return out


def pick(a):
    """CSV rows to load: by domain, by URL file, or a random sample of pushable URLs already in state/phase5.db."""
    rows = list(csv.DictReader(open(PUSHABLE, newline="")))
    if a.domains:
        want = set(a.domains)
        return [r for r in rows if r["domain"] in want]
    if a.urls:
        want = {ln.strip() for ln in open(a.urls, encoding="utf-8") if ln.strip()}
        return [r for r in rows if r["url"] in want]
    con = sqlite3.connect(f"file:{PHASE5}?mode=ro", uri=True)
    stored = {u for (u,) in con.execute("SELECT url FROM recipes")}
    pool = [r for r in rows if r["pushable"] == "1" and r["url"] in stored]
    return random.Random(a.seed).sample(pool, min(a.sample, len(pool)))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() if Path(path).exists() else ""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True, type=Path)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--domains", nargs="+")
    g.add_argument("--urls")
    g.add_argument("--sample", type=int)
    ap.add_argument("--seed", type=int, default=25)
    a = ap.parse_args(argv)
    t0 = time.time()
    db = open_out(a.out)
    pages = pick(a)
    print(f"phase5.loader_v2: {len(pages)} pages selected ({time.time() - t0:.0f}s)", flush=True)
    ctx = context()
    ids = stored_ids({r["url"] for r in pages} | {ctx["var"].get(r["url"], ("", r["url"]))[1] for r in pages})
    n = Counter()
    for i, (kind, *x) in enumerate(read_pages(pages, ctx, ids, {}), 1):
        if kind == "skip":
            db.execute("INSERT INTO load_skip VALUES (?,?,?,?)", x[0])
            n["skip: " + x[0][2]] += 1
        else:
            db.execute(f"INSERT INTO recipes VALUES ({','.join('?' * len(RECIPES))})", [enc(c, x[0].get(c)) for c in RECIPES])
            db.execute(f"INSERT INTO recipe_processing VALUES ({','.join('?' * len(PROCESSING))})",
                       [enc(c, x[1][c]) for c in PROCESSING])
            n["rows"] += 1
            n["lines"] += len(x[0]["ingredients"])
        if i % 500 == 0 or i == len(pages):
            print(f"phase5.loader_v2: {i}/{len(pages)} pages, {n['rows']} recipes ({time.time() - t0:.0f}s)", flush=True)
    db.commit()
    db.close()
    with open(a.out / "summary.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["measure", "value"])
        w.writerows([["pages selected", len(pages)], *sorted(n.items()), ["distinct lines read", len(ctx["cache"])],
                     ["seconds", round(time.time() - t0)]])
    with open(a.out / "inputs.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["input", "sha256"])
        for p in (PUSHABLE, VARIANTS, ROOT / "phase5/loader_v2.py", ROOT / "phase5/ingredient_lines_v2.py",
                  ROOT / "phase5/line_rules_v2.py"):
            w.writerow([str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p), sha(p)])
    print(json.dumps({"pages": len(pages), **n}), flush=True)


if __name__ == "__main__":
    main()
