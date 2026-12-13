"""DLC weight and animal records (SPEC section 3a). Implemented in M1."""


def load_weights(path):
    """Load the DLC weight file into a DataFrame with snake_case columns."""
    raise NotImplementedError("M1")


def adult_mass_kg(df, dlc_id):
    """Median adult non-pregnant mass of one animal, in kg."""
    raise NotImplementedError("M1")


def species_mass_kg(df, taxon):
    """Adult non-pregnant mass for a taxon, in kg."""
    raise NotImplementedError("M1")
