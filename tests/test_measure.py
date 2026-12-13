"""Tests for leapsim.measure: import check (M0) and voxel_size_mm (M1)."""
from pathlib import Path

import pytest

from leapsim import measure

SIGNATURES = {
    "voxel_size_mm": ["scan_dir"],
    "load_landmarks": ["path"],
    "segment_lengths_m": ["landmarks"],
    "compare_rounds": ["lm1", "lm2"],
    "build_segment_table": ["landmark_dir", "weights_df", "animals"],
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


# ---- M2: round comparison and segment table
import pandas as pd

ANIMALS = [("GMOH", "3185"), ("HGG", "1353"), ("LCAT", "6848"), ("MMUR", "7019"), ("LTAR", "1902")]
TABLE_COLS = ["dlc_id", "taxon", "status", "L1_m", "L2_m", "L3_m", "L_m", "mass_kg",
              "rel_leg_length", "L1_over_L2", "max_round_diff_pct"]
LANDMARKS = SCANS.parent / "landmarks"
WEIGHTS = SCANS.parent / "dlc" / "DataRecord_3_DLC_Weight_File_05Feb2019.csv"


def _np(pts):
    return {k: np.asarray(v, dtype=float) for k, v in pts.items()}


def _weights(animals=ANIMALS, grams=1000.0):
    return pd.DataFrame([{"taxon": t, "dlc_id": i, "age_category": "adult",
                          "preg_status": "NP", "weight_g": grams} for t, i in animals])


def _save_rounds(d, taxon, dlc_id, r1, r2=None):
    _mrk(d / f"{taxon}_{dlc_id}_r1.mrk.json", list(r1.items()))
    if r2 is not None:
        _mrk(d / f"{taxon}_{dlc_id}_r2.mrk.json", list(r2.items()))


def test_compare_rounds_identical():
    c = measure.compare_rounds(_np(PTS), _np(PTS))
    for seg, mm in zip(("L1", "L2", "L3"), (100.0, 80.0, 30.0)):
        assert c["segments"][seg]["r1_mm"] == pytest.approx(mm)
        assert c["segments"][seg]["r2_mm"] == pytest.approx(mm)
        assert c["segments"][seg]["pct_diff"] == pytest.approx(0.0, abs=1e-12)
    assert all(v == pytest.approx(0.0, abs=1e-12) for v in c["displacement_mm"].values())
    assert set(c["displacement_mm"]) == set(measure.LABELS)
    assert c["max_round_diff_pct"] == pytest.approx(0.0, abs=1e-12)
    assert c["agree_5pct"] is True and c["in_5_250mm"] is True and c["ratio_ok"] is True


def test_compare_rounds_mt4_moved():
    moved = dict(PTS, mt4=(33.166, 80, 100))  # L3 30 -> 33.166 mm: 10.0% of the mean
    c = measure.compare_rounds(_np(PTS), _np(moved))
    assert c["segments"]["L3"]["pct_diff"] == pytest.approx(10.0, abs=0.05)
    assert c["segments"]["L1"]["pct_diff"] == pytest.approx(0.0, abs=1e-12)
    assert c["most_moved"] == "mt4"
    assert c["displacement_mm"]["mt4"] == pytest.approx(3.166)
    assert c["agree_5pct"] is False
    assert c["in_5_250mm"] is True and c["ratio_ok"] is True


def test_compare_rounds_ratio_rule():
    pts = dict(PTS, ankle=(0, 50, 100), mt4=(30, 50, 100))  # L1/L2 = 100/50 = 2.0
    c = measure.compare_rounds(_np(pts), _np(pts))
    assert c["ratio_ok"] is False
    assert c["agree_5pct"] is True and c["in_5_250mm"] is True


def test_compare_rounds_range_rule():
    short = dict(PTS, mt4=(3, 80, 100))  # L3 = 3 mm
    c = measure.compare_rounds(_np(short), _np(short))
    assert c["in_5_250mm"] is False
    assert c["agree_5pct"] is True and c["ratio_ok"] is True
    # failing in only one round is still a failure
    assert measure.compare_rounds(_np(PTS), _np(short))["in_5_250mm"] is False
    long = dict(PTS, knee=(0, 0, 260), ankle=(0, 240, 260), mt4=(30, 240, 260))  # L1 = 260 mm
    assert measure.compare_rounds(_np(long), _np(long))["in_5_250mm"] is False


def test_segment_table_synthetic(tmp_path):
    moved = dict(PTS, mt4=(33.166, 80, 100))
    _save_rounds(tmp_path, "GMOH", "3185", PTS, PTS)        # ok
    _save_rounds(tmp_path, "HGG", "1353", PTS, moved)       # fail
    _save_rounds(tmp_path, "LCAT", "6848", PTS)             # r2 missing -> blocked
    df = measure.build_segment_table(tmp_path, _weights(grams=8000.0), ANIMALS)
    assert list(df.columns) == TABLE_COLS
    assert list(df["dlc_id"]) == [i for _, i in ANIMALS]
    assert all(isinstance(i, str) for i in df["dlc_id"])
    assert list(df["taxon"]) == [t for t, _ in ANIMALS]
    assert list(df["status"]) == ["ok", "fail", "blocked", "blocked", "blocked"]
    assert df["mass_kg"].tolist() == pytest.approx([8.0] * 5)

    ok = df.iloc[0]
    assert (ok.L1_m, ok.L2_m, ok.L3_m) == pytest.approx((0.100, 0.080, 0.030))
    assert ok.L_m == pytest.approx(0.210)
    assert ok.rel_leg_length == pytest.approx(0.210 / 2.0)  # 8 kg ** (1/3) = 2
    assert ok.L1_over_L2 == pytest.approx(1.25)
    assert ok.max_round_diff_pct == pytest.approx(0.0, abs=1e-12)

    bad = df.iloc[1]
    assert bad.L3_m == pytest.approx((0.030 + 0.033166) / 2)  # mean of the rounds
    assert bad.max_round_diff_pct == pytest.approx(10.0, abs=0.05)

    for _, row in df.iloc[2:].iterrows():
        for col in ("L1_m", "L2_m", "L3_m", "L_m", "rel_leg_length", "L1_over_L2",
                    "max_round_diff_pct"):
            assert np.isnan(row[col]), col


def test_segment_table_real():
    if not LANDMARKS.is_dir() or not WEIGHTS.is_file():
        pytest.skip("data/landmarks or the DLC weight file is absent")
    from leapsim import data
    df = measure.build_segment_table(LANDMARKS, data.load_weights(WEIGHTS), ANIMALS)
    assert len(df) == 5
    assert list(df.columns) == TABLE_COLS
    assert set(df["status"]) <= {"ok", "fail", "blocked"}
    assert df["mass_kg"].notna().all() and (df["mass_kg"] > 0).all()
    done = df[df["status"] != "blocked"]
    assert done[["L1_m", "L2_m", "L3_m", "L_m", "rel_leg_length"]].notna().all().all()


# --- M3: read the committed segment table (no data/ needed) ---
REAL_TABLE = Path(__file__).resolve().parents[1] / "results" / "segment_lengths.csv"


def test_load_segment_table_real():
    df = measure.load_segment_table(REAL_TABLE)
    assert len(df) == 5
    assert all(isinstance(v, str) for v in df["dlc_id"])
    assert set(df["status"]) == {"ok", "blocked"}
    ok = measure.ok_segment_rows(df)
    assert sorted(ok["taxon"]) == ["GMOH", "LCAT", "LTAR"]
    blocked = df[df["status"] == "blocked"]
    assert sorted(blocked["taxon"]) == ["HGG", "MMUR"]
    assert blocked[["L1_m", "L2_m", "L3_m", "L_m", "rel_leg_length", "L1_over_L2",
                    "max_round_diff_pct"]].isna().all().all()
    assert ok[["L1_m", "L2_m", "L3_m", "L_m", "mass_kg"]].notna().all().all()
    g = ok[ok["taxon"] == "GMOH"].iloc[0]
    assert g["dlc_id"] == "3185"
    assert g["L1_m"] + g["L2_m"] + g["L3_m"] == pytest.approx(g["L_m"], rel=1e-9)


def test_load_segment_table_default_path_ignores_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert len(measure.load_segment_table()) == 5


def test_load_segment_table_synthetic(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("dlc_id,taxon,status,L1_m,L2_m,L3_m,L_m,mass_kg\n"
                 "0042,AAA,ok,0.1,0.08,0.03,0.21,1.0\n"
                 "7,BBB,blocked,,,,,2.0\n"
                 "8,CCC,fail,0.1,0.08,0.03,0.21,1.0\n")
    df = measure.load_segment_table(p)
    assert list(df["dlc_id"]) == ["0042", "7", "8"]
    assert list(measure.ok_segment_rows(df)["taxon"]) == ["AAA"]


def test_load_segment_table_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        measure.load_segment_table(tmp_path / "nope.csv")


def test_load_segment_table_missing_column(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("dlc_id,taxon\n1,AAA\n")
    with pytest.raises(ValueError):
        measure.load_segment_table(p)
