"""Scan metadata and landmark measurements (SPEC sections 3b, 3c). M1 and M2."""
import csv
import json
from pathlib import Path

import numpy as np


def voxel_size_mm(scan_dir):
    """Voxel size in mm read from the media-manifest CSV in scan_dir."""
    scan_dir = Path(scan_dir)
    manifests = sorted(scan_dir.glob("media-manifest-*.csv"))
    if not manifests:
        raise FileNotFoundError(f"no media-manifest-*.csv in {scan_dir}")
    if len(manifests) != 1:
        raise ValueError(
            f"expected exactly one media-manifest-*.csv in {scan_dir}, found {len(manifests)}"
        )
    with open(manifests[0], newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"{manifests[0]} has no data rows")
    sizes = set()
    for row in rows:
        unit = (row.get("unit") or "").strip()
        if unit.lower() != "mm":
            raise ValueError(f"{manifests[0]}: unit is {unit!r}, expected mm")
        xyz = [float(row[f"{a}_pixel_spacing"]) for a in "xyz"]
        if min(xyz) <= 0 or (max(xyz) - min(xyz)) / min(xyz) > 0.01:
            raise ValueError(f"{manifests[0]}: voxels are not isotropic: {xyz} mm")
        sizes.add(xyz[0])
    if len(sizes) != 1:
        raise ValueError(f"{manifests[0]}: rows disagree on voxel size: {sorted(sizes)} mm")
    return sizes.pop()


LABELS = ("hip", "knee", "ankle", "mt4")


def load_landmarks(path):
    """Read a 3D Slicer .mrk.json file into {label: xyz in mm}."""
    path = Path(path)
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    try:
        markup = doc["markups"][0]
        cps = markup["controlPoints"]
    except (KeyError, IndexError, TypeError) as e:
        raise ValueError(f"{path}: no markups[0].controlPoints") from e
    units = markup.get("coordinateUnits", "mm")
    if units != "mm":
        raise ValueError(f"{path}: coordinateUnits is {units!r}, expected 'mm'")
    out = {}
    for cp in cps:
        label = cp.get("label")
        if label not in LABELS:
            raise ValueError(f"{path}: unexpected label {label!r}, expected {LABELS}")
        if label in out:
            raise ValueError(f"{path}: duplicate label {label!r}")
        pos = np.asarray(cp.get("position", []), dtype=float)
        if pos.shape != (3,) or not np.all(np.isfinite(pos)):
            raise ValueError(f"{path}: {label} has no valid xyz position")
        out[label] = pos
    missing = [l for l in LABELS if l not in out]
    if missing:
        raise ValueError(f"{path}: missing label(s) {missing}")
    return out


def segment_lengths_m(landmarks):
    """Return (L1, L2, L3) in metres: hip-knee, knee-ankle, ankle-mt4 (input mm)."""
    p = [np.asarray(landmarks[l], dtype=float) for l in LABELS]
    return tuple(float(np.linalg.norm(p[i + 1] - p[i])) / 1000.0 for i in range(3))


SEGMENTS = ("L1", "L2", "L3")
ANIMALS = (("GMOH", "3185"), ("HGG", "1353"), ("LCAT", "6848"), ("MMUR", "7019"), ("LTAR", "1902"))
AGREE_PCT = 5.0            # rounds must agree within this percentage
RANGE_MM = (5.0, 250.0)    # allowed length of each segment, mm
RATIO_L1_L2 = (0.6, 1.5)   # allowed L1 / L2


