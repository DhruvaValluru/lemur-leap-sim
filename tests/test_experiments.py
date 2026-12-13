"""M0 skeleton test for leapsim.experiments: module imports and SPEC section 4 functions exist."""

SIGNATURES = {"main": []}


def test_experiments_imports_and_signatures(check):
    check("experiments", SIGNATURES)
