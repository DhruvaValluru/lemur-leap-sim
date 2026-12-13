"""Pushoff model (SPEC section 5). takeoff_speed is live (needed by M4); the rest is M3."""

import math

from leapsim import G


def pushoff_distance_m(L1, L2, L3, c):
    """Pushoff distance d = L * (1 - c), in metres."""
    raise NotImplementedError("M3")


def takeoff_speed(d, k, theta):
    """Takeoff speed in m/s for pushoff distance d (m), force k (body weights), angle theta (rad)."""
    if d <= 0:
        raise ValueError(f"pushoff distance d must be > 0 m, got {d}")
    net = k - math.sin(theta)
    if net <= 0:
        raise ValueError(f"force k={k} body weights cannot lift off at theta={theta} rad (need k > sin(theta))")
    return math.sqrt(2 * G * d * net)


def calibrate_k(d_anchor, h_anchor):
    """Anchor force k (body weights) from a vertical jump of height h_anchor (m)."""
    raise NotImplementedError("M3")


def scaled_k(k_anchor, m, m_anchor):
    """Model B size-scaled k for mass m (kg) relative to the anchor mass (kg)."""
    raise NotImplementedError("M3")
