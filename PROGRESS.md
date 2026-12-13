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

## M2: bone lengths -- IN PROGRESS (tools built, no landmarks placed yet)
- Method change, user decision 2026-12-13: the user will not place landmarks by hand in
  3D Slicer. Builder subagents place them from CT projections (SPEC v3, sections 3b, 3c,
  6 M2, 7); the user reviews overlay images at a review stop after M2.
- Tools: src/leapsim/landmarking.py (only module that reads TIFFs, downsampled or cropped)
  and scripts/lm_tool.py (overview, rotated, crop, mark, tomm, save, overlay).
- measure.load_landmarks and measure.segment_lengths_m implemented.
- Coordinates: (x, y, z) mm = (column, row, slice index) * voxel, full-resolution indices.
- Slice filename patterns (number before .tif, counts): GMOH Fused#### 4967;
  HGG ..._upper_000##### 1997 (numbers start at 10000); LCAT ..._ZSTACK######## 2680;
  LTAR ..._full#### 1941; MMUR ..._ZSTACK######## 633.
- Smoke (MMUR_7019 at 0.15 mm target): step 4, array 159 x 445 x 390 uint16 (55 MB),
  load 1.7 s, peak memory about 0.33 GB. Bone is visible and ticks are in mm, BUT the
  stack on disk covers only 55 x 63 x 22 mm (633 slices x 0.0353 mm) and shows one
  compact bony mass about 22 x 18 mm cut off at the last slice. It is not a 100 to
  150 mm whole body. MMUR landmarking needs a user decision before it is attempted.
  Physical extents of the others from slice size and count (not loaded): GMOH
  75 x 101 x 281 mm, HGG 78 x 199 x 199 mm, LCAT 384 x 112 x 295 mm, LTAR 97 x 43 x 134 mm.

## Assumptions
- M0: each entry-point module (experiments, animate, run_all) exposes a main() function.
- M0: the package is installed into a gitignored .venv; run every command with .venv/bin/python.
- M1: age_at_death_y is not in the weight file; it is left-joined from AgeAtDeath_y in the Animal List by dlc_id, by user decision on 2026-12-12.
- M1: species_mass_kg = median over animals of each animal's adult non-pregnant median mass (animals with no qualifying adult rows are skipped).
- M4: best_angle accepts 0 < k <= 1 by searching theta in (0, asin(k)).
- M2 tools: the slice index used for z is the 0-based position in the numerically sorted file list, not the number in the filename (HGG filenames start at 10000).
- M2 tools: bone_threshold applies Otsu twice on nonzero voxels (air vs tissue, then tissue vs bone); every tool accepts a threshold override.
- M2 tools: lm_tool.py has one subcommand beyond the prompt, tomm, which converts a position read from a rotated view back to fixed mm.
- M2 tools: load_landmarks accepts a file with no coordinateUnits key as mm (older Slicer versions omit it) and rejects any other value.
- M2 tools: the overlay projects along the two shortest volume axes.
