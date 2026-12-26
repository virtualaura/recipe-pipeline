"""Function-level inventory of the version chains, for the v0.1 merge plan (read-only; parses files, runs nothing).

    venv/bin/python tools/chain_functions.py
Input: docs/results/version-chains.csv (tools/chain_inventory.py). For every reached file of a family with more than one file,
and for every reached file that patches another module (docs/results/runtime-patches.csv):
  docs/results/chain-functions.csv : every top-level function and class: file, name, kind, first line, lines.
  docs/results/chain-takes.csv     : every name a file takes from another project module of a chain (by `from M import n`
                                     or `M.n` on an imported module), and the file where that name is finally defined
                                     (followed through re-imports). `*` marks a star import.
  docs/results/chain-function-diffs.csv : per family with more than one reached file, every function or class defined in
                                     two or more of them: same code in all (compared by syntax tree) or not; and, for the
                                     same code, the module-level names it reads that are not the same in all those versions.
  docs/results/chain-module-values.csv : per such family, every module-level constant, path or import that is not the same in
                                     two versions that both hold a function reading it: its text per version, and the
                                     functions that read it, split into same-code and differing functions.
A name counts as different when its own statement differs (compared by syntax tree) or when it is built from a module-level
name that differs (`LINE = re.compile(UNITS)`); the column "why" says which. Functions called by a function are not values:
chain-function-diffs.csv lists the ones that differ.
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
FUNC = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def module_values(f):
    """name -> [statements that set it at module level] (constants, paths, imports), also inside if / try / for / with blocks."""
    out = {}

    def add(name, node):
        out.setdefault(name, []).append(node)

    def walk(body):
        for n in body:
            if isinstance(n, FUNC):
                continue
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    one = ast.ImportFrom(n.module, [a], n.level) if isinstance(n, ast.ImportFrom) else ast.Import([a])
                    add(a.asname or a.name.split(".")[0], one)      # one name of the statement, not its whole list
                continue
            targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AnnAssign, ast.AugAssign, ast.For)) else \
                [i.optional_vars for i in n.items if i.optional_vars] if isinstance(n, ast.With) else []
            for x in targets:
                for y in ast.walk(x):
                    if isinstance(y, ast.Name) and isinstance(y.ctx, ast.Store):
                        add(y.id, n)
                    elif isinstance(y, (ast.Subscript, ast.Attribute)) and isinstance(y.value, ast.Name):
                        add(y.value.id, n)                           # TABLE["x"] = ... changes TABLE
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute) and \
                    isinstance(n.value.func.value, ast.Name):
                add(n.value.func.value.id, n)                        # TABLE.update(...) changes TABLE
            for part in ("body", "orelse", "finalbody"):
                walk(getattr(n, part, []) if isinstance(getattr(n, part, []), list) else [])
            for h in getattr(n, "handlers", []):
                walk(h.body)
    walk(tree(f).body)
    return out


def reads(node):
    """Names a function or class reads that are not its own: loaded, and neither an argument nor set inside (unless `global`)."""
    args, stored, loaded, glob = set(), set(), set(), set()
    for n in ast.walk(node):
        if isinstance(n, ast.arg):
            args.add(n.arg)
        elif isinstance(n, ast.Global):
            glob |= set(n.names)
        elif isinstance(n, ast.Name):
            (loaded if isinstance(n.ctx, ast.Load) else stored).add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            stored |= {a.asname or a.name.split(".")[0] for a in n.names}
    return (loaded | glob) - ((args | stored) - glob)


def dump(nodes):
    return "\n".join(ast.dump(n, annotate_fields=False, include_attributes=False) for n in nodes)


def differing_values(fs):
    """{name: why} for the module-level names of these versions: "own text" or "built from NAME"; a name one version lacks differs."""
    vals = {f: module_values(f) for f in fs}
    names = {n for v in vals.values() for n in v}
    out = {n: "own text" for n in names if len({dump(vals[f].get(n, [])) for f in fs}) > 1}
    change = True
    while change:
        change = False
        for n in sorted(names - set(out)):
            used = {x.id for f in fs for s in vals[f].get(n, []) for x in ast.walk(s) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)}
            hit = sorted((used & set(out)) - {n})
            if hit:
                out[n], change = "built from " + " ".join(hit), True
    return out, vals


value_rows = []
same_n = diff_n = with_value = 0
with open(RES / "chain-function-diffs.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("family", "name", "versions that define it", "same code in all", "distinct versions of the code",
                "module values it reads that differ"))
    for fa, fs in sorted(fam_reached.items()):
        if len(fs) < 2:
            continue
        bodies, cache, fam_values = {}, {}, {}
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
            vs = tuple(sorted(per))
            if vs not in cache:
                cache[vs] = differing_values(vs)
            why, vals = cache[vs]
            hit = sorted(set().union(*(reads(n) for f in vs for n in tree(f).body if isinstance(n, FUNC) and n.name == name)) & set(why))
            with_value += k == 1 and bool(hit)
            for x in hit:
                fam_values.setdefault((x, vs), []).append((name, k == 1))
            w.writerow((fa, name, " ".join(Path(f).name for f in vs), "yes" if k == 1 else "no", k, " ".join(hit)))
        for (x, vs), funcs in sorted(fam_values.items()):
            why, vals = cache[vs]
            nodes = [n for f in vs for n in vals[f].get(x, [])]
            kind = "import" if all(isinstance(n, (ast.Import, ast.ImportFrom)) for n in nodes) else \
                "path" if any("__file__" in dump([n]) or "ROOT" in dump([n]) for n in nodes) else "constant"
            value_rows.append((fa, x, kind, why[x], " ".join(sorted(f for f, s in funcs if s)), " ".join(sorted(f for f, s in funcs if not s)),
                               " || ".join(f"{Path(f).name}: " + (" ; ".join(ast.unparse(n) for n in vals[f].get(x, [])) or "not defined")[:600] for f in vs)))
print(f"chain-function-diffs.csv: {same_n} names with the same code in every reached version, {diff_n} that differ")
with open(RES / "chain-module-values.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(("family", "name", "kind", "why it differs", "same-code functions that read it", "differing functions that read it", "text per version"))
    w.writerows(value_rows)
print(f"chain-module-values.csv: {len(value_rows)} module-level values that differ; {with_value} of the {same_n} same-code functions read one")
