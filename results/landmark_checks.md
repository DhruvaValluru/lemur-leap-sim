# Landmark checks: scan inventory and published bone lengths

Date: 2026-12-13. Post-M7 audit. Parts B and C (GMOH, LCAT) are audit part 1: no landmark
was placed or changed, no TIFF pixel data was opened, and nothing was downloaded into data/.
The LTAR rows in Part C and all of Part D were added in audit part 2, after LTAR_1902 was
landmarked on its stained scan. Part E records the independent AI check of LTAR_1902 that
followed. All lengths are in mm unless stated. No human has checked the landmarks.

## Part A. Wording correction

See the audit entry in PROGRESS.md.

## Part B. What scan data is on disk

Method: every file under data/scans/ was listed at every depth (names and sizes only).
Each media-manifest CSV was read in full. Each media-manifest .xlsx was unzipped with the
standard library and compared with its CSV: same 60 columns, same values, in all five
folders, so the .xlsx adds nothing.

Layout is the same for all five animals: the animal folder holds one manifest CSV, one
manifest .xlsx, one use-agreement PDF and exactly one subfolder
"Media 0000NNNNN - Full Body CTImageSeries Etc" holding one TIFF series. There are no
zip, tar, 7z, nrrd, dcm or nii files, no hidden files, no second series and no second
filename prefix anywhere under data/scans/. data/meshes/ is empty.

| Animal | Media id | TIFF prefix (one series) | Slices on disk (index run, gaps) | TIFF bytes on disk | Manifest file_size_all (bytes) | disk / manifest | Voxel (mm) | Slices x voxel (mm) |
|---|---|---|---|---|---|---|---|---|
| GMOH_3185 | 000016940 | Fused#### | 4967 (0..4966, 0 gaps) | 11,679,701,820 | 758,864,350 | 15.39 | 0.05655 | 280.9 |
| HGG_1353 | 000035407 | Yapuncich_DLC_1353f_Hapalemur_griseus_upper_ | 1997 (10000..11996, 0 gaps) | 3,886,316,264 | 3,753,783,240 | 1.035 | 0.09982 | 199.3 |
| LCAT_6848 | 000020293 | Fused_Fused_DLC_6848m_Lemur_catta_upper_ZSTACK | 2680 (0..2679, 0 gaps) | 3,728,901,150 | 3,739,637,858 | 0.997 | 0.11020 | 295.3 |
| LTAR_1902 | 000039783 | Fused_Aguilar_Loris1_full | 1941 (0..1940, 0 gaps) | 934,473,466 | 954,858,502 | 0.979 | 0.06909 | 134.1 |
| MMUR_7019 | 000020937 | Fused_DLC_7019m_Microcebus_murinus_lower_ZSTACK_DLC_7019m_Microcebus_murinus_upper_ZSTACK | 633 (0..632, 0 gaps) | 702,755,122 | 719,828,607 | 0.976 | 0.03530 | 22.3 |

What the manifests say (identical wording unless noted):

- title: "Full Body [CTImageSeries] [Etc]"; part: "Full Body"; media_type: "Volumetric Image
  Series"; short_description: "Zipped Tiff Stack"; status: "Included".
- file_name, file_size, number_of_images_in_set, slice_thickness, media_parent_id and
  bounding_box_x/y/z are EMPTY in all five manifests. So the manifest gives no expected
  slice count and no stated scan dimensions. The only size field is file_size_all (the zip).
- No manifest has any "part 1 of 2", "upper" or "lower" wording. The words "upper" and
  "lower" appear only in the TIFF file names.
- HGG_1353 description ends: "Migrated MorphoSource 1 Media Group Description: Reverse Chirality".
- LTAR_1902 description: "Migrated MorphoSource 1 Media Group Title: microCT Volume File ...
  Migrated MorphoSource 1 Media Group Description: Iodine stained specimen. Reverse chirality."
- GMOH, LCAT and MMUR descriptions say only "Zipped Tiff Stack".

How completeness was judged: with no expected slice count in the manifest, the test is
(1) an unbroken index run and (2) TIFF bytes on disk against file_size_all. For HGG, LCAT,
LTAR and MMUR the TIFFs vary in size (compressed TIFFs) and total 0.98 to 1.04 of the
published zip size, which is what a fully extracted zip looks like. For GMOH every TIFF has
the same size (uncompressed), so the 15x ratio says nothing either way; its index run is
unbroken and it spans 281 mm.

