"""Overnight sites run, 6-OCT-2026 (PO 6-OCT: "PO expects 200 sites to BE DONE TOMORROW MORNING"; "cc has to calculate how
best to use the tools we have"). Plan: `cc-qwen-python-trial-runs-06OCT2026.md` §9.

Task T-1.3: the work list is the approved Phase 1 scope (`working_set.Scope`: funnel state `unprocessed` or a sites-run
pile for re-check, saved page in the mirror), seeds first in the PO's file order with path scope kept (`--select seeds`,
the default), then with `--select all` the other sites by eligible pages; `--only` takes one seed or host. A site whose
templates were accepted in an earlier sites run is re-checked against qwen first (`recheck`): a template is kept when it
gives qwen's lines on VALIDATE pages, else relearned. An earlier record does not skip a site; a record of this work list
(`scope` = SCOPE) on the same output database does.

Per site, until 200 sites have at least one accepted ingredient template. A site holds
many templates (PO 9-OCT, `tasks/PO-template-accept-9oct.md`; task T-multi-template):
  1. qwen-first (worked examples, `phase4.qwen_examples`) reads a page: the ingredient box and lines, and the element of
     every other field (recipe name, servings, prep / cook / total time, author, date published).
  2. The elements qwen chose become a candidate template (tag and class of each element and of its parent).
  3. A candidate is accepted when it gives exactly qwen's lines on VALIDATE other pages of its layout and differs on
     none. Accept means "a pattern the site uses," not "the pattern for the whole host": pages where its box is absent
     or holds none of its lines are another layout and do not count against it. The accepted template is appended to
     the site's `templates`; qwen goes on reading the pages no template matches, for the other layouts. Candidates not
     yet accepted are kept in the record (`candidates`), not discarded and not applied (`learn_site`).
  4. The site's templates read its other work-list pages with no qwen call (separate processes); per page the first
     template that matches wins; a page none matches gets no value and stays for qwen / the backlog, with the reason
     in the run's `backlog.jsonl`. A box that matches several elements on a page matches none (plan §4.1: the applier
     does not choose). The record counts every work-list page once after the apply ends (`account`): qwen written or
     no lines, template written, unmatched or error, not read (no accepted template, or too few pages); each page left
     without ingredients is in `backlog.jsonl` with its reason. Summaries count the latest record per seed only.
  5. Ingredient lines that differ from join.db are flagged ("join.db differs"); qwen decides those afterwards.
Values are copied exactly as printed (G.0 R30). Writes: `phase4.db` `field_value` (rules_version `sites-06OCT2026`) and
`reports/phase4/sites/` (one CSV per site, `SITES-OVERNIGHT.md`). Nothing is written to join.db, recipes.db or pages.db.

Every site gets an outcome and a reason in `sites.jsonl`, and the learning files of `phase4.learning` (task 0.7).
`--out-db PATH` writes `field_value` to PATH instead of `phase4.db` (a trial: `state/trial.db`); the per-site CSVs and
the summary then go to `reports/phase4/runs/<run>/` and `sites.jsonl` records carry that database, so a later run on
`phase4.db` does not count the trial's sites as done. `--limit N` stops after N sites have a record.

    ./venv/bin/python -m phase4.sites_run [--sites 200] [--only domain] [--out-db state/trial.db] [--limit 3]
"""
from __future__ import annotations

import argparse
import csv
import datetime
import gzip
import json
import pathlib
import re
import sqlite3
import urllib.parse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from common import reject_domains
from phase4 import learning, llm
from phase4.gold_exam import QWEN_SYSTEM
from phase4.line_rows import join_rows, one_parent, rows_by_shape
from phase4.page_lines import join_lines, line_check
from phase4.qwen_examples import render
from phase4.qwen_tools import TOOLS, Page, _fn, _line_text, BULLET, box_holding_lines, repeated_lines
from phase4 import title_heads, working_set
from phase4.working_set import DB, MAX_SHOWN, MODEL, ROOT, cfg, mirror_dir

RV = "sites-06OCT2026"
REP = ROOT / "reports" / "phase4" / "sites"
FIELDS = ("recipe_name", "servings", "prep_time", "cook_time", "total_time", "author_name", "date_published")
SKIP_SITES = {"cookbooks.com", "tastelist.com.au", "tastelist.co.uk"}
VALIDATE = 3
QWEN_PAGES = 8   # work-list pages looked at per site in the learning step (pages a template matches cost no qwen call)
BUDGET = 120   # seconds per page; right pages on gold v5 take at most 69.5 s, 95% under 44 s (6-OCT)

TOOLS_S = [t for t in TOOLS if t["function"]["name"] in ("find_text", "view")] + [title_heads.TOOL] + [
    _fn("enclosing", "The boxes holding an element, from it up to the page body: tag, classes, size, number of list "
        "items and the headings inside each box.", {"element": {"type": "string"}}, ["element"]),
    _fn("lines_of", "Every text line inside a box, in page order.",
        {"element": {"type": "string"}, "part": {"type": "integer"}}, ["element"]),
    _fn("answer", "Give the final answer for this page.", {
        "element": {"type": "string", "description": "the box holding the whole ingredient list, all groups"},
        "ingredient_lines": {"type": "array", "items": {"type": "string"},
                             "description": "line ids from lines_of (e512, e512.2, or e512+e513 for one line split in "
                                            "two elements) of every ingredient line, in page order"},
        "complete": {"type": "boolean"},
        **{f: {"type": "string", "description": f"element id (e.g. e88) of the smallest element printing the {f.replace('_', ' ')}"
                                               ", or empty if the page does not print it"} for f in FIELDS}},
        ["element", "ingredient_lines", "complete", *FIELDS])]
FIELD_TEXT = (ROOT / "phase4" / "prompts" / "field_text.md").read_text().rstrip("\n")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def flag_key(s: str) -> str:
    """Comparison with join.db only (values keep the page's text): case, spaces, spaces around "/" ("1 / 2" in join.db,
    "1/2" on the page, nutrition.gov) and invisible characters ignored."""
    s = re.sub(r"[\u200b-\u200d\u2060\ufeff]", "", s or "")
    return re.sub(r"\s*/\s*", "/", norm(s)).lower()


def text_of(el) -> str:
    return BULLET.sub("", norm(_line_text(el)))


def sig(el) -> dict:
    p = el.getparent()
    return {"tag": el.tag, "cls": (el.get("class") or "").strip(),
            "ptag": p.tag if p is not None else "", "pcls": ((p.get("class") or "").strip() if p is not None else "")}


def sig_hits(page: Page, s: dict) -> list:
    """Every element equal to the signature (tag and class of the element and of its parent)."""
    hits = []
    for e in page.els:
        if e.tag == s["tag"] and (e.get("class") or "").strip() == s["cls"]:
            p = e.getparent()
            if p is not None and p.tag == s["ptag"] and (p.get("class") or "").strip() == s["pcls"]:
                hits.append(e)
    return hits


