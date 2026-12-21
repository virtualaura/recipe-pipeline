"""Corpus extraction over the mirror: every usable English working-set page (PO 24-SEP).

pages    script only, 8 processes. Per page, ingredient lines come from the page:
           jsonld     JSON-LD recipeIngredient (when every line is in the page text)
           microdata  itemprop="recipeIngredient" / "ingredients" elements
           heading-lanes  phase3.s4_extract.heading_lanes (page tree), best lane
           text       fallback: the block under an ingredient heading, to the next
                      method/directions heading or prose
         Each line goes through the learned parser (phase4.lines). A line that
         parses is an ingredient. A line that does not parse but starts with an
         amount or unit is queued for qwen (`line_queue`); anything else in the
         block is dropped as prose. Fields: name, author, servings, times, dates,
         category, cuisine, image, canonical (JSON-LD where present), is_raw by
         method verbs then title words, component_type by title ending.
         Output: `state/phase4.db` table `recipe_out`.
lines    qwen worker: distinct queued lines, most frequent first, 12 per call
         (prompt lines.md v4), stored in `line_parse`; each single-food result
         also adds its phrase to `phrase_memory`, so the parser keeps learning.
         Waits while phrase learning (`phase4.lines learn`) is running.
assemble recomputes every page's ingredient parses from the parser, `line_parse`
         and `phrase_memory` (script only, repeatable).

Writes only state/phase4.db. Reads join.db/pages.db via phase4.db, and the mirror.

  python -m phase4.extract_all pages [--limit N]
  python -m phase4.extract_all lines
  python -m phase4.extract_all assemble
"""
from __future__ import annotations

import argparse
import gzip
import html
import json
import re
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from multiprocessing import Pool

from phase3 import s4_extract as s4
from phase4.foodname import base
from phase4.lines import DB, ENGLISH, FRAC, LINE, clean, UNITS, load_phrases, normalise, parse, split, std_unit
from phase4.working_set import ROOT, mirror_dir

BLOCK = re.compile(r"</?(?:p|li|br|div|h[1-6]|tr|td|ul|ol|section|article|dd|dt)\b[^>]*>", re.I)
DROP = re.compile(r"<(script|style|noscript|svg|template)\b.*?</\1\s*>", re.S | re.I)
MICRO = re.compile(r"<(\w+)[^>]*itemprop\s*=\s*[\"'](?:recipeIngredient|ingredients)[\"'][^>]*>(.*?)</\1>",
                   re.S | re.I)
ING_WORD = re.compile(r"\bingredients?\b|what you(?:'|’)?ll need|you will need", re.I)


def is_ing_head(line: str) -> bool:
    """A short heading naming the ingredients: 'Ingredients', 'Ingredients (Serves two):',
    'Garnish Ingredients', 'Recipe Ingredients' (fix 1, 25-SEP)."""
    return bool(ING_WORD.search(line)) and len(line.split()) <= 8 and not line.endswith(".")
END_HEAD = re.compile(r"^(?:directions?|instructions?|method|preparation|steps?|notes?|nutrition|"
                      r"recipe notes)\s*:?$|^(?:how to make|step 1\b|\d+ comments?\b)", re.I)
JUNK_LINE = re.compile(r"^(?:[\d.,]+|\d+x(?:\s*\d+x)*|[▢•*-]|us customary|metric|\d+ servings?|"
                       r"adjust servings|us\s*/\s*metric|metric\s*/?\s*us( customary)?|servings?|"
                       r"print( recipe)?|pin( recipe)?|jump to recipe|save( recipe)?|advertising|"
                       r"advertisement|cook mode|prevent your screen from going dark)$", re.I)
GROUP = re.compile(r"^(?:for the |for )[^0-9]{2,40}:?$", re.I)
AMOUNT = re.compile(rf"^(?:[\d{FRAC}]|(?:{UNITS})\b)", re.I)
# is_raw rule before 25 Nov 2026 (start-of-word match). raw_flag no longer uses it; kept for the comparison
# scripts in is-raw-cleanup-24NOV2026/.
COOK = re.compile(r"\b(bake[sd]?|baking|fr(y|ied|ying)|saut[eé]|simmer|boil|roast|grill|broil|"
                  r"toast|microwave|oven|preheat|cook|heat|steam|poach|sear|braise|pressure|"
                  r"slow cooker|instant pot|stir-fr|caramel|melt|scald|blanch|smok)", re.I)
# is_raw check 1 (PO 24-25 Nov 2026, is-raw-cleanup-24NOV2026/CC-is_raw-cleanup-plan-24NOV2026.md): a cooking verb
# or cooking phrase as a whole word. Not cookie, smoked, or a tool named alone ('oven', 'pressure'); the tools and
# phrases the PO named are listed.
COOK_WORD = re.compile(
    r"(?<![\w-])(?:"
    r"(?:(?!no-)[a-z]+-)?[a-z]*bak(?:e|es|ed|ing)"                     # bake, parbake, sheet-bake; not no-bake
    r"|(?:stir[- ]?|deep[- ]?|pan[- ]?|air[- ]?)?(?:fry|fries|fried|frying)"
    r"|saut[eé]{1,2}(?:s|d|ed|ing)?|simmer(?:s|ed|ing)?|boil(?:s|ed|ing)?|roast(?:s|ed|ing)?"
    r"|grill(?:s|ed|ing)?|broil(?:s|ed|ing)?|toast(?:s|ed|ing)?|pre-?heat(?:s|ed|ing)?|cook(?:s|ed|ing)?"
    r"|(?:re)?heat(?:s|ed|ing)?|steam(?:s|ed|ing)?|poach(?:es|ed|ing)?|sear(?:s|ed|ing)?|brais(?:e|es|ed|ing)"
    r"|carameli[sz](?:e|es|ed|ing)|melt(?:s|ed|ing)?|scald(?:s|ed|ing)?|blanch(?:es|ed|ing)?|smok(?:e|es|ing)"
    r"|pressure[- ]?cook(?:s|ed|ing)?|microwav(?:e|es|ed|ing)"
    r"|double[- ]boilers?|instant[- ]pots?|pressure[- ]cookers?|steamer[- ]trays?|put in (?:an|the) oven"
    r"|slow[- ]cookers?|hard[- ]boiled"
    r")(?![\w-])", re.I)
