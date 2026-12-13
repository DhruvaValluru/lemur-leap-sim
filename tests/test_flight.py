"""M0 skeleton test for leapsim.flight: module imports and SPEC section 4 functions exist."""

SIGNATURES = {
    "leap_range_m": ["v", "theta", "dy"],
    "best_angle": ["d", "k"],
}


def test_flight_imports_and_signatures(check):
    check("flight", SIGNATURES)


# --- M4: projectile flight and best launch angle ---
import math

import pytest

from leapsim import G
from leapsim.flight import best_angle, leap_range_m
from leapsim.takeoff import takeoff_speed

KS = [2, 5, 10, 50, 200]


def test_range_hand_check():
    # SPEC M4: v = 5 m/s, theta = pi/4, dy = 0 gives R = 2.5493 m within 0.1%
    assert leap_range_m(5, math.pi / 4, 0) == pytest.approx(2.5493, rel=1e-3)


@pytest.mark.parametrize("v", [0.5, 3.0, 5.0, 8.0])
@pytest.mark.parametrize("theta", [0.2, math.pi / 6, math.pi / 4, 1.2])
def test_range_matches_level_ground_formula(v, theta):
    assert leap_range_m(v, theta) == pytest.approx(v**2 * math.sin(2 * theta) / G, rel=1e-12)


def test_lower_landing_is_longer():
    assert leap_range_m(5, math.pi / 4, -1) > leap_range_m(5, math.pi / 4, 0)


def test_higher_landing_is_shorter():
    r = leap_range_m(5, math.pi / 4, 0.3)
    assert 0 < r < leap_range_m(5, math.pi / 4, 0)


def test_landing_point_satisfies_trajectory():
    v, theta, dy = 5.0, 0.7, -1.0
    r = leap_range_m(v, theta, dy)
    t = r / (v * math.cos(theta))
    assert v * math.sin(theta) * t - 0.5 * G * t**2 == pytest.approx(dy, rel=1e-12)


def test_unreachable_height_raises():
    # apex for v = 5, theta = pi/4 is about 0.637 m
    with pytest.raises(ValueError):
        leap_range_m(5, math.pi / 4, 1.0)


@pytest.mark.parametrize("k", KS)
def test_best_angle_below_45_degrees(k):
    theta, r = best_angle(0.1, k)
    assert 0 < theta < math.pi / 4
    assert r > 0


def test_best_angle_increases_with_k():
    thetas = [best_angle(0.1, k)[0] for k in KS]
    assert all(a < b for a, b in zip(thetas, thetas[1:]))


def test_best_angle_approaches_45_degrees():
    theta, _ = best_angle(0.1, 200)
    assert math.degrees(math.pi / 4 - theta) < 0.5


@pytest.mark.parametrize("k", KS)
def test_best_angle_is_true_maximum(k):
    d = 0.1
    theta, r = best_angle(d, k)
    assert r == pytest.approx(leap_range_m(takeoff_speed(d, k, theta), theta, 0.0), rel=1e-12)
    for off in (-0.01, 0.01):
        t = theta + off
        assert r >= leap_range_m(takeoff_speed(d, k, t), t, 0.0)


@pytest.mark.parametrize("k", KS)
def test_best_angle_independent_of_d(k):
    assert best_angle(0.05, k)[0] == pytest.approx(best_angle(0.2, k)[0], abs=1e-4)


def test_best_range_scales_with_d():
    assert best_angle(0.2, 10)[1] == pytest.approx(4 * best_angle(0.05, 10)[1], rel=1e-4)


@pytest.mark.parametrize("k", [0, -1])
def test_best_angle_rejects_nonpositive_k(k):
    with pytest.raises(ValueError):
        best_angle(0.1, k)
