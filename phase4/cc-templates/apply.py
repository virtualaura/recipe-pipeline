"""Apply a per-domain CSS template to saved pages. No model call. Read-only on sources.

Template: templates/<domain>.json. Each field lists CSS alternatives tried in order; the first that yields a
value wins. An alternative 'ld:KEY[.KEY]' reads the page's JSON-LD Recipe object (fields only, not ingredients). Ingredients: a container selector, row and heading selectors inside it, in document order; with ingredients.ld_fallback, the JSON-LD recipeIngredient list when no container matches (G-v2-8, nytimes.com only).

    python3 phase4/cc-templates/apply.py DOMAIN [--split discovery|evaluation] [--limit N] [--check]

Writes runs/<domain>-<split>.jsonl (one page per line). --check also prints a one-line comparison per page
against the page's JSON-LD (manifest values), for template building only.
"""
import argparse
import gzip
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup, CData, Comment, Doctype, NavigableString, Tag

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PILOT = Path(os.environ['CCT_PILOT']).resolve() if os.environ.get('CCT_PILOT') else HERE   # pilot folder: manifest, templates, runs
MANIFEST = PILOT / 'manifest.json' if os.environ.get('CCT_PILOT') else ROOT / 'chat-gpt/discovery-test/frozen-run/manifest.json'
DROP = ('script', 'style', 'noscript', 'svg', 'template')
NOSCRIPT_FIELDS = ('image_url', 'image_alt')   # retried with <noscript> images kept when empty (apply)
FIELDS = ('recipe_name', 'image_url', 'author_name', 'servings', 'image_credit', 'prep_time', 'cook_time',
          'additional_time', 'total_time', 'recipe_cuisine', 'meal_type', 'recipe_category', 'image_alt',
          'recipe_source', 'recipe_book')   # origin named besides the author; book title (PO 19-OCT, SSOT G-11)


def clean(s):
    s = re.sub(r'\s+', ' ', s or '').strip()
    return re.sub(r'\(\s+', '(', re.sub(r'\s+([,.;:)])', r'\1', s))   # get_text joins inline tags with a space


TIME_FIELDS = ('prep_time', 'cook_time', 'additional_time', 'total_time')
LIST_FIELDS = ('recipe_category', 'recipe_cuisine')   # split on commas (H-13)
UNIT_WORD = re.compile(r'(?:mins?|minutes?|hours?|hrs?|h|m|seconds?|secs?|days?)', re.I)
SR_ONLY = '.sr-only, .screen-reader-text, .visually-hidden, .wprm-screen-reader-text'


INLINE_BREAK = {'br', 'p', 'div', 'li', 'ul', 'ol', 'tr', 'td', 'th', 'table', 'section', 'article', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'dl', 'dt', 'dd', 'hr'}
UNIT_LETTER = {'c', 't', 'g', 'l'}


def closes(left, right):
    """A word the page split across inline tags: `<strong>c</strong><strong>hives</strong>` prints `chives` (PO 04-NOV). True only when a
    single letter meets the next letters: `cup`/`flour` stay apart, and so does a unit after a number, `2 c`/`flour`."""
    lw, rw = left.split(), right.split()
    if not lw or not rw or left[-1].isspace() or right[0].isspace():
        return False
    a, b = lw[-1], rw[0]
    if not (a[-1].isalpha() and b[0].isalpha()):
        return False
    if len(re.sub(r'[^\w]', '', a)) == 1 and a not in ('a', 'i'):
        if a.lower() in UNIT_LETTER and len(lw) > 1 and re.search(r'\d$', lw[-2]):
            return False
        return b[0].islower() or (a.isupper() and b.isupper())
    return len(b) == 1 and b.islower() and a[-1].islower() and len(rw) == 1


def joined_text(el):
    """get_text(' ', strip=True), except that a word split across inline tags stays one word."""
    out, gap, closed = '', True, False
    for node in el.descendants:
        if isinstance(node, Tag):
            if node.name in INLINE_BREAK:
                gap = True
            continue
        if isinstance(node, (Comment, Doctype, CData)) or not isinstance(node, NavigableString):
            continue
        text = str(node)
        if not text.strip():
            gap = True
            continue
        chained = closed and text[0].islower() and out[-1].isalpha()   # `tablesp` `o` `ons`
        if out and not gap and (chained or closes(out, text)):
            out += text
            closed = len(text.strip()) <= 2
        else:
            out = f'{out} {text.strip()}' if out else text.strip()
            closed = False
        out = out.rstrip() if text[-1].isspace() else out
        gap = text[-1].isspace()
    return out