RAW_TITLE = re.compile(r"\b(ceviche|tartare|carpaccio|crudo|poke|sashimi|gazpacho|slaw|coleslaw|"
                       r"smoothie|juice|overnight oats|chia pudding|salsa|guacamole|pesto|"
                       r"vinaigrette|dressing|raw)\b", re.I)
COMPONENT = [("condiment", r"(a[iï]oli|mayonnaise|mayo|pesto|tapenade|salsa|chutney|relish|"
                           r"chimichurri|tzatziki|hummus|guacamole)"),
             ("dressing", r"(dressing|vinaigrette)"), ("sauce", r"(sauce|gravy)"),
             ("spice_mix", r"(spice mix|spice blend|seasoning|rub|curry powder)"),
             ("dough", r"(dough|pastry|pie crust|crust)"), ("stock", r"(stock|broth)"),
             ("marinade", r"marinade")]

COLS = ["url", "store", "domain", "source", "name", "author", "servings", "prep_time",
        "cook_time", "total_time", "date_published", "category", "cuisine", "image_url",
        "canonical", "ingredients", "lines_found", "lines_parsed", "lines_queued",
        "is_raw", "is_raw_basis", "component_type", "route", "at", "ld_grade"]

# P4-7 (PO 25-SEP): "graded" chooses the reader per page from the JSON-LD grade
# (phase4.ld_mismatch.grade); "legacy" is the rule before P4-7, kept for before/after tests.
READER = "graded"
# P4-8 (PO 25-SEP): pages under 1,500 visible characters are extracted when they carry a
# JSON-LD ingredient list; bot-block pages (Security Checkpoint title) stay out.
PAGE_FILTER = {
    "legacy": "markup != 'missing' AND visible_chars >= 1500",
    "p4-8": "markup != 'missing' AND (visible_chars >= 1500 OR (markup = 'jsonld' AND ld_lines > 0))",
}
FILTER = "p4-8"


def page_where(name: str | None = None) -> str:
    return (f"({PAGE_FILTER[name or FILTER]}) AND COALESCE(title, '') NOT LIKE '%Security Checkpoint%' "
            f"AND {ENGLISH}")
LD_TRUST = ("pass", "format", "near")            # JSON-LD matches the page: stored
LD_ONLY = ("not-in-html", "empty-page")          # no visible list to check: stored, unverified

_KNOWN: dict = {}


def _init():
    global _KNOWN
    _KNOWN = load_phrases()


def page_text(raw: str) -> list[str]:
    raw = BLOCK.sub("\n", DROP.sub(" ", raw))
    raw = re.sub(r"<[^>]+>", " ", raw)
    return [t for t in (re.sub(r"\s+", " ", html.unescape(l)).strip() for l in raw.split("\n")) if t]


def _block_after(lines: list[str], i: int) -> list[str]:
    out = []
    for l2 in lines[i + 1:i + 120]:
        if END_HEAD.match(l2):
            break
        if is_ing_head(l2) and not GROUP.match(l2) and len(out) >= 2:
            break
        if len(out) >= 2 and (len(l2.split()) >= 12 or l2.endswith(".")):
            break                      # prose: the ingredient block has ended
        out.append(l2)
    return out


def text_block(lines: list[str]) -> tuple[list[str], str]:
    """The block under the ingredient heading with the most amount-led lines."""
    best, best_i, best_score = [], None, 0
    for i, l in enumerate(lines):
        if not is_ing_head(l):
            continue
        blk = _block_after(lines, i)
        score = sum(1 for x in blk if AMOUNT.match(normalise(x)))
        if score > best_score:
            best, best_i, best_score = blk, i, score
    if best_i is None:
        return [], ""
    j = best_i + 1 + len(best)
    return best, " ".join(lines[j:j + 60])[:6000]


def clean_title(t: str | None) -> str | None:
    t = html.unescape(t or "")
    t = re.split(r"\s[|–—-]\s|\s·\s", t)[0]
    t = re.sub(r"\s*\brecipe\b\s*$", "", t, flags=re.I).strip(" .!:-")
    return t or None


def component(title: str | None) -> str | None:
    t = re.sub(r"\(.*?\)", "", (title or "").lower()).strip(" .!-")
    for k, rx in COMPONENT:
        m = re.search(r"\b" + rx + r"e?s?$", t)
        if m:
            return None if re.search(r"\b(with|in|and|on|over)\b", t[:m.start()]) else k
    return None


