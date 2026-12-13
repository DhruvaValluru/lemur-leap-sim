"""M0 skeleton test for leapsim.experiments: module imports and SPEC section 4 functions exist."""

SIGNATURES = {"main": []}


def test_experiments_imports_and_signatures(check):
    check("experiments", SIGNATURES)


# ---- M5: species comparison (needs only the committed results/segment_lengths.csv; no data/, no network)
import math

import pandas as pd
import pytest

from leapsim import experiments, flight, takeoff

TAXA = {"GMOH", "HGG", "LCAT", "MMUR", "LTAR"}
BLOCKED = {"HGG", "MMUR", "LTAR"}


@pytest.fixture(scope="module")
def comp():
    return experiments.run_species_comparison()


def _row(comp, taxon, model):
    return comp[(comp.taxon == taxon) & (comp.model == model)].iloc[0]


def test_species_inputs():
    inp = experiments.species_inputs()
    assert set(inp.taxon) == TAXA and len(inp) == 5
    assert inp.set_index("taxon").loc["LTAR", "role"] == "slow climber"
    assert inp[inp.taxon.isin(BLOCKED)].L_m.isna().all()
    assert (inp.mass_kg > 0).all()


def test_csv_has_ten_rows(tmp_path):
    comparison, published = experiments.write_species_comparison(tmp_path)
    df = pd.read_csv(comparison)
    assert len(df) == 10
    assert set(df.taxon) == TAXA and set(df.model) == {"A", "B"}
    assert (df.groupby("taxon").model.nunique() == 2).all()
    assert len(pd.read_csv(published)) == 5


def test_blocked_rows_are_empty(comp):
    blocked = comp[comp.taxon.isin(BLOCKED)]
    assert len(blocked) == 6
    assert (blocked.status == "blocked").all()
    assert blocked[experiments.MODEL_COLUMNS].isna().all().all()
    assert blocked.L_m.isna().all()
    ok = comp[~comp.taxon.isin(BLOCKED)]
    assert (ok.status == "ok").all()
    assert ok[experiments.MODEL_COLUMNS].notna().all().all()


def test_gmoh_models_agree(comp):
    a, b = _row(comp, "GMOH", "A"), _row(comp, "GMOH", "B")
    for col in experiments.MODEL_COLUMNS:
        assert a[col] == pytest.approx(b[col], rel=1e-12)


def test_gmoh_vertical_rise_is_anchor(comp):
    assert _row(comp, "GMOH", "A").max_vertical_rise_m == pytest.approx(2.25, rel=1e-3)


def test_lcat_model_b_k_not_above_model_a(comp):
    assert _row(comp, "LCAT", "B").k <= _row(comp, "LCAT", "A").k


def test_best_angles_below_45(comp):
    ok = comp[comp.status == "ok"]
    assert ((ok.best_angle_deg > 0) & (ok.best_angle_deg < 45)).all()


def test_range_and_speeds_recomputed(comp):
    for r in comp[comp.status == "ok"].itertuples():
        theta = math.radians(r.best_angle_deg)
        assert r.c == takeoff.C_CROUCH
        assert r.d_m == pytest.approx(r.L_m * (1 - r.c), rel=1e-12)
        assert r.takeoff_speed_ms == pytest.approx(takeoff.takeoff_speed(r.d_m, r.k, theta), rel=1e-12)
        assert r.max_range_m == pytest.approx(flight.leap_range_m(r.takeoff_speed_ms, theta), rel=1e-9)
        assert r.max_vertical_rise_m == pytest.approx(r.d_m * (r.k - 1), rel=1e-9)
        assert r.vertical_takeoff_speed_ms < r.takeoff_speed_ms


def test_published_table():
    pub = experiments.published_table()
    assert len(pub) == 5 and set(pub.taxon) == TAXA
    for r in pub.itertuples():
        found = r.url.startswith("https://")
        assert found != (r.value == experiments.NOT_FOUND)
        if "europepmc.org" in r.url:
            assert "Europe PMC" in r.notes and "scripted access" in r.notes
        if found:
            assert r.source and r.quote and r.refers_to and r.kind
            assert len(r.quote.split()) < 25
        assert r.accessed == "2026-12-13"
    ltar = pub.set_index("taxon").loc["LTAR"]
    assert ltar.value == "no published value found (qualitative: Lorisinae never seen to leap)"
    assert ltar.url.startswith("https://") and ltar.quote
