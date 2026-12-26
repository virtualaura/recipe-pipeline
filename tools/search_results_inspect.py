"""Inspects the saved Google pages in search-results/ for the build plan (read-only on the saves; not the extractor).

    venv/bin/python -I tools/search_results_inspect.py
Reads every search-results/*.webarchive. Writes four CSVs under work/search-results-inspect/ (work/ is not in git):
  pages.csv  one row per saved page: size, query, link and picture counts
  links.csv  one row per kept address per page: which part of the markup gives a title and a picture
  sizes.csv  every picture found in the cards of kept addresses, counted by kind and size
  merges.csv rows, pictures and titles left when addresses that differ only by one part are merged
No picture is written and nothing is written into search-results/. No network.
Plan: CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md
"""
import base64
import collections
import csv
import hashlib
import json
import plistlib
import re
import struct
from pathlib import Path
from urllib.parse import parse_qs, unquote_to_bytes, urljoin, urlsplit

from lxml import html

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work" / "search-results-inspect"
GOOGLE = re.compile(r"(^|\.)(google\.[a-z.]+|gstatic\.com|googleusercontent\.com|about\.google)$")
MIN_SIDE = 60        # px; the site icons measured are 16 to 32 px


def size(b):
    """(kind, width, height) from the first bytes of a picture."""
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
    return ("other", 0, 0)


def text(e):
    return re.sub(r"\s+", " ", e.text_content()).strip()


def kept(a):
    """The address of a link that is http(s) and not Google's, without Google's text highlight; else None."""
    try:
        s = urlsplit((a.get("href") or "").strip())
    except ValueError:
        return None
    if s.scheme not in ("http", "https") or not s.hostname or GOOGLE.search(s.hostname):
        return None
    return a.get("href").strip().split("#:~:")[0]


def card(a, url):
    """The largest block around the link that holds no other kept address and no ad link."""
    e = a
    while e.getparent() is not None:
        p = e.getparent()
        for x in p.iter("a"):
            u = kept(x)
            if (u and u != url) or (x.get("href") or "").startswith("/aclk"):
                return e
        e = p
    return e


