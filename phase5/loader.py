"""B21 loader: build `state/phase5.db` `recipes` and `recipe_processing` rows for the given domains (C.3, C.7 step 1).

Load set, in this order (C.7, C.8 "status first"):
1. `pushable` = 1 in `reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv` (cc-templates chat:
   Cat1 + Cat2+ per page). Field values are read from that row's `run_id`.
2. `verify.db` status: a Supabase URL loads only when `url_status` = 'fetched' and it has no redirect, or a redirect
   that changes only the scheme, `www.` or a trailing slash (P5-R37, P5-R40, P5-Def-19). A URL not in `verify.db`
   is a crawl row and is taken as live (P5-R39, P5-R54).
3. One URL per recipe: B25 `reports/phase5/url-variants-18OCT2026.csv` (P5-R36–R43).
Every page that does not become a row is written to `load_skip` with its reason.

Values (C.3): cc-templates; times are the time the page shows, a range takes JSON-LD (P5-R46, P5-R53), "or" / "if"
times stay null with the text kept (P5-O19 default, PO go 20-OCT); category and meal type are master-list terms with
every source term kept (P5-R48, P5-R49); ingredients by B7 `extract` (C.4).

Read-only on every store except `state/phase5.db`, whose `recipes`, `recipe_processing` and `load_skip` tables it
replaces for the domains given. A URL already in `pushed` keeps its `recipes.id` (B64). No domain given: exit.
`load_urls` (B71) reads named URLs instead and leaves the rest of their domains as they are.

    venv/bin/python -m phase5.loader DOMAIN [DOMAIN ...]
"""
from __future__ import annotations  # keep `tuple | None` importable on system Python 3.9

import csv
import datetime
import html
import json
import re
import sqlite3
import sys
import uuid
from collections import Counter, defaultdict

from phase5.lines import load_phrases
from phase5.cat3_agreement import CC, P4, VERIFY, _ro, items
from phase5.category_master import COURSE, MEAL, match
from phase5 import line_rules
from phase5.ingredient_lines import extract
from common.reject_domains import not_recipe_url_keys, rejected_domains, url_key
from phase5.common import ROOT
from phase5.recipe_language import label_for

PUSHABLE = ROOT / "reports/phase4/cc-templates/category-report-19oct/pushable-pages.csv"
VARIANTS = ROOT / "reports/phase5/url-variants-18OCT2026.csv"
JOIN = ROOT / 'state/legacy-join.db'
OUT = ROOT / "state/phase5.db"

SAMPLE = ["nytimes.com", "pinchofyum.com", "foodnetwork.com", "landolakes.com", "closetcooking.com",
          "onceuponachef.com", "bbcgoodfood.com", "skinnytaste.com", "recipegirl.com", "naturallyella.com",
          "jamieoliver.com", "cookieandkate.com", "recipecialist.com", "dishesrecipe.com", "performancefoodservice.com"]

# columns of phase5/sql/03-create-new-tables.sql, in order
RECIPES = ["id", "url", "domain", "recipe_name", "ingredients", "image_url", "image_alt", "image_credit", "author_name",
           "recipe_source", "recipe_book", "source_name", "servings_text", "servings_min", "servings_max", "prep_time",
           "cook_time", "additional_time", "total_time", "total_time_calculated", "recipe_category", "recipe_cuisine",
           "meal_type", "date_published", "is_raw", "language", "avoid_cepages", "avoid_qrefs", "global_avoid",
           "url_status", "url_http_code", "url_validated_at", "redirect_to_url", "validation_status", "validated_at",
           "date_added", "updated_at"]
# Plan v7 5.8.2 row 1 (step 9a): the three columns of the 8c write (phase5/cleanup_write.py ensure_columns). The loader
# names its columns, so it works on the 37-column table and on the 40-column table after 8c.
NEW_COLS = [("accepted_share", "REAL"), ("has_rejected", "INTEGER"), ("valued_at", "TEXT")]
ALL_RECIPES = RECIPES + [c for c, _ in NEW_COLS]
# Plan v7 5.8.3 (R97): the decisions folder whose released foods a new load is valued against (the same as the 8a/8c --dir)
VALUES_DIR = "ingredient-cleanup/plain-check-10NOV2026/top3000"
PROCESSING = ["recipe_id", "cat_level", "content_sha256", "validation_notes", "processed_at", "template_run",
              "template_fields", "template_checks", "page", "url_check", "url_origin"]
JSON_COLS = {"ingredients", "author_name", "recipe_source", "recipe_category", "recipe_cuisine", "meal_type",
             "avoid_cepages", "avoid_qrefs", "template_run", "template_fields", "template_checks", "page",
             "url_check", "url_origin"}
TIMES = ("prep_time", "cook_time", "additional_time", "total_time")
LD_TIME = {"prep_time": "ld_prep", "cook_time": "ld_cook", "total_time": "ld_total"}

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


