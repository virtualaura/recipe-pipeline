"""Lists the non-Google links of saved Google result pages, with the title and thumbnail Google showed.

    venv/bin/python -I tools/search_results.py [FOLDER]
FOLDER defaults to search-results/. Reads every *.webarchive in it (Safari, Web Archive format) and writes there:
  search-results.csv  one row per address per saved page: query, source file, URL, title, thumbnail file
  thumbnails/         the pictures, bytes unchanged, named by their content
Each run rebuilds the CSV from all saved pages. When a page cannot be read, nothing is written and the exit code is 1.
Nothing is deleted: thumbnails no row uses are listed. No network. Not a pipeline step.
Method: part 6 of CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md. Acceptance: tools/search_results_check.py
"""
import base64
import csv
import hashlib
import json
import os
import plistlib
import re
import struct
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote_to_bytes, urljoin, urlsplit

from lxml import html

FOLDER = Path(__file__).resolve().parents[1] / "search-results"
COLUMNS = ["query", "source file", "URL", "title", "thumbnail file"]
GOOGLE = re.compile(r"(^|\.)(google\.[a-z.]+|gstatic\.com|googleusercontent\.com|about\.google)$")
YOUTUBE = re.compile(r"(^|\.)(youtube\.com|youtu\.be)$")
CHAPTER = re.compile(r"From (\d+ (hour|minute|second)s?, )+.*\d+ of \d+\.?$")     # "From 45 seconds, Sear the beef. 2 of 4."
VIDEO = ", Video, watch on "
MIN_SIDE = 60        # px, shorter side; site icons are 16 to 32 px
ENDINGS = {"jpeg": ".jpg", "webp": ".webp", "png": ".png", "gif": ".gif"}


