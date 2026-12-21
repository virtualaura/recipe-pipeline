"""Ingredient checks per page (PO rulings, 13-OCT). No model call. Read-only on sources.

  end check     after the last captured row, an amount-led line (extract_all.AMOUNT) before the method or prose means
                a missed section: 'amount_after'. A method heading (END_HEAD) or prose (12+ words or ending '.', the
                extract_all._block_after rule) confirms the end: 'confirmed'. 'unlocated': the last row is not found in
                the page text. 'unconfirmed': neither seen within END_WINDOW lines.
  method check  foods named in the method text (dictionary of count_ingredients_lines.py) must appear in the rows.
                Method text: the template's 'method' selector, else the page's JSON-LD recipeInstructions, else the page
                text after the confirmed end.
  title foods   foods in the title missing from the rows. Indicator only, never a gate.
  is_raw        extract_all.raw_flag on the method text.
  possible headings  indices of rows that read as group headings. Tag only; rows are never removed.

Ingredients pass when rows exist, the shape is not one blob, the end check is 'confirmed' and the method check finds
no unlisted food.
"""
import gzip
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

import lxml.html

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'phase4/tests/count-ingredients-lines'))

from phase4.extract_all import AMOUNT, END_HEAD, GROUP, JUNK_LINE, clean_title, page_text, raw_flag  # noqa: E402
from phase4.lines import normalise  # noqa: E402
import count_ingredients_lines as cil  # noqa: E402
from apply import _runs, row_script  # noqa: E402

RECIPE_CONTROL = re.compile(r'^(print|download|save|share|pin|rate)( this)? recipe$', re.I)
NON_FOOD = re.compile(r'\btea[\s-]?(towel|light|cloth)s?\b', re.I)
RECIPE_LD = re.compile(r'"@type"\s*:\s*(\[[^\]]*)?"Recipe"')   # a Recipe object in the saved HTML's JSON-LD
# Lines after the list that start with an amount but are not ingredients (17-OCT: sanitarium.com '1200 kJ',
# mykitchendiaries.com '255 Recipes', oetker.co.uk '60 minutes', yumecipe.com 'oz', foodious.com '64880b-f990b7').
NOT_ROW = re.compile(r'^(?:[\d.,]+\s*(?:kj|kcal|cal|calories)\b.*|[\d,]+\s+(?:recipes?|reviews?|ratings?|comments?|servings?|'
                     r'portions?|people|views?|likes?|saves?)\b.*|[\d.]+\s*(?:-\s*[\d.]+\s*)?(?:minutes?|mins?|hours?|hrs?|h|m)\.?|'
                     r'(?:cups?|oz|ounces?|tsp|teaspoons?|tbsp|tablespoons?|g|kg|mg|ml|milliliters?|millilitres?|l|liters?|litres?|'
                     r'lb|lbs|pounds?|grams?|pcs|pieces?|metric|us|imperial)(?:,\s*(?:weight|volume))?|'
                     r'[\d.]+\s*(?:g|mg|kcal|kj|%)|[0-9a-f]{6}-[0-9a-f]{6})$', re.I)   # '4 g': a nutrition value on its own line
HEAD_MARK = re.compile(r'\s*[¶#]+\s*$')
EQUIPMENT_HEAD = re.compile(r'^(?:cookware|equipment|kitchen equipment|tools|kitchen tools|utensils)\s*:?$', re.I)
END_WINDOW = 40          # lines scanned after the last captured row
METHOD_LINES = 60        # page-text method window, as extract_all.text_block
# Words the dictionary holds that a method uses for a prepared mixture or plain water, not a listed food.
GENERIC = {'water', 'cold water', 'hot water', 'warm water', 'ice water', 'lukewarm water', 'room temperature water',
           'boiling water', 'dessert', 'ice', 'ice cubes', 'dough', 'meat', 'fish', 'fruit', 'vegetable', 'vegetables', 'veggies',
           'herbs', 'juice', 'nuts', 'shells', 'pipe', 'pea', 'mince', 'crumble', 'poke', 'punch', 'spritz', 'shot',
           'candied'}
