"""Adds the last change date (ddMON) after every file name cited in a markdown document (read-only on git; rewrites the doc).

    venv/bin/python tools/date_stamp_doc.py DOC.md [--dry]
    venv/bin/python tools/date_stamp_doc.py --refs DOC.md [DOC.md ...] [--dry]
Date of a file: its last commit in this repository after the copy commit (9d9a0ca, 21 Dec 2026) that modifies it (a commit
that only adds a copied file does not count), if any; otherwise its last
commit in /Users/laura/GitHub-mini2025/recipe-global-database before 22 Dec 2026 (the code v0 copied; later commits there,
such as the DEAD CODE notes of 23 Dec, are not in v0). Files that do not exist yet get no date.
A cited name is text in backticks that is a tracked path, a file name, or a module name of a tracked .py file. A name cited
as only `_vN.py` is read as the file of the same family named earlier on the same line. Names inside fenced code blocks
are left alone, and a name that already carries a date is not stamped again.
With --refs (the flow map): only names with a file ending, also inside `path/file.py:function:line` and inside Mermaid charts; a date
that is already there is renewed. A name found in several folders is read as the one in input/masters, when there is only one. A file
not committed yet, or first committed by the copy and saved before that day, gets the day it was saved. Names without a date are printed: data that is not in git, or an unclear name.
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = Path("/Users/laura/GitHub-mini2025/recipe-global-database")
COPY = "9d9a0ca81d4ed23f0ce032b5943c93324485f8fb"
COPIED = datetime(2026, 12, 21)                # day of the copy commit
dry, refs = "--dry" in sys.argv, "--refs" in sys.argv
docs = [Path(a) for a in sys.argv[1:] if not a.startswith("--")]
doc = docs[0]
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


ENDING = r"\.(?:py|csv|md|json|jsonl|yaml|txt)"


def ref_file(name):
    """The tracked file of a name with an ending: its path, its only match, or its only match in input/masters."""
    found = [name] if name in files else [f for f in files if f.endswith("/" + name)]
    if len(found) > 1:
        found = [f for f in found if f.startswith("input/masters/") and "/archive" not in f]
    return found[0] if len(found) == 1 else None


def ref_dates(names):
    """{name: ddMON}; the git lookups run side by side."""
    at = {n: f for n in names for f in [ref_file(n)] if f}
    with ThreadPoolExecutor(8) as pool:
        days = dict(zip(sorted(set(at.values())), pool.map(date, sorted(set(at.values())))))
    for f, d in days.items():
        saved = datetime.fromtimestamp((ROOT / f).stat().st_mtime)
        if not d or d == COPIED.strftime("%d%b").upper() and saved < COPIED:
            days[f] = saved.strftime("%d%b").upper()
    return {n: days[f] for n, f in at.items()}


def stamp_refs(texts):
    """The texts with a date after every file name, in backticks or in a Mermaid chart."""
    day = r"(?: \(\d\d[A-Z]{3}\))?"
    code = re.compile(rf"`([\w./-]+{ENDING})((?::\w+)*)`{day}")
    chart = re.compile(rf"(?<![\w./-])([\w./-]+{ENDING})(?![\w/]){day}")
    split = [re.split(r"(^```.*?^```$)", t, flags=re.S | re.M) for t in texts]
    names = {m.group(1) for parts in split for i, x in enumerate(parts) if not i % 2 or x.startswith("```mermaid")
             for m in (chart if i % 2 else code).finditer(x)}
    days = ref_dates(names)
    put = lambda m, whole: f"{whole} ({days[m.group(1)]})" if m.group(1) in days else m.group(0)
    new = ["".join(x if i % 2 and not x.startswith("```mermaid") else chart.sub(lambda m: put(m, m.group(1)), x) if i % 2
                   else code.sub(lambda m: put(m, f"`{m.group(1)}{m.group(2)}`"), x) for i, x in enumerate(parts)) for parts in split]
    return new, days, sorted(names - set(days))


if refs:
    new, days, none = stamp_refs([d.read_text(encoding="utf-8") for d in docs])
    for d, t in zip(docs, new):
        if not dry:
            d.write_text(t, encoding="utf-8")
    print(f"{len(days)} files dated in {len(docs)} documents; {len(none)} names without a date: {', '.join(none)}")
    sys.exit(0)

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
