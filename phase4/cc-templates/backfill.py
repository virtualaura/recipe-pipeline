"""One-time backfill of the toolkit tables from pilots 1 and 2 (13 October 2026). Idempotent.

Template history: git holds only the final pilot versions (commits 5b6066f, 7fd4d7c); intermediate versions were
overwritten during the pilots and are not recoverable. Each domain gets its committed version, and the iteration
steps are recorded as learning notes from the pilot reports.
"""
import json
import time

import domain_run as dr
import kit

PILOT1 = dr.ROOT / 'chat-gpt/discovery-test/frozen-run/manifest.json'
PILOT2 = dr.HERE / 'pilot2/manifest.json'

HISTORY = {
    'epicurious.com': ['v1 h1, IngredientList rows/SubHed headings, InfoSlice yield/times, byline, lead image, tag cloud',
                       'v2 skip nutrition lines by regex (risotto page)',
                       'v3 drop photo/styling credits from author',
                       'v4 exclude the "Nutrition Per Serving" IngredientList container (found on test pages)',
                       'v5 skip rows under "Special Equipment" groups (found in CC value review)'],
    'bonappetit.com': ['v1 copied from epicurious.com (same Conde Nast platform) + Amount element joined as row prefix',
                       'v2 nutrition skip, photographer dropped from author',
                       'v3 nutrition container excluded; page-wide caption credit with absence when unmatched',
                       'v4 equipment groups skipped; applier joins "2 /3" fractions'],
    'tasteofhome.com': ['v1 bumblebee recipe card: ingredients-list rows, sub-ingredient-title headings, featured image, breadcrumbs',
                        'v2 times from meta-wrap labels; div.total-time is a prep/bake breakdown, not a total'],
    'bbc.co.uk': ['v1 recipe-ingredients li + SectionHeader groups, hero-image, dl times/serves, dietary tags',
                  'v2 image credit recorded absent site-wide (only a site copyright line)'],
    'pinchofyum.com': ['v1 Tasty Recipes card; card title as name (post h1 differs); h4/p group headings',
                       'v2 tight text for rows (scaling spans split "12-ounce")',
                       'v3 image credit recorded absent site-wide',
                       'v4 og:image first (card image is a 400px thumbnail)'],
    'vegweb.com': ['v1 Drupal ingredient field, rows split by <br>, BBCode/colon lines as headings',
                   'v2 div.MsoNormal rows (Word-pasted markup)'],
    'rouxtinerecipes.com': ['v1 ul after h2#ingredients, cuisine from ul.pa0; author/servings recorded absent site-wide',
                            'v2 single paragraph of "-" lines split into rows'],
    'micoopkitchen.com': ['v1 ul under #recipe_content_pro; og:image. Known gap (domain_run test, 13-OCT): Prep/Cook/Servings, '
                          'Category and submitting co-op are on most pages and not yet captured'],
    'sweetfreedom.co.uk': ['v1 .recipe-ingredients li, recipe-meta time/serves, tags',
                           'v2 rows in <p> under a nested "ingredients" h2; "for the X:" lines as headings'],
}

# (domain, URL suffix, fields, reason) — expected values are the current template output, reviewed in the pilots.
FIXTURES = [
    ('epicurious.com', 'oven-risotto-with-kale-pesto-51263660', ['ingredients'], 'nutrition lines must not be rows'),
    ('epicurious.com', 'broccoli-salad-with-dried-cranberries-108810', ['ingredients'], 'Nutrition Per Serving block excluded'),
    ('epicurious.com', 'fragrant-indian-brittle-52663771', ['ingredients', 'ingredient_group'], 'Special Equipment not an ingredient group'),
    ('epicurious.com', 'heirloom-tomato-salad-with-pickled-fennel-51179150', ['recipe_name', 'ingredients', 'ingredient_group', 'image_url', 'author_name', 'servings'], 'baseline page with groups'),
    ('epicurious.com', 'beef-rub-378493', ['image_url', 'author_name'], 'no image and site-name author: both empty'),
    ('bonappetit.com', 'strawberry-conserve', ['ingredients'], 'nutrition container excluded'),
    ('bonappetit.com', 'berry_rum_punch', ['ingredients'], 'amount prefix joined, fractions not split ("2/3 cup")'),
    ('bonappetit.com', 'fuji_apple_spice_cake_with_cream_cheese_frosting', ['ingredients', 'ingredient_group'], 'equipment group skipped'),
    ('bonappetit.com', 'cherry_smash', ['author_name'], 'photographer not taken as author'),
    ('tasteofhome.com', 'cherry-almond-coffee-cake/', ['ingredients', 'ingredient_group', 'servings', 'prep_time'], 'nested sub-ingredients with glaze heading'),
    ('tasteofhome.com', 'pumpkin-pie-spice/', ['ingredients'], 'category listing page: no ingredients'),
    ('bbc.co.uk', 'tandoorilambwrap_86564', ['ingredients', 'ingredient_group'], 'no space before comma after inline link; groups'),
    ('bbc.co.uk', 'homemadetomatoketchu_81722', ['image_url', 'servings'], 'no hero image'),
    ('pinchofyum.com', 'chicken-wontons-in-spicy-chili-sauce', ['ingredients'], 'tight row text ("12-ounce")'),
    ('pinchofyum.com', 'soft-gingerbread-cookies-with-maple-glaze', ['ingredients', 'ingredient_group'], 'p group headings'),
    ('pinchofyum.com', 'banana-lumpia-turon-with-caramel-sauce', ['recipe_name', 'servings', 'image_url'], 'card title, scaled yield, og:image'),
    ('vegweb.com', 'cheesy-spicy-mexican-tamale-casserole', ['ingredients', 'ingredient_group'], 'BBCode headings in a <br> field'),
    ('vegweb.com', 'butternut-squash-mac-cheese', ['ingredients'], 'Word-pasted MsoNormal rows'),
    ('vegweb.com', 'vegan-key-lime-pie', ['ingredients'], 'ingredient field empty in saved page'),
    ('rouxtinerecipes.com', 'chili-con-carne/', ['ingredients'], 'one paragraph of "-" lines'),
    ('rouxtinerecipes.com', 'lemon-butter-shrimp/', ['recipe_name', 'ingredients', 'image_url', 'recipe_cuisine'], 'baseline ul layout'),
    ('micoopkitchen.com', 'cinnamon-pecan-biscotti/', ['recipe_name', 'ingredients', 'image_url'], 'sidebar menu not taken as ingredients'),
    ('sweetfreedom.co.uk', 'strawberries-cream-frappe', ['ingredients', 'ingredient_group'], 'rows in <p>, "for the X:" headings'),
    ('sweetfreedom.co.uk', 'pumpkin-spice-cinnamon-rolls', ['ingredients', 'ingredient_group'], 'nested ingredients h2'),
    ('sweetfreedom.co.uk', 'chocolate-orange-chia-pudding', ['ingredients', 'servings', 'total_time'], 'baseline layout'),
]

