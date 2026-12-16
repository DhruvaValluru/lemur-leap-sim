"""Regenerate every result (SPEC M7). Run with: python -m leapsim.run_all

results/segment_lengths.csv is rebuilt from the committed data/landmarks/ and data/dlc/ files
(the committed CSV is used if they are missing); everything else is rebuilt from that table.
No TIFFs are read and no network is used.
"""

import sys
from pathlib import Path

from leapsim import analyze, animate, bonecompare, experiments, maxleap, measure, simvideo, takeoff

REPO = Path(__file__).resolve().parents[2]
RESULTS_DIR = experiments.RESULTS_DIR
DATA_DIR = REPO / "data"
WEIGHT_FILE = "DataRecord_3_DLC_Weight_File_05Feb2019.csv"
ANIMAL_LIST = "DataRecord_2_DLC_Animal_List_05Feb2019.csv"
SEGMENT_CSV = "segment_lengths.csv"

# Files rebuilt on every run, with or without local data, in the order they are written.
REGENERATED = (
    "species_comparison.csv", "published_leaps.csv",
    "exp1_swap.csv", "exp1_swap.png",
    "exp2_sensitivity.csv", "exp2_sensitivity.png",
    "exp3_scatter.csv", "exp3_scatter.png",
    "leaps.gif", "leaps.png",
    "leap_simulator.gif", "leap_simulator_table.csv",
    maxleap.CSV_NAME, maxleap.MD_NAME,
    bonecompare.CSV_NAME, bonecompare.PNG_NAME, bonecompare.MD_NAME,
)
SKIPPED_LINE = (
    "SKIPPED (needs local data): results/segment_lengths.csv is used as committed; rebuilding it needs "
    "data/dlc/ (DLC weight files) and data/landmarks/ (landmark files)"
)
MP4_SKIPPED_LINE = (
    "OPTIONAL, not written: results/leap_simulator.mp4 needs the optional extra \"video\" (an ffmpeg program); "
    "install it with pip install -e '.[video]'. The GIF holds the same frames."
)
OVERLAY_NOTE = (
    "results/landmark_review/ overlays (need the CT scans in data/scans/, which are not in the "
    "repository: MorphoSource usage agreement, see README 'Getting the CT scans')"
)


def local_data_present(data_dir=None):
    """True if the landmark files and both DLC CSVs needed for the segment table exist."""
    data_dir = DATA_DIR if data_dir is None else Path(data_dir)
    has_landmarks = any((data_dir / "landmarks").glob("*.mrk.json"))
    has_dlc = all((data_dir / "dlc" / name).is_file() for name in (WEIGHT_FILE, ANIMAL_LIST))
    return bool(has_landmarks and has_dlc)


def rebuild_segment_table(data_dir, out_dir):
    """Rebuild segment_lengths.csv (lengths in m, mass in kg) from landmarks and DLC weights."""
    from leapsim.data import load_weights

    weights = load_weights(data_dir / "dlc" / WEIGHT_FILE)
    df = measure.build_segment_table(data_dir / "landmarks", weights, measure.ANIMALS)
    path = out_dir / SEGMENT_CSV
    df.to_csv(path, index=False)
    return path


