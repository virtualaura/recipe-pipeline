"""Inventory of version chains and run-time patching in the tracked Python code (read-only; reads files only).

    venv/bin/python tools/chain_inventory.py
A family is a file name without its version suffix (`_v15`, `_v3_15`, `_v14a`). For each tracked .py file: the family,
whether a pipeline command reaches it, the lines, and the project modules it imports.
Patching = an assignment to an attribute of another module (`mod.name = ...`, or `setattr(mod, ...)`), found by
parsing the file (ast).
Reached: start from docs/port/used-files.csv (imports from the pipeline commands), then add, until nothing changes,
every project module a reached file imports and every script a reached file names in a string other than a docstring (`x.py`, or the module
after "-m"), because the steps run as separate scripts (pipeline/records.py: capture, leftover, line JSON writer).
Writes docs/results/version-chains.csv (one row per file), version-families.csv (one row per family with more than one
file), runtime-patches.csv (one row per patch).
`from PACKAGE import NAME` counts NAME as a module only when PACKAGE/NAME.py is a tracked file; a function or value with the
name of some file (`from phase5.line_optional_v15 import line_optional`) is not a module.
"""
import ast
import collections
import csv
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs/results"
VER = re.compile(r"^(?P<base>.+?)_v(?P<ver>\d+(?:_\d+)?[a-z]?)$")
files = [f for f in subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.py"], capture_output=True, text=True).stdout.split()]
used = {r["file"] for r in csv.DictReader(open(ROOT / "docs/port/used-files.csv")) if r["used"] == "1"}
stem_of = {f: Path(f).stem for f in files}
by_stem = collections.defaultdict(list)
for f, s in stem_of.items():
    by_stem[s].append(f)


def submodule(f, node, name):
    """True when `from PACKAGE import name` in file f names a tracked file PACKAGE/name.py: PACKAGE seen from the repository, from
    the folder of f, or, for steps that put their own folder on sys.path, from any folder."""
    pack = (node.module or "").replace(".", "/")
    if node.level:
        base = Path(f).parents[node.level - 1] / pack
        return str(base / f"{name}.py") in stem_of
    tail = f"{pack}/{name}.py"
    return any(g == tail or g.endswith("/" + tail) for g in by_stem[name])


def family(f):
    s = stem_of[f]
    m = VER.match(s)
    return (str(Path(f).parent / m["base"]), m["ver"]) if m else (str(Path(f).parent / s), "")


rows, patches, links = [], [], {}
for f in files:
    src = (ROOT / f).read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(src)
    except SyntaxError:
        continue
    mods, alias = set(), {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                last = a.name.split(".")[-1]
                if last in by_stem:
                    mods.add(last)
                    alias[a.asname or a.name.split(".")[0]] = last
        elif isinstance(n, ast.ImportFrom):
            last = (n.module or "").split(".")[-1]
            if last in by_stem:
                mods.add(last)
            for a in n.names:
                if a.name in by_stem and submodule(f, n, a.name):
                    mods.add(a.name)
                    alias[a.asname or a.name] = a.name
    for n in ast.walk(tree):
        targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AugAssign) else []
        for t in targets:
            for x in (t.elts if isinstance(t, ast.Tuple) else [t]):
                if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id in alias:
                    patches.append((f, n.lineno, alias[x.value.id], x.attr))
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "setattr" and n.args and \
                isinstance(n.args[0], ast.Name) and n.args[0].id in alias:
            patches.append((f, n.lineno, alias[n.args[0].id], "setattr"))
    named = set()
    docs = {id(b.body[0].value) for b in ast.walk(tree)
            if isinstance(b, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and b.body
            and isinstance(b.body[0], ast.Expr) and isinstance(b.body[0].value, ast.Constant)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:   # docstrings name old files
            for m in re.findall(r"([\w./-]+)\.py\b", n.value):
                if Path(m).name in by_stem:
                    named.add(Path(m).name)
            if re.fullmatch(r"[\w.]+", n.value) and n.value.split(".")[-1] in by_stem and "." in n.value:
                named.add(n.value.split(".")[-1])
    links[f] = {g for m in (mods | named) for g in by_stem[m]}
    fam, ver = family(f)
    rows.append((f, fam, ver, "yes" if f in used else "no", src.count("\n") + 1,
                 " ".join(sorted(m for m in mods if m != stem_of[f]))))

reach, todo = set(used), list(used)
while todo:
    for g in links.get(todo.pop(), ()):
        if g not in reach:
            reach.add(g)
            todo.append(g)
rows = [(r[0], r[1], r[2], "yes" if r[0] in reach else "no", *r[4:]) for r in rows]
used = reach
fams = collections.defaultdict(list)
for r in rows:
    fams[r[1]].append(r)
with open(RES / "version-chains.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("file", "family", "version", "reached by a pipeline command", "lines", "project modules it imports"))
    w.writerows(sorted(rows, key=lambda r: (r[1], r[0])))
multi = {k: v for k, v in fams.items() if len(v) > 1}
with open(RES / "version-families.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("family", "files", "files reached", "lines in all files", "lines in reached files", "versions"))
    for k, v in sorted(multi.items(), key=lambda kv: -len(kv[1])):
        w.writerow((k, len(v), sum(r[3] == "yes" for r in v), sum(r[4] for r in v),
                    sum(r[4] for r in v if r[3] == "yes"), " ".join(sorted(r[2] or "-" for r in v))))
with open(RES / "runtime-patches.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("file", "line", "module changed", "name replaced", "file reached by a pipeline command"))
    w.writerows((p[0], p[1], p[2], p[3], "yes" if p[0] in used else "no") for p in sorted(patches))
reached_multi = [r for v in multi.values() for r in v if r[3] == "yes"]
print(f"{len(rows)} files; {len(multi)} families with more than one file; {len(reached_multi)} reached files in them, "
      f"{sum(r[4] for r in reached_multi)} lines; {len(patches)} patches, "
      f"{sum(p[0] in used for p in patches)} in reached files")
