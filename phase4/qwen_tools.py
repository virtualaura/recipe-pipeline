"""Page tools for the qwen agent (rules doc `cc-agent-roles-and-rules-05OCT2026.md` §9). They show qwen
the saved page; they choose nothing, rank nothing and filter nothing by likely content. Every element
has a number (`e12`) that qwen uses to look closer.

  page_outline(part)    headings and elements with several children: number, tag, classes, child count,
                        first words; in page order, 120 per part
  find_text(query)      the smallest elements whose text contains the words, with their numbers
  view(element, part)   one element: tag, classes, and each child's number and text, 60 per part
"""
from __future__ import annotations

import json
import re

from lxml import html as lxml_html

SKIP = {"script", "style", "noscript", "svg", "template", "head"}


# leading checkbox and bullet symbols are page furniture, not line text (gold leaves them out)
BULLET = re.compile(r"^(?:[\u25a2\u25a1\u2610\u2022\u00b7\u25cf\u25e6\u25bb\u25b7\u25ba\u25b6\u2023\u2043\u2713\u2714*]+|[-\u2013\u2014](?=\s))\s*")
INLINE = frozenset({"span", "a", "strong", "b", "em", "i", "u", "small", "sup", "sub", "abbr", "label", "font", "mark",
                    "br", "img", "input", "data", "time", "bdi", "s", "q", "code"})


def _t(el) -> str:
    return re.sub(r"\s+", " ", el.text_content()).strip()


def _line_text(el) -> str:
    """Text of one line: inline parts joined as printed, a space where a block element starts or ends."""
    parts = []

    def walk(e):
        if e.text:
            parts.append(e.text)
        for c in e:
            if not isinstance(c.tag, str):
                if c.tail:
                    parts.append(c.tail)
                continue
            block = c.tag not in INLINE
            if block:
                parts.append(" ")
            walk(c)
            if block:
                parts.append(" ")
            if c.tail:
                if not block and parts and re.search(r"\w$", "".join(parts[-2:])) and re.match(r"[^\W\d]", c.tail):
                    parts.append(" ")      # (T-1.2) tomrutherford.com.au <p><span>150 grms</span>Cornmeal</p>
                parts.append(c.tail)
    walk(el)
    return "".join(parts)


def _name(i: int, el) -> str:
    cls = (el.get("class") or "").strip()
    return f"e{i} <{el.tag}{(' class=' + repr(cls[:80])) if cls else ''}>"


