"""One row per file that a traced run opened, loaded, connected to, started, wrote or removed.

    venv/bin/python tools/trace/trace_files.py DIR OUT.csv [--removed docs/results/v0.1-removed-files.csv]
DIR: a folder written by tools/trace/run_traced.py, with any folders below it (pipeline records --trace writes DIR/<part>/<step>).
Columns: step (folder below DIR, or the program), role (main or pool worker), program, process, action, file (relative when it is in
this repository), in this repository. Files of Python itself and of venv/ are left out.
--removed: a CSV with a column "file" (removed or renamed paths). Prints each one that was opened and exits 1 when there is any.
Exits 2 when DIR holds no trace, or a process has a recording error: an empty trace proves nothing.
"""
import argparse
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ACTIONS = {"open": None, "connect": None, "start": "started", "remove": "removed"}
SYSTEM = ("/dev/", "/System/", "/Library/", "/usr/", "/private/var/db/", "/opt/", "/Applications/")


def rows(folder, root=ROOT):
    """(rows, errors) of every process file below `folder`."""
    out, errors, files = [], [], sorted(Path(folder).rglob("*.jsonl"))
    for f in files:
        head = {}
        with open(f, encoding="utf-8") as fh:
            events = [json.loads(line) for line in fh if line.strip()]
        for e in events:
            if e["ev"] == "process":
                head = e
        step = str(f.parent.relative_to(folder))
        step = head.get("program", "") if step == "." else step
        for e in events:
            if e["ev"] == "trace error":
                errors.append((f.name, e["path"], e["how"]))
            if e["ev"] not in ACTIONS:
                continue
            path = e["path"]
            inside = path.startswith(f"{root}{os.sep}")
            if e["ev"] != "start":
                if inside and path.startswith(f"{root}{os.sep}venv{os.sep}") or not inside and (
                        path.startswith(SYSTEM) or f"{os.sep}Python.framework{os.sep}" in path or f"{os.sep}site-packages{os.sep}" in path):
                    continue
            action = ACTIONS[e["ev"]] or (f"connect, {e['how']}" if e["ev"] == "connect" else e["how"])
            out.append((step, head.get("role", ""), head.get("program", ""), f.stem, action,
                        path[len(str(root)) + 1:] if inside else path, "yes" if inside else "no"))
    return sorted(out), errors, len(files)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("dir"); ap.add_argument("out"); ap.add_argument("--removed")
    a = ap.parse_args(argv)
    got, errors, n = rows(a.dir)
    if not n:
        print(f"no trace in {a.dir}")
        return 2
    with open(a.out, "w", newline="") as fh:
        csv.writer(fh).writerows([("step", "role", "program", "process", "action", "file", "in this repository"), *got])
    print(f"{n} processes, {len({r[5] for r in got if r[6] == 'yes'})} files of this repository, {len(got)} rows")
    for e in errors:
        print("recording error:", *e)
    if errors:
        return 2
    if a.removed:
        with open(a.removed, newline="") as fh:
            gone = {r["file"].strip() for r in csv.DictReader(fh)}
        hit = sorted({(r[5], r[0]) for r in got if r[5] in gone})
        print(f"{len(gone)} removed files listed, {len({f for f, _ in hit})} opened")
        for f, step in hit:
            print("opened:", f, "in", step)
        return int(bool(hit))
    return 0


if __name__ == "__main__":
    sys.exit(main())