### Verdicts

- HGG_1353: COMPLETE DOWNLOAD of a PARTIAL MEDIA file. Disk holds everything the 3.75 GB
  media file contains (ratio 1.035, no gaps), but every slice is named "..._upper_" and the
  indices start at 10000. The manifest still calls it part "Full Body" and names no second
  file. There is no "lower" series on disk. A lower-body stack, if one exists, is a different
  media record that was not downloaded; this was not looked up.
- MMUR_7019: COMPLETE DOWNLOAD of a PARTIAL MEDIA file. Disk matches the 0.72 GB media file
  (ratio 0.976, no gaps). 633 slices at the manifest's 0.0353 mm z spacing is 22.3 mm, far
  short of a whole animal, although the manifest says part "Full Body" and the file name says
  lower and upper stacks were fused. Nothing more is on disk. The mismatch between the
  "Full Body" label and 22 mm is in the published media or its metadata, not in the download.
- LTAR_1902: COMPLETE DOWNLOAD of STAINED MEDIA. Disk matches the 0.95 GB media file (ratio
  0.979, no gaps) and the series is named "full". The deciding manifest field is the
  description: "Iodine stained specimen."
- GMOH_3185: COMPLETE as far as can be told (unbroken 0..4966, 281 mm; size test not usable).
- LCAT_6848: COMPLETE DOWNLOAD (ratio 0.997, no gaps). FLAG: the series is named
  "..._upper_ZSTACK", the same word that marks HGG's cut-off stack. The manifest says "Full
  Body". Landmarks down to mt4 were placed in this stack, so a hind limb is in the volume,
  and whether the file is the whole animal is answered in Part D (a separate image check
  found the whole animal in the volume).

Could the landmarking builders have missed data? No. There is one series per animal and
nothing unextracted.

## Part C. Published bone lengths

Every number below was read on the opened page or file, not taken from memory.

| Species | Bone | Published value (mm) | Sample | Source | URL | Quote |
|---|---|---|---|---|---|---|
| Galago moholi | femur length | 62.83 (species mean) | n not given; listed mass 160 g | Dagosto, Gebo & Beard 1999, Ann. Carnegie Mus. 68(3):175-211, Table 3 | https://archive.org/stream/biostor-214811/biostor-214811_djvu.txt | "Measurements (in mm unless noted otherwise; species means are given)" |
| Galago moholi | tibia length | 57.52 (species mean) | same | same | same | same table; rows "Femur length" and "Tibia length", column "Galago moholi" |
| Galago moholi | calcaneus length (C1) | 28.19 (species mean) | same | same | same | same table, row "C1" (Table 2 labels C1 "length") |
| Galago moholi | metatarsal or foot | no published value found | | | | |
| Lemur catta | femur length | 144.6 mean, SD 2.8, range 140.2-149.0 | n = 10 | Makungu et al. 2014, Anat. Histol. Embryol. 43(3):190-202, Table 1 (doi:10.1111/ahe.12061) | http://web.archive.org/web/20240530053752/https://repository.up.ac.za/bitstream/handle/2263/41272/Makungu_Osteology_2014.pdf | "Radiographic measurements (cm) not compensated for magnification" |
| Lemur catta | tibia length | 137.3 mean, SD 3.2, range 132.5-142.0 | n = 11 | same | same | same table |
| Lemur catta | fourth metatarsal (MT4) length | 31.3 mean, SD 1.2, range 29.0-33.0 | n = 12 | same, Table 3 | same | "Radiographic measurement (cm) not compensated for magnification of short bones" |
| Lemur catta | calcaneus length | 26.7 mean, SD 1.3, range 25.0-29.0 | n = 12 | same, Table 3 | same | same table |
| Loris tardigradus | femur length | 64.77 (one specimen) | n = 1, RCS No. 4633, labelled "Loris gracilis"; sex, age, mass not given | Mivart 1867, Phil. Trans. R. Soc. Lond. 157:299-429 (paper not opened), as entered in the Paleobiology Database, specimen 61398 | https://paleobiodb.org/data1.2/specs/measurements.txt?base_name=Loris%20tardigradus and https://paleobiodb.org/data1.2/specs/list.txt?base_name=Loris | "Loris" (listed as Loris gracilis in figure captions and as Stenops gracilis in the 1853 RCS "Descriptive Catalogue") |
| Loris tardigradus | tibia length | 62.99 (one specimen) | same specimen, database specimen 61399 | same | same | same record comment |
| Loris tardigradus | metatarsal or foot | no published value found | | | | |

