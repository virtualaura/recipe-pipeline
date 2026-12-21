"""The gold set: approved records (`gold_records`), a record's field value (`gold_value`), and the gold pages whose
ingredient list is on the saved page (`gold_pages`, the exam pages).

Copied unchanged in task 0.4 (plan v5 §8) from retired modules, so the production path imports none of them:
  pattern_library  gold_pages
  field_gold       gold_records, TRIAL, GOLD_CONFLICTS, gold_value, gold_on_page
  field_rules      iso_duration, norm_iso, iso_date, DUR, ISO_DUR, ISO_DATE
  flow             html_and_text
Equal output against the originals: `phase4/tests/test_t04_copies.py`.
"""
from __future__ import annotations

import gzip
import json
import re
from datetime import date

from bs4 import BeautifulSoup

from phase4.compare import on_page
from phase4.working_set import ROOT, mirror_dir

# ---------- flow ----------


def html_and_text(raw: bytes | str) -> tuple[str, str]:
    html = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else raw
    text = BeautifulSoup(html, "lxml").get_text(" ")
    return html, text


# ---------- field_rules ----------

DUR = re.compile(r"(\d+(?:[.,]\d+)?)\s*(days?|d|hours?|hrs?|h|minutes?|mins?|m)(?![a-z])", re.I)   # `1h30m` (gold 2-OCT)
ISO_DUR = re.compile(r"^P(?:\d+D)?(?:T(?:\d+H)?(?:\d+M)?(?:\d+S)?)?$")
ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


def iso_duration(text: str) -> str | None:
    """Visible '1 hour 15 minutes' -> PT1H15M. None when no unit is read."""
    d = h = m = 0
    found = False
    for num, unit in DUR.findall(text or ""):
        n = float(num.replace(",", "."))
        u = unit.lower()
        found = True
        if u.startswith("d"):
            d += n
        elif u.startswith("h"):
            h += n
        else:
            m += n
    if not found:
        return None
    total = int(round(d * 1440 + h * 60 + m))
    if total == 0:
        return None
    dd, rest = divmod(total, 1440)
    hh, mm = divmod(rest, 60)
    out = "P" + (f"{dd}D" if dd else "")
    if hh or mm:
        out += "T" + (f"{hh}H" if hh else "") + (f"{mm}M" if mm else "")
    return out


def norm_iso(v: str | None) -> str | None:
    """JSON-LD PT75M and PT1H15M compare equal."""
    if not v or not isinstance(v, str) or not ISO_DUR.match(v.strip()):
        return None
    m = re.match(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$", v.strip())
    dd, hh, mm, _ = (int(x) if x else 0 for x in m.groups())
    return iso_duration(f"{dd} d {hh} h {mm} m") if (dd or hh or mm) else None


def iso_date(v) -> str | None:
    m = ISO_DATE.match(str(v or "").strip())
    if not m:
        return None
    try:
        return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
    except ValueError:
        return None


# ---------- field_gold ----------

TRIAL = ROOT / "reports" / "phase4" / "template-trial"
GOLD_DIR = ROOT / "phase4" / "gold"


def apply_corrections(out: list[tuple[str, str, dict]], files) -> list[tuple[str, str, dict]]:
    """Gold corrections (plan §8 task 0.6b): each `{url, object_path, record}` entry replaces the row with the same url,
    or is appended when the url is new. Files in sorted order; a later file wins on the same url."""
    pos = {u: i for i, (u, _, _) in enumerate(out)}
    for f in sorted(files):
        for a in json.loads(f.read_text()):
            row = (a["url"], a["object_path"], a["record"])
            if a["url"] in pos:
                out[pos[a["url"]]] = row
            else:
                pos[a["url"]] = len(out)
                out.append(row)
    return out


def gold_records(db) -> list[tuple[str, str, dict]]:
    """(url, object_path, record) for every approved gold page."""
    out = [(u, p, json.loads(r)) for u, p, r in
           db.execute("SELECT url, object_path, record FROM template_extract")]
    seen = {}
    for f in sorted(TRIAL.glob("*/visible/796-*.json")):
        d = json.loads(f.read_text())
        seen[d["url"]] = (d["url"], d["object_path"], d["record"])
    out += list(seen.values())
    # G3 (plan §6.1; PO 5-OCT "green light for: adding your three reviews to gold"): pages the PO approved in the
    # field-audit reviews of 2-OCT 06:05, 2-OCT 22:45 and 3-OCT 18:17 (`phase4/gold_audits.py`). A page already in
    # gold keeps its earlier record.
    have = {u for u, _, _ in out}
    g3 = GOLD_DIR / "audit-approved-05OCT2026.json"
    if g3.exists():
        for a in json.loads(g3.read_text()):
            if a["url"] not in have and a.get("object_path"):
                out.append((a["url"], a["object_path"], a["record"]))
                have.add(a["url"])
    return apply_corrections(out, GOLD_DIR.glob("corrections-*.json"))


# gold records that contradict a PO ruling (SSOT G.0) are not scored for that field
GOLD_CONFLICTS = {("https://lifeandthyme.com/recipes/the-autumn-sour/", "ingredients"):
                  "R2: the gold leaves out the sub-recipe syrup lines",
                  ("https://pilgrimschoice.com/recipe/dirty-cheeseburger-fries/", "ingredients"):
                  "R4/R5: the gold adds `seasoning` and `Pilgrims Choice Mature Cheddar` from method sentences"}


def gold_value(field: str, rec: dict):
    if field == "ingredients":
        # R1: a group heading kept as a line in a gold record (`For the shrimp marinade`, foods []) is not one
        return [{"raw": x.get("raw"), "group": x.get("group")} for x in rec.get("ingredients") or []
                if isinstance(x, dict) and x.get("raw")
                and not (x.get("foods") == [] and x.get("raw") == x.get("group"))] or None
    if field == "servings":
        sv = rec.get("servings") or {}
        return sv.get("text") if isinstance(sv, dict) else None
    v = rec.get(field)
    if field in ("prep_time", "cook_time", "additional_time", "total_time"):
        return norm_iso(v)
    if field in ("date_published", "date_modified"):
        return iso_date(v)
    if field in ("recipe_category", "recipe_cuisine"):
        return v or None
    return v or None


def gold_on_page(field: str, g, html: str, vis: str) -> bool:
    if field in ("prep_time", "cook_time", "additional_time", "total_time",
                 "date_published", "date_modified", "image_url"):
        return True
    if field == "ingredients":
        return all(on_page(x["raw"], html, vis) for x in g)
    vals = g if isinstance(g, list) else [g]
    return all(on_page(str(v), html, vis, html_ok=(field == "image_alt")) for v in vals)


# ---------- pattern_library ----------


def gold_pages(db) -> list[tuple[str, bytes, list[str]]]:
    out = []
    for url, path, rec in gold_records(db):
        g = gold_value("ingredients", rec)
        if not g or (url, "ingredients") in GOLD_CONFLICTS:
            continue
        raw = gzip.open(mirror_dir() / path).read()
        html, vis = html_and_text(raw)
        if gold_on_page("ingredients", g, html, vis):
            out.append((url, raw, [x["raw"] for x in g]))
    return out