def raw_flag(method: str, title: str | None) -> tuple[bool | None, str]:
    """is_raw check 1. A cooking word in the method: cooked (False). A method with none: blank (None), left for the
    ingredient check (PO 24 Nov 2026). No method: the title rule, as before."""
    if method:
        m = COOK_WORD.search(method)
        if m:
            return False, f"method: {m.group(0)}"
        return None, "method has no cooking word"
    if title and RAW_TITLE.search(title):
        return True, f"title: {RAW_TITLE.search(title).group(0)}"
    return None, "no method text"


def _ld(v):
    try:
        return json.loads(v) if v else None
    except (json.JSONDecodeError, TypeError):
        return v


def _resolved_count(lines: list[str]) -> int:
    return sum(1 for l in lines if not JUNK_LINE.match(l.strip()) and parse(l, _KNOWN))


SERVE = re.compile(r"\b(to serve|serving|toppings?|to accompany|optional|garnish(?:es)?|"
                   r"add[- ]?ins?|to finish)\b", re.I)


# Colon suggestions (PO 25-SEP: suggestions from the colon review, not rules; tested on the
# corpus, Part G). Each firing is traced under its name.
LABEL = re.compile(r"^(?:features|tags|share(?: this video)?|procedure|source|other|cuisine|course|"
                   r"category|keywords?|servings?|portions|yield|preparation time|prep time|cook time|"
                   r"total time|search for|recommendations?|recommended reading|recipe in this video|"
                   r"included in the kit|enter your email address|subscribe to receive new posts|"
                   r"learn the story behind the adventure|displaying \d+ recipes in categories|"
                   r"_promo_exclusion|you will also need the following equipment|"
                   r"using the perfect pur[ée]e for|did you make this recipe\??|\d+ reasons to .{3,60})\s*:\s*$", re.I)
COMMENT = re.compile(r"^\S+(?: \S+)? says:?\s*$", re.I)                   # reader comment: block ends
SCALE = re.compile(r"^scale to\s*:?\s*(?:[\d.x ]*)$", re.I)       # quantities shown for a scale factor
SCALE_WIDGET = re.compile(r"^scale(?:\s*[\d.]+x)*\s*$", re.I)        # "Scale", "Scale 1x 2x 3x": dropped
SPACED_GLUED = re.compile(r"\s(?=(?:For (?:the )?[^:]{2,50}|[A-Z][A-Z &]{3,40}|Optional [^:]{2,40}|"
                          r"Toppings?|Instructions|Filling|Garnish(?:es)?)\s*:\s*$)")
GLUED = re.compile(r"(?<=[a-z)\u201d\"])(?=[A-Z][^:]{2,60}:\s*$)")       # "waterFor the sauce:"
LEADS_ON = re.compile(r"\b(?:of|for|with|following|below|these|together|prepare|either|each|including)\s*:?\s*$", re.I)


def _not_recipe() -> tuple[set, set]:
    doms, urls = set(), set()
    for x in (ROOT / "input" / "not-recipe-po-25SEP2026.txt").read_text().splitlines():
        x = x.strip()
        if x and not x.startswith("#"):
            (urls if x.startswith("http") else doms).add(x.rstrip("/"))
    return doms, urls


NOT_RECIPE_DOMAINS, NOT_RECIPE_URLS = _not_recipe()
DEAD_DOMAINS = {x.strip() for x in (ROOT / "input" / "dead-po-25SEP2026.txt").read_text().splitlines()
                if x.strip() and not x.startswith("#")}
AI_DOMAINS = {x.strip() for x in (ROOT / "input" / "ai-generated-po-25SEP2026.txt").read_text().splitlines()
              if x.strip() and not x.startswith("#")}


def not_recipe(url: str) -> bool:
    host = url.split("/")[2].removeprefix("www.") if "//" in url else ""
    return url.rstrip("/") in NOT_RECIPE_URLS or host in NOT_RECIPE_DOMAINS


def _ingredient_like(l: str, known: dict) -> bool:
    return bool(AMOUNT.match(normalise(l)) or parse(l, known))


def _self_ingredient(l: str) -> bool:
    """A colon line that is itself an ingredient ("1 package Pork Sausage Roll:")."""
    m = LINE.match(clean(l).rstrip(" :"))
    return bool(m and m.group("q") and m.group("u") and m.group("rest").strip()
                and not LEADS_ON.search(l))


def _is_colon_heading(l: str, nxt: str | None, known: dict, trace: list | None = None) -> bool:
    s = l.strip()
    if not s.endswith(":") or _self_ingredient(s):
        if s.endswith(":") and trace is not None:
            trace.append(("colon line is an ingredient", l))
        return False
    if len(s.split()) <= 6 and not AMOUNT.match(normalise(s)):
        return True
    if nxt is not None and _ingredient_like(nxt, known):
        if trace is not None:
            trace.append(("heading: ingredients follow", l))
        return True
    return False


