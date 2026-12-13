# Progress

## M0: project skeleton and data check -- PASSED
- Tests: 7/7 passing (checker verdict: PASS).
- check_data: 24 present, 10 missing.
  - Missing: the ten data/landmarks/*.mrk.json files (user-created; needed for M2).
  - TIFF counts: GMOH_3185 4967, HGG_1353 1997, LCAT_6848 2680, MMUR_7019 633, LTAR_1902 1941.

## M1: data loader -- PASSED (attempt 2)
- Weight file: 82,609 rows, 2,270 ids, 27 taxa.
- Adult masses (kg): 3185 0.170, 1353 0.970, 6848 2.760, 7019 0.065, 1902 0.172.
- Voxel sizes (mm): 0.056554, 0.099822, 0.110196, 0.035296, 0.069092 (same specimen order).
- age_at_death_y is joined from the Animal List by user decision 2026-12-12, so
  load_weights(path, animal_list_path=None) has one optional argument beyond SPEC section 4.
- One animal has a dod but null age_at_death_y (left NaN).
- dlc_id arguments are not whitespace-stripped.

## M4: flight -- PASSED (attempt 1, done out of order because it needs no data)
- R(5, pi/4, 0) = 2.54929 m.
- Best angle: 37.03, 42.57, 43.89, 44.79, 44.95 deg for k = 2, 5, 10, 50, 200.
- takeoff_speed is already implemented; the other three takeoff functions are still M3 stubs.

## Assumptions
- M0: each entry-point module (experiments, animate, run_all) exposes a main() function.
- M0: the package is installed into a gitignored .venv; run every command with .venv/bin/python.
- M1: age_at_death_y is not in the weight file; it is left-joined from AgeAtDeath_y in the Animal List by dlc_id, by user decision on 2026-12-12.
- M1: species_mass_kg = median over animals of each animal's adult non-pregnant median mass (animals with no qualifying adult rows are skipped).
- M4: best_angle accepts 0 < k <= 1 by searching theta in (0, asin(k)).
