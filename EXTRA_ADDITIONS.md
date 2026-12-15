# Extra additions: how to run everything, step by step

This guide is for someone who has only the GitHub link. It goes from "nothing installed" to
"I re-placed the landmarks on the CT scans and rebuilt every result".

- Sections A, E and H need no downloads beyond the repository. H is the simulator page.
- Sections B, C and D need the CT scans (about 21 GB, free MorphoSource account).
- `README.md` explains what the project is and what the numbers mean. This file only
  explains how to run it.

Every command below was run while writing this guide (2026-12-14, macOS, Python 3.13.9),
except the few marked "not run here". Commands are for macOS and Linux. Run them from the
repository folder.

---

## A. What you get with no extra downloads

You need `git` and Python 3.10 or newer (`pyproject.toml` says `>=3.10`).

1. Get the code and go into the folder.

   ```
   git clone <the GitHub link you were given>
   cd lemur-leap-sim
   ```

2. Make a private Python environment and switch it on.

   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   On Windows the second line is `.venv\Scripts\activate` (not run here; this guide was
   only tested on macOS).

3. Install the project. This also installs numpy, scipy, pandas, matplotlib and pytest.

   ```
   pip install -e .
   ```

4. Rebuild every result.

   ```
   python -m leapsim.run_all
   ```

   It prints one `wrote ...` line per file and ends with a `Summary` block. It does not use
   the network and never reads the CT scans.

5. Run the tests.

   ```
   pytest
   ```

**What you should see.** On a fresh clone without the scans and without the optional
extras: `780 passed, 12 skipped`. `pytest -rs` lists the reason for each skip:

- 5 read the voxel size from each scan's `media-manifest-*.csv`, which only arrives with the
  scan download (section B);
- 2 write a real `.mp4` and need the optional extra `video`;
- 5 build a real `.xlsx` workbook and need the optional extra `excel`.

With both extras installed (section H) those 7 run as well: `713 passed, 5 skipped`.

**Where the outputs land.** All in `results/`:

- `segment_lengths.csv` (rebuilt from `data/landmarks/` and `data/dlc/`)
- `species_comparison.csv`, `published_leaps.csv`
- `exp1_swap`, `exp2_sensitivity`, `exp3_scatter` (each a `.csv` and a `.png`)
- `leaps.gif`, `leaps.png`
- `leap_simulator.gif`, `leap_simulator_table.csv` (the simulator, section H)

After step 4 on a fresh clone, `git status` shows no changes: the rebuilt files are
identical to the committed ones. `results/leap_simulator.mp4` is committed too, but
`run_all` writes it only when the optional extra `video` is installed; without the extra
it prints a line starting `OPTIONAL, not written:` and leaves the file alone. An `ffmpeg`
that happens to be on your computer is not used. With the extra installed the `.mp4` is rewritten, and because its bytes depend
on the `ffmpeg` build, `git status` may then show that one file as changed.

---

## B. Getting the CT scans

You only need this for sections C and D. `README.md`, "Getting the CT scans", has the same
table; `data/README.md` has the terms and the citation text.

1. Make a free account on MorphoSource (www.MorphoSource.org).
2. For each of the five animals below, open the DOI link, and download the media file
   titled **Full Body [CTImageSeries] [Etc]**. MorphoSource asks you to accept its usage
   agreement for each download.
3. Unpack each download into its own folder under `data/scans/`, named exactly as in the
   table, so that it looks like this:

   ```
   data/scans/<TAXON>_<DLCID>/media-manifest-<something>.csv
   data/scans/<TAXON>_<DLCID>/Media <media ID> - Full Body CTImageSeries Etc/<slices>.tif
   ```

   The TIFF slices may also sit one subfolder deeper inside the `Media ...` folder; the
   code accepts both.

4. Make sure the `media-manifest-*.csv` that came with the download sits directly in the
   scan folder, and that there is **exactly one** manifest CSV per folder. The code reads
   the voxel size from it. (Our downloads also contained a manifest `.xlsx` and a usage
   agreement PDF. Leave them there; they do no harm.)