from phase5.line_heading import is_heading  # noqa: E402,F401  moved to phase5/line_heading.py (25 Nov); kept importable here


_NAMING: tuple | None = None


_VALUES = None


def values_context():
    """phase5.cleanup_transform.Context, loaded once per process (plan v7 5.8.3: about 20 s)."""
    global _VALUES
    if _VALUES is None:
        from phase5.cleanup_transform import Context
        _VALUES = Context(VALUES_DIR)
    return _VALUES


def naming() -> tuple:
    """The food list, the PO rulings and the line cache, loaded once per run (plan v5 6.5)."""
    global _NAMING
    if _NAMING is None:
        from phase5.food_po_rulings import load_rulings
        from phase5.food_search import load_vocab
        _NAMING = (load_vocab()[0], load_rulings(), {})
    return _NAMING


def line_food_keys(line, domain, vocab, rulings, cache):
    from phase5.food_po_rulings import line_food_keys as name_line   # here: phase5/food_po_rulings.py imports is_heading from this module
    return name_line(line, domain, vocab, rulings, cache)


def variants():
    """url -> (outcome, keep_url) from B25."""
    out = {}
    for r in csv.DictReader(open(VARIANTS, newline="")):
        for a in ("address_1", "address_2", "address_3"):
            if r[a]:
                out[r[a]] = (r["outcome"], r["keep_url"])
    return out


def tables(db):
    db.execute(f"CREATE TABLE IF NOT EXISTS recipes ({', '.join([c + ' TEXT' for c in RECIPES] + [f'{c} {k}' for c, k in NEW_COLS])})")
    have = {r[1] for r in db.execute("PRAGMA table_info(recipes)")}
    for c, k in NEW_COLS:                              # 5.8.2 row 1: a 37-column table gains the 8c columns
        if c not in have:
            db.execute(f"ALTER TABLE recipes ADD COLUMN {c} {k}")
    db.execute(f"CREATE TABLE IF NOT EXISTS recipe_processing ({', '.join(c + ' TEXT' for c in PROCESSING)})")
    db.execute("CREATE TABLE IF NOT EXISTS load_skip (domain TEXT, url TEXT, reason TEXT, detail TEXT)")
    for sql in ("CREATE INDEX IF NOT EXISTS recipes_id ON recipes (id)",       # B43 picks and B24 exports by id
                "CREATE INDEX IF NOT EXISTS recipes_domain ON recipes (domain)",
                "CREATE INDEX IF NOT EXISTS recipe_processing_id ON recipe_processing (recipe_id)"):
        db.execute(sql)


def enc(c, v):
    return json.dumps(v, ensure_ascii=False) if c in JSON_COLS and v is not None else v


INSERT_RECIPE = f"INSERT INTO recipes ({', '.join(ALL_RECIPES)}) VALUES ({','.join('?' * len(ALL_RECIPES))})"
INSERT_PROCESSING = f"INSERT INTO recipe_processing VALUES ({','.join('?' * len(PROCESSING))})"


def write(db, domains, rows, procs, skips):
    tables(db)
    q = ",".join("?" * len(domains))
    db.execute(f"DELETE FROM recipe_processing WHERE recipe_id IN (SELECT id FROM recipes WHERE domain IN ({q}))", domains)
    db.execute(f"DELETE FROM recipes WHERE domain IN ({q})", domains)
    db.execute(f"DELETE FROM load_skip WHERE domain IN ({q})", domains)
    db.executemany(INSERT_RECIPE, [[enc(c, r.get(c)) for c in ALL_RECIPES] for r in rows])
    db.executemany(INSERT_PROCESSING, [[enc(c, p[c]) for c in PROCESSING] for p in procs])
    db.executemany("INSERT INTO load_skip VALUES (?,?,?,?)", skips)
    db.commit()