def plain(s):
    """Text of a value that may hold HTML or entities escaped more than once (H-12, 18-OCT: '<em>gougères</em>', '&amp;amp;')."""
    s = str(s)
    for _ in range(3):
        u = html.unescape(s)
        if u == s:
            break
        s = u
    if re.search(r'<[a-zA-Z/][^>]*>', s):
        s = BeautifulSoup(s, 'html.parser').get_text(' ')
    return clean(s)


def split_list(v):
    """'Dinner, Lunch' -> ['Dinner', 'Lunch']; a leading 'and ' is dropped ('Sauces, Dips, and Dressings'). H-13."""
    out = []
    for x in (v if isinstance(v, list) else [v]):
        for part in str(x).split(','):
            part = re.sub(r'^(?:and|&)\s+', '', part.strip(), flags=re.I)
            if part and part not in out:
                out.append(part)
    return out


def largest_from_srcset(srcset):
    best, best_w = None, -1
    for part in re.split(r',\s+', srcset.strip()):
        bits = part.strip().split()
        if not bits:
            continue
        w = int(re.sub(r'\D', '', bits[1]) or 0) if len(bits) > 1 else 0
        if w > best_w:
            best, best_w = bits[0], w
    return best


def take(el, how, sr_only=True):
    if not sr_only and how == 'text' and el.select(SR_ONLY):   # screen-reader copies of a unit: '5 minutes mins' (H-11)
        bare = BeautifulSoup(str(el), 'lxml')
        for t in bare.select(SR_ONLY):
            t.decompose()
        text = clean(joined_text(bare))
        if re.search(r'[^\W\d_]', text):   # the visible text keeps a unit; else the unit is only in the hidden copy
            return text
    if how == 'text':
        text = clean(joined_text(el))
        # markup the page prints as text ('<em>gougères</em>', '&amp;', H-12): the text it stands for
        return plain(text) if re.search(r'&[#a-zA-Z0-9]+;|<[a-zA-Z/][^>]*>', text) else text
    if how == 'tight':   # inline spans split one value (e.g. a scalable yield '<span>1</span>0')
        return clean(el.get_text(''))
    if how == 'content':   # <meta name=... content=...>
        return plain(el.get('content') or '')
    if how == 'img' and el.name == 'meta':
        return clean(el.get('content'))
    if how == 'img':   # largest image URL an <img>/<picture> offers
        img = el if el.name == 'img' else el.find('img')
        pic = el if el.name == 'picture' else el.find_parent('picture')
        for src in ([s.get('srcset') or s.get('data-srcset') for s in pic.find_all('source')] if pic else []) + \
                   ([img.get('srcset'), img.get('data-srcset'), img.get('data-lazy-srcset')] if img else []):
            if src:
                return largest_from_srcset(src)
        if img is not None:
            return img.get('data-src') or img.get('data-lazy-src') or img.get('src')
        return None
    if how.startswith('attr:'):
        return clean(el.get(how[5:]))
    raise ValueError(how)


def field_value(soup, spec, sr_only=True):
    """First alternative that yields a value. Returns (value, alternative index) or (None, None)."""
    for i, alt in enumerate(spec['css']):
        if alt.startswith('ld:'):   # a key of the page's JSON-LD Recipe object, e.g. 'ld:recipeYield', 'ld:author.name'
            raw = ld_values(getattr(soup, 'cct_recipe_ld', None), alt[3:])
        else:
            raw = [take(el, spec.get('take', 'text'), sr_only) for el in soup.select(alt)]
        vals = []
        for v in raw:
            if v and spec.get('strip'):
                w = clean(re.sub(spec['strip'], '', v, flags=re.I))
                # a template's own fix for a doubled unit ('\\s+(\\w+)$') would leave a bare number once the hidden
                # copy is gone (fortheloveofcooking.net, H-11): a time keeps its unit
                cut = v[len(w):] if v.startswith(w) else ''
                v = v if not sr_only and not re.search(r'[^\W\d_]', w) and UNIT_WORD.fullmatch(cut.strip()) else w
            if v and spec.get('drop') and re.search(spec['drop'], v, re.I):
                continue
            if v and v not in vals:
                vals.append(v)
            if vals and not spec.get('many'):
                break
        if vals:
            return (vals if spec.get('many') else vals[0]), i
    return None, None


