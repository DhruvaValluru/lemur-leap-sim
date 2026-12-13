# M5: species comparison

Three of the five animals are modelled: GMOH_3185, LCAT_6848 and LTAR_1902 have measured
leg lengths. HGG_1353 and MMUR_7019 are blocked: the published scans are partial (see
`results/landmark_review/blocked.md`), so they have no leg length and no model result. No
length was borrowed, scaled or estimated for them. Full table:
`results/species_comparison.csv` (10 rows, 5 taxa x 2 models, with a status column).

## Model results (c = 0.40, ASSUMPTION)

c is the crouched hip-to-toe distance as a fraction of leg length. It is the model's one
assumed parameter. Level landing, no drag. k is the mean pushoff force in body weights.

| Taxon | L (mm) | Mass (kg) | L / m^(1/3) (m/kg^(1/3)) | Model | Pushoff d (m) | k (body weights) | Best angle (deg) | Takeoff speed (m/s) | Max range (m) | Max vertical rise (m) |
|-------|--------|-----------|--------------------------|-------|---------------|------------------|------------------|---------------------|---------------|-----------------------|
| GMOH  | 144.0  | 0.170     | 0.2600                   | A     | 0.0864        | 27.04            | 44.61            | 6.68                | 4.55          | 2.25                  |
| GMOH  | 144.0  | 0.170     | 0.2600                   | B     | 0.0864        | 27.04            | 44.61            | 6.68                | 4.55          | 2.25                  |
| LCAT  | 297.0  | 2.760     | 0.2117                   | A     | 0.1782        | 27.04            | 44.61            | 9.59                | 9.38          | 4.64                  |
| LCAT  | 297.0  | 2.760     | 0.2117                   | B     | 0.1782        | 10.68            | 43.97            | 5.91                | 3.56          | 1.72                  |
| LTAR  | 148.2  | 0.172     | 0.2665                   | A     | 0.0889        | 27.04            | 44.61            | 6.78                | 4.68          | 2.32                  |
| LTAR  | 148.2  | 0.172     | 0.2665                   | B     | 0.0889        | 26.93            | 44.61            | 6.76                | 4.66          | 2.31                  |
| HGG   |        | 0.970     |                          | A, B  | blocked       |                  |                  |                     |               |                       |
| MMUR  |        | 0.065     |                          | A, B  | blocked       |                  |                  |                     |               |                       |

Takeoff speed is at the best angle. Vertical rise is for a straight-up jump. GMOH is the
calibration animal, so its two models are the same by construction, and its 2.25 m rise
is the calibration target, not a prediction.

## Published values (all accessed 2026-12-13)

Full rows with quotes: `results/published_leaps.csv`. Search notes: `logs/m5_sources.log`.

| Taxon | Species | Published value | What kind of number | Refers to | Source |
|-------|---------|-----------------|---------------------|-----------|--------|
| GMOH | Galago moholi | 2.5 m | leap distance, "up to and sometimes greater than"; direction not stated | FLAG: lesser bushbabies (genus Galago) in general, not G. moholi | Gron 2008, Primate Info Net factsheet (secondary; cites Charles-Dominique 1977a, Butynski & de Jong 2004). https://primate.wisc.edu/primate-info-net/pin-factsheets/pin-factsheet-lesser-bushbaby/ |
| HGG | Hapalemur griseus | no published value found | | | |
| LCAT | Lemur catta | 0.5-2 m | horizontal distances of running jumps set in a lab experiment (ground-level force plate and a raised platform 0.5 m high); a task range, not a maximum. The model is a standing leap | FLAG: Lemur catta (n=3) and Eulemur fulvus (n=3) together | Franz, Demes & Carlson, SICB meeting abstract. https://sicb.org/?p=34611 |
| MMUR | Microcebus murinus | 0.33 m (+/- 0.04) | maximal airborne performance in a lab leap to a nest; direction not stated | Microcebus murinus | Legreneur et al. 2010, J Exp Biol 213:1320-1327. https://europepmc.org/article/MED/20348344 |
| LTAR | Loris tardigradus | no published value found (qualitative: Lorisinae never seen to leap) | qualitative | subfamily Lorisinae, including Loris tardigradus | Sellers 1996, Folia Primatol 67:1-14. https://europepmc.org/article/MED/8990515 |

The MMUR and LTAR abstracts were read via Europe PMC because the journal pages refuse
scripted access. No number was estimated or converted. The published numbers are different
kinds of measurement (a genus-level upper figure, a lab task range, a lab maximum, a
statement that the animal does not leap), so they are not directly comparable with each
other.

## Which model ranks the species closer to the published picture

Rank order by predicted maximum range:

- Model A: LCAT 9.38 m > LTAR 4.68 m > GMOH 4.55 m.
- Model B: LTAR 4.66 m > GMOH 4.55 m > LCAT 3.56 m.
- Published picture: bushbabies 2.5 m (genus-level, sometimes more); ring-tailed lemur
  0.5-2 m (running jumps set in a lab, not a maximum); lorises "never seen to leap". That
  reads as GMOH at or above LCAT, and both above LTAR.

With three modelled species there are three pairwise comparisons.

| Pair | Published picture | Model A | Model B |
|------|-------------------|---------|---------|
| GMOH vs LCAT | GMOH at or above LCAT | LCAT first: wrong | GMOH first: matches |
| GMOH vs LTAR | GMOH above LTAR | LTAR first: wrong | LTAR first: wrong |
| LCAT vs LTAR | LCAT above LTAR | LCAT first: matches | LTAR first: wrong |

