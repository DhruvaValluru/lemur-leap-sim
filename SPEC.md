# Lemur Leap Simulator: Build Spec v3

## 1. Question
How much of the difference in leaping ability between primate
species is explained by leg length and body mass alone?

## 2. Species and specimens (fixed, all verified)
Mass = median adult non-pregnant weight of that animal in the data.

| Taxon | Species             | Role               | DLC ID | Scan      | Media ID  | Voxel mm | Mass g |
|-------|---------------------|--------------------|--------|-----------|-----------|----------|--------|
| GMOH  | Galago moholi       | specialist leaper  | 3185   | Full Body | 000016940 | 0.05655  | 170    |
| HGG   | Hapalemur griseus   | clinger and leaper | 1353   | Full Body | 000035407 | 0.09982  | 970    |
| LCAT  | Lemur catta         | generalist         | 6848   | Full Body | 000020293 | 0.11020  | 2760   |
| MMUR  | Microcebus murinus  | small leaper       | 7019   | Full Body | 000020937 | 0.03530  | 65     |
| LTAR  | Loris tardigradus   | slow climber       | 1902   | Full Body | 000039783 | 0.06909  | 172    |

Scan DOI = https://doi.org/10.17602/M2/M + media ID without the
leading zeros (example: M16940).
Optional replicates, not downloaded yet: GMOH 3187, HGG 1337,
LCAT 6862, MMUR 7021, LTAR 977. Ignore them unless present.

## 3. Data files (already in the repo, never download more)

### 3a. Weights and animal records, in data/dlc/
- DataRecord_3_DLC_Weight_File_05Feb2019.csv
- DataRecord_2_DLC_Animal_List_05Feb2019.csv
- README_for_DataRecord_2... and README_for_DataRecord_3... (.docx)
  These define every column. Read them before writing the loader.
Rules:
- Read with encoding="latin-1". UTF-8 fails on this data.
- Read dlc_id as text. IDs are 3 or 4 characters and some start
  with 0 (example "0005"). Never convert to a number, never pad.
- Lowercase all headers and convert to snake_case on load. The
  loader must end up with exactly these names:
  taxon, dlc_id, sex, dob, dod, age_at_death_y, weight_g,
  weight_date, age_at_wt_y, age_category, preg_status
- age_category values: IJ, young_adult, adult.
- preg_status values: P, NP.
- Adult mass of an animal = median weight_g over rows where
  age_category == "adult" and preg_status != "P".
- If the real headers do not map cleanly to the names above, stop
  and report the real headers. Do not guess a mapping.

### 3b. Scans, in data/scans/<TAXON>_<DLCID>/
Folders: GMOH_3185, HGG_1353, LCAT_6848, MMUR_7019, LTAR_1902.
Each contains:
- "Media <id> - Full Body CTImageSeries Etc/" with the TIFF slices
  (possibly inside one more subfolder).
