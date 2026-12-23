"""Adds the last change date (ddMON) after every file name cited in a markdown document (read-only on git; rewrites the doc).

    venv/bin/python tools/date_stamp_doc.py DOC.md [--dry]
Date of a file: its last commit in this repository after the copy commit (9d9a0ca, 21 Dec 2026) that modifies it (a commit
that only adds a copied file does not count), if any; otherwise its last
commit in /Users/laura/GitHub-mini2025/recipe-global-database before 22 Dec 2026 (the code v0 copied; later commits there,
such as the DEAD CODE notes of 23 Dec, are not in v0). Files that do not exist yet get no date.
A cited name is text in backticks that is a tracked path, a file name, or a module name of a tracked .py file. A name cited
as only `_vN.py` is read as the file of the same family named earlier on the same line. Names inside fenced code blocks
are left alone, and a name that already carries a date is not stamped again.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = Path("/Users/laura/GitHub-mini2025/recipe-global-database")
COPY = "9d9a0ca81d4ed23f0ce032b5943c93324485f8fb"
doc, dry = Path(sys.argv[1]), "--dry" in sys.argv
files = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True).stdout.split("\n")
by_name = {}
for f in files:
    if f:
        by_name.setdefault(Path(f).name, []).append(f)
        if f.endswith(".py"):
            by_name.setdefault(Path(f).stem, []).append(f)
cache = {}


def date(f):
    if f not in cache:
        d = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%ad", "--date=format:%d%b",
                            "--diff-filter=M", f"{COPY}..HEAD", "--", f], capture_output=True, text=True).stdout.strip()
        if not d:
            d = subprocess.run(["git", "-C", str(OLD), "log", "-1", "--format=%ad", "--date=format:%d%b",
                                "--before=2026-12-22T00:00", "--", f], capture_output=True, text=True).stdout.strip()
        if not d:
            d = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%ad", "--date=format:%d%b", "--", f],
                               capture_output=True, text=True).stdout.strip()
        cache[f] = d.upper()
    return cache[f]


FAMILIES = {re.sub(r"(_v[\w]+)?\.py$", "", f) for f in files if f.endswith(".py")}
family = [None]                               # family base of the current top-level list entry


def base_of(f):
    return re.sub(r"(_v[\w]+)?\.py$", "", f)


def plain(t):
    """File for a backtick text that names one tracked file, else None."""
    if t in files:
        return t
    c = set(by_name.get(t, []))
    return c.pop() if len(c) == 1 else None


def find(tok, before):
    """File named by `tok`; `before` is the line up to the token. `_v2` or `_v5.py` is read as a version of the family of the
    current top-level list entry, else of a file named earlier on the same line."""
    if re.fullmatch(r"_v[\w]+(\.py)?", tok):
        suffix = tok if tok.endswith(".py") else tok + ".py"
        bases = [family[0]] + [base_of(f) for t in re.findall(r"`([\w./-]+)`", before)[::-1] for f in [plain(t)] if f]
        for b in bases:
            if b and b + suffix in files:
                return b + suffix
        return None
    return plain(tok)


out, fence, n, skipped = [], False, 0, set()
for line in doc.read_text().split("\n"):
    if line.startswith("```"):
        fence = not fence
    if fence or line.startswith("```"):
        out.append(line)
        continue

    if re.match(r"(- |\d+\. |\*\*)", line):   # a top-level entry sets the family of its short `_vN` names
        family[0] = None
        for t in re.findall(r"`([\w./-]+)`", line):
            f = t if t in FAMILIES else (base_of(plain(t)) if plain(t) else None)
            if f:
                family[0] = f
                break

    def stamp(m):
        global n
        tok, after = m.group(1), line[m.end():m.end() + 9]
        if re.match(r" \(\d\d[A-Z]{3}\)", after):
            return m.group(0)
        f = find(tok, line[:m.start()])
        if not f:
            skipped.add(tok)
            return m.group(0)
        d = date(f)
        if not d:
            return m.group(0)
        n += 1
        return f"`{tok}` ({d})"
    out.append(re.sub(r"`([\w./-]+)`", stamp, line))
if not dry:
    doc.write_text("\n".join(out))
print(f"{n} names stamped; {len(skipped)} backtick texts not a known file (left as they are)")