def derive(lines: list[str], source: str | None, known: dict, model: dict | None = None,
           trace: list | None = None) -> tuple[list[dict], list[str], int, set]:
    """Ingredient lines -> records (PO 25-SEP). Stored words are the recipe's own (prep and
    size removed). Headings are kept as records ({"raw", "heading": True}) so a later
    re-derivation from `raw` is lossless. Colon-format recipes (most lines carry a colon:
    "Carrot:") are all items. Otherwise a colon line is a group heading when it is short with
    no amount, or ingredient lines follow it, unless it is itself an ingredient; lines under
    a serving/garnish heading are `optional`. Suggestions (PO 25-SEP): page labels dropped,
    a reader comment ends the block, a heading glued to the line before is split off,
    "Scale to" sets the recipe aside. Returns records, queued keys, parsed count, flags."""
    flags, split_lines, todo = set(), [], list(lines)
    while todo:                                      # repeat until no part splits again
        l = todo.pop(0)
        m = GLUED.search(l)
        if m:                  # the word before must be lowercase (not AirGo, McCain) or a close
            before = l[:m.start()].split()[-1] if l[:m.start()].split() else ""
            if not (re.fullmatch(r"[a-z]{3,}", before) or before[-1:] in ")\u201d\"") \
                    or l.rstrip().endswith("says:"):
                m = None
        if not m and AMOUNT.match(normalise(l)):        # "1/2 cup raisins Toppings:"
            m = SPACED_GLUED.search(l)
        if m:
            if trace is not None:
                trace.append(("glued heading split", l))
            todo[:0] = [x for x in (l[:m.start()].rstrip(), l[m.start():].strip()) if x]
        else:
            split_lines.append(l)
    kept, dropped = [], []            # dropped lines are stored too, so re-derivation is lossless
    for j, l in enumerate(split_lines):
        s = l.strip()
        if JUNK_LINE.match(s):
            dropped.append({"raw": l, "dropped": "junk"})          # P4-9: stored, not skipped
            continue
        if COMMENT.match(s):
            if trace is not None:
                trace.append(("comment ends block", l))
            dropped += [{"raw": x, "dropped": "comment"} for x in split_lines[j:]]   # P4-9
            break
        if LABEL.match(s):
            if trace is not None:
                trace.append(("page label dropped", l))
            dropped.append({"raw": l, "dropped": "label"})
            continue
        if SCALE_WIDGET.match(s):
            if trace is not None:
                trace.append(("scale widget dropped", l))
            dropped.append({"raw": l, "dropped": "scale widget"})
            continue
        if SCALE.match(s):
            if trace is not None:
                trace.append(("scale: recipe set aside", l))
            flags.add("scaled")
            dropped.append({"raw": l, "dropped": "scale"})
            continue
        kept.append(l)
    colon_format = len(kept) >= 3 and sum(1 for l in kept if ":" in l) / len(kept) >= 0.5
    ingredients, queued, parsed, group, optional = [], [], 0, None, False
    for i, l in enumerate(kept):
        nxt = kept[i + 1] if i + 1 < len(kept) else None
        if (GROUP.match(l) and not AMOUNT.match(l)) or (
                not colon_format and _is_colon_heading(l, nxt, known, trace)):
            group = l.strip().rstrip(":").strip()
            optional = bool(SERVE.search(group))
            ingredients.append({"raw": l, "heading": True, "group": group, "optional": optional})
            continue
        base_item = {"raw": l, "group": group, "optional": optional}
        p = parse(l, known)
        if p:
            parsed += 1
            ingredients.append({**base_item, **p})
            continue
        key = normalise(l)
        if model and key in model:
            m = json.loads(json.dumps(model[key]))
            for f in m.get("foods", []):
                f["food"] = f.get("word") or f.get("food")      # the recipe's own words
            line = " ".join(clean(l).split())
            words = [f["food"] for f in m.get("foods", []) if f.get("food")]
            if all(" ".join(w.split()) in line for w in words):
                ingredients.append({**base_item, **m, "by": "model"})
                continue                              # else: not as written, stays pending
        if (AMOUNT.match(key) or source in ("jsonld", "jsonld-unverified", "microdata")
                or (len(l.split()) <= 8 and not l.endswith("."))):
            queued.append(key)
            ingredients.append({**base_item, "pending": True})
        else:
            ingredients.append({**base_item, "dropped": "not an ingredient"})
    head = [d for d in dropped if d["dropped"] != "comment"]   # order-free: dropped before parsing
    tail = [d for d in dropped if d["dropped"] == "comment"]   # a comment ends the block: last
    return head + ingredients + tail, queued, parsed, flags


def route_of(url: str, items: list[dict], queued: list, flags: set) -> str:
    if "//" in url and url.split("/")[2].removeprefix("www.") in DEAD_DOMAINS:
        return "dead"
    if "//" in url and url.split("/")[2].removeprefix("www.") in AI_DOMAINS:
        return "ai-generated"
    if not_recipe(url):
        return "not-recipe"
    if "scaled" in flags:
        return "scaled"
    if not any(not it.get("heading") and not it.get("dropped") for it in items):
        return "no-ingredients"
    return "clean" if not queued else "pending-lines"


def _micro_lxml(data: bytes) -> list[str]:
    """itemprop recipeIngredient / ingredients elements, full text including nested tags
    (P4-Def-14: the regex stopped at the first nested closing tag)."""
    try:
        doc = s4.html_from_bytes(data)
        els = doc.xpath('//*[@itemprop="recipeIngredient" or @itemprop="ingredients"]')
    except Exception:
        return []
    return [t for t in (" ".join(e.text_content().split()) for e in els) if t]


def _page_readers(data: bytes, raw: str) -> tuple[str | None, list[str], str]:
    """Microdata, else the page-tree lane with most resolved lines, else the text block."""
    micro = _micro_lxml(data) if data else []
    block, meth = text_block(page_text(raw))
    if micro:
        return "microdata", micro, meth
    lane = []
    if data:
        try:
            lanes = s4.heading_lanes(s4.html_from_bytes(data))
        except Exception:
            lanes = []
        lane = max(lanes, key=_resolved_count, default=[])
    if _resolved_count(lane) >= 2:
        return "heading-lanes", lane, meth
    if block:
        return "text", block, meth
    return None, [], meth


