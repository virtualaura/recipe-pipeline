"""Checks search-results.csv against the saved Google pages, or writes the validation sample.

    venv/bin/python -I tools/search_results_check.py [FOLDER]            one line per check; exit 1 when any fails
    venv/bin/python -I tools/search_results_check.py --sample [FOLDER]   writes FOLDER/validation-sample.html, nothing else
FOLDER defaults to search-results/. The saves are read again with the code below; the extractor is not imported.
The picture count is compared with work/search-results-inspect/ (tools/search_results_inspect.py), for search-results/ only. The check fails when the CSV has fewer pictures than that count. Extra pictures pass (PO, 26 December 2026).
--sample leaves out the addresses in work/search-results-sample-leave-out.txt (one per line: rows that are not English).
Plan: parts 3 and 9 of CC-SEARCH-RESULTS-BUILD-PLAN-26DEC2026.md
"""
import base64
import collections
import csv
import hashlib
import json
import plistlib
import re
import sys
from html import escape
from pathlib import Path
from urllib.parse import unquote_to_bytes, urljoin, urlsplit

from lxml import html

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "search-results"
INSPECT = ROOT / "work" / "search-results-inspect"
LEAVE_OUT = ROOT / "work" / "search-results-sample-leave-out.txt"
COLUMNS = ["query", "source file", "URL", "title", "thumbnail file"]
FRENCH_QUERIES = {"salade composée"}          # left out of the sample (plan, part 9)
PER_GROUP = 20


def not_google(u):
    try:
        s = urlsplit(u)
        host = s.hostname or ""
    except ValueError:
        return False
    labels = host.split(".")
    google = "google" in labels[:-1] or host == "about.google" or host.endswith(".about.google") or \
        labels[-2:] in (["gstatic", "com"], ["googleusercontent", "com"])
    return s.scheme in ("http", "https") and bool(host) and not google


def clean(u):
    """The address without page section, srsltid and YouTube time stamp."""
    u = u.split("#", 1)[0]
    names = ["srsltid"]
    if re.match(r"https?://([^/?]*\.)?(youtube\.com|youtu\.be)([/?:]|$)", u, re.I):
        names.append("t")
    for n in names:
        new = re.sub(rf"(?<=[?&]){n}(=[^&]*)?(&|$)", "", u)
        u = new.rstrip("?&") if new != u else u
    return u


class Page:
    def __init__(self, path):
        d = plistlib.loads(path.read_bytes())
        m = d["WebMainResource"]
        self.address = m["WebResourceURL"]
        self.stored = {x["WebResourceURL"]: x["WebResourceData"] for x in d.get("WebSubresources", [])}
        self.tree = html.document_fromstring(m["WebResourceData"].decode(m.get("WebResourceTextEncodingName") or "utf-8"))
        self.links = collections.defaultdict(list)
        for a in self.tree.xpath("//a[@href]"):
            u = a.get("href").strip()
            if not_google(u):
                self.links[clean(u)].append(a)

    def pictures_in_link(self, url):
        """Content names (first 16 characters of the SHA-256) of every picture inside the links to one address."""
        late = {}
        for x in self.tree.xpath('//script[contains(text(),"google.ldi=")]/text()'):
            late.update(json.JSONDecoder().raw_decode(x.split("google.ldi=", 1)[1].lstrip())[0])
        names = set()
        for i in (i for a in self.links[url] for i in a.iter("img")):
            for s in (i.get("src"), i.get("data-src"), late.get(i.get("id"))):
                if s and s.startswith("data:"):
                    head, _, body = s.partition(",")
                    b = unquote_to_bytes(body)
                    b = base64.b64decode(b + b"==") if ";base64" in head else b
                else:
                    b = self.stored.get(urljoin(self.address, s)) if s else None
                if b:
                    names.add(hashlib.sha256(b).hexdigest()[:16])
        return names


def shape(b):
    """(file ending, shorter side) of a picture; ("", 0) when it is none of the four kinds."""
    n = lambda x, y, order: int.from_bytes(b[x:y], order)
    if b.startswith(b"\x89PNG"):
        return ".png", min(n(16, 20, "big"), n(20, 24, "big"))
    if b.startswith(b"GIF8"):
        return ".gif", min(n(6, 8, "little"), n(8, 10, "little"))
    if b.startswith(b"RIFF") and b[8:12] == b"WEBP":
        if b[12:16] == b"VP8 ":
            return ".webp", min(n(26, 28, "little") & 0x3FFF, n(28, 30, "little") & 0x3FFF)
        if b[12:16] == b"VP8L":
            return ".webp", min((n(21, 25, "little") & 0x3FFF) + 1, ((n(21, 25, "little") >> 14) & 0x3FFF) + 1)
        return ".webp", min(n(24, 27, "little"), n(27, 30, "little")) + 1
    if b.startswith(b"\xff\xd8"):
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF or b[i + 1] == 0xFF:
                i += 1
            elif 0xC0 <= b[i + 1] <= 0xCF and b[i + 1] not in (0xC4, 0xC8, 0xCC):
                return ".jpg", min(n(i + 5, i + 7, "big"), n(i + 7, i + 9, "big"))
            else:
                i += 2 + n(i + 2, i + 4, "big")
    return "", 0


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        r = csv.DictReader(fh)
        return r.fieldnames, list(r)


def thumbnail_fault(folder, name):
    p = folder / name
    if not re.fullmatch(r"thumbnails/[0-9a-f]{16}\.(jpg|webp|png|gif)", name) or not p.is_file():
        return "not on disk"
    b = p.read_bytes()
    ending, side = shape(b)
    if hashlib.sha256(b).hexdigest()[:16] != p.stem or ending != p.suffix:
        return "content is not what the name states"
    return "" if side >= 60 else f"shorter side {side} px"