Notes on the sources:

- Makungu et al. give the values in cm; they are converted to mm here. Sample: 14 captive
  adults, age 1.4 to 25.7 years, mass 2.1 to 3.4 kg (mean 2.97 kg). The paper says the
  "measurements obtained in this study will be slightly higher than the actual values as a
  result of the effect of magnification". It does not say by how much.
- Dagosto et al. give species means only, with no n, range or sex, and do not define tibia
  or femur length in the table.
- Both sources report whole-bone lengths. Ours are joint-centre distances (hip to knee,
  knee to ankle), which are shorter than the whole bone by definition. So a ratio a little
  below 1 is expected; how far below was not established from any source.
- Also opened, no usable length: Connour, Glander & Vincent 2000 (J. Zool.; ratios and
  regressions only, no per-species lengths); Hall-Craggs 1965 (J. Anat. 99:119-126; page
  images only, text not readable, so no value taken).
- Loris: the values are single-specimen entries in the Paleobiology Database's public data
  service, which names Mivart 1867 as the reference. The 1867 paper itself was not opened,
  and the database does not say how femur and tibia length were defined. The database lists
  the species as *Loris tardigradus* by treating "Loris gracilis" as a synonym; which of
  today's slender loris species the specimen belongs to is not stated.
- Loris, second specimen NOT used: the same database files RCS No. 4634 A (femur 72.90,
  tibia 64.77) under *Loris tardigradus*, but the record says it was labelled "Nycticebus
  tardigradus", a slow loris genus name. Because the label points to a different genus, it
  is left out of the comparison.
- Loris, also tried: fossilworks.org (403, page not opened; a search snippet showing
  averages of 68.7 and 63.9 was NOT used because the page could not be read, and those
  averages match the mean of the two specimens above); the Wayback Machine copy (429);
  loris-conservation.org limb measurement standards (definitions only, no values);
  Dagosto et al. 1999 Table 3 (no loris column). The likely primary source, Demes & Jungers
  1989 (Folia Primatol., long bones of lorises), was not readable.
- core.ac.uk, Wiley and ResearchGate copies of Makungu et al. returned 403, and the live
  University of Pretoria repository returned 500; the Wayback Machine copy of the
  repository PDF was read instead.

### Our measurements against the published values

Ours are from results/segment_lengths.csv.

| Animal | Segment | Ours (mm) | Published (mm) | Ours / published | Inside published range? |
|---|---|---|---|---|---|
| GMOH_3185 | L1 vs femur | 58.09 | 62.83 | 0.925 | no range published |
| GMOH_3185 | L2 vs tibia | 54.65 | 57.52 | 0.950 | no range published |
| GMOH_3185 | L1 + L2 | 112.74 | 120.35 | 0.937 | |
| LCAT_6848 | L1 vs femur | 124.86 | 144.6 (140.2-149.0) | 0.863 | NO: 15.3 mm below the minimum (0.891 of it) |
| LCAT_6848 | L2 vs tibia | 125.54 | 137.3 (132.5-142.0) | 0.914 | NO: 7.0 mm below the minimum (0.947 of it) |
| LCAT_6848 | L1 + L2 | 250.40 | 281.9 | 0.888 | |
| LTAR_1902 | L1 vs femur | 65.08 | 64.77 (one specimen) | 1.005 | no range published |
| LTAR_1902 | L2 vs tibia | 64.64 | 62.99 (one specimen) | 1.026 | no range published |
| LTAR_1902 | L1 + L2 | 129.72 | 127.76 | 1.015 | |

LTAR differs from the other two: its joint-centre distances are 0.5% and 2.6% ABOVE the
one published specimen's whole-bone lengths, where GMOH and LCAT are below. A joint-centre
distance should be shorter than the whole bone of the same animal, so either DLC 1902 was a
larger animal than the 1867 specimen or the landmarks run long. One specimen of unknown
sex, mass and subspecies cannot separate the two. Tibia / femur ratio for the loris:
published specimen 0.973, ours (L2 / L1) 0.993.