def inspect(path):
    d = plistlib.loads(path.read_bytes())
    m = d["WebMainResource"]
    t = html.fromstring(m["WebResourceData"].decode(m.get("WebResourceTextEncodingName") or "utf-8"))
    subs = {x["WebResourceURL"]: x["WebResourceData"] for x in d.get("WebSubresources", [])}
    ids = {e.get("id"): e for e in t.xpath("//*[@id]")}
    late_list = {}                                # picture id -> web address, kept by Google in a script (google.ldi)
    for x in t.xpath('//script[contains(text(),"google.ldi=")]/text()'):
        late_list.update(json.JSONDecoder().raw_decode(x.split("google.ldi=", 1)[1])[0])
    seen, sizes = set(), collections.Counter()

    def pictures(e):
        """(sizes of real pictures, number of unloaded or absent ones that name a source) in a block."""
        real, absent = [], 0
        for i in e.iter("img"):
            s = i.get("src") or ""
            if s.startswith("data:"):
                head, _, body = s.partition(",")
                b = base64.b64decode(body + "==") if ";base64" in head else unquote_to_bytes(body)
            else:
                b = subs.get(urljoin(m["WebResourceURL"], s)) if s else None
            where = i.get("data-src") or late_list.get(i.get("id")) or ""
            if (not b or size(b)[1] <= 1) and where:      # not loaded in the page: is it elsewhere in the save?
                b = subs.get(urljoin(m["WebResourceURL"], where)) or b
            k = size(b) if b else ("absent", 0, 0)
            if i not in seen:
                seen.add(i)
                sizes[k] += 1
            if min(k[1:]) >= MIN_SIDE:
                real.append(k + (hashlib.sha256(b).hexdigest()[:16], len(b)))
            elif k[1] <= 1 and "favicon" not in (where or s).lower():
                absent += 1
        return real, absent

    links = collections.OrderedDict()
    for a in t.iter("a"):
        u = kept(a)
        if u:
            links.setdefault(u, []).append(a)
    rows = []
    for u, v in links.items():
        cards = [card(a, u) for a in v]
        title, how = "", "none"
        for name, found in (
                ("heading in link", [text(x) for a in v for x in a.xpath('.//h3|.//*[@role="heading"]')]),
                ("labelledby", [text(ids[k]) for a in v for k in (a.get("aria-labelledby") or "").split()[:1] if k in ids]),
                ("aria-label", [x.split(", Video, watch on ")[0] for x in sorted(
                    (a.get("aria-label") for a in v if a.get("aria-label")), key=lambda x: (", Video, watch on " in x, len(x)), reverse=True)]),
                ("link text", [next((x.strip() for x in a.itertext() if x.strip()), "") for a in v])):
            found = [x for x in found if x]
            if found:
                title, how = found[0], name
                break
        inside = [p for a in v for p in pictures(a)[0]]
        beside = [p for c in cards for p in pictures(c)[0]]
        absent = sum(pictures(c)[1] for c in cards)
        best = max(inside or beside, key=lambda p: p[1] * p[2], default=None)
        rows.append({"source file": path.name, "url": u, "links": len(v), "title": title, "title from": how,
                     "pictures in link": len(inside), "pictures in card": len(beside),
                     "largest": f"{best[1]}x{best[2]}" if best else "", "kind": best[0] if best else "",
                     "picture id": best[3] if best else "", "picture bytes": best[4] if best else "",
                     "picture": "in link" if inside else "in card" if beside else "not loaded" if absent else "none"})
    frames = {kept(a) for f in d.get("WebSubframeArchives", []) if f["WebMainResource"]["WebResourceData"].strip()
              for a in html.fromstring(f["WebMainResource"]["WebResourceData"]).iter("a")} - {None}
    wrapped = {parse_qs(urlsplit(x).query).get("url", [""])[0].split("#:~:")[0] for x in t.xpath("//a/@data-sb")}
    c, k = collections.Counter(r["picture"] for r in rows), collections.Counter(r["title from"] for r in rows)
    page = {"source file": path.name, "bytes": path.stat().st_size,
            "query": parse_qs(urlsplit(m["WebResourceURL"]).query)["q"][0], "h3": len(t.xpath("//h3")),
            "links to kept addresses": sum(map(len, links.values())), "kept addresses": len(rows),
            "social or video": sum(bool(re.search(r"(^|\.)(youtube|facebook|instagram|tiktok|reddit|quora|pinterest)\.com$|^youtu\.be$",
                                                  urlsplit(u).hostname)) for u in links),
            **{f"picture {n}": c[n] for n in ("in link", "in card", "not loaded", "none")},
            **{f"title {n}": k[n] for n in ("heading in link", "labelledby", "aria-label", "link text", "none")},
            "youtube with time": sum("youtu" in u and bool(re.search(r"[?&]t=", u)) for u in links),
            "youtube videos split by time": sum(n > 1 for n in collections.Counter(
                re.sub(r"[?&]t=\d+s?", "", u) for u in links if "youtu" in u).values()),
            "with srsltid": sum("srsltid=" in u for u in links),
            "srsltid twins": len(links) - len({re.sub(r"[?&]srsltid=[^&]*", "", u) for u in links}),
            "with page section (#)": sum("#" in u for u in links),
            "text highlight links": sum("#:~:" in (a.get("href") or "") for a in t.iter("a")),
            "google /url links": len(t.xpath('//a[starts-with(@href,"/url") or contains(@href,"google.com/url")]')),
            "wrapped addresses not kept as links": sum(1 for w in wrapped if w.startswith("http")
                                                       and not GOOGLE.search(urlsplit(w).hostname or "") and w not in links),
            "ad links (/aclk)": len(t.xpath('//a[starts-with(@href,"/aclk") or contains(@href,"google.com/aclk")]')),
            "kept addresses only in frames": len(frames - set(links))}
    return page, rows, sizes


MERGES = {"none": lambda u: u,
          "YouTube time stamp": lambda u: re.sub(r"&t=\d+s?", "", u) if "youtu" in u else u,
          "srsltid": lambda u: re.sub(r"[?&]srsltid=[^&#]*", "", u),
          "page section (#)": lambda u: u.split("#")[0]}
MERGES["all three"] = lambda u: MERGES["page section (#)"](MERGES["srsltid"](MERGES["YouTube time stamp"](u)))


def merges(links):
    for name, clean in MERGES.items():
        g = collections.defaultdict(list)
        for r in links:
            g[r["source file"], clean(r["url"])].append(r)
        yield {"merged part": name, "rows": len(g), "rows with a picture": sum(any(r["kind"] for r in v) for v in g.values()),
               "rows without a title": sum(not any(r["title"] for r in v) for v in g.values()),
               "different addresses in the folder": len({u for _, u in g})}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pages, links, sizes = [], [], collections.Counter()
    files = sorted((ROOT / "search-results").glob("*.webarchive"))
    for n, f in enumerate(files, 1):
        p, r, s = inspect(f)
        sizes += s
        pages.append(p)
        links += r
        print(f"{n}/{len(files)} {f.name}: {len(r)} addresses", flush=True)
    pages.append({"source file": "TOTAL", **{k: sum(p[k] for p in pages) for k in pages[0] if k not in ("source file", "query")}})
    for name, rows in (("pages.csv", pages), ("links.csv", links), ("merges.csv", list(merges(links))),
                       ("sizes.csv", [{"kind": k, "width": w, "height": h, "pictures": n} for (k, w, h), n in sorted(sizes.items())])):
        with open(OUT / name, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, rows[0].keys())
            w.writeheader()
            w.writerows(rows)
        print(OUT / name)


if __name__ == "__main__":
    main()
