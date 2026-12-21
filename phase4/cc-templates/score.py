"""Score template output per page; write one CSV per domain plus a summary JSON. No model call. Read-only on sources.

Independent evidence per page, from the frozen manifest: the page's JSON-LD values and the stored (join.db)
ingredient count recorded as ingredient_evidence.stored_n. A check passing is evidence, not validation.

    python3 phase4/cc-templates/score.py [--split evaluation]
"""
import argparse
import csv
import html
import json
import re

from apply import PILOT as HERE, MANIFEST

DOMAINS = ('epicurious.com', 'tasteofhome.com', 'bonappetit.com', 'bbc.co.uk', 'pinchofyum.com')
SITE = {'epicurious.com': 'epicurious', 'tasteofhome.com': 'taste of home', 'bonappetit.com': 'bon app',
        'bbc.co.uk': 'bbc', 'pinchofyum.com': 'pinch of yum'}
# Measures without numbers ('A dash', 'A splash of olive oil', 'Lime wedges', 'As needed', 'a pour of') count as units,
# so such lists are not one blob (PO go G-1 e, 18-OCT: "ok to fix ... add handful, pour")
UNIT = re.compile(r'\d|[¼½¾⅓⅔⅛]|\b(cups?|tbsp|tsp|tablespoons?|teaspoons?|oz|ounces?|pounds?|lbs?|g|kg|ml|l|pinch|cloves?|'
                  r'large|medium|small|cans?|sticks?|bunch|handfuls?|slices?|to taste|optional|'
                  r'dash(?:es)?|splash(?:es)?|drops?|parts?|shots?|jiggers?|sprigs?|wedges?|twists?|pours?|as needed|to top|top up)\b', re.I)
DURATION = re.compile(r'\d+\s*(min|hour|hr|h\b|m\b)|\bP(?:T|\d)\w*\d|minutes|hours|overnight|less than', re.I)   # '40m', 'PT5M' (17-OCT)
# nytimes no-photo images; pcosmealplanner generated share cards; favicons and app icons in JSON-LD (cinc.kitchen,
# publicdomainrecipes.org android-chrome-512x512; PO go G-1 b, 18-OCT)
PLACEHOLDER = re.compile(r'placeholder|fallback|logo|defaultOg|recipe-wallpaper|/recipes/cards/|no-recipe-card|/0$|'
                         r'favicon|android-chrome|apple-touch-icon|site-icon', re.I)
SITE_CARD_PAGES = 5   # a share image on this many pages of a domain is a site card, not a recipe photo (PO go G-1 b)


def norm(s):
    return re.sub(r'\W+', '', html.unescape(s or '').lower())


def ld(v):
    try:
        return json.loads(v) if isinstance(v, str) else v
    except ValueError:
        return v


def ld_author(page):
    a = ld(page['ld_author'])
    if isinstance(a, list):
        a = a[0] if a else None
    if isinstance(a, dict):
        a = a.get('name')
    return a if isinstance(a, str) and a.strip() else None


def image_key(u):
    return u.split('?')[0].split('//', 1)[-1].lower()


def real_images(page, extra=None):
    """Evidence that the page has a recipe photo. Not evidence (PO go G-1 b, 18-OCT): placeholders and icons, a site
    card (page['site_cards'], from domain_run.pages_for), and a join.db image whose file is not in the page HTML."""
    imgs = ld(page['ld_image']) or []
    imgs = imgs if isinstance(imgs, list) else [imgs]
    stored = (page.get('stored') or {}).get('image_url')
    if extra is not None and extra.get('stored_image_on_page') is False:
        stored = None
    urls = [i.get('url') if isinstance(i, dict) else i for i in imgs] + [page.get('og_image'), stored]
    cards = page.get('site_cards') or ()
    return [u for u in urls if isinstance(u, str) and u.strip() and not PLACEHOLDER.search(u) and image_key(u) not in cards]