def find_sig(page: Page, s: dict):
    """The one element matching the signature; None when none or several match. Plan §4.1: the applier does not
    choose between matching elements (task T-1.3; before, stored join.db lines picked one of several,
    smittenkitchen.com). A page where several match gets no value and stays for qwen / the backlog."""
    hits = sig_hits(page, s)
    return hits[0] if len(hits) == 1 else None


def field_text(f: str, el) -> str:
    """A field's text as printed. The title is read as the gold exam reads it (`title_heads.title_text`: the document
    `<title>` with entities decoded and the site name cut off), task T-1.3."""
    return title_heads.title_text(el) if f == "recipe_name" else text_of(el)


def line_key(page: Page, lid: str) -> str:
    """The signature (`sig`) of the element printing line `lid`, as stored in `line_sigs`."""
    return json.dumps(sig(page.els[page._el(lid.split(".")[0])]), sort_keys=True)


def part_keys(page: Page, lids: list[str]) -> list[str]:
    """Per line id, in order: `=` when it is another line of the element of the line before it (`e405.2` after
    `e405.1`, a `<br>` inside one element), else its `line_key`. Run 75 apple-fritters page: one Description split by
    `<br>` after its Amount; keyed by element only, that row and an Amount+Description row followed by a Description
    alone read the same."""
    out, prev = [], None
    for lid in lids:
        el = lid.split(".")[0]
        out.append("=" if el == prev else line_key(page, lid))
        prev = el
    return out


def row_sig(page: Page, ids: list[str]) -> list[list[str]] | None:
    """T-1.3 (run 75): the row shapes of qwen's lines, each the `part_keys` of its parts in order, when at least one line
    has several parts all in one parent element (`line_rows.one_parent`); else None and the template keeps the
    `join_rows` reading (templates accepted before have no `row_sig` and keep it too)."""
    multi = [x.split("+") for x in ids if "+" in x]
    if not multi or not all(one_parent(page, m) for m in multi):
        return None
    keys = iter(part_keys(page, [p for x in ids for p in x.split("+")]))
    return [list(s) for s in sorted({tuple(next(keys) for _p in x.split("+")) for x in ids})]


def group_of(page: Page, h, held: set) -> set | None:
    """T-1.3 Test 2 (runs 59/61): ids of the elements in heading h's group: h's following siblings up to the next
    sibling with h's tag and class, or to the end of h's parent, and everything inside them. A heading nested in a
    wrapper has an empty group. None when a line inside the group is not in `held` (the template's lines): a heading
    of another tag or class, a wrapped heading or a note ends no group, so the group is refused rather than run
    past it, and the lines after it are never left out."""
    out = set()
    for s in h.itersiblings():
        if not isinstance(s.tag, str):
            continue
        if s.tag == h.tag and (s.get("class") or "").strip() == (h.get("class") or "").strip():
            break
        out |= {id(d) for d in s.iter()}
    if any(l not in held and id(page.els[page._el(l.split(".")[0])]) in out for l in page.line_text):
        return None
    return out


def heading_hits(page: Page, b, ex: dict) -> list:
    """The elements inside box element b with the excluded heading's signature (`sig`) and text (`text_of`)."""
    inside = {id(d) for d in b.iter()}
    return [e for e in sig_hits(page, ex["sig"]) if id(e) in inside and text_of(e) == ex["text"]]


def drop_excluded(page: Page, b, picked: list[str], exclude: list[dict]) -> tuple[list[str] | None, str]:
    """T-1.3 Test 2: `picked` (the template's lines in box element b) less the lines inside each excluded heading's
    group (`group_of`). A heading absent from the box leaves out nothing. (None, why) when one matches several
    elements (the applier does not choose, plan §4.1) or its group holds a line that is not one of `picked`."""
    gone, held = set(), set(picked)
    for ex in exclude:
        hs = heading_hits(page, b, ex)
        if len(hs) > 1:
            return None, "an excluded heading matches several elements in the box"
        g = group_of(page, hs[0], held) if hs else set()
        if g is None:
            return None, "an excluded heading's group holds a line that is not a template line"
        gone |= g
    return [l for l in picked if id(page.els[page._el(l.split(".")[0])]) not in gone], ""


def exclusions(page: Page, box: int, refs: list, ids: list[str], line_sigs: list[str]) -> tuple[list | None, str]:
    """T-1.3 Test 2: qwen's `exclude_headings` as one `{sig, text}` per heading, or (None, why) for the first heading
    that cannot be used: not a line element inside the box, one of qwen's lines, no text, its signature and text on
    several elements of the box, a line in its group (`group_of`) that is not a template line, no template line in
    its group, or a line qwen gave in it. Python uses only the headings qwen names; it looks for none itself."""
    b = page.els[box]
    inside = {id(d) for d in b.iter()}
    mine = {page._el(p.split(".")[0]) for x in ids for p in x.split("+")}
    lines = box_lines(page, b, {"line_sigs": line_sigs})
    held = set(lines)
    out = []
    for r in refs:
        r = str(r).strip()
        i = page._el(r)
        if i is None or id(page.els[i]) not in inside or not any(l.split(".")[0] == f"e{i}" for l in page.line_text):
            return None, f"heading {r}: not a line element inside the box"
        if i in mine:
            return None, f"heading {r}: one of qwen's lines"
        h = page.els[i]
        ex = {"sig": sig(h), "text": text_of(h)}
        if not ex["text"]:
            return None, f"heading {r}: no text"
        if len(heading_hits(page, b, ex)) > 1:
            return None, f"heading {r}: several elements in the box have its signature and text"
        g = group_of(page, h, held)
        if g is None:
            return None, f"heading {r}: a line in its group is not a template line"
        if not any(id(page.els[page._el(l.split(".")[0])]) in g for l in lines):
            return None, f"heading {r}: no line of the template's line elements after it"
        if any(id(page.els[k]) in g for k in mine):
            return None, f"heading {r}: a line qwen gave is after it"
        out.append(ex)
    return out, ""


def ing_tpl(r: dict) -> dict:
    """The ingredient part of a reading or template: box, line_sigs, row_sig and exclude when present."""
    return {k: r[k] for k in ("box", "line_sigs", "row_sig", "exclude") if k in r}


# ---------- qwen reading one page ----------

# without --fields qwen still answers the title with the box, in the same reading (task T-1.2)
TOOLS_I = TOOLS_S[:-1] + [_fn("answer", "Give the final answer for this page.", {
    **{k: v for k, v in TOOLS_S[-1]["function"]["parameters"]["properties"].items() if k not in FIELDS},
    "recipe_name": title_heads.ANSWER,
    "exclude_headings": {"type": "array", "items": {"type": "string"},
                         "description": "element ids of headings inside the box whose following lines you left out "
                                        "(optional)"}}, ["element", "ingredient_lines", "complete", "recipe_name"])]