SEASONING = {'salt', 'pepper', 'black pepper', 'ground black pepper', 'ground pepper', 'sea salt', 'kosher salt',
             'white pepper', 'salt and pepper'}
# A dictionary term used as equipment ('muffin tin', 'cookie sheet') or as a verb ('cream the butter') is not a food.
EQUIPMENT = re.compile(r'\s*(tins?|pans?|sheets?|cups|liners?|plates?|dish(es)?|cutters?|scoops?|moulds?|molds?|'
                       r'boards?|knife|knives|trays?|racks?|makers?|processor|machines?|bowls?|paper|irons?|bags?|'
                       r'press|skillet|spatula|thermometer|grinders?|mill|stone|crocks?|jars?|maker|cases|holes?|'
                       r'sticks? (?:blender|mixer))\b')
VERBISH = {'cream', 'mince', 'crumble', 'poke', 'punch', 'spritz', 'shot', 'candied', 'stock', 'brine', 'zest',
           'juice', 'toast', 'oil', 'butter', 'flour', 'salt', 'pepper', 'dust', 'glaze', 'ice', 'frost'}
VERB_NEXT = re.compile(r'\s*(the|together|until|it|them|into|well|lightly|finely|down|over|on top|up|a|an|each|both|'
                       r'with|in|your|half|any|all|evenly|generously|liberally)\b')
NUTRIENT = re.compile(r'\b(calories|kcal|carbs|carbohydrates?|cholesterol|sodium|protein|fat|fibre|fiber|sugars?)\b', re.I)
STEP = re.compile(r'^(?:step\s*)?\d{1,2}[.):]\s+[A-Za-z]', re.I)   # '1. Preheat the oven ...': a numbered method step
_TRIE = None


def trie():
    global _TRIE
    if _TRIE is None:
        _TRIE = cil.dictionary(ROOT / 'input')
    return _TRIE


def foods(text):
    """Dictionary terms in the text, longest match first, as count_ingredients_lines.ingredient_count finds them."""
    t, node0, out, i = cil.normalize(text or ''), trie(), [], 0
    while i < len(t):
        if i and (t[i - 1].isalnum() or t[i - 1] == '_'):
            i += 1
            continue
        node, j, end = node0, i, None
        while j < len(t) and t[j] in node:
            node = node[t[j]]
            j += 1
            if None in node and (j == len(t) or not (t[j].isalnum() or t[j] == '_')):
                end = j
        if end:
            term, rest = t[i:end], t[end:end + 30]
            if not EQUIPMENT.match(rest) and not (term in VERBISH and i and VERB_NEXT.match(rest)
                                                  and not re.search(r'\b(the|of|and|with|or|some)\s*$', t[max(0, i - 8):i])):
                out.append(term)
            i = end
        else:
            i += 1
    return out


# Method context rules (PO, 16-OCT: pan fat, garnish and optional foods are not blockers; review of the 232 validator pages).
SKIP_SENTENCE = re.compile(r'^\s*(?:to )?serve\b|\b(serve[sd]?\b[^.]{0,40}\b(?:with|on|over|alongside)|for serving|to serve|'
                           r'serving suggestion|garnish\w*|if (?:desired|you like|you wish|preferred|using|you want)|'
                           r'optional(?:ly)?|to taste|you can (?:also )?(?:add|use|swap|substitute|top)|substitut\w*|'
                           r'instead of|sometimes i|i like to|decorat\w*|enjoy\w*|perfect (?:for|with)|pair\w* (?:well )?with|'
                           r'accompan\w*|on the side|a side of|leftovers?|store\w*)\b', re.I)
