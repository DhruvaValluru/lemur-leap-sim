"""Tests for leapsim.kinematics (SPEC M8). Committed segment table only; no data/, no network."""

import json
import math

import pytest

from leapsim import G, experiments, flight, kinematics, measure, takeoff

SIGNATURES = {
    "solve_leap": ["L1", "L2", "L3", "mass_kg", "c", "k", "theta"],
    "pose": ["leap", "t"],
    "leap_frames": ["L1", "L2", "L3", "mass_kg", "c", "k", "theta", "times", "n_pushoff", "n_flight", "ndigits"],
}
SEG = experiments._measured(measure.load_segment_table())
ANIMALS = {t: (SEG.loc[t, "L1_m"], SEG.loc[t, "L2_m"], SEG.loc[t, "L3_m"], SEG.loc[t, "mass_kg"]) for t in SEG.index}
KS = (3.0, 10.677843605173871, 27.03773304962101)   # force-limited, LCAT Model B, Model A
CASES = [(t, c, k) for t in ANIMALS for c in (0.30, 0.40, 0.50) for k in KS]


def frames_for(taxon, c, k, theta=None, **kw):
    L1, L2, L3, m = ANIMALS[taxon]
    if theta is None:
        theta, _ = flight.best_angle(takeoff.pushoff_distance_m(L1, L2, L3, c), k)
    return kinematics.leap_frames(L1, L2, L3, m, c, k, theta, **kw), theta


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def test_kinematics_imports_and_signatures(check):
    check("kinematics", SIGNATURES)


def test_three_measured_animals_are_used():
    assert set(ANIMALS) == {"GMOH", "LCAT", "LTAR"}


@pytest.mark.parametrize("taxon,c,k", CASES)
def test_segment_lengths_constant_in_every_frame(taxon, c, k):
    fr, _ = frames_for(taxon, c, k, n_pushoff=40, n_flight=120)
    L1, L2, L3, _ = ANIMALS[taxon]
    p = fr["points"]
    for i in range(len(fr["t"])):
        assert dist(p["hip"][i], p["knee"][i]) == pytest.approx(L1, abs=1e-9)
        assert dist(p["knee"][i], p["ankle"][i]) == pytest.approx(L2, abs=1e-9)
        assert dist(p["ankle"][i], p["toe"][i]) == pytest.approx(L3, abs=1e-9)


@pytest.mark.parametrize("taxon,c,k", CASES)
def test_foot_on_ground_during_pushoff_and_hip_on_takeoff_line(taxon, c, k):
    fr, theta = frames_for(taxon, c, k, n_pushoff=40)
    L = sum(ANIMALS[taxon][:3])
    n = fr["meta"]["takeoff_index"] + 1
    assert fr["phase"][:n] == ["pushoff"] * n and fr["phase"][n] == "flight"
    for i in range(n):
        assert fr["points"]["toe"][i] == [0.0, 0.0]
        hx, hy = fr["points"]["hip"][i]
        assert math.atan2(hy, hx) == pytest.approx(theta, abs=1e-12)
        for name in kinematics.POINTS:
            assert fr["points"][name][i][1] >= -1e-12, (name, i)
    assert dist(fr["points"]["hip"][0], (0, 0)) == pytest.approx(c * L, abs=1e-12)        # crouched length
    assert dist(fr["points"]["hip"][n - 1], (0, 0)) == pytest.approx(L, abs=1e-12)      # full extension
    assert fr["meta"]["d_m"] == pytest.approx(L * (1 - c), abs=1e-15)


@pytest.mark.parametrize("taxon,c,k", CASES)
def test_hip_speed_at_takeoff_equals_takeoff_speed(taxon, c, k):
    L1, L2, L3, m = ANIMALS[taxon]
    d = takeoff.pushoff_distance_m(L1, L2, L3, c)
    theta, _ = flight.best_angle(d, k)
    v = takeoff.takeoff_speed(d, k, theta)
    leap = kinematics.solve_leap(L1, L2, L3, m, c, k, theta)
    assert leap["takeoff_speed_ms"] == v
    assert leap["accel_ms2"] * leap["t_pushoff_s"] == pytest.approx(v, rel=1e-12)      # v = a t
    assert 0.5 * leap["accel_ms2"] * leap["t_pushoff_s"] ** 2 == pytest.approx(d, rel=1e-12)
    assert leap["accel_ms2"] == pytest.approx(G * (k - math.sin(theta)), rel=1e-12)   # net force / mass
    assert leap["force_N"] == pytest.approx(k * m * G)
    tp, h = leap["t_pushoff_s"], 1e-6 * leap["t_pushoff_s"]
    for t0, t1 in ((tp - h, tp), (tp, tp + h)):   # just before and just after take-off
        a, b = kinematics.pose(leap, t0)[1]["hip"], kinematics.pose(leap, t1)[1]["hip"]
        assert dist(a, b) / h == pytest.approx(v, rel=1e-4)
        assert math.atan2(b[1] - a[1], b[0] - a[0]) == pytest.approx(theta, abs=1e-4)


