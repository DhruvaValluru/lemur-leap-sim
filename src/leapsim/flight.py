"""Drag-free projectile flight (SPEC section 5)."""

import math

from scipy.optimize import minimize_scalar

from leapsim import G
from leapsim.takeoff import takeoff_speed


def leap_range_m(v, theta, dy=0.0):
    """Horizontal range in metres for speed v (m/s), angle theta (rad), landing height change dy (m).

    dy = landing height minus takeoff height (negative = landing lower). No drag.
    """
    vy = v * math.sin(theta)
    disc = vy**2 - 2 * G * dy
    if disc < 0:
        raise ValueError(f"landing height dy={dy} m is above the apex for v={v} m/s, theta={theta} rad")
    t = (vy + math.sqrt(disc)) / G  # flight time, s (descending branch)
    return v * math.cos(theta) * t


def best_angle(d, k):
    """Return (theta in rad, range in m) maximising horizontal range.

    Level landing (dy = 0), pushoff distance d (m), force k (body weights).
    """
    if k <= 0:
        raise ValueError(f"force k must be > 0 body weights, got {k}")
    upper = math.pi / 2 if k > 1 else math.asin(k)  # keep k > sin(theta)

    def neg_range(theta):
        return -leap_range_m(takeoff_speed(d, k, theta), theta, 0.0)

    res = minimize_scalar(neg_range, bounds=(0.0, upper), method="bounded", options={"xatol": 1e-10})
    return float(res.x), float(-res.fun)