def check(page, rec, extra=None):
    """extra: checks.run output. When given, ingredients pass on the end and method checks (PO 13-OCT), and stored
    or JSON-LD agreement is recorded as evidence only."""
    f, d = rec['fields'], page['domain']
    site = SITE.get(d) or d.split('.')[0]
    has_ld = 'stored_rows' not in page or bool(page.get('ld_ingredients'))   # pilot-1 manifests carry no stored rows
    stored = page.get('stored') or {}
    declared = set(rec.get('absent_on_page', []))   # fields the template records as not on this site
    ev = 'jsonld' if has_ld else 'stored'
    c = {}
    # Cat1 — name
    name = f['recipe_name'] or ''
    ref = page['ld_name'] if has_ld else stored.get('recipe_name')
    c['name'] = ('missing' if not name else 'too_long' if len(name) > 150 else 'site_name' if norm(name) == norm(site)
                 else f'agrees_{ev}' if ref and (norm(name) == norm(ref) or (not has_ld and norm(name) and norm(name) in norm(ref)))
                 else f'differs_{ev}' if ref else f'no_{ev}')
    # Cat1 — ingredients
    rows = [r['text'] for r in f['ingredients']]
    ld_rows = [html.unescape(x) for x in ((ld(page['ld_ingredients']) or []) if has_ld else page.get('stored_rows') or [])
               if isinstance(x, str) and x.strip()]
    ld_set = {norm(x) for x in ld_rows}
    matched = sum(norm(r) in ld_set for r in rows)
    stored = [e.get('stored_n') for e in page['ingredient_evidence'] if e.get('stored_n') is not None]
    c['rows'] = len(rows)
    c['jsonld_rows'] = len(ld_rows)
    c['rows_matching_jsonld'] = matched
    c['stored_count'] = stored[0] if stored else ''
    # the second list apply.py drop_second_list() left out is the same list with its amounts (Okinawa 'Ice' /
    # '冰塊 適量'): counted in the shape test, never stored
    shape = rows + rec.get('second_list_rows', [])
    shape_ok = len(rows) >= 2 and all(len(r) <= 300 for r in shape) and sum(bool(UNIT.search(r)) for r in shape) >= 0.6 * len(shape)
    if not rows:
        # no rows and no Recipe object in the saved HTML: a listing or other non-recipe page (PO 14-OCT: mark them so
        # they are not extracted again). Stored JSON-LD values are not used: redirected URLs keep the old recipe's.
        c['ingredients'] = 'none_and_no_jsonld' if not (extra or {}).get('html_recipe_ld', True) else 'missing'
    elif ld_rows and matched == len(rows) == len(ld_set):   # exact agreement outranks the shape rule
        c['ingredients'] = f'agrees_{ev}'
    elif ld_rows and len(shape) > len(rows) and sum(norm(r) in ld_set for r in shape) == len(shape) == len(ld_set):
        c['ingredients'] = f'agrees_{ev}'   # kept rows plus the dropped second list are the stored list (Okinawa)
    elif not shape_ok:
        c['ingredients'] = 'bad_shape'
    elif ld_rows and matched >= 0.9 * len(rows) and abs(len(rows) - len(ld_set)) <= 1:
        c['ingredients'] = f'near_{ev}'
    elif stored and stored[0] == len(rows):
        c['ingredients'] = 'count_agrees_stored'
    else:
        c['ingredients'] = 'shape_ok_no_agreement'   # plausible rows, no independent source agrees: needs review
    c['groups'] = len({r['group'] for r in f['ingredients'] if r['group']})
    # Cat1 — image
    imgs = real_images(page, extra)
    url = f['image_url'] or ''
    if url and url.startswith('http') and not PLACEHOLDER.search(url):
        c['image'] = 'captured'
    elif url:   # the site's own no-image placeholder counts as no image
        c['image'] = 'missed' if imgs else 'absent_confirmed'
    else:
        c['image'] = 'missed' if imgs else 'absent_confirmed'
    # Cat2
    author, lda = f['author_name'] or '', ld_author(page)
    # Every author the page prints, as a list when the template has 'many' (PO, 18-OCT: "we need ALL the authors")
    authors = [a for a in (author if isinstance(author, list) else [author]) if a]
    lda_site = bool(lda) and (site in lda.lower() or 'test kitchen' in lda.lower() or 'editorial' in lda.lower())
    if authors:
        # A username or brand with digits ('hiropon08020', '818 Tequila') is the author the page shows (PO, 14-OCT);
        # digits and punctuation only, or a date, is not an author (17-OCT).
        bad = any(len(a) > 80 or len(a.split()) > 8 or re.fullmatch(r'[\W\d_]+', a) or
                  re.search(r'\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b|\b(?:19|20)\d{2}-\d{2}-\d{2}\b', a) for a in authors)
        is_site = all(site in a.lower() or 'test kitchen' in a.lower() or 'editorial' in a.lower() for a in authors)
        c['author'] = ('bad_shape' if bad else 'site_name' if is_site
                       else 'agrees_jsonld' if lda and norm(lda) in {norm(a) for a in authors} else 'captured')
    else:
        c['author'] = ('absent_confirmed' if 'author_name' in declared or (has_ld and (not lda or lda_site))
                       else 'missed' if lda else 'unassessed')
    serv, ldy = f['servings'] or '', ld(page['ld_yield'])
    c['servings'] = ('captured' if serv and re.search(r'\d|one|two|three|four|six|eight|dozen', serv, re.I) else 'bad_shape' if serv
                     else 'absent_confirmed' if 'servings' in declared or (has_ld and not ldy) else 'missed' if ldy else 'unassessed')
    c['image_credit'] = ('captured' if f['image_credit'] else 'not_needed_no_image' if c['image'] == 'absent_confirmed'
                         else 'absent_confirmed' if 'image_credit' in rec.get('absent_on_page', []) else 'unassessed')
    # Cat3
    times = [f[k] for k in ('prep_time', 'cook_time', 'additional_time', 'total_time') if f[k]]
    ld_times = [page[k] for k in ('ld_prep', 'ld_cook', 'ld_total') if page[k]]
    c['times'] = ('bad_shape' if times and not all(DURATION.search(t) for t in times) else 'captured' if times
                  else 'missed' if ld_times else 'absent_confirmed' if has_ld or 'total_time' in declared else 'unassessed')
    cats = f['recipe_category'] or f['recipe_cuisine'] or f['meal_type']
    c['category_cuisine'] = 'captured' if cats else 'missed' if (page['ld_category'] or page['ld_cuisine']) else 'unassessed'
    c['image_alt'] = 'captured' if f['image_alt'] else 'not_needed_no_image' if c['image'] == 'absent_confirmed' else 'missed'
    # A Cat3 field the page does not show was looked for and not found (PO, 16-OCT): 'not_found' passes; 'missed' (the
    # page shows it, the template did not take it) still fails.
    if extra is not None:
        if c['image_alt'] == 'missed' and extra.get('image_alt_on_page') is False:
            c['image_alt'] = 'not_found'
        if c['category_cuisine'] in ('missed', 'unassessed') and not extra.get('category_on_page'):
            c['category_cuisine'] = 'not_found'
        if c['times'] == 'unassessed':
            c['times'] = 'not_found'
        for k, mark in (('author', 'author_marker'), ('servings', 'servings_marker'), ('image_credit', 'credit_marker')):
            if c[k] == 'unassessed' and mark in extra:
                c[k] = 'missed' if extra[mark] else 'not_found'
    # Qualification (checks passed, not validated)
    ok = lambda k, good: c[k] in good
    if extra is not None:
        c.update(extra)
        ing_ok = extra['ingredients_pass'] and c['ingredients'] not in ('missing', 'none_and_no_jsonld', 'bad_shape')
    else:
        ing_ok = ok('ingredients', {'agrees_jsonld', 'near_jsonld', 'count_agrees_stored', 'agrees_stored', 'near_stored'})
    # Cat1 = name, ingredient rows, image. Group headings (ingredient_group) are not tested here, by intent (PO, 17-OCT).
    # PLAN.md and field.category list ingredient_group as Cat1, from the stale template-v2 handover. Field matrix v3
    # (phase5/html/field-matrix-v3-17OCT2026.html) puts it in processing.template_fields: kept where it helps templates
    # tell headings from ingredient rows. A lost heading is caught only by a fixture, not by the level.
    q1 = (ok('name', {'agrees_jsonld', 'differs_jsonld', 'no_jsonld', 'agrees_stored', 'differs_stored', 'no_stored'})
          and ing_ok and ok('image', {'captured', 'absent_confirmed'}))
    q2 = q1 and ok('author', {'agrees_jsonld', 'captured', 'absent_confirmed', 'site_name', 'not_found'}) and ok('servings', {'captured', 'absent_confirmed', 'not_found'}) \
        and ok('image_credit', {'captured', 'not_needed_no_image', 'absent_confirmed', 'not_found'})
    q2_no_credit = q1 and ok('author', {'agrees_jsonld', 'captured', 'absent_confirmed', 'site_name', 'not_found'}) and ok('servings', {'captured', 'absent_confirmed', 'not_found'})
    q3 = q2 and ok('times', {'captured', 'absent_confirmed', 'not_found'}) and ok('category_cuisine', {'captured', 'not_found'}) \
        and ok('image_alt', {'captured', 'not_needed_no_image', 'not_found'})
    c['level'] = ('1-2-3' if q3 else '1-2' if q2 else '1' if q1 else 'none_no_recipe' if c['ingredients'] == 'none_and_no_jsonld'
                  else 'needs_review' if extra is None and c['ingredients'] == 'shape_ok_no_agreement' else 'unqualified')
    c['level_if_credit_not_required'] = '1-2' if q2_no_credit else c['level'] if c['level'] in ('1', 'unqualified', 'none_no_recipe') else '1'
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', default='evaluation')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    manifest = {p['url']: p for p in json.load(open(MANIFEST))['pages']}
    summary = {}
    domains = list(dict.fromkeys(p['domain'] for p in manifest.values()))
    for d in domains:
        rows = []
        for line in open(HERE / 'runs' / f'{d}-{a.split}.jsonl'):
            rec = json.loads(line)
            page = manifest[rec['url']]
            c = check(page, rec)
            f = rec['fields']
            rows.append({'url': rec['url'], **c, 'value_recipe_name': f['recipe_name'], 'value_first_rows': ' | '.join(r['text'] for r in f['ingredients'][:3]),
                         'value_author': f['author_name'], 'value_servings': f['servings'], 'value_image_url': f['image_url'],
                         'value_time': f['total_time'] or f['prep_time'], 'value_category': json.dumps(f['recipe_category'], ensure_ascii=False)})
        out = HERE / 'runs' / f'{d}-{a.split}{a.tag}-scored.csv'
        with open(out, 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        count = lambda k: dict(sorted(__import__('collections').Counter(str(r[k]) for r in rows).items()))
        summary[d] = {'pages': len(rows), **{k: count(k) for k in ('level', 'level_if_credit_not_required', 'name', 'ingredients', 'image',
                                                                     'author', 'servings', 'image_credit', 'times', 'category_cuisine', 'image_alt')}}
    json.dump(summary, open(HERE / 'runs' / f'summary-{a.split}{a.tag}.json', 'w'), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