WITH_FIELDS = False   # --fields: qwen also finds the other fields (slower: 27-32 calls a page in the 6-OCT test)
TITLE = ("recipe_name",)


def qwen_read(raw: bytes, url: str, jl: list[str], system: str) -> dict:
    page = Page(raw)
    valid = [x for x in jl if not line_check(x)]
    numbered = "\n".join(f"{i}. {x}" for i, x in enumerate(valid[:MAX_SHOWN], 1)) or "(none)"
    t = llm.tool_loop(MODEL, system, f"Page: {url}\nStored lines:\n{numbered}", TOOLS_S if WITH_FIELDS else TOOLS_I,
                      page.run, max_seconds=BUDGET, check=lambda a, calls: own_page_check(raw, a, calls))
    a = t.get("answer") or {}
    out = {"stop": t["stop"], "seconds": round(t["seconds"], 1), "calls": len(t.get("calls") or []),
           **{k: t[k] for k in ("checks", "rejected") if t.get(k)}, **answer_lines(page, a, t.get("calls"))}
    if "ingredients" not in out:
        # T-1.3 Test 4 (Grok review): the first rejected answer that converts is kept as `first_reading`, labelled
        # apart from `ingredients` and `box`, so `write` and `learn_site.own` never take it as an accepted reading
        first = next((r for r in (answer_lines(Page(raw), x, t.get("calls")) for x in t.get("rejected") or [])
                      if r.get("ingredients")), None)
        if first:
            out["first_reading"] = first
    a = a or (t.get("rejected") or [{}])[-1]     # T-1.3 Test 4: the title of a rejected answer is read on its own
    for f in FIELDS:
        if f == "recipe_name":      # T-1.2: as the gold exam reads it (a box answer is read as its first heading)
            i, t = title_heads.read_title(page, str(a.get(f) or "").strip())
        else:
            i = page._el(a.get(f) or "") if a.get(f) else None
            i = i if i is not None and any(re.search(rf"\be{i}\b", s) for s in page.seen) else None
            t = text_of(page.els[i]) if i is not None else None
        if i is not None:
            out[f] = t or ""        # T-1.3: the title text read_title gives, as in the gold exam
            out[f + "_sig"] = sig(page.els[i])
    return out


def answer_lines(page: Page, a: dict, calls) -> dict:
    """qwen's answer `a` converted on `page`: ingredients, box, line_sigs, row_sig, and exclude or exclude_refused; {}
    without a box holding its lines or without `complete`. T-1.3 Test 4: shared by `qwen_read` and `own_page_check`."""
    out = {}
    box = box_holding_lines(page, a.get("element", ""), a.get("ingredient_lines"), calls)
    if box is not None and a.get("complete"):
        page.lines_of(f"e{box}")
        for k in range(1, 6):
            page.lines_of(f"e{box}", k)
        inside = {id(d) for d in page.els[box].iter()}

        def ok(x):
            b = page._el(x.split(".")[0])
            return x in page.line_text and b is not None and id(page.els[b]) in inside
        ids = [str(x).strip() for x in a.get("ingredient_lines") or []]
        ids = repeated_lines(page, box, [x for x in ids if all(ok(p) for p in x.split("+"))])
        ids = join_rows(page, ids)
        out["ingredients"] = [" ".join(page.line_text[p] for p in x.split("+")) for x in ids]
        out["box"] = sig(page.els[box])
        out["line_sigs"] = sorted({line_key(page, p) for x in ids for p in x.split("+")})
        rows = row_sig(page, ids)
        if rows:
            out["row_sig"] = rows
        refs = a.get("exclude_headings") or []
        if refs:
            ex, why = exclusions(page, box, refs, ids, out["line_sigs"])
            if ex is None:
                out["exclude_refused"] = why
            else:
                out["exclude"] = ex
    return out


def own_page_check(raw: bytes, a: dict, calls) -> str | None:
    """T-1.3 Test 4: the `check` `qwen_read` gives `llm.tool_loop`. None when answer `a` gives no lines, or when the
    template built from it gives exactly its lines on this page (as `learn_site.own` checks later); else the mismatch
    as printed line texts only, no element ids, classes or selectors. Converted on a new `Page`: qwen's is unchanged."""
    r = answer_lines(Page(raw), a, calls)
    if not r.get("ingredients"):
        return None
    got = apply_template(raw, ing_tpl(r)).get("ingredients") or []
    if same_list(got, r["ingredients"]):
        return None
    mine, theirs = {norm(x) for x in r["ingredients"]}, {norm(x) for x in got}
    adds = [x for x in got if norm(x) not in mine]
    lacks = [x for x in r["ingredients"] if norm(x) not in theirs]

    def show(xs):
        return "; ".join(x[:120] for x in xs[:20]) or "none"
    return (f"Not accepted: the template built from your answer gives {len(got)} lines on this page; your answer has "
            f"{len(r['ingredients'])}. Lines the template adds: {show(adds)}. Lines it lacks: {show(lacks)}. "
            f"Use the tools again and answer.")


# ---------- template applied by script ----------

def box_lines(page: Page, b, tpl: dict) -> list[str]:
    """The line ids inside box element b whose element signature is one of the template's `line_sigs`, page order."""
    bi = page.idx[id(b)]
    page.lines_of(f"e{bi}")
    for k in range(1, 6):
        page.lines_of(f"e{bi}", k)
    want = {json.dumps(s, sort_keys=True) for s in (json.loads(x) for x in tpl["line_sigs"])}
    inside = {id(d) for d in b.iter()}
    lines = []
    for lid, txt in page.line_text.items():
        k = page._el(lid.split(".")[0])
        if k is None:
            continue
        e = page.els[k]
        if id(e) in inside and json.dumps(sig(e), sort_keys=True) in want:
            lines.append((tuple(int(n) for n in lid.lstrip("e").split(".")), lid))
    return [lid for _, lid in sorted(lines)]


def apply_template(raw: bytes, tpl: dict) -> dict:
    """A template with `row_sig` groups its lines into qwen's row shapes (`line_rows.rows_by_shape`) and gives no lines
    when they split in no way or several; one without it joins split rows with `join_rows`, as before T-1.3 run 75. A
    template with `exclude` first leaves out the lines of each excluded heading's group (`drop_excluded`) and gives no
    lines when an excluded heading matches several elements in the box."""
    page = Page(raw)
    out = {}
    if "box" in tpl:
        b = find_sig(page, tpl["box"])
        if b is not None:
            picked = box_lines(page, b, tpl)
            if tpl.get("exclude"):
                picked = drop_excluded(page, b, picked, tpl["exclude"])[0]
            if picked is None:
                ids = None
            elif tpl.get("row_sig"):
                ids = rows_by_shape(page, picked, part_keys(page, picked), tpl["row_sig"])
            else:
                ids = join_rows(page, picked)
            if ids is not None:
                out["ingredients"] = [" ".join(page.line_text[p] for p in x.split("+")) for x in ids]
    for f in FIELDS:
        if f + "_sig" in tpl:
            e = find_sig(page, tpl[f + "_sig"])
            out[f] = field_text(f, e) if e is not None else None
    return out


