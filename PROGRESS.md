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

## M2: bone lengths -- PASSED for 2 of 5 animals (SPEC v3, checker PASS as amended); 3 BLOCKED (superseded: LTAR measured later, see audit entry)
- Tests: 107/107 passing. Landmarks are AI-placed from CT projections in two independent
  rounds (round 1 axis-aligned views, round 2 views rotated 30 deg); values are round means.
- GMOH_3185: L1 58.09 mm, L2 54.65 mm, L3 31.28 mm, L 0.14402 m, relative leg length
  0.2600 m/kg^(1/3), worst round difference 3.62%, after 2 retries. Retry 1 replaced the
  r1 ankle; retry 2 replaced the r2 mt4. After retry 1 ankle and mt4 were tied at
  1.28 / 1.27 mm between rounds and the Director chose mt4 as the lower-confidence point;
  the checker called this consistent in spirit but not the literal most-moved point.
- LCAT_6848: L1 124.86 mm, L2 125.54 mm, L3 46.57 mm, L 0.29696 m, relative leg length
  0.2117 m/kg^(1/3), worst round difference 4.25%, no retries.
- Table: results/segment_lengths.csv (lengths in m). Overlays: results/landmark_review/.
- Checker notes for the write-up:
  - LCAT femur and tibia look 10-15% short for a 2.76 kg adult. The checker saw no open
    growth plates; the round 1 builder thought the animal was juvenile. Unresolved.
  - The two rounds define the LCAT ankle and mt4 slightly differently (talar body vs joint
    surface; metatarsal head centre vs distal surface).
  - The .mrk.json files declare LPS but hold scan-index mm (column, row, slice times
    voxel). This is fine for lengths, not for anatomical orientation.
- BLOCKED (see results/landmark_review/blocked.md): HGG_1353 (only the "upper" stack is on
  disk, tibiae cut at the last slice), MMUR_7019 (22 mm partial slab, no limb), LTAR_1902
  (contrast-stained, bone not separable). Other scans are needed from the user. (superseded: LTAR measured later, see audit entry)
- Review stop: the user reviews the overlay images before M3 starts.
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

## M3: takeoff -- PASSED (attempt 1)
- Tests: 245/245 passing, 0 skipped (logs/m3-closeout.txt). Checker PASS.
- GMOH_3185: d 0.086413 m (c = 0.40 ASSUMPTION), k_anchor 27.038 body weights.
- LCAT_6848: d 0.178174 m, Model B k 10.678 body weights (12 or less: yes, untuned).
- Finding: k_anchor of 27 body weights is a mean pushoff force and is far above the
  published peak takeoff forces of 6-12 body weights.
- Finding: Model A gives LCAT an impossible 4.64 m vertical rise.
- Finding: the k <= 12 result is fragile. Model B k for LCAT is 12.73 at c = 0.50 and
  9.21 at c = 0.30, and 12.14 if the record animal's 0.250 kg were the reference mass.
- Finding: the 2.25 m calibration is an identity by construction, so it is a
  consistency check, not a prediction.
- HGG_1353, MMUR_7019, LTAR_1902 are blocked (no lengths) and are not modelled. (superseded: LTAR measured later, see audit entry)

## M5: species comparison -- PASSED (attempt 1)
- Tests: 254/254 passing, 0 skipped. Checker PASS.
- Model rows (c = 0.40 ASSUMPTION; d m, k body weights, max range m, max vertical rise m):
  - GMOH A: d 0.0864, k 27.04, range 4.55, rise 2.25 (calibration target).
  - GMOH B: same as A by construction.
  - LCAT A: d 0.1782, k 27.04, range 9.38, rise 4.64.
  - LCAT B: d 0.1782, k 10.68, range 3.56, rise 1.72.
- Model B matches the published order in the single pairwise comparison (GMOH at or
  above LCAT); Model A reverses it. One comparison is weak evidence. (superseded: LTAR measured later, see audit entry)
- No species-specific maximum leap was found for any scanned species (published values
  are genus-level, pooled, a task range, or a lab value; see results/published_leaps.csv).
- The Loris talking point is NOT demonstrated: LTAR is blocked and has no model result. (superseded: LTAR measured later, see audit entry)
- Files: results/species_comparison.csv, results/species_comparison.md, results/published_leaps.csv.