| Folder | Species | Media ID | DOI | TIFF slices | First slice file name | Voxel (mm) | Size (GB) |
|--------|---------|----------|-----|-------------|-----------------------|------------|-----------|
| `data/scans/GMOH_3185/` | *Galago moholi* | 000016940 | https://doi.org/10.17602/M2/M16940 | 4967 | `Fused0000.tif` | 0.05655 | 11.7 |
| `data/scans/HGG_1353/` | *Hapalemur griseus* | 000035407 | https://doi.org/10.17602/M2/M35407 | 1997 | `Yapuncich_DLC_1353f_Hapalemur_griseus_upper_00010000.tif` | 0.09982 | 3.9 |
| `data/scans/LCAT_6848/` | *Lemur catta* | 000020293 | https://doi.org/10.17602/M2/M20293 | 2680 | `Fused_Fused_DLC_6848m_Lemur_catta_upper_ZSTACK00000000.tif` | 0.11020 | 3.7 |
| `data/scans/LTAR_1902/` | *Loris tardigradus* | 000039783 | https://doi.org/10.17602/M2/M39783 | 1941 | `Fused_Aguilar_Loris1_full0000.tif` | 0.06909 | 0.9 |
| `data/scans/MMUR_7019/` | *Microcebus murinus* | 000020937 | https://doi.org/10.17602/M2/M20937 | 633 | `Fused_DLC_7019m_Microcebus_murinus_lower_ZSTACK_..._upper_ZSTACK00000000.tif` | 0.03530 | 0.7 |

Slice counts, file names, voxel sizes and sizes are those of the copies used for this
project. The MMUR file name is shortened in the table.

**Disk space.** About 20.9 GB unpacked for all five. Allow extra room for the downloaded
archives while you unpack them (their size was not measured here).

**Which ones do you really need?** Only GMOH, LCAT and LTAR were measured. HGG and MMUR are
partial scans (section F). You need them only if you want all 5 skipped tests to run.

**Rules that come with the scans** (summary; the exact clauses are quoted in
`data/README.md`):

- Non-commercial use only, unless the Duke Lemur Center approves.
- Do not re-share or re-upload anything you downloaded to another public place.
- **Never commit anything under `data/scans/`.** `.gitignore` already excludes that folder;
  do not override it.

Not run here: the account sign-up and the download clicks themselves (this guide's author
worked from scans that were already on disk).

---

## C. Checking the data is in place

```
python scripts/check_data.py
```

It only lists file names. It never opens a scan and always finishes without an error.

A good result, for each of the five scan folders, is four `PRESENT` lines like these:

```
PRESENT  data/scans/GMOH_3185/
PRESENT  data/scans/GMOH_3185/media-manifest-<something>.csv  [1 manifest csv]
PRESENT  data/scans/GMOH_3185/ms_usage_std_comm_no_rearc_ms_3d_limited.pdf  [usage agreement]
PRESENT  data/scans/GMOH_3185/Media 000016940 - Full Body CTImageSeries Etc/  [TIFF count = 4967]
```

Check that `[1 manifest csv]` says 1 and that each TIFF count matches the table in
section B.

Some `MISSING` lines are normal and can be ignored:

- The four landmark files for `HGG_1353` and `MMUR_7019` (those animals were never
  measured).
- The two `data/dlc/README_for_DataRecord_*.docx` files (not in the repository; get them
  from the Dryad page if you want them).
- A usage agreement PDF, if your download did not include one.

For reference: a fresh clone with no scans ends with
`SUMMARY: 8 present, 26 missing, 34 checked`. The machine this project was built on, with
everything in place, ends with `SUMMARY: 30 present, 4 missing, 34 checked`.

Then run the tests again:

```
pytest
```

With all five scan folders in place the 5 voxel tests run: `785 passed, 7 skipped` without
the optional extras, `792 passed` with nothing skipped when both extras are installed.

---

## D. Re-doing the landmarks

The tool is `scripts/lm_tool.py`. It makes PNG pictures of a scan, you read positions off
the mm tick marks, and it saves four points per leg: `hip`, `knee`, `ankle`, `mt4`
(definitions in `README.md`, "Leg lengths"). See every option with:

```
python scripts/lm_tool.py --help
python scripts/lm_tool.py crop --help
```

### Coordinates

Every point is `(x, y, z)` in mm, where x = column x voxel size, y = row x voxel size,
z = slice number x voxel size, counted in the original full-resolution stack. Each picture
has these mm values on its axes, and three views are written per command: `_xy`, `_xz` and
`_yz`. You need two views at right angles to get all three numbers for one point.

### The steps, with GMOH_3185 as the example

The examples write to `results/landmark_review/work/guide/`. Git ignores everything under
`results/landmark_review/work/`, so nothing here can end up in a commit. Each command
prints the paths of the files it wrote.

1. **overview**: the whole skeleton, seen along the three scan axes.

   ```
   python scripts/lm_tool.py overview data/scans/GMOH_3185 --out-dir results/landmark_review/work/guide --voxel 0.15
   ```

   `--voxel` is the detail level you ask for, in mm. The tool reads only every Nth slice and
   pixel to get close to it (here it reported an effective voxel of 0.16966 mm and loaded
   433.5 MB). Use about 0.15 for GMOH, MMUR and LTAR and about 0.3 for HGG and LCAT.

2. **rotated**: the same, turned by an angle. Round 2 uses views rotated about 30 degrees.

   ```
   python scripts/lm_tool.py rotated data/scans/GMOH_3185 --out-dir results/landmark_review/work/guide --voxel 0.15 --deg 30 --axis z
   ```

   It prints a line like
   `rotation: 30 deg about z through center 37.2405 50.3892 140.3942 mm (use with 'tomm')`.
   Keep that centre for step 5.

3. **crop**: a small box around one joint at finer detail. `--center` is the rough
   position you read off the overview; `--size` is the box width in mm (one number, or
   three for x y z).

   ```
   python scripts/lm_tool.py crop data/scans/GMOH_3185 --out-dir results/landmark_review/work/guide --voxel 0.06 --center 30.1 29.5 139.5 --size 20
   ```

   Add `--tag some_name` to each command to keep its pictures apart; without it a second
   `crop` overwrites the first one's files.

4. **mark**: draw your candidate points on a view to check them. Repeat steps 3 and 4
   until each point sits on its joint. Give `--center` and `--size` as well to mark a crop.

   ```
   python scripts/lm_tool.py mark data/scans/GMOH_3185 --out-dir results/landmark_review/work/guide --voxel 0.15 --hip 30.1 29.5 139.5 --knee 61.5 64.8 173.0 --ankle 35.8 31.9 207.9 --mt4 47.6 42.5 234.2
   ```

   (The four positions in this example are the committed round 1 points for GMOH, used here
   only to show the command.)

5. **tomm**: a position read off a *rotated* picture is in the rotated frame. Convert it
   back before saving. Use the same `--deg`, `--axis` and the centre printed in step 2.

   ```
   python scripts/lm_tool.py tomm --deg 30 --axis z --center 37.2405 50.3892 140.3942 --point 41.5 28.7 139.5
   ```

   This printed `30.0847 29.4761 139.5000`, which is the position in the normal
   convention.

6. **save**: write the four points to a 3D Slicer markups file. All four are required.
   This practice command writes to the ignored work folder:

   ```
   python scripts/lm_tool.py save data/scans/GMOH_3185 --out-dir results/landmark_review/work/guide --round 1 --side unknown --hip 30.1 29.5 139.5 --knee 61.5 64.8 173.0 --ankle 35.8 31.9 207.9 --mt4 47.6 42.5 234.2
   ```

   It prints the file path and the three segment lengths
   (`L1 57.92 mm, L2 54.41 mm, L3 30.71 mm` for these points).

   To save for real, leave out `--out-dir`; the default is `data/landmarks/`. The tool
   refuses to replace an existing file unless you add `--overwrite`. Neither of those two
   variants was run for this guide, because they would change the project's committed
   landmarks. Replacing a file in `data/landmarks/` changes every result (section E), so
   keep a copy of the old file first.