def ingredients(soup, spec, dropped=None):
    """Rows with their group heading, in document order, from every container match. dropped: a list that receives
    the rows drop_second_list() leaves out of the returned scope."""
    for i, scope in enumerate(spec['scope']):
        boxes = soup.select(scope)
        boxes = [b for b in boxes if not any(o is not b and b in o.descendants for o in boxes)]
        out, group = [], None
        for box in boxes:
            sel = ', '.join(x for x in (spec['rows'], spec.get('headings'), spec.get('prefix')) if x)
            hits = box.select(sel)
            hits = [h for h in hits if not any(o is not h and h in o.descendants for o in hits)]
            heads = {id(h) for h in box.select(spec['headings'])} if spec.get('headings') else set()
            prefixes = {id(h) for h in box.select(spec['prefix'])} if spec.get('prefix') else set()
            pending = ''
            items = []
            for el in hits:
                if spec.get('split_br') and id(el) not in heads and (el.find('br') or '\n' in el.get_text('').strip()):   # rows split by <br> or source lines
                    for br in el.find_all('br'):
                        br.replace_with('\n')
                    items += [(el, clean(line)) for line in el.get_text('').split('\n') if clean(line)]
                else:
                    items.append((el, take(el, spec.get('take', 'text'))))
            for el, text in items:
                if not text:
                    continue
                hm = re.match(spec['heading_regex'], text) if spec.get('heading_regex') else None
                if hm:   # a line that reads as a group heading, e.g. '[u]Crust[/u]:' or 'For the sauce:'. Kept as a row,
                    group = clean(hm.group(1))   # tagged, never removed (PO 13-OCT)
                    out.append({'group': group, 'text': text, 'possible_heading': True})
                    pending = ''
                    continue
                if spec.get('continuation') and out and id(el) not in heads and re.match(spec['continuation'], text):
                    out[-1]['text'] = clean(out[-1]['text'] + ', ' + text)   # a row the site split at a comma, e.g. 'drained'
                    pending = ''
                    continue
                if id(el) in prefixes:   # e.g. an amount held in its own element before the row
                    pending = text
                    continue
                if id(el) in heads:
                    group = re.sub(r':$', '', text)
                elif not (spec.get('skip') and re.search(spec['skip'], text, re.I)):
                    if not (spec.get('skip_groups') and group and re.search(spec['skip_groups'], group, re.I)):
                        row = clean(pending + ' ' + (re.sub(spec['row_strip'], '', text) if spec.get('row_strip') else text))
                        out.append({'group': group, 'text': re.sub(r'(\d) /(\d)', r'\1/\2', row)})
                pending = ''
        kept = drop_second_list(out)
        if kept:
            if dropped is not None and len(kept) < len(out):   # the second list, for the shape test in score.py
                keep = {id(r) for r in kept}
                dropped.extend(r for r in out if id(r) not in keep)
            return kept, i
    return [], None


# A second ingredient list in Chinese or Japanese beside the English list (CURSOR-NON-LATIN-TEMPLATE-CLEANUP-PLAN-
# 08NOV2026.md, "Which rows are dropped"). A Latin word is 2+ Latin letters that are not a unit. A CJK row has hiragana,
# katakana or Han and no Latin word; U+30FB '・' is a bullet, not katakana.
LATIN_WORD = re.compile(r'[A-Za-zÀ-ÖØ-öø-ÿ]{2,}')
CJK_CHAR = re.compile(r'[぀-ゟァ-ヺー-ヿ㐀-鿿]')
SCRIPT_UNITS = {'ml', 'cc', 'cm', 'g', 'kg', 'tbsp', 'tsp', 'cup', 'oz'}


def row_script(text):
    """'cjk', 'latin' (Latin-only) or None (both, or neither)."""
    latin = any(w.lower() not in SCRIPT_UNITS for w in LATIN_WORD.findall(text))
    cjk = bool(CJK_CHAR.search(text))
    return 'cjk' if cjk and not latin else 'latin' if latin and not cjk else None


def _runs(kinds, kind):
    """Indices of rows in a run of 2+ consecutive rows of that kind."""
    idx, start = set(), None
    for k, v in enumerate(kinds + [None]):
        if v == kind and start is None:
            start = k
        elif v != kind and start is not None:
            if k - start >= 2:
                idx.update(range(start, k))
            start = None
    return idx


