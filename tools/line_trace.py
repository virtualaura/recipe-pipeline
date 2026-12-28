"""The function calls of a traced run, per chosen line, and the checks of the flow map against them (phase 0a).

    venv/bin/python tools/line_trace.py merge DIR       DIR: written by pipeline records --trace DIR --calls trace-lines.csv
    venv/bin/python tools/line_trace.py merge-coverage DIR [DIR ...] [--lines work/flow-map/coverage-lines.csv]
    venv/bin/python tools/line_trace.py check
    venv/bin/python tools/line_trace.py coverage
merge: writes docs/flow-map/trace-calls.csv, one row per call and line, in run order: step, process, order, line, how the line was found
("in the arguments": the step received the line here; "inside such a call": called while that line was worked on, often with text that
is already cleaned), file, function, its first line, the arguments before, the value given back, the arguments that were changed, and
"no change" when it gave back nothing new and changed nothing. Also trace-no-line.csv: functions that ran while no line was
followed, and whether they also ran for an example line in that step.
merge-coverage: reads the traces of one or more runs (batches) with --coverage. Writes in docs/flow-map:
- coverage-calls.csv: one row per kind of line, step and function, with one example line;
- coverage-no-line.csv: functions that ran while no line was followed, and whether they also ran for a line in that step;
- coverage-not-seen.csv, only with --lines (all batches done): every line of that list that a step did not see, with those steps.
check: writes docs/flow-map/check.csv and exits 1 when it has rows: a function of trace-calls.csv that no map file names, or a
function named in a map file that is not in the code.
coverage: writes docs/flow-map/coverage.csv: every function named in the map files 04 to 08 and 12 that no traced line reached, as
"ran, no line recognised" or "did not run". When coverage-calls.csv exists, it is the reached set; otherwise trace-calls.csv is.
Also writes coverage-counts.csv: functions named, functions reached, and functions not reached by state.
A map file names a function as `path/file.py:function`, in backticks; the line number may follow (`path/file.py:function:120`).
"""
import argparse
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
STEPS = ("load", "capture", "leftover", "dry", "write", "raw")            # the step folders of pipeline records --trace
LINE_FILES = "0[4-8]|12"                                                      # map files of the steps that work on one line, and the helpers
NO_LINE_HEAD = ("step", "file", "function", "also ran for a line")
csv.field_size_limit(sys.maxsize)


def trace_files(folder):
    files = sorted(Path(folder).rglob("*.jsonl"), key=lambda f: int(f.stem.split("-")[1]))
    return files or sys.exit(f"no trace in {folder}")


def events(file, kinds):
    """The rows of these kinds, one at a time; a recording error stops the program."""
    with open(file, encoding="utf-8") as fh:
        for x in fh:
            if x.strip():
                e = json.loads(x)
                if e["ev"] == "trace error":
                    sys.exit(f"{file}: recording error {e}")
                if e["ev"] in kinds:
                    yield e


def result(call, back):
    if back is None:
        return "did not return"
    if back["changed"]:
        return "arguments changed"
    return "no change" if back["value"] == "null" or back["value"] in call["arguments"].values() else "value given back"


def merge(folder, out):
    """Rows of every process below `folder`, processes in the order they started."""
    rows, order, idle = [], 0, set()
    for f in trace_files(folder):
        back, calls = {}, {}
        step, found = str(f.parent.relative_to(folder)), {}
        for e in events(f, ("call", "return", "no line")):
            if e["ev"] == "no line":
                idle.add((step, e["file"], e["function"]))
            else:
                (calls if e["ev"] == "call" else back)[e["call"]] = e
        for n, c in calls.items():
            order += 1
            if c["lines"]:
                found[n] = c["lines"]
                held = dict.fromkeys(c["lines"], "in the arguments")
            else:                                                    # the lines of the nearest call around it
                found[n] = found[c["inside"]]
                held = dict.fromkeys(found[n], "inside such a call")
            b = back.get(n)
            for line, how in held.items():
                rows.append((step, f.stem, order, line, how, c["file"], c["function"], c["first line"], json.dumps(c["arguments"], ensure_ascii=False),
                             b["value"] if b else "", json.dumps(b["changed"], ensure_ascii=False) if b and b["changed"] else "", result(c, b)))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    save(Path(out).parent / "trace-no-line.csv", (*NO_LINE_HEAD[:3], "also ran for an example line"), no_line_rows(idle, {(r[0], r[5], r[6]) for r in rows}))
    return save(out, HEAD, rows)


def no_line_rows(idle, reached):
    return [(*x, "yes" if x in reached else "no") for x in sorted(idle)]


def moved(root=ROOT):
    """{old path: new path} of the files migrated since the trace was made (docs/results/v0.1-removed-files.csv)."""
    path = Path(root) / "docs/results/v0.1-removed-files.csv"
    if not path.is_file():
        return {}
    with open(path, encoding="utf-8", newline="") as fh:
        return {r["file"]: r["replaced by"] for r in csv.DictReader(fh) if r["replaced by"]}


