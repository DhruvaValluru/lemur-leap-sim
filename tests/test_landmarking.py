"""Tests for leapsim.landmarking on a tiny synthetic TIFF stack (no real scans)."""
import numpy as np
import pytest
from PIL import Image

from leapsim import landmarking as lm
from leapsim import measure

VOXEL = 0.05  # mm
NZ, NY, NX = 40, 60, 50
BRIGHT = [(12, 24, 16), (30, 48, 8)]  # (slice, row, col), all multiples of 2 and 4
HEAD = "id,x_pixel_spacing,y_pixel_spacing,z_pixel_spacing,unit"


@pytest.fixture
def scan(tmp_path):
    d = tmp_path / "TEST_0001"
    media = d / "Media 000000001 - Full Body CTImageSeries Etc" / "sub"
    media.mkdir(parents=True)
    (d / "media-manifest-abc.csv").write_text(f"{HEAD}\n000001,{VOXEL},{VOXEL},{VOXEL},mm\n")
    for k in range(NZ):
        a = np.zeros((NY, NX), dtype=np.uint16)
        a[k % NY, 0] = 100  # faint marker so every slice is distinct
        for (z, y, x) in BRIGHT:
            if z == k:
                a[y, x] = 60000
        Image.fromarray(a).save(media / f"slice_{k}.tif")  # unpadded: slice_2, slice_10
    return d


def test_list_slices_numeric_sort(scan):
    paths = lm.list_slices(scan)
    assert len(paths) == NZ
    names = [p.name for p in paths]
    assert names.index("slice_2.tif") < names.index("slice_10.tif")
    assert names == [f"slice_{k}.tif" for k in range(NZ)]


def test_list_slices_empty(tmp_path):
    with pytest.raises(FileNotFoundError):
        lm.list_slices(tmp_path)


