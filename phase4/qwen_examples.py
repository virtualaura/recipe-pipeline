"""Worked examples that teach qwen how ingredient lists appear on recipe pages (PO 6-OCT: "TELL qwen what we are looking
for, with maybe a dozen examples of how recipe ingredients are presented in the page, with a dozen other examples of edge
cases").

An example is a real gold page (PO-approved lines), or (task T-1.1, route B) a page the PO rejected from gold whose entry
carries its own correct `lines`, written from the mirrored page and the PO's reject note; such a page is loaded from the
mirror (`object_path` on the entry, else the reject file) and is not in gold. The box is shown exactly as qwen's own tool
`lines_of` prints it; the right answer is the line ids whose text is the gold (or entry) line, worked out from those
lines, not written by hand. An entry with `lines` renders only when every line is found on the page. Only the short
note saying what the example teaches is written by Claude Code. Rules applied (SSOT G.0): R1 (a subheading is not a line),
R30 (lines copied exactly as printed; leading checkboxes, bullets and dashes are not part of the line; spelling and icon
letters kept).

The pages used here are left out of the gold exam (`EXAMPLE_URLS`), so the exam does not test qwen on pages it was shown.

Title (task T-1.2): an entry may carry `title`, the gold `recipe_name` as printed. Its example then also shows the page's
`headings` (as qwen's tool prints them) and answers `recipe_name` with the heading whose text is that title, in the same
answer as the ingredient box. A `TITLES` entry teaches the title only: no box is shown, and the page stays in the
ingredient exam. Title example pages are left out of the title score (`TITLE_URLS`). An entry whose title is not a
heading on its page is not built (it is listed as missing, never shown with an empty title).

    ./venv/bin/python -m phase4.qwen_examples      # writes cc-qwen-worked-examples-06OCT2026.md (what qwen is shown)
"""
from __future__ import annotations

import gzip
import json
import re
import sqlite3

from phase4.compare import norm
from phase4.gold_set import GOLD_DIR, gold_pages, gold_records
from phase4.qwen_tools import Page
from phase4 import title_heads, working_set
from phase4.working_set import DB, ROOT

OUT_MD = ROOT / "cc-qwen-worked-examples-06OCT2026.md"
MAX_LINES = 22

# (url, what it shows, note[, spec]) from `phase4/examples/ingredients-v1.json` (task 0.4: data out of code). `spec`:
# `anchor`, text inside the box when the gold lines cannot locate it; `climb`, the tag to climb to. An entry may also
# carry `lines` (its correct ingredient lines) and `object_path` (its mirrored page); see `OWN_LINES`.
EXAMPLES_FILE = ROOT / "phase4" / "examples" / "ingredients-v1.json"
# the PO's gold-reject notes (5-OCT): where an entry with `lines` and no `object_path` finds its mirrored page
REJECTS_FILE = GOLD_DIR / "audit-rejected-05OCT2026.json"
# the groups in the order qwen sees them, with their headings; a group missing from the file is empty. REJECTS come
# first (T-1.1): with them last, gold_result 13 and 14 lost two pages that the gold examples alone got right (12).
GROUPS = (("REJECTS", "Mistakes made on real pages, and the right answer"),
          ("LAYOUTS", "How ingredient lists appear on recipe pages"), ("EDGES", "Edge cases"))
# title-only examples (T-1.2), after the ingredient groups
TITLES = ("TITLES", "Recipe titles")
MAX_HEADINGS = 12
DATA = json.loads(EXAMPLES_FILE.read_text())


def _load(group: str, data: dict | None = None) -> list[tuple]:
    return [(e["url"], e["what"], e["note"]) + ((e["spec"],) if "spec" in e else ())
            for e in (DATA if data is None else data).get(group, [])]


def own_lines(data: dict) -> dict[str, tuple[list[str], str | None]]:
    """url -> (lines, object_path) for every entry that carries its own correct lines."""
    return {e["url"]: (e["lines"], e.get("object_path")) for g, _ in GROUPS for e in data.get(g, []) if "lines" in e}


LAYOUTS = _load("LAYOUTS")
EDGES = _load("EDGES")
REJECTS = _load("REJECTS")
OWN_LINES = own_lines(DATA)
EXAMPLE_URLS = {e[0] for e in LAYOUTS + EDGES + REJECTS}


def title_urls(data: dict) -> set[str]:
    return {e["url"] for g, _ in GROUPS + (TITLES,) for e in data.get(g, []) if e.get("title")}


TITLE_URLS = title_urls(DATA)