Tibia / femur ratio: published G. moholi 0.915, ours (L2 / L1) 0.941. Published L. catta
0.950, ours 1.005. In LCAT our lower segment is longer than our upper segment, the reverse
of the published means.

L3 (ankle to far end of mt4) has no published equivalent. For reference only: LCAT L3 is
46.56 mm against a published MT4 of 31.3 mm; GMOH L3 is 31.28 mm against a published
calcaneus length of 28.19 mm. No published G. moholi metatarsal length was found, so GMOH
L3 was not evaluated.

### The three animals (DLC Animal List and Weight File, 05Feb2019 release)

| DLC id | Taxon | Sex | DOB | DOD | AgeAtDeath_y | Last four weights (g) | Age at those weights (y) | DLC Age_Category |
|---|---|---|---|---|---|---|---|---|
| 6848 | LCAT | M | 25Mar2000 | 07Oct2011 | 11.54 | 2700, 2630, 2680, 2880 | 11.23, 11.27, 11.35, 11.54 | adult |
| 3185 | GMOH | M | 09Aug2002 | 12May2009 | 6.76 | 160, 168, 166, 153 | 5.99, 6.45, 6.61, 6.75 | adult |
| 1902 | LTAR | F | 08Apr1985 | 27Apr1996 | 11.06 | 195, 205, 222, 246 | 10.57, 10.67, 10.78, 10.92 | adult |

By age, all three were adults at death (11.54 y, 6.76 y and 11.06 y; the DLC file classes
every one of those last weights as "adult"). All three were captive born, not hybrids.
6848's last weights (2.63 to 2.88 kg) lie inside the mass range of the Makungu sample (2.1
to 3.4 kg), and 3185's (153 to 168 g) are close to the 160 g listed by Dagosto et al.

1902 (row added with Part E): the DLC file flags the first three of its last four weights
(195, 205, 222 g) as pregnant and the last (246 g) as not pregnant. The mass used in the
model, 0.172 kg, is the median of its 20 adult non-pregnant weights (the SPEC rule), so it
is below these last weights; the mean of all 60 of its recorded weights is 184.7 g. The
1867 comparison specimen has no recorded mass, so this does not settle the L1 and L2
question above.

### Conclusion

- GMOH: L1 and L2 are 5 to 8% below published whole-bone means. With joint-centre
  distances this is the expected direction; no range is published to test against.
- LCAT: L1 and L2 are 9 to 14% below the published means and below the published minima,
  and the femur is the more affected (0.86 against 0.91 for the tibia). The published values
  are inflated by an unstated radiographic magnification and measure whole bones, which
  explains part of the gap, but LCAT's gap is about 5 points larger than GMOH's. Yes, the
  LCAT leg measures short against the one published sample found, most of all L1. Age and
  body mass do not mark 6848 as a small or young animal.
- This check cannot tell a short animal from a misplaced hip or knee landmark. The reversed
  tibia / femur ratio and the "upper" file name are the two things to look at first.
- The comparison rests on one published sample per species.

## Part D. Audit part 2 (2026-12-13): LTAR measured, and an independent image check

### LTAR_1902 landmarked on the stained scan

Bone-threshold projections show nothing on this iodine-stained scan. Two independent
builders placed the four points from single slices and thin-slab images instead (round 1 on
axis-aligned single slices; round 2 on planes rotated 30 degrees). Notes: logs/ltar_study.log,
logs/ltar_r1.log, logs/ltar_r2.log. Comparison output: logs/final_segment_lengths.log.

| Segment | Round 1 (mm) | Round 2 (mm) | Difference | Mean (mm) |
|---|---|---|---|---|
| L1 hip to knee | 65.12 | 65.04 | 0.11% | 65.08 |
| L2 knee to ankle | 64.72 | 64.55 | 0.27% | 64.64 |
| L3 ankle to mt4 | 18.90 | 18.05 | 4.65% | 18.48 |

Status: ok on the first comparison (all three rules met), so no retry was needed. L3 passes
narrowly: 4.65% against a 5% limit. Both rounds counted five metatarsals and numbered the
fourth from the hallux. The builders rated mt4 medium (round 1) and low to medium (round 2)
confidence, and the ankle medium in both; round 2 notes a second joint line about 1.3 mm
from the one it used. The ankle and mt4 are the least certain points of this animal.

