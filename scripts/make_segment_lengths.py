#!/usr/bin/env python
"""Compare landmark rounds and write results/segment_lengths.csv (SPEC M2).

Run with .venv/bin/python. Reads data/landmarks/*.mrk.json and never writes
there. Lengths in the CSV are metres (mean of the two rounds), mass in kg,
rel_leg_length in m kg^(-1/3). The printed comparison is in mm.
"""
from pathlib import Path

from leapsim import measure
from leapsim.data import load_weights

REPO = Path(__file__).resolve().parents[1]
LANDMARKS = REPO / "data" / "landmarks"
WEIGHTS = REPO / "data" / "dlc" / "DataRecord_3_DLC_Weight_File_05Feb2019.csv"
OUT_CSV = REPO / "results" / "segment_lengths.csv"
REVIEW = REPO / "results" / "landmark_review"

# Why a scan could not be landmarked (scan inventory: results/landmark_checks.md).
BLOCKED_REASONS = {
    "HGG_1353": "Complete download of a partial scan. Every slice of the published media file is "
                "named \"upper\" and the tibiae are cut off at the last slice, so there is no ankle "
                "or foot. A different scan is needed.",
    "MMUR_7019": "Complete download of a partial scan. The published media file has 633 slices, "
                 "which is 22 mm of the animal, with no hind limb in it. A different scan is needed.",
}


def write_blocked(df, path):
    lines = ["# Blocked animals (Milestone 2)", "",
             "No hip, knee, ankle or mt4 landmark was saved for these animals.", ""]
    for _, row in df[df["status"] == "blocked"].iterrows():
        name = f"{row.taxon}_{row.dlc_id}"
        reason = BLOCKED_REASONS.get(name, "A round file is missing in data/landmarks/.")
        lines.append(f"- {name}: {reason}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def main():
    df = measure.build_segment_table(LANDMARKS, load_weights(WEIGHTS), measure.ANIMALS)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    write_blocked(df, REVIEW / "blocked.md")

    fails = []
    for _, row in df.iterrows():
        name = f"{row.taxon}_{row.dlc_id}"
        print(f"\n== {name}: {row.status}")
        if row.status == "blocked":
            print(f"   {BLOCKED_REASONS.get(name, 'round file missing')}")
            continue
        lm1, lm2 = (measure.load_landmarks(LANDMARKS / f"{name}_r{k}.mrk.json") for k in (1, 2))
        c = measure.compare_rounds(lm1, lm2)
        for seg, s in c["segments"].items():
            print(f"   {seg}: r1 {s['r1_mm']:7.2f} mm, r2 {s['r2_mm']:7.2f} mm, "
                  f"diff {s['pct_diff']:5.2f} %")
        print(f"   L1/L2: r1 {c['L1_over_L2']['r1']:.3f}, r2 {c['L1_over_L2']['r2']:.3f}")
        print(f"   rules: agree_5pct={c['agree_5pct']} in_5_250mm={c['in_5_250mm']} "
              f"ratio_ok={c['ratio_ok']}")
        print(f"   mean L1 {row.L1_m:.4f} m, L2 {row.L2_m:.4f} m, L3 {row.L3_m:.4f} m, "
              f"L {row.L_m:.4f} m, mass {row.mass_kg:.3f} kg, "
              f"L/m^(1/3) {row.rel_leg_length:.4f} m kg^-1/3")
        print("   per-point detail (mm):")
        for l in measure.LABELS:
            a, b = lm1[l], lm2[l]
            print(f"     {l:5s} r1 ({a[0]:7.2f},{a[1]:7.2f},{a[2]:7.2f})  "
                  f"r2 ({b[0]:7.2f},{b[1]:7.2f},{b[2]:7.2f})  "
                  f"moved {c['displacement_mm'][l]:6.2f} mm")
        if row.status == "fail":
            fails.append((name, c["most_moved"], c["displacement_mm"][c["most_moved"]]))

    print("\n== redo list (most-moved point per failing animal)")
    for name, label, d in fails:
        print(f"   {name}: {label} moved {d:.2f} mm")
    if not fails:
        print("   none")
    print(f"\nwrote {OUT_CSV}\nwrote {REVIEW / 'blocked.md'}")


if __name__ == "__main__":
    main()
