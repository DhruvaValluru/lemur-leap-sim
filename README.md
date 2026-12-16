# Lemur Leap Simulator

A small physics model that estimates how far a ring-tailed lemur can leap at most. Leg
lengths come from CT scans. Body masses come from Duke Lemur Center weight records. Muscle
data come from published papers (`results/published_muscle.csv`). The project first asked
how far a primate could leap if only its leg length and body mass mattered; that attempt
is kept below as what did not work.

![Animation of the predicted maximum leap for the three measured species](results/leaps.gif)

## Question

How far can a ring-tailed lemur leap at most?

**Short answer.** About 1.5 m from a standing start, with a range of 0.9 to 3.3 m (low
0.86 m, central 1.47 m, high 3.32 m). Straight up: about 0.7 m (0.37 to 1.61 m). This is
an estimate from an energy budget (Model C), not a measurement, for one measured lemur
(LCAT_6848, 2.76 kg, leg 297 mm). Source: `results/maxleap.csv` and `results/maxleap.md`.

- How it is made: the energy for one leap is body mass x the share of the body that is
  leaping muscle x the most work a kilogram of muscle delivers in one contraction. That
  energy, less the energy spent lifting the body during the push, sets the take-off speed.
- The lemur's muscle share is BORROWED: no value is published for the ring-tailed lemur
  or any other lemurid, so the estimate uses the five species of one published table
  (lowest 0.12, median 0.14, highest 0.25 of body mass). This is the largest uncertainty.
- Checked, not fitted, and the check FAILED on the low side: the same formula with the
  bushbaby's one tabulated muscle share (0.25) predicts a 1.44 m straight-up jump, range
  1.06 to 1.70 m. The published jumps are 2.25 m (central 36 % too low) and 1.74 m
  (central 17 % too low); both are outside the low-high range, since even the high
  estimate of 1.70 m is short (by 25 % and 2 %). Matching them would take 92 and 72 J/kg
  of muscle work; the range stops at 70. With the other published muscle share for the
  bushbaby (0.06) it predicts 0.28 m, 88 % too low. So for a specialised leaper this
  energy budget is too low, and it is not an upper limit.
- For the lemur, read the upper half of the range as the maximum: published lab running
  jumps of lemurs reached 2 m, more than the central 1.47 m. The high end (3.3 m) in turn
  needs a mean push of 10.0 body weights and a mean muscle power of 1121 W/kg, the level
  reported for bushbabies (1100 W/kg), and it uses the bushbaby's muscle share (0.25).
- No measured maximum leap of a ring-tailed lemur was found, so the lemur estimate has no
  direct check. Published lab running jumps of lemurs covered 0.5 to 2 m; those are task
  distances, not maxima.
- No estimate is made for the slender loris: no muscle share is published for lorises.

**The first question, and what did not work.** The project began by asking how much of
the difference in leaping ability between primate species is explained by leg length and
body mass alone. Not much, on this evidence. The build measured three of the five planned
species: the bushbaby *Galago moholi*, the ring-tailed lemur *Lemur catta* and the slender
loris *Loris tardigradus*. From leg length and mass alone the model predicts that the loris
leaps about 4.7 m, slightly farther than the bushbaby (4.55 m), although published work
says lorises are never seen to leap. Each of the two force rules gets one of the three
species pairs in the published order, and the forces the model needs are far above
published values.

## Data

The weight files and the landmark files are in this repository, so every number can be
rebuilt from a clone. The CT scans are not: the MorphoSource usage agreement that comes
with them forbids re-depositing the downloaded files in another public repository.
`data/README.md` lists every file, its source, its terms and how to cite it. "How to run"
below says how to get the scans.

**Weights.** Duke Lemur Center (DLC) weight records from Zehr et al. 2014, Dryad
doi:10.5061/dryad.fj974, February 2019 release: 82,609 weights, 2,270 animals, 27 taxa.
The mass of an animal is the median of its adult, non-pregnant weights.

**Scans.** Five full-body CT scans of DLC animals from MorphoSource (Yapuncich et al. 2019),
one animal per species.

| Code | Species | Role | DLC ID | Mass (kg) | Voxel (mm) | Scan DOI | Leg measured? |
|------|---------|------|--------|-----------|------------|----------|---------------|
| GMOH | *Galago moholi* | specialist leaper | 3185 | 0.170 | 0.05655 | https://doi.org/10.17602/M2/M16940 | yes |
| HGG | *Hapalemur griseus* | clinger and leaper | 1353 | 0.970 | 0.09982 | https://doi.org/10.17602/M2/M35407 | no |
| LCAT | *Lemur catta* | generalist | 6848 | 2.760 | 0.11020 | https://doi.org/10.17602/M2/M20293 | yes |
| MMUR | *Microcebus murinus* | small leaper | 7019 | 0.065 | 0.03530 | https://doi.org/10.17602/M2/M20937 | no |
| LTAR | *Loris tardigradus* | slow climber | 1902 | 0.172 | 0.06909 | https://doi.org/10.17602/M2/M39783 | yes |

Three scans were usable and two were not. A file inventory (`results/landmark_checks.md`)
found every download complete, with one image series per animal and nothing unextracted:

- GMOH: complete as far as can be told (4967 slices with no gaps, 281 mm).
- LCAT: complete download. The file name says "upper", but an image check found the whole
  animal in the volume, folded.
- LTAR: complete download of an iodine-stained scan. Bone does not stand out by brightness,
  so it needed a different way of viewing (see Method).
- HGG: complete download of a partial scan. Every slice of the published file is named
  "upper" and the tibiae are cut off at the last slice, so there is no ankle or foot.
- MMUR: complete download of a partial scan. The published file has 633 slices, which is
  22 mm of the animal, with no hind limb.

No leg length was borrowed, scaled or estimated for HGG or MMUR. They have empty rows in
every table and no model result. They need different scans.

## Method

### Leg lengths

Four points were marked on one hind leg: hip (centre of the femoral head), knee, ankle and
mt4 (far end of the fourth metatarsal). They give three segments: L1 = hip to knee,
L2 = knee to ankle, L3 = ankle to mt4. Leg length is L = L1 + L2 + L3.