PAN_FAT = {'oil', 'olive oil', 'vegetable oil', 'canola oil', 'sunflower oil', 'cooking oil', 'frying oil', 'butter',
           'cooking spray', 'nonstick spray', 'non-stick spray', 'coconut oil', 'ghee', 'lard', 'rapeseed oil', 'neutral oil'}
PAN_CONTEXT = re.compile(r'\b(grease[ds]?|greasing|spray(?:ed)?|brush(?:ed)? (?:the |a )?(?:pan|tin|dish|tray|grill)|heat|fry|'
                         r'frying|saut[eé]|pan|skillet|tin|wok|griddle|dish|tray|sheet|ramekins?|cups|moulds?|molds?|'
                         r'lightly (?:oil|butter)|line[ds]?)\b', re.I)
# A dish made in the method, or the dish being baked, named as a word ('blend the chilled custard', 'bake until the
# rolls are golden'): skipped unless it is a bought product (BOUGHT).
MADE = {'sauce', 'dressing', 'vinaigrette', 'frosting', 'icing', 'glaze', 'slaw', 'dough', 'batter', 'syrup', 'marinade',
        'salad', 'filling', 'topping', 'crust', 'custard', 'guacamole', 'gravy', 'caramel', 'ganache', 'crumble',
        'streusel', 'mixture', 'rub', 'cookies', 'cookie', 'rolls', 'buns', 'shortbread', 'brownies', 'brownie', 'cake',
        'cakes', 'muffins', 'pie', 'tart', 'loaf', 'bars', 'pizza', 'cupcakes', 'granola', 'jam', 'bread'}
BOUGHT = {'soy sauce', 'fish sauce', 'hot sauce', 'worcestershire sauce', 'tomato sauce', 'oyster sauce', 'hoisin sauce',
          'bbq sauce', 'barbecue sauce', 'sriracha sauce', 'chili sauce', 'pasta sauce', 'marinara sauce', 'pizza sauce',
          'maple syrup', 'golden syrup', 'corn syrup', 'chocolate syrup', 'pie crust', 'pizza dough', 'cookie dough',
          'salad dressing', 'ranch dressing', 'caesar dressing', 'italian dressing', 'teriyaki sauce', 'enchilada sauce',
          'pizza crust', 'graham cracker crust', 'bread crumbs', 'cake mix', 'brownie mix', 'salad leaves'}
# Made only with a 'make'-type word, as these are often bought.
MADE_IF_CONTEXT = {'pesto', 'salsa', 'stock', 'paste', 'puree', 'cream', 'whipped cream', 'brine', 'pastry'}
MADE_CONTEXT = re.compile(r'\b(make|making|prepare|preparing|for the|to make|assemble|recipe below|recipes below|see below|'
                          r'homemade|from above|reserved|prepared)\b', re.I)
COMPARE = re.compile(r'\b(resembl\w*|consistency of|texture of|looks? like|like|the size of|as thick as)\s+(?:\w+\s+){0,2}\w+|'
                     r'\binto\s+(?:[\d/½¼¾.]+\s*(?:-?inch|cm|mm)?\s+)?(?:\w+\s+)?(?:steaks?|strips|cubes|chunks|pieces|rounds|'
                     r'slices|wedges|ribbons|noodles|fillets|balls|patties|logs)\b', re.I)
VARIANTS = [(r'yoghurt', 'yogurt'), (r'chill?i(?:es)?\b|chiles?\b|chilies\b', 'chili'), (r'red (?:chili|pepper) flakes', 'red pepper flakes'),
            (r'\bbroth\b', 'stock')]
KIND = {   # a method word is listed when a kind of it is
    'lettuce': 'romaine iceberg cos butterhead gem', 'chili': 'chipotle jalapeno serrano ancho guajillo poblano habanero arbol pasilla',
    'soy': 'tamari shoyu', 'sweetener': 'stevia xylitol erythritol swerve monk', 'parsnips': 'panais'}


