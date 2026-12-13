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
BLOCKED = {"HGG", "MMUR"}
MEASURED = TAXA - BLOCKED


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
    assert len(blocked) == 4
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


# ---- M6: experiments (committed results/segment_lengths.csv only; no data/, no network)
from leapsim import measure

CS = (0.30, 0.35, 0.40, 0.45, 0.50)
M6_FILES = ["exp1_swap", "exp2_sensitivity", "exp3_scatter"]


@pytest.fixture(scope="module")
def seg():
    return measure.load_segment_table().set_index("taxon")


@pytest.fixture(scope="module")
def swap():
    return experiments.run_swap()


@pytest.fixture(scope="module")
def sens():
    return experiments.run_sensitivity()


def _hyp(swap, model):
    return swap[swap.taxon.str.contains("hypothetical") & (swap.model == model)].iloc[0]


def test_swap_leg_length(swap, seg):
    rel = seg.loc["GMOH", "L_m"] / seg.loc["GMOH", "mass_kg"] ** (1 / 3)
    assert seg.loc["LTAR", "mass_kg"] == pytest.approx(0.172)
    for model in "AB":
        h = _hyp(swap, model)
        assert h.L_m == pytest.approx(rel * 0.172 ** (1 / 3), rel=1e-9)
        assert h.mass_kg == pytest.approx(0.172)
        assert h.d_m == pytest.approx(h.L_m * (1 - takeoff.C_CROUCH), rel=1e-12)
    assert len(swap) == 6 and set(swap.model) == {"A", "B"}
    assert list(dict.fromkeys(swap.taxon)) == ["GMOH", "LTAR", experiments.HYPOTHETICAL]


def test_swap_real_ltar_beside_hypothetical(swap, seg, comp):
    """The real loris rows use its measured leg; the swap rows are labelled hypothetical and distinct."""
    real = swap[swap.taxon == "LTAR"]
    hyp = swap[swap.taxon.str.contains("hypothetical")]
    assert len(real) == 2 and len(hyp) == 2
    assert (hyp.taxon == experiments.HYPOTHETICAL).all() and "hypothetical" in experiments.HYPOTHETICAL
    assert not real.taxon.str.contains("hypothetical").any()
    assert real.L_m.to_numpy() == pytest.approx(seg.loc["LTAR", "L_m"], rel=1e-12)
    assert real.rel_leg_length.to_numpy() == pytest.approx(seg.loc["LTAR", "rel_leg_length"], rel=1e-9)
    assert (real.L_m.to_numpy() != hyp.L_m.to_numpy()).all()
    for model in "AB":
        r = real[real.model == model].iloc[0]
        c = _row(comp, "LTAR", model)
        assert r.max_range_m == pytest.approx(c.max_range_m, rel=1e-9)
        assert r.max_vertical_rise_m == pytest.approx(c.max_vertical_rise_m, rel=1e-9)
    for r in swap.itertuples():
        assert r.rel_leg_length == pytest.approx(r.L_m / r.mass_kg ** (1 / 3), rel=1e-9)


def test_not_measured_note_counts_from_table(seg):
    table = seg.reset_index()
    n_ok = int((table.status == "ok").sum())
    note = experiments.not_measured_note()
    assert n_ok == 3 and note.startswith(f"n = {n_ok} measured species")
    assert "HGG" in note and "MMUR" in note and "LTAR" not in note
    fewer = table.copy()
    fewer.loc[fewer.taxon == "LTAR", "status"] = "blocked"
    assert experiments.not_measured_note(fewer) == "n = 2 measured species; HGG, MMUR, LTAR not measured"


def test_swap_model_a_rise_follows_d_ratio(swap):
    h, g = _hyp(swap, "A"), swap[(swap.taxon == "GMOH") & (swap.model == "A")].iloc[0]
    assert h.k == pytest.approx(g.k, rel=1e-12)
    assert h.max_vertical_rise_m / g.max_vertical_rise_m == pytest.approx(h.d_m / g.d_m, rel=1e-9)
    assert h.max_vertical_rise_m == pytest.approx(h.d_m * (h.k - 1), rel=1e-9)
    assert g.max_vertical_rise_m == pytest.approx(2.25, rel=1e-9)


def test_swap_model_b_k_scaled(swap, seg):
    h, g = _hyp(swap, "B"), swap[(swap.taxon == "GMOH") & (swap.model == "B")].iloc[0]
    assert h.k == pytest.approx(g.k * (0.172 / seg.loc["GMOH", "mass_kg"]) ** (-1 / 3), rel=1e-9)