def work(row: dict) -> tuple[tuple, list[str]]:
    source, lines, method, grade = None, [], "", None
    ld_lines = [y.strip() for x in json.loads(row["ld_ingredients"] or "[]")
                for y in re.split(r"\n|<br\s*/?>", html.unescape(str(x))) if y.strip()]   # fix 3
    ld_ok = row["markup"] == "jsonld" and row["ld_lines"] and row["ld_lines_on_page"] == row["ld_lines"]
    if READER == "graded":
        try:
            data = gzip.open(f"{mirror_dir()}/{row['object_path']}").read()
        except (OSError, EOFError):
            data = b""
        raw = data.decode("utf-8", "replace")
        if ld_lines:
            if ld_ok:
                grade = "pass"
            else:
                from phase4.ld_mismatch import grade as ld_grade
                grade = ld_grade(ld_lines, raw)["reason"]
        if grade in LD_TRUST:
            source, lines, method = "jsonld", ld_lines, row["ld_instructions"] or ""
        elif grade in LD_ONLY:
            source, lines, method = "jsonld-unverified", ld_lines, row["ld_instructions"] or ""
        else:                                    # partial, different, or no JSON-LD list
            source, lines, meth = _page_readers(data, raw)
            method = (row["ld_instructions"] or "") or meth
            if not lines and ld_lines:
                source, lines = "jsonld-unverified", ld_lines
        return _finish(row, source, lines, method, grade)
    if ld_ok and len(ld_lines) > 2:
        source, lines, method = "jsonld", ld_lines, row["ld_instructions"] or ""
    if not lines:
        try:
            data = gzip.open(f"{mirror_dir()}/{row['object_path']}").read()
        except (OSError, EOFError):
            data = b""
        raw = data.decode("utf-8", "replace")
        micro = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m[1]))).strip()
                 for m in MICRO.findall(raw)]
        if micro:
            source, lines = "microdata", [m for m in micro if m]
            method = method or text_block(page_text(raw))[1]
        else:
            # Reader B first: the crawl extractor's page-tree lanes (phase3.s4_extract),
            # lane with most parser-resolved lines. Reader A (flat text block) is the
            # fallback, and supplies the method text (comparison 25-SEP: B>A 93%).
            block, meth = text_block(page_text(raw))
            lane = []
            if data:
                try:
                    lanes = s4.heading_lanes(s4.html_from_bytes(data))
                except Exception:
                    lanes = []
                lane = max(lanes, key=_resolved_count, default=[])
            if _resolved_count(lane) >= 2 and len(lane) >= len(ld_lines):
                source, lines, method = "heading-lanes", lane, method or meth
            elif block and len(block) >= len(ld_lines):
                source, lines, method = "text", block, method or meth
        if not lines and ld_lines:                                   # fix 2
            source = "jsonld" if ld_ok else "jsonld-unverified"
            lines, method = ld_lines, row["ld_instructions"] or method
    return _finish(row, source, lines, method, grade)


def _finish(row: dict, source, lines: list[str], method: str, grade) -> tuple[tuple, list[str]]:
    ingredients, queued, parsed, flags = derive(lines, source, _KNOWN)
    name = clean_title(row["ld_name"]) if row["ld_name"] else clean_title(row["title"])
    is_raw, basis = raw_flag(method, name)
    ld = row["markup"] == "jsonld"
    first_image = _ld(row["ld_image"]) if ld else None
    for _ in range(4):                   # nested lists / ImageObject dicts (crash 24-SEP 22:23)
        if isinstance(first_image, list):
            first_image = first_image[0] if first_image else None
        elif isinstance(first_image, dict):
            first_image = first_image.get("url") or first_image.get("contentUrl")
    if not isinstance(first_image, str):
        first_image = None
    route = route_of(row["url"], ingredients, queued, flags)
    out = (row["url"], row["store"], row["domain"], source, name,
           row["ld_author"] if ld else None, row["ld_yield"] if ld else None,
           row["ld_prep"] if ld else None, row["ld_cook"] if ld else None,
           row["ld_total"] if ld else None, row["ld_published"] if ld else None,
           row["ld_category"] if ld else None, row["ld_cuisine"] if ld else None,
           first_image or row["og_image"], row["canonical"],
           json.dumps(ingredients, ensure_ascii=False), len(lines), parsed, len(queued),
           None if is_raw is None else int(is_raw), basis, component(name), route,
           time.strftime("%Y-%m-%dT%H:%M:%S"), grade)
    out = tuple(json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for v in out)
    return out, queued


def ensure_tables(db: sqlite3.Connection) -> None:
    db.execute(f"CREATE TABLE IF NOT EXISTS recipe_out ({', '.join(COLS)}, PRIMARY KEY (url, store))")
    have = {r[1] for r in db.execute("PRAGMA table_info(recipe_out)")}
    for c in COLS:
        if c not in have:                         # e.g. ld_grade, added by P4-7
            db.execute(f"ALTER TABLE recipe_out ADD COLUMN {c}")
    db.execute("CREATE TABLE IF NOT EXISTS line_queue (norm TEXT PRIMARY KEY, n INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS line_parse (norm TEXT PRIMARY KEY, parsed TEXT, "
               "source TEXT, at TEXT)")
    db.commit()


