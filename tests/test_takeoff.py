"""M0 skeleton test for leapsim.takeoff: module imports and SPEC section 4 functions exist."""

SIGNATURES = {
    "pushoff_distance_m": ["L1", "L2", "L3", "c"],
    "takeoff_speed": ["d", "k", "theta"],
    "calibrate_k": ["d_anchor", "h_anchor"],
    "scaled_k": ["k_anchor", "m", "m_anchor"],
}


def test_takeoff_imports_and_signatures(check):
    check("takeoff", SIGNATURES)


# --- M4 dependency: takeoff_speed only (the rest of this module is M3) ---
import math

import pytest

from leapsim import G
from leapsim.takeoff import takeoff_speed


def test_g_is_standard_gravity():
    assert G == 9.80665


def test_takeoff_speed_hand_check():
    # SPEC M3 hand check: sqrt(2 * 9.80665 * 0.10 * 9) = 4.2015 m/s
    assert takeoff_speed(0.10, 10, math.pi / 2) == pytest.approx(4.2015, rel=1e-3)


def test_takeoff_speed_formula():
    d, k, theta = 0.07, 6.0, 0.6
    assert takeoff_speed(d, k, theta) == pytest.approx(
        math.sqrt(2 * G * d * (k - math.sin(theta))), rel=1e-12
    )


@pytest.mark.parametrize("d", [0.0, -0.1])
def test_takeoff_speed_rejects_nonpositive_d(d):
    with pytest.raises(ValueError):
        takeoff_speed(d, 10, 0.5)


@pytest.mark.parametrize("k,theta", [(1.0, math.pi / 2), (0.5, math.pi / 4), (0.0, 0.1)])
def test_takeoff_speed_rejects_force_too_small(k, theta):
    with pytest.raises(ValueError):
        takeoff_speed(0.1, k, theta)


# --- M3: pushoff distance, calibration, mass scaling ---
import itertools
from pathlib import Path

from leapsim import measure, takeoff
from leapsim.takeoff import calibrate_k, pushoff_distance_m, scaled_k, vertical_rise_m

SEGMENT_CSV = Path(__file__).resolve().parents[1] / "results" / "segment_lengths.csv"
ENERGY_CASES = list(itertools.product(
    [0.065, 0.17, 2.76],                       # m, kg
    [0.05, 0.0864, 0.178],                     # d, m
    [2.0, 10.7, 27.0],                         # k, body weights
    [0.1, math.pi / 6, math.pi / 4, math.pi / 2],  # theta, rad
))


def test_constants():
    assert takeoff.C_CROUCH == 0.40
    assert takeoff.H_ANCHOR_M == 2.25
    assert takeoff.M_ANCHOR_RECORD_KG == 0.250


def test_pushoff_distance():
    assert pushoff_distance_m(0.1, 0.08, 0.03, 0.40) == pytest.approx(0.126, rel=1e-12)


@pytest.mark.parametrize("c", [0.0, 1.0, -0.1, 1.5])
def test_pushoff_distance_rejects_bad_c(c):
    with pytest.raises(ValueError):
        pushoff_distance_m(0.1, 0.08, 0.03, c)


@pytest.mark.parametrize("lengths", [(0.0, 0.08, 0.03), (0.1, -0.08, 0.03), (0.1, 0.08, float("nan"))])
def test_pushoff_distance_rejects_bad_length(lengths):
    with pytest.raises(ValueError):
        pushoff_distance_m(*lengths, 0.40)


@pytest.mark.parametrize("m,d,k,theta", ENERGY_CASES)
def test_energy_check(m, d, k, theta):
    # SPEC M3: kinetic energy at takeoff equals net work (F - m g sin(theta)) * d
    v = takeoff_speed(d, k, theta)
    ke = 0.5 * m * v**2
    work = (k * m * G - m * G * math.sin(theta)) * d
    assert abs(ke - work) / ke < 1e-9


def test_energy_case_count():
    assert len(ENERGY_CASES) >= 20


def test_vertical_rise():
    assert vertical_rise_m(4.0) == pytest.approx(16.0 / (2 * G), rel=1e-12)
    assert vertical_rise_m(0.0) == 0.0
    with pytest.raises(ValueError):
        vertical_rise_m(-1.0)


@pytest.mark.parametrize("d", [0.05, 0.0864, 0.2])
def test_calibrate_k_round_trip(d):
    k = calibrate_k(d, 2.25)
    assert k == pytest.approx(1 + 2.25 / d, rel=1e-12)
    assert vertical_rise_m(takeoff_speed(d, k, math.pi / 2)) == pytest.approx(2.25, rel=1e-12)


@pytest.mark.parametrize("d,h", [(0.0, 2.25), (-0.1, 2.25), (0.1, 0.0), (0.1, -1.0)])
def test_calibrate_k_rejects_nonpositive(d, h):
    with pytest.raises(ValueError):
        calibrate_k(d, h)


def test_scaled_k_identity_and_doubling():
    assert scaled_k(27.0, 0.17, 0.17) == pytest.approx(27.0, rel=1e-12)
    assert scaled_k(27.0, 0.34, 0.17) == pytest.approx(27.0 * 2 ** (-1 / 3), rel=1e-12)


@pytest.mark.parametrize("m,m_anchor", [(0.0, 0.17), (-1.0, 0.17), (0.17, 0.0), (0.17, -2.0)])
def test_scaled_k_rejects_nonpositive_mass(m, m_anchor):
    with pytest.raises(ValueError):
        scaled_k(27.0, m, m_anchor)


def _real_rows():
    ok = measure.ok_segment_rows(measure.load_segment_table(SEGMENT_CSV))
    return {r.taxon: r for r in ok.itertuples()}


def _real_anchor():
    g = _real_rows()["GMOH"]
    d = pushoff_distance_m(g.L1_m, g.L2_m, g.L3_m, takeoff.C_CROUCH)
    return g, d, calibrate_k(d, takeoff.H_ANCHOR_M)


def test_real_calibration_gmoh():
    # SPEC M3: Model A predicts a 2.25 m vertical rise for GMOH within 0.1%
    g, d, k_anchor = _real_anchor()
    assert g.L_m == pytest.approx(0.14402, rel=1e-3)
    assert d == pytest.approx((1 - takeoff.C_CROUCH) * (g.L1_m + g.L2_m + g.L3_m), rel=1e-12)
    assert k_anchor == pytest.approx(1 + 2.25 / d, rel=1e-12)
    assert vertical_rise_m(takeoff_speed(d, k_anchor, math.pi / 2)) == pytest.approx(2.25, rel=1e-3)


def test_real_model_b_lcat_k():
    # SPEC M3: Model B gives LCAT k <= 12 body weights (Demes et al. 1999 range 6-12).
    # Untuned inputs only: c = 0.40, h = 2.25 m, exponent -1/3, masses from the CSV.
    rows = _real_rows()
    g, d, k_anchor = _real_anchor()
    k_b = scaled_k(k_anchor, rows["LCAT"].mass_kg, g.mass_kg)
    assert k_b == pytest.approx(k_anchor * (2.76 / 0.17) ** (-1 / 3), rel=1e-9)
    assert k_b <= 12
