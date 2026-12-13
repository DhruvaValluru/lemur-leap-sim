# M5: species comparison

Only two of the five animals could be modelled. GMOH_3185 and LCAT_6848 have measured
leg lengths. HGG_1353, MMUR_7019 and LTAR_1902 are blocked: their scans on disk show no
usable hind leg, so they have no leg length and no model result. No length was borrowed,
scaled or estimated for them. Full table: `results/species_comparison.csv` (10 rows,
5 taxa x 2 models, with a status column).

## Model results (c = 0.40, ASSUMPTION)

c is the crouched hip-to-toe distance as a fraction of leg length. It is the model's one
assumed parameter. Level landing, no drag. k is the mean pushoff force in body weights.

| Taxon | Model | Pushoff d (m) | k (body weights) | Best angle (deg) | Takeoff speed (m/s) | Max range (m) | Max vertical rise (m) |
|-------|-------|---------------|------------------|------------------|---------------------|---------------|-----------------------|
| GMOH  | A     | 0.0864        | 27.04            | 44.61            | 6.68                | 4.55          | 2.25                  |
| GMOH  | B     | 0.0864        | 27.04            | 44.61            | 6.68                | 4.55          | 2.25                  |
| LCAT  | A     | 0.1782        | 27.04            | 44.61            | 9.59                | 9.38          | 4.64                  |
| LCAT  | B     | 0.1782        | 10.68            | 43.97            | 5.91                | 3.56          | 1.72                  |
| HGG   | A, B  | blocked       |                  |                  |                     |               |                       |
| MMUR  | A, B  | blocked       |                  |                  |                     |               |                       |
| LTAR  | A, B  | blocked       |                  |                  |                     |               |                       |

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
scripted access. No number was estimated or converted. The published numbers are different kinds of
measurement (a genus-level upper figure, a lab task range, a lab maximum), so they are
not directly comparable with each other.

## Which model ranks the species closer to the published order

With two modelled species there is exactly one pairwise ordering, so "ranking" here is a
single comparison: GMOH against LCAT.

- Published: bushbabies 2.5 m (sometimes more) against 0.5-2 m for the ring-tailed lemur
  jumps, so GMOH is at or above LCAT.
- Model A: LCAT 9.38 m, GMOH 4.55 m. LCAT first. This is the opposite order.
- Model B: GMOH 4.55 m, LCAT 3.56 m. GMOH first. This matches.

Model B gets this one comparison right and Model A gets it wrong. This is weak evidence.
It is one comparison, the bushbaby figure is for the genus and not for Galago moholi, and
the ring-tailed lemur figure is the distance the experimenters set, not the most the
animal can do. A true maximum for Lemur catta could change the published order.

## Where each model is clearly wrong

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

## Loris tardigradus: the expected talking point is NOT demonstrated

Loris tardigradus could not be modelled. Its scan is contrast-stained, bone could not be
landmarked, and it has no leg length. So these results do not show the model "letting the
loris leap", and no number is given for LTAR.

What can be said without a number: any bones-only model of this kind would let a loris
leap. The model sees only leg length and body mass, so any animal with legs gets a
positive pushoff distance and a positive range. It knows nothing about how much muscle the
hind limb carries or its fibre type, about elastic energy stored in tendons, about the
joint postures the animal can actually use, or about behaviour. The published record says
lorises "are never seen to leap" (Sellers 1996), and that paper needed joint torque and
power, not bone lengths alone, to explain why.

## Limits that bear on this table (SPEC section 7)

- One animal per species, and only two of the five animals could be measured.
- Scans are cadavers. Bones only, no muscle data.
- c = 0.40 is assumed, and k rests on one record from a related species: the 2.25 m jump
  is for Galago senegalensis (a 0.250 kg animal), the scan is Galago moholi (0.170 kg).
- No drag, no branch movement, no arm swing or tail.
- Landmarks were placed by an AI model from CT projections and checked by the user on
  overlay images, not placed by hand in 3D Slicer.
  At the review stop the user was given the overlay image paths and the segment table and replied to continue; no corrections to the landmarks were made.
  The two rounds differed by up to 3.6%
  (GMOH) and 4.3% (LCAT) in a segment length.
- The published values are of mixed kinds, one is genus-level, one pools two species, and
  none is a measured maximum for the scanned species.