def run(out_dir=None, data_dir=None):
    """Regenerate the results into out_dir (default results/); return the exit code (0 = ok).

    data_dir (default data/) is looked at only for the segment table. If it has no landmark
    files or DLC CSVs, the committed results/segment_lengths.csv is used and a SKIPPED line
    is printed.
    """
    out_dir = RESULTS_DIR if out_dir is None else Path(out_dir)
    data_dir = DATA_DIR if data_dir is None else Path(data_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    c = takeoff.C_CROUCH

    print("leapsim.run_all: regenerating results")
    print(f"c = {c:.2f} is an ASSUMPTION (crouched hip-to-toe distance as a fraction of leg length).")
    rebuilt = local_data_present(data_dir)
    if rebuilt:
        path = rebuild_segment_table(data_dir, out_dir)
        print(f"wrote {path}")
        table = measure.load_segment_table(path)
    else:
        print(SKIPPED_LINE)
        table = measure.load_segment_table()
    measured = sorted(measure.ok_segment_rows(table)["taxon"])
    blocked = sorted(set(table["taxon"]) - set(measured))
    print(f"measured species: {', '.join(measured)}; not measured (no model result): {', '.join(blocked)}")

    written = []

    def wrote(path):
        written.append(Path(path).name)
        print(f"wrote {path}")

    # M5: species comparison and published values
    experiments.run_species_comparison(c, table).to_csv(out_dir / "species_comparison.csv", index=False)
    wrote(out_dir / "species_comparison.csv")
    experiments.published_table().to_csv(out_dir / "published_leaps.csv", index=False)
    wrote(out_dir / "published_leaps.csv")
    # M6: the three experiments (each writes a CSV and a PNG)
    experiments.run_swap(c, table, out_dir)
    experiments.run_sensitivity(table=table, out_dir=out_dir)
    experiments.run_scatter(c, table, out_dir)
    for name in ("exp1_swap", "exp2_sensitivity", "exp3_scatter"):
        wrote(out_dir / f"{name}.csv")
        wrote(out_dir / f"{name}.png")
    # M7: animation and static figure
    wrote(animate.make_animation(out_dir / "leaps.gif", model="B", c=c, table=table))
    wrote(animate.make_static(out_dir / "leaps.png", c=c, table=table))
    # M8: simulator video. The GIF is always written. The .mp4 (H.264) needs an ffmpeg program:
    # the optional extra "video" (imageio-ffmpeg); an ffmpeg that happens to be on the machine is
    # not used. Its bytes depend on the ffmpeg build, so it is never compared byte for byte.
    have_ffmpeg = simvideo.ffmpeg_path() is not None
    sim = simvideo.make_video(out_dir / simvideo.GIF_NAME, c=c, table=table)
    wrote(sim)
    if have_ffmpeg and sim.with_suffix(".mp4").is_file():
        print(f"wrote {sim.with_suffix('.mp4')} (same frames as the GIF; not compared byte for byte)")
    else:
        print(MP4_SKIPPED_LINE)

    # M8: the simulator's numbers for the measured animals (the upload template run through
    # leapsim.analyze), so the force-limited values quoted in the README trace to a file
    sim_table = analyze.analyze_source(analyze.template_csv(table), c)
    (out_dir / "leap_simulator_table.csv").write_text(analyze.results_csv(sim_table), encoding="utf-8")
    wrote(out_dir / "leap_simulator_table.csv")

    # M9: the maximum estimate (Model C, energy budget) with its validation and sensitivity table.
    # Its published inputs are read from the committed results/published_muscle.csv (written by hand).
    for path in maxleap.write_results(out_dir, c, table):
        wrote(path)
    for m in maxleap.measured_estimates(c, table):
        print(f"maximum estimate, {m['animal']} ({m['species']}): {m['estimate']['headline']}")
    print(maxleap.validation_line(maxleap.validation(c, table)))

    # M10: same muscle, different bones (three limits with one shared muscle for every animal)
    for path in bonecompare.write_results(out_dir, c, table):
        wrote(path)
    for a in bonecompare.compare(table, c)["animals"]:
        lim = a["common"]["central"]
        print(f"same muscle, {a['animal']} leg ({a['L_m'] * 1000:.0f} mm): leap {lim['leap_m']:.2f} m, "
              f"set by the {lim['binding_label']}")

    missing = [name for name in REGENERATED if not (out_dir / name).is_file()]
    print()
    print("Summary")
    print("Regenerated without local data: " + ", ".join(f"results/{n}" for n in written))
    if rebuilt:
        print(f"Rebuilt from the committed data/landmarks/ and data/dlc/ files: results/{SEGMENT_CSV}")
        print("Needs the CT scans (not regenerated here): " + OVERLAY_NOTE)
    else:
        print(f"Needs local data (not regenerated here): results/{SEGMENT_CSV}; " + OVERLAY_NOTE)
    print("Written by hand, not regenerated: results/species_comparison.md, results/experiments.md, "
          "results/landmark_checks.md, results/landmark_review/blocked.md, results/published_muscle.csv, README.md")
    if out_dir != RESULTS_DIR:
        print(f"Output folder for this run: {out_dir}")
    if missing:
        print("ERROR: expected output(s) missing: " + ", ".join(missing))
        return 1
    return 0


def main():
    """Regenerate every result that can be rebuilt; exit code 0 on success."""
    return run()


if __name__ == "__main__":
    sys.exit(main())
