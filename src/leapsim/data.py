"""DLC weight and animal records (SPEC section 3a). Implemented in M1."""
from pathlib import Path

import pandas as pd

ANIMAL_LIST_NAME = "DataRecord_2_DLC_Animal_List_05Feb2019.csv"

# real header -> loader name, in output order (age_at_death_y comes from the Animal List)
_RENAME = {
    "Taxon": "taxon",
    "DLC_ID": "dlc_id",
    "Sex": "sex",
    "DOB": "dob",
    "DOD": "dod",
    "AgeAtDeath_y": "age_at_death_y",
    "Weight_g": "weight_g",
    "Weight_Date": "weight_date",
    "AgeAtWt_y": "age_at_wt_y",
    "Age_Category": "age_category",
    "Preg_Status": "preg_status",
}


class NotInDataError(KeyError):
    """Requested animal or taxon is absent from the loaded data."""

    def __str__(self):
        return str(self.args[0])


def load_weights(path, animal_list_path=None):
    """Load the DLC weight file into a DataFrame with snake_case columns.

    age_at_death_y (years) is left-joined from the Animal List by dlc_id.
    dlc_id stays text exactly as written in the file. weight_g is in grams.
    """
    path = Path(path)
    if animal_list_path is None:
        animal_list_path = path.parent / ANIMAL_LIST_NAME
    animal_list_path = Path(animal_list_path)
    if not animal_list_path.is_file():
        raise FileNotFoundError(f"Animal List not found: {animal_list_path}")

    weights = pd.read_csv(path, encoding="latin-1", dtype={"DLC_ID": str}, low_memory=False)
    animals = pd.read_csv(
        animal_list_path, encoding="latin-1", dtype={"DLC_ID": str},
        usecols=["DLC_ID", "AgeAtDeath_y"],
    )
    missing = [c for c in _RENAME if c not in weights.columns and c != "AgeAtDeath_y"]
    if missing:
        raise ValueError(f"weight file {path} lacks columns {missing}")
    assert animals["DLC_ID"].is_unique, "DLC_ID is not unique in the Animal List"

    n = len(weights)
    df = weights.merge(animals, on="DLC_ID", how="left", validate="many_to_one")
    assert len(df) == n, "join changed the row count"
    return df[list(_RENAME)].rename(columns=_RENAME)


def adult_mass_kg(df, dlc_id):
    """Median adult non-pregnant mass of one animal, in kg."""
    dlc_id = str(dlc_id)
    rows = df[df["dlc_id"] == dlc_id]
    if rows.empty:
        raise NotInDataError(f"dlc_id {dlc_id!r} not in data")
    adult = rows[(rows["age_category"] == "adult") & (rows["preg_status"] != "P")]
    grams = adult["weight_g"].dropna()
    if grams.empty:
        raise ValueError(f"dlc_id {dlc_id!r} has no adult non-pregnant weight rows")
    return float(grams.median()) / 1000.0


def species_mass_kg(df, taxon):
    """Adult non-pregnant mass for a taxon, in kg: median of per-animal adult medians."""
    rows = df[df["taxon"] == taxon]
    if rows.empty:
        raise NotInDataError(f"taxon {taxon!r} not in data")
    adult = rows[(rows["age_category"] == "adult") & (rows["preg_status"] != "P")]
    per_animal = adult.dropna(subset=["weight_g"]).groupby("dlc_id")["weight_g"].median()
    if per_animal.empty:
        raise ValueError(f"taxon {taxon!r} has no adult non-pregnant weight rows")
    return float(per_animal.median()) / 1000.0