@pytest.mark.parametrize("taxon,c,k", CASES)
def test_landing_x_equals_leap_range(taxon, c, k):
    fr, theta = frames_for(taxon, c, k)
    m = fr["meta"]
    rng = flight.leap_range_m(m["takeoff_speed_ms"], theta, 0.0)
    i0 = m["takeoff_index"]
    hip = fr["points"]["hip"]
    assert hip[-1][0] - hip[i0][0] == pytest.approx(rng, rel=1e-12)
    assert hip[-1][1] == pytest.approx(hip[i0][1], abs=1e-12)        # back at take-off height
    assert m["range_m"] == rng
    assert fr["phase"][-1] == "landed"
    assert fr["points"]["toe"][-1][1] == 0.0                         # the toe touches down then
    assert m["t_flight_s"] == pytest.approx(2 * m["takeoff_speed_ms"] * math.sin(theta) / G, rel=1e-9)
    assert m["apex_rise_m"] == pytest.approx((m["takeoff_speed_ms"] * math.sin(theta)) ** 2 / (2 * G), rel=1e-9)


@pytest.mark.parametrize("taxon,c,k", CASES)
def test_hip_follows_the_ballistic_path(taxon, c, k):
    fr, theta = frames_for(taxon, c, k)
    m = fr["meta"]
    v, tp = m["takeoff_speed_ms"], m["t_pushoff_s"]
    x0, y0 = m["hip_takeoff_xy"]
    for t, ph, (x, y) in zip(fr["t"], fr["phase"], fr["points"]["hip"]):
        if ph == "flight":
            s = t - tp
            assert x == pytest.approx(x0 + v * math.cos(theta) * s, abs=1e-9)
            assert y == pytest.approx(y0 + v * math.sin(theta) * s - 0.5 * G * s * s, abs=1e-9)


@pytest.mark.parametrize("taxon,c,k", CASES)
def test_nothing_below_ground_in_flight(taxon, c, k):
    fr, _ = frames_for(taxon, c, k, n_flight=400)
    for i, ph in enumerate(fr["phase"]):
        if ph != "pushoff":
            for name in kinematics.POINTS:
                assert fr["points"][name][i][1] >= -1e-12, (name, i, fr["points"][name][i])
    assert min(y for _, y in fr["points"]["toe"][fr["meta"]["takeoff_index"] + 1:-1]) > 0   # airborne


def test_knee_folds_forward_in_flight():
    """In flight the knee is ahead of the hip-to-ankle line (the anatomical direction)."""
    fr, _ = frames_for("LCAT", 0.40, 3.0)
    p = fr["points"]
    for i, ph in enumerate(fr["phase"]):
        if ph == "flight":
            hx, hy = p["hip"][i]
            ax, ay = p["ankle"][i][0] - hx, p["ankle"][i][1] - hy
            kx, ky = p["knee"][i][0] - hx, p["knee"][i][1] - hy
            assert ax * ky - ay * kx >= -1e-12


def test_body_shape_does_not_change_any_number(monkeypatch):
    before, _ = frames_for("LCAT", 0.40, 3.0)
    for name in ("TRUNK_PER_L", "HEAD_RADIUS_PER_L", "ARM_PER_L", "TAIL_PER_L"):
        monkeypatch.setattr(kinematics, name, 2.0 * getattr(kinematics, name))
    after, _ = frames_for("LCAT", 0.40, 3.0)
    skip = {"head_radius_m"}
    assert {k: v for k, v in before["meta"].items() if k not in skip} == \
           {k: v for k, v in after["meta"].items() if k not in skip}
    for name in kinematics.JOINTS:
        assert before["points"][name] == after["points"][name]
    assert before["points"]["shoulder"] != after["points"]["shoulder"]


def test_custom_times_clamp_and_json():
    fr, _ = frames_for("LCAT", 0.40, 3.0, times=[-1.0, 0.0, 0.05, 0.2, 99.0], ndigits=5)
    assert fr["phase"] == ["pushoff", "pushoff", "pushoff", "flight", "landed"]
    assert fr["points"]["hip"][0] == fr["points"]["hip"][1]
    assert "takeoff_index" not in fr["meta"]
    back = json.loads(json.dumps(fr))
    assert back["points"]["toe"][1] == [0.0, 0.0]
    assert set(back["points"]) == set(kinematics.POINTS)
    assert all(len(v) == 5 for v in back["points"].values())


def test_bad_inputs_raise():
    L1, L2, L3, m = ANIMALS["LCAT"]
    with pytest.raises(ValueError, match="theta"):
        kinematics.solve_leap(L1, L2, L3, m, 0.4, 3.0, 0.0)
    with pytest.raises(ValueError, match="theta"):
        kinematics.solve_leap(L1, L2, L3, m, 0.4, 3.0, math.pi / 2)
    with pytest.raises(ValueError, match="mass"):
        kinematics.solve_leap(L1, L2, L3, 0.0, 0.4, 3.0, 0.7)
    with pytest.raises(ValueError):
        kinematics.solve_leap(L1, L2, L3, m, 0.4, 0.5, 0.7)          # k <= sin(theta): no lift-off
    with pytest.raises(ValueError, match="cannot be drawn"):
        kinematics.leap_frames(0.250, 0.005, 0.005, 1.0, 0.4, 3.0, 0.7)   # thigh too long to fold