def inspect_fault(folder, with_picture):
    """Compares the picture count with the inspect CSVs of the same folder. Returns (fault, detail)."""
    again = "run: venv/bin/python -I tools/search_results_inspect.py"
    if not (INSPECT / "pages.csv").exists() or not (INSPECT / "merges.csv").exists():
        return True, f"no inspect CSVs; {again}"
    seen = {r["source file"]: int(r["bytes"]) for r in read_csv(INSPECT / "pages.csv")[1] if r["source file"] != "TOTAL"}
    if seen != {p.name: p.stat().st_size for p in folder.glob("*.webarchive")}:
        return True, f"the inspect CSVs are of other saved pages; {again}"
    n = next(int(r["rows with a picture"]) for r in read_csv(INSPECT / "merges.csv")[1] if r["merged part"] == "all three")
    return with_picture < n, f"{with_picture} rows with a thumbnail, inspect count {n}"


def check(folder):
    bad = 0

    def line(name, faults, detail=""):
        nonlocal bad
        bad += bool(faults)
        print(f"{'FAIL' if faults else 'ok  '} {name}{': ' + detail if detail else ''}")
        if isinstance(faults, list):
            for x in faults[:10]:
                print(f"       {x}")
            if len(faults) > 10:
                print(f"       and {len(faults) - 10} more")

    path = folder / "search-results.csv"
    if not path.exists():
        line("the CSV exists", True, str(path))
        return 1
    columns, rows = read_csv(path)
    line("the CSV exists with the five columns", columns != COLUMNS, ", ".join(columns or []))
    if columns != COLUMNS:
        return 1
    found = {p.name: set(Page(p).links) for p in sorted(folder.glob("*.webarchive"))}
    have = [(r["source file"], r["URL"]) for r in rows]
    line("every row is real", [f"{f}: {u}" for f, u in have if not not_google(u) or u not in found.get(f, ())], f"{len(rows)} rows")
    expected = {(f, u) for f, v in found.items() for u in v}
    line("nothing is missing", [f"{f}: {u}" for f, u in sorted(expected - set(have))], f"{len(expected)} addresses on {len(found)} saved pages")
    line("no repeats", [f"{f}: {u}" for (f, u), n in collections.Counter(have).items() if n > 1])
    named = [r["thumbnail file"] for r in rows if r["thumbnail file"]]
    faults = {n: thumbnail_fault(folder, n) for n in sorted(set(named))}
    line("every named thumbnail exists and is a picture of 60 px or more", [f"{n}: {x}" for n, x in faults.items() if x],
         f"{len(faults)} different pictures")
    if folder.resolve() == FOLDER.resolve():
        line("no picture is lost", *inspect_fault(folder, len(named)))
    else:
        print("--   no picture is lost: not checked, the inspect script reads search-results/ only")
    print(f"{bad} check(s) failed" if bad else "all checks passed")
    return int(bool(bad))


def in_turn(rows):
    """One row of each saved page in turn, in CSV order."""
    pages = collections.OrderedDict()
    for r in rows:
        pages.setdefault(r["source file"], []).append(r)
    for n in range(max(map(len, pages.values()), default=0)):
        yield from (v[n] for v in pages.values() if n < len(v))


def sample(folder):
    leave = set(LEAVE_OUT.read_text(encoding="utf-8").split()) if LEAVE_OUT.exists() else set()
    rows = [r for r in read_csv(folder / "search-results.csv")[1]
            if r["thumbnail file"] and r["query"] not in FRENCH_QUERIES and r["URL"] not in leave]
    pages = {f: Page(folder / f) for f in dict.fromkeys(r["source file"] for r in rows)}
    groups = {"Picture inside the link": [], "Picture beside the link": []}
    for r in in_turn(rows):
        inside = Path(r["thumbnail file"]).stem in pages[r["source file"]].pictures_in_link(r["URL"])
        groups["Picture inside the link" if inside else "Picture beside the link"].append(r)
    out = ['<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Search results: validation sample</title>',
           "<style>body{font:16px/1.4 sans-serif;margin:2em;max-width:60em}div{display:flex;gap:1em;margin:0 0 1em;align-items:center}"
           "img{width:160px;height:120px;object-fit:contain;background:#eee;flex:none}a{overflow-wrap:anywhere}</style>",
           "<h1>Does each picture belong to its title?</h1>"]
    n = 0
    for name, found in groups.items():
        out.append(f"<h2>{name}</h2>")
        for r in found[:PER_GROUP]:
            n += 1
            u = escape(r["URL"])
            out.append(f'<div><b>{n}</b><img src="{escape(r["thumbnail file"])}" alt=""><p>{escape(r["title"]) or "(no title)"}<br>'
                       f'<a href="{u}" rel="noreferrer">{u}</a><br><small>search: {escape(r["query"])}</small></p></div>')
            print(f"{n}\t{name}\t{r['title']}\t{r['URL']}")
    path = folder / "validation-sample.html"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{path}: {n} rows; " + ", ".join(f"{k.lower()} {min(len(v), PER_GROUP)} of {len(v)}" for k, v in groups.items()))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    wants_sample = "--sample" in argv
    if wants_sample:
        argv.remove("--sample")
    if len(argv) > 1 or any(x.startswith("-") for x in argv):
        print(__doc__)
        return 2
    folder = Path(argv[0]) if argv else FOLDER
    return sample(folder) if wants_sample else check(folder)


if __name__ == "__main__":
    sys.exit(main())
