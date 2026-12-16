# How far can a ring-tailed lemur leap at most? (Model C, energy budget)

Written by `python -m leapsim.run_all` (leapsim.maxleap). Numbers: `results/maxleap.csv`. Published inputs, each with its quote and URL: `results/published_muscle.csv` (31 rows).

## The estimate

- **Galago moholi (GMOH_3185, 0.17 kg, leg 144 mm)**: standing leap of about **2.9 m** (low 2.17 m, central 2.94 m, high 3.45 m); straight up about 1.4 m (low 1.06, central 1.44, high 1.70 m). Central inputs: f = 0.25, w = 60 J/kg, take-off 5.37 m/s at 44.4 degrees. Muscle fraction published for Galago senegalensis (Senegal bushbaby): 0.25 of body mass (one tabulated value; low, central and high differ only in the muscle work).
- **Lemur catta (LCAT_6848, 2.76 kg, leg 297 mm)**: standing leap of about **1.5 m** (low 0.86 m, central 1.47 m, high 3.32 m); straight up about 0.7 m (low 0.37, central 0.68, high 1.61 m). Central inputs: f = 0.14, w = 60 J/kg, take-off 3.80 m/s at 42.4 degrees. Muscle fraction BORROWED from 5 other species (Galago senegalensis, Callithrix jacchus, Sciurus carolinensis, Pan paniscus, Homo sapiens): no value is published for the ring-tailed lemur or any other lemurid. Lowest 0.12, median 0.14, highest 0.25 of body mass.
- **Loris tardigradus (LTAR_1902)**: no estimate. Cannot estimate: no published hind-limb muscle fraction exists for lorises (results/published_muscle.csv, row f_loris_none), and borrowing one from leaping species would not be defensible.

These are estimates, not measurements. One animal per species; leg lengths from AI-placed landmarks that no human has checked.

## Method

- Energy for one leap: E = w x f x m. m is body mass, f the mass of the hind-limb muscles that power the leap as a fraction of body mass, w the most work a kg of vertebrate muscle delivers in one contraction.
- Energy balance at take-off: 0.5 m v^2 = E - m g d sin(angle), with the push-off distance d = L (1 - c) and c = 0.40 (an ASSUMPTION). The flight is the same drag-free arc as in the rest of the project, and the take-off angle is the one that gives the longest leap (found numerically).
- An ESTIMATE from an energy budget, not a measurement: it assumes every leaping muscle delivers its full work once and nothing is lost. Standing leap, level landing, no air drag, no run-up.
- A tendon spring can raise the POWER of a leap but not its ENERGY, so the energy budget also covers animals that use one.
- Low = lowest muscle fraction x lowest muscle work; central = central x central; high = highest x highest. The values are published ones, read from results/published_muscle.csv; none is fitted to a jump.
- Muscle work w: low 45 J/kg (Numida meleagris (guinea fowl)), central 60 J/kg and high 70 J/kg (Osteopilus septentrionalis (Cuban tree frog); per kg of all hind-limb muscle, and per kg of the muscle that can power the jump; see the first line of Limits). A bonobo study reports more (119 J/kg), so the high value is not a hard ceiling; it is in the sensitivity table only.
- Muscle fraction f: a species' own published value where one exists. None exists for the ring-tailed lemur or any lemurid, so its f is BORROWED (see the flag on its line above). For lorises no defensible value exists, so no estimate is made.

## Validation (a check, not a calibration)

The same formula is applied to the bushbaby with the bushbaby's own published muscle fraction, and compared with published jumps. Nothing was adjusted afterwards.

