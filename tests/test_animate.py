"""M0 skeleton test for leapsim.animate: module imports and SPEC section 4 functions exist."""

SIGNATURES = {"main": []}


def test_animate_imports_and_signatures(check):
    check("animate", SIGNATURES)