PLATFORMS = [
    ('condenast', ['[data-testid=IngredientList]'], 'epicurious.com', 1,
     'Conde Nast sites (Epicurious, Bon Appetit; likely others on the same platform). Amount may sit in its own element.'),
    ('tasty-recipes', ['.tasty-recipes'], 'pinchofyum.com', 1, 'WordPress Tasty Recipes plugin card.'),
    ('bumblebee-toh', ['.bumblebee-card', 'section.recipe-card-wrap'], 'tasteofhome.com', 1, 'Taste of Home / TMBI recipe card.'),
    ('bbc-food', ['[data-testid=recipe-ingredients]'], 'bbc.co.uk', 1, 'BBC Food.'),
    ('drupal-recipe-field', ['.field-name-field-recipe-ingredients'], 'vegweb.com', 1, 'Drupal 7 recipe content type.'),
    ('talisa-wp', ['#recipe_content_pro'], 'micoopkitchen.com', 1, 'WordPress Talisa theme recipe post.'),
    ('shopify-blog-recipe', ['.article__entry-content'], 'sweetfreedom.co.uk', 1, 'Shopify blog article; recipe markup varies by author.'),
    ('wprm', ['.wprm-recipe-ingredients', '.wprm-recipe-container'], None, 0,
     'WP Recipe Maker. Fingerprint only; no starter template written or tested yet.'),
    ('mv-create', ['.mv-create-ingredients', '.mv-create-card'], None, 0,
     'Mediavine Create. Fingerprint only; no starter template written or tested yet.'),
]
DOMAIN_PLATFORM = {'epicurious.com': 'condenast', 'bonappetit.com': 'condenast', 'pinchofyum.com': 'tasty-recipes',
                   'tasteofhome.com': 'bumblebee-toh', 'bbc.co.uk': 'bbc-food', 'vegweb.com': 'drupal-recipe-field',
                   'micoopkitchen.com': 'talisa-wp', 'sweetfreedom.co.uk': 'shopify-blog-recipe'}


def main():
    db = kit.connect()
    now = time.time()
    urls = [p['url'] for m in (PILOT1, PILOT2) for p in json.load(open(m))['pages']]
    for domain, steps in HISTORY.items():
        path = dr.template_for(domain)
        raw = path.read_bytes()
        t = json.loads(raw)
        db.execute('INSERT OR IGNORE INTO template_version (domain, version, template_json, sha256, parent_version, reason, evidence_json, source, created_at) VALUES (?,?,?,?,?,?,?,?,?)',
                   (domain, t['version'], raw.decode(), kit.hashlib.sha256(raw).hexdigest(), None,
                    'Pilot result (13-OCT); earlier versions overwritten, steps in learning notes', '[]',
                    'backfill from git (5b6066f / 7fd4d7c)', now))
        if not db.execute("SELECT 1 FROM learning_note WHERE domain=? AND command='backfill'", (domain,)).fetchone():
            for s in steps:
                db.execute("INSERT INTO learning_note (domain, kind, command, note, template_version, created_at) VALUES (?,?,?,?,?,?)",
                           (domain, 'decision', 'backfill', s, t['version'], now))
    for name, fp, starter, tested, notes in PLATFORMS:
        db.execute('INSERT OR REPLACE INTO platform VALUES (?,?,?,?,?)', (name, json.dumps(fp), starter, tested, notes))
    for d, pl in DOMAIN_PLATFORM.items():
        db.execute('INSERT OR REPLACE INTO domain_platform VALUES (?,?,?)', (d, pl, 'pilot 13-OCT'))
    db.commit()
    for domain, suffix, fields, reason in FIXTURES:
        hit = [u for u in urls if u.rstrip('/').endswith(suffix.rstrip('/')) and domain in u]
        if len(hit) != 1:
            raise SystemExit(f'fixture URL for {suffix}: {len(hit)} matches')
        kit.cmd_add_fixture(db, type('A', (), {'domain': domain, 'url': hit[0], 'fields': fields, 'reason': reason})())
    for domain in HISTORY:
        ok, fails = kit.run_fixtures(db, domain, json.load(open(dr.template_for(domain))))
        print(domain, ok, 'pass', len(fails), 'fail')


if __name__ == '__main__':
    main()