Landmarks were placed by an AI model from CT projections and re-examined by a separate AI check on thin-slab images. No human has checked them, and they were not placed by hand in 3D Slicer.

For LTAR the placement used slices of a stained scan, not projections.

- For GMOH and LCAT the CT stacks were loaded downsampled, thresholded to bone, and viewed
  as projections with mm tick marks.
- The LTAR scan is iodine-stained, so a bone threshold shows nothing. Its points were
  placed on single slices and thin-slab averages through each joint, with the grey window
  set by hand. Both rounds counted five metatarsals and numbered the fourth from the hallux.
- Two independent rounds were done for each animal. Round 1 used views along the scan
  axes. Round 2 used views rotated about 30 degrees and was not shown round 1's points.
- The reported length is the mean of the two rounds.
- Rules: the two rounds must agree within 5% on every segment, every segment must be
  between 5 mm and 250 mm, and L1 / L2 must be between 0.6 and 1.5.
- GMOH failed the 5% rule at first (L3 differed by 8.68%) and needed the two retries the
  rules allow. Retry 1 re-placed the ankle and replaced the round 1 ankle (L3 difference
  7.39%). Retry 2 re-placed mt4 and replaced the round 2 mt4 (L3 difference 3.62%, pass).
  Each retry was done blind to the old coordinates.
- LCAT passed with no retries (largest difference 4.25%).
- LTAR passed with no retries (largest difference 4.65%, on L3).

The overlay images produced for review are in `results/landmark_review/`
(source and citation for each in `results/landmark_review/README.md`).

### Physics

SI units throughout. g = 9.80665 m/s^2.

- Pushoff distance: `d = L * (1 - c)`. Here c is the crouched hip-to-toe distance as a
  fraction of leg length. **c = 0.40 is an ASSUMPTION.** It is the model's one assumed
  parameter.
- Pushoff: a constant force `F = k * m * g` along the launch direction, where k is the
  mean pushoff force in body weights.
- Takeoff speed: `v = sqrt(2 * g * d * (k - sin(theta)))` for launch angle theta.
- Flight: a projectile with no drag. For a level landing, `R = v^2 * sin(2 * theta) / g`.
  The best angle is found numerically. It is a little below 45 degrees.
- Vertical rise for a straight-up jump: `h = v^2 / (2 * g)`.

**Calibration.** One value is fitted. The anchor is a 0.250 kg bushbaby that jumped 2.25 m
vertically (Hall-Craggs 1965, as cited in Aerts 1998). For a vertical jump
`k_anchor = 1 + h / d`, with h = 2.25 m and d from the GMOH leg. Known limit: the record is
for *Galago senegalensis* and the scan is *Galago moholi*.

**Two models**, always shown side by side:

- Model A (geometry only): every species uses `k_anchor`.
- Model B (size scaling): `k = k_anchor * (m / m_GMOH)^(-1/3)`, because muscle force
  scales with area, m^(2/3).

GMOH is the calibration animal, so its two models are the same, and its 2.25 m rise is the
calibration target, not a prediction.

## Results

Every number below comes from the CSV files in `results/`, except the bone-length
comparison table, which comes from `results/landmark_checks.md`.

### Maximum leap estimate, Model C (`results/maxleap.csv`, `results/maxleap.md`)

An estimate from an energy budget, not a measurement. Standing leap, level landing, no air
drag, no run-up. c = 0.40 (ASSUMPTION).

| Animal | Muscle share f (low / central / high) | Leap, low (m) | Leap, central (m) | Leap, high (m) | Straight up, central (m) |
|--------|---------------------------------------|---------------|-------------------|----------------|--------------------------|
| LCAT_6848 (ring-tailed lemur) | 0.12 / 0.14 / 0.25, BORROWED from other species | 0.86 | 1.47 | 3.32 | 0.68 |
| GMOH_3185 (bushbaby) | 0.25 / 0.25 / 0.25, one tabulated value for *Galago senegalensis* | 2.17 | 2.94 | 3.45 | 1.44 |
| LTAR_1902 (slender loris) | none published | no estimate | no estimate | no estimate | no estimate |

- Muscle work w: 45 J/kg (low, guinea fowl), 60 and 70 J/kg (central and high, Cuban tree
  frog). Low = lowest f x lowest w, central = central x central, high = highest x highest.
  Nothing is fitted to a jump.
- The central value is conservative: the central w (60 J/kg) is per kg of ALL hind-limb
  muscle, while f counts extensor muscles only. The like-for-like w is 70 J/kg, which
  alone would put the lemur's central leap at 1.75 m. The values were not changed.
- Every published number is in `results/published_muscle.csv` with its exact sentence and
  the address it was read at.
- Validation (bushbaby, straight up): predicted 1.44 m (range 1.06 to 1.70 m) against the
  published 2.25 m (36 % too low) and 1.74 m (17 % too low). Both published jumps are
  outside the low-high range: the high estimate is 25 % and 2 % short of them. With the
  other published muscle share (0.06): 0.28 m, 88 % and 84 % too low, outside the range.
  The mouse lemur check could not be run (no published muscle share, no measured leg).
- A larger bushbaby muscle share (25 to 40 % of body weight) is quoted in one conference
  abstract "according to the literature", with no species, muscle list, sample or source.
  Its upper end is above the whole-body muscle share of galagos in the same file (35 %),
  so it is not used in any estimate; it is one labelled row of the sensitivity table.
- Lemur: the longest published lab running jump (2 m, a task distance with a run-up, not a
  maximum) is longer than the central estimate, which is 27 % below it; it is inside the
  low-high range. No measured maximum leap of a ring-tailed lemur was found.
- Plausibility of the lemur's central leap: the implied mean push force is 4.8 body
  weights (published peaks are 6 to 12). The implied mean muscle power is 640 W/kg,
  above the 250 to 400 W/kg that muscle alone delivers, so the leap would need a tendon
  spring or a longer push. Whether the lemur has one is not known here.
- Plausibility of the lemur's high leap (3.32 m): a mean push of 10.0 body weights, which
  is already inside the published PEAK range (a mean is below its peak), and a mean muscle
  power of 1121 W/kg, the level reported for bushbabies (1100 W/kg). The bushbaby's own
  central leap implies 17.7 body weights and 1864 W/kg, above both published figures.
