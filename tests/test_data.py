"""Tests for leapsim.data: import check (M0) and the M1 loader pass rule."""
from pathlib import Path

import pandas as pd
import pytest

from leapsim import data

SIGNATURES = {
    "load_weights": ["path", "animal_list_path"],
    "adult_mass_kg": ["df", "dlc_id"],
    "species_mass_kg": ["df", "taxon"],
}

COLUMNS = [
    "taxon", "dlc_id", "sex", "dob", "dod", "age_at_death_y", "weight_g",
    "weight_date", "age_at_wt_y", "age_category", "preg_status",
]

DLC = Path(__file__).resolve().parents[1] / "data" / "dlc"
WEIGHTS = DLC / "DataRecord_3_DLC_Weight_File_05Feb2019.csv"
ANIMALS = DLC / "DataRecord_2_DLC_Animal_List_05Feb2019.csv"
needs_data = pytest.mark.skipif(
    not (WEIGHTS.exists() and ANIMALS.exists()), reason="DLC data files absent"
)


def test_data_imports_and_signatures(check):
    check("data", SIGNATURES)


# ---------- real data (pass rule) ----------

@pytest.fixture(scope="module")
def df():
    return data.load_weights(WEIGHTS)


@needs_data
def test_columns_and_counts(df):
    assert list(df.columns) == COLUMNS
    assert len(df) == 82609
    assert df.dlc_id.nunique() == 2270
    assert df.taxon.nunique() == 27
    assert all(isinstance(v, str) for v in df.dlc_id)


@needs_data
@pytest.mark.parametrize(
    "dlc_id, expected_kg",
    [("3185", 0.170), ("1353", 0.970), ("6848", 2.760), ("7019", 0.065), ("1902", 0.172)],
)
def test_adult_mass_kg(df, dlc_id, expected_kg):
    assert data.adult_mass_kg(df, dlc_id) == pytest.approx(expected_kg, rel=0.01)


@needs_data
def test_text_ids_found(df):
    ids = set(df.dlc_id)
    assert "977" in ids
    assert "0005" in ids


@needs_data
def test_absent_id_raises_not_in_data(df):
    with pytest.raises(KeyError, match="not in data") as exc:
        data.adult_mass_kg(df, "3123")
    assert "3123" in str(exc.value)


@needs_data
def test_age_at_death_joined(df):
    has_dod = df[df.dod.notna()]
    assert has_dod.age_at_death_y.notna().any()
    assert (df.groupby("dlc_id").age_at_death_y.nunique(dropna=False) == 1).all()


@needs_data
def test_species_mass_real(df):
    m = data.species_mass_kg(df, "GMOH")
    assert 0.1 < m < 0.3  # kg, Galago moholi
    with pytest.raises(KeyError, match="not in data"):
        data.species_mass_kg(df, "ZZZZ")


# ---------- synthetic (no data files needed) ----------

W_HEAD = "Taxon,DLC_ID,Sex,Name,DOB,Weight_g,Weight_Date,AgeAtWt_y,DOD,Age_Category,Preg_Status"
W_ROWS = [
    "AAA,0005,F,Caf\xe9,1/1/2000,100,1/1/2005,5.0,1/1/2010,adult,NP",
    "AAA,0005,F,Caf\xe9,1/1/2000,200,1/1/2006,6.0,1/1/2010,adult,NP",
    "AAA,0005,F,Caf\xe9,1/1/2000,300,1/1/2007,7.0,1/1/2010,adult,NP",
    "AAA,0005,F,Caf\xe9,1/1/2000,900,1/1/2008,8.0,1/1/2010,adult,P",
    "AAA,0005,F,Caf\xe9,1/1/2000,10,1/1/2001,1.0,1/1/2010,IJ,NP",
    "AAA,0005,F,Caf\xe9,1/1/2000,50,1/1/2002,2.0,1/1/2010,young_adult,NP",
    "AAA,977,M,Bob,1/1/2001,400,1/1/2006,5.0,,adult,NP",
    "BBB,12,M,Kid,1/1/2015,30,6/1/2015,0.4,,IJ,NP",
]
A_HEAD = "Taxon,DLC_ID,DOD,AgeAtDeath_y"
A_ROWS = ["AAA,0005,1/1/2010,10.0", "AAA,977,,", "BBB,12,,", "CCC,5,1/1/1999,3.0"]


def _write(tmp_path, a_rows=A_ROWS, animal_name="DataRecord_2_DLC_Animal_List_05Feb2019.csv"):
    w = tmp_path / "weights.csv"
    w.write_text("\n".join([W_HEAD] + W_ROWS) + "\n", encoding="latin-1")
    a = tmp_path / animal_name
    a.write_text("\n".join([A_HEAD] + list(a_rows)) + "\n", encoding="latin-1")
    return w, a


def test_synthetic_load_roundtrip(tmp_path):
    w, _ = _write(tmp_path)
    df = data.load_weights(w)  # default animal list beside the weight file
    assert list(df.columns) == COLUMNS
    assert len(df) == len(W_ROWS)  # join keeps row count
    assert set(df.dlc_id) == {"0005", "977", "12"}  # "0005" not 5, and not "5"
    assert all(isinstance(v, str) for v in df.dlc_id)
    assert (df[df.dlc_id == "0005"].age_at_death_y == 10.0).all()
    assert df[df.dlc_id == "977"].age_at_death_y.isna().all()


def test_synthetic_explicit_animal_list(tmp_path):
    w, a = _write(tmp_path, animal_name="other.csv")
    df = data.load_weights(w, animal_list_path=a)
    assert len(df) == len(W_ROWS)


def test_synthetic_missing_animal_list(tmp_path):
    w, a = _write(tmp_path)
    a.unlink()
    with pytest.raises(FileNotFoundError, match="DataRecord_2_DLC_Animal_List_05Feb2019.csv"):
        data.load_weights(w)


def test_synthetic_duplicate_animal_ids_rejected(tmp_path):
    w, _ = _write(tmp_path, a_rows=A_ROWS + ["AAA,977,,"])
    with pytest.raises(Exception):
        data.load_weights(w)


def test_synthetic_adult_mass(tmp_path):
    w, _ = _write(tmp_path)
    df = data.load_weights(w)
    # adult NP rows 100, 200, 300 g -> median 200 g; P (900) and non-adult rows excluded
    assert data.adult_mass_kg(df, "0005") == pytest.approx(0.200)
    assert data.adult_mass_kg(df, "977") == pytest.approx(0.400)
    with pytest.raises(KeyError, match="not in data"):
        data.adult_mass_kg(df, "5")  # "5" is not "0005"
    with pytest.raises(KeyError, match="not in data"):
        data.adult_mass_kg(df, "3123")
    with pytest.raises(ValueError, match="no adult"):
        data.adult_mass_kg(df, "12")


def test_synthetic_species_mass(tmp_path):
    w, _ = _write(tmp_path)
    df = data.load_weights(w)
    # animals 0.200 kg and 0.400 kg -> median of per-animal medians 0.300 kg
    assert data.species_mass_kg(df, "AAA") == pytest.approx(0.300)
    with pytest.raises(KeyError, match="not in data"):
        data.species_mass_kg(df, "ZZZ")
    with pytest.raises(ValueError):
        data.species_mass_kg(df, "BBB")  # taxon present, no adult rows
