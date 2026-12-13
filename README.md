# Lemur Leap Simulator

A small physics model that asks how far a primate could leap if only its leg length and
body mass mattered. Leg lengths come from CT scans. Body masses come from Duke Lemur
Center weight records.

![Animation of the predicted maximum leap for the two measured species](results/leaps.gif)

## Question

How much of the difference in leaping ability between primate species is explained by leg
length and body mass alone?

**Short answer.** This build cannot answer the question for the five planned species. It
measured two of them (the bushbaby *Galago moholi* and the ring-tailed lemur *Lemur catta*).
For those two, leg length and mass alone give the wrong order unless the pushoff force is
also scaled down with body size, and even then the forces the model needs are far above
published values.

## Data

None of the data files are in this repository. The scans are licensed CC BY-NC and are
not redistributed. Everything under `data/` stays on the local machine.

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
| LTAR | *Loris tardigradus* | slow climber | 1902 | 0.172 | 0.06909 | https://doi.org/10.17602/M2/M39783 | no |

Three scans could not be used:

- HGG: only an upper-body stack is on disk. The tibiae are cut off at the last slice, so
  there is no ankle or foot.
- MMUR: the stack on disk is a 22 mm partial slab with no hind limb.
- LTAR: a contrast-stained soft-tissue scan. Bone could not be separated from soft tissue.

No leg length was borrowed, scaled or estimated for these three. They have empty rows in
every table and no model result.

## Method

### Leg lengths

Four points were marked on one hind leg: hip (centre of the femoral head), knee, ankle and
mt4 (far end of the fourth metatarsal). They give three segments: L1 = hip to knee,
L2 = knee to ankle, L3 = ankle to mt4. Leg length is L = L1 + L2 + L3.

Landmarks were placed by an AI model from CT projections and re-examined by a separate AI check on thin-slab images. No human has checked them, and they were not placed by hand in 3D Slicer.

- The CT stacks were loaded downsampled, thresholded to bone, and viewed as projections
  with mm tick marks.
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

The overlay images used for the review are produced locally in `results/landmark_review/`
and are not in the repository.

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

Every number below comes from the CSV files in `results/`.

### Leg segments (`results/segment_lengths.csv`)

| Code | L1 (mm) | L2 (mm) | L3 (mm) | L (m) | L / m^(1/3) (m/kg^(1/3)) | L1 / L2 | Largest round difference |
|------|---------|---------|---------|-------|--------------------------|---------|--------------------------|
| GMOH | 58.09 | 54.65 | 31.28 | 0.1440 | 0.2600 | 1.063 | 3.62% |
| LCAT | 124.86 | 125.54 | 46.56 | 0.2970 | 0.2117 | 0.995 | 4.25% |
| HGG | not measured | | | | | | |
| MMUR | not measured | | | | | | |
| LTAR | not measured | | | | | | |

### Model predictions (`results/species_comparison.csv`), c = 0.40 (ASSUMPTION)

| Code | Model | Pushoff d (m) | k (body weights) | Best angle (deg) | Takeoff speed (m/s) | Max range (m) | Max vertical rise (m) |
|------|-------|---------------|------------------|------------------|---------------------|---------------|-----------------------|
| GMOH | A | 0.0864 | 27.04 | 44.61 | 6.68 | 4.55 | 2.25 |
| GMOH | B | 0.0864 | 27.04 | 44.61 | 6.68 | 4.55 | 2.25 |
| LCAT | A | 0.1782 | 27.04 | 44.61 | 9.59 | 9.38 | 4.64 |
| LCAT | B | 0.1782 | 10.68 | 43.97 | 5.91 | 3.56 | 1.72 |
| HGG, MMUR, LTAR | A, B | not measured | | | | | |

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
standing leap and the LCAT figure is for running jumps.

### Ranking

With two modelled species there is exactly one pairwise comparison. The published figures
put the bushbaby at or above the ring-tailed lemur. Model B agrees (GMOH 4.55 m, LCAT
3.56 m). Model A reverses it (LCAT 9.38 m, GMOH 4.55 m). One comparison is weak evidence.

