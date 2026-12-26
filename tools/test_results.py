"""Result per test, and the compare of two test runs.

    venv/bin/python tools/test_results.py write OUT.csv RESULT.xml|CAPTURE.txt [...]
    venv/bin/python tools/test_results.py compare BEFORE.csv AFTER.csv OUT.csv
write: one row per test from pytest --junitxml files (passed, failed, error, skipped, with the reason), and one row per
capture-v3 test file from its saved output (its "fails N" line and the "exit N" line added by the shell).
compare: rows of BEFORE whose result is not the same in AFTER, or that are missing there, then the tests only in AFTER.
Exit 1 when a test of BEFORE changed or is missing, or a new test did not pass.
"""
import csv
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

HEAD = ("test", "result", "detail")


def read(path):
    path = Path(path)
    if path.suffix == ".txt":
        text = path.read_text()
        fails, code = re.findall(r"^fails (\d+)$", text, re.M), re.findall(r"^exit (\d+)$", text, re.M)
        good = fails[-1:] == ["0"] and code[-1:] == ["0"]
        name = re.sub(r"^(before|after)-", "", path.stem)
        return [(f"capture-v3/{name}.py", "passed" if good else "failed",
                 f"fails {fails[-1] if fails else 'not printed'}, {len(re.findall(r'^ok ', text, re.M))} checks ok")]
    rows = []
    for c in ET.parse(path).iter("testcase"):
        result, detail = "passed", ""
        for kind, word in (("skipped", "skipped"), ("failure", "failed"), ("error", "error")):
            e = c.find(kind)
            if e is not None:
                result, detail = word, (e.get("message") or "").split("\n")[0][:200]
        rows.append((f"{c.get('classname')}::{c.get('name')}", result, detail))
    return rows


def compare(a, b):
    """Rows (test, before, after) that differ, tests that repeat counted by their results."""
    def by(p):
        out = {}
        for r in csv.DictReader(open(p, newline="")):
            out.setdefault(r["test"], []).append(r["result"])
        return {k: " ".join(sorted(v)) for k, v in out.items()}
    x, y = by(a), by(b)
    changed = [(t, x[t], y.get(t, "missing")) for t in sorted(x) if x[t] != y.get(t)]
    new = [(t, "new", y[t]) for t in sorted(set(y) - set(x))]
    return changed, new


if __name__ == "__main__":
    if sys.argv[1:2] == ["write"] and len(sys.argv) > 3:
        rows = sorted(r for f in sys.argv[3:] for r in read(f))
        with open(sys.argv[2], "w", newline="") as fh:
            csv.writer(fh).writerows([HEAD, *rows])
        print(len(rows), "tests:", dict(Counter(r[1] for r in rows)))
    elif sys.argv[1:2] == ["compare"] and len(sys.argv) == 5:
        changed, new = compare(sys.argv[2], sys.argv[3])
        with open(sys.argv[4], "w", newline="") as fh:
            csv.writer(fh).writerows([("test", "before", "after"), *changed, *new])
        bad = [r for r in new if set(r[2].split()) != {"passed"}]
        print(f"{len(changed)} tests changed or missing; {len(new)} new tests, {len(bad)} of them not passed")
        sys.exit(bool(changed or bad))
    else:
        sys.exit(__doc__)
