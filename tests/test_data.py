"""M0 skeleton test for leapsim.data: module imports and SPEC section 4 functions exist."""

SIGNATURES = {
    "load_weights": ["path"],
    "adult_mass_kg": ["df", "dlc_id"],
    "species_mass_kg": ["df", "taxon"],
}


def test_data_imports_and_signatures(check):
    check("data", SIGNATURES)