def matches(tpl: dict, got: dict) -> bool:
    """A template matches a page when its box holds at least one of its lines (a template with no box: when one of its
    fields is found). A box found with none of its lines is another layout."""
    return bool(got.get("ingredients")) if "box" in tpl else any(got.get(f) for f in FIELDS)


def apply_templates(raw: bytes, tpls: list[dict]) -> tuple[str | None, dict]:
    """(template id, reading) of the first stored template that matches the page; (None, {}) when none does: the page
    is left for qwen / the backlog."""
    for t in tpls:
        got = apply_template(raw, t)
        if matches(t, got):
            return t.get("id"), got
    return None, {}


def why_unmatched(raw: bytes, tpls: list[dict]) -> str:
    """Why no template matched the page, per template: box absent, several boxes (none chosen), or a box with none of
    the template's lines (another layout)."""
    page = Page(raw)
    out = []
    for t in tpls:
        if "box" not in t:
            out.append(f"{t.get('id')}: no field found")
            continue
        hits = sig_hits(page, t["box"])
        n = len(hits)
        ex_why = (drop_excluded(page, hits[0], box_lines(page, hits[0], t), t["exclude"])[1]
                  if n == 1 and t.get("exclude") else "")
        out.append(f"{t.get('id')}: " + ("box absent" if n == 0 else f"box matches {n} elements, none chosen" if n > 1
                                         else ex_why if ex_why
                                         else "its lines split into its row shapes in no way or several"
                                         if t.get("row_sig") and box_lines(page, hits[0], t)
                                         else "box holds none of its lines"))
    return "; ".join(out) or "no template"


QWEN_NO_LINES, NO_MATCH, APPLY_ERROR, NOT_READ = "qwen gave no lines", "no template matched", "apply error", "not read"
COUNTS = ("qwen_written", "qwen_no_lines", "template_applied", "template_unmatched", "template_errors", "not_read")


def account(pages: list[tuple], reads: list[tuple], rows: list[dict], not_read_why: str) -> tuple[dict, list[dict]]:
    """Task T-1.3: every work-list page of the site once, by what happened to it. pages: (url, store, ...); reads: the
    qwen reads (url, store, raw, reading, path); rows: the apply rows (`apply_site`); not_read_why: the reason for a
    page neither read by qwen nor applied (no accepted template, or too few pages for the check).

    Returns ({qwen_written, qwen_no_lines, template_applied, template_unmatched, template_errors, not_read,
    left_reasons (top 10)}, one backlog entry per page left without an ingredient value). The written counts are the
    pages `write` writes an ingredient value for."""
    c = Counter()
    left, seen = [], set()
    for u, st, _raw, r, _p in reads:
        seen.add((u, st))
        if r.get("ingredients"):
            c["qwen_written"] += 1
        else:
            left.append({"url": u, "store": st, "kind": QWEN_NO_LINES,
                         "why": f"qwen stop {r.get('stop')}" + ("" if "box" in r else ", no box")})
    for r in rows:
        seen.add((r["url"], r["store"]))
        if (r.get("values") or {}).get("ingredients"):
            c["template_applied"] += 1
        elif "error" in r:
            left.append({"url": r["url"], "store": r["store"], "kind": APPLY_ERROR, "why": r["error"]})
        else:
            left.append({"url": r["url"], "store": r["store"], "kind": NO_MATCH,
                         "why": r.get("unmatched") or "template gave no lines"})
    for p in pages:
        if (p[0], p[1]) not in seen:
            left.append({"url": p[0], "store": p[1], "kind": NOT_READ, "why": not_read_why})
    kinds = Counter(e["kind"] for e in left)
    counts = {"qwen_written": c["qwen_written"], "qwen_no_lines": kinds[QWEN_NO_LINES],
              "template_applied": c["template_applied"], "template_unmatched": kinds[NO_MATCH],
              "template_errors": kinds[APPLY_ERROR], "not_read": kinds[NOT_READ],
              "left_reasons": dict(Counter(f"{e['kind']}: {e['why']}" for e in left).most_common(10))}
    return counts, left


def apply_site(domain: str, tpls: list[dict], pages: list[tuple[str, str, str, list[str]]]) -> list[dict]:
    """One row per page: `template` the id that read it, or None with `unmatched` (why) or `error`."""
    rows = []
    for url, store, path, jl in pages:
        try:
            raw = gzip.open(mirror_dir() / path).read()
            tid, got = apply_templates(raw, tpls)
            row = {"url": url, "store": store, "values": got, "join": jl, "template": tid}
            if tid is None:
                row["unmatched"] = why_unmatched(raw, tpls)
        except Exception as e:  # noqa: BLE001 — one page's failure is recorded, the site continues
            row = {"url": url, "store": store, "error": f"{type(e).__name__}: {e}"}
        rows.append(row)
    return rows


# ---------- learning templates for one site ----------

def field_same(raw: bytes, sig: dict, f: str, reading: dict) -> bool:
    """Task T-1.3: the field element `sig` gives qwen's value for f on the page. Both values must be present: a page
    where qwen names no value, or the element is absent or matches several (`find_sig`), does not validate the pattern
    (before, an empty value equalled an empty value)."""
    got, want = norm(apply_template(raw, {f + "_sig": sig}).get(f)), norm(reading.get(f))
    return bool(got) and bool(want) and got == want


def template_entry(tid: str, c: tuple, hit: list[tuple]) -> dict:
    """A template from candidate read c: its box and line elements, and each field element that gave qwen's value on
    every page the template matched (`field_same`); `pages` are the pages that validated it."""
    r = c[3]
    t = {"id": tid, "from": c[0], **ing_tpl(r)}
    for f in FIELDS:
        if f + "_sig" in r and all(field_same(o[2], r[f + "_sig"], f, o[3]) for o in hit):
            t[f + "_sig"] = r[f + "_sig"]
    t["pages"] = [c[0]] + [o[0] for o in hit]
    return t


def next_id(templates: list[dict]) -> str:
    nums = [int(t["id"][1:]) for t in templates if re.fullmatch(r"t\d+", str(t.get("id") or ""))]
    return f"t{max(nums, default=0) + 1}"