7. **overlay**: the review picture with round 1 (red) and round 2 (yellow) points drawn on
   the skeleton. It reads the two files in `data/landmarks/` unless you pass
   `--landmarks-dir`, `--r1` or `--r2`.

   ```
   python scripts/lm_tool.py overlay data/scans/GMOH_3185 --out-dir results/landmark_review/work/guide --voxel 0.15
   python scripts/lm_tool.py overlay data/scans/GMOH_3185 --out-dir results/landmark_review/work/guide --voxel 0.15 --leg-margin 10
   ```

   The first writes `GMOH_3185.png` (whole animal). The second writes `GMOH_3185_leg.png`
   (only the box around the points plus a 10 mm margin). Without `--out-dir` the pictures
   go to `results/landmark_review/` and replace the committed ones.

### The rules for a valid measurement

These are the project's rules (SPEC.md, sections 3c and M2). Do not loosen them.

- **Two independent rounds per animal.** Round 1 uses views along the scan axes. Round 2
  uses views rotated about 30 degrees and must be done without looking at round 1's
  coordinates (ideally by a different person).
- The two rounds must agree within **5%** on every segment (L1, L2, L3).
- Every segment must be between **5 mm and 250 mm**.
- **L1 / L2** must be between **0.6 and 1.5**.
- If an animal fails, redo only the point that moved most between the rounds, blind to the
  old coordinates. At most **2 retries** per animal. If it still fails, the animal is
  **blocked**: it gets no lengths and no model result.
- Never guess a point. If a joint cannot be seen clearly, the animal is blocked.
- Never move a point just to make the two rounds agree.

Section E shows the command that checks these rules and names the point to redo.

### The stained scan (LTAR_1902)

The loris scan is iodine-stained, so bone does not stand out by brightness and the default
bone-threshold view (`--mode mip`) shows nothing useful. Use these options instead:

- `--mode mean` (average through the box) or `--mode slice` (one single slice through the
  middle of the box). `--mode minip` and `--mode raw-mip` also exist; see `--help`.
- `--window LOW HIGH` to set the grey range by hand, in raw grey units. Each command prints
  the grey-value percentiles inside the body to help you choose. Add `--window-pct` to give
  LOW and HIGH as percentiles instead.
- A thin box along the viewing direction (three `--size` values) gives a thin-slab average.
- `--invert` flips black and white. `--air` overrides the background level (see `--help`).

Examples (the centre is the committed round 1 knee, used only to show the command):

```
python scripts/lm_tool.py overview data/scans/LTAR_1902 --out-dir results/landmark_review/work/guide --voxel 0.15 --mode mean
python scripts/lm_tool.py crop data/scans/LTAR_1902 --out-dir results/landmark_review/work/guide --voxel 0.069 --center 88.5 20.2 58.6 --size 16 16 1 --mode mean --window 30 100 --tag knee_slab
python scripts/lm_tool.py crop data/scans/LTAR_1902 --out-dir results/landmark_review/work/guide --voxel 0.069 --center 88.5 20.2 58.6 --size 16 --mode slice --window 30 100 --tag knee_slice
```

The second is a 1 mm thick slab seen along z (look at its `_xy` picture). The third is
single slices through the centre of a 16 mm cube; it prints where each slice lies.

The LTAR review overlays use mean projections, a fixed window, and an extra row of single
slices through each landmark (`--joint-box`, cube width in mm):

```
python scripts/lm_tool.py overlay data/scans/LTAR_1902 --out-dir results/landmark_review/work/guide --voxel 0.3 --mode mean
python scripts/lm_tool.py overlay data/scans/LTAR_1902 --out-dir results/landmark_review/work/guide --voxel 0.15 --leg-margin 10 --mode mean --window 15 115 --joint-box 16 --joint-voxel 0.069
```

On the stained scan, count all five metatarsals and number the fourth from the hallux (big
toe), as both original rounds did.

### Memory guard

