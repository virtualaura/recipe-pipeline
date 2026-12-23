"""Function-level inventory of the version chains, for the v0.1 merge plan (read-only; parses files, runs nothing).

    venv/bin/python tools/chain_functions.py
Input: docs/results/version-chains.csv (tools/chain_inventory.py). For every reached file of a family with more than one file,
and for every reached file that patches another module (docs/results/runtime-patches.csv):
  docs/results/chain-functions.csv : every top-level function and class: file, name, kind, first line, lines.
  docs/results/chain-takes.csv     : every name a file takes from another project module of a chain (by `from M import n`
                                     or `M.n` on an imported module), and the file where that name is finally defined
                                     (followed through re-imports). `*` marks a star import.
  docs/results/chain-function-diffs.csv : per family with more than one reached file, every function or class defined in
                                     two or more of them: same code in all (compared by syntax tree) or not.
"""
import ast
import csv
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs/results"
files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.py"], capture_output=True, text=True).stdout.split()
by_stem = {}
for f in files:
    by_stem.setdefault(Path(f).stem, []).append(f)
rows = list(csv.DictReader(open(RES / "version-chains.csv")))
fam_n = {}
for r in rows:
    fam_n[r["family"]] = fam_n.get(r["family"], 0) + 1
scope = {r["file"] for r in rows if r["reached by a pipeline command"] == "yes" and fam_n[r["family"]] > 1}
scope |= {r["file"] for r in csv.DictReader(open(RES / "runtime-patches.csv")) if r["file reached by a pipeline command"] == "yes"}

trees = {}


def tree(f):
    if f not in trees:
        try:
            trees[f] = ast.parse((ROOT / f).read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            trees[f] = ast.Module(body=[], type_ignores=[])
    return trees[f]


def resolve(stem, near):
    """File of a project module named `stem`; the one in the importing file's folder first."""
    c = by_stem.get(stem, [])
    same = [x for x in c if Path(x).parent == Path(near).parent]
    return (same or c or [None])[0]


def defs(f):
    return {n.name: n for n in tree(f).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))} | \
           {t.id: n for n in tree(f).body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}


def imports(f):
    """name -> (module file, original name) for `from M import n`; alias -> module file for `import M`; star modules."""
    names, mods, stars = {}, {}, []
    for n in ast.walk(tree(f)):
        if isinstance(n, ast.ImportFrom) and n.module:
            m = resolve(n.module.split(".")[-1], f)
            for a in n.names:
                if a.name == "*" and m:
                    stars.append(m)
                elif m:
                    names[a.asname or a.name] = (m, a.name)
                elif resolve(a.name, f):
                    mods[a.asname or a.name] = resolve(a.name, f)
        elif isinstance(n, ast.Import):
            for a in n.names:
                m = resolve(a.name.split(".")[-1], f)
                if m:
                    mods[a.asname or a.name.split(".")[0]] = m
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "import_module" and n.args and \
                isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
            m = resolve(n.args[0].value.split(".")[-1], f)
            if m:
                mods.setdefault(n.args[0].value.split(".")[-1], m)
    return names, mods, stars


def origin(m, name, seen=()):
    """File where `name`, as seen in module file `m`, is defined."""
    if m in seen or m is None:
        return m
    if name in defs(m):
        return m
    names, _, stars = imports(m)
    if name in names:
        return origin(names[name][0], names[name][1], seen + (m,))
    for s in stars:
        o = origin(s, name, seen + (m,))
        if o and name in defs(o):
            return o
    return m


with open(RES / "chain-functions.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("file", "name", "kind", "first line", "lines"))
    for f in sorted(scope):
        for n in tree(f).body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                w.writerow((f, n.name, "class" if isinstance(n, ast.ClassDef) else "function", n.lineno,
                            (n.end_lineno or n.lineno) - n.lineno + 1))
takes = 0
with open(RES / "chain-takes.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("file", "name taken", "from module", "defined in", "how"))
    for f in sorted(scope):
        names, mods, stars = imports(f)
        out = set()
        for local, (m, orig) in names.items():
            if m != f:
                out.add((orig, m, origin(m, orig), "from-import"))
        for n in ast.walk(tree(f)):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in mods:
                m = mods[n.value.id]
                if m != f:
                    out.add((n.attr, m, origin(m, n.attr), "module attribute"))
        for s in stars:
            out.add(("*", s, s, "star import"))
        for name, m, o, how in sorted(out):
            w.writerow((f, name, m, o, how))
            takes += 1
print(f"{len(scope)} files; chain-functions.csv and chain-takes.csv written ({takes} names taken)")

# Families with more than one reached file: is each same-named top-level function or class the same code in every version?
reached = {r["file"] for r in rows if r["reached by a pipeline command"] == "yes"}
fam_reached = {}
for r in rows:
    if r["file"] in reached and fam_n[r["family"]] > 1:
        fam_reached.setdefault(r["family"], []).append(r["file"])
same_n = diff_n = 0
with open(RES / "chain-function-diffs.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("family", "name", "versions that define it", "same code in all", "distinct versions of the code"))
    for fa, fs in sorted(fam_reached.items()):
        if len(fs) < 2:
            continue
        bodies = {}
        for f in sorted(fs):
            for n in tree(f).body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    bodies.setdefault(n.name, {})[f] = ast.dump(n, annotate_fields=False, include_attributes=False)
        for name, per in sorted(bodies.items()):
            if len(per) < 2:
                continue
            k = len(set(per.values()))
            same_n += k == 1
            diff_n += k > 1
            w.writerow((fa, name, " ".join(Path(f).name for f in sorted(per)), "yes" if k == 1 else "no", k))
print(f"chain-function-diffs.csv: {same_n} names with the same code in every reached version, {diff_n} that differ")
