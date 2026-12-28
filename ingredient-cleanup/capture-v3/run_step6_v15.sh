#!/usr/bin/env bash
# run_step6_v15.sh (14 Dec 2026, CC-CLEAN-v15-BUILD-SPEC-13DEC2026.md section 3): v15 copy of run_step6_v14c.sh; imports point at the v15 copies.
# run_step6_v14c.sh — capture v3_14c -> leftover_pass_v14c -> build_to_classify_v14c (v14c build, 13 Dec 2026;
# CC-CLEAN-v14c-BUILD-SPEC-13DEC2026.md section 3). Copy of run_step6_v14a.sh with the v14c capture, leftover and tests.
# Spec section 8 (PO 13 Dec 11:11): step 6 is build_to_classify_v14c.py (bins on the printed amount) and its test.
# Spec section 10 (PO 13 Dec 12:47 / 12:53): after leftover, write_headings_csv_v14c.py overwrites masters/not-main/HEADINGS.csv.
# run_step6_v14a.sh — capture v3_14a -> leftover_pass_v14a -> build_to_classify_v14 (v14a build, 13 Dec 2026;
# CC-CLEAN-v14a-BUILD-SPEC-13DEC2026.md section 3). Copy of run_step6_v14.sh with the v14a capture, leftover and tests;
# build_to_classify_v14 and writer v14 tests unchanged (no writer copy).
# run_step6_v14.sh — capture v3_14 -> leftover_pass_v14 -> build_to_classify_v14 (v14 build, 12 Dec 2026;
# CC-CLEAN-v14-BUILD-SPEC-v2-12DEC2026.md). Copy of run_step6_v3_12.sh: same CAPTURE_TESTS; one masters folder
# (phase5/paths_v14.py; no CAPTURE_MASTERS, PO 11 Dec); the v14 tests run before the corpus run.
# Capture and leftover each write masters-files.csv (rows + sha256 per master file) for the writer v14 check.
# Appends masters/not-main/{TIES,TO-CLASSIFY,LEFTOVERS,UNCLEAR}.csv (step 6, as v5).
# Usage: ingredient-cleanup/capture-v3/run_step6_v14c.sh OUTDIR
set -e
OUT="${1:?usage: run_step6_v15.sh OUTDIR}"
OUT="$(python3 -I -c 'import os,sys; print(os.path.abspath(sys.argv[1]))' "$OUT")"
WM="$(cd "$(dirname "$0")/../.." && pwd)/input/masters"
ls "$WM"/*.csv >/dev/null 2>&1 || { echo "no master CSV in $WM"; exit 1; }
UNCLEAR="$WM/not-main/UNCLEAR.csv"
[[ -f "$UNCLEAR" ]] || UNCLEAR=/dev/null
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$(dirname "$0")"
[[ -e "$OUT" ]] && { echo "OUTDIR exists: $OUT"; exit 1; }
for t in test_optional_align_e2e_v15.py; do
  python3 -I "$t" > /dev/null 2>&1 || { echo "$t failed; not starting corpus run"; exit 1; }
done
for t in tests/test_recipes_capture.py tests/test_recipes_leftover.py tests/test_recipes_build_to_classify.py tests/test_recipes_ingredient_json_write.py phase5/test_raw_clean_v15.py phase5/test_632_dash_amount.py; do   # last two: #632, 19 Dec
  ( cd "$ROOT" && venv/bin/python -m pytest -q "$t" > /dev/null ) || { echo "$t failed; not starting corpus run"; exit 1; }
done
# T34 (PO 9 Dec): [ ] → ( ) so EN+[Devanagari] glosses / [about N unit] drop as clauses
CAPTURE_TESTS="${CAPTURE_TESTS:-T3 T10 T11 T12 T13 T14 T14b T15 T16 T17 T18 T19 T19b T20 T21 T22 T23 T24 T25 T26 T5 T4n T28 T34}"
B=()
# shellcheck disable=SC2086
for t in $CAPTURE_TESTS; do B+=(--test "$t"); done
mkdir -p "$OUT"
STEP3_ARGS=()
if [[ -n "${CAPTURE_STEP3:-}" ]]; then
  STEP3_ARGS=(--step3 "$CAPTURE_STEP3")
  echo "CAPTURE_STEP3=$CAPTURE_STEP3"
fi
echo "MASTERS=$WM ($(date))"
echo "capture (recipes/capture.py) -> $OUT/capture"
python3 -I "$ROOT/recipes/capture.py" "$OUT/capture" --masters "$WM/" "${B[@]}" "${STEP3_ARGS[@]}" > "$OUT/capture.log" 2>&1
echo "leftover pass (recipes/leftover.py) -> $OUT/leftover ($(date))"
python3 -I "$ROOT/recipes/leftover.py" "$OUT/capture" "$WM" "$UNCLEAR" "$OUT/leftover" > "$OUT/leftover.log" 2>&1
echo "step 6 v15 (printed-amount bins; TIES/TO-CLASSIFY/LEFTOVERS/UNCLEAR all fresh; OPTIONAL_ROLE removed) -> $WM/not-main/ ($(date))"
python3 -I "$ROOT/recipes/build_to_classify.py" "$OUT/leftover" --masters "$WM/" | tee "$OUT/step6.log"
echo "HEADINGS.csv from leftover headings (overwrites; spec 10) -> $WM/not-main/HEADINGS.csv ($(date))"
python3 -I "$ROOT/recipes/write_headings_csv.py" "$OUT/leftover" --masters "$WM/" | tee "$OUT/headings.log"
echo "DONE ($(date)); summary: $OUT/leftover/summary.csv ; edit holding files under $WM/not-main/"
grep -E 'recipes with every line approved|english recipes' "$OUT/capture/summary.csv" "$OUT/leftover/summary.csv" 2>/dev/null || true
