"""M0 skeleton test for leapsim.run_all: module imports and SPEC section 4 functions exist."""

SIGNATURES = {"main": []}


def test_run_all_imports_and_signatures(check):
    check("run_all", SIGNATURES)