The tool never loads a full-resolution stack. It refuses any load over 1.5 GB and stops
with a `MemoryError` (text in section G). If that happens, use a larger `--voxel`, or a
smaller box (`crop` with a smaller `--size`, or `overlay` with a smaller `--leg-margin`).
For example, a GMOH leg overlay at `--voxel 0.06` was refused (1.84 GB); at `--voxel 0.15`
it ran.

### Looking at the points in 3D Slicer (not run here)

The files in `data/landmarks/` are 3D Slicer markups files (`.mrk.json`, type `Fiducial`,
units mm), so Slicer can open them and you can also place or move points there by hand.
This was not tried for this project: 3D Slicer was not used, and nothing in this section
has been tested.

Things to know before you try:

- Each file says `"coordinateSystem": "LPS"`, but the numbers are not anatomical
  directions. They are the scan-index mm described under "Coordinates" above.
- So the points can only line up with the bones if the image stack is loaded with its
  voxel spacing set to the scan's voxel size (table in section B) on all three axes, the
  origin at zero, and slices in file-name order. Whether Slicer then shows the points on
  the joints has not been checked. Look before you trust it; the overlay pictures from
  step 7 are the tested way to check a point.
- A full stack is large (GMOH is 11.7 GB). The project's own tool only ever loads
  downsampled or cropped data.
- If you save points from Slicer, the file must keep the four labels exactly `hip`, `knee`,
  `ankle`, `mt4`, in mm, in the same convention, and be named
  `<TAXON>_<DLCID>_r1.mrk.json` or `_r2.mrk.json`. The loader rejects any other label.

---

## E. Rebuilding everything after landmarks change

1. Compare the two rounds and rebuild the segment table.

   ```
   python scripts/make_segment_lengths.py
   ```

   For each animal it prints `ok`, `fail` or `blocked`, each segment's length in both rounds
   with the percent difference, and a line like
   `rules: agree_5pct=True in_5_250mm=True ratio_ok=True`. All three must be `True`. At the
   end, the "redo list" names the most-moved point for each failing animal (it says `none`
   when all pass). It writes `results/segment_lengths.csv` and
   `results/landmark_review/blocked.md`.

2. Rebuild all results from that table.

   ```
   python -m leapsim.run_all
   ```

3. Run the tests.

   ```
   pytest
   ```

With the landmarks unchanged, these three commands leave `git status` clean and the tests
give the counts of sections A and B (`792 passed` with scans and both optional extras;
`780 passed, 12 skipped` with neither scans nor extras).

If you did change a landmark, expect two things:

- Some tests pin the current numbers (for example `tests/test_takeoff.py` checks that the
  GMOH leg length is 0.14402 m within 0.1%). A real change in the landmarks will make such
  tests fail. That is the tests telling you the inputs changed, not a bug. Do not edit a
  test to hide it without understanding why it moved.
- The written reports are not regenerated: `README.md`, `results/species_comparison.md`,
  `results/experiments.md` and `results/landmark_checks.md` are written by hand
  (`run_all` says so in its summary) and would need their numbers updated.

---

## F. Known limits and what is still open

Details and numbers are in `README.md` ("Limits") and `results/landmark_checks.md`.

- **HGG_1353 and MMUR_7019 are blocked.** The published files are partial scans. In HGG
  every slice is named "upper" and the tibiae are cut off at the last slice, so there is no
  ankle or foot. MMUR has 633 slices, 22 mm of the animal, with no hind limb. To unblock
  them you need a different scan of each animal (or species) that contains one complete
  hind limb from hip to the end of the fourth metatarsal. No such scan has been identified.
- **No human has checked any landmark.** All points were placed by an AI model and
  re-examined by a separate AI check. The two rounds agreeing shows repeatability, not
  accuracy. A human review of the overlays in `results/landmark_review/` is the most
  useful thing a newcomer could do.
- **LCAT leg is short against published bone lengths.** L1 is 0.863 of the published mean
  femur and L2 is 0.914 of the published mean tibia, both below the published minimum.
  Part of the gap is the joint-centre definition; the rest is unresolved.
- **LTAR foot segment is the least certain.** The ankle and mt4 were the hardest points on
  the stained scan, and the rounds differ by 4.65% on L3, close to the 5% limit.