- What moves the estimate: inside the low-high range the muscle share f moves the lemur's
  leap from 1.22 to 2.81 m and the muscle work w from 1.04 to 1.75 m. Across every value
  in the sensitivity table (which adds a bonobo study at 119 J/kg) the spread is 144 % of
  the central leap for w, 108 % for f, 17 % for the take-off angle and 5 % for c.

After the next section (same muscle, different bones) come the earlier Models A and B. They are kept as what did not
work: they need a push of about 27 body weights and predict that the loris out-leaps the
bushbaby.

### Same muscle, different bones (`results/bone_comparison.csv`, `results/bone_comparison.md`)

What if every animal had the same muscle: how much of the difference in leaping would
come from the bones alone? Every animal gets identical published muscle values
(`results/published_muscle.csv`): leg muscle 0.14 of body mass (the median of the
pooled fractions), muscle work 60 J/kg, muscle power 325 W/kg (midpoint of the
published 250 to 400, row `power_muscle_limit`) and a mean push of at most 9 body
weights (midpoint of the published peak forces 6 to 12, row `force_peak_strepsirhines`;
a peak used as a mean is an ASSUMPTION). Three limits are computed for the same push
over d = L (1 - c), c = 0.40 (ASSUMPTION), and the leap is the smallest: the energy
limit (Model C), the power limit (constant power, integrated numerically) and the
force limit. Nothing is fitted to any jump.

| Leg of | L (mm) | L / mass^(1/3) | Energy limit | Power limit | Force limit | Leap = smallest | Binding limit | Against the longest leg | Low to high |
|---|---|---|---|---|---|---|---|---|---|
| Galago moholi (GMOH_3185) | 144 | 0.260 | 1.59 m | 0.44 m | 1.43 m | 0.44 m | power | -35 % | 0.36 to 0.52 m |
| Lemur catta (LCAT_6848) | 297 | 0.212 | 1.47 m | 0.68 m | 2.96 m | 0.68 m | power | longest leg | 0.55 to 0.81 m |
| Loris tardigradus (LTAR_1902) | 148 | 0.266 | 1.59 m | 0.45 m | 1.48 m | 0.45 m | power | -34 % | 0.36 to 0.53 m |

- On energy alone the bones barely matter: the three energy limits differ by 8 %,
  and the short legs are slightly ahead (less lifting during the push).
- The bones matter through the push-off distance: the power limits differ by 35 % and
  the force limits by 52 %. In every case the power limit is the smallest, so it sets
  the leap, and the leaps differ by 35 %.
- Body mass cancels (muscle is a fixed share of it): the leaps are the same at each
  animal's real mass and with every leg on a 2.76 kg body. The lemur's leg scaled from
  half to twice its length gives 0.45 to 1.01 m (`results/bone_comparison.png`).
- What the model sees of the bones is the total leg length only. The proportions
  L1 : L2 : L3 are reported but change no number: no joint moment arms, muscle
  attachments or tendons are modelled.
- These are not predictions for the species and do not rank them. A real bushbaby leaps
  far beyond 0.44 m: it has more leg muscle than the shared value and is reported to
  use a tendon spring, which beats the direct power limit.
- The loris figure (0.45 m) is what its leg length would allow with the shared muscle,
  not a leap the animal makes: lorises are published as "never seen to leap"
  (`results/published_leaps.csv`, row LTAR).
- The headline of about 1.5 m for the lemur is the energy limit in this table (1.47 m).
  The 0.68 m here is lower because this section adds the power limit with no tendon
  spring; the two figures answer different questions.
- The 250 to 400 W/kg is a secondary-source summary (the original papers were not
  opened). The muscle work is per kg of all hind-limb muscle while the pooled fractions
  count extensors only (inherited from Model C).
- Sensitivity, not used: which limit binds depends on the force figure. With the 3 body
  weights of the lab running jumps (left out: those jumps were not maximal) the force
  limit would be 0.40 m for the bushbaby leg and 0.41 m for the loris leg, below their
  power limits, and 0.83 m for the lemur leg, above its power limit.

On the page the same numbers are in the section "Same muscle, different bones" of the
Simulator tab, with a "real body mass / same body mass" toggle; uploaded animals appear
in the same table.

### Leg segments (`results/segment_lengths.csv`)

| Code | L1 (mm) | L2 (mm) | L3 (mm) | L (m) | L / m^(1/3) (m/kg^(1/3)) | L1 / L2 | Largest round difference |
|------|---------|---------|---------|-------|--------------------------|---------|--------------------------|
| GMOH | 58.09 | 54.65 | 31.28 | 0.1440 | 0.2600 | 1.063 | 3.62% |
| LCAT | 124.86 | 125.54 | 46.56 | 0.2970 | 0.2117 | 0.995 | 4.25% |
| LTAR | 65.08 | 64.64 | 18.48 | 0.1482 | 0.2665 | 1.007 | 4.65% |
| HGG | not measured | | | | | | |
| MMUR | not measured | | | | | | |

L1 and L2 are joint-centre distances (hip centre to knee, knee to ankle), not whole-bone
lengths, so they come out a little shorter than a femur or tibia measured end to end.

Against published whole-bone lengths (`results/landmark_checks.md`):

| Code | L1 / published femur | L2 / published tibia | Published sample |
|------|----------------------|----------------------|------------------|
| GMOH | 0.925 | 0.950 | species means, n not given (Dagosto et al. 1999) |
| LCAT | 0.863 | 0.914 | means of 10 and 11 animals, radiographs (Makungu et al. 2014) |
| LTAR | 1.005 | 1.026 | one specimen measured in 1867 (Mivart 1867, read in the Paleobiology Database) |

- GMOH is a little below the published means, as expected for joint-centre distances.
- LCAT is below the published minimum for both bones (L1 is 0.891 of the minimum femur,
  L2 is 0.947 of the minimum tibia). A separate image-based estimate put the whole LCAT
  femur at about 133 mm and tibia at about 131 mm, so roughly 8 mm of the 20 mm femur gap
  is the joint-centre definition. The rest means a smaller animal or a slightly low voxel
  scale. This is not resolved.