def cmd_pages(limit: int | None, workers: int = 3, redo: str | None = None) -> dict:
    db = sqlite3.connect(DB, timeout=120)
    ensure_tables(db)
    db.row_factory = sqlite3.Row
    db.execute(f"CREATE TABLE IF NOT EXISTS recipe_out ({', '.join(COLS)}, PRIMARY KEY (url, store))")
    db.execute("CREATE TABLE IF NOT EXISTS line_queue (norm TEXT PRIMARY KEY, n INTEGER)")
    if redo == "text":  # every page read from the text block, or with no ingredients
        redo_keys = {(u, s) for u, s in db.execute(
            "SELECT url, store FROM recipe_out WHERE source = 'text' OR route = 'no-ingredients'")}
        done = set()
    elif redo:          # re-extract only rows on this route (e.g. no-ingredients)
        redo_keys = {(u, s) for u, s in db.execute("SELECT url, store FROM recipe_out WHERE route = ?", (redo,))}
        done = set()
    else:
        redo_keys = None
        done = {(u, s) for u, s in db.execute("SELECT url, store FROM recipe_out")}
    q = ("SELECT url, store, domain, markup, object_path, title, og_image, canonical, "
         "ld_name, ld_author, ld_yield, ld_prep, ld_cook, ld_total, ld_published, "
         "ld_category, ld_cuisine, ld_image, ld_ingredients, ld_instructions, ld_lines, "
         "ld_lines_on_page FROM page WHERE " + page_where())
    rows = [dict(r) for r in db.execute(q) if (r["url"], r["store"]) not in done
            and (redo_keys is None or (r["url"], r["store"]) in redo_keys)]
    if limit:
        rows = rows[:limit]
    print(f"{len(rows)} pages to extract ({len(done)} already done)", flush=True)
    ins = f"INSERT OR REPLACE INTO recipe_out VALUES ({', '.join('?' * len(COLS))})"
    t0, batch, qcount, routes = time.time(), [], Counter(), Counter()
    with Pool(workers, initializer=_init) as pool:
        for i, (out, queued) in enumerate(pool.imap_unordered(work, rows, chunksize=50), 1):
            batch.append(out)
            qcount.update(queued)
            routes[out[COLS.index("route")]] += 1
            if len(batch) >= 2000:
                db.executemany(ins, batch)
                db.executemany("INSERT INTO line_queue VALUES (?, ?) ON CONFLICT(norm) "
                               "DO UPDATE SET n = n + excluded.n", qcount.items())
                db.commit()
                batch, qcount = [], Counter()
            if i % 50000 == 0:
                print(f"{i} pages, {time.time() - t0:.0f}s, {dict(routes)}", flush=True)
    db.executemany(ins, batch)
    db.executemany("INSERT INTO line_queue VALUES (?, ?) ON CONFLICT(norm) "
                   "DO UPDATE SET n = n + excluded.n", qcount.items())
    db.commit()
    return {"pages": len(rows), "routes": dict(routes), "seconds": round(time.time() - t0)}


def _learning_running() -> bool:
    return subprocess.run(["pgrep", "-f", "phase4.lines learn"], capture_output=True).returncode == 0


def cmd_lines(model: str, until: str | None, pause: float = 15, batch: int = 12) -> dict:
    from phase4 import llm
    from phase4.flow import PROMPTS
    from phase4.jsonld_track import parse as parse_model, schema
    while _learning_running():
        print("waiting: phrase learning still running", flush=True)
        time.sleep(300)
    db = sqlite3.connect(DB, timeout=120)
    db.execute("CREATE TABLE IF NOT EXISTS line_parse (norm TEXT PRIMARY KEY, parsed TEXT, "
               "source TEXT, at TEXT)")
    prompt = (PROMPTS / "lines.md").read_text()
    t0, calls, stored = time.time(), 0, 0
    while True:
        if until and time.strftime("%H:%M") >= until and time.strftime("%H:%M") < "12:00":
            print(f"stop time {until} reached", flush=True)
            break
        todo = [n for (n,) in db.execute(
            "SELECT q.norm FROM line_queue q LEFT JOIN line_parse p ON p.norm = q.norm "
            "WHERE p.norm IS NULL ORDER BY q.n DESC LIMIT ?", (batch,))]
        if not todo:
            break
        user = "RECIPE: (several recipes)\nINGREDIENT LINES:\n" + \
               "\n".join(f"{i}. {l}" for i, l in enumerate(todo, 1)) + "\nMETHOD:\n(none)"
        r = llm.call(model, prompt, user, schema(len(todo)), max_tokens=150 * len(todo) + 400)
        calls += 1
        time.sleep(pause)                 # heat: machine fan (PO 24-SEP)
        if not r.data:
            db.executemany("INSERT OR REPLACE INTO line_parse VALUES (?, NULL, ?, ?)",
                           [(n, f"error: {r.error}"[:200], time.strftime("%Y-%m-%dT%H:%M:%S")) for n in todo])
            db.commit()
            continue
        ing, _ = parse_model(r.data, todo)
        now = time.strftime("%Y-%m-%dT%H:%M:%S")
        rows, phrases = [], []
        for n, x in zip(todo, ing):
            rows.append((n, json.dumps(x, ensure_ascii=False), f"model:{model}:lines-v4", now))
            if len(x["foods"]) == 1 and x["foods"][0]["word"]:
                f = x["foods"][0]
                phrases.append((base(f["word"]), f["food"], f["variety"], 1,
                                f"model:{model}:line", now))
        db.executemany("INSERT OR REPLACE INTO line_parse VALUES (?, ?, ?, ?)", rows)
        db.executemany("INSERT OR IGNORE INTO phrase_memory (phrase, food, variety, is_food, "
                       "source, at) VALUES (?,?,?,?,?,?)", phrases)
        db.commit()
        stored += len(rows)
        if calls % 50 == 0:
            left = db.execute("SELECT COUNT(*) FROM line_queue q LEFT JOIN line_parse p "
                              "ON p.norm = q.norm WHERE p.norm IS NULL").fetchone()[0]
            print(f"{stored} lines resolved, {left} left, {time.time() - t0:.0f}s, "
                  f"last call {r.seconds:.1f}s", flush=True)
    return {"lines_resolved": stored, "calls": calls, "seconds": round(time.time() - t0)}