def test_load_downsampled_scale(scan):
    vol, step, eff = lm.load_downsampled(scan, 0.1)
    assert step == 2
    assert eff == pytest.approx(0.1)
    assert vol.shape == (NZ // 2, NY // 2, NX // 2)
    assert vol.dtype == np.uint16
    z, y, x = BRIGHT[0]
    assert vol[z // 2, y // 2, x // 2] == 60000
    vol1, step1, eff1 = lm.load_downsampled(scan, 0.01)  # finer than native -> N = 1
    assert step1 == 1 and eff1 == pytest.approx(VOXEL) and vol1.shape == (NZ, NY, NX)


def test_load_refuses_large(scan, monkeypatch):
    monkeypatch.setattr(lm, "MAX_BYTES", 1000)
    with pytest.raises(MemoryError):
        lm.load_downsampled(scan, 0.05)


def test_bone_threshold(scan):
    vol, _, _ = lm.load_downsampled(scan, 0.05)
    thr = lm.bone_threshold(vol)
    assert 100 <= thr < 60000
    assert lm.bone_threshold(vol, override=123) == 123.0


def test_mip_recovers_bright_voxel_mm(scan):
    vol, step, eff = lm.load_downsampled(scan, 0.1)
    z, y, x = BRIGHT[0]
    vol = vol.copy()
    vol[BRIGHT[1][0] // step, BRIGHT[1][1] // step, BRIGHT[1][2] // step] = 0  # leave one
    true = {"x": x * VOXEL, "y": y * VOXEL, "z": z * VOXEL}
    views = lm.mip_views(vol, eff, (0.0, 0.0, 0.0))
    assert set(views) == {"xy", "xz", "yz"}
    for v in views.values():
        r, c = np.unravel_index(np.argmax(v["img"]), v["img"].shape)
        h_mm, v_mm = lm.pixel_to_mm(v, r, c, eff)
        assert abs(h_mm - true[v["h"]]) <= eff
        assert abs(v_mm - true[v["v"]]) <= eff


def test_crop_origin(scan):
    z, y, x = BRIGHT[1]
    center = (x * VOXEL, y * VOXEL, z * VOXEL)
    vol, origin, eff = lm.crop_subvolume(scan, center, 0.5, VOXEL)
    assert eff == pytest.approx(VOXEL)
    assert vol.shape[0] < NZ and vol.shape[1] < NY and vol.shape[2] < NX
    k, j, i = np.unravel_index(np.argmax(vol), vol.shape)
    got = np.array(origin) + np.array([i, j, k]) * eff
    assert np.allclose(got, center, atol=1e-9)
    # the origin is an exact full-resolution index times the voxel size, clipped at 0
    assert np.allclose(np.array(origin) / VOXEL, np.round(np.array(origin) / VOXEL))
    assert origin[0] >= 0 and origin[0] == pytest.approx(max(0.0, x * VOXEL - 0.25), abs=VOXEL)


def test_rotation_helpers_invert():
    rng = np.random.default_rng(0)
    for axis in "xyz":
        p = rng.uniform(-50, 50, size=(5, 3))
        c = rng.uniform(-10, 10, size=3)
        q = lm.mm_to_rotated(p, 30.0, axis, c)
        assert np.max(np.abs(lm.rotated_to_mm(q, 30.0, axis, c) - p)) < 1e-6
        assert not np.allclose(q, p)
        assert np.allclose(np.linalg.norm(q - c, axis=1), np.linalg.norm(p - c, axis=1))
        k = "xyz".index(axis)
        assert np.allclose(q[:, k], p[:, k])  # the coordinate along the axis is unchanged


def test_rotated_volume_matches_helper(scan):
    vol, _, eff = lm.load_downsampled(scan, 0.05)
    vol = np.zeros_like(vol)
    z, y, x = BRIGHT[0]
    vol[z - 1:z + 2, y - 1:y + 2, x - 1:x + 2] = 60000  # 3x3x3 blob survives interpolation
    p = np.array([x, y, z]) * eff
    rvol, rorigin, center = lm.rotate_volume(vol, eff, (0.0, 0.0, 0.0), 30.0, "z")
    k, j, i = np.unravel_index(np.argmax(rvol), rvol.shape)
    seen = np.array(rorigin) + np.array([i, j, k]) * eff
    assert np.max(np.abs(seen - lm.mm_to_rotated(p, 30.0, "z", center))) <= 1.5 * eff
    assert np.max(np.abs(lm.rotated_to_mm(seen, 30.0, "z", center) - p)) <= 1.5 * eff


def test_render_mips_writes_pngs(scan, tmp_path):
    vol, _, eff = lm.load_downsampled(scan, 0.05)
    pts = {"hip": (0.5, 0.5, 0.5), "knee": (1.0, 1.0, 1.0), "ankle": (1.5, 2.0, 1.0), "mt4": (2.0, 2.5, 1.5)}
    for deg, axis in ((0, None), (30, "y")):
        paths = lm.render_mips(vol, eff, (0.0, 0.0, 0.0), tmp_path / "out" / f"t{deg}",
                               rot_deg=deg, rot_axis=axis, points=pts, title="TEST_0001")
        assert len(paths) == 3
        for p in paths:
            assert Image.open(p).size[0] > 100
    with pytest.raises(ValueError):
        lm.render_mips(vol, eff, (0.0, 0.0, 0.0), tmp_path / "out" / "bad", rot_deg=30)


def test_render_overlay(scan, tmp_path):
    pts = {"hip": (0.5, 0.5, 0.5), "knee": (1.0, 1.0, 1.0), "ankle": (1.5, 2.0, 1.0), "mt4": (2.0, 2.5, 1.5)}
    out = lm.render_overlay(scan, pts, None, tmp_path / "ov.png", target_voxel_mm=0.05)
    assert Image.open(out).size[0] > 100


def test_render_overlay_leg_crop(scan, tmp_path):
    pts = {"hip": (0.5, 0.5, 0.5), "knee": (1.0, 1.0, 1.0), "ankle": (1.5, 2.0, 1.0), "mt4": (2.0, 2.5, 1.5)}
    full = lm.render_overlay(scan, pts, None, tmp_path / "ov.png", target_voxel_mm=0.05)
    leg = lm.render_overlay(scan, pts, pts, tmp_path / "ov_leg.png", target_voxel_mm=0.05,
                            leg_margin_mm=0.3)
    assert leg.endswith("ov_leg.png")
    # three panels instead of two
    assert Image.open(leg).size[0] > Image.open(full).size[0]
    with pytest.raises(ValueError, match="landmark"):
        lm.render_overlay(scan, None, None, tmp_path / "none.png", target_voxel_mm=0.05,
                          leg_margin_mm=0.3)


def test_render_overlay_modes_and_joint_rows(scan, tmp_path):
    """Stained scans: overlay in mean/slice mode with a window, plus per-joint slice rows."""
    pts = {"hip": (0.5, 0.5, 0.5), "knee": (1.0, 1.0, 1.0), "ankle": (1.5, 2.0, 1.0), "mt4": (2.0, 2.5, 1.5)}
    mip = lm.render_overlay(scan, pts, pts, tmp_path / "mip_leg.png", target_voxel_mm=0.05, leg_margin_mm=0.3)
    mean = lm.render_overlay(scan, pts, pts, tmp_path / "mean_leg.png", target_voxel_mm=0.05,
                             leg_margin_mm=0.3, mode="mean", window=(0, 200))
    assert Image.open(mean).size[0] > 100
    assert open(mean, "rb").read() != open(mip, "rb").read()   # a different rendering, not the MIP
    whole = lm.render_overlay(scan, pts, None, tmp_path / "slice.png", target_voxel_mm=0.05, mode="slice",
                              invert=True)
    assert Image.open(whole).size[0] > 100
    joints = lm.render_overlay(scan, pts, pts, tmp_path / "joints_leg.png", target_voxel_mm=0.05,
                               leg_margin_mm=0.3, mode="mean", joint_box_mm=0.6)
    # one projection row plus one row per landmark: five rows of about 5 in at 110 dpi
    assert Image.open(joints).size[1] > 1.5 * Image.open(mean).size[1]
    assert Image.open(joints).size[1] > 4 * 5.0 * 110
    with pytest.raises(ValueError, match="mode"):
        lm.render_overlay(scan, pts, None, tmp_path / "bad.png", target_voxel_mm=0.05, mode="nope")


def test_overlay_cli_accepts_mode_and_window(scan, tmp_path):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "lm_tool_overlay", Path(__file__).resolve().parents[1] / "scripts" / "lm_tool.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    pts = {"hip": (0.5, 0.5, 0.5), "knee": (1.0, 1.0, 1.0), "ankle": (1.5, 2.0, 1.0), "mt4": (2.0, 2.5, 1.5)}
    lmdir = tmp_path / "lm"
    lm.write_mrk_json(lmdir / f"{Path(scan).name}_r1.mrk.json", pts, {"round": 1})
    out = tmp_path / "review"
    tool.main(["overlay", str(scan), "--out-dir", str(out), "--landmarks-dir", str(lmdir), "--voxel", "0.05",
               "--leg-margin", "0.3", "--mode", "mean", "--window", "0", "200", "--joint-box", "0.6"])
    assert (out / f"{Path(scan).name}_leg.png").stat().st_size > 5000


def test_write_mrk_json_round_trip(tmp_path):
    pts = {"hip": (1.25, 2.5, 3.0), "knee": (1.25, 2.5, 103.0),
           "ankle": (1.25, 82.5, 103.0), "mt4": (31.25, 82.5, 103.0)}
    meta = {"placed_by": "AI model from CT projections", "round": 1, "side": "unknown", "date": "2026-12-13"}
    path = lm.write_mrk_json(tmp_path / "lm" / "TEST_0001_r1.mrk.json", pts, meta)
    got = measure.load_landmarks(path)
    for k in pts:
        assert np.allclose(got[k], pts[k])
    assert measure.segment_lengths_m(got) == pytest.approx((0.100, 0.080, 0.030))
    import json
    doc = json.loads(open(path).read())
    m = doc["markups"][0]
    assert "markups-schema-v1.0" in doc["@schema"]
    assert m["type"] == "Fiducial" and m["coordinateSystem"] == "LPS" and m["coordinateUnits"] == "mm"
    assert "AI model from CT projections" in m["description"]
    assert all(cp["positionStatus"] == "defined" for cp in m["controlPoints"])


def test_write_mrk_json_needs_all_four(tmp_path):
    with pytest.raises(ValueError, match="mt4"):
        lm.write_mrk_json(tmp_path / "x.mrk.json", {"hip": (0, 0, 0), "knee": (1, 1, 1), "ankle": (2, 2, 2)}, {})


# ------------------------------------------------ stained-scan render modes
TISSUE, BONE = 30000, 2000
SV = 0.1  # mm
SZ, SY, SX = 30, 36, 40
ROD_Z, ROD_Y, ROD_X = 14, 20, (8, 30)  # dark rod along x at slice 14, row 20, cols 8..29


@pytest.fixture
def stained(tmp_path):
    """Bright soft-tissue block in zero air with a dark rod ("bone") inside."""
    d = tmp_path / "STAIN_0001"
    media = d / "Media 000000002 - Full Body CTImageSeries Etc"
    media.mkdir(parents=True)
    (d / "media-manifest-abc.csv").write_text(f"{HEAD}\n000002,{SV},{SV},{SV},mm\n")
    vol = np.zeros((SZ, SY, SX), dtype=np.uint16)
    vol[4:26, 5:31, 4:36] = TISSUE
    vol[ROD_Z - 1:ROD_Z + 2, ROD_Y - 1:ROD_Y + 2, ROD_X[0]:ROD_X[1]] = BONE
    for k in range(SZ):
        Image.fromarray(vol[k]).save(media / f"s_{k:04d}.tif")
    return d


def test_body_mask_fills_dark_rod(stained):
    vol, _, _ = lm.load_downsampled(stained, SV)
    mask = lm.body_mask(vol)
    assert mask[ROD_Z, ROD_Y, 15]          # dark bone counts as body
    assert not mask[0, 0, 0]               # air does not
    assert mask.sum() == 22 * 26 * 32
    s = lm.intensity_summary(vol, mask)
    assert set(s) == set(lm.PERCENTILES)
    assert s[50] == TISSUE and BONE <= s[1] <= TISSUE


def test_minip_shows_rod_and_mip_does_not(stained):
    vol, _, eff = lm.load_downsampled(stained, SV)
    mn = lm.project_views(vol, eff, mode="minip")["xy"]
    body = np.zeros((SY, SX), dtype=bool)
    body[5:31, 4:36] = True
    rod = np.zeros_like(body)
    rod[ROD_Y - 1:ROD_Y + 2, ROD_X[0]:ROD_X[1]] = True
    assert np.array_equal(mn["valid"], body)       # air never wins the minimum
    assert np.all(mn["img"][rod] == BONE)          # dark along the rod
    assert np.all(mn["img"][body & ~rod] == TISSUE)  # bright elsewhere in the body
    for mode in ("mip", "raw-mip"):
        mx = lm.project_views(vol, eff, mode=mode)["xy"]["img"]
        assert np.all(mx[rod] == TISSUE) and np.all(mx[body] == TISSUE)  # rod invisible
    mean = lm.project_views(vol, eff, mode="mean")["xy"]["img"]
    assert mean[ROD_Y, 15] < mean[ROD_Y + 5, 15]


def test_minip_recovers_rod_point_mm(stained):
    vol, step, eff = lm.load_downsampled(stained, 0.2)
    assert step == 2
    views = lm.project_views(vol, eff, mode="minip")
    true = {"x": (ROD_X[0] + ROD_X[1] - 1) / 2 * SV, "y": ROD_Y * SV, "z": ROD_Z * SV}
    got = {}
    for v in views.values():
        dark = v["valid"] & (v["img"] < (TISSUE + BONE) / 2)
        assert dark.any()
        rows, cols = np.nonzero(dark)
        h_mm, v_mm = lm.pixel_to_mm(v, rows.mean(), cols.mean(), eff)
        got.setdefault(v["h"], []).append(h_mm)
        got.setdefault(v["v"], []).append(v_mm)
    for ax in "xyz":
        assert len(got[ax]) == 2
        for val in got[ax]:
            assert abs(val - true[ax]) <= eff


def test_invert_and_window():
    img = np.array([[0, 100], [200, 400]], dtype=np.uint16)
    d, (lo, hi) = lm.to_display(img, window=(0, 400))
    di, _ = lm.to_display(img, window=(0, 400), invert=True)
    assert (lo, hi) == (0.0, 400.0)
    assert np.allclose(d, [[0, 0.25], [0.5, 1.0]])
    assert np.allclose(di, 1.0 - d)
    dc, _ = lm.to_display(img, window=(100, 200))
    assert np.allclose(dc, [[0, 0], [1, 1]])
    _, (lo, hi) = lm.to_display(img)  # default: percentiles of the nonzero pixels
    assert 100 <= lo < hi <= 400


def test_slice_mode_is_central_slice(stained):
    vol, origin, eff = lm.crop_subvolume(stained, (2.0, 2.0, 1.4), (2.0, 2.0, 1.0), SV)
    views = lm.project_views(vol, eff, origin, mode="slice")
    nz, ny, nx = vol.shape
    assert np.array_equal(views["xy"]["img"], vol[nz // 2])
    assert np.array_equal(views["xz"]["img"], vol[:, ny // 2, :])
    assert np.array_equal(views["yz"]["img"], vol[:, :, nx // 2])
    assert views["xy"]["pos_mm"] == pytest.approx(origin[2] + (nz // 2) * eff)
    assert views["yz"]["pos_mm"] == pytest.approx(origin[0] + (nx // 2) * eff)
    with pytest.raises(ValueError):
        lm.project_views(vol, eff, origin, mode="nope")


@pytest.mark.parametrize("mode", lm.MODES)
def test_render_modes_write_pngs_and_meta(stained, tmp_path, mode):
    import json

    vol, origin, eff = lm.crop_subvolume(stained, (2.0, 2.0, 1.4), 3.0, SV)
    paths = lm.render_mips(vol, eff, origin, tmp_path / "o" / f"v_{mode}", mode=mode, invert=True,
                           window=(5, 95), window_pct=True, points={"hip": (2.0, 2.0, 1.4)},
                           rot_deg=20 if mode == "minip" else 0, rot_axis="z")
    assert len(paths) == 3
    for p in paths:
        assert (tmp_path / "o" / p.split("/")[-1]).stat().st_size > 2000
    meta = json.loads((tmp_path / "o" / f"v_{mode}_view.json").read_text())
    assert meta["mode"] == mode and meta["invert"] is True
    assert set(meta["body_percentiles_raw"]) == {str(q) for q in lm.PERCENTILES}
    lo, hi = meta["window_raw"]["xy"]
    assert BONE <= lo < hi <= TISSUE + 1
    assert (meta["slice_pos_mm"] is not None) == (mode == "slice")


def test_cli_modes(stained, tmp_path, capsys):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "lm_tool", Path(__file__).resolve().parents[1] / "scripts" / "lm_tool.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    tool.main(["crop", str(stained), "--out-dir", str(tmp_path / "c"), "--voxel", str(SV),
               "--center", "2", "2", "1.4", "--size", "3", "3", "0.5", "--mode", "minip",
               "--invert", "--window", "1000", "31000", "--tag", "t"])
    out = capsys.readouterr().out
    assert "p1 " in out and "p99 " in out and "1000 to 31000" in out and "minip inverted" in out
    assert (tmp_path / "c" / "STAIN_0001_t_xy.png").exists()
    assert (tmp_path / "c" / "STAIN_0001_t_view.json").exists()
