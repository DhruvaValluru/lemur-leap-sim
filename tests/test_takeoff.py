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
