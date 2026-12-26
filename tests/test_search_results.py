"""tools/search_results.py and tools/search_results_check.py on small made-up Web Archives. No saved page, no network."""
import base64
import csv
import hashlib
import plistlib
import struct
import sys
from pathlib import Path
from urllib.parse import quote

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import search_results as sr
import search_results_check as check

A, B = "https://a.example/one", "https://b.example/two"
VIDEO = "https://www.youtube.com/watch?v=abc"


def png(w=100, h=100, tail=b""):
    return b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + struct.pack(">II", w, h) + tail


def gif(w, h):
    return b"GIF89a" + struct.pack("<HH", w, h) + b"\0" * 10


def img(b, kind="png"):
    return f'<img src="data:image/{kind};base64,{base64.b64encode(b).decode()}">'


def link(url, inner="", attrs=""):
    return f'<a href="{url.replace("&", "&amp;")}" {attrs}>{inner}</a>'


def save(folder, body, name="p.webarchive", q="curry", subs=(), address=None):
    folder.mkdir(exist_ok=True)
    (folder / name).write_bytes(plistlib.dumps({
        "WebMainResource": {"WebResourceURL": address or f"https://www.google.com/search?q={q}&client=safari",
                            "WebResourceData": f"<html><body>{body}</body></html>".encode(), "WebResourceTextEncodingName": "UTF-8"},
        "WebSubresources": [{"WebResourceURL": u, "WebResourceData": b} for u, b in subs]}, fmt=plistlib.FMT_BINARY))