- Galago moholi (GMOH_3185 leg, f = 0.25): predicted straight-up rise 1.44 m (range 1.06 to 1.70 m) against the published 2.25 m (Galago senegalensis (as named by the citing paper), 0.250 kg; jump_galago_record). The central value is 36 % too low; the published jump is OUTSIDE the low-high range (the high estimate is 25 % short of it). Matching it with this muscle fraction would take 92 J/kg of muscle work (the range uses 45 to 70 J/kg).
- With the other published muscle fraction (Galago moholi (southern lesser bushbaby), f = 0.06, row f_gmoh_baker): predicted rise 0.28 m (range 0.19 to 0.34 m) against 2.25 m: 88 % too low, OUTSIDE the range. The two published fractions disagree about fourfold and the reason is not settled, so both runs are shown.
- Galago moholi (GMOH_3185 leg, f = 0.25): predicted straight-up rise 1.44 m (range 1.06 to 1.70 m) against the published 1.74 m (Galago senegalensis, 279 g; jump_galago_forceplate). The central value is 17 % too low; the published jump is OUTSIDE the low-high range (the high estimate is 2 % short of it). Matching it with this muscle fraction would take 72 J/kg of muscle work (the range uses 45 to 70 J/kg).
- With the other published muscle fraction (Galago moholi (southern lesser bushbaby), f = 0.06, row f_gmoh_baker): predicted rise 0.28 m (range 0.19 to 0.34 m) against 1.74 m: 84 % too low, OUTSIDE the range. The two published fractions disagree about fourfold and the reason is not settled, so both runs are shown.
- Microcebus murinus (gray mouse lemur), published 0.33 +/- 0.04 m: NOT RUN. Five adult males, high-speed X-ray film. Abstract only. The validation could NOT be run: no published muscle fraction of body mass (row f_mouse_lemur_none) and no measured leg in this project (MMUR_7019 is blocked).
- Lemur catta (LCAT_6848): estimated standing leap 1.47 m (range 0.86 to 3.32 m). Published lab RUNNING jumps (Lemur catta (n=3) and Eulemur fulvus (n=3) together) covered 0.5 to 2 m; these are task distances, not maxima, and a run-up adds energy this standing-leap model does not have. The central estimate is inside that range; the longest lab jump (2 m) is longer than the central estimate, so the central value is not an upper limit on what these animals do, and it is inside the low-high range.
- Lemur catta (ring-tailed lemur): no measured maximum leap was found in anything that could be opened, so the estimate for this species has no direct check.

What this means: 2 of the 2 published bushbaby jumps are outside the range of the model. With the one tabulated muscle fraction (f = 0.25) the highest muscle work (70 J/kg) gives a rise of 1.70 m. Matching the published jumps would take 92 J/kg for the 2.25 m jump and 72 J/kg for the 1.74 m jump, more than the 70 J/kg of the range, or a larger muscle fraction. A larger fraction is quoted once (row f_galago_range: 25-40 % of body weight, "According to the literature, relative jumping muscle mass amounts to 25-40% of the body weight in the galago, 11-15% in various frogs and only 4-6% in locust."), but that sentence gives no species, muscle list, sample or source, and its upper end (0.4) is above the whole-body muscle share of galagos in row f_lorisid_whole_body (0.35), so it is not used in the range; it is only a labelled row of the sensitivity table. So this energy budget is too LOW for a specialised leaper and is not an upper limit for one: either the tabulated muscle fraction is too small, or the muscle delivers more work per kg than the range allows, or the published heights are not the rise of the centre of mass. Which of these it is, is not known here. Check on the bushbaby (not a fit): the same formula predicts a 1.44 m straight-up jump, 36 % too low against the published 2.25 m and 17 % too low against the published 1.74 m; the low-high range (1.06 to 1.70 m) does NOT contain them. Even the high estimate (1.70 m) falls short, so for a specialised leaper this model is too low, and it is not an upper limit.

## Plausibility of the lemur's central and high leap