def learn_fields(t: dict, mine: list[tuple], fields: tuple) -> tuple[dict, dict]:
    """Task T-1.3: the field patterns a kept earlier template lacks (the 198 templates accepted before task T-1.2 have no
    title pattern), learned from qwen's readings of the template's re-check pages `mine` (url, store, raw, reading,
    path) as `template_entry` learns them: the element qwen chose on one page is kept when it gives qwen's value on
    VALIDATE other pages. A signature that matches several elements on a page gives no value there (`find_sig`), so it
    is not learned. A pattern the template already has is kept unchanged.

    Returns (the template with the learned patterns, per field: result, reason and the pages used)."""
    out, notes = dict(t), {}
    for f in fields:
        if f + "_sig" in t:
            notes[f] = {"result": "kept", "reason": "pattern already in the template"}
            continue
        tried = [c for c in mine if f + "_sig" in c[3] and c[3].get(f)]
        best = (-1, 0)
        for c in tried:
            others = [o for o in mine if o is not c]
            same = sum(field_same(o[2], c[3][f + "_sig"], f, o[3]) for o in others)
            best = max(best, (same, len(others)))
            if len(others) >= VALIDATE and same == len(others):
                out[f + "_sig"] = c[3][f + "_sig"]
                notes[f] = {"result": "learned", "reason": f"the element qwen chose on {c[0]} gives qwen's {f} on "
                            f"{same} of {len(others)} other pages", "pages": [c[0]] + [o[0] for o in others]}
                break
        else:
            notes[f] = {"result": "not learned", "pages": [o[0] for o in mine], "reason":
                        f"qwen named no {f} element on the {len(mine)} pages read" if not tried else
                        f"{len(mine)} pages read; a pattern needs 1 + {VALIDATE}" if len(mine) < 1 + VALIDATE else
                        f"no element qwen chose gives qwen's {f} on all other pages (best {best[0]} of {best[1]})"}
    return out, notes


def read_costs(reads: list[tuple]) -> tuple[list[dict], float, int | None]:
    """T-1.3 Test5: what the site's qwen readings cost. One entry per (url, store): a page the re-check read and
    `learn_site` reused (`known`) is one reading, counted once. Returns (entries {url, store, stop, seconds, calls},
    total seconds, total calls). `calls`: the entries of `llm.tool_loop`'s call list for the reading, from
    `qwen_read` — every tool call qwen made, refused calls and replies without a tool call included, and a revised
    answer's calls in the same reading. Not model requests (one reply can hold several tool calls), not pages. A
    reading without an integer `calls` (saved before Test5) is unknown: its entry has None and the total is None."""
    seen, rows = set(), []
    for u, st, _raw, r, _p in reads:
        if (u, st) in seen:
            continue
        seen.add((u, st))
        n = r.get("calls")
        rows.append({"url": u, "store": st, "stop": r.get("stop"), "seconds": r.get("seconds"),
                     "calls": n if isinstance(n, int) and not isinstance(n, bool) else None})
    secs = round(sum(x["seconds"] or 0 for x in rows), 1)
    calls = None if any(x["calls"] is None for x in rows) else sum(x["calls"] for x in rows)
    return rows, secs, calls


def recheck(prior: list[dict], pages: list[tuple[str, str, str]], read, load, jl_of,
            fields: tuple = TITLE) -> tuple[list, list, list]:
    """Task T-1.3: a site's templates accepted in an earlier sites run, checked against qwen with the current examples.
    Per template, qwen reads the first VALIDATE work-list pages the template matches (work-list order). The template is
    kept when its lines equal qwen's on all VALIDATE pages; otherwise (a difference, or fewer than VALIDATE pages
    matched) it is dropped and the site relearns. A page qwen read for one template is not read again for another.
    A kept template lacking a pattern for one of `fields` (the title without --fields) gets one more matched page read
    by qwen, as a new template's 1 + VALIDATE pages, and the pattern is learned from those readings (`learn_fields`);
    that page's lines must equal qwen's too, or the template is relearned.

    Returns (kept templates, qwen reads (url, store, raw, reading, path), history: one entry per template)."""
    kept, reads, hist, done = [], [], [], {}
    for t in prior:
        checked, mine = [], []
        missing = [f for f in fields if f + "_sig" not in t]
        for u, st, p in pages:
            if len(checked) >= VALIDATE + (1 if missing and all(c["same"] for c in checked) else 0):
                break
            try:
                raw = load(p)
            except Exception:  # noqa: BLE001 — an unreadable page is not a check page
                continue
            got = apply_template(raw, t)
            if not matches(t, got):
                continue
            if u not in done:
                try:
                    r = read(raw, u, jl_of(u))
                except Exception as e:  # noqa: BLE001 — recorded as a failed check page
                    r = {"stop": f"error: {type(e).__name__}: {e}"[:200], "seconds": 0, "calls": 0}
                done[u] = r
                reads.append((u, st, raw, r, p))
            mine.append((u, st, raw, done[u], p))
            checked.append({"url": u, "same": same_list(got.get("ingredients"), done[u].get("ingredients")),
                            "qwen_lines": len(done[u].get("ingredients") or []),
                            "template_lines": len(got.get("ingredients") or [])})
        same = sum(c["same"] for c in checked)
        ok = len(checked) >= VALIDATE and same == len(checked)
        why = (f"template lines equal qwen's on {same} of {len(checked)} pages it matches" +
               ("" if len(checked) >= VALIDATE else f" (needs {VALIDATE} pages)"))
        h = {"id": t.get("id"), "box": t.get("box"), "result": "kept" if ok else "relearn", "reason": why,
             "pages": checked}
        if ok:
            t, h["fields"] = learn_fields(t, mine, fields)
            kept.append(t)
        hist.append(h)
    return kept, reads, hist


def as_best(t: dict) -> tuple:
    """A kept earlier template in the shape of a read tuple, for `learning.site_failures` / `site_outcome`."""
    return (t.get("from") or f"earlier template {t.get('id')}", "", b"",
            {k: v for k, v in t.items() if k in ("box", "line_sigs") or k.endswith("_sig")}, "")


LEARN_SEGMENTS = ("recipe", "recipes")
LEARN_STEMS = ("recipe-details",)


def recipe_path(url: str) -> bool:
    """A URL path segment (casefold) equals `recipe` or `recipes`, or its text before the first `.` equals
    `recipe-details`. A longer slug that contains `recipe` does not count; host and query are ignored."""
    segs = urllib.parse.urlsplit(url).path.casefold().split("/")
    return any(s in LEARN_SEGMENTS or s.split(".", 1)[0] in LEARN_STEMS for s in segs)


def learn_order(pages: list[tuple]) -> list[tuple]:
    """T-1.3: pages with a `recipe_path` first, then the others; work-list order kept within each group. Runs 43-44
    (foodnetwork.com, bbcgoodfood.com) spent the learning pages on guides and articles while /recipes/ pages of the
    work list were never read. Run 47: a substring match put /howto/guide/…-recipe-ideas slugs ahead of /recipes/."""
    return sorted(pages, key=lambda pg: not recipe_path(pg[0]))