def read(folder):
    with open(folder / "search-results.csv", newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def run(folder, body=None, **kw):
    if body is not None:
        save(folder, body, **kw)
    assert sr.main([str(folder)]) == 0
    return read(folder)


def urls(rows):
    return [r["URL"] for r in rows]


@pytest.mark.parametrize("q, expected", [
    ("curry+tofu%C2%A0", "curry tofu"), ("salade+compos%C3%A9e", "salade composée"), ("mac%20%26%20cheese", "mac & cheese")])
def test_query_from_address(tmp_path, q, expected):
    assert run(tmp_path, link(A, "One"), q=q)[0]["query"] == expected


def test_google_links_dropped(tmp_path):
    stays = "https://recipes.example/google.com/cake"
    dropped = ["https://www.google.com/x", "https://maps.google.co.uk/x", "https://www.gstatic.com/x", "https://lh3.googleusercontent.com/x",
               "https://about.google/x", "/search?q=x", "/aclk?sa=l", "https://www.google.com/aclk?x=1", "javascript:void(0)", "mailto:a@b.example"]
    assert urls(run(tmp_path, "".join(link(u, "x") for u in dropped) + link(stays, "Cake"))) == [stays]


def test_social_and_video_kept(tmp_path):
    found = [VIDEO, "https://www.facebook.com/p/1", "https://www.reddit.com/r/x", "https://www.instagram.com/p/x"]
    assert urls(run(tmp_path, "".join(link(u, "x") for u in found))) == found


def test_one_row_per_address(tmp_path):
    assert urls(run(tmp_path, link(A, "One") + link(B, "Two") + link(A, "Again") + link(A + "#:~:text=some%20words", "Third"))) == [A, B]


@pytest.mark.parametrize("url, expected", [
    ("https://www.youtube.com/watch?t=45&v=abc&x=1", "https://www.youtube.com/watch?v=abc&x=1"),
    ("https://www.youtube.com/watch?v=abc&t=45s&x=1", "https://www.youtube.com/watch?v=abc&x=1"),
    ("https://www.youtube.com/watch?v=abc&x=1&t=45", "https://www.youtube.com/watch?v=abc&x=1"),
    ("https://youtu.be/abc?t=45", "https://youtu.be/abc"),
    ("https://a.example/p?srsltid=Z&b=2&a=1", "https://a.example/p?b=2&a=1"),
    ("https://a.example/p?b=2&srsltid=Z&a=1", "https://a.example/p?b=2&a=1"),
    ("https://a.example/p?b=2&a=1&srsltid=Z", "https://a.example/p?b=2&a=1"),
    ("https://a.example/p?srsltid=Z#part", "https://a.example/p"),
    ("https://a.example/p#part", "https://a.example/p"),
    ("https://a.example/p#part?t=1&srsltid=Z", "https://a.example/p"),
    ("https://a.example/p?t=45", "https://a.example/p?t=45"),
    ("https://notyoutube.com/p?t=45", "https://notyoutube.com/p?t=45"),
    ("https://www.youtube.com/watch?v=abc&start=5", "https://www.youtube.com/watch?v=abc&start=5")])
def test_address_merges(tmp_path, url, expected):
    assert urls(run(tmp_path, link(url, "x") + link(expected, "y"))) == [expected]


def test_title_after_section_merge(tmp_path):
    rows = run(tmp_path, link(A + "#thighs", "Skinny thighs") + link(A, "<h3>Chicken Recipe</h3>") + link(A + "#notes", "Notes"))
    assert [(r["URL"], r["title"]) for r in rows] == [(A, "Chicken Recipe")]


CHAPTERS = (link(VIDEO + "&t=0", "", 'aria-label="From 0 seconds, Intro. 1 of 2."')
            + link(VIDEO + "&t=91", "", 'aria-label="From 1 minute, 31 seconds, Make a very long and detailed sauce. 2 of 2."'))


@pytest.mark.parametrize("more, expected", [
    (link(VIDEO, "<h3>Beef Stir Fry</h3>"), "Beef Stir Fry"),
    (link(VIDEO, "", 'aria-label="Beef"'), "Beef"),
    (link(VIDEO, "Beef text"), "Beef text"),
    ("", "From 0 seconds, Intro. 1 of 2.")])
def test_title_after_time_stamp_merge(tmp_path, more, expected):
    rows = run(tmp_path, CHAPTERS + more)
    assert [(r["URL"], r["title"]) for r in rows] == [(VIDEO, expected)]


def test_heading_with_channel_and_date(tmp_path):
    rows = run(tmp_path, link(VIDEO, '<div role="heading"><span>Seared\n Chicken</span><span>YouTube · Lidia</span><span>Sep 25, 2020</span></div>'))
    assert rows[0]["title"] == "Seared Chicken"


@pytest.mark.parametrize("body, expected", [
    (link(A, "<span>text</span><h3>Heading</h3>", 'aria-labelledby="n" aria-label="Label"') + '<p id="n">Named</p>', "Heading"),
    (link(A, "text", 'aria-labelledby="n m" aria-label="Label"') + '<p id="n">Named <b>title</b></p><p id="m">Other</p>', "Named title"),
    (link(A, "text", 'aria-label="Short"') + link(A, "", 'aria-label="Longer label"'), "Longer label"),
    (link(A, "", 'aria-label="A much longer label than the video"') + link(A, "", 'aria-label="Pie, Video, watch on YouTube"'), "Pie"),
    (link(A, "<style>.x{}</style><span> First </span><span>second</span>"), "First"),
    (link(A, img(png())), "")])
def test_title_order(tmp_path, body, expected):
    assert run(tmp_path, body)[0]["title"] == expected


def thumb(row, folder):
    return (folder / row["thumbnail file"]).read_bytes()


def test_picture_in_link(tmp_path):
    small, big, card = png(70, 70), png(120, 90), png(500, 500)
    rows = run(tmp_path, "<div>" + link(A, img(small) + img(big)) + img(card) + "</div>" + link(B, "Two"))
    assert thumb(rows[0], tmp_path) == big
    assert rows[0]["thumbnail file"] == f"thumbnails/{hashlib.sha256(big).hexdigest()[:16]}.png"


def test_picture_in_card(tmp_path):
    rows = run(tmp_path, "<div>" + link(A, "One") + "<p>" + img(png()) + "</p></div><div>" + link(B, "Two") + "</div>")
    assert thumb(rows[0], tmp_path) == png() and rows[1]["thumbnail file"] == ""


def test_picture_in_card_with_chapter_links(tmp_path):
    rows = run(tmp_path, "<div><div>" + link(VIDEO, "<h3>Beef</h3>") + CHAPTERS + "</div>" + img(png()) + "</div><div>" + link(B, "Two") + "</div>")
    assert [(r["URL"], bool(r["thumbnail file"])) for r in rows] == [(VIDEO, True), (B, False)]


def test_picture_from_subresource(tmp_path):
    subs = [("https://www.google.com/pic?a=1&b=2", png(80, 80)), ("https://img.example/late", png(90, 90)), ("https://img.example/listed", png(95, 95))]
    blank = "data:image/gif;base64," + base64.b64encode(gif(1, 1)).decode()
    rows = run(tmp_path, link(A, '<img src="/pic?a=1&amp;b=2">') + link(B, f'<img src="{blank}" data-src="https://img.example/late">')
               + link("https://c.example/", f'<img id="k1" src="{blank}">')
               + '<script>google.ldi={"k1":"https://img.example/listed"};google.x=1;</script>', subs=subs)
    assert [thumb(r, tmp_path) for r in rows] == [b for _, b in subs]


def test_gif_thumbnail(tmp_path):
    assert run(tmp_path, link(A, img(gif(60, 60), "gif")))[0]["thumbnail file"].endswith(".gif")


def test_other_kind_named_in_output(tmp_path, capsys):
    rows = run(tmp_path, link(A, '<img src="data:image/svg+xml,%3Csvg%3E%3C/svg%3E">'))
    assert rows[0]["thumbnail file"] == "" and "not used" in capsys.readouterr().out


def test_picture_not_taken_from_neighbour(tmp_path):
    for ad in ("", link("/aclk?x=1", img(png(200, 200)))):
        rows = run(tmp_path, f"<div><div>{link(A, 'One')}</div>{ad}<div>{link(B, 'Two')}{img(png())}</div></div>")
        assert [bool(r["thumbnail file"]) for r in rows] == [False, True]
    rows = run(tmp_path, f"<div><div>{link(A, 'One')}</div><div>{link('/aclk?x=1', img(png()))}</div></div>")
    assert rows[0]["thumbnail file"] == ""


def test_icon_and_placeholder_ignored(tmp_path):
    assert run(tmp_path, link(A, img(png(32, 32)) + img(gif(1, 1), "gif") + img(png(300, 59))))[0]["thumbnail file"] == ""


def test_two_saves_of_one_query(tmp_path):
    save(tmp_path, link(A, "One"), name="1.webarchive")
    rows = run(tmp_path, link(A, "One") + link(B, "Two"), name="2.webarchive")
    assert [(r["source file"], r["URL"]) for r in rows] == [("1.webarchive", A), ("2.webarchive", A), ("2.webarchive", B)]


def state(folder):
    return {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_second_run_changes_nothing(tmp_path):
    run(tmp_path, link(A, "One" + img(png())))
    before = state(tmp_path)
    run(tmp_path)
    assert state(tmp_path) == before


def test_unused_thumbnail_listed_not_deleted(tmp_path, capsys):
    old = run(tmp_path, link(A, img(png())))[0]["thumbnail file"]
    run(tmp_path, link(A, "One"))
    assert (tmp_path / old).exists() and old in capsys.readouterr().out


@pytest.mark.parametrize("bad", ["broken", "not a search"])
def test_unreadable_file_keeps_old_csv(tmp_path, capsys, bad):
    run(tmp_path, link(A, "One"))
    before = state(tmp_path)
    if bad == "broken":
        (tmp_path / "z.webarchive").write_bytes(b"not an archive")
    else:
        save(tmp_path, link(B, img(png())), name="z.webarchive", address="https://a.example/search?q=x")
    assert sr.main([str(tmp_path)]) == 1
    assert "z.webarchive" in capsys.readouterr().out
    (tmp_path / "z.webarchive").unlink()
    assert state(tmp_path) == before


def test_no_saved_page_keeps_old_csv(tmp_path):
    (tmp_path / "search-results.csv").write_text("old")
    assert sr.main([str(tmp_path)]) == 1 and (tmp_path / "search-results.csv").read_text() == "old"


# the check script

def rewrite(folder, rows):
    with open(folder / "search-results.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, check.COLUMNS)
        w.writeheader()
        w.writerows(rows)


def test_check_passes_and_finds_each_fault(tmp_path):
    rows = run(tmp_path, link(A + "#part", "One" + img(png())) + link(VIDEO + "&t=4", "Two"))
    assert check.main([str(tmp_path)]) == 0
    for broken in (rows[:1], rows + rows[:1], [dict(rows[0], URL="https://c.example/"), rows[1]], [dict(rows[0], URL=A + "#part"), rows[1]],
                   [dict(rows[0], **{"source file": "none.webarchive"}), rows[1]],
                   [dict(rows[0], **{"thumbnail file": "thumbnails/0000000000000000.png"}), rows[1]]):
        rewrite(tmp_path, broken)
        assert check.main([str(tmp_path)]) == 1
    rewrite(tmp_path, rows)
    assert check.main([str(tmp_path)]) == 0
    (tmp_path / rows[0]["thumbnail file"]).write_bytes(png(101, 100))
    assert check.main([str(tmp_path)]) == 1
    (tmp_path / "search-results.csv").unlink()
    assert check.main([str(tmp_path)]) == 1


def test_inspect_count_fails_only_when_pictures_are_missing(tmp_path, monkeypatch):
    inspect = tmp_path / "inspect"
    inspect.mkdir()
    folder = tmp_path / "pages"
    folder.mkdir()
    (folder / "a.webarchive").write_bytes(b"x")
    (inspect / "pages.csv").write_text("source file,bytes\na.webarchive,1\nTOTAL,1\n", encoding="utf-8")
    (inspect / "merges.csv").write_text("merged part,rows with a picture\nall three,2\n", encoding="utf-8")
    monkeypatch.setattr(check, "INSPECT", inspect)
    assert check.inspect_fault(folder, 1)[0] is True
    assert check.inspect_fault(folder, 2)[0] is False
    assert check.inspect_fault(folder, 3)[0] is False


def test_sample_splits_link_and_card_and_leaves_out(tmp_path, monkeypatch):
    third = "https://c.example/fr"
    run(tmp_path, "<div>" + link(A, "One &lt;b&gt;" + img(png())) + "</div><div>" + link(B, "Two") + img(png(90, 90)) + "</div><div>"
        + link(third, "Trois" + img(png(80, 80))) + "</div>")
    leave = tmp_path / "leave.txt"
    leave.write_text(third + "\n")
    monkeypatch.setattr(check, "LEAVE_OUT", leave)
    before = state(tmp_path)
    assert check.main(["--sample", str(tmp_path)]) == 0
    page = (tmp_path / "validation-sample.html").read_text(encoding="utf-8")
    in_link, in_card = page.split("Picture beside the link")
    assert A in in_link and B in in_card and A not in in_card and third not in page and "One &lt;b&gt;" in page
    assert {p: b for p, b in state(tmp_path).items() if p.name != "validation-sample.html"} == before