- Implied MEAN push force 4.8 body weights; published PEAK take-off forces of leaping strepsirhines are 6 to 12 body weights. A mean must be below the peak: plausible.
- Implied mean muscle power 640 W/kg over a push of 94 ms; muscle alone delivers about 250-400 W/kg. Above that: the animal would need a tendon spring (elastic storage) or a longer push to reach this leap. Whether it has one is not known here. Bushbabies are reported at up to 1100 W/kg, through elastic storage.
- High estimate: Implied MEAN push force 10.0 body weights; published PEAK take-off forces of leaping strepsirhines are 6 to 12 body weights. A mean must be below the peak: this mean is already INSIDE the published peak range, so the peak of such a push would sit near or above the top of what was measured.
- High estimate: Implied mean muscle power 1121 W/kg over a push of 62 ms; muscle alone delivers about 250-400 W/kg. Above that: the animal would need a tendon spring (elastic storage) or a longer push to reach this leap. Whether it has one is not known here. Bushbabies are reported at up to 1100 W/kg, through elastic storage.
- High end (3.3 m): it needs a mean push of 10.0 body weights (inside the published PEAK range of 6 to 12; a mean is below its peak) and a mean muscle power of 1121 W/kg (muscle alone gives 250-400 W/kg; bushbabies are reported at up to 1100 W/kg, through elastic storage). It also uses the highest borrowed muscle fraction (0.25, the value of Galago senegalensis), so read it as what this leg could do with that animal's muscle.
- Galago moholi (GMOH_3185), for comparison. Implied MEAN push force 17.7 body weights; published PEAK take-off forces of leaping strepsirhines are 6 to 12 body weights. A mean must be below the peak: this mean is ABOVE the published peak range (measured on animals of 1 kg and more), a warning that the leap may ask more force than legs give.
- Galago moholi (GMOH_3185), for comparison. Implied mean muscle power 1864 W/kg over a push of 32 ms; muscle alone delivers about 250-400 W/kg. Above that: the animal would need a tendon spring (elastic storage) or a longer push to reach this leap. Whether it has one is not known here. Bushbabies are reported at up to 1100 W/kg, through elastic storage.
- Galago moholi (GMOH_3185), for comparison. High estimate: Implied MEAN push force 20.7 body weights; published PEAK take-off forces of leaping strepsirhines are 6 to 12 body weights. A mean must be below the peak: this mean is ABOVE the published peak range (measured on animals of 1 kg and more), a warning that the leap may ask more force than legs give.
- Galago moholi (GMOH_3185), for comparison. High estimate: Implied mean muscle power 2355 W/kg over a push of 30 ms; muscle alone delivers about 250-400 W/kg. Above that: the animal would need a tendon spring (elastic storage) or a longer push to reach this leap. Whether it has one is not known here. Bushbabies are reported at up to 1100 W/kg, through elastic storage.

## What changes the estimate most (LCAT_6848, one input at a time)

Central: 1.47 m leap, 0.68 m straight up.

| Input | Value | Leap (m) | Straight up (m) | Change of the leap |
|---|---|---|---|---|
| muscle fraction f | 0.12 (Callithrix jacchus, f_marmoset_table4) | 1.22 | 0.56 | -17 % |
| muscle fraction f | 0.13 (Sciurus carolinensis, f_squirrel_table4) | 1.34 | 0.62 | -8 % |
| muscle fraction f | 0.14 (Pan paniscus, f_bonobo_table4) | 1.47 | 0.68 | +0 % |
| muscle fraction f | 0.17 (Homo sapiens, f_human_table4) | 1.83 | 0.86 | +25 % |
| muscle fraction f | 0.25 (Galago senegalensis, f_galago_table4) | 2.81 | 1.35 | +92 % |
| muscle fraction f | 0.4 (f_galago_range: an uncited literature figure, NOT used in the estimate; above the 0.35 whole-body muscle share of row f_lorisid_whole_body) | 4.64 | 2.27 | +217 % |
| muscle work w | 45 J/kg (Numida meleagris, w_guinea_fowl) | 1.04 | 0.46 | -29 % |
| muscle work w | 47 J/kg (Homo sapiens, w_human) | 1.10 | 0.49 | -25 % |
| muscle work w | 57 J/kg (Sciurus carolinensis, w_squirrel) | 1.38 | 0.64 | -6 % |
| muscle work w | 60 J/kg (Osteopilus septentrionalis, w_frog_total_hindlimb) | 1.47 | 0.68 | +0 % |
| muscle work w | 62.7 J/kg (Petrogale xanthopus, w_wallaby) | 1.54 | 0.72 | +5 % |
| muscle work w | 70 J/kg (Osteopilus septentrionalis, w_frog_jump_muscles) | 1.75 | 0.82 | +19 % |
| muscle work w | 119 J/kg (Pan paniscus, w_bonobo) | 3.15 | 1.52 | +115 % |
| crouch fraction c | 0.30 (assumption) | 1.43 | 0.65 | -3 % |
| crouch fraction c | 0.40 (assumption) | 1.47 | 0.68 | +0 % |
| crouch fraction c | 0.50 (assumption) | 1.51 | 0.71 | +3 % |
| take-off angle | 30 degrees (best is 42.4) | 1.33 | 0.68 | -9 % |
| take-off angle | 45 degrees (best is 42.4) | 1.46 | 0.68 | -0 % |
| take-off angle | 60 degrees (best is 42.4) | 1.22 | 0.68 | -17 % |