def size(b):
    """(kind, width, height) from the first bytes of a picture."""
    try:
        if b[:8] == b"\x89PNG\r\n\x1a\n":
            return ("png",) + struct.unpack(">II", b[16:24])
        if b[:3] == b"GIF":
            return ("gif",) + struct.unpack("<HH", b[6:10])
        if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
            if b[12:16] == b"VP8 ":
                w, h = struct.unpack("<HH", b[26:30])
                return ("webp", w & 0x3FFF, h & 0x3FFF)
            if b[12:16] == b"VP8L":
                n = int.from_bytes(b[21:25], "little")
                return ("webp", (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1)
            return ("webp", int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1)
        if b[:2] == b"\xff\xd8":
            i = 2
            while i < len(b) - 9:
                if b[i] != 0xFF:
                    i += 1
                    continue
                m = b[i + 1]
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", b[i + 5:i + 9])
                    return ("jpeg", w, h)
                i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
            return ("jpeg", 0, 0)
    except struct.error:                     # a picture cut short
        pass
    return ("other", 0, 0)


def kept(a):
    """The cleaned address of a link that is http(s) and not Google's; else None.

    Removed: everything from "#", srsltid, and the time stamp (t) of a YouTube address. Other values keep their order."""
    u = (a.get("href") or "").strip()
    try:
        s = urlsplit(u)
        host = s.hostname
    except ValueError:
        return None
    if s.scheme not in ("http", "https") or not host or GOOGLE.search(host):
        return None
    base, mark, query = u.split("#")[0].partition("?")
    drop = {"srsltid", "t"} if YOUTUBE.search(host) else {"srsltid"}
    values = query.split("&")
    left = [v for v in values if v.split("=")[0] not in drop]
    return base + mark + query if left == values else base + ("?" + "&".join(left) if left else "")


def is_ad(a):
    h = a.get("href") or ""
    return h.startswith("/aclk") or bool(re.match(r"https?://[^/]*google\.[a-z.]+/aclk", h))


def pieces(e):
    """The pieces of text in a block, in page order, without script and style."""
    found = (re.sub(r"\s+", " ", x).strip() for x in e.xpath(".//text()[not(ancestor::script or ancestor::style)]"))
    return [x for x in found if x]


def title(links, ids):
    """The title of one row, over all links on the page that became that row (part 6, five steps)."""
    labels = [re.sub(r"\s+", " ", a.get("aria-label") or "").strip() for a in links]
    videos = [x.split(VIDEO)[0] for x in labels if VIDEO in x]
    named = [ids.get(k) for a in links for k in (a.get("aria-labelledby") or "").split()[:1]]
    steps = (
        [p for a in links for h in a.xpath('.//h3|.//*[@role="heading"]') for p in pieces(h)[:1]],
        [" ".join(pieces(e)) for e in named if e is not None],
        videos + sorted(labels, key=len, reverse=True),
        [p for a in links for p in pieces(a)[:1]])
    for found in steps:
        for x in found:
            if x and not CHAPTER.match(x):
                return x
    chapters = [x for x in steps[0] + steps[1] + videos + labels + steps[3] if x]
    return chapters[0] if chapters else ""


def card(a, url):
    """The largest block around the link that holds no other kept address and no ad link."""
    e = a
    while e.getparent() is not None:
        p = e.getparent()
        if any(is_ad(x) or kept(x) not in (None, url) for x in p.iter("a")):
            return e
        e = p
    return e


class Pictures:
    """The pictures of one saved page: inside the page text, or stored beside it under their address."""

    def __init__(self, tree, address, stored):
        self.address, self.stored, self.other = address, stored, set()
        self.late = {}                       # picture id -> address, kept by Google in a script (google.ldi)
        for x in tree.xpath('//script[contains(text(),"google.ldi=")]/text()'):
            self.late.update(json.JSONDecoder().raw_decode(x.split("google.ldi=", 1)[1].lstrip())[0])

    def content(self, i):
        s = i.get("src") or ""
        if s.startswith("data:"):
            head, _, body = s.partition(",")
            try:
                b = base64.b64decode(unquote_to_bytes(body) + b"==") if ";base64" in head else unquote_to_bytes(body)
            except ValueError:
                b = None
        else:
            b = self.stored.get(urljoin(self.address, s)) if s else None
        where = i.get("data-src") or self.late.get(i.get("id"))
        if where and (not b or size(b)[1] <= 1):              # a placeholder: the real one may be stored
            b = self.stored.get(urljoin(self.address, where)) or b
        return b

    def largest(self, blocks):
        """The largest usable picture in the blocks, as bytes; None when there is none."""
        best, area = None, 0
        for i in (i for e in blocks for i in e.iter("img")):
            b = self.content(i)
            if not b:
                continue
            kind, w, h = size(b)
            if kind == "other":
                self.other.add(hashlib.sha256(b).hexdigest()[:16])
            elif min(w, h) >= MIN_SIDE and w * h > area:
                best, area = b, w * h
        return best


def read(path):
    """(rows, {thumbnail name: bytes}, pictures of an unknown kind) of one saved page."""
    d = plistlib.loads(path.read_bytes())
    m = d["WebMainResource"]
    address = m["WebResourceURL"]
    s = urlsplit(address)
    q = parse_qs(s.query).get("q")
    if not re.search(r"(^|\.)google\.[a-z.]+$", s.hostname or "") or s.path != "/search" or not q:
        raise ValueError("its address is not a Google search")
    query = q[0].replace("\xa0", " ").strip()
    tree = html.document_fromstring(m["WebResourceData"].decode(m.get("WebResourceTextEncodingName") or "utf-8"))
    pictures = Pictures(tree, address, {x["WebResourceURL"]: x["WebResourceData"] for x in d.get("WebSubresources", [])})
    ids = {}
    for e in tree.xpath("//*[@id]"):
        ids.setdefault(e.get("id"), e)
    links = {}
    for a in tree.iter("a"):
        u = kept(a)
        if u:
            links.setdefault(u, []).append(a)
    rows, thumbnails = [], {}
    for u, v in links.items():
        b = pictures.largest(v) or pictures.largest([card(a, u) for a in v])
        name = ""
        if b:
            name = f"thumbnails/{hashlib.sha256(b).hexdigest()[:16]}{ENDINGS[size(b)[0]]}"
            thumbnails[name] = b
        rows.append(dict(zip(COLUMNS, (query, path.name, u, title(v, ids), name))))
    return rows, thumbnails, pictures.other


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) > 1 or any(x.startswith("-") for x in argv):
        print(__doc__)
        return 2
    folder = Path(argv[0]) if argv else FOLDER
    files = sorted(folder.glob("*.webarchive"))
    if not files:
        print(f"no .webarchive file in {folder}; nothing written")
        return 1
    rows, thumbnails, failed = [], {}, []
    for n, f in enumerate(files, 1):
        try:
            r, t, other = read(f)
        except Exception as e:               # any unreadable save is named, and stops the write below
            failed.append(f.name)
            print(f"{n}/{len(files)} {f.name}: NOT READ, {type(e).__name__}: {e}", flush=True)
            continue
        rows += r
        thumbnails.update(t)
        print(f"{n}/{len(files)} {f.name}: {len(r)} rows, {sum(bool(x['thumbnail file']) for x in r)} with a thumbnail", flush=True)
        if other:
            print(f"    pictures of another kind, not used: {', '.join(sorted(other))}")
    if failed:
        print(f"{len(failed)} saved page(s) not read; nothing written, the earlier CSV is kept")
        return 1

    def write(path, content):
        part = path.with_name(path.name + ".part")
        part.write_bytes(content)
        os.replace(part, path)

    (folder / "thumbnails").mkdir(exist_ok=True)
    for name, b in thumbnails.items():
        if not (folder / name).exists() or (folder / name).read_bytes() != b:
            write(folder / name, b)
    out = folder / "search-results.csv"
    part = out.with_name(out.name + ".part")
    with open(part, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, COLUMNS)
        w.writeheader()
        w.writerows(rows)
    os.replace(part, out)
    print(f"{out}: {len(rows)} rows, {sum(bool(x['thumbnail file']) for x in rows)} with a thumbnail, {len(thumbnails)} different pictures")
    unused = sorted(p.name for p in (folder / "thumbnails").iterdir() if f"thumbnails/{p.name}" not in thumbnails and p.name != ".DS_Store")
    if unused:
        print(f"{len(unused)} thumbnail(s) no row uses, not deleted:")
        print("\n".join(f"    thumbnails/{x}" for x in unused))
    return 0


if __name__ == "__main__":
    sys.exit(main())
