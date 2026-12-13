"""M0 skeleton test for leapsim.takeoff: module imports and SPEC section 4 functions exist."""

SIGNATURES = {
    "pushoff_distance_m": ["L1", "L2", "L3", "c"],
    "takeoff_speed": ["d", "k", "theta"],
    "calibrate_k": ["d_anchor", "h_anchor"],
    "scaled_k": ["k_anchor", "m", "m_anchor"],
}


def test_takeoff_imports_and_signatures(check):
    check("takeoff", SIGNATURES)