## M6: experiments -- PASSED (attempt 1)
- Tests: 263/263 passing, 0 skipped (logs/m6-closeout.txt). Checker PASS.
- Swap (mass-only hypothetical: LTAR mass, GMOH proportions): L 0.14458 m, range 4.569 m
  (Model A) / 4.551 m (Model B). Nearly identical to GMOH because the masses differ by 1.2%.
- Sensitivity: the c sweep (0.30 to 0.50) never changes the ranking. Ranges move about 1%
  because k is re-calibrated at each c.
- Model B LCAT k across the sweep: 9.21, 9.89, 10.68, 11.61, 12.73 body weights. Above 12 at
  c = 0.50.
- Scatter: n = 2 measured species; no trend can be shown. (superseded: LTAR measured later, see audit entry)
- Files: results/exp1_swap, exp2_sensitivity, exp3_scatter (.csv and .png), results/experiments.md.

## M7: animation, README, run_all -- PASSED (attempt 1)
- src/leapsim/animate.py: results/leaps.gif (Model B, one leap per measured species, GMOH and
  LCAT; HGG, MMUR, LTAR named in the caption as not measured) and results/leaps.png (both
  models, Model A dashed, Model B solid). (superseded: LTAR measured later, see audit entry)
- src/leapsim/run_all.py: `python -m leapsim.run_all` rebuilds every CSV and figure from the
  committed results/segment_lengths.csv; rebuilds that file only when data/dlc and
  data/landmarks are present, else prints a SKIPPED line. Summary block says what needs local data.
- README.md: question, data, method, results, limits, credits, how to run.
- Fresh-clone test in .freshclone/ (gitignored): see logs/m7_freshclone.log.
- M7 PASSED (attempt 1): fresh clone verified twice (builder and checker): install and
  run_all exit 0, 10 result files regenerated byte-identical, 255 passed / 17 skipped without
  data; 272/272 with data.
- Close-out: README.md (Limits) and results/species_comparison.md now state what happened at
  the review stop: the user was given the overlay image paths and the segment table and
  replied to continue; no corrections to the landmarks were made.

## Post-M7 audit (2026-12-13) -- two independent checks done; committed locally, not pushed
- Wording correction: no human has checked the landmarks (commit 2c8eca7).
- Scan inventory (results/landmark_checks.md, Part B): all five downloads are complete, one
  series per animal. HGG_1353 and MMUR_7019 are complete downloads of PARTIAL scans (HGG: every
  slice named "upper", tibiae cut off; MMUR: 633 slices = 22 mm). LTAR_1902 is a complete,
  iodine-stained scan. LCAT's "upper" file name was a flag; an image check found the whole animal.
- Hind-limb check (separate AI check, relayed by the Director): GMOH and LCAT landmarks are on
  hind limbs (pelvis with obturator foramina, patella, fibula, calcaneus).
- Published bone lengths (Part C): GMOH L1, L2 = 0.925, 0.950 of published femur, tibia means;
  LCAT 0.863, 0.914, below the published minimum (unresolved: joint-centre definition plus a
  smaller animal or a slightly low voxel scale); LTAR 1.005, 1.026 of one 1867 specimen.
- LTAR measured: two independent rounds on slices and thin slabs of the stained scan.
  L1 65.12 / 65.04 mm (0.11%), L2 64.72 / 64.55 mm (0.27%), L3 18.90 / 18.05 mm (4.65%); ok with
  no retry. L = 0.1482 m, L / m^(1/3) = 0.2665. mt4 and ankle are the least certain points.
- Results rebuilt with three measured species (logs/final_run_all.log). LTAR predicted max range
  4.68 m (A) / 4.66 m (B), rise 2.32 / 2.31 m, against the published "never seen to leap": the
  loris talking point is now demonstrated. Rank order A: LCAT > LTAR > GMOH; B: LTAR > GMOH >
  LCAT; unchanged for c = 0.30 to 0.50. Each model matches 1 of 3 published pairs.
- Code: render_overlay and the overlay subcommand take --mode, --window, --invert, --joint-box;
  experiments and animate count measured species from the table; run_swap adds the real LTAR rows
  beside the hypothetical. Tests 288/288, 0 skipped (logs/final_pytest.log).