Spread of the leap across the values shown, as a share of the central leap: muscle work w 144 %; muscle fraction f 108 %; take-off angle 17 %; crouch fraction c 5 %. Across these values the estimate depends most on **muscle work w**. A row marked NOT used in the estimate is shown but not counted in the spread. For the take-off angle rows the straight-up column does not change.

## Limits

- Mismatch of denominators in the central value: the central muscle work (60 J/kg, row w_frog_total_hindlimb) is per kg of total hind-limb muscle, while the muscle fraction f counts extensor muscles only (hip extensors, hip adductors, knee extensors, ankle plantar flexors). The like-for-like figure for an extensor-only f is the high value (70 J/kg, row w_frog_jump_muscles), which alone would put the lemur's central leap at 1.75 m instead of 1.47 m. So the central value is conservative (low). The values were not changed.
- No muscle was measured in this project. f and w come from other animals and other laboratories.
- The lemur's muscle fraction is borrowed. Inside the low-high range it moves the leap from 1.22 to 2.81 m (f 0.12 to 0.25, central w), more than the muscle work does (1.04 to 1.75 m for w 45 to 70 J/kg, central f). A measured value for Lemur catta is the missing number.
- Published muscle fractions that are in the file but in no estimate: 0.4 (galago, row f_galago_range; with it the lemur's central leap would be 4.64 m); 0.06 (Galago moholi, row f_gmoh_baker; with it the lemur's central leap would be 0.50 m); 0.04 (Cheirogaleus medius, row f_cmed_baker; with it the lemur's central leap would be 0.27 m). For scale, the published lab running jumps cover 0.5 to 2 m (results/published_leaps.csv). Why each is left out (a different muscle list or body-mass basis, or no source) is in its row's sample_condition; the disagreement between them is not settled here.
- The check on the bushbaby failed on the low side (see Validation), so the range is not an upper limit for a specialised leaper. Whether it is one for a ring-tailed lemur cannot be checked: no measured maximum was found.
- A standing leap on level ground: no run-up, no height drop, no branch spring, no drag. Wild leaps between trees often lose height, which lengthens them.
- One animal per species; landmarks placed by an AI model, not checked by a human; c is assumed.

## Sources used in the numbers

- Henry HT, Ellerby DJ, Marsh RL (2005) Performance of guinea fowl Numida meleagris during jumping requires storage and release of elastic energy. J Exp Biol 208:3293-3302. doi:10.1242/jeb.01764. PMID 16109891. https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=TITLE:%22Performance%20of%20guinea%20fowl%20Numida%20meleagris%20during%20jumping%20requires%20storage%20and%20release%20of%20elastic%20energy%22&format=json&resultType=core
- Marsh RL (2022) Muscle preactivation and the limits of muscle power output during jumping in the Cuban tree frog Osteopilus septentrionalis. J Exp Biol 225(19):jeb244525. doi:10.1242/jeb.244525 (PMC9659324). https://pmc.ncbi.nlm.nih.gov/articles/PMC9659324/
- Scholz MN, D'Aout K, Bobbert MF, Aerts P (2006) Vertical jumping performance of bonobo (Pan paniscus) suggests superior muscle properties. Proc R Soc B 273:2177-2184. PMID 16901837 (PMC1635523). https://pmc.ncbi.nlm.nih.gov/articles/PMC1635523/
- McGowan CP, Baudinette RV, Usherwood JR, Biewener AA (2005) The mechanics of jumping versus steady hopping in yellow-footed rock wallabies. J Exp Biol 208:2741-2751. doi:10.1242/jeb.01702. https://sites.usc.edu/mcgowanlab/files/2023/02/JEB-2005_YFRW.pdf
- Boulinguez-Ambroise G, Dunham N, Phelps T, Mazonas T, Nguyen P, Bradley-Cronkwright M, Boyer DM, Yapuncich GS, Zeininger A, Schmitt D, Young JW (2023) Jumping performance in tree squirrels: Insights into primate evolution. Journal of Human Evolution 180:103386, Table 2. https://par.nsf.gov/servlets/purl/10484135
- Boulinguez-Ambroise G, Dunham N, Phelps T, Mazonas T, Nguyen P, Bradley-Cronkwright M, Boyer DM, Yapuncich GS, Zeininger A, Schmitt D, Young JW (2023) Jumping performance in tree squirrels: Insights into primate evolution. Journal of Human Evolution 180:103386, Table 4, column 'Relative HL extensor muscle mass' (second number of the row; the first is body mass in g). Table footnote: 'Modified with permission from Bobbert et al. (2014) who calculated those parameters from original data'. https://par.nsf.gov/servlets/purl/10484135
- Scholz MN, Bobbert MF, van Soest AJ (2005) Scaling and jumping: gravity loses grip on small jumpers. ISB XXth Congress - ASB 29th Annual Meeting, Cleveland, abstract 0359. https://media.isbweb.org/images/conf/2005/abstracts/0359.pdf
- Baker JJ, Searight KJ, Stump MA, Kehrer MB, Shanafelt C, Graham E, Smith TD (2011) Hip anatomy and ontogeny of lower limb musculature in three species of nonhuman primates. Anatomy Research International 2011:580864. doi:10.1155/2011/580864. https://www.ebi.ac.uk/europepmc/webservices/rest/PMC3335645/fullTextXML
- Boulinguez-Ambroise G, Dunham N, Phelps T, Mazonas T, Nguyen P, Bradley-Cronkwright M, Boyer DM, Yapuncich GS, Zeininger A, Schmitt D, Young JW (2023) Jumping performance in tree squirrels: Insights into primate evolution. Journal of Human Evolution 180:103386; citing Hall-Craggs 1965. https://par.nsf.gov/servlets/purl/10484135
- Boulinguez-Ambroise G, Dunham N, Phelps T, Mazonas T, Nguyen P, Bradley-Cronkwright M, Boyer DM, Yapuncich GS, Zeininger A, Schmitt D, Young JW (2023) Jumping performance in tree squirrels: Insights into primate evolution. Journal of Human Evolution 180:103386, Table 4. https://par.nsf.gov/servlets/purl/10484135
- Legreneur P, Thevenet FR, Libourel PA, Monteil KM, Montuelle S, Pouydebat E, Bels V (2010) Hindlimb interarticular coordinations in Microcebus murinus in maximal leaping. J Exp Biol 213:1320-1327. doi:10.1242/jeb.041079. PMID 20348344. https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=TITLE%3A%22Hindlimb%20interarticular%20coordinations%20in%20Microcebus%20murinus%22&resultType=core&format=json
- Demes B, Fleagle JG, Jungers WL (1999) Takeoff and landing forces of leaping strepsirhine primates. J Hum Evol 37:279-292. doi:10.1006/jhev.1999.0311. PMID 10444353. https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=TITLE:%22Takeoff%20and%20landing%20forces%20of%20leaping%20strepsirhine%20primates%22&format=json&resultType=core
