"""Tests for leapsim.measure: import check (M0) and voxel_size_mm (M1)."""
from pathlib import Path

import pytest

from leapsim import measure

SIGNATURES = {
    "voxel_size_mm": ["scan_dir"],
    "load_landmarks": ["path"],
    "segment_lengths_m": ["landmarks"],
}

SCANS = Path(__file__).resolve().parents[1] / "data" / "scans"
VOXELS_MM = {
    "GMOH_3185": 0.05655,
    "HGG_1353": 0.09982,
    "LCAT_6848": 0.11020,
    "MMUR_7019": 0.03530,
    "LTAR_1902": 0.06909,
}


def test_measure_imports_and_signatures(check):
    check("measure", SIGNATURES)


@pytest.mark.parametrize("scan, expected_mm", sorted(VOXELS_MM.items()))
def test_voxel_size_real(scan, expected_mm):
    scan_dir = SCANS / scan
    if not list(scan_dir.glob("media-manifest-*.csv")):
        pytest.skip(f"scan manifest absent for {scan}")
    assert measure.voxel_size_mm(scan_dir) == pytest.approx(expected_mm, rel=0.01)


HEAD = "id,x_pixel_spacing,y_pixel_spacing,z_pixel_spacing,unit"


def _manifest(d, row, name="media-manifest-abc.csv"):
    (d / name).write_text(HEAD + "\n" + row + "\n")


def test_voxel_synthetic(tmp_path):
    _manifest(tmp_path, "000001,0.05,0.05,0.05,Mm")
    (tmp_path / "media-manifest-zzz.xlsx").write_text("ignored")
    assert measure.voxel_size_mm(tmp_path) == pytest.approx(0.05)
    assert measure.voxel_size_mm(str(tmp_path)) == pytest.approx(0.05)


def test_voxel_no_manifest(tmp_path):
    with pytest.raises(FileNotFoundError):
        measure.voxel_size_mm(tmp_path)


def test_voxel_several_manifests(tmp_path):
    _manifest(tmp_path, "000001,0.05,0.05,0.05,mm", "media-manifest-a.csv")
    _manifest(tmp_path, "000001,0.05,0.05,0.05,mm", "media-manifest-b.csv")
    with pytest.raises(ValueError, match="exactly one"):
        measure.voxel_size_mm(tmp_path)


def test_voxel_anisotropic(tmp_path):
    _manifest(tmp_path, "000001,0.05,0.05,0.06,mm")
    with pytest.raises(ValueError, match="isotropic"):
        measure.voxel_size_mm(tmp_path)


def test_voxel_wrong_unit(tmp_path):
    _manifest(tmp_path, "000001,0.05,0.05,0.05,um")
    with pytest.raises(ValueError, match="unit"):
        measure.voxel_size_mm(tmp_path)


# ---- M2: landmarks
import json

import numpy as np

PTS = {"hip": (0, 0, 0), "knee": (0, 0, 100), "ankle": (0, 80, 100), "mt4": (30, 80, 100)}


def _mrk(path, pts, units="mm"):
    cps = [{"id": str(i), "label": k, "position": list(v), "positionStatus": "defined"}
           for i, (k, v) in enumerate(pts, start=1)]
    doc = {"markups": [{"type": "Fiducial", "coordinateSystem": "LPS",
                        "coordinateUnits": units, "controlPoints": cps}]}
    path.write_text(json.dumps(doc))
    return path


def test_segment_lengths_synthetic(tmp_path):
    lm = measure.load_landmarks(_mrk(tmp_path / "a.mrk.json", list(PTS.items())))
    assert set(lm) == set(PTS)
    assert np.allclose(lm["ankle"], (0, 80, 100))
    assert measure.segment_lengths_m(lm) == pytest.approx((0.100, 0.080, 0.030), rel=1e-12)


def test_landmarks_missing_label(tmp_path):
    p = _mrk(tmp_path / "miss.mrk.json", [kv for kv in PTS.items() if kv[0] != "ankle"])
    with pytest.raises(ValueError, match=r"miss\.mrk\.json.*ankle"):
        measure.load_landmarks(p)


def test_landmarks_duplicate_label(tmp_path):
    p = _mrk(tmp_path / "dup.mrk.json", list(PTS.items()) + [("knee", (1, 2, 3))])
    with pytest.raises(ValueError, match=r"dup\.mrk\.json.*duplicate.*knee"):
        measure.load_landmarks(p)


def test_landmarks_unexpected_label(tmp_path):
    p = _mrk(tmp_path / "bad.mrk.json", list(PTS.items()) + [("F-1", (1, 2, 3))])
    with pytest.raises(ValueError, match=r"bad\.mrk\.json.*unexpected"):
        measure.load_landmarks(p)


def test_landmarks_wrong_units(tmp_path):
    p = _mrk(tmp_path / "um.mrk.json", list(PTS.items()), units="um")
    with pytest.raises(ValueError, match=r"um\.mrk\.json.*mm"):
        measure.load_landmarks(p)
