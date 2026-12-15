"""Tests for leapsim.reference (SPEC M8). Every value must trace to a committed file."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from leapsim import experiments, flight, reference, takeoff

SIGNATURES = {
    "published_force_limit": ["path"],
    "published_range_m": ["path"],
    "reference_animal": ["table"],
    "segment_proportions": ["table"],
    "anchor": ["c", "table"],
    "solve_models": ["L1", "L2", "L3", "mass_kg", "c", "table"],
    "reference_leap": ["c", "table"],
    "reference_frames": ["c", "table", "times", "ndigits", "kw"],
}
REPO = Path(__file__).resolve().parents[1]
SEGMENTS = pd.read_csv(REPO / "results" / "segment_lengths.csv", dtype={"dlc_id": str}).set_index("taxon")
PUBLISHED = pd.read_csv(REPO / "results" / "published_leaps.csv", dtype=str, keep_default_na=False).set_index("taxon")
COMPARISON = pd.read_csv(REPO / "results" / "species_comparison.csv")


def test_reference_imports_and_signatures(check):
    check("reference", SIGNATURES)


def test_animal_is_the_committed_lcat_row():
    a = reference.reference_animal()
    row = SEGMENTS.loc["LCAT"]
    assert a["name"] == "LCAT_6848" and a["dlc_id"] == row["dlc_id"] == "6848"
    assert a["species"] == "Lemur catta"
    for key in ("L1_m", "L2_m", "L3_m", "mass_kg"):
        assert a[key] == row[key]
    assert a["L_m"] == pytest.approx(row["L_m"], rel=1e-14)
    assert a["rel_leg_length"] == pytest.approx(row["rel_leg_length"], rel=1e-12)
    assert a["n_animals"] == 1
    assert "ONE measured animal" in a["note"] and "not a population average" in a["note"]
    assert "only true lemur" in a["note"]


def test_force_limit_equals_the_committed_published_value():
    f = reference.published_force_limit()
    notes = PUBLISHED.loc["LCAT", "notes"]
    assert f["quote"] == "Vertical peak forces do not exceed 3 times weight force"
    assert f["quote"] in notes
    assert f["k"] == 3.0 and f"do not exceed {f['k']:g} times weight force" in notes
    assert f["source"] == PUBLISHED.loc["LCAT", "source"] and f["source"].startswith("Franz TM, Demes B, Carlson KJ")
    assert f["url"] == PUBLISHED.loc["LCAT", "url"]
    assert f["refers_to"] == PUBLISHED.loc["LCAT", "refers_to"]
    # the committed CSV row is the hand-entered record in experiments.PUBLISHED
    entry = next(p for p in experiments.PUBLISHED if p["taxon"] == "LCAT")
    assert entry["notes"] == notes and entry["source"] == f["source"]


def test_published_range_from_the_same_row():
    r = reference.published_range_m()
    assert PUBLISHED.loc["LCAT", "value"] == "0.5-2" and PUBLISHED.loc["LCAT", "units"] == "m"
    assert (r["min_m"], r["max_m"]) == (0.5, 2.0)
    assert r["quote"] == PUBLISHED.loc["LCAT", "quote"]
    assert r["source"] == reference.published_force_limit()["source"]


def test_missing_force_sentence_raises_instead_of_inventing(tmp_path):
    df = pd.read_csv(REPO / "results" / "published_leaps.csv", dtype=str, keep_default_na=False)
    df.loc[df["taxon"] == "LCAT", "notes"] = "running jumps; the model is a standing leap."
    df.to_csv(tmp_path / "p.csv", index=False)
    with pytest.raises(ValueError, match="no force value is invented"):
        reference.published_force_limit(tmp_path / "p.csv")
    df.loc[df["taxon"] == "LCAT", "value"] = "about two"
    df.to_csv(tmp_path / "p.csv", index=False)
    with pytest.raises(ValueError, match="not a range"):
        reference.published_range_m(tmp_path / "p.csv")
    with pytest.raises(ValueError, match="exactly one"):
        df[df["taxon"] != "LCAT"].to_csv(tmp_path / "q.csv", index=False)
        reference.published_force_limit(tmp_path / "q.csv")


def test_models_a_and_b_equal_the_committed_comparison():
    ref = reference.reference_leap()
    for model in ("A", "B"):
        row = COMPARISON[(COMPARISON.taxon == "LCAT") & (COMPARISON.model == model)].iloc[0]
        for col in experiments.MODEL_COLUMNS:
            assert ref["models"][model][col] == pytest.approx(row[col], rel=1e-12), (model, col)


def test_force_limited_leap_is_the_existing_physics_with_k_3():
    ref = reference.reference_leap()
    a, fl = ref["animal"], ref["models"]["force_limited"]
    d = takeoff.pushoff_distance_m(a["L1_m"], a["L2_m"], a["L3_m"], takeoff.C_CROUCH)
    theta, rng = flight.best_angle(d, 3.0)
    assert fl["k"] == ref["force"]["k"] == 3.0
    assert fl["d_m"] == pytest.approx(d, rel=1e-14)
    assert fl["best_angle_rad"] == pytest.approx(theta, abs=1e-9)
    assert fl["max_range_m"] == pytest.approx(rng, rel=1e-12)
    assert fl["takeoff_speed_ms"] == pytest.approx(takeoff.takeoff_speed(d, 3.0, theta), rel=1e-12)
    assert fl["max_vertical_rise_m"] == pytest.approx(2.0 * d, rel=1e-12)   # h = d (k - 1)
    # physically sensible and far below the calibrated models
    assert 0.5 < fl["max_range_m"] < 1.5 and 2.0 < fl["takeoff_speed_ms"] < 4.0
    assert fl["max_range_m"] < ref["models"]["B"]["max_range_m"] < ref["models"]["A"]["max_range_m"]
    pub = ref["published_range"]
    assert ref["within_published_range"] is (pub["min_m"] <= fl["max_range_m"] <= pub["max_m"])


def test_assumptions_are_labelled():
    ref = reference.reference_leap()
    text = " ".join(ref["assumptions"])
    assert text.count("ASSUMPTION") >= 2
    for word in ("VERTICAL PEAK", "RUNNING", "MEAN", "STANDING", "upper-bound", "not a measurement",
                 "ONE measured animal", "Lemur catta (n=3) and Eulemur fulvus (n=3) together"):
        assert word in text, word
    assert "ASSUMPTION" in reference.MODEL_LABELS["force_limited"]


def test_proportions_and_anchor():
    p = reference.segment_proportions()
    assert sum(p) == pytest.approx(1.0, abs=1e-15)
    row = SEGMENTS.loc["LCAT"]
    assert p[0] == pytest.approx(row["L1_m"] / row["L_m"], rel=1e-12)
    k_anchor, m_anchor = reference.anchor()
    assert m_anchor == SEGMENTS.loc["GMOH", "mass_kg"]
    assert k_anchor == pytest.approx(COMPARISON[(COMPARISON.taxon == "GMOH")].iloc[0]["k"], rel=1e-12)
    assert reference.anchor(0.30)[0] < k_anchor < reference.anchor(0.50)[0]   # re-calibrated with c


def test_reference_frames_and_json():
    ref = reference.reference_leap()
    frames = reference.reference_frames(ndigits=5)
    assert set(frames) == set(reference.MODEL_KEYS) == {"A", "B", "force_limited"}
    for key, fr in frames.items():
        hip = fr["points"]["hip"]
        assert hip[-1][0] - hip[fr["meta"]["takeoff_index"]][0] == pytest.approx(
            ref["models"][key]["max_range_m"], abs=2e-5)
        assert fr["meta"]["k"] == ref["models"][key]["k"]
        assert fr["meta"]["t_flight_s"] == ref["models"][key]["flight_time_s"]
    json.dumps({"reference": ref, "frames": frames})
    assert math.isfinite(ref["models"]["force_limited"]["apex_rise_m"])


def test_force_limit_is_not_presented_as_the_animals_maximum():
    text = " ".join(reference.reference_leap()["assumptions"])
    for word in ("submaximal lab jumps", "not the animal's maximum force", "can leap farther"):
        assert word in text, word
    assert reference.FORCE_NOT_MAX_NOTE in reference.FORCE_ASSUMPTION
    label = reference.MODEL_LABELS["force_limited"]
    assert "not a maximum" in label and "ASSUMPTION" in label


def test_upper_bound_wording_is_scoped_to_the_lab_jumps():
    """'upper-bound' must not read as a limit on the animal next to 'not the maximum force'."""
    text = reference.FORCE_ASSUMPTION
    assert "upper-bound style illustration for those lab jumps only" in text
    assert "not a limit on what the animal can do" in text
    assert "not a measurement" in text
    assert "upper-bound style illustration of those lab jumps" not in text
    assert text.index("upper-bound") < text.index("not a limit on what the animal can do")
    assert reference.FIGURE_NOTE == (
        "The animal is an illustration: only the hip path, the planted toe and the three leg lengths come "
        "from the model; the body, arms, head, tail and the way the leg folds are drawn for clarity and "
        "change no number.")
    assert not hasattr(reference, "DIAGRAM_NOTE")        # the stick-diagram wording is gone with the stick figure