_MODEL: dict = {}


def _init_assemble():
    global _KNOWN, _MODEL
    _KNOWN = load_phrases()
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    _MODEL = {n: json.loads(p) for n, p in db.execute(
        "SELECT norm, parsed FROM line_parse WHERE parsed IS NOT NULL")}


def _assemble_one(row: tuple) -> tuple:
    from phase4.colon_test import restored
    url, store, source, ings = row
    raws = restored(ings)                     # heading lines re-inserted from `group`
    items, queued, parsed, flags = derive(raws, source, _KNOWN, _MODEL)
    route = route_of(url, items, queued, flags)
    if route in ("dead", "not-recipe", "ai-generated"):
        queued = []                               # out of work: nothing sent to qwen
    return (json.dumps(items, ensure_ascii=False), parsed, len(queued), route, url, store), queued


def cmd_assemble(reparse: bool = False, workers: int = 3, raw_from: str | None = None) -> dict:
    """Re-derive every recipe's ingredient records from its stored raw lines with the
    current parser, colon rules and qwen line results (script only). `line_queue`, a
    derived table, is rebuilt from the result. `reparse` is kept for the command line;
    every line is always re-derived."""
    db = sqlite3.connect(DB, timeout=120)
    ensure_tables(db)
    rd = sqlite3.connect(f"file:{raw_from or DB}?mode=ro", uri=True, timeout=120,
                         check_same_thread=False)    # raw_from: a snapshot holding the raw lines
    top = rd.execute("SELECT MAX(rowid) FROM recipe_out").fetchone()[0] or 0

    def rows():                                       # 50k blocks: the column holds ~3 GB;
        for lo in range(0, top + 1, 50000):           # Pool's feeder thread reads via `rd`
            yield from rd.execute("SELECT url, store, source, ingredients FROM recipe_out "
                                  "WHERE rowid >= ? AND rowid < ?", (lo, lo + 50000)).fetchall()

    routes, qcount, updates, t0 = Counter(), Counter(), [], time.time()
    with Pool(workers, initializer=_init_assemble) as pool:
        for i, (upd, queued) in enumerate(pool.imap_unordered(_assemble_one, rows(), chunksize=500), 1):
            updates.append(upd)
            qcount.update(queued)
            routes[upd[3]] += 1
            if len(updates) >= 20000:
                db.executemany("UPDATE recipe_out SET ingredients = ?, lines_parsed = ?, "
                               "lines_queued = ?, route = ? WHERE url = ? AND store = ?", updates)
                db.commit()
                updates = []
            if i % 200000 == 0:
                print(f"{i} recipes, {time.time() - t0:.0f}s, {dict(routes)}", flush=True)
    db.executemany("UPDATE recipe_out SET ingredients = ?, lines_parsed = ?, lines_queued = ?, "
                   "route = ? WHERE url = ? AND store = ?", updates)
    db.execute("DELETE FROM line_queue")              # derived table: rebuilt here
    db.executemany("INSERT INTO line_queue VALUES (?, ?)", qcount.items())
    db.commit()
    return {"routes": dict(routes), "queued_distinct": len(qcount),
            "queued_occurrences": sum(qcount.values()), "seconds": round(time.time() - t0)}


def cmd_report() -> str:
    db = sqlite3.connect(DB, timeout=120)
    ensure_tables(db)
    q = lambda sql: db.execute(sql).fetchall()
    stamp = time.strftime("%d%m%Y-%H%M")
    md = [f"# Overnight extraction report — {stamp}", ""]
    md += ["| source | route | pages |", "|---|---|---:|"]
    md += [f"| {s or '-'} | {r} | {n:,} |" for s, r, n in
           q("SELECT source, route, COUNT(*) FROM recipe_out GROUP BY 1, 2 ORDER BY 3 DESC")]
    lp = q("SELECT COUNT(*) FROM line_parse WHERE parsed IS NOT NULL")[0][0]
    lq = q("SELECT COUNT(*), SUM(n) FROM line_queue")[0]
    pm = q("SELECT COUNT(*), SUM(is_food) FROM phrase_memory")[0]
    md += ["", f"- Queued distinct lines: {lq[0]:,} ({lq[1] or 0:,} occurrences); resolved by qwen: {lp:,}",
           f"- Learned phrases: {pm[0]:,} ({pm[1] or 0:,} foods)",
           f"- is_raw: " + ", ".join(f"{r}: {n:,}" for r, n in q("SELECT is_raw, COUNT(*) FROM recipe_out GROUP BY 1")),
           f"- component_type: " + ", ".join(f"{r}: {n:,}" for r, n in q("SELECT component_type, COUNT(*) FROM recipe_out GROUP BY 1 ORDER BY 2 DESC")),
           "", "## Random sample (30 recipes, all stores)", ""]
    for url, name, src, route, ings in q("SELECT url, name, source, route, ingredients FROM recipe_out "
                                         "WHERE route != 'no-ingredients' ORDER BY RANDOM() LIMIT 30"):
        md += [f"### {name} — {src}, {route}", url, ""]
        for it in json.loads(ings):
            md.append(f"- {it['raw']}  →  " + ("**pending**" if it.get("pending") else
                      f"{it.get('q') or ''} {it.get('u') or ''} | {it.get('phrase') or it.get('foods') or ''} | {it.get('prep') or ''}"))
        md.append("")
    md += sample_checks(db, stamp)
    out = DB.parent.parent / "reports" / "phase4" / f"overnight-{stamp}.md"
    out.write_text("\n".join(md))
    return str(out)