- **c = 0.40 is an ASSUMPTION.** It is the crouched hip-to-toe distance as a fraction of
  leg length and is the model's one assumed parameter.

---

## G. Troubleshooting

Only messages that exist in the code are listed.

| What you see | Why | Fix |
|--------------|-----|-----|
| `5 skipped` (or `12 skipped`) in the pytest summary | The scan manifests are not there: `pytest -rs` shows `scan manifest absent for <folder>` 5 times. The other 7 need the optional extras (`could not import 'openpyxl'`, `needs the optional extra 'video'`). | Normal without scans and extras. To run them, do section B and install the extras (section H). |
| `MISSING  data/scans/GMOH_3185/media-manifest-*.csv` (from `check_data.py`) | No manifest CSV directly inside that scan folder. | Move the `media-manifest-*.csv` from the download into `data/scans/GMOH_3185/`. |
| `MISSING  data/scans/GMOH_3185/Media 000016940 - .../  [TIFF count = 0]` | The stack folder is absent, or its name does not start with `Media 000016940`. | Unpack the download so the folder is `data/scans/GMOH_3185/Media 000016940 - Full Body CTImageSeries Etc/`. |
| `FileNotFoundError: no media-manifest-*.csv in data/scans/...` | A landmark command was run on a scan folder with no manifest. | Same as above. |
| `ValueError: expected exactly one media-manifest-*.csv in ..., found 2` | Two manifest CSVs in one scan folder (for example after downloading twice). | Keep one, move the other out. |
| `FileNotFoundError: no TIFF slices under data/scans/.../Media */` | No `.tif` files in the `Media ...` folder or one level below it. | Fix the folder layout (section B, step 3). |
| `MemoryError: refusing to load 2031x995x911 voxels (1.84 GB > 1.5 GB); use a coarser voxel or a crop` | The 1.5 GB guard. | Larger `--voxel`, or smaller `--size` / `--leg-margin`. |
| `ValueError: crop box centre ... size ... mm is outside the scan ...` | The `--center` is not inside the scan. | Re-read the position from the overview's mm axes (order is x y z). |
| `refusing to save: missing point(s) ['knee', 'ankle', 'mt4']; all four are required` | `save` was not given all four points. | Pass `--hip`, `--knee`, `--ankle` and `--mt4`. |
| `refusing to overwrite .../GMOH_3185_r1.mrk.json; pass --overwrite` | That round's file already exists. | Save elsewhere with `--out-dir`, or keep a copy of the old file and then use `--overwrite`. |
| `no landmark files found: ...` (from `overlay`) | Neither round's file exists for that scan. | Save at least one round first, or point to the files with `--r1` / `--r2`. |
| `SKIPPED (needs local data): results/segment_lengths.csv is used as committed; ...` (from `run_all`) | `data/landmarks/` or the two CSVs in `data/dlc/` are missing. | Restore them from the repository (`git status` will show what was deleted). |

---

## H. Using the simulator with your own animals

Needs only section A (steps 1 to 3). No scans, no internet.

1. Start the page.

   ```
   python -m leapsim.app
   ```

   It prints `leapsim.app: serving http://127.0.0.1:8765/` and opens the browser. If the
   port is taken, use `python -m leapsim.app --port 0`. Add `--no-browser` to open the
   address yourself. Stop it with Ctrl+C. It listens on this computer only.

