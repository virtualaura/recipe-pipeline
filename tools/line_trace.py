"""The function calls of a traced run, per chosen line, and the checks of the flow map against them (phase 0a).

    venv/bin/python tools/line_trace.py merge DIR       DIR: written by pipeline records --trace DIR --calls trace-lines.csv
    venv/bin/python tools/line_trace.py merge-coverage DIR
    venv/bin/python tools/line_trace.py check
    venv/bin/python tools/line_trace.py coverage
merge: writes docs/flow-map/trace-calls.csv, one row per call and line, in run order: step, process, order, line, how the line was found
("in the arguments", "in a list in the arguments", or "inside such a call": the text was already changed, or the call reads
something else of the same recipe), file, function, its first line, the arguments before, the value given back, the arguments
that were changed, and "no change" when it gave back nothing new and changed nothing.
merge-coverage: writes docs/flow-map/coverage-calls.csv, one compact row per line, file and function, from the coverage trace.
check: writes docs/flow-map/check.csv and exits 1 when it has rows: a function of trace-calls.csv that no map file names, or a
function named in a map file that is not in the code.
coverage: writes docs/flow-map/coverage.csv: every function named in the map files 01 to 05 and 08 that no traced line reached.
When coverage-calls.csv exists, that file is the reached set. When it is absent, trace-calls.csv is used, as before.
Also writes coverage-counts.csv: functions named, functions reached, functions not reached, and coverage lines that reached a function.
A map file names a function as `path/file.py:function`, in backticks; the line number may follow (`path/file.py:function:120`).
"""
import ast
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "docs/flow-map"
NAMED = re.compile(r"`([\w./-]+\.py):(\w+)(?::\d+)?`")
HEAD = ("step", "process", "order", "line", "how the line was found", "file", "function", "first line", "arguments before", "value given back",
        "arguments changed", "result")
csv.field_size_limit(sys.maxsize)


def result(call, back):
    if back is None:
        return "did not return"
    if back["changed"]:
        return "arguments changed"
    return "no change" if back["value"] == "null" or back["value"] in call["arguments"].values() else "value given back"


def merge(folder, out):
    """Rows of every process below `folder`, processes in the order they started."""
    rows, order = [], 0
    files = sorted(Path(folder).rglob("*.jsonl"), key=lambda f: int(f.stem.split("-")[1]))
    if not files:
        sys.exit(f"no trace in {folder}")
    for f in files:
        with open(f, encoding="utf-8") as fh:
            events = [json.loads(x) for x in fh if x.strip()]
        bad = [e for e in events if e["ev"] == "trace error"]
        if bad:
            sys.exit(f"{f}: recording error {bad[0]}")
        back = {e["call"]: e for e in events if e["ev"] == "return"}
        calls = {e["call"]: e for e in events if e["ev"] == "call"}
        step, found = str(f.parent.relative_to(folder)), {}
        for n, c in calls.items():
            order += 1
            if c["lines"]:
                found[n] = c["lines"]
                held = {x: "in the arguments" if w == "line" else "in a list in the arguments" for x, w in c["lines"].items()}
            else:                                                    # the lines of the nearest call around it
                found[n] = found[c["inside"]]
                held = dict.fromkeys(found[n], "inside such a call")
            b = back.get(n)
            for line, how in held.items():
                rows.append((step, f.stem, order, line, how, c["file"], c["function"], c["first line"], json.dumps(c["arguments"], ensure_ascii=False),
                             b["value"] if b else "", json.dumps(b["changed"], ensure_ascii=False) if b and b["changed"] else "", result(c, b)))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([HEAD, *rows])
    return rows


def traced(folder):
    path = Path(folder) / "trace-calls.csv"
    if not path.exists():
        sys.exit(f"no {path}: run merge first")
    with open(path, newline="", encoding="utf-8") as fh:
        got = {(r["file"], r["function"]) for r in csv.DictReader(fh)}
    return got or sys.exit(f"{path} has no call")