Each model matches one of the three pairs, so neither ranks the species closer to the
published picture than the other. Neither model puts the loris last, and both put it
slightly ahead of the bushbaby.

How weak the published side is: three comparisons from three animals, one per species. The
bushbaby figure is for the genus and not for Galago moholi. The ring-tailed lemur figure is
the distance the experimenters set, pooled with another species, so a true maximum could
change the GMOH vs LCAT order. Only the loris statement is firm in direction, and it is
not a number. The model's LTAR vs GMOH gap (4.68 or 4.66 m against 4.55 m, under 3%) is
smaller than the difference between the two landmark rounds (up to 4.65% of a segment for
LTAR), so the model does not really separate those two animals.

## Where each model is clearly wrong

- Both models (LTAR): see the next section. A predicted 4.7 m leap for an animal that does
  not leap is the clearest error in the table.
- Both models (GMOH): the predicted 4.55 m maximum range is about 1.8 times the published
  2.5 m "sometimes greater" figure. The force was fitted to a record 2.25 m vertical jump,
  so every prediction is a record-level ceiling, not a typical leap.
- Both models: k_anchor is 27 body weights as a MEAN force over the pushoff. Published
  PEAK takeoff forces for leaping strepsirrhines are 6 to 12 body weights (Demes et al.
  1999). A mean cannot be above the peak, so the constant-force pushoff over d = 0.086 m
  is not how a bushbaby reaches 2.25 m. Real animals use a longer effective pushoff and
  stored elastic energy.
- Model A (LCAT): a 4.64 m vertical rise and a 9.38 m level leap for a 2.76 kg lemur are
  not physically believable, and its 27 body weights is more than twice the top of the
  published peak range. Giving every species the bushbaby's force ignores size.
- Model B (LCAT): 3.56 m range and 1.72 m rise are plausible in size, but they cannot be
  checked: the only published figure found (0.5-2 m) is not a maximum. Its k of 10.68 is a
  mean force that sits near the top of the published peak range, so it is probably still
  too high. The same abstract that gives the 0.5-2 m running jumps says "Vertical peak
  forces do not exceed 3 times weight force" (Franz, Demes & Carlson, Lemur catta and
  Eulemur fulvus pooled), so a mean of 10.68 is high for those jumps. It also passes the
  "12 or less" check only narrowly (12.73 at c = 0.50).
- Model B (LTAR): size scaling cannot help here. The loris weighs almost the same as the
  bushbaby (0.172 against 0.170 kg), so Model B gives it nearly the bushbaby's force
  (k 26.93 against 27.04).

## Loris tardigradus: the expected talking point is DEMONSTRATED

The loris leg was measured (L = 148.2 mm at 0.172 kg), so the model now gives it a leap:

| | Model A | Model B | Published |
|---|---------|---------|-----------|
| LTAR predicted max range | 4.68 m | 4.66 m | "members of the subfamily Lorisinae are never seen to leap" (Sellers 1996) |
| LTAR predicted max vertical rise | 2.32 m | 2.31 m | same |
| GMOH, for scale | 4.55 m range, 2.25 m rise | same | 2.5 m, genus-level |

Both models predict that the slender loris out-leaps the specialist leaper it was
calibrated on, by about 0.1 m. The published record says lorises do not leap at all. The
loris's leg is slightly longer than the bushbaby's (148.2 against 144.0 mm) at almost the
same body mass, and leg length and mass are all the model sees.

Why a bones-only model misses this. It has no information about:

- how much muscle the hind limb carries, or its fibre type;
- elastic energy stored in tendons and released at takeoff;
- the joint postures the animal can use to crouch and extend;
- grasping feet and a climbing way of moving, which is behaviour and not bone length.

Sellers (1996) needed joint torque and power, not bone lengths alone, to explain why the
loris does not leap. So for this pair, leg length and body mass alone do not account for
the difference between a bushbaby and a loris: the model puts the loris slightly ahead.

Caution on the loris measurement: its ankle and mt4 are the least certain landmarks, and
its L3 differs by 4.65% between rounds, close to the 5% limit. L3 is 18.5 mm of a 148.2 mm
leg, so this does not change the conclusion.

## Limits that bear on this table (SPEC section 7)

- One animal per species, and three of the five animals could be measured.
- Scans are cadavers. Bones only, no muscle data.
- c = 0.40 is assumed, and k rests on one record from a related species: the 2.25 m jump
  is for Galago senegalensis (a 0.250 kg animal), the scan is Galago moholi (0.170 kg).
- No drag, no branch movement, no arm swing or tail.
- Landmarks were placed by an AI model from CT projections and re-examined by a separate AI check on thin-slab images. No human has checked them, and they were not placed by hand in 3D Slicer.
  For LTAR the placement used slices of a stained scan, not projections.
  The user was given the overlay image paths at a review stop but did not review them.
  The two rounds differed by up to 3.62% (GMOH), 4.25% (LCAT) and 4.65% (LTAR) in a
  segment length.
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
- L1 and L2 are joint-centre distances, not whole-bone lengths. Comparison with published
  bone lengths: `results/landmark_checks.md`.
- The published values are of mixed kinds, one is genus-level, one pools two species, one
  is qualitative, and none is a measured maximum for the scanned species.
