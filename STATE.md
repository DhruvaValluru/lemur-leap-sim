# State

## Now
Milestone: 2
Attempt: 2
Last good commit: ecb28a5
Passed: M0, M1, M4

## Attempts
(one line per builder run)
M0 a1: src-layout package in .venv, stubs + import tests, check_data.py; 7/7; checker PASS
M1 a1: BLOCKED at header check; age_at_death_y absent from weight file (only in Animal List); 0 new tests; awaiting user decision
M1 a2: join AgeAtDeath_y from Animal List (user decision), voxel from manifest CSV; 82/82; checker PASS
M4 a1: closed-form range + bounded minimize_scalar best_angle, takeoff_speed; 56/56 at the time; checker PASS
M2 a1: BLOCKED, landmark files absent
M2 a2 (tools): SPEC v3 amendment + landmarking tools; 100/100; smoke found MMUR_7019 stack is only 633 slices = 22 mm deep (55 x 63 x 22 mm), not a whole body

## Lessons
(max 8, carried into every builder prompt)
- Edit SPEC.md only when the prompt carries a user-ordered amendment; record assumptions in PROGRESS.md.
- Use .venv/bin/python for every command.
- When a required input does not exist as specified, stop and report options; never guess.
- Data-dependent tests skip on a fresh clone but must run here; report the skipped count.
- Only leapsim/landmarking.py reads TIFFs, always downsampled or cropped.
- Never invent a coordinate; an unclear joint means BLOCKED for that animal.

## Blocked
(none)
