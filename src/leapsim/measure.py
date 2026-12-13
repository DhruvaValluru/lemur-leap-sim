"""Scan metadata and landmark measurements (SPEC sections 3b, 3c). M1 and M2."""
import csv
from pathlib import Path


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


def load_landmarks(path):
    """Read a 3D Slicer .mrk.json file into {label: xyz in mm}."""
    raise NotImplementedError("M2")


def segment_lengths_m(landmarks):
    """Return (L1, L2, L3) segment lengths in metres."""
    raise NotImplementedError("M2")
