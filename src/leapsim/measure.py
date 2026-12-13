"""Scan metadata and landmark measurements (SPEC sections 3b, 3c). M1 and M2."""


def voxel_size_mm(scan_dir):
    """Voxel size in mm read from the media-manifest CSV in scan_dir."""
    raise NotImplementedError("M1")


def load_landmarks(path):
    """Read a 3D Slicer .mrk.json file into {label: xyz in mm}."""
    raise NotImplementedError("M2")


def segment_lengths_m(landmarks):
    """Return (L1, L2, L3) segment lengths in metres."""
    raise NotImplementedError("M2")
