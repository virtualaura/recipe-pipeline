#!/bin/sh
# All tests. The groups run side by side; exit 1 when one fails.
cd "$(dirname "$0")/.." || exit 1
T=$(mktemp -d); S="sandbox-exec -f tools/isolated.sb venv/bin/python"
$S -m pytest -q tests > "$T/shared" 2>&1 || echo x > "$T/bad1" &
venv/bin/python -m pytest -q pipeline > "$T/pipeline" 2>&1 || echo x > "$T/bad2" &   # uses ps, which the sandbox refuses
$S -m pytest -q phase4/cc-templates phase4/cc-headless > "$T/templates" 2>&1 || echo x > "$T/bad3" &
$S -m pytest -q --import-mode=importlib phase5 > "$T/ingredients" 2>&1 || echo x > "$T/bad4" &
for t in ingredient-cleanup/capture-v3/test_*.py; do $S -I "$t" > "$T/$(basename "$t")" 2>&1 || echo x > "$T/bad-$(basename "$t")"; done
wait
for f in "$T"/*; do case "$f" in */bad*) ;; *) echo "$(basename "$f"): $(tail -1 "$f")";; esac; done
ls "$T"/bad* >/dev/null 2>&1 && { echo "FAILED:"; ls "$T"/bad*; exit 1; }; echo "all passed"