OWN_PAGE_WHY = {"differed": "on its own page the template's lines differ from qwen's lines: its line elements also "
                            "hold box lines qwen left out, or miss lines qwen gave",
                "no lines": "on its own page the template gives no lines"}


def operational_error(r: dict) -> bool:
    """T-1.3 Test3: a reading whose stop is not `answer` — time budget, request failed, no tool call, loop, a raised
    `error:`, and the Test4 `check failed` / `check error` (the answer qwen gave failed or broke its own-page check, so
    no accepted reading came back). Stop `answer` is a completed reading, with or without accepted ingredients
    (run 60 sallysbakingaddiction.com: three answers with no box, then the recipe page was never read)."""
    return r.get("stop") != "answer"


def learn_site(pages: list[tuple[str, str, str]], read, load, jl_of, templates: list[dict] | None = None,
               known: dict | None = None) -> tuple[list, list[dict], list, list[dict]]:
    """The learning step for one site. pages: (url, store, mirror path), work-list order. read(raw, url, jl) -> qwen's
    reading; load(path) -> the page's bytes; jl_of(url) -> the page's join.db lines. templates: kept earlier
    templates (task T-1.3 re-check); new ones are appended after them. known: url -> a qwen reading already made
    (the re-check), used instead of a second qwen call.

    The first QWEN_PAGES pages in `learn_order` are looked at. A page a template already matches is left for apply, with no qwen call.
    qwen reads every other page; each page it gives a box on is a candidate. A candidate is accepted when it gives
    exactly qwen's lines on its own page and on VALIDATE other uncovered pages it matches, and differs on none; it is
    appended and the pages it matches are covered. The own page is not one of the VALIDATE. 3 `operational_error`
    readings in a row end the site; a reading with stop `answer` ends the run of errors, with or without ingredients.

    Returns (reads, the new templates, the reads they came from, candidates kept but not accepted)."""
    reads, good, bests, covered, fails = [], [], [], set(), 0
    start = list(templates or [])
    templates = []
    known = known or {}

    def own(c):
        """The candidate's template on its own page: same (qwen's lines), differed, or no lines. Run 51 diagnosis:
        scoring on the other pages alone accepted a template that adds lines qwen left out on its own page."""
        got = apply_template(c[2], ing_tpl(c[3])).get("ingredients")
        return "no lines" if not got else "same" if same_list(got, c[3]["ingredients"]) else "differed"

    def score(c, pool):
        tc = ing_tpl(c[3])
        hit, bad = [], 0
        for o in pool:
            if o is c:
                continue
            got = apply_template(o[2], tc).get("ingredients")
            if not got:
                continue
            if same_list(got, o[3]["ingredients"]):
                hit.append(o)
            else:
                bad += 1
        return hit, bad

    for u, st, p in learn_order(pages)[:QWEN_PAGES]:
        if fails >= 3:
            break
        try:
            raw = load(p)
            if start + templates and apply_templates(raw, start + templates)[0]:
                continue
            r = known[u] if u in known else read(raw, u, jl_of(u))
        except Exception as e:  # noqa: BLE001 — one page's failure is recorded, the run continues
            r = {"stop": f"error: {type(e).__name__}: {e}"[:200], "seconds": 0, "calls": 0}
            raw = b""
        reads.append((u, st, raw, r, p))
        if "box" in r and r.get("ingredients"):
            good.append(reads[-1])
        fails = fails + 1 if operational_error(r) else 0
        while True:
            pool = [o for o in good if id(o) not in covered]
            ok = []
            for c in pool:
                hit, bad = score(c, pool)
                if len(hit) >= VALIDATE and bad == 0 and own(c) == "same":
                    ok.append((len(hit), c, hit))
            if not ok:
                break
            _n, c, hit = max(ok, key=lambda x: x[0])
            templates.append(template_entry(next_id(start + templates), c, hit))
            bests.append(c)
            covered |= {id(c)} | {id(o) for o in hit}
    pool = [o for o in good if id(o) not in covered]
    candidates = []
    for c in pool:
        hit, bad = score(c, pool)
        mine = own(c)
        candidates.append({"from": c[0], **ing_tpl(c[3]), "matched": len(hit),
                           "differed": bad, "own_page": mine, "pages": [c[0]] + [o[0] for o in hit],
                           **({"exclude_refused": c[3]["exclude_refused"]} if "exclude_refused" in c[3] else {}),
                           **({} if mine == "same" else {"own_page_reason": OWN_PAGE_WHY[mine]})})
    return reads, templates, bests, candidates


# ---------- the run ----------

def same_list(a, b) -> bool:
    return [norm(x) for x in a or []] == [norm(x) for x in b or []]


def db_name(path: pathlib.Path) -> str:
    path = path.resolve()
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def open_out_db(path: pathlib.Path) -> sqlite3.Connection:
    """The output database. Another file gets `field_value` with phase4.db's schema, read from phase4.db read-only."""
    db = sqlite3.connect(str(path), timeout=300)
    if path.resolve() != DB.resolve():
        src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        for (sql,) in src.execute("SELECT sql FROM sqlite_master WHERE tbl_name = 'field_value' AND sql IS NOT NULL "
                                  "ORDER BY type DESC"):
            db.execute(sql.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ", 1)
                       .replace("CREATE INDEX ", "CREATE INDEX IF NOT EXISTS ", 1))
        src.close()
        db.commit()
    return db


def site_records(db: str) -> list[dict]:
    """sites.jsonl records written for this output database (records before task 0.7 carry none: phase4.db)."""
    if not (REP / "sites.jsonl").exists():
        return []
    recs = [json.loads(l) for l in open(REP / "sites.jsonl") if l.strip()]
    return [r for r in recs if r.get("db", db_name(DB)) == db]


def not_rejected(sites: list[str], path: pathlib.Path = reject_domains.LIST) -> list[str]:
    """Sites not on the PO's rejected list (`input/rejected-domains.csv`, any status), matched on the exact host,
    `www.` and subdomains as `common.reject_domains` matches them. pantryvault.com is always skipped (PO 8-OCT):
    the pages stay; the domain is not a queue stop and is not deleted here."""
    rejected = reject_domains.rejected_domains(path)
    return [s for s in sites if not working_set.domain_dropped(s, rejected)]


SCOPE = "phase1-T-1.3"      # records written from the approved work list (task T-1.3); earlier records carry none


def current_records(recs: list[dict]) -> list[dict]:
    """The latest record of this work list (`scope` = SCOPE) per seed, in first-seen order. sites.jsonl is append-only:
    an earlier record of the same seed and the records of earlier sites runs are history, not counted here."""
    out = {}
    for r in recs:
        if r.get("scope") == SCOPE:
            out[r.get("seed") or r["domain"]] = r
    return list(out.values())


