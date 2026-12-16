# Same muscle, different bones

Written by `python -m leapsim.run_all` (leapsim.bonecompare). Numbers: `results/bone_comparison.csv`. Picture: `results/bone_comparison.png`. Published inputs, each with its quote and URL: `results/published_muscle.csv`.

## The question

If every animal had the same muscle, how much of the difference in leaping would come from the bones alone?

## The answer

With identical muscle the leaps are: Galago moholi leg (144 mm): 0.44 m, set by the power limit (35 % shorter); Lemur catta leg (297 mm): 0.68 m, set by the power limit; Loris tardigradus leg (148 mm): 0.45 m, set by the power limit (34 % shorter). The percentages are against the longest leg (Lemur catta). On energy alone the bones barely matter: the energy limits differ by only 8 %, because the same share of muscle gives nearly the same take-off speed whatever the leg length (the shortest leg is even 9 % ahead there, having less far to lift the body during the push). The difference comes from the push-off distance: the power limits differ by 35 % and the force limits differ by 52 %. A short leg has to deliver the same work over a shorter push, which takes more force and more power than the muscle has. Body mass does not change these leaps: the same leg gives the same distance at its real mass and at the common mass (2.76 kg); only the joules, watts and newtons change.

## The muscle every animal gets

Every animal gets the same muscle: leg muscle 0.14 of body mass (the median of the 5 published fractions, rows f_galago_table4, f_marmoset_table4, f_squirrel_table4, f_bonobo_table4, f_human_table4), muscle work 60 J per kg of muscle (range 45 to 70; rows w_guinea_fowl, w_frog_total_hindlimb, w_frog_jump_muscles), muscle power 325 W per kg of muscle (midpoint of the published 250 to 400; row power_muscle_limit; a secondary source: the range as another paper summarises it, the original papers were not opened), and a mean push force of at most 9 body weights (midpoint of the published PEAK forces 6 to 12; row force_peak_strepsirhines). All from results/published_muscle.csv.

## Method

Three limits on the same push over the distance d = L (1 - c). The leap is the smallest of them.

- Energy limit: 0.5 m v^2 = w f m - m g d sin(angle). This is Model C (`results/maxleap.md`) with the shared f and w.
- Power limit: the muscle pushes at constant power P = p f m, so m v dv/dx = P / v - m g sin(angle), integrated numerically along the push from a small start speed (repeated with a start speed 100 times smaller as a convergence check).
- Force limit: the mean push force is at most k body weights, so v^2 = 2 g d (k - sin(angle)).
- Each limit is taken at the take-off angle that gives it the longest leap, found numerically. The flight is the same drag-free arc as in the rest of the project.

## The three animals (central values)

| Animal | Body mass (kg) | Leg L (mm) | L1 : L2 : L3 (% of L) | L / mass^(1/3) | Energy limit (m) | Power limit (m) | Force limit (m) | Leap = smallest (m) | Binding limit | Against the longest leg |
|---|---|---|---|---|---|---|---|---|---|---|
| Galago moholi (GMOH_3185) | 0.17 | 144.0 | 40 : 38 : 22 | 0.260 | 1.59 | 0.44 | 1.43 | **0.44** | power | -35 % |
| Lemur catta (LCAT_6848) | 2.76 | 297.0 | 42 : 42 : 16 | 0.212 | 1.47 | 0.68 | 2.96 | **0.68** | power | the longest leg |
| Loris tardigradus (LTAR_1902) | 0.172 | 148.2 | 44 : 44 : 12 | 0.266 | 1.59 | 0.45 | 1.48 | **0.45** | power | -34 % |