- Hand-written reports rewritten: README.md, results/species_comparison.md, results/experiments.md.
- Independent AI check of LTAR_1902 (relayed by the Director; results/landmark_checks.md, Part E):
  PASS WITH CAVEATS, LTAR counts as measured. Hind limb confirmed by tracing the chain from the
  femoral head to five rays with a divergent hallux. Round-to-round distances: hip 0.15, knee
  0.44, ankle 0.55, mt4 0.88 mm. mt4 is on the fourth ray in both rounds; the 0.9 mm offset
  along the ray is the whole L3 difference. Caveats: thin L3 margin (4.65% against 5%); no
  patella or fibular head positively identified; "reverse chirality" in the manifest; L1 and
  L2 imply whole bones 3 to 5% longer than the one 1867 specimen (unexplained).
- The checker's optional suggestion to re-place round 2's mt4 was NOT taken: moving a point to
  improve agreement after seeing both rounds would be tuning.
- Mass of DLC 1902: the 0.172 kg used is the median of its 20 adult non-pregnant weights (SPEC
  rule). The mean of all 60 of its recorded weights is about 185 g (184.7 g). Both numbers were
  recomputed with leapsim.data before being written here.
- Final fixes after the whole-repo audit: leaps.gif name tags are coloured, tied to their own
  dot by a leader and staggered; the height axis starts at the ground; landing labels are
  coloured with a leader; the exp3_scatter.png caption is wrapped; results/landmark_review/*.png
  is gitignored; results/experiments.md carries the provenance sentence. No number in any
  results CSV changed.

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
- M2 GMOH_3185 retry 1: ankle re-placed blind from thin slabs at (35.8, 31.9, 207.9) mm; it was 1.80 mm from old r1 and 1.28 mm from old r2, so the r1 ankle was replaced (r2 untouched). L3 difference fell from 8.68% to 7.39%, still above 5%; original r1 file is kept in logs/m2_gmoh_retry1.log.
- M2 GMOH_3185 retry 2 (last allowed): after retry 1 ankle and mt4 were tied at 1.28 / 1.27 mm between rounds, so the lower-confidence point (mt4) was redone. mt4 re-placed blind from cross-section slabs (all five metatarsals counted; hallux, then rays 2-5) at (47.6, 42.6, 234.2) mm; it was 0.10 mm from old r1 and 1.23 mm from old r2, so the r2 mt4 was replaced (r1 untouched). L3 difference fell from 7.39% to 3.62%; GMOH_3185 now ok. Original r2 file is kept in logs/m2_gmoh_retry2.log.
- M3: c = 0.40 is an ASSUMPTION (crouched hip-to-toe distance as a fraction of leg length; takeoff.C_CROUCH), swept 0.30-0.50 in M6.
- M3: Model B uses m_GMOH = 0.170 kg (the scanned animal) as the reference mass per SPEC section 5, while the anchor record animal weighed 0.250 kg (takeoff.M_ANCHOR_RECORD_KG, informational only).
- M3: measure.load_segment_table(path=None) defaults to results/segment_lengths.csv under the repo root, resolved from the module file location (src layout, editable install), not the current working directory; measure.ok_segment_rows(table) keeps status == "ok". Both are beyond SPEC section 4.
- M3: takeoff.vertical_rise_m(v) = v^2 / (2 g) is one function beyond SPEC section 4 (needed for the calibration check and M5).
- M5: experiments has species_inputs, run_species_comparison, published_table and write_species_comparison(out_dir) beyond SPEC section 4; angles in the CSV are in degrees (column best_angle_deg), everything else SI.
- M5: takeoff_speed_ms is at the best angle for a level landing (dy = 0); max_vertical_rise_m is for theta = 90 degrees.
- M5: mass in the comparison is the scanned individual's mass from results/segment_lengths.csv.
- M5: Loris tardigradus has a published statement but no distance; it is entered as value "no published value found (qualitative: Lorisinae never seen to leap)", kind qualitative, with its URL and quote kept.
- M5: where a paper's own page could not be read (403 or JavaScript challenge), its abstract was read on Europe PMC and that URL is recorded.
- M5: one published row per species; when the only readable number was genus-level (Galago) or pooled two species (Lemur catta with Eulemur fulvus), it is entered and flagged in refers_to.
- M6: k_anchor is re-calibrated at each c in the sensitivity sweep (k_anchor = 1 + 2.25 / d_GMOH(c)), so GMOH's vertical rise stays 2.25 m at every c.
- M6: the swap uses LTAR's mass only (0.172 kg) with GMOH's L / m^(1/3); no leg length is used for the real LTAR and no row is written for it. (superseded: LTAR measured later, see audit entry)
- M6: run_swap, run_sensitivity and run_scatter take optional table and out_dir arguments (out_dir=None returns the DataFrame without writing files); the hypothetical animal's taxon label is "LTAR mass + GMOH proportions (hypothetical)".
- M6: the species order in the sweep is compared with the order at c = 0.40; d is computed as L * (1 - c).
- M7: animate.main() and run_all.main() keep no parameters (M0 signature tests); the work is in animate.make_animation(out_path=None, model="B", c=C_CROUCH, table=None), animate.make_static(out_path=None, c, table=None) and run_all.run(out_dir=None, data_dir=None). out_path=None means results/leaps.gif or results/leaps.png under the repo root, not the current directory.
- M7: the GIF has 48 flight frames plus a 12-frame hold at 40 ms per frame; Pillow stores the identical hold frames as one long frame, so the file reports 48 frames. Playback is about half real speed (stated on the figure).
- M7: both animals take off from the same point at t = 0 and land level (dy = 0), at the best angle from the M5 table.
- M7: run_all treats local data as present when data/landmarks has at least one .mrk.json and both DLC CSVs exist (only the weight file is read). results/species_comparison.md, results/experiments.md and README.md are hand-written and are not regenerated.
- M7: README licences: no licence was verified for the Dryad weight data beyond "see the Dryad record", and the repo has no licence file; both are stated as such.
- 2026-12-13 correction (user-ordered SPEC amendment, wording only): the earlier statement that the user had checked the landmarks on overlay images was false. The user was given the overlay paths at a review stop but did not review them. The sentence was replaced in SPEC.md, README.md and results/species_comparison.md. No landmark, number or code changed.

- Audit: experiments.not_measured_note(table) replaces the fixed NOT_MEASURED_NOTE; captions count status == ok in the segment table.
- Audit: run_swap writes the real LTAR rows (taxon "LTAR") only when LTAR's status is ok; rel_leg_length in exp1_swap.csv is each row's own L / m^(1/3).
- Audit: render_overlay(joint_box_mm=...) adds one row per landmark of single slices through the midpoint of the two rounds' points; LTAR overlays used mean projections (whole scan at 0.3 mm; leg box at 0.15 mm with 16 mm joint cubes at 0.069 mm, window 15 to 115).
- Audit: published loris bone lengths are one specimen (RCS No. 4633, "Loris gracilis") from the Paleobiology Database's public data service, citing Mivart 1867; the second specimen filed under the species was left out because its label is "Nycticebus tardigradus".
- Audit: the LCAT whole-bone estimate (about 133 and 131 mm) and the hind-limb identity check were relayed in the Director's prompt from a separate check; they are recorded in results/landmark_checks.md Part D as relayed, not re-run by the builder.

## Open items for the user
- (a) HGG_1353 and MMUR_7019: the published media are partial scans. They need different scans before they can be measured.
- (b) The six overlay PNGs in results/landmark_review/ are now committed with a citation README (publish entry below). The MorphoSource agreement, clause (f), asks that derivatives used publicly be archived on MorphoSource within one year; not done, needs the user's account.
- (c) LCAT L1 and L2 are below the published minimum bone lengths. About 8 mm of the 20 mm femur gap is the joint-centre definition; the rest (smaller animal or low voxel scale) is unresolved.
- (d) No human has checked any landmark. A human review of the overlays is still outstanding, most of all for LTAR's ankle and mt4 (L3 rounds differ by 4.65%).
- (e) LTAR's separate AI image check is done (pass with caveats; landmark_checks.md Part E). Its L3 margin is thin (4.65% against 5%) and round 2's mt4 was deliberately not re-placed.
- (f) The loris bone-length comparison rests on one 1867 specimen read from a database; the original paper was not opened.
- (g) The repo has no licence file. The Dryad data licence is now verified as CC0 1.0 (Dryad API record).
- (h) The audit changes are committed locally and not pushed; a last check comes first.
- (i) The media-manifest CSVs are not committed, so the 5 voxel-size tests skip on a fresh clone. Options: get written permission from the Duke Lemur Center; or decide the manifests are public metadata and commit them; or add a hand-written table of the public facts (media ID, DOI, voxel size) and test against that.
- (j) SPEC, README and run_all used to call the scans "CC BY-NC". No downloaded file says that; the wording now quotes the manifests and the usage agreement.

## Publish for fresh-clone runs (post-M7, 2026-12-13, user-ordered SPEC 3b amendment)
- Measured: data/ 20 GB; TIFFs 12,218 files, 20.9 GB (GMOH 4967 / 11.68 GB, HGG 1997 / 3.89, LCAT 2680 / 3.73, LTAR 1941 / 0.93, MMUR 633 / 0.70); largest TIFF 2.5 MB; largest other file the weight CSV, 12.1 MB. GitHub repo is PUBLIC.
- Committed: data/landmarks/*.mrk.json (6), the two DLC CSVs (Dryad, CC0 1.0), data/README.md, the six overlay PNGs and results/landmark_review/README.md.
- Not committed: everything under data/scans/ (TIFFs, manifest CSV and XLSX, agreement PDF) and the two Dryad README .docx files (not on the list to commit).
- Assumption: the manifest CSVs count as "Content downloaded from MorphoSource" under clause (d) of the usage agreement, so they were left out. This is the cautious reading; the user can overrule it.
- Assumption: the overlay PNGs are 2D figures derived from the scans, which the agreement allows in public with acknowledgement and citation; these are given in results/landmark_review/README.md, not drawn on the images.
- Assumption: the CC0 statement was taken from Dryad's API record for the dataset; the HTML page as fetched showed no licence name in its text.
- Privacy check: no user name, email, home path or token in any committed data file; the manifests (not committed) carry no downloader identity either.
- run_all wording: "Rebuilt from the committed data/landmarks/ and data/dlc/ files" and "Needs the CT scans"; two test assertions follow the new wording (same strength, one assertion added).

## Newcomer guide (post-M7, 2026-12-14)
- EXTRA_ADDITIONS.md added at the repo root: install and run with no downloads, getting the scans, check_data, the lm_tool.py landmark workflow, rebuilding, known limits, troubleshooting. README "How to run" points to it.
- Verified by running: section A in a fresh clone (283 passed, 5 skipped; git status clean after run_all); every section C to E command here with the scans (288 passed). Example pictures went to results/landmark_review/work/guide/ (ignored).
- Not run: MorphoSource sign-up and download, the Windows activation line, 3D Slicer, and save into data/landmarks/ (with or without --overwrite). Each is marked as such in the guide.
- Assumption: the 3D Slicer section states only what the files contain (LPS declared, scan-index mm held) and says the alignment in Slicer is untested.
- No result number, landmark, test or code changed.

## M8: simulator, Python core (attempt 1, 2026-12-14; web app and README/guide sections still to come)
- New modules: kinematics (articulated leap frames), reference (the reference lemur and the
  force-limited case), analyze (user tables, validation, CLI), simvideo (comparison GIF).
  run_all now also writes results/leap_simulator.gif. SPEC.md has the user-ordered M8 section.
- Tests: 516 passed, 0 skipped here; 511 passed + 5 skipped (scan manifests) on a copy of the
  tracked and new files without data/scans. No existing result CSV, figure or landmark changed.
- Reference lemur LCAT_6848, c = 0.40, force-limited k = 3 body weights (parsed from the notes
  column of results/published_leaps.csv): d 0.1782 m, best angle 40.40 deg, take-off 2.867 m/s,
  range 0.827 m, push-off 0.124 s, flight 0.379 s. Published lab running jumps for the same row:
  0.5-2 m. Models A and B for the same animal: 9.384 m and 3.555 m (as committed).
- No ffmpeg on this machine, so no leap_simulator.mp4; the code writes one only when an ffmpeg
  binary already exists. openpyxl is not installed, so .xlsx uploads are refused with a message.
- Assumptions (M8):
  - ASSUMPTION (reference.FORCE_ASSUMPTION): the published VERTICAL PEAK force for RUNNING jumps,
    pooled over Lemur catta and Eulemur fulvus, is used as the model's MEAN force along the
    take-off direction for a STANDING leap. Upper-bound style illustration, not a measurement.
  - The force value exists only as free text; it is read with a regular expression and the code
    raises if the sentence is missing.
  - Range in the drawing is hip at landing minus hip at take-off, at the same height; this is what
    leap_range_m(v, theta, 0) returns. The toe touches down at that instant with the leg straight,
    a mirror image of the take-off pose. Landing forces are not modelled.
  - ILLUSTRATION ONLY body constants in kinematics.py (multiples of L, not measurements):
    TRUNK_PER_L 1.0, HEAD_RADIUS_PER_L 0.17, ARM_PER_L 0.70, TAIL_PER_L 1.60, and the trunk, head,
    arm and tail angles. An arm was added beyond the prompt's trunk, head and tail.
  - ILLUSTRATION ONLY leg-fold rule: FOOT_CROUCH_RAD 160 deg, FOOT_TUCK_RAD 60 deg,
    TUCK_FRACTION 0.55, TUCK_RAMP 0.35.
  - Known limit of the drawing: with the hip on the line from the toe along the take-off
    direction, a leg folded to c*L in a flat side view can keep its knee above ground only by
    folding it up and back, behind the hip. The anatomical knee-forward fold would go through
    the ground. So the push-off leg is a diagram of the model; in flight the knee folds forward.
  - analyze: name is optional ("row N"); a row with all three segments uses them, otherwise
    leg_length_mm (15-750 mm) is split; semicolon or tab separated files are accepted; names over
    100 characters are refused; a leg that cannot fold to c*L keeps its numbers and is marked
    not drawable. Models A and B for user rows use k_anchor re-calibrated at the chosen c and
    m_anchor = the committed GMOH mass, exactly like the committed results.
  - "rise" is max_vertical_rise_m, the rise of a vertical jump, as in species_comparison.csv;
    apex_rise_m is the hip rise of the drawn leap at the best angle.

## M8: simulator, web app and docs (attempt 2, 2026-12-14)
- New: src/leapsim/app.py (Python standard library http.server, 127.0.0.1 only) and
  src/leapsim/web/ (index.html, app.js, style.css, template.csv), declared as package data.
  README has a "Simulator" section; EXTRA_ADDITIONS.md has section H with the CSV format.
- run_all also writes results/leap_simulator_table.csv (the template run through
  leapsim.analyze); the README's reference-lemur table is tested against its REFERENCE row.
- Tests: 578 passed, 0 skipped here; 573 passed + 5 skipped (scan manifests) on a copy of the
  tracked and new files without data/scans. No existing result CSV, figure or landmark changed.
- Checked by hand: server started with --no-browser; GET / 200, GET /api/reference 200, POST
  template 200 (numbers equal species_comparison.csv), POST broken CSV 400, 3 MB body 413,
  /static/../../pyproject.toml 404. Page screenshots taken with the installed headless Chrome
  (load, after upload, 900 px wide, dark, close-up, error) and looked at.
- Assumptions (M8 web app):
  - The API accepts c only inside the slider range 0.30-0.50 (the command line accepts any 0-1).
  - The page gets frames for one user row at a time (the first drawable row, or the row whose
    Play was pressed); pressing Play sends the same table again. Frames are
    simvideo.build_scene at 121 instants, rounded to 0.01 mm.
  - Requests whose Host header is not 127.0.0.1 or localhost on the server's port get 403.
  - The drawing area stays light in dark mode so the model colours keep their contrast.
  - Rings on the reference lemur's tail are decoration only (ILLUSTRATION ONLY).
  - The page's model tick boxes (show or hide A, B, force-limited) were added so the
    force-limited leap can be seen close up; A at 9.4 m otherwise makes every figure small.
  - Not tested here: .xlsx upload (openpyxl absent), .mp4 (no ffmpeg), browsers other than Chrome,
    a non-editable pip install (results/ is found relative to the repository in any case).

## M8 Simulator and upload UI (attempt 3, 2026-12-14: fixes after the independent check)
- Status: built and committed locally, not pushed. Tests 641/641 here, 0 skipped
  (logs/m8-a3.txt). No existing result CSV, figure or landmark changed (git status shows
  only the two new simulator files under results/).
- What it is: python -m leapsim.app (local page, 127.0.0.1 only), python -m leapsim.analyze
  (command line), results/leap_simulator.gif and results/leap_simulator_table.csv from run_all.
- Fixed in this attempt:
  - A leg whose drawing would put the toe, ankle or knee under the ground (any of the three
    cases) is now flagged "cannot be drawn"; its numbers are unchanged.
  - A row with more values than the header is refused with its row number (before, the
    values were read one column to the left without warning).
  - UTF-16 files are read; a decimal comma is read in semicolon or tab files and explained
    elsewhere; only plain decimal numbers count (no "1_0"); mixed separators are named.
  - Bad frames_row, deeply nested JSON and a non-ASCII Content-Length give 400/411, not 500.
    Errors raised by http.server itself are JSON with the security headers. /favicon.ico
    answers 204.
  - Page: requests are queued (a crouch change during a request is no longer dropped); a
    failed upload keeps the previous table; .xlsx is offered only if openpyxl is installed;
    a close-up lane of the force-limited leap is shown by default.
  - Results CSV: a name starting with = + - @ gets a leading single quote.
  - SPEC.md was not edited in this attempt (no user-ordered amendment). SPEC M8 item 3 still
    says "Upper-bound style illustration"; the code and page now add the sentences below.
- Assumption labels shown on screen, in the GIF caption and by the command line:
  - c is an ASSUMPTION (crouched hip-to-toe distance as a fraction of leg length).
  - Force-limited is an ASSUMPTION: a published VERTICAL PEAK force for RUNNING jumps (two
    species pooled) is used as the model's MEAN force along the take-off direction for a
    STANDING leap; an upper-bound style illustration for those lab jumps only (a mean force
    cannot be larger than the peak force), not a limit on what the animal can do and not a
    measurement.
  - That force was seen in submaximal lab jumps; it is not the animal's maximum force, and
    real ring-tailed lemurs can leap farther. Label: "Force-limited (lab-jump force, not a
    maximum; ASSUMPTION)".
  - The reference lemur is ONE measured animal, not a population average, and the only true
    lemur measured.
  - The published distances are set by the experimenters, not maximum leaps.
  - Models A and B rest on the bushbaby calibration (27 body weights of mean force at
    c = 0.40), which is not believable; their distances are too long.
  - The model uses leg length and body mass only.
  - Landmarks were placed by an AI model; no human has checked them.
  - Body shape and the way the leg folds are ILLUSTRATION ONLY. The animal is a stick
    diagram, not a realistic lemur body; the folded leg is not an anatomical crouch.
  - "segments assumed" when leg_length_mm is split with the reference lemur's proportions.
- Open, for the user:
  - The request was for a "realistic model of a lemur". What is drawn is a labelled stick
    diagram. A more lifelike body, or a more anatomical crouch (which means relaxing the
    rule that the hip stays on the line from the toe along the take-off direction), is a
    design decision that has not been made.
  - The video is a GIF. The .mp4 writer needs ffmpeg and the .xlsx reader needs openpyxl;
    neither is installed here, so neither has ever run. Only the branch logic is tested.
  - The sentence "Vertical peak forces do not exceed 3 times weight force" is recorded only
    in the committed results/published_leaps.csv. A person should open the source page
    named in that row once and confirm it; this has not been done.

### M8 Simulator and upload UI: attempt 4 (second check)

- Fixed: the force-limited assumption text said "upper-bound style illustration of those lab
  jumps" right before "not the animal's maximum force", which could be read as a limit on
  the animal. It now says "upper-bound style illustration for those lab jumps only (a mean
  force cannot be larger than the peak force). It is not a limit on what the animal can do
  and not a measurement." Changed in reference.py (FORCE_ASSUMPTION, so the page, the API
  and the command line), the GIF caption and the README. New regression test in
  tests/test_reference.py. SPEC.md was not edited (no user-ordered amendment); its M8 item 3
  still says "Upper-bound style illustration", which the new text keeps and narrows.
- results/leap_simulator.gif was rebuilt because its caption changed. No other file in
  results/ and no landmark changed (checksums compared before and after run_all). No number
  changed.
- Looked at two frames of the rebuilt GIF: the close-up lane and the same-scale lane draw,
  the caption fits. The page itself was still not viewed in a browser in this attempt.
- Assumption labels are the list under attempt 3 above, with the one line reworded.
- Still open, for the user (nothing in the code can close these):
  - The drawing is a stick diagram, not a realistic lemur body. Wanted: a decision on a
    filled body outline and/or a more anatomical crouch. No number depends on it.
  - The video is a GIF only. No ffmpeg here, so no .mp4 has ever been written; no openpyxl
    here, so no .xlsx upload has ever run. Both need a machine that already has them.
  - The sentence "Vertical peak forces do not exceed 3 times weight force" (sets k = 3) has
    not been re-checked against the source page in the M8 work; a person should open the URL
    in that row of results/published_leaps.csv once and note the check here.
