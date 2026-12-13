# M6: three experiments

GMOH_3185, LCAT_6848 and LTAR_1902 have measured legs (n = 3). HGG and MMUR are blocked
and have no leg length from any source. c = 0.40 is an ASSUMPTION (crouched hip-to-toe
distance as a fraction of leg length). k is the mean pushoff force in body weights.
Ranges are for a level landing with no drag.

Landmarks were placed by an AI model from CT projections and re-examined by a separate AI check on thin-slab images. No human has checked them, and they were not placed by hand in 3D Slicer.
Details of the checks: `landmark_checks.md`.

## Experiment 1: swap

Figure: `exp1_swap.png` (table: `exp1_swap.csv`)

Giving the loris the bushbaby's leg proportions makes almost no difference: the real loris
is predicted to leap 4.68 m (Model A) or 4.66 m (Model B), and the hypothetical animal with
the loris's mass (0.172 kg) and the bushbaby's proportions 4.57 m (A) or 4.55 m (B), so in
this model the loris already has a bushbaby-like leg and proportions are not what keeps it
from leaping.

| Animal | Leg L (m) | L / m^(1/3) (m/kg^(1/3)) | Range A (m) | Range B (m) | Rise A (m) | Rise B (m) |
|--------|-----------|--------------------------|-------------|-------------|------------|------------|
| GMOH (measured) | 0.1440 | 0.2600 | 4.55 | 4.55 | 2.250 | 2.250 |
| LTAR (measured) | 0.1482 | 0.2665 | 4.68 | 4.66 | 2.315 | 2.306 |
| LTAR mass + GMOH proportions (hypothetical) | 0.1446 | 0.2600 | 4.57 | 4.55 | 2.259 | 2.250 |

- The hypothetical row uses only the loris's MASS. It is not a measurement.
- The real loris has the slightly longer relative leg (0.2665 against 0.2600), so the swap
  shortens its leg by 3.6 mm and lowers its predicted range by about 0.11 m.
- These differences are smaller than the landmark error (rounds differ by up to 3.62% for
  GMOH and 4.65% for LTAR in a segment), so the three animals are not really separated.
- The model sees only leg length and mass. It knows nothing about muscle, tendons or
  behaviour, and published work says lorises are never seen to leap.

## Experiment 2: sensitivity to c

Figure: `exp2_sensitivity.png` (table: `exp2_sensitivity.csv`)

Changing c from 0.30 to 0.50 never changes the rank order of the three measured species
under either model (Model A always gives LCAT > LTAR > GMOH, Model B always gives
LTAR > GMOH > LCAT), and each predicted range moves by about 1% at most, because the force
is re-fitted to the same 2.25 m jump at every c.

- k_anchor is re-calibrated at each c: 23.32, 25.03, 27.04, 29.40, 32.25 body weights at
  c = 0.30, 0.35, 0.40, 0.45, 0.50. All are mean forces far above the published peak
  forces of 6 to 12 body weights.
- Finding: Model B's k for LCAT is 9.21, 9.89, 10.68, 11.61, 12.73 across the sweep. It
  is 12 or less up to c = 0.45 and crosses 12 between c = 0.45 and c = 0.50, so the
  "12 or less" check depends on the assumed c even though the ranking does not.
- Model B's k for LTAR is 23.23, 24.94, 26.93, 29.29, 32.12, always just under k_anchor.
- LTAR stays ahead of GMOH at every c, but only by about 0.11 to 0.13 m.
- The flat ranges are a consequence of re-calibrating the force at each c. With the force
  frozen at its c = 0.40 value, ranges would scale with 1 - c and the ranking would still
  not change.
- A ranking of three species is three pairwise comparisons per model.

## Experiment 3: relative leg length against predicted range

Figure: `exp3_scatter.png` (table: `exp3_scatter.csv`)

The two small animals have nearly the same relative leg length (GMOH 0.260, LTAR 0.266
m/kg^(1/3)) and nearly the same predicted range (4.55 m and 4.68 or 4.66 m), while LCAT,
with the shortest relative leg (0.212), is predicted to leap farthest under Model A
(9.38 m) and least far under Model B (3.56 m), so the picture depends on the force rule.

- n = 3 measured animals, one per species. No trend line, correlation or fit is drawn or
  computed, and three points cannot show how much of leaping ability leg length accounts for.
- The hollow marker is the hypothetical swap animal from Experiment 1. It has GMOH's
  relative leg length by construction and sits on the GMOH point. It is not a measurement.
- The loris point sits beside the bushbaby point, although one animal is a specialist
  leaper and the other does not leap. Relative leg length does not tell them apart.
- Model A's 9.38 m for LCAT is not physically believable (see `species_comparison.md`).