def prior_templates(recs: list[dict], domain: str) -> list[dict]:
    """The templates of the site's last record from an earlier sites run (no `scope`), any output database."""
    last = [r for r in recs if r.get("domain") == domain and not r.get("scope") and learning.templates_of(r)]
    return learning.templates_of(last[-1]) if last else []


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sites", type=int, default=200)
    ap.add_argument("--only", default="", help="one site: a seed entry or domain, or any host")
    ap.add_argument("--select", choices=("seeds", "all"), default="seeds",
                    help="seeds: the PO's seed list in file order (path scope kept); all: the seeds, then the other "
                         "sites by eligible pages, most first")
    ap.add_argument("--fields", action="store_true")
    ap.add_argument("--out-db", default="", help="write field_value here instead of state/phase4.db")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many sites have a record")
    a = ap.parse_args()
    global WITH_FIELDS
    WITH_FIELDS = a.fields
    REP.mkdir(parents=True, exist_ok=True)
    out_db = (ROOT / a.out_db) if a.out_db and not pathlib.Path(a.out_db).is_absolute() else pathlib.Path(a.out_db or DB)
    trial = out_db.resolve() != DB.resolve()
    dbn = db_name(out_db)
    run = learning.run_id()
    rdir = learning.run_dir(run)
    csv_dir = rdir / "sites" if trial else REP
    csv_dir.mkdir(parents=True, exist_ok=True)
    summary_path = rdir / "SITES.md" if trial else ROOT / "reports" / "phase4" / "SITES-OVERNIGHT.md"
    learning.ensure_register()
    written = []
    system = QWEN_SYSTEM + ("\n\nAnswer format for a line split across two elements: e<N>+e<M>.\n\nWorked examples "
                            "(real pages, the boxes as lines_of shows them, and the right answers):\n\n" + render()[0]) \
        + (FIELD_TEXT if a.fields else "")
    # T-1.3: the approved work list (working_set.Scope: funnel state unprocessed or a sites-run pile, saved page in the
    # mirror), seeds first in the PO's order; the run-2 TSV is no longer read
    scope = working_set.Scope()
    rejected = reject_domains.rejected_domains()
    seeds = working_set.load_seeds()
    if a.only and not any(a.only in (s.entry, s.domain) for s in seeds):
        seeds = [working_set.Seed(a.only, a.only.lower(), "")]
    chosen = working_set.select(scope, seeds, only=a.only, rejected=rejected, skip=SKIP_SITES)
    if a.select == "all" and not a.only:
        chosen += working_set.other_sites(scope, seeds, rejected, SKIP_SITES)
    recs_all = [json.loads(l) for l in open(REP / "sites.jsonl") if l.strip()] if (REP / "sites.jsonl").exists() else []
    # a site counts as done only for a record of this work list on this database; an earlier record does not skip it
    done_sites = {r.get("seed") or r["domain"] for r in site_records(dbn) if r.get("scope") == SCOPE}
    j = sqlite3.connect(f"file:{cfg()['join_db']}?mode=ro", uri=True)
    db = open_out_db(out_db)
    pool = ProcessPoolExecutor(6)
    pending = []
    passed = sum(1 for r in current_records(site_records(dbn)) if r.get("ingredients_accepted"))
    started = datetime.datetime.now()
    backlog = rdir / "backlog.jsonl"
    backlog.touch()

    def jl_of(u):
        r = j.execute("SELECT rgd_ingredients, srp_ingredients_orig FROM recipe WHERE url = ?", (u,)).fetchone()
        return join_lines(*r) if r else []

    def write(domain, rows, source):
        # another program reading phase4.db can hold the lock past the 300 s timeout (stopped the run 7-OCT 09:47):
        # roll back and retry the whole site's write, 20 times 30 s apart
        import time
        for attempt in range(20):
            try:
                return _write(domain, rows, source)
            except sqlite3.OperationalError as e:
                if "locked" not in str(e) or attempt == 19:
                    raise
                db.rollback()
                time.sleep(30)

    def _write(domain, rows, source):
        """Writes the rows' values; returns the number of pages with an ingredient value written."""
        now = datetime.datetime.now().isoformat(timespec="seconds")
        n = 0
        with open(csv_dir / f"{domain}.csv", "a", newline="") as fh:
            w = csv.writer(fh)
            for r in rows:
                v = r.get("values") or {}
                n += bool(v.get("ingredients"))
                for f in ("ingredients",) + FIELDS:
                    if not v.get(f):
                        continue
                    flag = ""
                    if f == "ingredients":
                        js = {flag_key(x) for x in r.get("join") or [] if not line_check(x)}
                        flag = "" if js == {flag_key(x) for x in v[f]} else "join.db differs"
                    status = source + (f", {flag}" if flag else "")
                    val = json.dumps(v[f], ensure_ascii=False)
                    db.execute("INSERT OR REPLACE INTO field_value (url, store, domain, field, rule_id, value, cited, fails, "
                               "status, rules_version, at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                               (r["url"], r["store"], domain, f, f"{RV}:{source}", val, "", "[]", status, RV, now))
                    w.writerow([r["url"], f, val, status])
        db.commit()
        return n

    def collect(block=False):
        """Writes each finished apply, then finishes the site (T-1.3: the counts are actual writes, not the pages
        scheduled)."""
        for item in list(pending):
            fut, domain, rec, reads, bests, fails_, pages_ = item
            if not (block or fut.done()):
                continue
            rows = fut.result()
            write(domain, rows, "template")
            pending.remove(item)
            finish(rec, pages_, reads, rows, bests, fails_, "no accepted template matched before apply")

    def finish(rec, pages_, reads, rows, bests, fails_, not_read_why):
        """T-1.3: every work-list page counted once (qwen written / no lines, template written / unmatched / error,
        not read) and every page left without an ingredient value in backlog.jsonl with its reason; then the record."""
        counts, left = account(pages_, reads, rows, not_read_why)
        rec.update(counts)
        with open(backlog, "a") as fh:
            for e in left:
                fh.write(json.dumps({"domain": rec["domain"], "seed": rec.get("seed"), **e}, ensure_ascii=False) + "\n")
        record(rec, reads, bests, fails_)

    def record(rec, reads, best, fails_):
        """The site's outcome and reason, its qwen-notes section and failures, then its sites.jsonl record."""
        rec["outcome"], rec["reason"] = learning.site_outcome(rec["pages"], 1 + VALIDATE, reads, best,
                                                              rec.get("ingredients_accepted", False), fails_, VALIDATE)
        rec.update(db=dbn, run=run)
        rec["notes"] = db_name(learning.write_notes(rec["domain"], run, rec, reads, fails_))
        learning.write_failures(rdir / "failures.jsonl", fails_)
        with open(REP / "sites.jsonl", "a") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        written.append(rec)

    def load(p):
        return gzip.open(mirror_dir() / p).read()

    def qread(raw, u, jl):
        return qwen_read(raw, u, jl, system)

    for seed, scoped in chosen:
        if passed >= a.sites or (a.limit and len(written) + len(pending) >= a.limit):
            break
        d = seed.domain
        if seed.entry in done_sites:
            continue
        pages = [(p.url, p.store, p.object_path) for p in scoped]
        now = datetime.datetime.now().isoformat(timespec="seconds")
        rec = {"domain": d, "seed": seed.entry, "path_scope": seed.url_prefix, "scope": SCOPE, "pages": len(pages),
               "at": now}
        if len(pages) < 1 + VALIDATE:
            rec.update(qwen_pages=0, qwen_seconds=0, qwen_calls=0, qwen_reads=[], ingredients_accepted=False, fields_accepted=[], templates=[], candidates=[])
            finish(rec, pages, [], [], None, [], f"{len(pages)} work-list pages; a template check needs {1 + VALIDATE}")
            continue
        # T-1.3: templates accepted in an earlier sites run are checked against qwen first; kept on a pass
        prior = prior_templates(recs_all, d)
        kept, rreads, hist = recheck(prior, pages, qread, load, jl_of, FIELDS if a.fields else TITLE) if prior \
            else ([], [], [])
        if prior:
            rec["recheck"] = {"before": prior, "kept": [t.get("id") for t in kept], "templates": hist}
        # sites mix layouts (epicurious.com: recipe card and article pages): every layout qwen reads VALIDATE + 1
        # pages of becomes its own template (learn_site)
        lreads, new, new_bests, candidates = learn_site(pages, qread, load, jl_of, templates=kept,
                                                        known={u: r for u, _s, _raw, r, _p in rreads})
        seen_u = {x[0] for x in lreads}
        reads = lreads + [x for x in rreads if x[0] not in seen_u]
        templates, bests = kept + new, [as_best(t) for t in kept] + new_bests
        costs, secs, calls = read_costs(reads)
        rec.update(qwen_seconds=secs, qwen_calls=calls, qwen_reads=costs, qwen_pages=len(reads),
                   ingredients_accepted=bool(templates),
                   fields_accepted=[f for f in FIELDS if any(f + "_sig" in t for t in templates)])
        # the pages qwen read are recorded with qwen's own values
        write(d, [{"url": u, "store": st, "values": {k: r[k] for k in ("ingredients",) + FIELDS if r.get(k)},
                   "join": jl_of(u)} for u, st, _raw, r, _p in reads], "qwen")
        rec["templates"] = templates
        rec["candidates"] = candidates
        if rec["ingredients_accepted"]:
            passed += 1
        fails_ = learning.site_failures(run, d, reads, bests, lambda raw, t, u: apply_template(raw, t),
                                        same_list, VALIDATE, FIELDS if a.fields else TITLE, cands=candidates)
        if templates:
            seen = {(u, st) for u, st, _raw, _r, _p in reads}
            rest = [(u, st, p, jl_of(u)) for u, st, p in pages if (u, st) not in seen]
            rec["template_scheduled"] = len(rest)
            pending.append((pool.submit(apply_site, d, templates, rest), d, rec, reads, bests, fails_, pages))
        else:
            finish(rec, pages, reads, [], bests, fails_, "no accepted ingredient template for the site")
        collect()
        summary(started, dbn, summary_path)
    collect(block=True)
    pool.shutdown()
    summary(started, dbn, summary_path, final=True)
    cand = learning.write_candidates(rdir, run)
    (rdir / "failures.jsonl").touch()
    outputs = {"run_dir": db_name(rdir), "failures": db_name(rdir / "failures.jsonl"), "candidates": db_name(cand),
               "register": db_name(learning.REGISTER), "sites_jsonl": db_name(REP / "sites.jsonl"),
               "summary": db_name(summary_path), "db": dbn, "notes": [r["notes"] for r in written],
               "backlog": db_name(backlog),
               "sites": {r.get("seed") or r["domain"]: {
                   "outcome": r["outcome"], "reason": r["reason"], "pages": r["pages"], "qwen_pages": r.get("qwen_pages", 0),
                   "qwen_seconds": r.get("qwen_seconds", 0), "qwen_calls": r.get("qwen_calls"),
                   "templates": len(r.get("templates") or []),
                   **{k: r.get(k, 0) for k in COUNTS}, "recheck": [h["result"] for h in (r.get("recheck") or {}).get("templates", [])]} for r in written}}
    (rdir / "outputs.json").write_text(json.dumps(outputs, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(outputs, ensure_ascii=False, indent=1))


def summary(started, dbn, path, final=False):
    """The run summary. Counts are the latest record of this work list per seed (`current_records`); the earlier
    records on this database are history, counted on one line apart and never added to the current totals."""
    recs = site_records(dbn)
    cur = current_records(recs)
    hist = len(recs) - len(cur)
    fc = Counter(f for r in cur for f in r.get("fields_accepted", []))
    tot = {k: sum(r.get(k, 0) for r in cur) for k in COUNTS}
    lines = [f"# Sites run ({'finished' if final else 'running'}), started {started:%d-%b %H:%M}\n",
             "Program `phase4/sites_run.py`. Values in "
             f"`{dbn}` `field_value` (rules_version `{RV}`) and one CSV per site. Counts: the latest record of work "
             f"list `{SCOPE}` per seed.\n",
             f"- Seeds with a record: {len(cur)}; ingredient template accepted: "
             f"{sum(1 for r in cur if r.get('ingredients_accepted'))}",
             f"- Work-list pages: {sum(r.get('pages', 0) for r in cur)}; qwen read {sum(r.get('qwen_pages', 0) for r in cur)}"
             f" (lines written {tot['qwen_written']}, no lines {tot['qwen_no_lines']}); written by accepted templates: "
             f"{tot['template_applied']}; no template matched: {tot['template_unmatched']}; apply errors: "
             f"{tot['template_errors']}; not read: {tot['not_read']}",
             "- Field templates accepted (sites): " + ", ".join(f"{f} {fc[f]}" for f in FIELDS),
             f"- History on this database, not counted above: {hist} earlier records "
             f"({len({r.get('seed') or r['domain'] for r in recs if r not in cur})} sites)",
             "\n| Site | Work-list pages | Ingredients accepted | Templates | Other fields accepted | qwen written | "
             "qwen no lines | Template written | No template matched | Errors | Not read |",
             "| --- | ---: | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in cur:
        lines.append(f"| {r.get('seed') or r['domain']} | {r['pages']} | "
                     f"{'yes' if r.get('ingredients_accepted') else 'no'} | {len(learning.templates_of(r))} | "
                     f"{', '.join(r.get('fields_accepted', [])) or '-'} | " + " | ".join(str(r.get(k, 0)) for k in COUNTS)
                     + " |")
    path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
