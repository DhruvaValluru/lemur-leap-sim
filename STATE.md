# State

## Now
Milestone: done
Attempt: -
Last good commit: 3e617e2
Passed: M0-M7 (M2 and later for 2 of 5 animals)

## Attempts
(one line per builder run)
M0 a1: src-layout package in .venv, stubs + import tests, check_data.py; 7/7; checker PASS
M1 a1: BLOCKED at header check; age_at_death_y absent from weight file (only in Animal List); 0 new tests; awaiting user decision
M1 a2: join AgeAtDeath_y from Animal List (user decision), voxel from manifest CSV; 82/82; checker PASS
M4 a1: closed-form range + bounded minimize_scalar best_angle, takeoff_speed; 56/56 at the time; checker PASS
M2 a1-a2: BLOCKED (no landmark files), then SPEC v3 amendment + landmarking tools; 100/100; MMUR_7019 stack found to be a 22 mm slab
M2 a3: two independent rounds (axis-aligned vs 30-deg rotated) + compare_rounds table; 107/107; LCAT_6848 ok (4.25%), GMOH_3185 fail (L3 8.68%), HGG/MMUR/LTAR blocked
M2 a4-a5: GMOH blind retries (r1 ankle via thin slabs, then r2 mt4 via cross-section slabs); L3 diff 7.39% then 3.62%; 107/107; checker PASS as amended (2 of 5 animals)
M3 a1: closed-form pushoff/calibrate/scale from committed CSV; 245/245; checker PASS
M5 a1: comparison from committed CSV, 5 published entries web-verified; 254/254; checker PASS
M6 a1: swap (mass-only hypothetical), re-calibrated c sweep, n=2 scatter; 263/263; checker PASS
M7 a1: FuncAnimation GIF, README, run_all with fresh-clone test; 272/272; checker PASS

## Lessons
(max 8, carried into every builder prompt)
- Edit SPEC.md only when the prompt carries a user-ordered amendment; record assumptions in PROGRESS.md.
- Use .venv/bin/python for every command.
- When a required input does not exist as specified, stop and report options; never guess.
- Data-dependent tests skip on a fresh clone but must run here; report the skipped count.
- Only leapsim/landmarking.py reads TIFFs, always downsampled or cropped.
- Never invent a coordinate; an unclear joint means BLOCKED for that animal.
- A failed point is redone by a fresh builder blind to old coordinates; resolve overlapping bones with thin slabs.
- Never invent a measurement or citation: blocked animals get empty rows; a number needs a page you opened.

## Blocked
HGG_1353, MMUR_7019, LTAR_1902: no usable hind leg in the scans on disk; need other scans from the user. M3-M7 proceed with GMOH and LCAT only unless the user says otherwise.