2. On load the page plays the reference lemur (one measured ring-tailed lemur) in
   close-up: the estimated maximum leap (Model C). The controls:

   | Control | What it does |
   |---------|--------------|
   | Close-up / All models / Yours vs the lemur | What is shown: one animal's estimated maximum leap (its force-limited leap when no estimate can be made), with a faint band from the low to the high estimate; the maximum estimate beside Models A and B on one scale, with the force-limited leap as an open landing mark; your animal and the lemur in two lanes, one above the other, on one scale and one clock (after you add an animal). |
   | Restart, Play/Pause | Start again, or stop and go. Space does the same as Play/Pause. |
   | -1 frame, +1 frame | Step one frame of the 30 per second clip. The left and right arrow keys do the same; with Shift they step ten. Home goes to the start. |
   | The slider | Drag to any moment. The time is printed beside it and in the picture. |
   | Speed 0.1x / 0.25x / 1x | Slows the whole clip. The push-off is already shown in slow motion. In the close-up and in "Yours vs the lemur" the flight is slowed 2 times too; "All models" shows the flight in real time. The tag at the top left of the picture says which. |
   | Record video | Records the picture while the clip plays once, then downloads a `.mp4` or `.webm`. Press again to stop early. If the browser cannot record, the button says so; use the "Rendered by Python" link beside it. |
   | Show (All models only) | Tick or untick each model. |
   | Dark theme / Light theme | Switches the colours. |

3. Make a CSV with one animal per row. Use "Download the template" on the page, or copy
   `src/leapsim/web/template.csv`. Header names are not case-sensitive.

   | Column | Needed | Meaning | Accepted values |
   |--------|--------|---------|-----------------|
   | `name` | no | Any label. Empty becomes "row N". | up to 100 characters |
   | `mass_kg` | yes | Body mass in kg | 0.01 to 100 |
   | `L1_mm` | yes, or use `leg_length_mm` | Hip to knee, in mm | 5 to 250 |
   | `L2_mm` | yes, or use `leg_length_mm` | Knee to ankle, in mm | 5 to 250 |
   | `L3_mm` | yes, or use `leg_length_mm` | Ankle to the far end of the fourth metatarsal, in mm | 5 to 250 |
   | `leg_length_mm` | instead of the three | Total leg length in mm. It is split using the reference lemur's proportions and the row is flagged "segments assumed". | 15 to 750 |
   | `muscle_fraction` | no | Mass of the hind-limb muscles that power the leap, divided by body mass. Used by the maximum estimate (Model C). Empty: a published value for the `taxon_group` is used, or one borrowed from other species, and the row says so. | 0.01 to 0.60 |
   | `taxon_group` | no | Which published muscle fraction to use when `muscle_fraction` is empty. `bushbaby`: its own published value. `lemur` and `other`: borrowed from five other species and flagged. `loris`: no estimate, because none is published. Empty means `other`. | `bushbaby`, `lemur`, `loris`, `other` |

   The page's headline, "Estimated maximum leap", is an estimate from an energy budget, not
   a measurement. It always shows a low-high range. The values behind it are in
   `results/published_muscle.csv`; the method and its check on the bushbaby are in
   `results/maxleap.md`.

   Example:

   ```
   name,mass_kg,L1_mm,L2_mm,L3_mm
   my lemur,2.2,120,118,45
   ```

   Distances on the page are measured at the hip: the landing mark reads "hip travelled";
   the feet and hands touch down ahead of it.

   Limits: 200 rows, 2 MB. Comma, semicolon or tab separated; one separator in the whole
   file. UTF-8, Latin-1 and UTF-16 ("Unicode text") files are read. Numbers use a decimal
   point; a decimal comma (`2,76`) is read only in semicolon or tab files. A row with more
   values than the header has columns is refused.

   Excel: an `.xlsx` file with the same header row in its first sheet is read when the
   optional extra is installed: `pip install -e '.[excel]'` (adds `openpyxl`). Without it
   the page offers CSV only, and an `.xlsx` upload is answered with "openpyxl is not
   installed; save the sheet as CSV and upload that". Old `.xls` files are not read. Only the
   first 1000 rows and 64 columns of the sheet are looked at, and a workbook that unpacks
   to more than 8 MB is refused.

4. Choose the file or drop it on the box. Or type one animal into the form and press
   "Add and analyse".

5. Read the results table and the bar chart. Click a column heading to sort; "What the
   columns mean" under the table explains each one. "Play" on a row shows that animal
   beside the reference lemur. "Download results CSV" saves the table (units are in the column names).
   In that file a name starting with `=`, `+`, `-` or `` gets a leading `'`, so a
   spreadsheet shows it as text. Every row can be drawn; a leg with odd proportions (for
   example a foot longer than about a third of the leg) gets a simpler drawing, and a note
   under the picture says which drawing rule was given up. Its numbers are the same model
   numbers.