def _object_path(url: str) -> str | None:
    for a in json.loads(REJECTS_FILE.read_text()):
        if a["url"] == url:
            return a.get("object_path")
    return None


def own_page(url: str, object_path: str | None) -> bytes | None:
    """The mirrored page of an entry with its own lines; None when no path is known or the file is not on disk."""
    path = object_path or _object_path(url)
    f = working_set.mirror_dir() / path if path else None
    return gzip.open(f).read() if f is not None and f.exists() else None


def _box(page: Page, gold: list[str], spec: dict) -> int | None:
    if spec.get("anchor"):
        for i, e in enumerate(page.els):
            if spec["anchor"].lower() in re.sub(r"\s+", " ", e.text_content()).lower() and len(e) == 0:
                d = e
                while d is not None and d.tag != spec["climb"]:
                    d = d.getparent()
                return page.idx.get(id(d)) if d is not None else None
    # the smallest element whose text holds every gold line (matched as in answer_ids)
    keys = [_key(g)[:40] for g in gold]
    best, size = None, None
    for i, e in enumerate(page.els):
        t = _key(e.text_content())
        if all(k in t for k in keys) and (size is None or len(t) < size):
            best, size = i, len(t)
    return best


def _key(s: str) -> str:
    """Match key only: case, spaces, the space before a comma, a leading single icon letter and the invisible characters
    `lines_of` drops (zero-width space on gordonramsayrestaurants.com, T-1.1) ignored."""
    s = norm(re.sub(r"[​-‍⁠﻿]", "", s)).replace(" ,", ",")
    return re.sub(r"^[a-z] (?=[a-z])", "", s)


def _match(page_key: str, gold_key: str) -> bool:
    # a gold line cut short (recipetineats.com: gold stops at "… 1.6") matches the page line it starts
    return page_key == gold_key or (len(gold_key) >= 40 and page_key.startswith(gold_key))


def answer_ids(page: Page, ids: list[str], gold: list[str]) -> list[str]:
    """The line ids (or e<N>+e<M> joins of 2 to 4 neighbours) whose text is each gold line, in page order."""
    out = []
    keys = {lid: _key(page.line_text[lid]) for lid in ids}
    for g in gold:
        k = _key(g)
        hit = next((lid for lid in ids if _match(keys[lid], k) and lid not in out), None)
        for n in range(2, 5):
            if hit is not None:
                break
            # T-1.1: "3" / "oz" / "Vodka" in three parts (thatswhatbobscooking.com) is one line of three neighbours
            for i in range(len(ids) - n + 1):
                if _key(" ".join(page.line_text[x] for x in ids[i:i + n])) == k and "+".join(ids[i:i + n]) not in out:
                    hit = "+".join(ids[i:i + n])
                    break
        if hit:
            out.append(hit)
    return out


def title_block(page: Page, title: str) -> tuple[str, int] | None:
    """(the headings as qwen's tool prints them, the title's element number); None when no heading is the title. At most
    MAX_HEADINGS rows are shown, the title's row always among them."""
    t = title_heads.title_element(page, title)
    if t is None:
        return None
    rows = title_heads.headings(page).split("\n")[1:]
    if len(rows) > MAX_HEADINGS:
        own = next(r for r in rows if r.startswith(f"e{t} "))
        keep = rows[:MAX_HEADINGS] if own in rows[:MAX_HEADINGS] else rows[:MAX_HEADINGS - 1] + ["…", own]
        rows = keep + [f"… {len(rows) - sum(r != '…' for r in keep)} more headings"]
    return "headings:\n```\n" + "\n".join(rows) + "\n```\n", t


def build_one(url: str, raw: bytes, gold: list[str], what: str, note: str, spec: dict | None = None,
              every_line: bool = False, title: str | None = None) -> str | None:
    """One worked example; None when the box is not found, (`every_line`) when a line is not found in it, or (`title`)
    when no heading on the page is the title."""
    page = Page(raw)
    box = _box(page, gold, spec or {})
    if box is None:
        return None
    shown = page.lines_of(f"e{box}")
    ids = [ln.split(" ", 1)[0] for ln in shown.split("\n")[1:] if ln.startswith("e")]
    ans = answer_ids(page, ids, gold)
    if every_line and len(ans) != len(gold):
        return None
    named = title_block(page, title) if title else None
    if title and named is None:
        return None
    rows = shown.split("\n")[1:]
    if len(rows) > MAX_LINES:
        rows = rows[:MAX_LINES] + [f"… {len(ids) - MAX_LINES} more lines"]
    return (f"### {what}\n{note}\n\n" + (named[0] + "\n" if named else "") + f"lines_of e{box}:\n```\n"
            + "\n".join(rows) + "\n```\n" + f"Answer: element e{box}, ingredient_lines {ans}, complete true"
            + (f", recipe_name e{named[1]}" if named else "") + "\n")