def drop_second_list(rows):
    """Rows of one scope, in stored order. A CJK row in a run of 2+ CJK rows is dropped when the scope also has a run of
    2+ Latin-only rows (Okinawa, anncoojournal.com, foodiebaker.com). A single CJK row among English rows ('卵 1 個') and
    a CJK list beside a single Latin row ('Wasabi S&B') stay. No later scope is read."""
    kinds = [row_script(r['text']) for r in rows]
    if not _runs(kinds, 'latin'):
        return rows
    drop = _runs(kinds, 'cjk')
    return [r for k, r in enumerate(rows) if k not in drop]


LD_FRACTION = re.compile(r'(?<![\d/])(\d+)(1/2|1/3|2/3|1/4|3/4|1/8|3/8|5/8|7/8)(?![\d/])')


def ld_ingredients(soup):
    """Rows from the JSON-LD recipeIngredient list (template option ingredients.ld_fallback, PO ruling G-v2-8, 21-OCT:
    nytimes.com only, where saved pages were cut off before the ingredient block). NYT writes '1½' as '11/2' there; the
    space is put back ('1 1/2'): on 89,199 NYT lines with both lists this changed 7 lines, all then equal to the page."""
    obj = getattr(soup, 'cct_recipe_ld', None) or recipe_ld(soup) or {}   # load() drops <script> after reading it
    lines = obj.get('recipeIngredient') or []
    return [{'group': None, 'text': LD_FRACTION.sub(r'\1 \2', clean(x)), 'source': 'jsonld'}
            for x in lines if isinstance(x, str) and clean(x)]


def recipe_ld(soup):
    """The page's first JSON-LD Recipe object (lists and @graph searched), or None."""
    for s in soup.find_all('script', type=re.compile(r'ld\+json', re.I)):
        try:
            stack = [json.loads(s.string or s.get_text() or '', strict=False)]
        except ValueError:
            continue
        while stack:
            o = stack.pop(0)
            if isinstance(o, list):
                stack += o
            elif isinstance(o, dict):
                t = o.get('@type')
                if 'Recipe' in (t if isinstance(t, list) else [t]):
                    return o
                if o.get('@graph'):
                    stack.append(o['@graph'])
    return None


def ld_values(obj, path):
    """Values at a dotted key path; lists are followed at every step. An object gives its url, else its name."""
    vals = [obj] if obj else []
    for key in path.split('.'):
        vals = [x[key] for v in vals for x in (v if isinstance(v, list) else [v]) if isinstance(x, dict) and key in x]
    out = []
    for v in vals:
        for x in (v if isinstance(v, list) else [v]):
            if isinstance(x, dict):
                x = x.get('url') or x.get('contentUrl') or x.get('name')
            if isinstance(x, (str, int, float)) and not isinstance(x, bool):
                x = plain(x)
                if x:
                    out.append(x)
    return out


def load(page, noscript_images=False):
    """The page with DROP elements removed. noscript_images: each <noscript> is replaced by the <img> and <picture>
    elements it holds, in place, so the template's selectors find them (NOSCRIPT_FIELDS)."""
    raw = gzip.open(page['path']).read().decode('utf-8', 'replace')
    try:
        soup = BeautifulSoup(raw, 'lxml')
    except ValueError:   # HTML lxml rejects (recipegirl.com, H-3): Python's own parser
        soup = BeautifulSoup(raw, 'html.parser')
    ld_obj = recipe_ld(soup)   # read before scripts are dropped
    if noscript_images:
        for t in soup('noscript'):
            keep = [x for x in t.find_all(['picture', 'img']) if not (x.name == 'img' and x.find_parent('picture') in t.descendants)]
            for x in keep:
                x['data-cct-noscript'] = '1'
            if keep:
                t.replace_with(*keep)
    soup.cct_has_noscript_img = any(t.find('img') for t in soup('noscript'))
    for t in soup(DROP):
        t.decompose()
    soup.cct_recipe_ld = ld_obj
    return soup