def test_sensitivity_shape(sens):
    assert len(sens) == 30
    assert sorted(set(sens.c.round(2))) == list(CS)
    assert set(sens.taxon) == MEASURED and set(sens.model) == {"A", "B"}
    assert (sens.groupby(["c", "model"]).taxon.nunique() == 3).all()
    assert sens.order_differs_from_c040.dtype == bool
    assert not sens[sens.c.round(2) == 0.40].order_differs_from_c040.any()


def test_sensitivity_recalibrates_anchor(sens):
    g = sens[sens.taxon == "GMOH"]
    assert g.max_vertical_rise_m.to_numpy() == pytest.approx(2.25, rel=1e-9)
    ka = sens.groupby("c").k_anchor.first().sort_index()
    assert ka.is_monotonic_increasing and ka.nunique() == 5
    for r in sens.itertuples():
        assert r.max_vertical_rise_m == pytest.approx(r.d_m * (r.k - 1), rel=1e-9)
        assert r.k_le_12 == (r.k <= 12)


def test_sensitivity_lcat_model_b_k(sens):
    b = sens[(sens.taxon == "LCAT") & (sens.model == "B")].set_index(sens.c.round(2)[(sens.taxon == "LCAT") & (sens.model == "B")])
    assert b.loc[0.30, "k"] == pytest.approx(9.21, rel=1e-2)
    assert b.loc[0.50, "k"] == pytest.approx(12.73, rel=1e-2)
    assert b.loc[0.30, "k_le_12"] and not b.loc[0.50, "k_le_12"]


def test_sensitivity_rank_matches_ranges(sens):
    for (_, _), grp in sens.groupby(["c", "model"]):
        best = grp.sort_values("max_range_m", ascending=False)
        assert list(best["rank"]) == [1, 2, 3]
        assert grp.order.iloc[0] == " > ".join(best.taxon)


def test_scatter_rows(swap):
    sc = experiments.run_scatter()
    measured = sc[sc.kind == "measured"]
    assert set(measured.taxon) == MEASURED and len(measured) == 6
    hyp = sc[sc.kind == "hypothetical"]
    assert len(hyp) == 2 and hyp.taxon.str.contains("hypothetical").all()
    for r in sc.itertuples():
        assert r.rel_leg_length == pytest.approx(r.L_m / r.mass_kg ** (1 / 3), rel=1e-9)
    assert hyp.max_range_m.to_numpy() == pytest.approx(
        swap[swap.taxon.str.contains("hypothetical")].max_range_m.to_numpy(), rel=1e-12)


def test_m6_files_written_and_blocked_animals_absent(tmp_path):
    experiments.run_swap(out_dir=tmp_path)
    experiments.run_sensitivity(out_dir=tmp_path)
    experiments.run_scatter(out_dir=tmp_path)
    for name in M6_FILES:
        png = tmp_path / f"{name}.png"
        assert png.stat().st_size > 5000 and png.read_bytes()[:4] == b"\x89PNG"
        df = pd.read_csv(tmp_path / f"{name}.csv")
        assert len(df) > 0
        # the swap row is labelled hypothetical and is distinct from the real LTAR row
        ltar = df[df.taxon.str.contains("LTAR")]
        assert set(ltar.taxon) <= {"LTAR", experiments.HYPOTHETICAL}
        if name != "exp2_sensitivity":
            assert set(ltar.taxon) == {"LTAR", experiments.HYPOTHETICAL}
            real, hyp = ltar[ltar.taxon == "LTAR"], ltar[ltar.taxon == experiments.HYPOTHETICAL]
            assert (real.L_m.to_numpy() != hyp.L_m.to_numpy()).all()
        assert not df.taxon.str.contains("HGG|MMUR").any()


LENGTH_COLUMNS = ["L1_m", "L2_m", "L3_m", "L_m", "rel_leg_length", "L1_over_L2", "max_round_diff_pct", "d_m"]


def test_no_leg_length_for_blocked_animals_in_any_results_csv():
    """HGG and MMUR have no landmarks: no leg length (or anything computed from one) in results/*.csv."""
    seen = 0
    for path in sorted(experiments.RESULTS_DIR.glob("*.csv")):
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        if "taxon" not in df.columns or path.name == "published_leaps.csv":
            continue
        seen += 1
        rows = df[df.taxon.str.contains("HGG|MMUR")]
        for col in LENGTH_COLUMNS + experiments.MODEL_COLUMNS:
            if col in rows.columns:
                assert (rows[col] == "").all(), (path.name, col)
        if path.name not in ("segment_lengths.csv", "species_comparison.csv"):
            assert len(rows) == 0, path.name
    assert seen >= 5
    seg_csv = pd.read_csv(experiments.RESULTS_DIR / "segment_lengths.csv", dtype=str, keep_default_na=False)
    assert set(seg_csv[seg_csv.status == "blocked"].taxon) == BLOCKED
