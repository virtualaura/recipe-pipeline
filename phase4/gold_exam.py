"""Gold exam: qwen reads every gold page whose ingredient list is on the saved page (`gold_set.gold_pages`) with the
worked examples, and its list is compared with the gold list. The `qwen --examples` path of `run2_gold.py`, cut free
of retired modules in task 0.4 (plan v5 §8); launched by `phase4.runner gold`. Nothing is written to `phase4.db`.

Each page ends as:
  right           qwen marked the box complete and the final list equals the gold list
  wrong           qwen marked the box complete and the final list differs (lines missing / extra listed)
  second pass     qwen said the box is not complete, or picked no line in it
  no block        no join.db lines, or qwen chose no box
Multi-group gold lists (more than one `group`) are counted separately. Pages shown to qwen as worked examples are
left out.

Title (task T-1.2): in the same reading qwen answers the element printing the recipe's title (`recipe_name`,
`phase4.title_heads`). On each exam page with a gold `recipe_name`, the title ends as right (the gold name equals its
text or is found inside it, compared as `compare.norm`; extra site or category text is allowed, PO 9-OCT), wrong, or none (no element answered). Pages shown as title examples
(`TITLE_URLS`) and pages with no gold name are not scored for the title. The title result is in each row
(`title`, `title_gold`, `title_state`) and in the report; the page state above is the ingredient result only.

Instructions: `phase4/prompts/qwen_system.md`. Examples: `phase4/examples/ingredients-v1.json` (`qwen_examples.render`).
Writes reports/phase4/gold-exam.md and .jsonl.
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter

from phase4 import llm
from phase4.compare import norm, same
from phase4.gold_set import gold_pages, gold_records, gold_value
from phase4.line_rows import join_rows
from phase4.page_lines import join_lines, line_check
from phase4.qwen_examples import EXAMPLE_URLS, TITLE_URLS, render
from phase4.qwen_tools import TOOLS, _fn, box_holding_lines, repeated_lines
from phase4 import title_heads
from phase4.working_set import DB, MAX_SHOWN, MODEL, PAGE_BUDGET, ROOT, cfg

INSTRUCTIONS_FILE = ROOT / "phase4" / "prompts" / "qwen_system.md"
OUT_JSONL = ROOT / "reports" / "phase4" / "gold-exam.jsonl"
OUT_MD = ROOT / "reports" / "phase4" / "gold-exam.md"

# qwen-first (PO 6-OCT: "the whole point is to have qwen do this"): no cut-out by Python; qwen finds a stored line,
# looks at the boxes around it, chooses the box with the whole list and reads it
QWEN_TOOLS = [t for t in TOOLS if t["function"]["name"] == "find_text"] + [
    _fn("enclosing", "The boxes holding an element, from it up to the page body: tag, classes, size, number of list "
        "items and the headings inside each box.", {"element": {"type": "string"}}, ["element"]),
    _fn("lines_of", "Every text line inside a box, in page order.",
        {"element": {"type": "string"}, "part": {"type": "integer"}}, ["element"]),
    title_heads.TOOL,
    _fn("answer", "Give the final answer for this page.", {
        "element": {"type": "string", "description": "the box holding the whole ingredient list, all groups"},
        "ingredient_lines": {"type": "array", "items": {"type": "string"}, "description": "the line ids "
                             "(e.g. e512 or e512.2) from lines_of of every ingredient line of this recipe, in page order; "
                             "subheadings are not lines"},
        "complete": {"type": "boolean", "description": "true if the box holds this recipe's whole ingredient list"},
        "recipe_name": title_heads.ANSWER,
        "evidence": {"type": "string", "description": "at most 20 words"}},
        ["element", "ingredient_lines", "complete", "recipe_name", "evidence"])]
QWEN_SYSTEM = INSTRUCTIONS_FILE.read_text().rstrip("\n")


EXAMPLES = ""   # set by main: the worked examples (phase4.qwen_examples), added to the instructions


def qwen_first(raw: bytes, url: str, jl: list[str]) -> dict:
    from phase4.qwen_tools import Page
    page = Page(raw)
    valid = [x for x in jl if not line_check(x)]
    if not valid:
        return dict(state="no block", why="no join.db lines")
    numbered = "\n".join(f"{i}. {x}" for i, x in enumerate(valid[:MAX_SHOWN], 1))
    system = QWEN_SYSTEM + ("\n\nAnswer format for a line split across two elements: e<N>+e<M>.\n\nWorked examples "
                            "(real pages, the boxes as lines_of shows them, and the right answers):\n\n" + EXAMPLES
                            if EXAMPLES else "")
    t = llm.tool_loop(MODEL, system, f"Page: {url}\nStored lines:\n{numbered}", QWEN_TOOLS, page.run,
                      max_seconds=PAGE_BUDGET)
    a = t.get("answer") or {}
    title_el, title = title_heads.read_title(page, str(a.get("recipe_name") or "").strip())
    named = dict(title=title, title_element=f"e{title_el}" if title_el is not None else None,
                 calls=[{"tool": c.get("tool"), "args": c.get("args")} for c in t.get("calls") or []])
    box = box_holding_lines(page, a.get("element", ""), a.get("ingredient_lines"), t.get("calls"))
    if box is None:
        return dict(state="no block", why=f"qwen chose no box (stop: {t['stop']})", seconds=round(t["seconds"], 1), **named,
                    tool_calls=len(t.get("calls") or []),
                    text_replies=sum(c.get("tool") == "(text reply)" for c in t.get("calls") or []))
    # the box's line ids, read as production reads them (`sites_run.qwen_read`, T-1.2): qwen's ids are checked against
    # every line of its box, also when it took them from `view` and not from `lines_of`
    for k in range(6):
        page.lines_of(f"e{box}", k)
    # final list = the page's own text of the lines qwen picked, in page order (v3, 6-OCT); only lines inside its box
    inside = {id(d) for d in page.els[box].iter()}

    def order(lid):
        n = lid.lstrip("e").split(".")
        return (int(n[0]), int(n[1]) if len(n) > 1 else 0)
    def ok_id(x):
        return x in page.line_text and page._el(x.split(".")[0]) is not None \
            and id(page.els[page._el(x.split(".")[0])]) in inside
    picked = sorted({x for x in (str(y).strip() for y in a.get("ingredient_lines") or [])
                     if all(ok_id(p) for p in x.split("+"))}, key=lambda x: order(x.split("+")[0]))
    picked = repeated_lines(page, box, picked)    # a line printed twice is kept twice (T-1.2 tri-tip)
    picked = join_rows(page, picked)    # an ingredient row split over several lines is one line (T-0.7)
    fin =[" ".join(page.line_text[p] for p in x.split("+")) for x in picked]
    ok = bool(a.get("complete")) and bool(fin)
    return dict(state="settled" if ok else "second pass", block_from=f"qwen box e{box}", final=fin, **named,
                seconds=round(t["seconds"], 1), tool_calls=len(t.get("calls") or []), block_complete=a.get("complete"),
                text_replies=sum(c.get("tool") == "(text reply)" for c in t.get("calls") or []))


def run() -> Counter:
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    j = sqlite3.connect(f"file:{cfg()['join_db']}?mode=ro", uri=True)
    recs = gold_records(db)
    groups = {u: len({x.get("group") for x in gold_value("ingredients", rec) or []}) for u, _p, rec in recs}
    names = {u: gold_value("recipe_name", rec) for u, _p, rec in recs}
    c = Counter()
    with open(OUT_JSONL, "w") as fh:
        for url, raw, gold in gold_pages(db):
            if url in EXAMPLE_URLS:
                continue        # pages shown to qwen as examples are not in its exam
            row = j.execute("SELECT rgd_ingredients, srp_ingredients_orig FROM recipe WHERE url = ?", (url,)).fetchone()
            jl = join_lines(*row) if row else []
            r = qwen_first(raw, url, jl)
            if r["state"] == "settled":
                ok = same(r["final"], gold)
                r["state"] = "right" if ok else "wrong"
                if not ok:
                    r["missing"], r["extra"] = differ(gold, r["final"])
            r["title_gold"] = names.get(url)
            r["title_state"] = title_state(r.get("title"), r["title_gold"], url)
            c[("title", r["title_state"])] += 1
            multi = groups.get(url, 1) > 1
            c[r["state"]] += 1
            c[("multi-group", r["state"])] += multi
            fh.write(json.dumps(dict(url=url, multi_group=multi, gold=gold, **r), ensure_ascii=False) + "\n")
            print("qwen", r["state"], "multi" if multi else "", url[:80], flush=True)
    rows = [json.loads(l) for l in open(OUT_JSONL)]
    n = len(rows)
    nm = sum(r["multi_group"] for r in rows)
    md = ["# Gold exam (qwen, worked examples)\n", f"Program `phase4/gold_exam.py`. Gold pages with the list on the page, "
          f"examples left out: {n} ({nm} with more than one ingredient group).\n", "| Result | All pages | Multi-group |",
          "| --- | ---: | ---: |"]
    for s in ("right", "wrong", "second pass", "no block"):
        md.append(f"| {s} | {sum(r['state'] == s for r in rows)} | {sum(r['state'] == s and r['multi_group'] for r in rows)} |")
    md.append("\n## Wrong pages\n")
    for r in rows:
        if r["state"] == "wrong":
            md.append(f"- {r['url']} ({'multi-group, ' if r['multi_group'] else ''}block from {r.get('block_from')}): "
                      f"missing {len(r['missing'])} {r['missing'][:5]}; extra {len(r['extra'])} {r['extra'][:5]}")
    md += ["\n## Title (recipe_name)\n", "| Title | Pages |", "| --- | ---: |"]
    md += [f"| {s} | {sum(r.get('title_state') == s for r in rows)} |" for s in TITLE_STATES]
    md.append("\n## Title not right\n")
    md += [f"- {r['url']}: {r['title_state']}; gold {r['title_gold']!r}; qwen {r.get('title')!r} "
           f"({r.get('title_element')})" for r in rows if r.get("title_state") in ("wrong", "none")]
    OUT_MD.write_text("\n".join(md) + "\n")
    return c


def differ(gold: list[str], final: list[str]) -> tuple[list[str], list[str]]:
    """(gold lines not in the final list, final lines not in gold), compared as `norm`, a line printed twice counted
    twice (T-1.2: tri-tip sandwich, gold 17, dropped the second '1 tbsp olive oil' and showed missing [] extra [])."""
    f, g = Counter(norm(x) for x in final), Counter(norm(x) for x in gold)
    missing, extra = [], []
    for x in gold:
        if f[norm(x)] > 0:
            f[norm(x)] -= 1
        else:
            missing.append(x)
    for x in final:
        if g[norm(x)] > 0:
            g[norm(x)] -= 1
        else:
            extra.append(x)
    return missing, extra


TITLE_STATES = ("right", "wrong", "none", "example", "no gold name")


def title_state(title: str | None, gold: str | None, url: str) -> str:
    if url in TITLE_URLS:
        return "example"
    if not gold:
        return "no gold name"
    if not title:
        return "none"
    return "right" if norm(gold) in norm(title) else "wrong"     # equal, or extra text around the gold name


def main():
    global EXAMPLES
    EXAMPLES = render()[0]
    print("qwen", dict(run()), flush=True)


if __name__ == "__main__":
    main()
