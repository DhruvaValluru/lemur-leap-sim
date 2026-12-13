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
