"""M0 skeleton test for leapsim.flight: module imports and SPEC section 4 functions exist."""

SIGNATURES = {
    "leap_range_m": ["v", "theta", "dy"],
    "best_angle": ["d", "k"],
}


def test_flight_imports_and_signatures(check):
    check("flight", SIGNATURES)