def compare_rounds(lm1, lm2):
    """Compare two landmark rounds ({label: xyz mm}) against the SPEC M2 rules.

    Returns segments {L1..L3: r1_mm, r2_mm, pct_diff} with pct_diff =
    |r1 - r2| / mean * 100, displacement_mm per label (3D, mm), most_moved
    (label with the largest displacement), max_round_diff_pct, L1_over_L2 per
    round, and booleans agree_5pct, in_5_250mm, ratio_ok (the last two need
    both rounds to pass).
    """
    r1 = [v * 1000.0 for v in segment_lengths_m(lm1)]
    r2 = [v * 1000.0 for v in segment_lengths_m(lm2)]
    segments = {}
    for name, a, b in zip(SEGMENTS, r1, r2):
        mean = (a + b) / 2.0
        pct = abs(a - b) / mean * 100.0 if mean > 0 else float("nan")
        segments[name] = {"r1_mm": a, "r2_mm": b, "pct_diff": pct}
    disp = {l: float(np.linalg.norm(np.asarray(lm1[l], float) - np.asarray(lm2[l], float)))
            for l in LABELS}
    pcts = [segments[s]["pct_diff"] for s in SEGMENTS]
    ratios = {"r1": r1[0] / r1[1] if r1[1] > 0 else float("nan"),
              "r2": r2[0] / r2[1] if r2[1] > 0 else float("nan")}
    return {
        "segments": segments,
        "displacement_mm": disp,
        "most_moved": max(LABELS, key=lambda l: disp[l]),
        "max_round_diff_pct": float(max(pcts)),
        "L1_over_L2": ratios,
        "agree_5pct": bool(all(p <= AGREE_PCT for p in pcts)),
        "in_5_250mm": bool(all(RANGE_MM[0] <= v <= RANGE_MM[1] for v in r1 + r2)),
        "ratio_ok": bool(all(RATIO_L1_L2[0] <= r <= RATIO_L1_L2[1] for r in ratios.values())),
    }


def build_segment_table(landmark_dir, weights_df, animals=ANIMALS):
    """One row per (taxon, dlc_id): mean-of-rounds segment lengths in m and status.

    status: ok (both rounds present, all rules pass), fail (both present, a
    rule fails), blocked (a round file is missing; lengths NaN). mass_kg is the
    adult mass; rel_leg_length = L_m / mass_kg ** (1/3) in m kg^(-1/3).
    """
    import pandas as pd

    from leapsim.data import adult_mass_kg

    landmark_dir = Path(landmark_dir)
    nan = float("nan")
    rows = []
    for taxon, dlc_id in animals:
        dlc_id = str(dlc_id)
        row = {"dlc_id": dlc_id, "taxon": taxon, "status": "blocked",
               "L1_m": nan, "L2_m": nan, "L3_m": nan, "L_m": nan,
               "mass_kg": adult_mass_kg(weights_df, dlc_id),
               "rel_leg_length": nan, "L1_over_L2": nan, "max_round_diff_pct": nan}
        paths = [landmark_dir / f"{taxon}_{dlc_id}_r{k}.mrk.json" for k in (1, 2)]
        if all(p.is_file() for p in paths):
            c = compare_rounds(load_landmarks(paths[0]), load_landmarks(paths[1]))
            L = [(c["segments"][s]["r1_mm"] + c["segments"][s]["r2_mm"]) / 2.0 / 1000.0
                 for s in SEGMENTS]
            passed = c["agree_5pct"] and c["in_5_250mm"] and c["ratio_ok"]
            row.update(status="ok" if passed else "fail",
                       L1_m=L[0], L2_m=L[1], L3_m=L[2], L_m=sum(L),
                       rel_leg_length=sum(L) / row["mass_kg"] ** (1.0 / 3.0),
                       L1_over_L2=L[0] / L[1],
                       max_round_diff_pct=c["max_round_diff_pct"])
        rows.append(row)
    df = pd.DataFrame(rows)
    df["dlc_id"] = df["dlc_id"].astype(object)
    return df


SEGMENT_TABLE_COLUMNS = ("dlc_id", "taxon", "status", "L1_m", "L2_m", "L3_m", "L_m", "mass_kg")
# Default table: <repo>/results/segment_lengths.csv, found from this file's location
# (src/leapsim/measure.py -> repo root), not from the current working directory.
# This works for the editable/src-layout install used here; pass path explicitly otherwise.
DEFAULT_SEGMENT_TABLE = Path(__file__).resolve().parents[2] / "results" / "segment_lengths.csv"


def load_segment_table(path=None):
    """Read the committed segment table (lengths in m, mass in kg); dlc_id is text.

    path=None reads results/segment_lengths.csv under the repo root, resolved from
    this file's location, independent of the current working directory.
    """
    import pandas as pd

    path = DEFAULT_SEGMENT_TABLE if path is None else Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"segment table not found: {path}")
    df = pd.read_csv(path, dtype={"dlc_id": str, "taxon": str, "status": str})
    missing = [c for c in SEGMENT_TABLE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{path}: missing column(s) {missing}")
    df["dlc_id"] = df["dlc_id"].astype(object)
    return df


def ok_segment_rows(table):
    """Rows of a segment table with status == 'ok' (measured legs only)."""
    return table[table["status"] == "ok"].reset_index(drop=True)
