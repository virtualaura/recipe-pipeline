"""JSON-LD track: script reads the JSON-LD fields, the model does the judgement.

For a page whose `state/phase4.db` row has markup = jsonld:
  script  name, author, servings, times, dates, category, cuisine, image, and the
          ingredient lines, from the stored JSON-LD columns (no page re-read)
  model   one call: numbered ingredient lines + method in, one compact line per
          ingredient out (quantity, unit, second measure, prep, and/or, foods
          as word > food > variety > misspelled), plus is_raw and component_type
  guard   `ld_lines_on_page` < `ld_lines`: some JSON-LD line is not in the
          visible page text; the page is routed questionable

Output uses the model-trial layout so phase4.model_trial scores and reports it:
  reports/phase4/model-trial/<DDMMYYYY-HHMM>/<model>/jsonld/<domain>.json

  python -m phase4.jsonld_track --model qwen/qwen3.6-35b-a3b
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sqlite3
import time
from datetime import datetime

from phase4 import llm
from phase4.foodname import base
from phase4.flow import PROMPTS
from phase4.model_trial import TRIAL_DIR, pages, report
from phase4.working_set import ROOT

DB = ROOT / "state" / "phase4.db"
PROMPT_VERSION = "jsonld-v4-24SEP2026"
METHOD_CHARS = 4000
BATCH = 12              # lines per model call; longer lists degraded (24-SEP test)


# ---------- script fields ----------

def _load(v):
    try:
        return json.loads(v) if v else None
    except json.JSONDecodeError:
        return v


def _names(v) -> str | None:
    v = _load(v)
    items = v if isinstance(v, list) else [v]
    names = [x.get("name") if isinstance(x, dict) else x for x in items if x]
    names = [re.sub(r"^\s*by\s+", "", str(n), flags=re.I).strip() for n in names if n]
    return ", ".join(names) or None


def _list(v) -> list[str]:
    v = _load(v)
    if v is None:
        return []
    items = v if isinstance(v, list) else str(v).split(",")
    return [html.unescape(str(x)).strip() for x in items if str(x).strip()]


def _first_url(v) -> str | None:
    v = _load(v)
    items = v if isinstance(v, list) else [v]
    for x in items:
        if isinstance(x, str) and x.startswith("http"):
            return x
        if isinstance(x, dict) and (x.get("url") or x.get("contentUrl")):
            return x.get("url") or x.get("contentUrl")
    return None


def _iso(v) -> str | None:
    v = _load(v)
    if not v:
        return None
    m = re.fullmatch(r"P(?:\d+Y)?(?:\d+M)?(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:[\d.]+S)?", str(v))
    if not m:
        return str(v)
    mins = int(m.group(1) or 0) * 60 + int(m.group(2) or 0)
    return None if mins == 0 else f"PT{mins // 60}H{mins % 60}M".replace("PT0H", "PT").replace("H0M", "H")


def _servings(v) -> dict:
    items = _list(v) if isinstance(_load(v), list) else ([str(_load(v))] if v else [])
    text = max(items, key=len) if items else None
    lo = hi = None
    if text and (re.search(r"serv|people|person", text, re.I) or re.fullmatch(r"\s*\d+\s*", text)):
        nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]
        if nums:
            lo, hi = min(nums[:2]), max(nums[:2])
    return {"text": text, "min": lo, "max": hi}


def script_fields(row: sqlite3.Row) -> dict:
    name = html.unescape(row["ld_name"] or "")
    name = re.sub(r"\s+Recipe$", "", name).strip() or None
    return {
        "single_recipe": row["jsonld_recipes"] == 1,
        "english": (row["html_lang"] or "en").startswith("en"),
        "recipe_name": name,
        "author_name": _names(row["ld_author"]),
        "servings": _servings(row["ld_yield"]),
        "image_url": _first_url(row["ld_image"]),
        "recipe_category": _list(row["ld_category"]),
        "recipe_cuisine": _list(row["ld_cuisine"]),
        "prep_time": _iso(row["ld_prep"]), "cook_time": _iso(row["ld_cook"]),
        "total_time": _iso(row["ld_total"]),
        "date_published": (str(_load(row["ld_published"]) or "")[:10] or None),
        "date_modified": (str(_load(row["ld_modified"]) or "")[:10] or None),
    }


# ---------- model ----------

def _dash(v: str) -> str | None:
    v = v.strip()
    return None if v in ("", "-", "null", "None") else v


_S = {"type": "string"}      # "" for empty; nullable strings produced garbage under strict decoding (24-SEP)


def schema(n: int) -> dict:
    """Output shape, one object per ingredient line; n fixes the count."""
    food = {"type": "object", "additionalProperties": False, "required": ["w", "b", "v", "m"],
            "properties": {"w": {"type": "string"}, "b": {"type": "string"}, "v": _S,
                           "m": {"type": "boolean"}}}
    line = {"type": "object", "additionalProperties": False,
            "required": ["n", "q", "u", "aq", "au", "p", "r", "f"],
            "properties": {"n": {"type": "integer"}, "q": _S, "u": _S, "aq": _S, "au": _S,
                           "p": _S, "r": {"type": "string", "enum": ["and", "or", ""]},
                           "f": {"type": "array", "items": food}}}
    return {"type": "object", "additionalProperties": False,
            "required": ["lines", "raw", "raw_reason", "component"],
            "properties": {"lines": {"type": "array", "items": line, "minItems": n, "maxItems": n},
                           "raw": {"type": "boolean"}, "raw_reason": {"type": "string"},
                           "component": {"type": ["string", "null"], "enum": [
                               "paste", "sauce", "dressing", "condiment", "spice_mix", "dough",
                               "stock", "marinade", None]}}}


def parse(data: dict, lines: list[str]) -> tuple[list[dict], dict]:
    out = []
    got = {x.get("n"): x for x in data.get("lines", [])}
    for i, raw in enumerate(lines, 1):
        x = got.get(i) or {}
        foods = [{"word": f["w"], "food": base(_dash(f["b"]) or f["w"]),
                  "variety": _dash(f.get("v") or ""), "misspelled": bool(f.get("m"))}
                 for f in x.get("f", []) if _dash(f.get("w") or "")]
        rel = (x.get("r") or None) if len(foods) > 1 else None
        out.append({"raw": raw, "group": None, "quantity": _dash(x.get("q") or ""),
                    "unit": _dash(x.get("u") or ""), "alt_quantity": _dash(x.get("aq") or ""),
                    "alt_unit": _dash(x.get("au") or ""), "prep": _dash(x.get("p") or ""),
                    "food_relation": rel, "foods": foods})
    extra = {"is_raw": data.get("raw"), "is_raw_reason": data.get("raw_reason"),
             "component_type": data.get("component") or None}
    return out, extra


def run_page(row: sqlite3.Row, model: str) -> dict:
    lines = json.loads(row["ld_ingredients"] or "[]")
    lines = [html.unescape(str(l)).strip() for l in lines]
    rec = script_fields(row)
    calls, reasons = [], []
    if lines:
        ing, extra = [], {}
        for start in range(0, len(lines), BATCH):
            part = lines[start:start + BATCH]
            user = (f"RECIPE: {rec['recipe_name']}\nINGREDIENT LINES:\n"
                    + "\n".join(f"{i}. {l}" for i, l in enumerate(part, 1))
                    + f"\nMETHOD:\n{(row['ld_instructions'] or '')[:METHOD_CHARS]}")
            r = llm.call(model, (PROMPTS / "lines.md").read_text(), user, schema(len(part)),
                         max_tokens=150 * len(part) + 400)
            calls.append({"step": "lines", "seconds": round(r.seconds, 1),
                          "prompt_tokens": r.prompt_tokens,
                          "completion_tokens": r.completion_tokens, "error": r.error})
            got, more = parse(r.data or {}, part)
            ing += got
            extra = extra or more          # is_raw and component from the first batch
        rec["ingredients"] = ing
        rec.update(extra)
        unparsed = [x["raw"] for x in ing if not x["foods"] and x["quantity"] is None]
        if unparsed:
            reasons.append(f"{len(unparsed)} lines not parsed by the model")
    else:
        rec["ingredients"] = []
        reasons.append("JSON-LD has no ingredient lines")
    if (row["ld_lines_on_page"] or 0) < (row["ld_lines"] or 0):
        reasons.append(f"guard: {row['ld_lines'] - row['ld_lines_on_page']} JSON-LD lines not in the page text")
    errors = [c["error"] for c in calls if c["error"]]
    return {"record": rec, "route": "clean" if not reasons and not errors else "questionable",
            "reasons": reasons, "verify_changed": [], "errors": errors, "input": "jsonld",
            "calls": calls, "seconds": round(sum(c["seconds"] for c in calls), 1),
            "prompt_version": PROMPT_VERSION, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model", required=True)
    args = ap.parse_args(argv)
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    stamp = f"{datetime.now():%d%m%Y-%H%M}"
    root = TRIAL_DIR / stamp
    out_dir = root / args.model.replace("/", "_") / "jsonld"
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = []
    for p in pages():
        row = db.execute("SELECT * FROM page WHERE url = ? AND store = ?",
                         (p["url"], p["store"])).fetchone()
        if row and row["markup"] == "jsonld":
            todo.append((p, row))
    (root / "run.json").write_text(json.dumps({
        "model": args.model, "inputs": ["jsonld"], "prompt_version": PROMPT_VERSION,
        "started": stamp, "pages": len(todo)}, indent=1))
    t0 = time.time()
    for i, (p, row) in enumerate(todo, 1):
        out = run_page(row, args.model)
        out["url"] = p["url"]
        (out_dir / f"{p['domain']}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
        print(f"{i}/{len(todo)} {p['domain']} {out['seconds']}s {out['route']}"
              f"{' ' + '; '.join(out['reasons'] + out['errors']) if out['reasons'] or out['errors'] else ''}",
              flush=True)
    print(f"total {time.time() - t0:.0f}s")
    print("report:", report(str(root)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
