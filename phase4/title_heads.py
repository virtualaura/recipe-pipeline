"""The recipe title (`recipe_name`) in the qwen reading (task T-1.2): qwen answers the title element in the same reading as
the ingredient box. `headings` is the page tool it uses to see the page's title candidates; `title_text` is the title as
printed; `title_element` finds a known title among the headings (worked examples). `Page.run` dispatches the tool
here, so qwen still reads the page only through `page.run` (CON-6).

Copied unchanged in task T-1.2 under the task 0.4 step-2 rule (plan v5 §8) from modules that import retired code, so
the production path imports none of them:
  field_names  TITLE_CLASS, page_chrome
  field_site   PAGE_LEVEL, in_menu
  flags        _MENU_ATTR, _MENU_ROLES, _is_menu
Equal output against the originals: `phase4/tests/test_title.py`.

`heading_rows` follows `field_names.headings` (h1–h3, plus short div / span / p / strong elements with a title, name,
heading or headline class, outside menus and the site's header / nav / footer / aside), on qwen's own element numbers
and in page order. Its text is read as `lines_of` reads a line, not with the retired `field_rules.text_of`. The
document `<title>` is added as the first row (T-1.2, PO 9-OCT); `field_names.headings` never listed it.
"""
from __future__ import annotations

import html
import re

from phase4.compare import norm
from phase4.qwen_tools import BULLET, Page, _fn, _line_text, _name

# ---------- flags ----------

_MENU_ATTR = re.compile(r"(^|[\s_-])(nav|menu)s?([\s_-]|$)", re.I)
_MENU_ROLES = {"navigation", "menu", "menubar"}


def _is_menu(el) -> bool:
    """A menu, open or closed. The recipe card is not a menu."""
    if el.tag == "nav":
        return True
    role = (el.get("role") or "").lower()
    if role in _MENU_ROLES:
        return True
    blob = " ".join(el.get(k) or "" for k in ("class", "id", "data-type", "data-module"))
    return _MENU_ATTR.search(blob) is not None


# ---------- field_site ----------

PAGE_LEVEL = {"html", "body", "main", "article"}


def in_menu(el) -> bool:
    """Inside a menu (`flags._is_menu`). Page-level elements are never menus: epicurious.com's
    `body` class `...-nav-variation` matched the menu pattern (2-OCT)."""
    return any(_is_menu(a) for a in (el, *el.iterancestors()) if a.tag not in PAGE_LEVEL)


# ---------- field_names ----------

TITLE_CLASS = re.compile(r"(^|[\s_-])(title|name|heading|headline)([\s_-]|$)", re.I)


def page_chrome(el) -> bool:
    """Inside the site's header / nav / footer / aside. A `<header>` inside the article or main column
    is the post's own header and holds the name (rouxtinerecipes.com, 2-OCT)."""
    anc = list(el.iterancestors())
    for i, a in enumerate(anc):
        if a.tag in ("header", "nav", "footer", "aside"):
            if not any(b.tag in ("article", "main") for b in anc[i + 1:]):
                return True
    return False


# ---------- title ----------

MAX_TITLE = 150     # field_names.headings: longer text is not a heading
PER_PART = 80
# the site name after the dish name in the document <title>: "Homemade Applesauce - BIG little Project"
SITE_SUFFIX = re.compile(r"\s+[-|–—]\s+")


def title_text(el) -> str:
    """The element's text as printed: inline parts joined as `lines_of` joins a line (sites_run.text_of). The document
    `<title>` is read with entities decoded (WordPress prints `&amp;#8211;`) and the site name after the first ` - ` /
    ` | ` / ` – ` / ` — ` cut off (T-1.2, PO 9-OCT)."""
    if el.tag == "title":
        t = re.sub(r"\s+", " ", html.unescape(el.text_content())).strip()
        return SITE_SUFFIX.split(t, maxsplit=1)[0].strip() or t
    return BULLET.sub("", re.sub(r"\s+", " ", _line_text(el)).strip())


def _doc_title(page: Page) -> int | None:
    """Element number of the document `<title>` (the one in `<head>`; an svg title is not the page's)."""
    return next((i for i, e in enumerate(page.els) if e.tag == "title" and e.getparent() is not None
                 and e.getparent().tag == "head"), None)