def apply(page, template):
    soup = load(page)
    rec = {'url': page['url'], 'domain': page['domain'], 'split': page['split'], 'html_sha256': page['html_sha256'],
           'template_version': template['version'], 'fields': {}, 'alternative': {}}
    second = []
    rows, alt = ingredients(soup, template['ingredients'], second)
    if second:   # not stored; score.py counts them in the shape test only
        rec['second_list_rows'] = [r['text'] for r in second]
    if not rows and template['ingredients'].get('ld_fallback'):
        rows = ld_ingredients(soup)
        alt = len(template['ingredients']['scope']) if rows else None
    rec['fields']['ingredients'] = rows
    rec['alternative']['ingredients'] = alt
    if template.get('method'):   # method text for the checks, where the page text after the rows is not the method
        rec['method_text'] = ' '.join(clean(e.get_text(' ')) for css in template['method']['css'] for e in soup.select(css))
    for f in FIELDS:
        spec = template['fields'].get(f)
        v, alt = field_value(soup, spec, sr_only=f not in TIME_FIELDS) if spec else (None, None)
        if f in LIST_FIELDS and v:
            v = split_list(v)
        if f == 'image_url' and v:   # relative and protocol-relative paths resolved against the page URL
            v = urljoin(page['url'], v)
        rec['fields'][f] = v
        rec['alternative'][f] = alt
        if v is None and spec and spec.get('absent_if_unmatched'):   # page-wide search found nothing: absent on page
            rec.setdefault('absent_on_page', []).append(f)
    # A lazy-loading page can hold the photo, or its alt text, only inside <noscript>, which DROP removes (thekitchn.com,
    # PO go 20-OCT). Fields left empty are retried with the <noscript> images kept; a value found is never replaced.
    retry = [f for f in NOSCRIPT_FIELDS if rec['fields'][f] is None and template['fields'].get(f)]
    if retry and soup.cct_has_noscript_img:
        soup2 = load(page, noscript_images=True)
        for f in retry:
            if f == 'image_alt':   # only the captured photo's own alt: the next <noscript> image is another recipe's
                if not rec['fields']['image_url']:   # (thekitchn.com coconut-and-mango-rice: "Boozy Campari Citrus Pops")
                    continue
                import checks
                keys = checks._photo_keys(rec['fields']['image_url'])
                for x in soup2.select('[data-cct-noscript]'):
                    if not any(k in str(x) for k in keys):
                        x.decompose()
            v, alt = field_value(soup2, template['fields'][f])
            if f == 'image_url' and v:
                v = urljoin(page['url'], v)
            if v is not None:
                rec['fields'][f], rec['alternative'][f] = v, alt
                if f in rec.get('absent_on_page', []):
                    rec['absent_on_page'].remove(f)
    return rec


def ld(v):
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return v


def check_line(page, rec):
    f = rec['fields']
    n_ld = len(ld(page['ld_ingredients']) or page.get('stored_rows') or [])
    ref_name = page['ld_name'] or (page.get('stored') or {}).get('recipe_name') or ''
    groups = sorted({r['group'] for r in f['ingredients'] if r['group']})
    return (f"{page['url'][-45:]:45} name={'=' if clean(f['recipe_name']).lower() == clean(ref_name).lower() else repr((f['recipe_name'] or '')[:30])} "
            f"ing={len(f['ingredients'])}/ld{n_ld} grp={len(groups)} img={'y' if f['image_url'] else '-'}"
            f"{'(ld)' if page['ld_image'] else ''} auth={(f['author_name'] or '-')[:18]!r} serv={(f['servings'] or '-')[:18]!r} "
            f"tot={(f['total_time'] or '-')[:12]!r} cat={len(f['recipe_category'] or [])} cui={len(f['recipe_cuisine'] or [])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('domain')
    ap.add_argument('--split', default='discovery')
    ap.add_argument('--limit', type=int)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    template = json.load(open(PILOT / 'templates' / f'{a.domain}.json'))
    pages = [p for p in json.load(open(MANIFEST))['pages'] if p['domain'] == a.domain and p['split'] == a.split]
    pages = pages[:a.limit] if a.limit else pages
    out = PILOT / 'runs' / f'{a.domain}-{a.split}.jsonl'
    out.parent.mkdir(exist_ok=True)
    with open(out, 'w') as fh:
        for p in pages:
            rec = apply(p, template)
            fh.write(json.dumps(rec, ensure_ascii=False) + '\n')
            if a.check:
                print(check_line(p, rec))
    print(f'{len(pages)} pages -> {out}')


if __name__ == '__main__':
    main()