def sample_checks(db: sqlite3.Connection, stamp: str, size: int = 400) -> list[str]:
    """Stratified sample (line source x store, proportional, at least 30 per stratum
    where available) written to a file, plus checks that need no labels (PO 24-SEP)."""
    strata = db.execute("SELECT source, store, COUNT(*) FROM recipe_out "
                        "WHERE route != 'no-ingredients' GROUP BY 1, 2").fetchall()
    total = sum(n for _, _, n in strata) or 1
    rows = []
    for src, store, n in strata:
        k = min(n, max(30, round(size * n / total)))
        rows += db.execute("SELECT url, store, domain, source, name, route, ingredients FROM recipe_out "
                           "WHERE route != 'no-ingredients' AND source IS ? AND store = ? "
                           "ORDER BY RANDOM() LIMIT ?", (src, store, k)).fetchall()
    path = DB.parent.parent / "reports" / "phase4" / f"sample400-{stamp}.jsonl"
    with path.open("w") as fh:
        for r in rows:
            fh.write(json.dumps(dict(zip(["url", "store", "domain", "source", "name", "route",
                                          "ingredients"], r[:6] + (json.loads(r[6]),))),
                                ensure_ascii=False) + "\n")
    lines = [it for r in rows for it in json.loads(r[6]) if not it.get("heading") and not it.get("dropped")]
    parsed = [it for it in lines if not it.get("pending")]
    no_qty = [it for it in parsed if not it.get("q")]
    per = [sum(1 for it in json.loads(r[6]) if not it.get("pending") and not it.get("heading")
                   and not it.get("dropped"))
           for r in rows]
    md = ["", f"## Stratified sample — {len(rows)} recipes (`{path.name}`)", "",
          "| source | store | recipes in sample | recipes in corpus |", "|---|---|---:|---:|"]
    md += [f"| {s or '-'} | {st} | {sum(1 for r in rows if r[3] == s and r[1] == st)} | {n:,} |"
           for s, st, n in strata]
    md += ["", f"- Lines: {len(lines):,}; resolved {len(parsed):,} "
           f"({100 * len(parsed) / max(1, len(lines)):.0f}%); pending {len(lines) - len(parsed):,}",
           f"- Resolved lines with no quantity: {len(no_qty):,} "
           f"({100 * len(no_qty) / max(1, len(parsed)):.0f}%) — e.g. 'salt to taste', or a missed amount",
           f"- Recipes with at least 3 resolved lines: {sum(1 for p in per if p >= 3)} of {len(rows)}"]
    # qwen vs parser agreement on lines both can handle (all of line_parse, not only the sample)
    known = load_phrases()
    agree = both = 0
    for norm, parsed_json in db.execute("SELECT norm, parsed FROM line_parse WHERE parsed IS NOT NULL"):
        p = parse(norm, known)
        m = json.loads(parsed_json)
        if not p or len(m.get("foods", [])) != 1:
            continue
        both += 1
        agree += ((p.get("q") or "") == (m.get("quantity") or "")
                  and p.get("u_std") == std_unit(m.get("unit"))
                  and base(p.get("food") or p["phrase"]) == base(m["foods"][0]["food"]))
    md.append(f"- qwen vs parser on lines both resolve: {agree:,} of {both:,} agree "
              f"({100 * agree / max(1, both):.0f}%) on quantity, unit and base food")
    return md


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["pages", "lines", "assemble", "report"])
    ap.add_argument("--until", help="lines: stop at this HH:MM (morning)")
    ap.add_argument("--workers", type=int, default=3, help="pages: processes")
    ap.add_argument("--pause", type=float, default=15, help="lines: seconds between qwen calls")
    ap.add_argument("--reparse", action="store_true", help="assemble: re-parse every line")
    ap.add_argument("--raw-from", help="assemble: read raw lines from this snapshot database")
    ap.add_argument("--redo", help="pages: re-extract rows on this route, e.g. no-ingredients")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--model", default="qwen/qwen3.6-35b-a3b")
    args = ap.parse_args(argv)
    out = (cmd_pages(args.limit, args.workers, args.redo) if args.cmd == "pages" else
           cmd_lines(args.model, args.until, args.pause) if args.cmd == "lines" else
           cmd_assemble(args.reparse, raw_from=args.raw_from) if args.cmd == "assemble" else cmd_report())
    print(json.dumps(out, indent=1), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