Overlay images (local only, not committed): results/landmark_review/LTAR_1902.png (mean
projection of the whole scan) and LTAR_1902_leg.png (mean projections of the leg box and
single slices through each landmark). Builder's reading of them: the three lines follow
the thigh, shank and foot of one folded hind limb. The hip point sits in the centre of a
round head inside a socket. The knee point sits in the middle of the rounded knee
mass; the bone ends are not crisp in these slices. The ankle point sits at the bend between shank and foot, but the
joint line itself is not clear at this image size. The mt4 point sits inside the forefoot;
these images do not show a metatarsal head clearly enough to confirm it. This is an AI
reading of AI-placed points, not a human check.

### Independent image check of GMOH and LCAT (relayed)

The items in this subsection were reported by a separate AI check and passed to the builder
by the Director. The builder did not re-run them and they are not in any results CSV.

- Hind-limb identity: the LCAT_6848 and GMOH_3185 landmarks are on HIND limbs (pelvis with
  obturator foramina, patella, fibula and calcaneus seen). The whole LCAT animal is in the
  volume, folded, with both half-pelves present; one hind limb was traced. This answers the
  "upper" file-name flag in Part B for LCAT.
- LCAT whole-bone lengths estimated from the images by that check: femur about 133 mm,
  tibia about 131 mm. Against our joint-centre L1 of 124.86 mm that is about 8 mm, so
  roughly 8 of the 19.7 mm gap to the published femur mean (144.6 mm) comes from the
  joint-centre definition. The rest (about 133 against a published minimum of 140.2 mm)
  means a smaller animal or a slightly low voxel scale. This is not resolved.

## Part E. Independent AI check of LTAR_1902 (2026-12-13, relayed)

This part records the outcome of an independent AI check of the LTAR_1902 landmarks, made by
a separate AI checker on images of the stained scan on 2026-12-13, after both rounds were
final. It was passed to the builder by the Director. The builder did not re-run it, it is
not in any results CSV, and no landmark was placed or moved because of it. It is not a human
check.

Verdict: PASS WITH CAVEATS. LTAR_1902 counts as measured.

- Limb identity: hind limb. The checker traced one connected chain: a spherical femoral
  head in a deep socket at the tail end of the trunk, a single-bone thigh, a shank with one
  dominant bone and a much thinner second bone, then a heel, tarsus and five rays with a
  divergent hallux. The chain is separate from the forelimb.
- Hip: both rounds are at the centre of the femoral head, within 0.3 mm.
- Knee: both rounds are on the band between the femoral condyle and the tibial plateau.
  Uncertainty about 0.5 mm.
- Ankle: both rounds are on the distal face of the tibia. Uncertainty about 0.5 mm. The
  second joint line that round 2 noted (Part D) lies between tarsal bones (intertarsal);
  neither round used it.
- mt4: both rounds are on the fourth ray counted from the hallux. Round 1 is near the centre
  of the metatarsal head; round 2 is about 0.9 mm proximal, at the head/neck. That offset is
  the whole of the L3 difference between rounds. A wrong ray would change L3 by 0.3 mm or
  less. Total mt4 uncertainty is at most about 1.6 mm, roughly 1% of leg length.

| Landmark | Distance between round 1 and round 2 (mm) |
|---|---|
| hip | 0.15 |
| knee | 0.44 |
| ankle | 0.55 |
| mt4 | 0.88 |

Caveats:

- The L3 agreement has a thin margin: 4.65% against the 5% limit.
- No patella or fibular head was positively identified, and the acetabular bone is not crisp.
- The scan manifest says "Reverse chirality" (Part B), so "left" in the scan may be the
  animal's right. This does not affect lengths.
- The joint-centre L1 and L2 imply whole bones roughly 3 to 5% longer than the single 1867
  museum specimen in Part C. This is unexplained: individual size, voxel scale, or that
  specimen's species identity.

Not done: the checker suggested optionally re-placing round 2's mt4 to widen the L3 margin.
This was NOT done. Moving a point to improve agreement after seeing both rounds would be
tuning, so both rounds stand as placed and the 4.65% is reported as it is.