def build_title(raw: bytes, title: str, what: str, note: str) -> str | None:
    """A title-only example; None when no heading on the page is the title."""
    named = title_block(Page(raw), title)
    if named is None:
        return None
    return f"### {what}\n{note}\n\n{named[0]}Answer: recipe_name e{named[1]}\n"


def render(data: dict | None = None) -> tuple[str, list[str]]:
    """(the examples text, urls not built). An entry with `lines` is built from its mirrored page and those lines; any
    other entry from its gold page."""
    data = DATA if data is None else data
    own = own_lines(data)
    gp, paths = {}, {}
    if any(e["url"] not in own for g, _ in GROUPS + (TITLES,) for e in data.get(g, [])):
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        gp = {u: (r, g) for u, r, g in gold_pages(db)}
        if data.get(TITLES[0]):
            paths = {u: p for u, p, _r in gold_records(db)}
    parts, missing = [], []
    for key, heading in GROUPS:
        group = data.get(key, [])
        if not group:
            continue
        parts.append(f"## {heading}\n")
        for e in group:
            url = e["url"]
            if url in own:
                raw = own_page(url, own[url][1])
                gold = own[url][0]
            else:
                raw, gold = gp.get(url, (None, None))
            if raw is None:
                missing.append(url)
                continue
            block = build_one(url, raw, gold, e["what"], e["note"], e.get("spec"), every_line=url in own,
                              title=e.get("title"))
            if block is None:
                missing.append(url)
                continue
            parts.append(block)
    if data.get(TITLES[0]):
        parts.append(f"## {TITLES[1]}\n")
        for e in data[TITLES[0]]:
            url = e["url"]
            f = working_set.mirror_dir() / paths[url] if url in paths else None
            block = build_title(gzip.open(f).read(), e["title"], e["what"], e["note"]) \
                if f is not None and f.exists() else None
            if block is None:
                missing.append(url)
                continue
            parts.append(block)
    return "\n".join(parts), missing


def main():
    text, missing = render()
    OUT_MD.write_text(
        "# Worked examples shown to qwen (ingredients), 6-OCT-2026\n\n"
        "Built by `phase4/qwen_examples.py` from gold pages. Each box is shown exactly as qwen's tool `lines_of` prints it; "
        "each answer is worked out from the PO-approved gold lines; the note under each heading is the only text written "
        "by Claude Code. The whole text below is added to qwen's instructions in the gold trial (`phase4/run2_gold.py`, "
        "qwen-first v5). These pages are left out of that exam.\n\n" + text
        + ("\n\nNot built (box not found): " + ", ".join(missing) + "\n" if missing else ""))
    print(f"wrote {OUT_MD}; missing {len(missing)}: {missing}")


def check(data: dict) -> list[tuple[str, str]]:
    """(url, why) for every entry with `lines` that does not render: page not on disk, box not found, or the lines
    found in the box. For the patch test (`phase4/tests/test_qwen_examples_lines.py`)."""
    out = []
    for url, (lines, path) in own_lines(data).items():
        raw = own_page(url, path)
        if raw is None:
            out.append((url, "page not on disk"))
            continue
        page = Page(raw)
        box = _box(page, lines, {})
        if box is not None:
            shown = page.lines_of(f"e{box}")
            ids = [ln.split(" ", 1)[0] for ln in shown.split("\n")[1:] if ln.startswith("e")]
            found = len(answer_ids(page, ids, lines))
            if found == len(lines):
                continue
            why = f"{found} of {len(lines)} lines found in e{box}"
        else:
            text = _key(page.els[0].text_content()) if page.els else ""
            gone = [g for g in lines if _key(g)[:40] not in text]
            why = f"box not found; lines not on the page: {gone}"
            box = _box(page, [g for g in lines if g not in gone], {}) if len(gone) < len(lines) else None
        # the lines around the box (up to three boxes up, until 12 lines), so a wrong line can be put right from this message
        near, par = "", page.els[box] if box is not None else None
        for _ in range(3):
            par = par.getparent() if par is not None else None
            if par is None or id(par) not in page.idx:
                break
            near = page.lines_of(f"e{page.idx[id(par)]}")
            if int(near.split(" ", 1)[0]) >= max(12, len(lines) + 4):
                break
        out.append((url, f"{why}\n{near}"))
    return out


if __name__ == "__main__":
    main()
