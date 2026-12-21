"""Master lists for `recipe_category` (course) and `meal_type` (meal), proposed for P5-O20, and how many
Cat1–2 pages would get a value from them. A page's terms are every item in cc-templates `recipe_category`
and `meal_type` and JSON-LD `ld_category`, matched exactly (lower case) against the forms in `COURSE` and
`MEAL`. Anything that is not on a list is dropped.

Read-only on `cc-templates.db` and `phase4.db` `page`. Writes `reports/phase5/category-master-<date>.csv`
(per domain: pages, pages with a course, pages with a meal, top unmatched terms) and prints totals.

  venv/bin/python -m phase5.category_master
"""
import csv
import datetime
from collections import Counter, defaultdict

from phase5.cat3_agreement import CC, OUT, P4, _ro, items

# master term -> written forms (lower case, "-" read as a space, as `items` returns them)
COURSE = {
    "appetizer": {"appetizer", "appetizers", "appetiser", "appetisers", "starter", "starters", "starters & nibbles",
                  "hors d'oeuvres", "canapés", "finger food"},
    "main course": {"main", "mains", "main course", "main courses", "main dish", "main dishes", "entree",
                    "entrée", "entrees", "entrées"},
    "side dish": {"side", "sides", "side dish", "side dishes", "sides salads"},
    "soup": {"soup", "soups", "soup/stew", "soups & stews", "soups and stews", "stew", "stews"},
    "salad": {"salad", "salads"},
    "dessert": {"dessert", "desserts", "cookies", "cakes", "pies"},
    "bread and baked goods": {"bread", "breads", "baked goods", "muffins & scones", "muffins", "scones", "cookies",
                              "cakes"},
    "drink": {"drink", "drinks", "beverage", "beverages", "cocktail", "cocktails", "smoothie", "smoothies",
              "drinks and cocktails"},
    "sauce and condiment": {"sauce", "sauces", "condiment", "condiments", "sauces & dressings", "dressing",
                            "dressings"},
    "snack": {"snack", "snacks", "light meals & snacks"},
}
MEAL = {
    "breakfast": {"breakfast", "breakfast & brunch"},
    "brunch": {"brunch", "breakfast & brunch"},
    "lunch": {"lunch"},
    "dinner": {"dinner", "supper"},
    "snack": {"snack", "snacks", "light meals & snacks"},
}


def match(terms: set, master: dict) -> set:
    return {m for m, forms in master.items() if terms & forms}


def main():
    cc, p4 = _ro(CC), _ro(P4)
    per = defaultdict(Counter)
    unmatched = defaultdict(Counter)
    known = set().union(*COURSE.values(), *MEAL.values())
    for dom, run in cc.execute("SELECT domain, last_run FROM domain WHERE last_run IS NOT NULL").fetchall():
        terms = defaultdict(set)
        for (url,) in cc.execute("SELECT url FROM page WHERE run_id = ? AND level IN ('1-2', '1-2-3')", (run,)):
            terms[url]
        for url, v in cc.execute("SELECT url, value_json FROM field WHERE run_id = ? AND state = 'captured' "
                                 "AND field IN ('recipe_category', 'meal_type')", (run,)):
            if url in terms:
                terms[url] |= items(v) or set()
        for url, t in terms.items():
            r = p4.execute("SELECT ld_category FROM page WHERE url = ? ORDER BY store = 'rgd' LIMIT 1",
                           (url,)).fetchone()
            t |= (items(r[0]) if r else None) or set()
            c, m = match(t, COURSE), match(t, MEAL)
            per[dom]["pages"] += 1
            per[dom]["course"] += bool(c)
            per[dom]["meal"] += bool(m)
            per[dom]["either"] += bool(c or m)
            per[dom]["two or more courses"] += len(c) > 1
            for x in t - known:
                unmatched[dom][x] += 1
    day = datetime.date.today().strftime("%d%b%Y").upper()
    with open(OUT / f"category-master-{day}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(("domain", "pages", "with course", "with meal", "with either", "two or more courses",
                    "top unmatched terms"))
        for dom, c in sorted(per.items(), key=lambda x: -x[1]["pages"]):
            w.writerow((dom, c["pages"], c["course"], c["meal"], c["either"], c["two or more courses"],
                        "; ".join(f"{x} ({n})" for x, n in unmatched[dom].most_common(8))))
    tot = sum(per.values(), Counter())
    print(f"pages {tot['pages']}  with course {tot['course']}  with meal {tot['meal']}  either {tot['either']}  "
          f"two or more courses {tot['two or more courses']}")


if __name__ == "__main__":
    main()