def _variants(t):
    for a, b in VARIANTS:
        t = re.sub(a, b, t)
    return t


def method_unlisted(method, rows_text, dish):
    """Foods named in the method and not in the rows, after the context rules: sentences of serving, garnish and
    options are skipped; pan fat in a pan context; a dish made in the method ('make the vinaigrette'); a comparison
    ('resembles breadcrumbs')."""
    rows_v, out = _variants(rows_text), set()
    for sent in re.split(r'(?<=[.!?;])\s+|\n+', method):
        if not sent.strip() or SKIP_SENTENCE.search(sent):
            continue
        sent = COMPARE.sub(' ', sent)
        pan, made = bool(PAN_CONTEXT.search(sent)), bool(MADE_CONTEXT.search(sent))
        for f in foods(' ' + sent):   # a leading space keeps a sentence-initial verb ('Butter the pan') a verb
            last = f.split()[-1]
            if f in GENERIC or f == 'sweetener' and 'sugar' in rows_v or (pan and f in PAN_FAT) or \
                    (f not in BOUGHT and (f in MADE or last in MADE)) or (made and (f in MADE_IF_CONTEXT or last in MADE_IF_CONTEXT)):
                continue
            fv = _variants(f)
            if any(re.search(r'\b' + k + r'\b', rows_v) for k in KIND.get(fv.split()[-1], '').split()):
                continue
            if not listed(fv, rows_v) and not listed(f, dish):
                out.add(f)
    return sorted(out)


ROW_WORDS = re.compile(r'(?:[\d/½¼¾⅓⅔⅛.,()-]+|cups?|c|tbsps?|tablespoons?|tsps?|teaspoons?|oz|ounces?|lbs?|pounds?|g|grams?|kg|ml|l|'
                       r'litres?|liters?|pinch(?:es)?|dash(?:es)?|cans?|tins?|packages?|pkgs?|sticks?|slices?|pieces?|'
                       r'bunch(?:es)?|sprigs?|handfuls?|large|medium|small|heaping|level|minced|chopped|diced|sliced|grated|'
                       r'crushed|peeled|divided|finely|roughly|thinly|freshly|fresh|softened|melted|beaten|to|taste|and|or|of|a|'
                       r'about|plus|more|extra|for|serving|optional|halved|quartered|cubed|shredded|ground|whole|cut|into|'
                       r'inch|cm|pieces|trimmed|rinsed|drained|packed|room|temperature)', re.I)


def _only_amount_and_prep(row):
    """'2 cups, chopped': amount, unit and preparation words only; the food word is missing from the row. `cloves` is a food: '2 cloves, minced' stays in (PO 04-NOV, P5-R69)."""
    words = re.findall(r"[\w½¼¾⅓⅔⅛/.'-]+", row)
    return bool(words) and all(ROW_WORDS.fullmatch(w) for w in words)


def norm(s):
    return re.sub(r'[^0-9a-z]+', '', unicodedata.normalize('NFKC', html.unescape(s or '')).casefold())


def _stem(w):
    return re.sub(r'(ies|es|s|y)$', '', w) if len(w) > 3 else w   # 'raspberry' and 'raspberries' share 'raspberr'


DERIVED = {'yolk': 'egg', 'egg yolk': 'egg', 'egg white': 'egg'}   # a part of a listed food, e.g. the yolks of boiled eggs
CATEGORY = {   # a generic word in the method is listed when a kind of it is, e.g. 'cheese' and 'cheddar'
    'cheese': 'cheddar parmesan parmigiano mozzarella feta ricotta gruyere pecorino jack gouda brie provolone halloumi '
              'mascarpone swiss emmental fontina manchego asiago colby havarti queso paneer camembert stilton gorgonzola '
              'burrata cotija leicester wensleydale comte',
    'bread': 'baguette ciabatta sourdough brioche focaccia pita pitta naan bun roll loaf toast challah rye bagel',
    'pasta': 'spaghetti penne linguine fettuccine pappardelle rigatoni macaroni fusilli farfalle orzo lasagna lasagne '
             'tagliatelle ziti orecchiette noodle shell tortellini ravioli paccheri bucatini capellini rotini cavatappi',
    'stock': 'broth bouillon', 'broth': 'stock bouillon',
    'greens': 'kale spinach chard lettuce arugula rocket collard cabbage watercress',
}