def kept_ids(db, domains):
    """{url: recipes.id} for the domains' URLs already in `pushed`. A reload keeps that id: Supabase has the row under
    it and this pipe has no Supabase update (P5-Def-32). Read before `write` deletes the domains' rows."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'pushed'").fetchone():
        return {}
    q = ",".join("?" * len(domains))
    return dict(db.execute(f"SELECT r.url, r.id FROM recipes r WHERE r.domain IN ({q}) "
                           "AND r.url IN (SELECT url FROM pushed)", domains))


def context():
    """Read-only stores and per-run state shared by `read_pages` calls in one load."""
    return {"cc": _ro(CC), "p4": _ro(P4), "vf": _ro(VERIFY), "jn": _ro(JOIN), "known": load_phrases(),
            "var": variants(), "now": datetime.datetime.now(datetime.timezone.utc).isoformat(), "cache": {},
            "stats": Counter()}


def read_pages(pages, ctx, ids, seen):
    """Per CSV row: ("skip", load_skip row) or ("row", recipes row, recipe_processing row). `ids` is {kept url: id}
    to keep; `seen` is {kept url: CSV url} for this load, so a second spelling is skipped (P5-R36)."""
    cc, p4, vf, jn, known, var = (ctx[k] for k in ("cc", "p4", "vf", "jn", "known", "var"))
    now, cache, stats = ctx["now"], ctx["cache"], ctx["stats"]
    has_method = "ld_instructions" in {row[1] for row in p4.execute("PRAGMA table_info(page)")}
    rejected, not_recipes = rejected_domains(), not_recipe_url_keys()     # PO 5-NOV: a rejected domain or page is never loaded again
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
            instr = p4.execute(
                "SELECT ld_instructions FROM page WHERE url = ? ORDER BY store = 'rgd' LIMIT 1", (url,)
            ).fetchone()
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
        rec = {c: None for c in ALL_RECIPES}
        rec.update(id=ids.get(keep) or str(uuid.uuid4()), url=keep, domain=dom, recipe_name=cap("recipe_name"), global_avoid=False,
                   url_status="live", validation_status="valid", validated_at=iso_time(rn[4] if rn else None),
                   date_added=now, updated_at=now, language=language, source_name=source_name or dom)
        if v:
            rec.update(url_http_code=code, url_validated_at=checked)
        # ingredients (C.4)
        lines = cap("ingredients") or []
        ing, rules_used, headings, raw_lines = [], Counter(), [], []
        for pos, ln in enumerate(lines):
            printed = ln.get("text") or ""
            if is_heading(printed):              # PO 20-OCT: listed in recipe_processing; plan v7 5.8.2 row 2 (a): the line stays
                headings.append({"position": pos, "text": printed})
            else:
                raw_lines.append(printed)        # 5.9 item 6: language detection reads no heading line
            text, used = line_rules.apply(dom, printed)       # B39 per-domain rules (P5-O26)
            k = (text, ln.get("group"))
            if k not in cache:
                cache[k] = extract(text, ln.get("group"), known)
            e = {**cache[k], "raw": printed}
            via = e.pop("_via", None)
            if via:
                rules_used[via] += 1
            ing.append(e)
            rules_used.update(used)
        rec["ingredients"] = ing
        captured_method = cap("instructions")
        if isinstance(captured_method, list):
            captured_method = " ".join(
                item if isinstance(item, str) else (item.get("text") or "") for item in captured_method if isinstance(item, (str, dict))
            )
        label, _reason = label_for(keep, rec.get("recipe_name"), raw_lines, captured_method or ld.get("ld_instructions") or "")
        if label:                                         # the recipe's own text decides its language
            rec["language"] = label
        named = None
        if rec.get("language") == "en":                   # plan v5 step 6: one naming step, the same as phase5/food_cleanup.py
            vocab, rulings, naming_cache = naming()
            named = [line_food_keys(dict(e), dom, vocab, rulings, naming_cache) for e in ing]
        # plan v7 5.8.2 row 2 (b, c) and 5.8.3 (R97): the 8a/8c transform on extract's lines, with the naming step's
        # food keys as the cleanup lines: 24 keys, `word` as extract printed it, the step 0 values, the recipe share
        from phase5.cleanup_transform import transform, unread as count_unread
        ing, acc, valued, problems, _ = transform(ing, named, values_context())
        rec["ingredients"] = ing
        rec.update(accepted_share=acc / valued if valued else None, has_rejected=0, valued_at=now)
        accepted_heading = lambda e: e.get("pile") == "heading" and e.get("value") == "accepted"
        unread = count_unread(ing)                          # 5.8.2 row 3: food / foods, accepted headings excluded
        no_amount = sum(1 for e in ing if (e.get("food") or e.get("foods")) and e.get("quantity") is None
                        and not accepted_heading(e))       # 5.9 item 6
        notes = None                             # flag for cleaning, not a blocker (P5-R61)
        if unread or no_amount:
            notes = "cleaning: " + "; ".join(x for x in (
                f"{unread} of {len(ing)} ingredient lines unread" if unread else "",
                f"{no_amount} read without an amount" if no_amount else "") if x) + " (P5-R61)"
        if "ingredients" in tf:
            tf["ingredients"]["rows"] = len(lines)
            tf["ingredients"]["unread"] = unread
            tf["ingredients"]["no_amount"] = no_amount
            if problems:                                   # the 8a fit checks, at load (5.8.3)
                tf["ingredients"]["fit_problems"] = sorted({p[0] for p in problems})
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
            tf["is_raw"].update(value=raw_flag.get("is_raw"), basis=raw_flag.get("basis"))
        rec["date_published"] = date_only(ld.get("ld_published")) or date_only(j_date)
        yield ("row", rec, {
            "recipe_id": rec["id"], "cat_level": pg[0], "content_sha256": pg[1], "validation_notes": notes,
            "processed_at": now,
            "template_run": {"pipeline": "cc-templates", "id": run,
                             "code": {"repo": "recipe-global-database",
                                      "paths": ["phase4/cc-templates/domain_run.py", "phase4/cc-templates/apply.py",
                                                "phase4/cc-templates/checks.py"], "code_sha256": rn[2] if rn else None},
                             "template": {"domain": dom, "version": rn[0] if rn else None, "sha256": rn[1] if rn else None},
                             "started_at": iso_time(rn[3]) if rn else None, "finished_at": iso_time(rn[4]) if rn else None,
                             "pages": rn[5] if rn else None, "error": rn[6] if rn else None,
                             "push_rule": {"file": str(PUSHABLE.relative_to(ROOT)), "generated_at": r["generated_at"]}},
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


def main(domains):
    if not domains:                              # never the 15 SAMPLE domains by default (P5-Def-32)
        sys.exit("phase5.loader: give at least one domain")
    out = sqlite3.connect(OUT)
    ids = kept_ids(out, domains) if out.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'recipes'").fetchone() else {}
    ctx = context()
    pages = [r for r in csv.DictReader(open(PUSHABLE, newline="")) if r["domain"] in domains]
    rows, procs, skips = [], [], []
    for kind, *x in read_pages(pages, ctx, ids, {}):
        if kind == "skip":
            skips.append(x[0])
        else:
            rows.append(x[0])
            procs.append(x[1])
    write(out, domains, rows, procs, skips)
    print(json.dumps({"pages": len(pages), "rows": len(rows), "skipped": len(skips),
                      "skip_reasons": Counter(x[2] for x in skips), "times": ctx["stats"],
                      "distinct_lines_parsed": len(ctx["cache"])}, default=dict, indent=1))


def load_urls(urls):
    """B71: read the given `pushable=1` CSV URLs into `state/phase5.db`; every other row of their domains stays
    (`RECIPE-PIPELINE-FLOW-22OCT2026.md` §12.3.2). Per URL: `recipes` where `url` is the kept URL, its
    `recipe_processing` rows and `load_skip` where `url` is the CSV URL are deleted, then the new rows inserted. A
    kept URL already in `pushed` keeps its `recipes.id` (B64). One transaction for the batch, one commit: an
    interrupt loses that batch only. No `load_skip` row for `pushable` ≠ 1; `main` stays the whole-domain rebuild."""
    want = set(urls)
    by_url = {}
    for r in csv.DictReader(open(PUSHABLE, newline="")):
        if r["url"] in want and r["pushable"] == "1":
            by_url.setdefault(r["url"], r)
    out = sqlite3.connect(OUT, timeout=600)
    out.execute("PRAGMA journal_mode=WAL")
    tables(out)
    out.execute("CREATE INDEX IF NOT EXISTS recipes_url ON recipes (url)")
    out.execute("CREATE INDEX IF NOT EXISTS load_skip_url ON load_skip (url)")
    out.commit()
    pushed = out.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'pushed'").fetchone()
    ctx, seen, n = context(), {}, Counter()
    try:
        for i, url in enumerate(urls):
            print(f"phase5.loader.load_urls: {i} of {len(urls)} done; reading {url}", flush=True)
            r = by_url.get(url)
            if r is None:
                n["not pushable=1 in the CSV"] += 1
                continue
            outcome, keep = ctx["var"].get(url, ("import", url))
            ids = {}
            if outcome == "import" and keep not in seen:
                if pushed:
                    ids = dict(out.execute("SELECT url, id FROM recipes WHERE url = ? AND url IN (SELECT url FROM pushed)",
                                           (keep,)))
                out.execute("DELETE FROM recipe_processing WHERE recipe_id IN (SELECT id FROM recipes WHERE url = ?)",
                            (keep,))
                out.execute("DELETE FROM recipes WHERE url = ?", (keep,))
            out.execute("DELETE FROM load_skip WHERE url = ?", (url,))
            for kind, *x in read_pages([r], ctx, ids, seen):
                if kind == "skip":
                    out.execute("INSERT INTO load_skip VALUES (?,?,?,?)", x[0])
                    n[x[0][2]] += 1
                else:
                    out.execute(INSERT_RECIPE, [enc(c, x[0].get(c)) for c in ALL_RECIPES])
                    out.execute(INSERT_PROCESSING, [enc(c, x[1][c]) for c in PROCESSING])
                    n["rows"] += 1
        out.commit()
    except BaseException:
        out.rollback()
        raise
    finally:
        out.close()
    res = {"urls": len(urls), **n}
    print(json.dumps(res), flush=True)
    return res


if __name__ == "__main__":
    main(sys.argv[1:])
