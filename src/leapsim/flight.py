"""Drag-free projectile flight (SPEC section 5). Implemented in M4."""


def leap_range_m(v, theta, dy=0.0):
    """Horizontal range in metres for speed v (m/s), angle theta (rad), landing height change dy (m)."""
    raise NotImplementedError("M4")


def best_angle(d, k):
    """Return (theta in rad, range in m) maximising horizontal range."""
    raise NotImplementedError("M4")