The same legs on one body mass (2.76 kg, the lemur's), so that only the bones differ:

| Leg of | L / mass^(1/3) | Energy limit (m) | Power limit (m) | Force limit (m) | Leap = smallest (m) | Binding limit | Energy budget (J) |
|---|---|---|---|---|---|---|---|
| Galago moholi (GMOH_3185) | 0.103 | 1.59 | 0.44 | 1.43 | **0.44** | power | 23.2 |
| Lemur catta (LCAT_6848) | 0.212 | 1.47 | 0.68 | 2.96 | **0.68** | power | 23.2 |
| Loris tardigradus (LTAR_1902) | 0.106 | 1.59 | 0.45 | 1.48 | **0.45** | power | 23.2 |

The leaps in the two tables are the same. Body mass cancels: the muscle is a fixed share of body mass, so energy, power and force all grow in step with the weight they have to move.

Low to high (lowest and highest published muscle work, power and force; the muscle fraction stays the same):

- Galago moholi (GMOH_3185): 0.36 m (power limit) to 0.52 m (power limit).
- Lemur catta (LCAT_6848): 0.55 m (power limit) to 0.81 m (power limit).
- Loris tardigradus (LTAR_1902): 0.36 m (power limit) to 0.53 m (power limit).

Spread between the three legs, (largest - smallest) / largest: energy limit 8 %; power limit 35 %; force limit 52 %; the leap 35 %.

Sensitivity, not used: which limit binds depends on the force figure. The other published force figure in this project is 3 body weights, from lab running jumps that were not maximal (results/published_leaps.csv, notes of the lemur row), so it is left out. With it the force limit would be: Galago moholi leg 0.40 m (below its leap of 0.44 m); Lemur catta leg 0.83 m (above its leap of 0.68 m); Loris tardigradus leg 0.41 m (below its leap of 0.45 m). The force limit would then set the leap for: Galago moholi, Loris tardigradus.

## Leap against leg length

The LCAT_6848 leg scaled from 0.5 to 2 times its length, same proportions, same body mass (2.76 kg), same muscle:

| Leg length | L (mm) | Energy limit (m) | Power limit (m) | Force limit (m) | Leap (m) | Binding limit |
|---|---|---|---|---|---|---|
| x 0.5 | 148 | 1.59 | 0.45 | 1.48 | 0.45 | power |
| x 0.6 | 178 | 1.56 | 0.50 | 1.77 | 0.50 | power |
| x 0.7 | 208 | 1.54 | 0.55 | 2.07 | 0.55 | power |
| x 0.8 | 238 | 1.52 | 0.60 | 2.37 | 0.60 | power |
| x 0.9 | 267 | 1.49 | 0.64 | 2.66 | 0.64 | power |
| x 1 | 297 | 1.47 | 0.68 | 2.96 | 0.68 | power |
| x 1.1 | 327 | 1.44 | 0.72 | 3.25 | 0.72 | power |
| x 1.2 | 356 | 1.42 | 0.76 | 3.55 | 0.76 | power |
| x 1.3 | 386 | 1.40 | 0.79 | 3.85 | 0.79 | power |
| x 1.4 | 416 | 1.37 | 0.83 | 4.14 | 0.83 | power |
| x 1.5 | 445 | 1.35 | 0.86 | 4.44 | 0.86 | power |
| x 1.6 | 475 | 1.33 | 0.89 | 4.73 | 0.89 | power |
| x 1.7 | 505 | 1.30 | 0.92 | 5.03 | 0.92 | power |
| x 1.8 | 535 | 1.28 | 0.96 | 5.32 | 0.96 | power |
| x 1.9 | 564 | 1.26 | 0.99 | 5.62 | 0.99 | power |
| x 2 | 594 | 1.24 | 1.01 | 5.92 | 1.01 | power |

## What the model can and cannot see of the bones

- What the model can see of the bones: the total leg length L (hip to knee + knee to ankle + ankle to the base of the fourth toe). A longer leg gives a longer push, and a longer push lets the same muscle deliver its work at a lower force and a lower power.
- What it cannot see: the proportions L1 : L2 : L3 are shown but do not change any number, because no joint moment arms or muscle attachments are modelled. Neither are bone strength, joint ranges, the foot's lever, tendons, the tail or the trunk. Relative leg length (L / mass^(1/3)) is shown but does not enter either: with muscle a fixed share of body mass, body mass cancels out of the leap.

## Assumptions and limits

- Identical muscle for every animal is the point of the comparison, not a finding: no muscle was measured in this project, and real species differ in muscle.
- c = 0.40 is an ASSUMPTION (crouched hip-to-toe distance as a fraction of leg length), the same for every animal, so the push-off distance is the same share of every leg.
- ASSUMPTION: the central muscle power (325 W/kg) is the midpoint of the published range 250 to 400 W/kg; the power is taken as constant through the push, with no tendon spring. A spring loaded before take-off lets an animal beat this limit (bushbabies are reported to), so the power limit describes muscle working directly.
- ASSUMPTION: the force limit uses a published PEAK force (6 to 12 body weights, midpoint 9) as the MEAN force of the push. A mean is below its peak, so this limit is generous.
- These numbers are not predictions of what the species do, and they do not rank the species. A real bushbaby leaps far beyond the figure for the bushbaby leg here: it has more leg muscle than the shared value and is reported to use a tendon spring (results/maxleap.md). The comparison isolates the leg length.
- The figure for the Loris tardigradus leg is what its leg length would allow with the shared muscle, not a leap the animal makes: the published source says "members of the subfamily Lorisinae are never seen to leap" (results/published_leaps.csv, row LTAR).
- The headline estimate for the lemur (results/maxleap.md) uses the same muscle fraction and muscle work: it is the energy limit of the lemur leg in this table. The leap in this section is lower because it adds the power limit with no tendon spring. The two figures answer different questions and do not contradict each other.
- Inherited from Model C (results/maxleap.md): the central muscle work is per kg of ALL hind-limb muscle, while the pooled muscle fractions count the extensor muscles only (both recorded in results/published_muscle.csv).
- ASSUMPTION: the leap is the smallest of the limits, each taken at its own best take-off angle.
- Standing leap, level landing, no air drag, no run-up. One animal per species; leg lengths from AI-placed landmarks that no human has checked. Nothing is fitted to any jump.
