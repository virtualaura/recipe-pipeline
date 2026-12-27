"""Finish the phase 0a records run from the line lists already written. Does not pick lines again.

    venv/bin/python tools/flow_map_run_leftover_work.py
Needs the finished files docs/flow-map/trace-lines.csv, work/flow-map/coverage-urls.txt and
work/flow-map/coverage-lines.csv. Runs pipeline records --dry with the trace, then ready counts and the two merges.
Needs the phase 0a run go: it runs pipeline records --dry and rewrites input/masters/helper-files/NON-LATIN.csv.
Stops if a required list is missing, or if work/flow-map/p0 or work/flow-map/trace already exists.
Uses one part, so the coverage index is built once. Prints each step, flushed. The tracer prints
index progress. A failed step stops the script with that step's exit code.
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
WORK = ROOT / "work/flow-map"
NEED = (ROOT / "docs/flow-map/trace-lines.csv", WORK / "coverage-urls.txt", WORK / "coverage-lines.csv")
STEPS = [
    [PY, "-m", "pipeline", "records", "--urls", str(WORK / "coverage-urls.txt"), "--dry", "--keep",
     "--work", str(WORK), "--parts", "1", "--trace", str(WORK / "trace"),
     "--calls", str(ROOT / "docs/flow-map/trace-lines.csv"),
     "--coverage", str(WORK / "coverage-lines.csv")],
    [PY, str(ROOT / "tools/ready_counts.py"), "write", str(WORK), str(WORK / "ready.csv")],
    [PY, str(ROOT / "tools/line_trace.py"), "merge", str(WORK / "trace")],
    [PY, str(ROOT / "tools/line_trace.py"), "merge-coverage", str(WORK / "trace")],
]


def main():
    missing = [str(p) for p in NEED if not p.is_file()]
    if missing:
        sys.exit("stopped: missing " + ", ".join(missing))
    if (WORK / "p0").exists() or (WORK / "trace").exists():
        sys.exit(f"stopped: {WORK} already holds a records run; clear p0 to p7 and trace before starting again")
    t0 = time.time()
    for i, cmd in enumerate(STEPS, 1):
        print(f"flow-map leftover: step {i}/{len(STEPS)} {' '.join(cmd[1:])}", flush=True)
        t = time.time()
        p = subprocess.run(cmd, cwd=ROOT)
        print(f"flow-map leftover: step {i}/{len(STEPS)} exit {p.returncode}, {time.time() - t:.0f}s", flush=True)
        if p.returncode:
            sys.exit(p.returncode)
    print(f"flow-map leftover: done, {time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
