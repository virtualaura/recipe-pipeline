from lxml import html as lxml_html

from phase3.s4_extract import (
    LISTING_LINK_MIN,
    looks_like_listing,
    recipe_links,
    recipe_path_folders,
)


def test_nav_and_related_links_are_not_seeded():
    doc = lxml_html.fromstring("""
    <html><body>
      <nav>
        <a href="/recipes/nav-one">n</a>
        <a href="/recipes/nav-two">n</a>
        <a href="/recipes/nav-three">n</a>
        <a href="/recipes/nav-four">n</a>
        <a href="/recipes/nav-five">n</a>
      </nav>
      <div class="related-posts">
        <a href="/recipes/related">r</a>
      </div>
      <main>
        <a href="/recipes/keep-a">a</a>
        <a href="/recipes/keep-b">b</a>
      </main>
    </body></html>
    """)
    url = "https://example.com/recipes/"
    assert recipe_links(doc, url) == {
        "https://example.com/recipes/keep-a",
        "https://example.com/recipes/keep-b",
    }
    assert looks_like_listing(doc, url) == 2
    assert looks_like_listing(doc, url) < LISTING_LINK_MIN


def test_chrome_dropped_when_page_has_no_main():
    doc = lxml_html.fromstring("""
    <html><body>
      <header><a href="/recipes/hdr">h</a></header>
      <ul class="recipe-grid">
        <li><a href="/recipes/one">1</a></li>
        <li><a href="/recipes/two">2</a></li>
      </ul>
      <footer><a href="/recipes/ftr">f</a></footer>
    </body></html>
    """)
    url = "https://example.com/recipes/"
    assert recipe_links(doc, url) == {
        "https://example.com/recipes/one",
        "https://example.com/recipes/two",
    }


def test_listing_keeps_singular_and_plural_recipe_paths():
    doc = lxml_html.fromstring("""
    <html><body><main>
      <a href="/recipes/pie">plural</a>
      <a href="/recipe/cake">singular</a>
      <a href="/blog/story">blog</a>
      <a href="/articles/news">article</a>
      <a href="/terms">terms</a>
      <a href="https://other.example/recipes/x">offsite</a>
    </main></body></html>
    """)
    url = "https://example.com/recipes/"
    assert recipe_path_folders(url) == frozenset({"recipes"})
    assert recipe_links(doc, url) == {
        "https://example.com/recipes/pie",
        "https://example.com/recipe/cake",
    }


def test_recettes_page_keeps_recipe_token_paths():
    doc = lxml_html.fromstring("""
    <html><body><main>
      <a href="/recettes/tarte">keep</a>
      <a href="/recipes/pie">en</a>
      <a href="/blog/story">blog</a>
    </main></body></html>
    """)
    url = "https://example.com/recettes/quiche"
    assert recipe_path_folders(url) == frozenset({"recettes"})
    assert recipe_links(doc, url) == {
        "https://example.com/recettes/tarte",
        "https://example.com/recipes/pie",
    }
