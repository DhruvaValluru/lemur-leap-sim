# M6: three experiments

Only GMOH_3185 and LCAT_6848 have measured legs (n = 2). HGG, MMUR and LTAR are blocked
and have no leg length from any source. c = 0.40 is an ASSUMPTION (crouched hip-to-toe
distance as a fraction of leg length). k is the mean pushoff force in body weights.
Ranges are for a level landing with no drag.

## Experiment 1: swap

Figure: `exp1_swap.png` (table: `exp1_swap.csv`)

A hypothetical animal with the loris's body mass (0.172 kg) and the bushbaby's leg
proportions gets a 0.1446 m leg and a predicted maximum range of 4.57 m (Model A) or
4.55 m (Model B), practically the same as the bushbaby's 4.55 m because the two animals
weigh almost the same, and this cannot be compared with the real loris, whose leg was not
measured.

- Only the loris's MASS is used. There is no row for the real loris, so this does not
  show what proportions cost or gain the loris.
- Maximum vertical rise: 2.259 m (A) and 2.250 m (B) against the bushbaby's 2.25 m
  calibration target. The differences come from a 1.2% mass difference (0.172 vs
  0.170 kg) and are far smaller than the landmark error (up to 3.6% for GMOH).
- The model sees only leg length and mass. It knows nothing about muscle, tendons or
  behaviour, and published work says lorises are never seen to leap.

## Experiment 2: sensitivity to c

Figure: `exp2_sensitivity.png` (table: `exp2_sensitivity.csv`)

Changing c from 0.30 to 0.50 never changes the order of the two measured species under
either model (Model A always puts LCAT first, Model B always puts GMOH first), and each
predicted range moves by about 1% at most, because the force is re-fitted to the same
2.25 m jump at every c.

- k_anchor is re-calibrated at each c: 23.32, 25.03, 27.04, 29.40, 32.25 body weights at
  c = 0.30, 0.35, 0.40, 0.45, 0.50. All are mean forces far above the published peak
  forces of 6 to 12 body weights.
- Finding: Model B's k for LCAT is 9.21, 9.89, 10.68, 11.61, 12.73 across the sweep. It
  is 12 or less up to c = 0.45 and crosses 12 between c = 0.45 and c = 0.50, so the
  "12 or less" check depends on the assumed c even though the ranking does not.
- The flat ranges are a consequence of re-calibrating the force at each c. With the force
  frozen at its c = 0.40 value, ranges would scale with 1 - c and the ranking would still
  not change.
- A "ranking" of two species is one pairwise comparison per model.

## Experiment 3: relative leg length against predicted range

Figure: `exp3_scatter.png` (table: `exp3_scatter.csv`)

LCAT has the shorter relative leg length (0.212 against 0.260 m/kg^(1/3) for GMOH) and
is predicted to leap farther than GMOH under Model A (9.38 m against 4.55 m) but less far
under Model B (3.56 m against 4.55 m), so the picture depends on the force rule, and two
points cannot show how much of leaping ability leg length explains.

- n = 2 measured animals, one per species. No trend line, correlation or fit is drawn or
  computed.
- The hollow marker is the hypothetical swap animal from Experiment 1. It has GMOH's
  relative leg length by construction and sits on the GMOH point. It is not a measurement.
- Model A's 9.38 m for LCAT is not physically believable (see `species_comparison.md`).
