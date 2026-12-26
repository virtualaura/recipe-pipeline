"""Start state of a build phase, as git, ls and wc show it (read-only on git).

    venv/bin/python tools/start_state.py OUT.csv
One row per fact: commit, branch, last commits, uncommitted files, tracked Python files, address files, interpreters, free
disk, and whether each old commit named in a pipeline test exists in this repository. The last column is the command or read.
"""
import csv
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()


def run(*cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return p.returncode, (p.stdout or p.stderr).rstrip("\n")


def pinned(root):
    """{commit: [test files that name it, "used by git diff" or "named only"]} from the `_BASE` constants and git diff calls."""
    out = {}
    for f in sorted((root / "pipeline/tests").glob("test_*.py")):
        text = f.read_text()
        for name, sha in re.findall(r'^(\w+_BASE) = "([0-9a-f]{7,40})"', text, re.M):
            used = re.search(r'"git", "diff"[^\]]*\b' + name + r"\b", text)
            out.setdefault(sha, []).append((f.name, "used by git diff" if used else "named only"))
        for sha in re.findall(r'"git", "diff"[^\]]*?"([0-9a-f]{7,40})"', text):
            out.setdefault(sha, []).append((f.name, "used by git diff"))
    return out


def main(out):
    rows = [("commit", "HEAD", run("git", "rev-parse", "HEAD")[1], "git rev-parse HEAD")]
    status = run("git", "status", "-sb")[1].splitlines()
    rows.append(("branch", "state", status[0], "git status -sb"))
    rows += [("last commits", str(i), l, "git log --oneline -5") for i, l in enumerate(run("git", "log", "--oneline", "-5")[1].splitlines(), 1)]
    rows += [("uncommitted file", l[:2].strip(), l[3:], "git status -sb") for l in status[1:]]
    rows.append(("tracked Python files", "count", len(run("git", "ls-files", "*.py")[1].splitlines()), "git ls-files '*.py'"))
    for f in ("sample-29225-addresses.txt", "template-sample-3000-addresses.txt", "gate-sample-3000-pages.txt"):
        rows.append(("address file", f, sum(bool(l.strip()) for l in open(ROOT / "docs/results" / f)), "non-empty lines"))
    for py in ("venv/bin/python", "/usr/bin/python3"):
        rows.append(("interpreter", py, run(py, "--version")[1], f"{py} --version"))
    rows.append(("free disk", "GB", shutil.disk_usage(ROOT).free // 10**9, "shutil.disk_usage"))
    for sha, uses in sorted(pinned(ROOT).items()):
        there = "present" if run("git", "cat-file", "-e", sha + "^{commit}")[0] == 0 else "missing"
        use = "used by git diff" if any(u == "used by git diff" for _, u in uses) else "named only"
        rows.append((f"old commit, {use}", sha, there, "git cat-file -e; in " + " ".join(sorted({f for f, _ in uses}))))
    with open(out, "w", newline="") as fh:
        csv.writer(fh).writerows([("what", "name", "value", "check"), *rows])
    return rows


if __name__ == "__main__":
    for r in main(sys.argv[1]):
        print(*r[:3], sep=" | ")