- LTAR is slightly above the one published specimen. With a single specimen of unknown sex
  and mass this says only that the lengths are of the right size.

### Model predictions (`results/species_comparison.csv`), c = 0.40 (ASSUMPTION)

| Code | Model | Pushoff d (m) | k (body weights) | Best angle (deg) | Takeoff speed (m/s) | Max range (m) | Max vertical rise (m) |
|------|-------|---------------|------------------|------------------|---------------------|---------------|-----------------------|
| GMOH | A | 0.0864 | 27.04 | 44.61 | 6.68 | 4.55 | 2.25 |
| GMOH | B | 0.0864 | 27.04 | 44.61 | 6.68 | 4.55 | 2.25 |
| LCAT | A | 0.1782 | 27.04 | 44.61 | 9.59 | 9.38 | 4.64 |
| LCAT | B | 0.1782 | 10.68 | 43.97 | 5.91 | 3.56 | 1.72 |
| LTAR | A | 0.0889 | 27.04 | 44.61 | 6.78 | 4.68 | 2.32 |
| LTAR | B | 0.0889 | 26.93 | 44.61 | 6.76 | 4.66 | 2.31 |
| HGG, MMUR | A, B | not measured | | | | | |

Takeoff speed is at the best angle for a level landing. Vertical rise is for a straight-up
jump.

![Predicted leap paths for both models](results/leaps.png)

### Published values (`results/published_leaps.csv`, all read on 2026-12-13)

| Code | Published value | What kind of number | Source |
|------|-----------------|---------------------|--------|
| GMOH | 2.5 m | Leap distance, "up to and sometimes greater than". For lesser bushbabies (genus *Galago*) in general, not *Galago moholi*. Direction not stated. | Gron KJ. 2008. Primate Factsheet: Lesser bushbaby (*Galago*). Primate Info Net (secondary source). https://primate.wisc.edu/primate-info-net/pin-factsheets/pin-factsheet-lesser-bushbaby/ |
| HGG | no published value found | | |
| LCAT | 0.5-2 m | Horizontal distances of running jumps set in a lab experiment. A task range, not a maximum. *Lemur catta* (n=3) and *Eulemur fulvus* (n=3) together. | Franz TM, Demes B, Carlson KJ. The kinetics of leaping in strepsirrhine primates. SICB meeting abstract. https://sicb.org/?p=34611 |
| MMUR | 0.33 m (+/- 0.04) | Maximal airborne performance in a lab leap to a nest, five males. Direction not stated. | Legreneur P et al. 2010. J Exp Biol 213:1320-1327. Abstract read on Europe PMC. https://europepmc.org/article/MED/20348344 |
| LTAR | no published value found | Qualitative only: "members of the subfamily Lorisinae are never seen to leap". | Sellers WI. 1996. Folia Primatol 67:1-14. Abstract read on Europe PMC. https://europepmc.org/article/MED/8990515 |

Caveats: none of these is a measured maximum for the scanned species. They are different
kinds of number, so they are not directly comparable with each other. The model is a
standing leap and the LCAT figure is for running jumps. The LTAR entry is a statement that
the animal does not leap, not a distance.

### Ranking

Rank order by predicted maximum range:

- Model A: LCAT 9.38 m > LTAR 4.68 m > GMOH 4.55 m.
- Model B: LTAR 4.66 m > GMOH 4.55 m > LCAT 3.56 m.
- Published picture: GMOH (2.5 m, genus-level) at or above LCAT (0.5-2 m lab running
  jumps), and both above LTAR (never seen to leap).

With three modelled species there are three pairwise comparisons. Model A gets one right
(LCAT above LTAR). Model B gets one right (GMOH above LCAT). Both put the loris ahead of
the bushbaby. So neither model is closer to the published picture. The published side is
weak: one figure is for a genus, one is a task range pooled over two species, and one is
not a number.

### Where each model is clearly wrong

- Both models (LTAR): a predicted leap of 4.68 m (A) or 4.66 m (B) for an animal that
  published work says does not leap. See "The loris" below.
- Both models: `k_anchor` is about 27 body weights as a mean force over the pushoff.
  Published peak takeoff forces are 6 to 12 body weights (Demes et al. 1999). A mean
  cannot be above the peak, so a constant force over a 0.086 m pushoff is not how a
  bushbaby reaches 2.25 m.
- Both models: for lemur running jumps the SICB abstract says "Vertical peak forces do not
  exceed 3 times weight force". Model B's mean of 10.68 body weights for LCAT is high
  against that too.
- Both models (GMOH): the predicted 4.55 m range is about 1.8 times the published 2.5 m
  figure. The force was fitted to a record jump, so predictions are ceilings.
- Model A (LCAT): a 9.38 m range and a 4.64 m vertical rise for a 2.76 kg lemur are not
  physically believable.
- Model B (LCAT): 3.56 m and 1.72 m are plausible in size but cannot be checked, because
  the only published figure found is not a maximum.
- Model B (LTAR): size scaling does not help, because the loris weighs almost the same as
  the bushbaby (0.172 against 0.170 kg) and so gets almost the same force (k 26.93).

### Experiments (`results/experiments.md`)

**1. Swap.** Giving the loris the bushbaby's leg proportions makes almost no difference:
the real loris is predicted to leap 4.68 m (Model A) or 4.66 m (Model B), and the
hypothetical animal with the loris's mass (0.172 kg) and the bushbaby's proportions 4.57 m
(A) or 4.55 m (B), so in this model the loris already has a bushbaby-like leg and
proportions are not what keeps it from leaping.

![Experiment 1: swap](results/exp1_swap.png)

**2. Sensitivity to c.** Changing c from 0.30 to 0.50 never changes the rank order of the
three measured species under either model (Model A always gives LCAT > LTAR > GMOH, Model B
always gives LTAR > GMOH > LCAT), and each predicted range moves by about 1% at most,
because the force is re-fitted to the same 2.25 m jump at every c. Model B's k for LCAT is
9.21, 9.89, 10.68, 11.61 and 12.73 body weights across the sweep, so it goes above 12 at
c = 0.50.

