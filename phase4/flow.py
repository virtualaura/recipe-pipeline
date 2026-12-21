"""One page through the Phase 4 flow: read -> extract -> exact-HTML check -> route.

extract  the model returns the record (schema EXTRACT_SCHEMA) from the page input.
         No second model pass (verify dropped 1-OCT: it rewrote lines and hit max_tokens).
checks   every cited source string must occur in the saved HTML or its visible text
         (PO 1-OCT). A space before a comma, inside (62g), or in 12–14 still counts.
route    clean when the check passes and the model call has no error; otherwise questionable.
"""
from __future__ import annotations

import gzip
import pathlib
import re
import time

from bs4 import BeautifulSoup

from phase4 import llm
from phase4.read import build, chunks, tokens

PROMPTS = pathlib.Path(__file__).parent / "prompts"
PROMPT_VERSION = "v5-01OCT2026"
INPUT_CAP_TOKENS = 30000   # PO 24-SEP: larger inputs are marked "input too large", not sent

S = {"type": ["string", "null"]}
SL = {"type": "array", "items": {"type": "string"}}


def _obj(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}


EXTRACT_SCHEMA = _obj({
    "single_recipe": {"type": "boolean"},
    "english": {"type": "boolean"},
    "precondition_reason": S,
    "ingredients": {"type": "array", "items": _obj({
        "raw": {"type": "string"}, "group": S, "quantity": S, "unit": S,
        "alt_quantity": S, "alt_unit": S, "prep": S,
        "food_relation": {"type": ["string", "null"], "enum": ["and", "or", None]},
        "foods": {"type": "array", "items": _obj({
            "word": {"type": "string"}, "food": {"type": "string"}, "variety": S,
            "misspelled": {"type": "boolean"}})}})},
    "is_raw": {"type": ["boolean", "null"]}, "is_raw_reason": S,
    "component_type": {"type": ["string", "null"], "enum": [
        "paste", "sauce", "dressing", "condiment", "spice_mix", "dough", "stock",
        "marinade", None]},
    "recipe_name": S, "author_name": S,
    "servings": _obj({"text": S, "min": {"type": ["number", "null"]},
                      "max": {"type": ["number", "null"]}}),
    "image_alt": S, "image_credit": S,
    "recipe_category": SL, "recipe_cuisine": SL, "meal_type": SL,
    "prep_time": S, "cook_time": S, "additional_time": S, "total_time": S,
    "date_published": S, "date_modified": S,
})


def cited_strings(rec: dict) -> list[tuple[str, str]]:
    """Source strings that must appear exactly in the HTML (not parsed ISO times or base foods)."""
    out = []
    rec = rec or {}
    for i, ln in enumerate(rec.get("ingredients") or []):
        if isinstance(ln, str):
            if ln:
                out.append((f"ingredients[{i}].raw", ln))
            continue
        if not isinstance(ln, dict):
            continue
        if isinstance(ln.get("raw"), str) and ln["raw"]:
            out.append((f"ingredients[{i}].raw", ln["raw"]))
        if isinstance(ln.get("group"), str) and ln["group"]:
            out.append((f"ingredients[{i}].group", ln["group"]))
        for j, food in enumerate(ln.get("foods") or []):
            if not isinstance(food, dict):
                continue
            word = food.get("word")
            if isinstance(word, str) and word:
                out.append((f"ingredients[{i}].foods[{j}].word", word))
    for k in ("recipe_name", "author_name", "image_alt", "image_credit"):
        v = rec.get(k)
        if isinstance(v, str) and v:
            out.append((k, v))
    sv = rec.get("servings") or {}
    if isinstance(sv, dict) and isinstance(sv.get("text"), str) and sv["text"]:
        out.append(("servings.text", sv["text"]))
    return out


def html_and_text(raw: bytes | str) -> tuple[str, str]:
    html = raw.decode("utf-8", "replace") if isinstance(raw, (bytes, bytearray)) else raw
    text = BeautifulSoup(html, "lxml").get_text(" ")
    return html, text


def _ws(s: str) -> str:
    """Visible text only: tags can insert extra spaces (`<span>1</span> cup`)."""
    return " ".join(s.split())


def fold_cite(s: str) -> str:
    """Same citation for comparison. Spacing around commas, (62g), and 12–14 does not differ."""
    t = _ws(s).casefold()
    t = re.sub(r"\s+,", ",", t)
    t = re.sub(r"\(\s+", "(", t)
    t = re.sub(r"\s+\)", ")", t)
    t = re.sub(r"(\d)\s*([–-])\s*", r"\1\2", t)
    t = re.sub(r",\s*,+", ",", t)
    t = re.sub(r",\s*\(", " (", t)
    t = re.sub(r"(\d)-{2,}", r"\1 ", t)
    return " ".join(t.split())


def missing_from_html(rec: dict, raw: bytes | str) -> list[str]:
    html, text = html_and_text(raw)
    text_ws = _ws(text)
    folded = fold_cite(text)
    return [f"not in html: {path} {val}" for path, val in cited_strings(rec)
            if val not in html and val not in text and _ws(val) not in text_ws
            and fold_cite(val) not in folded]


def _merge(parts: list[dict]) -> dict:
    """Chunked page: the chunk with most ingredient lines is the base; empty
    scalar fields are filled from the other chunks in page order."""
    ok = [p for p in parts if p]
    if not ok:
        return {}
    base = dict(max(ok, key=lambda p: len(p.get("ingredients") or [])))
    for p in ok:
        for k, v in p.items():
            if base.get(k) in (None, [], "") and v not in (None, [], ""):
                base[k] = v
    base["single_recipe"] = any(p.get("single_recipe") for p in ok)
    return base


def run(path: pathlib.Path, kind: str, model: str, context_tokens: int,
        cap: int = INPUT_CAP_TOKENS) -> dict:
    try:
        raw_html = gzip.open(path).read()
    except (OSError, EOFError):
        raw_html = b""
    text = build(path, kind)
    if tokens(text) > cap:
        return {"record": {}, "route": "questionable",
                "reasons": [f"input too large: {tokens(text):,} tokens (cap {cap:,})"],
                "verify_changed": [], "errors": [], "input": kind,
                "input_tokens_est": tokens(text), "chunks": 0, "calls": [], "seconds": 0.0,
                "prompt_version": PROMPT_VERSION, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    system_x = (PROMPTS / "extract.md").read_text()
    budget = context_tokens - 12000
    parts, calls = chunks(text, budget), []
    extracted = []
    for part in parts:
        r = llm.call(model, system_x, part, EXTRACT_SCHEMA)
        calls.append({"step": "extract", "seconds": round(r.seconds, 1),
                      "prompt_tokens": r.prompt_tokens,
                      "completion_tokens": r.completion_tokens, "error": r.error})
        extracted.append(r.data)
    rec = _merge(extracted)
    reasons = missing_from_html(rec, raw_html)
    errors = [c["error"] for c in calls if c["error"]]
    return {"record": rec, "route": "clean" if not reasons and not errors else "questionable",
            "reasons": reasons, "verify_changed": [], "errors": errors,
            "input": kind, "input_tokens_est": tokens(text), "chunks": len(parts),
            "calls": calls, "seconds": round(sum(c["seconds"] for c in calls), 1),
            "prompt_version": PROMPT_VERSION, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
