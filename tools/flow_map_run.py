"""The phase 0a runs: the line pick, the traced example run, and the traced check of every English line in batches.

    venv/bin/python tools/flow_map_run.py pick
    venv/bin/python tools/flow_map_run.py examples
    venv/bin/python tools/flow_map_run.py coverage [--batches N] [--batch-size 3500]
Each command needs its own run go. examples and coverage run pipeline records --dry, which rewrites
input/masters/helper-files/NON-LATIN.csv; that file is copied first and put back at the end, also after a failure.
- pick: tools/flow_map_lines.py --coverage. Stops when a line list exists, so a finished list is not overwritten.
- examples: the addresses of docs/flow-map/trace-urls.txt with full call rows, in work/flow-map/examples; then ready counts and merge.
- coverage: the addresses of work/flow-map/coverage-urls.txt, shuffled once with a fixed seed, in batches, each in
  work/flow-map/coverage/batch-NNN; then merge-coverage over the finished batches. --batches N: the first N batches only (1: the sample).
  A finished batch (done.json) is skipped. After a batch, its step files are removed; the trace, the logs and the figures stay. The first
  batch keeps everything, so that its size can be measured. Stops when less than 20 GB is free.
  work/flow-map/coverage/batches.csv: per batch the seconds per step, the highest memory of one process, the trace and folder size.
A folder left by a stopped run is renamed (-stopped-TIME), not removed. New lines of the step logs are printed while a step runs, and the
step and its time every 30 seconds when it writes nothing.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
WORK, DOCS = ROOT / "work/flow-map", ROOT / "docs/flow-map"
NON_LATIN = ROOT / "input/masters/helper-files/NON-LATIN.csv"
SEED, SIZE, FREE, QUIET = 27, 3500, 20 * 10**9, 30                  # shuffle, addresses per batch, bytes, seconds
STEP_FOLDERS = ("load", "capture", "leftover", "dry", "write", "raw")
FIGURES = ("batch", "addresses", "English recipes", "seconds", "seconds per step", "highest memory of one process, bytes", "trace bytes", "folder bytes")


def say(text):
    print(f"flow-map run: {text}", flush=True)


def records(urls, work, *lists):
    """The command of one traced dry run."""
    return [PY, "-m", "pipeline", "records", "--urls", str(urls), "--dry", "--keep", "--work", str(work), "--parts", "1",
            "--trace", str(work / "trace"), *map(str, lists)]


def tool(name, *args):
    p = subprocess.run([PY, str(ROOT / "tools" / name), *map(str, args)], cwd=ROOT)
    if p.returncode:
        sys.exit(p.returncode)


class Logs:
    """The lines written to the logs of a run since the last look."""
    def __init__(self, work):
        self.work, self.read, self.step = work, {}, "start"

    def new(self):
        out = []
        logs = [self.work / "records.log", *sorted(self.work.glob("p*/*.log"), key=lambda f: f.stat().st_mtime)]
        for f in logs:
            if not f.exists():
                continue
            if f.name != "records.log" and f not in self.read:
                self.step = f.stem
            with open(f, "rb") as fh:
                fh.seek(self.read.get(f, 0))
                data = fh.read()
            whole = data[:data.rfind(b"\n") + 1]
            self.read[f] = self.read.get(f, 0) + len(whole)
            out += [f"{f.stem}: {x}" for x in whole.decode("utf-8", "replace").splitlines() if x.strip()]
        return out


def traced_run(cmd, work, name):
    """Runs one records command and prints its logs. Returns (seconds, highest memory of one process in bytes, text of records.log)."""
    t0 = last = time.time()
    logs = Logs(work)
    with open(work / "records.log", "w") as log:
        p = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    code = None
    try:
        while code is None:
            pid, status, use = os.wait4(p.pid, os.WNOHANG)
            if pid:
                p.returncode = code = os.waitstatus_to_exitcode(status)
            for x in logs.new():
                say(f"{name}, {time.time() - t0:.0f}s, {x}")
                last = time.time()
            if code is None:
                if time.time() - last >= QUIET:
                    say(f"{name}, {time.time() - t0:.0f}s, {logs.step}: running")
                    last = time.time()
                time.sleep(min(1, QUIET))
    finally:
        if code is None:                                           # this script is being stopped: stop what it started
            os.killpg(p.pid, signal.SIGTERM)
            p.wait()
    if code:
        say(f"{name}, exit {code}; logs in {work}")
        sys.exit(code if code > 0 else 1)
    return round(time.time() - t0), use.ru_maxrss * (1 if sys.platform == "darwin" else 1024), (work / "records.log").read_text()


class NonLatin:
    """Keeps NON-LATIN.csv as it was. A copy left by a run that was killed is the older, right one, so it is not replaced."""
    def __enter__(self):
        self.copy = WORK / "NON-LATIN.before.csv"
        if not self.copy.exists() and NON_LATIN.exists():
            shutil.copy2(NON_LATIN, self.copy.with_suffix(".part"))
            self.copy.with_suffix(".part").replace(self.copy)

    def __exit__(self, *error):
        if self.copy.exists():
            shutil.copy2(self.copy, NON_LATIN)
            self.copy.unlink()
            say(f"{NON_LATIN.name} put back")


def fresh(work):
    """An empty folder; what a stopped run left there is renamed."""
    if work.exists():
        old = work.with_name(f"{work.name}-stopped-{time.strftime('%Y%m%d-%H%M%S')}")
        work.rename(old)
        say(f"{work.name} was not finished, renamed to {old.name}")
    work.mkdir(parents=True)


def size(folder):
    return sum(f.stat().st_size for f in Path(folder).rglob("*") if f.is_file())


def need(*files):
    missing = [str(f) for f in files if not f.is_file()]
    if missing:
        sys.exit("stopped: missing " + ", ".join(missing))


def room():
    free = shutil.disk_usage(WORK).free
    if free < FREE:
        sys.exit(f"stopped: {free / 1e9:.0f} GB free, {FREE / 1e9:.0f} GB needed")


def pick():
    have = [str(f) for f in (DOCS / "trace-lines.csv", DOCS / "trace-urls.txt", WORK / "coverage-lines.csv", WORK / "coverage-urls.txt") if f.exists()]
    if have:
        sys.exit("stopped: a line list is already there: " + ", ".join(have))
    tool("flow_map_lines.py", "--coverage")


def examples():
    urls, lines, work = DOCS / "trace-urls.txt", DOCS / "trace-lines.csv", WORK / "examples"
    need(urls, lines)
    if (work / "done.json").exists():
        sys.exit(f"stopped: {work} holds a finished run")
    room()
    fresh(work)
    with NonLatin():
        sec, memory, _ = traced_run(records(urls, work, "--calls", lines), work, "examples")
    tool("ready_counts.py", "write", work, work / "ready.csv")
    tool("line_trace.py", "merge", work / "trace")
    (work / "done.json").write_text(json.dumps({"seconds": sec, "highest memory of one process, bytes": memory}))
    say(f"examples done, {sec}s")


def split(urls, batch_size):
    """The batches: every address once, shuffled with a fixed seed."""
    urls = [u for u in urls.read_text().split("\n") if u.strip()]
    random.Random(SEED).shuffle(urls)
    return [urls[i:i + batch_size] for i in range(0, len(urls), batch_size)]


def coverage(count, batch_size):
    urls, lines, top = WORK / "coverage-urls.txt", WORK / "coverage-lines.csv", WORK / "coverage"
    need(urls, lines)
    batches = split(urls, batch_size)
    top.mkdir(exist_ok=True)
    plan = {"batch size": batch_size, "seed": SEED, "addresses sha256": hashlib.sha256(urls.read_bytes()).hexdigest()}
    if (top / "plan.json").exists() and json.loads((top / "plan.json").read_text()) != plan:
        sys.exit(f"stopped: {top} holds batches of another size or address list")
    (top / "plan.json").write_text(json.dumps(plan))
    todo, t0 = batches[:count], time.time()
    folder = lambda n: top / f"batch-{n:03d}"
    with NonLatin():
        for n, batch in enumerate(todo, 1):
            work = folder(n)
            if (work / "done.json").exists():
                continue
            room()
            fresh(work)
            (work / "urls.txt").write_text("".join(u + "\n" for u in batch))
            sec, memory, log = traced_run(records(work / "urls.txt", work, "--coverage", lines), work, f"batch {n}/{len(batches)}")
            m = re.search(r"done, (\d+) English recipes, seconds (\{.*\})", log)
            row = (work.name, len(batch), int(m[1]) if m else "", sec, m[2] if m else "", memory, size(work / "trace"), size(work))
            if n > 1:
                for x in STEP_FOLDERS:
                    shutil.rmtree(work / "p0" / x, ignore_errors=True)
            (work / "done.part").write_text(json.dumps(dict(zip(FIGURES, row))))
            (work / "done.part").replace(work / "done.json")
            figures(top)
            say(f"batch {n}/{len(batches)} done, {sec}s; this start {time.time() - t0:.0f}s")
    done = [folder(n) for n in range(1, len(batches) + 1) if (folder(n) / "done.json").exists()]
    whole = len(done) == len(batches)
    say(f"{len(done)} of {len(batches)} batches finished" + ("" if whole else "; lines not seen are checked when all are finished"))
    tool("line_trace.py", "merge-coverage", *(d / "trace" for d in done), *(["--lines", lines] if whole else []))


def figures(top):
    with open(top / "batches.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, FIGURES)
        w.writeheader()
        w.writerows(json.loads(f.read_text()) for f in sorted(top.glob("batch-*/done.json"), key=lambda f: int(f.parent.name.split("-")[1])))


def positive(x):
    if int(x) < 1:
        raise argparse.ArgumentTypeError("1 or more")
    return int(x)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("pick"); sub.add_parser("examples")
    c = sub.add_parser("coverage")
    c.add_argument("--batches", type=positive); c.add_argument("--batch-size", type=positive, default=SIZE)
    a = ap.parse_args(argv)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))        # so that a stop also puts NON-LATIN.csv back
    if a.command == "coverage":
        coverage(a.batches, a.batch_size)
    else:
        {"pick": pick, "examples": examples}[a.command]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