def _fold(s):
    return ''.join(ch for ch in unicodedata.normalize('NFKD', s) if not unicodedata.combining(ch))   # 'jalapeño' = 'jalapeno'


def listed(food, rows_text):
    """A food counts as listed when it, or one of its words that is itself a dictionary term, is in the rows."""
    food, rows_text = _fold(food), _fold(rows_text)
    def has(term):
        return re.search(r'\b' + re.escape(_stem(term)) + r'(s|es|ies|y|e)?\b', rows_text) is not None
    if _stem(food) in DERIVED and has(DERIVED[_stem(food)]):
        return True
    if food in CATEGORY and any(has(m) for m in CATEGORY[food].split()):
        return True
    if has(food) or re.sub(r'[\s-]', '', _stem(food)) in re.sub(r'[\s-]', '', rows_text):   # 'corn starch' = 'cornstarch'
        return True
    words = food.split()
    return len(words) > 1 and any(len(w) > 2 and foods(w) == [w] and w not in GENERIC and has(w) for w in words)


def _matches(row, line):
    r, l = norm(row), norm(line)
    if not r or not l:
        return False
    return r == l or (len(r) >= 4 and r in l) or (len(l) >= 4 and (r.startswith(l) or r.endswith(l)) and len(l) >= 0.5 * len(r))


def locate_end(rows, lines):
    """Index in lines of the last captured row, matching rows in order. None when no row is found."""
    cur, last = 0, None
    for row in rows:
        for k in range(cur, len(lines)):
            if _matches(row, lines[k]):
                cur, last = k + 1, k
                break
    return last


def copy_end(rows, lines, k):
    """Index of the last line of a repeat of the captured rows that starts at line k, else None. The list printed twice
    (mobile and desktop copies, or a print copy) is one list (Mirror backfill R14; PO go G-1 a, 18-OCT): 80% or more of
    the rows found again in order, at most 6 lines apart, the first of them at line k."""
    s = next((i for i in range(min(3, len(rows))) if _matches(rows[i], lines[k])), None)
    if s is None or len(rows) - s < 2:
        return None
    cur, hit, last = k, 0, None
    for row in rows[s:]:
        for j in range(cur, min(len(lines), cur + 6)):
            if _matches(row, lines[j]):
                cur, hit, last = j + 1, hit + 1, j
                break
    return last if hit >= 0.8 * (len(rows) - s) else None