6. The crouch slider changes c between 0.30 and 0.50 and recalculates everything. c is an
   ASSUMPTION.

If the table has a problem, the page lists each one with its row and column, for example
`row 2, column mass_kg: is not a number ('heavy'); use digits with a decimal point`.
Row 1 is the first row under the header.

**Without the page.** The same analysis from the command line:

```
python -m leapsim.analyze src/leapsim/web/template.csv --out my_results
```

It writes `my_results/leap_results.csv` and `my_results/leap_comparison.gif` and prints one
line per animal.

**What the numbers mean.** Three cases per animal: force-limited (mean push force of 3 body
weights, from a published sentence, an ASSUMPTION; that force was seen in lab jumps that
this project takes to be submaximal and is not the animal's maximum, so real lemurs can leap farther), Model B and Model A (bushbaby
calibration of 27 body weights, not believable, so their distances are too long). The model
uses leg length and body mass only. The animal in the video is an illustration: only the
hip path, the planted toe and the three leg lengths come from the model. The body, arms,
head, tail and the way the leg folds are ILLUSTRATION ONLY and change no number.
`README.md` ("Read this before trusting the simulator") has the full list.

**A real video file.** Three ways:

- On the page, press "Record video". The browser records what you see and downloads it.
- `run_all` and the command above always write a GIF. To also get an `.mp4` (H.264),
  install the optional extra once: `pip install -e '.[video]'`. It adds `imageio-ffmpeg`,
  which carries its own `ffmpeg` program; nothing else is installed. An `ffmpeg` already
  on the computer is not used.
- The page's "Rendered by Python" link downloads `results/leap_simulator.mp4` (or the GIF),
  and, with your own animal selected, a GIF of it beside the lemur (a few seconds to make).

**Opening the page at a fixed moment (for screenshots).** Add these to the address; each
is optional:

| Parameter | Values | Effect |
|-----------|--------|--------|
| `t=` | 0 to 1 | Position in the clip of the view shown (0 = crouch, 0.3 = take-off of the slowest push-off in that view, 1 = end of that view's clip). The page does not play. |
| `autoplay=` | `0` | Do not start playing. Without `t=` the last frame is shown. |
| `demo=` | `template` or `invalid` | Loads the template table as if uploaded, or a small broken table to show the error list. |
| `row=` | a row number | With `demo=template`: which row to draw (default: the first). |
| `view=` | `closeup`, `models`, `versus` | Which view to show. `versus` needs `demo=template`. |
| `theme=` | `light` or `dark` | Colours. Default: the system setting. |

Example: `http://127.0.0.1:8765/?demo=template&row=3&view=versus&t=0.5&theme=dark`.

**The "Bones and inputs" tab.** The second tab at the top of the page shows what Models A
and B were built from. Pick one of the measured animals to see its two CT overlay pictures
(click a picture to enlarge it; Esc or "Close" closes it), its leg drawn to scale, its
measurements, the two landmark rounds, and, with the Model A / Model B switch, the chain of
numbers that model uses with the source of each. The crouch fraction used there is the one
set with the slider on the Simulator tab. The landmark points were placed by an AI model
and no human has checked them. The pictures are the committed files in
`results/landmark_review/`; each is shown with its citation and usage terms. On the tab
bar the left and right arrow keys move between the tabs. Address parameters for this tab:

| Parameter | Values | Effect |
|-----------|--------|--------|
| `tab=` | `bones` | Opens the "Bones and inputs" tab (so does `#bones` at the end of the address). |
| `animal=` | `GMOH_3185`, `LCAT_6848`, `LTAR_1902` | Which measured animal to show (default: the first in `results/segment_lengths.csv`). |
| `model=` | `A` or `B` | Which model's chain of numbers to show. |
| `zoom=` | `skeleton` or `leg` | Opens that picture enlarged. |

Example: `http://127.0.0.1:8765/?tab=bones&animal=LCAT_6848&model=B&theme=dark`.
