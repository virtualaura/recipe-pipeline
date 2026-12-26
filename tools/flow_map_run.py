"""Run the phase 0a line pick, the traced records pass, ready counts, and the two merges, without a prompt between them.

    venv/bin/python tools/flow_map_run.py
Needs the phase 0a run go: it reads state/phase5.db, runs pipeline records --dry, and rewrites
input/masters/helper-files/NON-LATIN.csv. It does not write the flow-map documents, and it does not run check or coverage.
Stops if work/flow-map/p0 or work/flow-map/trace already exists, so a half-finished run is not mixed with a new one.
Prints each step, flushed. A failed step stops the script with that step's exit code.
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
WORK = ROOT / "work/flow-map"
STEPS = [
    [PY, str(ROOT / "tools/flow_map_lines.py"), "--coverage"],
    [PY, "-m", "pipeline", "records", "--urls", str(WORK / "coverage-urls.txt"), "--dry", "--keep",
     "--work", str(WORK), "--parts", "8", "--trace", str(WORK / "trace"),
     "--calls", str(ROOT / "docs/flow-map/trace-lines.csv"),
     "--coverage", str(WORK / "coverage-lines.csv")],
    [PY, str(ROOT / "tools/ready_counts.py"), "write", str(WORK), str(WORK / "ready.csv")],
    [PY, str(ROOT / "tools/line_trace.py"), "merge", str(WORK / "trace")],
    [PY, str(ROOT / "tools/line_trace.py"), "merge-coverage", str(WORK / "trace")],
]


def main():
    if (WORK / "p0").exists() or (WORK / "trace").exists():
        sys.exit(f"stopped: {WORK} already holds a run; move or clear that folder before starting again")
    t0 = time.time()
    for i, cmd in enumerate(STEPS, 1):
        print(f"flow-map run: step {i}/{len(STEPS)} {' '.join(cmd[1:])}", flush=True)
        t = time.time()
        p = subprocess.run(cmd, cwd=ROOT)
        print(f"flow-map run: step {i}/{len(STEPS)} exit {p.returncode}, {time.time() - t:.0f}s", flush=True)
        if p.returncode:
            sys.exit(p.returncode)
    print(f"flow-map run: done, {time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