def end_check(rows, lines):
    """(state, detail, index where the method text starts)."""
    last = locate_end(rows, lines)
    if last is None:
        return 'unlocated', None, None
    tail = norm(rows[-1])
    while last + 1 < len(lines) and norm(lines[last + 1]) and norm(lines[last + 1]) in tail:   # row split over lines
        last += 1
    control, repeated, k, stop = None, '', last, min(len(lines), last + 1 + END_WINDOW)
    # rows with an English run of 2+: a Chinese/Japanese line beside another one is the second list apply.py
    # drop_second_list() leaves out (anncoojournal.com: English list, then the Chinese list), not a missed section
    two_lists = bool(_runs([row_script(r) for r in rows], 'latin'))
    while k + 1 < stop:
        k += 1
        line = lines[k]
        if two_lists and row_script(line) == 'cjk' and any(
                0 <= j < len(lines) and row_script(lines[j]) == 'cjk' for j in (k - 1, k + 1)):
            stop = min(len(lines), max(stop, k + 1 + END_WINDOW))
            continue
        head = HEAD_MARK.sub('', line)   # 'Instructions ¶': a heading anchor mark (nicholaswilde.io, 16-OCT)
        if END_HEAD.match(head):
            return 'confirmed', f'{repeated}method heading: {line[:60]}', k
        if EQUIPMENT_HEAD.match(head):   # an equipment list after the ingredients is not a missed section
            return 'confirmed', f'{repeated}equipment heading: {line[:60]}', k
        if RECIPE_CONTROL.match(line.strip()):   # a button after the card, e.g. 'Download Recipe'; an amount line
            control = control or (f'recipe control: {line[:60]}', k)   # later in the window still fails the page
            continue
        if JUNK_LINE.match(line.strip()) or len(NUTRIENT.findall(line)) >= 2 or NOT_ROW.match(line.strip()):
            continue   # nutrition, energy, counts, bare times, unit toggles, ids: not an ingredient
        if STEP.match(line) and (len(line.split()) >= 8 or line.endswith('.')):
            return 'confirmed', f'{repeated}numbered step: {line[:60]}', k
        if AMOUNT.match(normalise(line)):
            end = copy_end(rows, lines, k)
            if end is None:
                return 'amount_after', line[:120], None
            repeated = f'list repeated at line {k}; '   # scan on after the copy
            k, stop = end, min(len(lines), end + 1 + END_WINDOW)
            continue
        if len(line.split()) >= 12 or line.endswith('.'):
            return 'confirmed', f'{repeated}prose: {line[:60]}', k
    if control:
        return 'confirmed', repeated + control[0], control[1]
    return 'unconfirmed', None, None


def _prose(line):
    return len(line.split()) >= 8 or line.endswith('.')


def text_method(lines, start):
    """Prose lines from the confirmed end; stops at the first run of 3 short lines (times, comments, related links)."""
    out, short = [], 0
    for line in lines[start:start + METHOD_LINES]:
        if _prose(line):
            out.append(line)
            short = 0
        elif out:
            short += 1
            if short >= 3:
                break
    return ' '.join(out)[:6000]


def ld_method(page):
    v = page.get('ld_instructions')
    try:
        v = json.loads(v) if isinstance(v, str) and v[:1] in '[{"' else v
    except ValueError:
        pass
    out = []

    def walk(x):
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            walk(x.get('text') or x.get('itemListElement') or x.get('name') or '')
    walk(v)
    return re.sub(r'<[^>]+>', ' ', html.unescape(' '.join(out))).strip()


def possible_headings(rows):
    return [i for i, r in enumerate(rows) if r.get('possible_heading') or (
        not AMOUNT.match(normalise(r['text'])) and (GROUP.match(r['text']) or
                                                    (r['text'].endswith(':') and len(r['text'].split()) <= 6)))]


# Page-text markers for Cat2 fields (17-OCT): a field the template did not capture and no JSON-LD covers is 'missed'
# when the page shows its marker, else 'not_found' (PO 16-OCT: record that it was looked for).
# 'per serving' (nutrition) and 'for serving' (garnish rows) do not show servings (PO go G-1 c, 18-OCT)
SERV_MARK = re.compile(r'(?<!per )(?<!for )\b(?:serves|servings?|yields?|makes|portions?)\b', re.I)
# A servings label holding 'N/A', a dash or a time: the page shows no servings for the recipe (PO go G-1 d, 18-OCT;
# bonapetite.com 'Servings / N/A')
SERV_EMPTY = re.compile(r'^(?:servings?|serves|yields?)\s*:?\s*\n?\s*(?:n/?a|none|-+|—|\d+\s*(?:min|mins|minutes|hours?|hrs?)\b.*)$',
                        re.I | re.M)
