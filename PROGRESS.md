# Progress

## M0: project skeleton and data check -- PASSED
- Tests: 7/7 passing (checker verdict: PASS).
- check_data: 24 present, 10 missing.
  - Missing: the ten data/landmarks/*.mrk.json files (user-created; needed for M2).
  - TIFF counts: GMOH_3185 4967, HGG_1353 1997, LCAT_6848 2680, MMUR_7019 633, LTAR_1902 1941.

## Assumptions
- M0: each entry-point module (experiments, animate, run_all) exposes a main() function.
- M0: the package is installed into a gitignored .venv; run every command with .venv/bin/python.
