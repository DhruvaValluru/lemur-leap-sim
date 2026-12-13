# State

## Now
Milestone: 2
Attempt: 0
Last good commit: PENDING
Passed: M0, M1, M4

## Attempts
(one line per builder run)
M0 a1: src-layout package in .venv, stubs + import tests, check_data.py; 7/7; checker PASS
M1 a1: BLOCKED at header check; age_at_death_y absent from weight file (only in Animal List); 0 new tests; awaiting user decision
M1 a2: join AgeAtDeath_y from Animal List (user decision), voxel from manifest CSV; 82/82; checker PASS
M4 a1: closed-form range + bounded minimize_scalar best_angle, takeoff_speed; 56/56 at the time; checker PASS

## Lessons
(max 8, carried into every builder prompt)
- Never edit SPEC.md; record assumptions in PROGRESS.md.
- Use .venv/bin/python for every command.
- When a required input does not exist as specified, stop and report options; never guess.
- Data-dependent tests skip on a fresh clone but must run here; report the skipped count.

## Blocked
M2: needs ten files in data/landmarks/ (<TAXON>_<DLCID>_r1.mrk.json and _r2.mrk.json for GMOH_3185, HGG_1353, LCAT_6848, MMUR_7019, LTAR_1902), created by the user in 3D Slicer. M3 calibration, M5, M6, M7 results depend on M2.
