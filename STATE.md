# State

## Now
Milestone: M10 (attempt 1 awaiting check)
Attempt: 1
Last good commit: see git log
Passed: M0-M7 (M2 and later for 3 of 5 animals); M8 attempts 5-8 not yet passed by a checker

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
post-M7 audit a1 | wording fix (no human check), scan inventory, published bone lengths -> results/landmark_checks.md | tests 272/272 | DONE; commit 2c8eca7 pushed; LCAT L1/L2 below published range
post-M7 audit a2 | LTAR integrated (ok, no retry), overlay modes, 3-species rebuild, reports rewritten | tests 288/288, 0 skipped | DONE, uncommitted; awaiting independent check
Audit 2026-12-13: wording corrected (no human check), scan inventory, hind-limb check, LTAR measured via slice rendering, results rebuilt for 3 species; 288+/288+; two independent checks
final polish a1 | legend below ground line, README wording, Part A line | tests 288/288, 0 skipped | DONE
post-M7 publish a1 | commit landmarks, Dryad CSVs (CC0), overlays, data/README; scans and manifests left out (MorphoSource agreement clause d) | tests 288/288 here, 283 + 5 skipped on a fresh clone | PARTIAL: manifest tests skip without the scan download
post-M7 guide a1 | EXTRA_ADDITIONS.md: run-everything guide, commands verified by running (fresh clone for A, here for C-E) | tests 288/288 here, 283 + 5 skipped on a fresh clone | DONE
M8 a1 | Python core: kinematics (IK leap frames), reference (force-limited LCAT, k parsed from published_leaps.csv), analyze (+CLI), simvideo GIF in run_all, SPEC M8 section; web app not built yet | tests 516/516 here, 0 skipped; 511 + 5 skipped on a fresh-clone copy | DONE for items 1-5, uncommitted
M8 a2 | stdlib http.server app on 127.0.0.1 + web/ page (canvas draws Python frames), package data, README Simulator + guide section H, results/leap_simulator_table.csv in run_all | tests 578/578 here, 0 skipped; 573 + 5 skipped on a fresh-clone copy | DONE, uncommitted
M8 a3 | fixes for the check findings: below-ground legs not drawable, shifted-column/UTF-16/decimal-comma/number parsing, 400 instead of 500, JSON server errors, request queue + close-up lane on the page, "not a maximum force" and "stick diagram" notes in every output | tests 641/641 here, 0 skipped | DONE, committed locally (not pushed)
M8 a4 | second-check fixes: "upper-bound" wording scoped to the lab jumps only (code, GIF caption, README) + regression test; stick diagram, mp4/xlsx and source-sentence check left open for the user | tests 642/642 here, 0 skipped | DONE, committed locally (not pushed)
M8 a5 | filled lemur from one Python shape list (lemur.py: hip is the model point, phi > theta crouch, 3 tiers, settle), simvideo repaint + slow-motion timeline, real H.264 mp4 via optional extra imageio-ffmpeg, SPEC M8 amended | tests 680/680 here, 0 skipped | DONE for P1, P2, P3a, uncommitted; page still draws the old stick figure (next builder)
M8 a6 | page paints the Python shape list (pack + linear blend), player/views/keys/themes, Record video + /api/video, optional extra excel + real .xlsx test, headless Chrome screenshots and scripted run | tests 696/696, 0 skipped | DONE for P1 (browser), P3b, P4, P5, uncommitted; P6 (source sentence) still open
M8 a7 | fixes for the first check of attempts 5-6: anatomical tier requires the knee in front of the hip (else labelled adapted), foot-flip pop and settle jump removed, adaptive key poses with a tested blend bound + compact wire form, versus in two lanes, per-view timelines (flight x2 in close-up), "hip travelled" mark, streaming .xlsx with caps, Origin check + 429 + GIF cache, ffmpeg only from the extra, P6 sentence re-read on the source page (by programs), docs and counts corrected | tests 711/711 here, 0 skipped; 699 + 12 skipped on a fresh copy without scans or extras | DONE, one local commit, not pushed; awaiting check
M8 a8 | second-check fixes: tags joined by "=" only for identical leaps (Python field same_leap), tags clear of bodies (page and GIF), hip-behind-toe made first preference, plain crouch sentence for adapted legs, CSS columns, fitting lane titles, skip reasons | tests 718/718 here, 0 skipped | DONE, one local commit, not pushed; SPEC /api/video line and a stray Downloads file left for the user
M8 a9 | "Bones and inputs" tab: bones.py + /api/inputs + whitelisted /api/bones/<animal>/<kind>, accessible tabs, picture dialog, to-scale leg, model chain; video tag head room; SPEC M8 item 7 (user-ordered) | tests 792/792 here, 0 skipped | DONE, uncommitted (told not to commit); awaiting check
M8 a10 | ship the "Bones and inputs" tab as left by a9: full pytest, one headless Chrome screenshot of ?tab=bones (light, pictures load, no overlap), commit and push | tests 792/792 here, 0 skipped | DONE, pushed
M9 a1 | Model C energy budget from results/published_muscle.csv (maxleap.py), bushbaby validation, page headline + range + flags, README rewritten | tests 818/818 here, 0 skipped | DONE, committed locally (not pushed); lemur 1.47 m (0.86-3.32), bushbaby check 36 % too low vs 2.25 m
M9 a2 | check fixes: uncited bushbaby fraction 0.40 demoted to a labelled sensitivity row, checks and flag on the high end, visible lab-jump line, Limits (denominators, excluded values), README claim removed | tests 821/821 here, 0 skipped | DONE, one local commit, not pushed; lemur unchanged 1.47 m (0.86-3.32); bushbaby check now FAILS: both published jumps outside 1.06-1.70 m
M9 a3 | final gate and publish: clean tree, all check findings re-run and resolved, push 7089c4a..e45f952, fresh clone (run_all, pytest, app GET / and POST template carries max_estimate) | tests 821/821 here, 0 skipped; 809 + 12 skipped on the fresh clone (5 scan manifests, 2 mp4, 5 xlsx) | DONE, pushed
M10 a1 | bonecompare.py: one shared published muscle, energy/power/force limits, leap = smallest; files, API, page section, SPEC M10 | tests 837/837, 0 skipped | DONE, committed locally (not pushed); power limit binds for all three legs (0.44 / 0.68 / 0.45 m)
M10 a2 | check fixes, words only: loris "never seen to leap" caveat (from published_leaps.csv), headline-vs-power-limit sentence, secondary-source and w/f denominator notes, unused 3-body-weight force sensitivity line; no number of the comparison changed | tests 838/838 here, 0 skipped | DONE, pushed

## Lessons
(max 8, carried into every builder prompt)
- Edit SPEC.md only when the prompt carries a user-ordered amendment; record assumptions in PROGRESS.md.
- When a required input does not exist as specified, stop and report options; never guess.
- Use .venv/bin/python for every command; report the skipped count (a fresh clone skips the 5 manifest voxel tests, plus 2 mp4 and 5 xlsx tests without the optional extras).
- Only leapsim/landmarking.py reads TIFFs, always downsampled or cropped.
- Never invent a coordinate; an unclear joint means BLOCKED for that animal.
- Never invent a measurement, citation or licence statement: blocked animals get empty rows; a number or licence needs a page or file you opened.
- Counts and captions come from the data table, never hard-coded.
- A statement in the write-up must trace to a file in results/; never move a landmark to improve agreement.

## Blocked
HGG_1353, MMUR_7019: published media are partial scans; need different scans.