def heading_rows(page: Page) -> list[tuple[int, str]]:
    """(element number, text) of every title candidate, in page order; a text already listed is not repeated.
    The document `<title>` is the first row unless a page heading prints the same text (compared as `compare.norm`),
    so a page whose h1 is the dish name keeps the h1 as its answer (T-1.2, PO 9-OCT: Symbeeosis, BIG little Project and
    Marché Richelieu print the dish name in `<title>` only)."""
    out = _body_rows(page)
    d = _doc_title(page)
    if d is not None:
        t = title_text(page.els[d])
        if t and len(t) <= MAX_TITLE and norm(t) not in {norm(x) for _i, x in out}:
            out.insert(0, (d, t))
    return out


def _body_rows(page: Page) -> list[tuple[int, str]]:
    out, seen = [], set()
    for i, e in enumerate(page.els):
        if not (re.fullmatch(r"h[1-3]", e.tag) or (e.tag in ("div", "span", "p", "strong")
                                                   and TITLE_CLASS.search(e.get("class") or ""))):
            continue
        if in_menu(e) or page_chrome(e):
            continue
        t = title_text(e)
        if t and len(t) <= MAX_TITLE and t not in seen:
            seen.add(t)
            out.append((i, t))
    return out


def headings(page: Page, part: int = 0) -> str:
    """The `headings` tool: one row per title candidate, `e<N> <tag class=…>: text`."""
    rows = [f"{_name(i, page.els[i])}: {t}" for i, t in heading_rows(page)]
    n = max(1, -(-len(rows) // PER_PART))
    part = max(0, min(int(part or 0), n - 1))
    return page._out(f"{len(rows)} headings, part {part} of {n - 1}\n" + "\n".join(rows[part * PER_PART:(part + 1) * PER_PART]))


def title_element(page: Page, title: str) -> int | None:
    """The first heading whose text is `title` (compared as `compare.norm`); None when no heading prints it."""
    k = norm(title)
    return next((i for i, t in heading_rows(page) if norm(t) == k), None)


def text_element(page: Page, text: str) -> int | None:
    """The element printing `text` (compared as `compare.norm`): the first `headings` row with that text, else the
    innermost page element with that text, else the first `headings` row containing it; None when the page prints it
    nowhere."""
    k = norm(text)
    if not k:
        return None
    rows = heading_rows(page)
    i = next((i for i, t in rows if norm(t) == k), None)
    if i is not None:
        return i
    same = [i for i, e in enumerate(page.els) if norm(re.sub(r"\s+", " ", e.text_content())) == k]
    if same:
        return same[-1]     # page order lists a parent before its children: the last is the innermost
    return next((i for i, t in rows if k in norm(t)), None)


def read_title(page: Page, element: str | None) -> tuple[int | None, str | None]:
    """(element number, title text) of qwen's `recipe_name` answer; (None, None) when it names no element, or one qwen
    did not see in a tool result (sites_run rule: only elements qwen saw). An answer that is a box, not a `headings`
    row, is read as the first `headings` row inside that box (gold_result 17: 25 of 35 wrong titles were a box whose
    text starts with the title, e.g. importfood.com e199 "Wonton Soup, Thai Style 0 0 (0 Reviews) Share on …"); a box
    with no `headings` row inside is read as printed.
    An answer that is the title text, not an element id, is read as the element printing that text (`text_element`);
    text the page does not print is no answer (gold run 33: 9 of 13 title `none` were the dish name as text, e.g.
    lifeandthyme.com 'Brussels Sprout + Pecan Salad')."""
    if element and not re.fullmatch(r"e?\d+", element.strip()):
        i = text_element(page, element)
        return (i, title_text(page.els[i]) or None) if i is not None else (None, None)
    i = page._el(element) if element else None
    if i is None or not any(re.search(rf"\be{i}\b", s) for s in page.seen):
        return None, None
    rows = heading_rows(page)
    if all(h != i for h, _t in rows):
        inside = {id(d) for d in page.els[i].iter()}
        h = next((h for h, _t in rows if id(page.els[h]) in inside), None)
        if h is not None:
            return h, title_text(page.els[h]) or None
    return i, title_text(page.els[i]) or None


TOOL = _fn("headings", "The page's title candidates (the document <title> without the site name, h1-h3 and elements "
           "with a title / name / heading class, outside menus, site header and footer), in page order: element number, tag, classes, text. 80 per part.",
           {"part": {"type": "integer"}}, [])
ANSWER = {"type": "string", "description": "element id (e.g. e88) from headings or find_text of the element printing "
          "this recipe's title (its dish name) exactly as printed; empty if the page prints none"}
