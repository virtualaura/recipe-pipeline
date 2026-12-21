from phase3.s1_route_urls import (
    PO_LISTING_URLS,
    PO_NOT_RECIPE_DOMAINS,
    PO_RECIPE_URLS,
    classify,
)


def test_po_confirmed_listing_urls_override_food_slug_matches():
    foods = {"desserts", "protein"}
    urls = [
        "https://merryabouttown.com/recipes-2/desserts/",
        "https://www.mealprep.com.au/recipes/high-protein/",
        "https://recipesious.com/recipe-badges/",
        "https://www.bottlegreendrinks.com/recipes",
    ]
    assert [classify(url, foods)[0] for url in urls] == ["LISTING"] * 4


def test_po_confirmed_tastelist_url_is_not_a_domain_exclusion():
    excluded = (
        "https://www.tastelist.com.au/recipe/"
        "exquisite-hake-in-sauce-for-christmas/Iko_a4aDZWpzL4MAt80V"
    )
    another_recipe = "https://www.tastelist.com.au/recipe/chicken-soup"
    assert classify(excluded, {"chicken"})[0] == "NOT RECIPE"
    assert classify(another_recipe, {"chicken"})[0] == "RECIPE"


def test_po_confirmed_non_recipe_domains_override_recipe_paths():
    domains = sorted(PO_NOT_RECIPE_DOMAINS)
    urls = [f"https://www.{domain}/recipes/chicken-soup" for domain in domains]
    urls.append("https://food.thesouthafrican.com/recipes/chicken-soup")
    assert [classify(url, {"chicken"})[0] for url in urls] == (
        ["NOT RECIPE"] * len(urls))


def test_po_confirmed_saturday_kitchen_url_is_recipe():
    url = (
        "https://saturdaykitchenrecipes.com/recipe/"
        "apple-crumble-jamie-oliver-style/"
    )
    assert classify(url, set()) == ("RECIPE", "PO-confirmed recipe page")


def test_po_confirmed_fresh_2000_exact_page_decisions():
    assert {
        classify(f"https://{key}", set())[0]
        for key in PO_RECIPE_URLS
    } == {"RECIPE"}
    assert {
        classify(f"https://{key}", set())[0]
        for key in PO_LISTING_URLS
    } == {"LISTING"}
