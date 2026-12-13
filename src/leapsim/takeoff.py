"""Pushoff model (SPEC section 5). takeoff_speed is live (needed by M4); the rest is M3."""

import math

from leapsim import G

# ASSUMPTION: crouched hip-to-toe distance as a fraction of leg length; the model's one assumed parameter; swept 0.30-0.50 in M6
C_CROUCH = 0.40
H_ANCHOR_M = 2.25           # vertical jump height of the anchor record, m (Hall-Craggs 1965, as cited in Aerts 1998)
M_ANCHOR_RECORD_KG = 0.250  # mass of the record animal, kg. Informational only: per SPEC section 5,
                            # Model B scales from m_GMOH (the scanned animal's mass), not from this value.


def pushoff_distance_m(L1, L2, L3, c):
    """Pushoff distance d = (L1 + L2 + L3) * (1 - c), in metres.

    L1, L2, L3: hip-knee, knee-ankle, ankle-mt4 lengths in m (each > 0).
    c: ASSUMPTION, crouched hip-to-toe distance as a fraction of leg length
    (0 < c < 1; the model uses C_CROUCH = 0.40).
    """
    for name, v in (("L1", L1), ("L2", L2), ("L3", L3)):
        if not v > 0:
            raise ValueError(f"segment length {name} must be > 0 m, got {v}")
    if not 0 < c < 1:
        raise ValueError(f"crouch fraction c must satisfy 0 < c < 1, got {c}")
    return (L1 + L2 + L3) * (1 - c)


def takeoff_speed(d, k, theta):
    """Takeoff speed in m/s for pushoff distance d (m), force k (body weights), angle theta (rad)."""
    if d <= 0:
        raise ValueError(f"pushoff distance d must be > 0 m, got {d}")
    net = k - math.sin(theta)
    if net <= 0:
        raise ValueError(f"force k={k} body weights cannot lift off at theta={theta} rad (need k > sin(theta))")
    return math.sqrt(2 * G * d * net)


def calibrate_k(d_anchor, h_anchor):
    """Anchor force k (body weights) from a vertical jump: k = 1 + h_anchor / d_anchor.

    A constant force k*m*g over pushoff distance d_anchor (m) straight up gives a
    rise of h_anchor (m) after takeoff. Anchor: a 0.250 kg bushbaby jumping 2.25 m
    vertically (Hall-Craggs 1965, as cited in Aerts 1998, Phil Trans R Soc B).
    Known limit: the record is for Galago senegalensis and the scan is Galago moholi.
    """
    if not d_anchor > 0:
        raise ValueError(f"pushoff distance d_anchor must be > 0 m, got {d_anchor}")
    if not h_anchor > 0:
        raise ValueError(f"jump height h_anchor must be > 0 m, got {h_anchor}")
    return 1 + h_anchor / d_anchor


def scaled_k(k_anchor, m, m_anchor):
    """Model B size-scaled k (body weights): k_anchor * (m / m_anchor) ** (-1/3).

    m and m_anchor in kg. Muscle force scales with area, m^(2/3), so force in
    body weights scales as m^(-1/3). Per SPEC section 5, m_anchor is m_GMOH.
    """
    if not m > 0:
        raise ValueError(f"mass m must be > 0 kg, got {m}")
    if not m_anchor > 0:
        raise ValueError(f"anchor mass m_anchor must be > 0 kg, got {m_anchor}")
    return k_anchor * (m / m_anchor) ** (-1 / 3)


def vertical_rise_m(v):
    """Height gained after takeoff, in m, for a vertical jump at speed v (m/s): v^2 / (2 g)."""
    if v < 0:
        raise ValueError(f"takeoff speed v must be >= 0 m/s, got {v}")
    return v**2 / (2 * G)
