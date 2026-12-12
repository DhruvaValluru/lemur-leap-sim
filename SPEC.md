# Lemur Leap Simulator

## Goal
Simulate takeoff speed, launch angle, and leap distance for 4 to 6
primate species, using real bone lengths and real body mass.

## Data (in data/)
- Duke Lemur Center animal list and weight file (CSV)
- Hindlimb and tail surface meshes from MorphoSource (data/meshes/)
- Matched by DLC ID

## Model
Back leg as three linked segments (thigh, shin, foot) that extend
during pushoff, then a projectile flight phase.

## Milestones
0. Data inventory: species with both a hindlimb scan and adult weight
1. Data loader: match scan IDs to weights
2. Bone measurement: within 5% of hand measurement on 3 bones
3. Takeoff physics: tests pass, energy conserved within 1%
4. Flight: matches projectile formula on a test case
5. Species comparison vs published leap distances
6. What-if tests (swap leg proportions) and tail rotation test
7. Animation and write-up, runs with one command

## Assumptions
(none yet)