### Where each model is clearly wrong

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

### Experiments (`results/experiments.md`)

**1. Swap.** A hypothetical animal with the loris's body mass (0.172 kg) and the bushbaby's
leg proportions gets a 0.1446 m leg and a predicted maximum range of 4.57 m (Model A) or
4.55 m (Model B), practically the same as the bushbaby's 4.55 m because the two animals
weigh almost the same, and this cannot be compared with the real loris, whose leg was not
measured.

![Experiment 1: swap](results/exp1_swap.png)

**2. Sensitivity to c.** Changing c from 0.30 to 0.50 never changes the order of the two
measured species under either model (Model A always puts LCAT first, Model B always puts
GMOH first), and each predicted range moves by about 1% at most, because the force is
re-fitted to the same 2.25 m jump at every c. Model B's k for LCAT is 9.21, 9.89, 10.68,
11.61 and 12.73 body weights across the sweep, so it goes above 12 at c = 0.50.

![Experiment 2: sensitivity to c](results/exp2_sensitivity.png)

**3. Relative leg length against range.** LCAT has the shorter relative leg length (0.212
against 0.260 m/kg^(1/3) for GMOH) and is predicted to leap farther than GMOH under Model A
(9.38 m against 4.55 m) but less far under Model B (3.56 m against 4.55 m), so the picture
depends on the force rule, and two points cannot show how much of leaping ability leg
length explains.

![Experiment 3: relative leg length against predicted range](results/exp3_scatter.png)

### Animation

`results/leaps.gif` (top of this page) shows one predicted maximum leap for each measured
species under Model B, on shared axes and a shared clock, at about half speed. HGG, MMUR
and LTAR were not measured and are not drawn.

### The loris

*Loris tardigradus* was not modelled. Its scan could not be landmarked, so it has no leg
length and no predicted leap. The expected talking point, that the model lets a loris leap
although the animal does not, is therefore **not demonstrated** here.

What can be said without a number: a bones-only model of this kind gives any animal with
legs a positive pushoff distance and a positive range. It knows nothing about how much
muscle the hind limb carries, about elastic energy stored in tendons, about the joint
postures the animal can use, or about behaviour. So it would miss the reason a loris does
not leap.

## Limits

- One animal per species.
- Only two of the five species were measured.
- Scans are cadavers. Bones only, no muscle data.
- c = 0.40 is assumed, and k rests on one record from a related species.
- No drag, no branch movement, no arm swing or tail.
- Landmarks were placed by an AI model from CT projections and re-examined by a separate AI check on thin-slab images. No human has checked them, and they were not placed by hand in 3D Slicer.
  The user was given the overlay image paths at a review stop but did not review them.
- The two landmark rounds are both AI placements. Their agreement measures repeatability,
  not accuracy.
- The LCAT leg bones look short for a 2.76 kg adult. This is the checker's impression from
  memory, not a comparison against a reference, and it is unresolved.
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
- Licences: the CT scans are CC BY-NC and are not redistributed here. The DLC weight data
  are used under the terms of the Dryad record and are not redistributed here. This
  repository has no licence file of its own.

## How to run

```
python -m venv .venv
source .venv/bin/activate
pip install -e .
python -m leapsim.run_all
pytest
```

`run_all` prints one line per file it writes and ends with a summary.

- Regenerated on any clone, with no local data: `results/species_comparison.csv`,
  `results/published_leaps.csv`, the three experiment tables and figures
  (`results/exp1_swap`, `exp2_sensitivity`, `exp3_scatter`, `.csv` and `.png`),
  `results/leaps.gif` and `results/leaps.png`. All of these are built from the committed
  `results/segment_lengths.csv`.
- Needs local data: `results/segment_lengths.csv` itself. It is rebuilt only if
  `data/dlc/` (the DLC weight files) and `data/landmarks/` (the landmark files) are
  present. Otherwise the committed file is used and `run_all` says so.
- Needs the CT scans in `data/scans/`: the landmark overlay images in
  `results/landmark_review/`. `run_all` never reads the scans.
- Tests that need local data are skipped on a clone without it.
- No step uses the network.
