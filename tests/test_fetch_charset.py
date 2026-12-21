"""PO 5-NOV: a page is read by the character set it declares, so `½` survives."""
from crawl.fetch import decode_html

LATIN = '<html><head><meta http-equiv="Content-Type" content="text/html; charset=iso-8859-1"></head><body>\xbd cup of Brown Sugar</body></html>'


def test_meta_charset_latin_1_keeps_the_fraction():
    assert "½ cup of Brown Sugar" in decode_html(LATIN.encode("latin-1"), "text/html")


def test_header_charset_wins():
    assert "¼ tsp" in decode_html("¼ tsp".encode("cp1252"), "text/html; charset=windows-1252")


def test_utf8_page_unchanged():
    page = '<meta charset="utf-8"><p>½ cup — café ™</p>'
    assert decode_html(page.encode("utf-8"), "text/html") == page


def test_undeclared_utf8_and_undeclared_latin():
    assert decode_html("¾ cup".encode("utf-8"), None) == "¾ cup"
    assert decode_html(b"\xbe cup", None) == "¾ cup"


def test_windows_1252_quotes():
    assert decode_html('<meta charset="ISO-8859-1">it\x92s'.encode("latin-1"), None).endswith("it’s")


def test_unknown_charset_falls_back():
    assert decode_html('<meta charset="x-nonsense">½'.encode("utf-8"), None).endswith("½")