CREDIT_MARK = re.compile(r'\b(?:photo(?:graph(?:y|s)?)?\s*(?:by|credit|:)|image\s*(?:by|credit)|credit\s*:|courtesy of)|©', re.I)
AUTHOR_MARK = re.compile(r"\b(?:[Bb]y\s+[A-Z][\w.'-]+|[Rr]ecipe by|[Ww]ritten by|[Pp]osted by|[Aa]uthor\b)")
IMG_TAG = re.compile(r'<img\b[^>]*>', re.I)
# Footer elements: <footer>, role=contentinfo, or an id or class containing 'footer'. An element holding the h1 is never
# a footer (a page-wide wrapper class such as 'has-footer').
FOOTER = ("//footer | //*[@role='contentinfo'] | //*[contains(translate(@id, 'FOOTER', 'footer'), 'footer')]"
          " | //*[contains(translate(@class, 'FOOTER', 'footer'), 'footer')]")


def text_without_footer(raw):
    """Page text lines without the footer (PO, 17-OCT: photo credit, author and servings are not looked for in the
    footer)."""
    try:
        doc = lxml.html.fromstring(raw.encode('utf-8', 'replace'))
    except Exception:   # unparseable page: the whole text, as before
        return page_text(raw)
    for el in doc.xpath(FOOTER):
        if el.tag in ('html', 'body') or el.getparent() is None or el.xpath('.//h1'):
            continue
        el.drop_tree()
    return page_text(lxml.html.tostring(doc, encoding='unicode'))
ALT = re.compile(r'\balt\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', re.I)


PICTURE = re.compile(r'<picture\b.*?</picture>', re.I | re.S)


def _photo_keys(image_url):
    """Substrings that identify the photo in the HTML: the file name without size suffix and extension, and the last
    two path segments (a short name such as 'v2.webp' or a fetch URL ending in an id)."""
    path = image_url.split('?')[0].rstrip('/')
    base = re.sub(r'(-\d+x\d+)?\.\w{3,4}$', '', path)
    segs = [x for x in base.split('/') if x]
    keys = [k for k in (segs[-1] if segs else '', '/'.join(segs[-2:]), '/'.join(segs[-3:])) if len(k) >= 6]
    return keys


def image_alt_on_page(raw, image_url):
    """True: an <img> of the captured photo (or the <img> of a <picture> holding it) has alt text. False: every such
    <img> has an empty or no alt, or the photo is in the page only outside an <img> (meta, JSON-LD), so no alt is shown
    (PO, 16-OCT: recorded as not found). None: the photo is not found in the HTML."""
    if not image_url:
        return None
    keys = _photo_keys(image_url)
    if not keys:
        return None
    tags = [t for t in IMG_TAG.findall(raw) if any(k in t for k in keys)]
    tags += [m for b in PICTURE.findall(raw) if any(k in b for k in keys) for m in IMG_TAG.findall(b)]
    if not tags:
        return False if any(re.search(r'<meta\b[^>]*' + re.escape(k), raw, re.I) for k in keys) else None
    alts = [next((g for g in m.groups() if g is not None), '') if (m := ALT.search(t)) else '' for t in tags]
    return any(a.strip() for a in alts)


def category_on_page(page, lines):
    """True when a JSON-LD category or cuisine value is in the visible page text; False otherwise (none on the page)."""
    vals = []
    for k in ('ld_category', 'ld_cuisine'):
        v = page.get(k)
        try:
            v = json.loads(v) if isinstance(v, str) and v[:1] in '["' else v
        except ValueError:
            pass
        vals += v if isinstance(v, list) else [v] if v else []
    vals = [x.strip().casefold() for v in vals for x in str(v).split(',') if len(x.strip()) > 2]
    text = ' '.join(lines).casefold()
    return any(re.search(r'\b' + re.escape(v) + r'\b', text) for v in vals)