- media-manifest-*.csv with the scan metadata.
- A usage agreement PDF.
Terms and what is committed (user-ordered amendment, 2026-12-13): the manifests give no licence name; they say copyright "InC", MorphoSource Standard usage agreement, commercial use not permitted (earlier text here said "CC BY-NC"; no downloaded file says that). The agreement forbids re-depositing downloaded Content in another public repository, so nothing under data/scans/ is committed (TIFF stacks, manifests, agreement PDF). Committed under data/: data/README.md, data/landmarks/*.mrk.json (our own work) and the two DLC CSVs in data/dlc/ (Dryad, CC0 1.0).
Scan ID to database ID: "DLC 3185m" becomes "3185".
The landmarking tools load the TIFF stacks DOWNSAMPLED only (every
Nth slice and every Nth pixel; effective voxel about 0.3 mm for HGG
and LCAT, about 0.15 mm for GMOH, MMUR, LTAR; finer only inside a
cropped sub-volume around the leg). Never load a full stack at full
resolution. All coordinates are tracked in real mm using the
section 2 voxel sizes. The rest of the package (data, measure,
takeoff, flight, experiments, animate, run_all) never loads TIFFs.
Voxel size: read it from each media-manifest CSV and compare to
the table in section 2. If they differ by more than 1%, stop and
report both values.

### 3c. Landmarks, in data/landmarks/ (placed by builder subagents from CT projections, not yet reviewed by a human)
One file per animal per round:
<TAXON>_<DLCID>_r1.mrk.json and <TAXON>_<DLCID>_r2.mrk.json
Files are 3D Slicer markups JSON with coordinates in mm, so the
user can open them in Slicer.
Four points on one complete hind leg (record which side if it can
be told), labeled exactly:
- hip: center of the femoral head
- knee: center of the knee joint
- ankle: center of the ankle joint
- mt4: far end of the fourth metatarsal
Read positions from markups[0].controlPoints[i].label and
.position. Check this against the first real file. If the layout
differs, stop and report it.
Method:
1. Load each TIFF stack in data/scans/<TAXON>_<DLCID>/ downsampled
   so it fits in memory: read every Nth slice and every Nth pixel,
   with N chosen so the effective voxel is about 0.3 mm for HGG and
   LCAT and about 0.15 mm for GMOH, MMUR, LTAR. Never load a full
   stack. Track the scale so all coordinates are in real mm, using
   the voxel sizes in section 2.
2. Threshold to bone. Save maximum intensity projections along all
   three axes as PNGs with mm tick marks on both axes, in
   results/landmark_review/.
3. Look at the projection images. Find one complete hind leg and
   locate four points: hip (center of femoral head), knee (center
   of knee joint), ankle (center of ankle joint), mt4 (far end of
   the fourth metatarsal). Use two projections at right angles to
   get all three coordinates for each point.
4. Refine: crop a sub-volume around the leg at finer resolution,
   re-render, and adjust each point so it sits on the joint.
5. Save <TAXON>_<DLCID>_r1.mrk.json in data/landmarks/ in the 3D
   Slicer markups format.
6. Round 2 must be independent: a fresh builder subagent that is
   not shown round 1's coordinates, using projections rotated about
   30 degrees from the axes. Save as _r2.
7. For each animal, save one overlay image showing the skeleton
   with the four points and the three segment lines drawn on it,
   from two angles: results/landmark_review/<TAXON>_<DLCID>.png
Honesty rules:
- Never invent a coordinate.
- If a joint cannot be seen clearly in the images, say so and mark
  the animal BLOCKED.
- Do not loosen any pass rule to get a pass.

### 3d. Web access
Allowed: public pages that need no login. Not allowed: logging in,
registering, accepting agreements, or downloading scans.

## 4. Repo layout and functions
src/leapsim/data.py
  load_weights(path) -> DataFrame
  adult_mass_kg(df, dlc_id) -> float
  species_mass_kg(df, taxon) -> float
src/leapsim/measure.py
  voxel_size_mm(scan_dir) -> float
  load_landmarks(path) -> dict[label, xyz_mm]
  segment_lengths_m(landmarks) -> (L1, L2, L3)
src/leapsim/takeoff.py
  pushoff_distance_m(L1, L2, L3, c) -> float
  takeoff_speed(d, k, theta) -> float
  calibrate_k(d_anchor, h_anchor) -> float
  scaled_k(k_anchor, m, m_anchor) -> float
src/leapsim/flight.py
  leap_range_m(v, theta, dy=0.0) -> float
  best_angle(d, k) -> (theta, range)
src/leapsim/experiments.py   runs M5 and M6
src/leapsim/animate.py       figures and animation
src/leapsim/run_all.py       regenerates every result
tests/test_<module>.py       one per module
results/                     tables and figures (committed)
Packages: numpy, scipy, pandas, matplotlib, pytest. pyproject.toml
so "pip install -e ." works.

## 5. Physics (SI units: m, kg, s, N, rad; g = 9.80665)
Segments: L1 = hip to knee, L2 = knee to ankle, L3 = ankle to mt4.
Leg length L = L1 + L2 + L3.

Pushoff distance: d = L * (1 - c)
  c = crouched hip-to-toe distance as a fraction of L.
  c = 0.40 is the model's ONE assumed parameter. Label it
  ASSUMPTION everywhere and sweep it from 0.30 to 0.50 in M6.

Pushoff: constant force F = k * m * g along the launch direction.
  Takeoff speed: v = sqrt(2 * g * d * (k - sin(theta)))
  k = mean pushoff force in body weights.

Calibration anchor (the only fitted value):
  A 0.250 kg bushbaby jumping 2.25 m vertically (Hall-Craggs 1965,
  as cited in Aerts 1998, Phil Trans R Soc B). For a vertical jump:
  k_anchor = 1 + h / d, with h = 2.25 m and d = the GMOH value.
  Known limit: the record is for Galago senegalensis and the scan
  is Galago moholi. State this in the write-up.

Two models, always reported side by side:
  Model A (geometry only): every species uses k_anchor.
  Model B (size scaling): k = k_anchor * (m / m_GMOH)^(-1/3),
    because muscle force scales with area, m^(2/3).

Flight (no drag): for takeoff speed v, angle theta, landing height
change dy: solve projectile motion for horizontal range.
Same height: R = v^2 * sin(2 * theta) / g.

## 6. Milestones and pass rules

M0 Project skeleton and data check
- Create the package, pyproject.toml, and test files.
- Write scripts/check_data.py listing which files from section 3
  are present and which are missing, with TIFF counts per scan.
- Pass: "pip install -e ." works, pytest runs, and the script
  output is in the report.

M1 Data loader
- Pass, all from the February 2019 release:
  - 2,270 unique dlc_id values and 27 taxa in the weight file.
  - adult_mass_kg for 3185 = 0.170, 1353 = 0.970, 6848 = 2.760,
    7019 = 0.065, 1902 = 0.172 (each within 1%).
  - dlc_id "977" and "0005" both load as text and are found.
  - Asking for 3123 raises a clear "not in data" error.
  - voxel_size_mm matches section 2 within 1% for all five scans.

M2 Bone lengths (needs data/landmarks/)
- Pass, for the five animals:
  - Round 1 and round 2 segment lengths agree within 5%.
  - Each of L1, L2, L3 is between 5 mm and 250 mm.
  - L1 / L2 is between 0.6 and 1.5.
  - results/segment_lengths.csv has dlc_id, taxon, L1_m, L2_m,
    L3_m, L_m, and relative leg length L / m^(1/3).
- If a round fails, redo only the point that moved most, up to 2
  retries per animal. If it still fails, mark that animal BLOCKED
  with the overlay image path and keep going with the others.
- REVIEW STOP: after M2, stop once and show the user the five
  overlay image paths and the segment length table. Continue to M3
  when the user says continue.

M3 Takeoff
- Pass:
  - Hand check: d = 0.10, k = 10, theta = pi/2 gives
    v = sqrt(2 * 9.80665 * 0.10 * 9) = 4.2015 m/s within 0.1%.
  - Energy check: 0.5 * m * v^2 equals (F - m*g*sin(theta)) * d
    within 1e-9 relative error.
  - Calibration: Model A predicts a 2.25 m vertical rise for GMOH
    within 0.1%.
  - Model B gives LCAT a k of 12 or less (published peak takeoff
    forces are 6 to 12 body weights, Demes et al. 1999). If not,
    report it as a finding. Do not tune anything to force it.

M4 Flight
- Pass:
  - v = 5, theta = pi/4, dy = 0 gives R = 2.5493 m within 0.1%.
  - dy = -1 gives a longer range than dy = 0 for the same v, theta.
  - best_angle is below 45 degrees and approaches 45 as k grows.

M5 Species comparison
- For each species and both models: takeoff speed, best angle,
  maximum horizontal range, maximum vertical rise.
- Search for a published maximum or typical leap distance for each
  species. Record value, source, and URL. If none is found, write
  "no published value found". Never estimate one.
- Pass: results/species_comparison.csv exists, and the report
  states which model ranks the species closer to the published
  order, and where each model is clearly wrong.
- Expected talking point: the model lets Loris tardigradus leap,
  yet the animal does not. Say why a bones-only model misses this.

M6 Experiments
1. Swap: give LTAR the GMOH value of L / m^(1/3), keep LTAR mass.
2. Sensitivity: sweep c from 0.30 to 0.50 in steps of 0.05 and
   check whether the species ranking changes.
3. Scatter: relative leg length vs predicted range, both models.
- Pass: one figure and one plain sentence of meaning for each.

M7 Animation and write-up
- matplotlib animation of one leap per species.
- README.md: question, data, method, results, limits, credits.
- Pass: a fresh clone runs "pip install -e ." then
  "python -m leapsim.run_all" and regenerates every result that
  does not need the local data, and says clearly what does.

M8 Simulator and upload UI (user-ordered amendment, 2026-12-14; additive, nothing above changes)
User request: a video simulator that shows a realistic lemur leaping
beside the model's predictions, and a UI where a file of leg lengths
and body weights can be uploaded and analysed.
1. One source of truth. All physics stays in leapsim.takeoff and
   leapsim.flight. Nothing is re-implemented elsewhere; the browser
   only draws frames that the Python side computed.
2. src/leapsim/kinematics.py and src/leapsim/lemur.py: one leap (L1,
   L2, L3, mass, c, k, theta) as a time series of 2D points and of
   filled shapes (amended 2026-12-14, user-ordered: "fix it, make it
   perfect", after the stick figure with its knee behind the hip).
   solve_leap holds every number. lemur.plan_leap decides the drawing.
   HARD CONSTRAINTS, each one a test:
   - Model point = the HIP. In push-off it travels exactly d = L(1-c)
     in a straight line along the take-off angle with constant
     acceleration and reaches takeoff_speed(d, k, theta) at take-off.
   - The toe (mt4) is fixed on the ground until take-off. The leg is
     straight (hip-toe = L) at take-off.
   - L1, L2, L3 are constant in every frame to 1e-9 (near and far leg).
   - Flight: the hip follows the drag-free path; landing distance
     equals leap_range_m. Nothing passes through the ground.
   - Knee never hyper-extends; knee flexion <= 150 deg and ankle
     flexion <= 145 deg; no pose jump between frames or at take-off.
   The straight leg at take-off points along phi, steeper than theta
   (chosen per animal), so the crouched hip is behind and above the
   foot with the knee in front of it. The crouched hip-toe distance is
   then L sqrt(1 + (1-c)^2 - 2(1-c) cos(phi - theta)), not c*L. The
   drawing says so in one sentence; no number changes.
   Tiers, so that every valid input is drawn and none crashes:
   'anatomical' (all rules), 'adapted' (odd legs: all rules but the
   joint limits, labelled), 'diagram' (straight leg, sliding foot:
   all rules but the fixed toe, labelled).
   After the landing instant a 0.18 s settle back into the crouch is
   drawn. It is illustration only; landing forces are not modelled.
   Body, arms, head, tail, far-side limbs, the leg-fold rule and the
   settle are named constants, labelled ILLUSTRATION ONLY; they change
   no number. A ringed tail is drawn for the reference ring-tailed
   lemur only; user animals get a plain coat.
   SINGLE SOURCE OF TRUTH FOR THE DRAWING: lemur.shapes(leap, t)
   returns the ordered list of filled polygons (id, layer, stroke,
   fill role, points in metres) of one frame. matplotlib (GIF, MP4)
   and the browser canvas both paint that list by one painter rule
   (per layer: stroke, then fill) and draw nothing else. lemur.pack
   sends it as integers; reference + one user animal <= 1.5 MB.
3. src/leapsim/reference.py: the reference leap. ONE measured animal,
   LCAT_6848 (Lemur catta) from results/segment_lengths.csv; not a
   population average; the only true lemur measured. "Realistic"
   means force-limited: k is read from the notes column of the LCAT
   row of results/published_leaps.csv ("Vertical peak forces do not
   exceed 3 times weight force"). ASSUMPTION, to be shown wherever the
   number is shown: a published VERTICAL PEAK force for RUNNING jumps,
   pooled over two species, is used as the model's MEAN force along
   the take-off direction for a STANDING leap. Upper-bound style
   illustration, not a measurement. The distance is reported beside
   the published lab range from the same row. If the sentence is
   missing the code raises; no force value is ever typed in.
4. src/leapsim/analyze.py: analyze_table(df, c=C_CROUCH) for user
   rows. Columns (case-insensitive, trimmed): name (text, optional),
   mass_kg (required, 0.01-100), and either L1_mm, L2_mm, L3_mm (each
   5-250) or leg_length_mm (split with the reference lemur's
   proportions and flagged "segments assumed"). Per row: L, relative
   leg length, d, and for Model A, Model B and force-limited: k, best
   angle, take-off speed, range, rise; plus the reference lemur.
   ValidationError names the row and column. At most 200 rows. CSV
   always; .xlsx only if openpyxl is already installed.
   CLI: python -m leapsim.analyze input.csv --out out_dir
5. src/leapsim/simvideo.py: the articulated comparison video
   (reference lemur force-limited leap beside Models A and B for the
   same animal, optionally a user row), one clock, ground line,
   distance axis from the take-off hip position, legend, caption with
   the assumptions. Push-off in slow motion for the first 30 % of the
   clip, then the flight in real time; clock and "slow motion x N" on
   screen; 30 frames per second. results/leap_simulator.gif always.
   results/leap_simulator.mp4 (H.264, yuv420p) when the optional extra
   "video" (imageio-ffmpeg, from PyPI) is installed; without it
   run_all still passes and says the mp4 was skipped. The mp4 is
   regenerated but not compared byte for byte. Optional extras are
   declared in pyproject.toml ([project.optional-dependencies]):
   "video" = imageio-ffmpeg. No Homebrew, no system installs.
6. src/leapsim/app.py and src/leapsim/web/: local page served by the
   Python standard library on 127.0.0.1 only (python -m leapsim.app).
   No new dependencies, nothing loaded from the internet. Reference
   comparison on load, CSV upload or manual entry, crouch slider
   0.30-0.50, results table, per-row animation, range bar chart,
   results download, visible warnings. Endpoints: GET /, GET
   /static/*, GET /api/reference, POST /api/analyze, GET
   /api/template, GET and POST /api/video (the Python-rendered
   comparison video: the committed mp4/gif, or a GIF made in memory
   for another c or for an uploaded row), GET /api/inputs and GET
   /api/bones/<animal>/<kind> (item 7). Body limit 2 MB, no path
   traversal, user text shown as text only, uploads never written to
   disk, JSON errors only.
7. "Bones and inputs" tab (user-ordered amendment, 2026-12-15: "for
   model A and model B create a separate tab in the UI showing the
   model photos, the bone photos, to see what was used to model it").
   The page has two tabs: "Simulator" (items 1-6, unchanged) and
   "Bones and inputs". src/leapsim/bones.py builds everything the
   second tab shows; the page does no arithmetic.
   - Per measured animal (status ok in results/segment_lengths.csv,
     in file order): the two committed overlay figures of
     results/landmark_review/ (<animal>.png and <animal>_leg.png),
     large, with an enlarged view on the same page; a caption with
     species, specimen ID, what the points and lines are, the citation
     and usage terms read from results/landmark_review/README.md and
     data/README.md, and the sentence that the landmarks were placed
     by an AI model and no human has checked them. A picture is never
     shown without its citation and terms.
   - A to-scale leg diagram (shape list from Python, one scale for all
     animals; the fold is illustration only), a table of L1, L2, L3,
     L, adult mass and relative leg length, and the two landmark
     rounds with their % difference and the 5 % rule
     (measure.compare_rounds on data/landmarks/).
   - "How each model uses this", Model A or Model B: L -> d = L(1-c)
     -> k (A: the bushbaby calibration; B: that k scaled by mass) ->
     best angle -> take-off speed -> range and rise, every value from
     reference.solve_models, each marked measured, assumed or
     computed with its source; what is not used (muscle, tendon,
     behaviour) is listed. Blocked animals are shown greyed with the
     reason from results/landmark_review/blocked.md and no lengths.
   - GET /api/inputs?c= returns all of the above as JSON. GET
     /api/bones/<animal>/<kind> (kind = skeleton | leg) serves only
     those committed PNG files, unchanged, found by an exact lookup in
     a fixed list; anything else is 404 and no request text is joined
     to a folder. The images are not copied into the package; where
     the files are absent the tab says where they come from.
   - Deep links: ?tab=bones&animal=<id>&model=A|B (also #bones),
     &zoom=skeleton|leg opens the enlarged view.
- Pass: full pytest passes here with 0 skipped and on a fresh clone
  with only the scan-manifest tests skipped (plus the real-mp4 tests
  when the optional extra "video" is not installed); python -m leapsim.app
  serves the page and POSTing the template returns the committed
  numbers for the three measured animals; the video regenerates; no
  existing result CSV or landmark changes; every number shown traces
  to a committed file or a function output; every assumption is
  labelled on screen.

### M9 Maximum leap estimate (Model C)
(User-ordered amendment, additive. Models A, B and the force-limited
leap stay as documented failed hypotheses.)

Goal: answer "how far can a ring-tailed lemur leap at most?" with an
energy-budget ESTIMATE and its range.

Method (src/leapsim/maxleap.py):
- E = w * f * m. m body mass (kg), f mass of the leaping hind-limb
  muscles as a fraction of body mass, w most work per kg of muscle in
  one contraction (J/kg).
- 0.5 m v^2 = E - m g d sin(theta), d = L (1 - c). This is the push-off
  model of section 5 with k = E / (m g d); takeoff.py and flight.py are
  reused unchanged. Vertical rise = E / (m g) - d.
- Every published value is a row of results/published_muscle.csv with
  its exact quote, citation and URL, and is read from that file. No
  published number is typed into Python.
- Range rule, fixed before the numbers are seen: low = lowest f x
  lowest w, central = central x central, high = highest x highest.
- A species without a published f borrows one from other species and
  is flagged BORROWED; where borrowing is not defensible the answer is
  "cannot estimate".
- Plausibility checks, reported and never used to adjust: implied mean
  push force in body weights; implied mean muscle power in W/kg.

Validation rule: the formula is run on the bushbaby with its own
published f and compared with published bushbaby jumps. The error is
reported as it is, inside or outside the low-high range. Any other
published test (mouse lemur, lemur) is run if its inputs exist and
reported as NOT RUN otherwise. Nothing is changed after the comparison.

Outputs: results/maxleap.csv, results/maxleap.md (with a sensitivity
table over f, w, c and take-off angle), written by run_all. Every
analysed row and the page carry the model "max_estimate" (central, low,
high, flags). Upload columns muscle_fraction and taxon_group are
optional. The page's headline is the estimated maximum leap with its
range; A, B and force-limited are under "Earlier hypotheses that
failed, and why".

Pass rule: no fitted parameter; every published number in
results/published_muscle.csv has a quote and a URL; the validation is
reported with its actual error, good or bad; the headline shows a
range, not a single falsely precise number; borrowed inputs are flagged
on screen; all tests pass.

Assumptions (M9):
- w: 45 (guinea fowl), 60 and 70 J/kg (Cuban tree frog). Higher
  published values (bonobo, 119 J/kg) are in the sensitivity table only.
- Borrowed f: all five species of the one comparative table that was
  opened; central = their median.
- Bushbaby f: 0.25 / 0.25 / 0.25, the one tabulated extensor fraction.
  (Changed after the first check, M9 a2: the earlier high value 0.40
  came from an uncited "according to the literature" sentence and is
  above the 35 % whole-body muscle share of galagos in the same file.
  It is now a labelled sensitivity row only. The change makes the
  validation worse: both published jumps fall outside the range.) The
  other published value (0.06) is shown as a second validation run,
  not hidden.
- The range rule, the published values and the first results arrived
  in the same commits, so no file shows that the rule came first.
- Central w (60 J/kg) is per kg of total hind-limb muscle, while f
  counts extensor muscles only; the like-for-like w is the high value
  (70 J/kg). The central estimate is therefore conservative (low). The
  values were not retuned.
- The plausibility checks run on the central and on the high estimate;
  the high end carries its own flag on screen.
- The spread statistic of the sensitivity table leaves out a row that
  is not used in any estimate (f_sensitivity).
- The validation uses the measured Galago moholi leg with the muscle
  fraction published for Galago senegalensis.
- Loris: cannot estimate. Mouse lemur validation: not run (no f, no
  measured leg).
- Mean muscle power uses the constant-force push time 2 d / v.
- User muscle_fraction is accepted from 0.01 to 0.60 (an assumption,
  not a published limit); a value above the highest tabulated fraction
  is flagged. Blank taxon_group means "other".
- The older results table (results_csv) keeps its columns; the maximum
  estimate has its own columns beside it.
- In the animation the maximum estimate is the main leap. Beside it the
  force-limited leap is a landing mark on the ground, not a fourth
  animal, to keep one answer under the 1.5 MB budget. An animal without
  an estimate keeps the force-limited leap as its animal.
- In an answer for many animals only the chosen animal carries its full
  estimate (flags, checks); the other table lines carry status, source
  of f, and low/central/high leap and rise.

### M10 Same muscle, different bones
(User-ordered amendment, additive. Nothing in M0-M9 changes.)

Goal: hold the muscle the same for every animal and show how much of
the difference in leaping comes from the bones alone.

Method (src/leapsim/bonecompare.py):
- Shared muscle, read from results/published_muscle.csv: f = the median
  of the pooled published muscle fractions (rows used for f_pool), w =
  rows w_low / w_central / w_high, p = the published maximum muscle
  power in W per kg of muscle (row used for check_power_limit), k = the
  published peak take-off force in body weights (row used for
  check_force_peak).
- Three limits on the push over d = L (1 - c), c = 0.40 assumed:
  (1) energy: Model C with the shared f and w;
  (2) power: constant power P = p f m, m v dv/dx = P / v - m g
      sin(theta), integrated numerically (scipy) from a small positive
      start speed with a convergence check; left out, with a message on
      screen, if the file has no power value in W per kg of muscle;
  (3) force: mean push force at most k body weights, v^2 = 2 g d
      (k - sin(theta)) through takeoff.takeoff_speed.
- Leap = the smallest of the available limits; the binding limit is
  reported for each animal.
- Shown for the measured animals at their real masses, at one common
  mass (the lemur's), and as a sweep of leap against total leg length
  (0.5x to 2x) at fixed mass. Relative leg length L / mass^(1/3) and
  the proportions L1 : L2 : L3 are reported.
- Outputs through run_all: results/bone_comparison.csv, .png, .md; the
  page section "Same muscle, different bones"; "same_muscle" in the
  API answers.

Pass rule: identical muscle inputs for every animal; no tuned parameter;
the binding limit is reported; the write-up states what
bone features the model can and cannot see.

Assumptions (M10):
- "Average muscle" is the median of the pooled published fractions,
  the rule Model C already uses for a borrowed fraction (0.14); the
  mean of the same rows would be 0.162.
- The power and force rows give a low and a high value only; the
  central value is their midpoint.
- A published PEAK force is used as the MEAN push force (generous).
  The row is force_peak_strepsirhines (6 to 12 body weights), not the
  3 body weights of the lab jumps in results/published_leaps.csv,
  which were not maximal leaps.
- The power is constant through the push and no tendon spring is
  modelled.
- Each limit is taken at its own best take-off angle and the leap is
  the smallest of the three ranges.
- The best angle of the power limit is searched on a 1 degree grid and
  refined with a parabola.
- Low and high vary w, p and k; f stays at the shared central value.
- In this model only the total leg length enters; the proportions do
  not change any number (no joint moment arms). Body mass cancels, so
  the real-mass and common-mass leaps are equal; the toggle on the page
  changes the mass, relative leg length and energy columns only.
- Uploaded animals get the same shared muscle in this section,
  whatever muscle_fraction or taxon_group their row carries.
- An answer for more than 150 animals carries the numbers of this
  section for the first 15 rows and the chosen one only (the 1.5 MB
  budget of one answer), and the page says so.

## 7. Limits to state in the write-up
- One animal per species.
- Scans are cadavers. Bones only, no muscle data.
- c = 0.40 is assumed, and k rests on one record from a related
  species.
- No drag, no branch movement, no arm swing or tail.
- Landmarks were placed by an AI model from CT projections and re-examined by a separate AI check on thin-slab images. No human has checked them, and they were not placed by hand in 3D Slicer.

## 8. Credits
- Zehr SM et al. 2014. Scientific Data 1:140019. Data from Dryad,
  doi:10.5061/dryad.fj974, February 2019 release.
- Yapuncich GS et al. 2019. PLoS ONE 14(11):e0219411. Cite each
  scan by its DOI.
- Aerts P. 1998. Phil Trans R Soc B 353:1607-1620.
- Demes B, Fleagle JG, Jungers WL. 1999. J Hum Evol 37:279-292.