class Page:
    def __init__(self, raw: bytes | str):
        # read the bytes as UTF-8 (lxml guessed Latin-1 on pages without a charset: "110Â°F", gold trial 6-OCT)
        if isinstance(raw, bytes):
            try:
                raw = raw.decode("utf-8")
            except UnicodeDecodeError:
                raw = raw.decode("cp1252", "replace")
        raw = re.sub(r"^\s*<\?xml[^>]*>", "", raw)
        raw = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw)   # control characters stop lxml (sites run 7-OCT)
        doc = lxml_html.fromstring(raw)
        for br in doc.iter("br"):          # a line break separates lines (one <p> with <br> between ingredients)
            br.tail = "\n" + (br.tail or "")
        for bad in doc.xpath("//script|//style|//noscript|//svg|//template"):
            bad.drop_tree()
        # a button after the text of its line is a control, not page text (T-1.2, PO 9-OCT: alessifoods.com
        # <li><a>Alessi Raspberry Balsamic Reduction</a><span class="voi-add" role="button">Add … to cart</span></li>).
        # A button that starts its line stays: buddybites / cinnamonglow print the counter '01' as one (PO lines keep it)
        for ctl in doc.xpath("//span[@role='button']|//a[@role='button']"):
            par = ctl.getparent()
            if par is not None and ((par.text or "").strip() or any(
                    (isinstance(s.tag, str) and s.text_content().strip()) or (s.tail or "").strip()
                    for s in ctl.itersiblings(preceding=True))):
                ctl.drop_tree()
        self.els = [e for e in doc.iter() if isinstance(e.tag, str) and e.tag not in SKIP]
        self.idx = {id(e): i for i, e in enumerate(self.els)}
        self.seen: list[str] = []          # every tool result, for the proof check
        self.line_text: dict[str, str] = {}   # line id from lines_of -> its text

    def _out(self, s: str) -> str:
        self.seen.append(s)
        return s

    def page_outline(self, part: int = 0) -> str:
        rows = []
        for i, e in enumerate(self.els):
            kids = [c for c in e if isinstance(c.tag, str) and _t(c)]
            if re.fullmatch(r"h[1-6]", e.tag) or len(kids) >= 2:
                t = _t(e)
                if t:
                    rows.append(f"{_name(i, e)} children={len(kids)} | {t[:80]}")
        n = max(1, -(-len(rows) // 120))
        part = max(0, min(int(part or 0), n - 1))
        return self._out(f"part {part} of {n - 1} (0-based)\n" + "\n".join(rows[part * 120:(part + 1) * 120]))

    def find_text(self, query: str) -> str:
        q = (query or "").strip().lower()
        if not q:
            return self._out("empty query")
        hits = []
        for i, e in enumerate(self.els):
            if q in _t(e).lower() and not any(isinstance(c.tag, str) and q in _t(c).lower() for c in e):
                hits.append(f"{_name(i, e)}: {_t(e)[:200]}")
        return self._out(f"{len(hits)} matches" + ("" if len(hits) <= 25 else ", first 25") + "\n" + "\n".join(hits[:25]))

    def view(self, element: str, part: int = 0) -> str:
        m = re.fullmatch(r"e?(\d+)", str(element).strip())
        if not m or int(m.group(1)) >= len(self.els):
            return self._out(f"no element {element}")
        i = int(m.group(1))
        e = self.els[i]
        kids = [c for c in e if isinstance(c.tag, str) and c.tag not in SKIP]
        if not kids:
            return self._out(f"{_name(i, e)} text: {_t(e)[:2000]}")
        rows = [f"{_name(self.idx[id(c)], c) if id(c) in self.idx else c.tag}: {_t(c)[:200]}" for c in kids]
        n = max(1, -(-len(rows) // 60))
        part = max(0, min(int(part or 0), n - 1))
        own = (e.text or "").strip()
        return self._out(f"{_name(i, e)} own text: {own[:200]!r}; {len(rows)} children, part {part} of {n - 1}\n"
                         + "\n".join(rows[part * 60:(part + 1) * 60]))

    def _el(self, element):
        m = re.fullmatch(r"e?(\d+)", str(element).strip())
        return int(m.group(1)) if m and int(m.group(1)) < len(self.els) else None

    def enclosing(self, element: str) -> str:
        """The boxes holding an element, from it up to the page body: size and the headings inside each (6-OCT)."""
        i = self._el(element)
        if i is None:
            return self._out(f"no element {element}")
        rows, e = [], self.els[i]
        while e is not None and isinstance(e.tag, str):
            heads = [_t(h)[:60] for h in e.iter() if isinstance(h.tag, str)
                     and (re.fullmatch(r"h[1-6]", h.tag) or h.tag in ("strong", "b", "dt")) and 0 < len(_t(h)) <= 60][:6]
            n_lines = sum(1 for d in e.iter() if isinstance(d.tag, str) and d.tag in ("li", "p", "tr", "dd"))
            name = _name(self.idx[id(e)], e) if id(e) in self.idx else f"<{e.tag}>"
            rows.append(f"{name} chars={len(_t(e))} list-items={n_lines} headings={heads}")
            if e.tag == "body":
                break
            e = e.getparent()
        return self._out("from the element up to the page body:\n" + "\n".join(rows))

    def lines_of(self, element: str, part: int = 0) -> str:
        """Every text line inside a box, in page order: elements with text and no child element with text (6-OCT)."""
        i = self._el(element)
        if i is None:
            return self._out(f"no element {element}")
        # a line is a block element (li, p, tr, div, …) with text and no block element with text inside it; inline parts
        # (span, a, strong, …) are joined into it, so "2" + "cups" + "flour" in separate spans read as one line (6-OCT:
        # leaf elements split lines into fragments on the gold trial)
        def unit(d):
            # a list item with no list inside, a table row, a definition item: one line whatever tags are inside it
            # (bbcgoodfood.com: <li>2 eggs<div>beaten</div></li> is the line "2 eggs beaten")
            if d.tag == "tr":
                return True
            par = d.getparent()
            if d.tag in INLINE and par is not None and par.tag not in INLINE and any(
                    isinstance(c.tag, str) and c.tag not in INLINE and _t(c) for c in par):
                return True                 # an inline element beside block siblings is its own line (cookscountry.com:
                                            # <div><h3>Sauce</h3><span>2 tablespoons olive oil</span>…)
            if d.tag in INLINE and par is not None and par.tag not in INLINE and (d.get("class") or "").strip() \
                    and not (par.text or "").strip():
                kids = [c for c in par if isinstance(c.tag, str) and _t(c)]
                if len(kids) >= 2 and all(c.tag == d.tag and c.get("class") == d.get("class")
                                          and not (c.tail or "").strip() for c in kids):
                    return True             # inline siblings sharing one class, nothing else in the block: one line each
                                            # (T-1.2, cooksillustrated.com: <div><span class="…ingredient…">2 teaspoons
                                            # ground cinnamon</span><span class="…ingredient…">1 teaspoon …</span>…)
            return d.tag in ("li", "dt", "dd") and not any(c.tag in ("li", "ul", "ol") for c in d.iterdescendants()
                                                           if isinstance(c.tag, str))

        def has_block(d):
            return any(isinstance(c.tag, str) and c.tag not in INLINE and _t(c) for c in d.iterdescendants())
        rows, done = [], set()
        for d in self.els[i].iter():
            if not isinstance(d.tag, str) or d.tag in SKIP or not _t(d):
                continue
            if any(id(a) in done for a in d.iterancestors()):
                continue                    # inside a line already read
            if unit(d):
                done.add(id(d))
            elif d.tag in INLINE or has_block(d) or any(isinstance(c.tag, str) and unit(c) for c in d):
                continue                    # (T-1.2) a block whose inline children are lines is not a line itself
            if d.tag in ("td", "th") and d.getparent() is not None and d.getparent().tag == "tr":
                continue                    # table cells are read with their row
            base = f"e{self.idx[id(d)]}" if id(d) in self.idx else d.tag
            parts = [p for p in (re.sub(r"\s+", " ", x).strip() for x in _line_text(d).split("\n")) if p] \
                if d.tag != "tr" else [re.sub(r"\s+", " ", " ".join(c.text_content() for c in d)).strip()]
            for k, txt in enumerate(parts):
                # invisible characters (zero-width joiner U+200D on nutriwhite.us) are not text; a line of only them is none
                txt = BULLET.sub("", re.sub(r"[\u200b-\u200d\u2060\ufeff]", "", txt)).strip()
                if not txt:
                    continue
                lid = base if len(parts) == 1 else f"{base}.{k + 1}"
                self.line_text[lid] = txt
                rows.append(f"{lid} <{d.tag}>: {txt[:250]}")
        n = max(1, -(-len(rows) // 150))
        part = max(0, min(int(part or 0), n - 1))
        return self._out(f"{len(rows)} lines, part {part} of {n - 1}\n" + "\n".join(rows[part * 150:(part + 1) * 150]))

    def run(self, name: str, args: dict) -> str:
        try:
            if name == "enclosing":
                return self.enclosing(args.get("element", ""))
            if name == "lines_of":
                return self.lines_of(args.get("element", ""), args.get("part", 0))
            if name == "page_outline":
                return self.page_outline(args.get("part", 0))
            if name == "find_text":
                return self.find_text(args.get("query", ""))
            if name == "view":
                return self.view(args.get("element", ""), args.get("part", 0))
            if name == "headings":         # the title candidates (task T-1.2)
                from phase4.title_heads import headings
                return headings(self, args.get("part", 0))
        except Exception as e:  # noqa: BLE001 — a tool error is shown to qwen, not raised
            return self._out(f"tool error: {type(e).__name__}: {e}")
        return self._out(f"unknown tool {name}")


def box_holding_lines(page, element, line_ids, calls) -> int | None:
    """Index of the box whose lines we keep. The element qwen named, unless it holds none of the line ids
    and the last `lines_of` box does. Gold run 36, plantbasedrecipe: `lines_of` e282, answer box e359, the
    four line ids sit in e282, and the exam kept an empty list."""
    ids = [str(x).strip() for x in line_ids or [] if str(x).strip()]

    def holds(i):
        if i is None or not ids:
            return False
        inside = {id(d) for d in page.els[i].iter()}
        for x in ids:
            for p in x.split("+"):
                b = page._el(p.split(".")[0])
                if b is not None and id(page.els[b]) in inside:
                    return True
        return False

    named = page._el(element) if element else None
    if holds(named):
        return named
    last = None
    for c in calls or []:
        if c.get("tool") == "lines_of":
            j = page._el((c.get("args") or {}).get("element") or "")
            if j is not None:
                last = j
    return last if holds(last) else named


def repeated_lines(page, box, ids) -> list[str]:
    """qwen's line ids, plus each line of the box it left out that prints the same text as a line it picked and sits
    between its first and last pick. Gold run 36, tri-tip sandwich: `1 tbsp olive oil` is e184.3 and e192.2; qwen
    gave e184.3 only. Read after `lines_of` on the box (`page.line_text`)."""
    def key(lid):
        n = lid.lstrip("e").split(".")
        return int(n[0]), int(n[1]) if len(n) > 1 else 0
    flat = [p for x in ids for p in x.split("+")]
    if not flat:
        return list(ids)
    lo, hi = min(map(key, flat)), max(map(key, flat))
    texts = {page.line_text.get(x) for x in ids if "+" not in x} - {None}
    inside = {id(d) for d in page.els[box].iter()}
    add = [l for l, txt in page.line_text.items() if re.fullmatch(r"e\d+(\.\d+)?", l) and l not in flat
           and txt in texts and lo < key(l) < hi and id(page.els[page._el(l.split(".")[0])]) in inside]
    return sorted([*ids, *add], key=lambda x: key(x.split("+")[0])) if add else list(ids)


def _fn(name, desc, props, req):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": req}}}


TOOLS = [
    _fn("page_outline", "The page's headings and elements that have several children, in page order: element "
        "number, tag, classes, number of children, first words. 120 per part; ask for the next part to see more.",
        {"part": {"type": "integer"}}, []),
    _fn("find_text", "Search the page's visible text. Returns the smallest elements containing the words, "
        "with their element numbers.", {"query": {"type": "string"}}, ["query"]),
    _fn("view", "Look inside one element by its number (e.g. e120): its tag, classes, and each child's number "
        "and text. 60 children per part.", {"element": {"type": "string"}, "part": {"type": "integer"}},
        ["element"]),
    _fn("answer", "Give the final answer for this page.",
        {"lines": {"type": "array", "items": {"type": "string"},
                   "description": "the recipe's ingredient lines exactly as printed, in page order; empty if none"},
         "element": {"type": "string", "description": "number of the element holding the list"},
         "evidence": {"type": "string", "description": "how the list was found, in one or two sentences"}},
        ["lines", "element", "evidence"]),
]