def run(page, rec, raw=None):
    """The checks for one page; raw is the page HTML when already read."""
    raw = raw if raw is not None else gzip.open(page['path']).read().decode('utf-8', 'replace')
    rows = rec['fields']['ingredients']
    texts = [r['text'] for r in rows]
    lines = page_text(raw)
    end, detail, start = end_check(texts, lines) if texts else ('no_rows', None, None)
    if texts and all(r.get('source') == 'jsonld' for r in rows):   # apply.ld_ingredients: the page was saved cut off
        end, detail, start = 'confirmed', 'jsonld list (G-v2-8)', None   # before its list; JSON-LD holds it whole (nytimes.com)
    method, source = rec.get('method_text') or '', 'template'
    if not method:
        method, source = ld_method(page), 'jsonld'
    if not method:
        method, source = (text_method(lines, start), 'page_text') if start is not None else ('', 'none')
    rows_text = ' ' + cil.normalize(' '.join(texts)) + ' '
    title = clean_title(rec['fields'].get('recipe_name') or page.get('ld_name') or page.get('title'))
    dish = ' ' + cil.normalize(title or '') + ' '   # the dish itself ('bake the pudding') is not an ingredient
    method = NON_FOOD.sub(' ', method)   # 'a warm tea towel' names no food
    unlisted = method_unlisted(method, rows_text, dish)
    # Diagnostic only: an unlisted food in an amount-led page line no row matches points to a template miss;
    # otherwise the page itself does not list it.
    others = ' ' + cil.normalize(' '.join(l for l in lines if AMOUNT.match(normalise(l)) and not STEP.match(l)
                                          and not any(_matches(t, l) for t in texts))) + ' '
    on_page = [f for f in unlisted if listed(f, others)]
    title_missing = sorted({f for f in foods(title or '') if f not in GENERIC and not listed(f, rows_text)})
    is_raw, basis = raw_flag(method, title)
    # Salt and pepper named only in the method pass (PO, 14-OCT). A food the page does not list in any ingredient line
    # is the site's omission, not a template miss (PO, 16-OCT): only foods in an unmatched amount-led line fail.
    # A row with an amount and no food word ('2 cups, chopped') lost its food: an unlisted food then fails the page too.
    foodless = [t for t in texts if AMOUNT.match(normalise(t)) and _only_amount_and_prep(t)]
    beyond = [f for f in unlisted if f not in SEASONING and (f in on_page or foodless)]
    method_state = 'no_method' if not method else 'unlisted_food' if beyond else 'clean'
    text = '\n'.join(text_without_footer(raw))   # markers for Cat2 fields: footer excluded (PO, 17-OCT)
    serv_empty = bool(SERV_EMPTY.search(text))
    # An image known only from join.db is not on the page when its file name is nowhere in the HTML (PO go G-1 b, 18-OCT)
    stored_img = (page.get('stored') or {}).get('image_url')
    keys = _photo_keys(stored_img) if stored_img else []
    return {'servings_marker': bool(SERV_MARK.search(text)) and not serv_empty, 'servings_label_empty': serv_empty,
            'stored_image_on_page': any(k in raw for k in keys) if keys else None,
            'credit_marker': bool(CREDIT_MARK.search(text)),
            'author_marker': bool(AUTHOR_MARK.search(text)),
            'image_alt_on_page': image_alt_on_page(raw, rec['fields'].get('image_url')),
            'category_on_page': category_on_page(page, lines),
            'end_check': end, 'end_detail': detail, 'method_source': source, 'method_check': method_state,
            'method_unlisted': unlisted[:20], 'method_unlisted_on_page': on_page[:20], 'rows_without_food': foodless[:5],
            'method_unlisted_beyond_seasoning': beyond[:20], 'title_foods_missing': title_missing, 'is_raw': is_raw,
            'is_raw_basis': basis, 'possible_heading_rows': possible_headings(rows),
            'ingredients_pass': bool(texts) and end == 'confirmed' and method_state == 'clean',
            'html_recipe_ld': bool(RECIPE_LD.search(raw))}