![Experiment 2: sensitivity to c](results/exp2_sensitivity.png)

**3. Relative leg length against range.** The two small animals have nearly the same
relative leg length (GMOH 0.260, LTAR 0.266 m/kg^(1/3)) and nearly the same predicted
range, while LCAT, with the shortest relative leg (0.212), is predicted to leap farthest
under Model A (9.38 m) and least far under Model B (3.56 m), so the picture depends on the
force rule. Three points cannot show a trend, and none is drawn.

![Experiment 3: relative leg length against predicted range](results/exp3_scatter.png)

### Animation

`results/leaps.gif` (top of this page) shows one predicted maximum leap for each measured
species (GMOH, LCAT, LTAR) under Model B, on shared axes and a shared clock, at about half
speed. HGG and MMUR were not measured and are not drawn. The static figure
`results/leaps.png` shows both models.

### The loris

*Loris tardigradus* was measured and modelled, so the expected talking point is
**demonstrated**: the model lets the loris leap although the animal does not.

| | Model A | Model B | Published |
|---|---------|---------|-----------|
| LTAR predicted max range | 4.68 m | 4.66 m | "members of the subfamily Lorisinae are never seen to leap" (Sellers 1996) |
| LTAR predicted max vertical rise | 2.32 m | 2.31 m | same |

Both predictions are slightly above the bushbaby's (4.55 m range, 2.25 m rise). The loris
leg is a little longer than the bushbaby's (148.2 against 144.0 mm) at almost the same
mass (0.172 against 0.170 kg), and those two numbers are all the model sees.

A bones-only model misses the reason a loris does not leap because it knows nothing about:

- how much muscle the hind limb carries, or its fibre type;
- elastic energy stored in tendons;
- the joint postures the animal can use;
- grasping feet and climbing behaviour.

## Limits

- One animal per species.
- Only three of the five species were measured. HGG and MMUR need different scans.
- Scans are cadavers. Bones only, no muscle data.
- c = 0.40 is assumed, and k rests on one record from a related species.
- No drag, no branch movement, no arm swing or tail.
- Landmarks were placed by an AI model from CT projections and re-examined by a separate AI check on thin-slab images. No human has checked them, and they were not placed by hand in 3D Slicer.
  For LTAR the placement used slices of a stained scan, not projections.
  The user was given the overlay image paths at a review stop but did not review them.
- The two landmark rounds are both AI placements. Their agreement measures repeatability,
  not accuracy.
- L1 and L2 are joint-centre distances, not whole-bone lengths.
- The LCAT leg measures short against published bone lengths: L1 is 0.863 of the published
  mean femur and L2 is 0.914 of the mean tibia, both below the published minimum. About
  8 mm of the 20 mm femur gap is the joint-centre definition (image-based estimate); the
  rest means a smaller animal or a slightly low voxel scale, and is not resolved.
- LTAR: the ankle and mt4 are the least certain points (the builders rated them medium or
  lower confidence on the stained scan), and the two rounds differ by 4.65% on L3, close to
  the 5% limit.
- Hind-limb identity: a separate AI image check confirmed that the GMOH and LCAT landmarks
  are on hind limbs (pelvis, patella, fibula and calcaneus seen).