def merge_coverage(folder, out):
    """One compact row per line, file and function, from coverage events below `folder`."""
    seen, rows = set(), []
    files = sorted(Path(folder).rglob("*.jsonl"), key=lambda f: int(f.stem.split("-")[1]))
    if not files:
        sys.exit(f"no trace in {folder}")
    for f in files:
        with open(f, encoding="utf-8") as fh:
            events = [json.loads(x) for x in fh if x.strip()]
        bad = [e for e in events if e["ev"] == "trace error"]
        if bad:
            sys.exit(f"{f}: recording error {bad[0]}")
        step = str(f.parent.relative_to(folder))
        for e in events:
            if e["ev"] != "coverage":
                continue
            key = (e["line"], e["file"], e["function"])
            if key not in seen:
                seen.add(key)
                rows.append((step, e["line"], e["file"], e["function"]))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([("step", "line", "file", "function"), *rows])
    return rows


def reached(folder):
    """Functions reached by a traced line: coverage-calls.csv when that file exists, else trace-calls.csv."""
    cover = Path(folder) / "coverage-calls.csv"
    if cover.exists():
        with open(cover, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        got = {(r["file"], r["function"]) for r in rows}
        lines = {r["line"] for r in rows}
        return got, lines, True
    path = Path(folder) / "trace-calls.csv"
    if not path.exists():
        sys.exit(f"no {path}: run merge first")
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    got = {(r["file"], r["function"]) for r in rows}
    if not got:
        sys.exit(f"{path} has no call")
    return got, {r["line"] for r in rows}, False


def named(folder, pattern="[0-9][0-9]-*.md"):
    """{(file, function): [map files]}"""
    out = {}
    for p in sorted(Path(folder).glob(pattern)):
        for m in NAMED.finditer(p.read_text(encoding="utf-8")):
            out.setdefault(m.groups(), []).append(p.name)
    return out


def in_code(file, function, root=ROOT):
    path = Path(root) / file
    return path.is_file() and any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == function
                                  for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))))


def save(path, head, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([head, *rows])
    return rows


def check(folder=MAP, root=ROOT):
    calls, maps = traced(folder), named(folder)
    rows = [("traced, not in the map", f, n, "") for f, n in sorted(calls - set(maps))]
    rows += [("in the map, not in the code", f, n, " ".join(sorted(set(p)))) for (f, n), p in sorted(maps.items()) if not in_code(f, n, root)]
    return save(Path(folder) / "check.csv", ("problem", "file", "function", "map files"), rows)


def coverage(folder=MAP):
    calls, lines, _ = reached(folder)
    named_fns = named(folder, "0[123458]-*.md")
    rows = [(f, n, " ".join(sorted(set(p)))) for (f, n), p in sorted(named_fns.items()) if (f, n) not in calls]
    save(Path(folder) / "coverage.csv", ("file", "function not reached by a traced line", "map files"), rows)
    save(Path(folder) / "coverage-counts.csv", ("measure", "count"),
         [("functions named", len(named_fns)), ("functions reached", len(set(named_fns) & calls)),
          ("functions not reached", len(rows)), ("coverage lines that reached a function", len(lines))])
    return rows


if __name__ == "__main__":
    if sys.argv[1:2] == ["merge"] and len(sys.argv) == 3:
        r = merge(sys.argv[2], MAP / "trace-calls.csv")
        print(f"{len(r)} rows, {len({x[2] for x in r})} calls, {len({x[3] for x in r})} lines, {len({(x[5], x[6]) for x in r})} functions")
    elif sys.argv[1:2] == ["merge-coverage"] and len(sys.argv) == 3:
        r = merge_coverage(sys.argv[2], MAP / "coverage-calls.csv")
        print(f"{len(r)} rows, {len({x[1] for x in r})} lines, {len({(x[2], x[3]) for x in r})} functions")
    elif sys.argv[1:] == ["check"]:
        r = check()
        print(f"{len(r)} rows in docs/flow-map/check.csv")
        sys.exit(bool(r))
    elif sys.argv[1:] == ["coverage"]:
        print(f"{len(coverage())} functions not reached by a traced line, in docs/flow-map/coverage.csv")
    else:
        sys.exit(__doc__)