def traced(folder):
    path = Path(folder) / "trace-calls.csv"
    if not path.exists():
        sys.exit(f"no {path}: run merge first")
    new = moved()
    with open(path, newline="", encoding="utf-8") as fh:
        got = {(new.get(r["file"], r["file"]), r["function"]) for r in csv.DictReader(fh)}
    return got or sys.exit(f"{path} has no call")


def merge_coverage(folders, out, lines=None, steps=STEPS):
    """The coverage rows of the traces below `folders`, a step being the folder of its trace files. Returns (reached rows, functions
    without a line, lines not seen; the last is None without the list `lines`)."""
    calls, idle, files = {}, set(), [f for d in folders for f in trace_files(d)]
    at, seen = {}, {s: None for s in steps}
    if lines:
        with open(lines, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["line"].strip():
                    at.setdefault(" ".join(r["line"].split()), len(at))
        seen = {s: bytearray(len(at)) for s in steps}
    for n, f in enumerate(files, 1):
        step = f.parent.name
        for e in events(f, ("seen", "reached", "no line")):
            if e["ev"] == "reached":
                calls.setdefault((e["kind"], step, e["file"], e["function"]), e["line"])
            elif e["ev"] == "no line":
                idle.add((step, e["file"], e["function"]))
            elif lines and step in seen and e["line"] in at:
                seen[step][at[e["line"]]] = 1
        if n % 100 == 0 or n == len(files):
            print(f"merge-coverage: {n}/{len(files)} trace files", flush=True)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = save(out / "coverage-calls.csv", ("kind of line", "step", "file", "function", "example line"), [(*k, x) for k, x in sorted(calls.items())])
    none = save(out / "coverage-no-line.csv", NO_LINE_HEAD, no_line_rows(idle, {k[1:] for k in calls}))
    missed = None
    if lines:
        missed = ((x, "; ".join(s for s in steps if not seen[s][i])) for x, i in at.items())
        missed = save(out / "coverage-not-seen.csv", ("line", "steps that did not see it"), [r for r in missed if r[1]])
    return rows, none, missed


def pairs(path):
    """{(file, function)} of a CSV; empty when it is not there."""
    if not path.exists():
        return set()
    new = moved()
    with open(path, newline="", encoding="utf-8") as fh:
        return {(new.get(r["file"], r["file"]), r["function"]) for r in csv.DictReader(fh)}


def reached(folder):
    """(functions reached by a line, functions that ran without one): from the coverage files when they exist, else from the example trace."""
    folder = Path(folder)
    name = "coverage" if (folder / "coverage-calls.csv").exists() else "trace"
    return (pairs(folder / "coverage-calls.csv") if name == "coverage" else traced(folder)), pairs(folder / f"{name}-no-line.csv")


def named(folder, numbers=r"\d\d"):
    """{(file, function): [map files]} of the map files whose number matches."""
    out = {}
    for p in sorted(Path(folder).glob("[0-9][0-9]-*.md")):
        if not re.match(f"(?:{numbers})-", p.name):
            continue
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
    calls, idle = reached(folder)
    named_fns = named(folder, LINE_FILES)
    rows = [(f, n, "ran, no line recognised" if (f, n) in idle else "did not run", " ".join(sorted(set(p))))
            for (f, n), p in sorted(named_fns.items()) if (f, n) not in calls]
    save(Path(folder) / "coverage.csv", ("file", "function not reached by a traced line", "state", "map files"), rows)
    save(Path(folder) / "coverage-counts.csv", ("measure", "count"),
         [("functions named", len(named_fns)), ("functions reached", len(set(named_fns) & calls)),
          *((f"not reached: {s}", sum(r[2] == s for r in rows)) for s in ("ran, no line recognised", "did not run"))])
    return rows


def main(argv):
    if argv[:1] == ["merge"] and len(argv) == 2:
        r = merge(argv[1], MAP / "trace-calls.csv")
        print(f"{len(r)} rows, {len({x[2] for x in r})} calls, {len({x[3] for x in r})} lines, {len({(x[5], x[6]) for x in r})} functions")
    elif argv[:1] == ["merge-coverage"] and len(argv) > 1:
        ap = argparse.ArgumentParser()
        ap.add_argument("dirs", nargs="+"); ap.add_argument("--lines")
        a = ap.parse_args(argv[1:])
        rows, none, missed = merge_coverage(a.dirs, MAP, a.lines)
        print(f"{len({r[0] for r in rows})} kinds of line, {len({r[2:4] for r in rows})} functions reached, "
              f"{sum(r[3] == 'no' for r in none)} functions ran in a step without a line")
        print("lines not seen: not checked, --lines was not given" if missed is None else f"{len(missed)} lines not seen by at least one step")
    elif argv == ["check"]:
        r = check()
        print(f"{len(r)} rows in docs/flow-map/check.csv")
        return int(bool(r))
    elif argv == ["coverage"]:
        print(f"{len(coverage())} functions not reached by a traced line, in docs/flow-map/coverage.csv")
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