- LTAR independent check (a separate AI check on images of the stained scan, 2026-12-13;
  details in `results/landmark_checks.md`, Part E): pass with caveats, so LTAR counts as
  measured. The check traced the limb as one connected chain: a spherical femoral head in a
  deep socket at the tail end of the trunk, a single-bone thigh, a shank with one dominant
  bone and a much thinner second bone, then a heel, tarsus and five rays with a divergent
  hallux. It is a hind limb, separate from the forelimb. Both rounds put the hip at the
  centre of the femoral head (within 0.3 mm), the knee on the band between the femoral
  condyle and the tibial plateau (about 0.5 mm uncertainty) and the ankle on the distal face
  of the tibia (about 0.5 mm uncertainty); the second joint line that round 2 saw lies
  between tarsal bones, and neither round used it. Both rounds put mt4 on the fourth ray
  counted from the hallux. Round 1 is near the centre of the metatarsal head and round 2 is
  about 0.9 mm proximal, at the head/neck; that is the whole of the L3 difference. A wrong
  ray would change L3 by 0.3 mm or less, and the total mt4 uncertainty is at most about
  1.6 mm, roughly 1% of leg length. Between rounds the points moved 0.15 mm (hip), 0.44 mm
  (knee), 0.55 mm (ankle) and 0.88 mm (mt4).
  Caveats: the L3 agreement has a thin margin (4.65% against the 5% limit); no patella or
  fibular head was positively identified and the acetabular bone is not crisp; the scan
  manifest says "reverse chirality", so "left" in the scan may be the animal's right, which
  does not affect lengths; and the joint-centre L1 and L2 imply whole bones roughly 3 to 5%
  longer than the single 1867 museum specimen, which is unexplained (individual size, voxel
  scale, or that specimen's species identity).
  The check suggested optionally re-placing round 2's mt4 to widen the margin. This was NOT
  done: moving a point to improve agreement after seeing both rounds would be tuning.
- The published leap values are not species-specific maxima.
- The c sweep is flat by construction, because the force is re-calibrated at each c. With
  the force frozen at its c = 0.40 value, ranges would scale with 1 - c and the ranking
  would still not change.

## Credits

- Zehr SM et al. 2014. Scientific Data 1:140019. Data from Dryad, doi:10.5061/dryad.fj974,
  February 2019 release.
- Yapuncich GS et al. 2019. PLoS ONE 14(11):e0219411. Scans, by DOI:
  - GMOH, DLC 3185: https://doi.org/10.17602/M2/M16940
  - HGG, DLC 1353: https://doi.org/10.17602/M2/M35407
  - LCAT, DLC 6848: https://doi.org/10.17602/M2/M20293
  - MMUR, DLC 7019: https://doi.org/10.17602/M2/M20937
  - LTAR, DLC 1902: https://doi.org/10.17602/M2/M39783
- Aerts P. 1998. Phil Trans R Soc B 353:1607-1620.
- Hall-Craggs 1965, as cited in Aerts 1998 (the original was not opened).
- Demes B, Fleagle JG, Jungers WL. 1999. J Hum Evol 37:279-292.
- Published bone lengths (rows, quotes and URLs in `results/landmark_checks.md`):
  - Dagosto M, Gebo DL, Beard KC. 1999. Ann Carnegie Mus 68(3):175-211 (*Galago moholi*).
  - Makungu M et al. 2014. Anat Histol Embryol 43(3):190-202. doi:10.1111/ahe.12061
    (*Lemur catta*).
  - Mivart St G. 1867. On the appendicular skeleton of primates. Phil Trans R Soc Lond
    157:299-429, as entered in the Paleobiology Database (the paper itself was not opened).
    https://paleobiodb.org/data1.2/specs/measurements.txt?base_name=Loris%20tardigradus
- Published leap values (full rows and quotes in `results/published_leaps.csv`):
  - Gron KJ. 2008. Primate Factsheet: Lesser bushbaby (*Galago*). Primate Info Net,
    Wisconsin National Primate Research Center.
    https://primate.wisc.edu/primate-info-net/pin-factsheets/pin-factsheet-lesser-bushbaby/
  - Franz TM, Demes B, Carlson KJ. The kinetics of leaping in strepsirrhine primates.
    Society for Integrative and Comparative Biology meeting abstract.
    https://sicb.org/?p=34611
  - Legreneur P et al. 2010. Hindlimb interarticular coordinations in *Microcebus murinus*
    in maximal leaping. J Exp Biol 213:1320-1327. doi:10.1242/jeb.041079.
    https://europepmc.org/article/MED/20348344
  - Sellers WI. 1996. A biomechanical investigation into the absence of leaping in the
    locomotor repertoire of the slender loris (*Loris tardigradus*). Folia Primatol
    67:1-14. doi:10.1159/000157202. https://europepmc.org/article/MED/8990515
- Terms: the CT scans were provided by the Duke Lemur Center, Duke University, and
  downloaded from MorphoSource under the MorphoSource Standard Usage Agreement (commercial
  use prohibited, no re-deposit in another public repository). They are not redistributed
  here. The overlay figures and landmark coordinates are derived from them and carry the
  same acknowledgement; do not use them commercially. The DLC weight data are CC0 1.0
  (Dryad record for doi:10.5061/dryad.fj974) and are included in `data/dlc/`. This
  repository has no licence file of its own. Details: `data/README.md`.

## Simulator

A local page that animates the leap and runs the model on your own animals. Since M9 its
headline is the estimated maximum leap (Model C) with its low-high range, the bushbaby
check and the flags (borrowed muscle share, estimate not measurement). The animation
plays the central estimate with a faint band from the low to the high landing point.
Models A and B and the force-limited leap are under "Earlier hypotheses that failed, and
why"; beside a maximum estimate the force-limited leap is drawn as a landing mark only.
An uploaded table may carry two optional columns, `muscle_fraction` and `taxon_group`
(see `EXTRA_ADDITIONS.md`, section H); without them a borrowed muscle share is used and
flagged.

```
python -m leapsim.app
```

It prints an address like `http://127.0.0.1:8765/` and opens it in the browser. Options:
`--port N` (0 picks a free port) and `--no-browser`. Stop it with Ctrl+C. The server
listens on this computer only (127.0.0.1), needs no internet and no extra packages, and
does not save what you upload.

What the page does:

- Draws the same filled lemur as the video. Python sends the polygon list of every key pose
  (`leapsim.lemur`); the page paints that list and blends two neighbouring poses in a
  straight line so playback is smooth. Python stores as many poses as that blend needs (see
  the measured figures below). The page works out no pose and no number of its own.
- Three views: "Close-up" (the estimated maximum leap of one animal, or its force-limited
  leap when no estimate can be made), "All models" (the maximum estimate beside Models A
  and B, same scale, same clock, with the force-limited leap as an open landing mark) and "Yours vs the lemur"
  (your animal and the reference lemur in two lanes, one above the other, on one scale and
  one clock, so neither hides the other).
- Distances are measured at the hip: from the hip at take-off to the hip at landing. The
  landing mark says "hip travelled". The feet and hands touch down ahead of that mark.
- Player: Play/Pause, Restart, one frame back or forward, a slider to drag to any moment,
  speed 0.1x, 0.25x or 1x. Keys: Space plays or pauses, the left and right arrows step one
  frame (ten with Shift), Home goes to the start. The push-off is shown in slow motion. In
  the close-up and in "Yours vs the lemur" the flight is slowed 2 times as well and the clip
  ends when those animals have landed; "All models" shows the flight in real time on
  one clock. The tag at the top left of the picture always says which. With "reduce motion" set in the system the page
  does not start playing by itself.
- "Record video" records the picture as it plays once and downloads a `.mp4` or `.webm`
  (whichever the browser can make). Where the browser cannot record, the button says so,
  and the link next to it downloads the video that Python rendered instead: the reference
  `.mp4` or GIF, or a GIF with your animal made on request.
- Takes a table of your animals (file picker or drag and drop; CSV, or Excel `.xlsx` with
  the optional extra below), or one animal typed into a form. It returns a sortable results
  table with units in the headings, a bar chart of leap distance with the published lab
  range, and a results CSV to download. "Play" on a row shows that animal beside the lemur.
  A problem in the table is listed with its row and column.
- Has a slider for the crouch fraction c (0.30 to 0.50); moving it recalculates everything.
- Light and dark theme (button at the top right).
- The table format is in `EXTRA_ADDITIONS.md`, section H. A template with the three measured
  animals is on the page and in `src/leapsim/web/template.csv`.

**The "Bones and inputs" tab.** A second tab on the same page shows what Models A and B
were built from. For each measured animal it shows the two CT overlay pictures from
`results/landmark_review/` (whole animal and leg close-up; click one to enlarge it, Esc
closes), a leg diagram drawn to scale, the table of L1, L2, L3, leg length, adult mass and
relative leg length, and the two landmark rounds with their difference and the 5 % rule.
Below that, a Model A / Model B switch walks through the numbers that model uses for the
chosen animal, in order: leg length, crouch fraction, push-off distance, force, best angle,
take-off speed, leap distance and straight-up rise. Each number is marked measured, assumed
or computed and names its source. The tab also lists what the models do not use (muscle,
tendon, behaviour) and shows the animals with no measured leg as grey cards with the reason.
The landmark points were placed by an AI model and no human has checked them; the tab says
so beside every picture. Each picture is shown with its citation and usage terms, read from
`results/landmark_review/README.md` and `data/README.md` (Duke Lemur Center scans from
MorphoSource; no commercial use without the Duke Lemur Center's approval). The pictures are
served from `results/landmark_review/` as they are and are not packed into the Python
package. The numbers come from `GET /api/inputs` (`leapsim.bones`) and equal
`results/segment_lengths.csv` and `results/species_comparison.csv`; the pictures come from
`GET /api/bones/<animal>/<kind>`, which serves those six files and nothing else. A link
such as `http://127.0.0.1:8765/?tab=bones&animal=LCAT_6848&model=B` opens the tab directly.

Optional extras (neither is needed for the page or for `run_all`):

```
pip install -e '.[excel]'
pip install -e '.[video]'
```

Run them in this folder. The package is not on PyPI and reads its tables from `results/`
here, so the forms `pip install 'leapsim[excel]'` or `'leapsim[video]'` from somewhere else
do not work.

`excel` adds `openpyxl`, so `.xlsx` tables can be read; without it the page offers CSV only
and an `.xlsx` upload is answered with "openpyxl is not installed; save the sheet as CSV".
`video` adds `imageio-ffmpeg` for the `.mp4` (see below).

The same analysis without the page:

```
python -m leapsim.analyze my_animals.csv --out my_results
```

This writes `my_results/leap_results.csv` and `my_results/leap_comparison.gif`.

`run_all` also writes `results/leap_simulator.gif` (the reference comparison as a video)
and `results/leap_simulator_table.csv` (the template run through the same analysis). With
the optional extra `video` it also writes `results/leap_simulator.mp4` (H.264, plays in
QuickTime and in browsers):

```
pip install -e '.[video]'
```

That installs `imageio-ffmpeg`, which carries its own `ffmpeg` program. Without it only the
GIF is written and `run_all` says the `.mp4` was skipped; an `ffmpeg` that happens to be on
the computer is not used, so a plain install leaves the committed `.mp4` alone. The `.mp4`
holds the same frames as the GIF; its bytes depend on the `ffmpeg` build, so it is not
compared byte for byte, and with the extra installed `run_all` may show it as changed in
`git status`.

The video shows all three leaps on one clock: slow motion until the last animal has taken
off (the factor is printed on screen), then real time, at 30 frames per second. Its
close-up panel shares that clock, so the force-limited lemur lands early and then waits;
the page's own close-up view does not have that wait.

![Reference lemur: the maximum estimate beside Models A and B](results/leap_simulator.gif)

### The reference lemur

Numbers from the `REFERENCE LCAT_6848` row of `results/leap_simulator_table.csv`, c = 0.40:

| Case | Mean push force (body weights) | Best angle (deg) | Take-off speed (m/s) | Leap (m) | Straight-up jump (m) |
|------|-------------------------------:|-----------------:|---------------------:|---------:|---------------------:|
| Force-limited | 3.0 | 40.4 | 2.87 | 0.83 | 0.36 |
| Model B | 10.7 | 44.0 | 5.91 | 3.56 | 1.72 |
| Model A | 27.0 | 44.6 | 9.59 | 9.38 | 4.64 |

The published lab distances for this species group are 0.5 to 2 m
(`results/published_leaps.csv`, LCAT row). The force-limited 0.83 m is inside that range;
Models A and B are far outside it.

### Read this before trusting the simulator

- The reference lemur is ONE measured animal (LCAT_6848, *Lemur catta*), not a population
  average. It is the only true lemur measured here; the other two are a bushbaby and a loris.
- "Force-limited" is an ASSUMPTION, not a measurement. The source sentence, in the notes
  column of `results/published_leaps.csv`, is "Vertical peak forces do not exceed 3 times
  weight force". It is a VERTICAL PEAK force for RUNNING jumps, pooled over *Lemur catta*
  and *Eulemur fulvus* (n=3 each). The simulator uses it as the MEAN force along the
  take-off direction of a STANDING leap. Treat the result as an upper-bound style
  illustration for those lab jumps only (a mean force cannot be larger than the peak
  force, if the published value is a whole-body force). It is not a limit on what the
  animal can do.
- What the abstract does not settle: it analyses take-off AND landing forces and compares
  fore and hind limbs, and it does not say whether "3 times weight force" is for the whole
  body or for one pair of limbs. This project reads it as a whole-body force.
- That force was seen in what this project takes to be submaximal lab jumps. "Submaximal"
  is an inference from running jumps of 0.5 to 2 m onto a raised platform; the abstract does
  not use the word. It is NOT the animal's maximum force, and real ring-tailed lemurs can
  leap farther than the force-limited distance. The label on the page says "lab-jump force,
  not a maximum".
- The published 0.5 to 2 m are the jump distances of that lab setup, not maximum leaps.
- The model uses leg length and body mass only. Models A and B rest on the bushbaby
  calibration of 27 body weights of mean force, which is not believable (see Limits).
- The leg lengths of the measured animals come from landmarks no human has checked.
- The animal in the video is an illustration. Only the hip path, the planted toe and the
  three leg lengths come from the model. The body, arms, head, tail, far-side limbs and the
  way the leg folds are drawn for clarity and change no number (`leapsim.lemur`, constants
  marked ILLUSTRATION ONLY). They are keyframed drawing rules, not dynamics.
- The model moves the HIP: exactly d = L(1 - c) in a straight line along the take-off
  angle, with the toe planted and the leg straight at take-off. In the drawing the hip does
  not start c leg lengths from the toe, because a knee needs room in front of the hip: for
  the reference lemur it starts about 0.55 leg lengths away, not 0.40. The video says so
  in one sentence. d and every number are unchanged.
- The crouch is a half-squat (hip about half a leg length high). With the toe fixed, a
  straight leg at take-off and a straight hip path of length d, a deeper crouch does not
  exist.
- The straight leg at take-off is about 28 degrees steeper than the take-off direction.
- The knee straightens fast at the very end of the push, because the leg reaches full
  length while the hip is still accelerating. Positions are continuous.
- After the landing instant the animal settles back into a crouch. That part is
  illustration only: landing forces are not modelled, and the landing mark and every number
  stay at the model's landing instant.
- Odd leg proportions that cannot be posed like an animal are still drawn, in a simpler
  pose that is labelled on screen, and the label says which rule is given up. "Simplified
  drawing" gives up the animal-like joint-angle range (and says so when the knee does not
  sit in front of the hip); "diagram only" also gives up the planted toe. Both keep the
  three leg lengths, the hip path and nothing under the ground. A leg is drawn as
  "anatomical" only when its crouched knee is in front of and below the hip; a foot longer
  than roughly a third of the leg cannot do that and gets the simplified drawing. Their
  numbers are the same model numbers.
- The page blends two neighbouring key poses in a straight line, so a frame between two
  stored poses is not a pose Python computed. Measured by the tests for the reference lemur
  and the three template animals: half-way between two stored poses no drawn point is more
  than 0.002 leg lengths from the exact pose in the close-up animal (0.005 for the small
  Model A and B animals), and a leg part is drawn at most 0.75 % short (1.5 % for the small
  ones). The stored poses, the hip path at those poses and every number are exact. The GIF
  and the MP4 do not blend: every frame is computed.
- The toes swing from flat to in line with the foot within the first 5 % of a leg length of
  height after take-off. In the fast Model A and B leaps that takes a few milliseconds.
- The page has been looked at in a headless Chrome only (screenshots and a scripted run of
  the controls, including one recording). Nobody has used it by hand in Safari or Firefox.
- `.xlsx` upload is tested with a workbook written by `openpyxl` itself, not with a file
  saved by Excel. The page offers `.xlsx` only when `openpyxl` is installed.
- The force sentence was re-read on its source page on 2026-12-14
  (https://sicb.org/?p=34611, which leads to the abstract "The kinetics of leaping in
  strepsirrhine primates", Franz, Demes, Carlson). The page contains, word for word,
  "Vertical peak forces do not exceed 3 times weight force" and "Lemur catta (n=3) and
  Eulemur fulvus (n=3), performing running jumps of 0.5 – 2 m distances", with a force plate
  at ground level and a raised platform of 0.5 m. This was read by programs (the builder
  and two independent checks), not by a person. The page still gives no year.
- The page draws only. Every number, joint position and polygon is computed in Python
  (`leapsim.takeoff`, `leapsim.flight`, `leapsim.kinematics`, `leapsim.lemur`).

## How to run

```
python -m venv .venv
source .venv/bin/activate
pip install -e .
python -m leapsim.run_all
pytest
python -m leapsim.app
```

The last line starts the simulator page (see Simulator above); it runs until Ctrl+C.

`run_all` prints one line per file it writes and ends with a summary.

A step-by-step guide for a newcomer, including the scans and re-doing the landmarks, is in
`EXTRA_ADDITIONS.md`.

- Regenerated on any clone: `results/segment_lengths.csv`, from the committed
  `data/landmarks/` files and `data/dlc/` weight file. If those files are missing, the
  committed CSV is used and `run_all` says so.
- Also regenerated on any clone: `results/species_comparison.csv`,
  `results/published_leaps.csv`, the three experiment tables and figures
  (`results/exp1_swap`, `exp2_sensitivity`, `exp3_scatter`, `.csv` and `.png`),
  `results/leaps.gif`, `results/leaps.png`, `results/leap_simulator.gif` and
  `results/leap_simulator_table.csv`, `results/maxleap.csv`, `results/maxleap.md`,
  `results/bone_comparison.csv`, `.png` and `.md` (and `results/leap_simulator.mp4`, only with the
  optional extra `video`). All of these are built from
  `results/segment_lengths.csv`.
- Needs the CT scans in `data/scans/`: only placing landmarks again and re-rendering the
  overlay images in `results/landmark_review/` (`scripts/lm_tool.py`). `run_all` never
  reads the scans. Everything else runs without them.
- On a clone without the scans, 5 tests are skipped: the ones that read the voxel size
  from each scan's `media-manifest-*.csv`, which arrives with the scan download. Without the
  optional extras more tests are skipped: 2 that write a real `.mp4` (extra `video`) and the
  tests that build a real `.xlsx` workbook (extra `excel`). `pytest -rs` lists each reason.
- No step uses the network.

### Getting the CT scans

The scans are open-access media on MorphoSource, but a download needs a free MorphoSource
account and acceptance of the usage agreement for each file. Download each "Full Body
[CTImageSeries] [Etc]" media file (a zipped TIFF stack), and unpack it so that the layout
is as below. Put the `media-manifest-*.csv` that comes with the download next to the
stack folder (exactly one manifest CSV per scan folder).

```
data/scans/<folder>/media-manifest-<something>.csv
data/scans/<folder>/Media <media ID> - Full Body CTImageSeries Etc/<slices>.tif
```

| Folder | Specimen | Media ID | DOI | TIFF slices | Size (GB) |
|--------|----------|----------|-----|-------------|-----------|
| `GMOH_3185` | dlc:3185m, *Galago moholi* | 000016940 | https://doi.org/10.17602/M2/M16940 | 4967 | 11.7 |
| `HGG_1353` | dlc:1353f, *Hapalemur griseus* | 000035407 | https://doi.org/10.17602/M2/M35407 | 1997 | 3.9 |
| `LCAT_6848` | dlc:6848m, *Lemur catta* | 000020293 | https://doi.org/10.17602/M2/M20293 | 2680 | 3.7 |
| `LTAR_1902` | dlc:1902f, *Loris tardigradus* | 000039783 | https://doi.org/10.17602/M2/M39783 | 1941 | 0.9 |
| `MMUR_7019` | dlc:7019m, *Microcebus murinus* | 000020937 | https://doi.org/10.17602/M2/M20937 | 633 | 0.7 |

Slice counts and sizes are those of the files used here (about 20.9 GB unpacked in all).
HGG and MMUR are partial scans and were not measured (see Data above).
