"""Model C, the energy-budget estimate of the maximum leap (SPEC M9)."""

import csv
import math
import shutil

import pytest

from leapsim import G, flight, maxleap, measure, reference, takeoff

LEMUR = reference.reference_animal()
SEG = (LEMUR["L1_m"], LEMUR["L2_m"], LEMUR["L3_m"], LEMUR["mass_kg"])


def test_energy_available_and_balance():
    assert maxleap.energy_available(2.0, 0.1, 50.0) == pytest.approx(10.0)       # J
    assert maxleap.energy_available(2.0, 0.0, 50.0) == 0.0
    with pytest.raises(ValueError):
        maxleap.energy_available(-1.0, 0.1, 50.0)
    m, d, E = 2.76, 0.178, 23.0
    for theta in (0.0, 0.3, 0.8, math.pi / 2):
        v = maxleap.takeoff_speed_energy(E, m, d, theta)
        assert 0.5 * m * v * v == pytest.approx(E - m * G * d * math.sin(theta))  # the energy balance
        # the same number as the project's push-off formula with k = E / (m g d)
        assert v == pytest.approx(takeoff.takeoff_speed(d, maxleap.implied_force_k(E, m, d), theta))


def test_limits_zero_energy_vertical_and_short_push():
    m, d = 1.0, 0.1
    assert maxleap.takeoff_speed_energy(0.0, m, d, 0.5) == 0.0                    # no energy: no leap
    assert maxleap.takeoff_speed_energy(0.5 * m * G * d, m, d, math.pi / 2) == 0.0   # cannot lift through d
    assert maxleap.takeoff_speed_energy(m * G * d, m, d, math.pi / 2) == 0.0      # exactly the lift: speed 0
    E = 10.0
    v_up = maxleap.takeoff_speed_energy(E, m, d, math.pi / 2)
    assert takeoff.vertical_rise_m(v_up) == pytest.approx(E / (m * G) - d)        # vertical: rise = E/(m g) - d
    # d -> 0: all the energy becomes speed, v -> sqrt(2 E / m), whatever the angle
    for theta in (0.2, 1.0):
        assert maxleap.takeoff_speed_energy(E, m, 1e-9, theta) == pytest.approx(math.sqrt(2 * E / m), rel=1e-6)
    zero = maxleap.solve(*SEG, 0.40, 0.0, 60.0)
    assert zero["leaps"] is False and zero["max_range_m"] == 0.0 and zero["max_vertical_rise_m"] == 0.0


def test_solve_uses_the_existing_flight_and_best_angle():
    s = maxleap.solve(*SEG, 0.40, 0.14, 60.0)
    d = takeoff.pushoff_distance_m(*SEG[:3], 0.40)
    assert s["d_m"] == d and s["energy_J"] == pytest.approx(0.14 * 60.0 * SEG[3])
    assert s["k"] == pytest.approx(0.14 * 60.0 / (G * d))
    theta, rng = flight.best_angle(d, s["k"])
    assert s["best_angle_rad"] == theta and s["max_range_m"] == rng
    assert s["max_range_m"] == pytest.approx(flight.leap_range_m(s["takeoff_speed_ms"], theta, 0.0))
    for other in (theta - 0.05, theta + 0.05):                                   # the angle really is the best
        v = maxleap.takeoff_speed_energy(s["energy_J"], SEG[3], d, other)
        assert flight.leap_range_m(v, other, 0.0) < rng
    assert s["max_vertical_rise_m"] == pytest.approx(0.14 * 60.0 / G - d)
    assert s["mean_power_W_per_kg_muscle"] == pytest.approx(60.0 / s["pushoff_time_s"])
    assert s["pushoff_time_s"] == pytest.approx(2 * d / s["takeoff_speed_ms"])


def test_monotonic_in_f_and_w():
    fs, ws = (0.05, 0.12, 0.14, 0.25, 0.40), (45.0, 60.0, 70.0, 119.0)
    by_f = [maxleap.solve(*SEG, 0.40, f, 60.0) for f in fs]
    by_w = [maxleap.solve(*SEG, 0.40, 0.14, w) for w in ws]
    for series in (by_f, by_w):
        for key in ("max_range_m", "max_vertical_rise_m", "takeoff_speed_ms", "k"):
            values = [s[key] for s in series]
            assert values == sorted(values) and len(set(values)) == len(values)


def test_low_central_high_are_ordered_and_follow_the_rule():
    rows = maxleap.load_published()
    w = maxleap.work_range(rows)
    for m in maxleap.measured_estimates():
        est = m["estimate"]
        if est["status"] != "ok":
            continue
        for key in ("range_m", "rise_m"):
            assert est[key]["low"] <= est[key]["central"] <= est[key]["high"]
        assert est["range_m"]["low"] < est["range_m"]["high"]                     # a range, not one number
        for level in maxleap.LEVELS:                                              # min x min, central x central, max x max
            assert est[level]["f"] == est["f"][level] and est[level]["w"] == w[level]
        assert "range" in est["headline"]


def test_every_published_number_has_a_quote_and_a_url():
    rows = maxleap.load_published()
    assert len(rows) > 10 and len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        assert r["used_for"].strip(), r["id"]
        if r["value"].startswith("no published value found"):
            assert r["model_value"] == "" and r["exact_quote"] == "" and r["confidence"] == "not found"
            continue
        assert len(r["exact_quote"]) > 20 and r["url"].startswith("https://") and r["citation"], r["id"]
        assert r["species"] and r["sample_condition"] and r["confidence"], r["id"]
        if r["model_value"]:
            # the number the model uses is printed in the quote (a percentage or cm may be the same value x 100)
            x = float(r["model_value"])
            shown = {f"{x:g}", f"{x * 100:g}", f"{x:.2f}"}
            assert any(s in r["exact_quote"] for s in shown), r["id"]


def test_no_published_number_is_typed_in_the_module(tmp_path):
    """Change the CSV in a temporary copy and the output changes."""
    copy = tmp_path / "published_muscle.csv"
    shutil.copy(maxleap.PUBLISHED_CSV, copy)
    base = maxleap.estimate(*SEG, taxon_group="lemur")
    with open(copy, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for r in rows:
        if "w_central" in r["used_for"]:
            r["model_value"] = "65"
        if r["id"] == "f_bonobo_table4":
            r["model_value"] = "0.16"            # the median of the borrowed pool
    with open(copy, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    changed = maxleap.estimate(*SEG, taxon_group="lemur", rows=maxleap.load_published(copy))
    assert changed["w"]["central"] == 65.0 and changed["f"]["central"] == 0.16
    assert changed["central"]["energy_J"] == pytest.approx(65.0 * 0.16 * SEG[3])
    assert changed["range_m"]["central"] > base["range_m"]["central"]
    assert changed["range_m"]["low"] == base["range_m"]["low"]                    # the low inputs were not touched


def test_borrowed_flag_own_value_user_value_and_cannot_estimate():
    lemur = maxleap.estimate(*SEG, taxon_group="lemur")
    assert lemur["status"] == "ok" and lemur["borrowed"] is True and lemur["f"]["kind"] == "borrowed"
    assert "BORROWED" in lemur["flags"][0] and "no value is published" in lemur["flags"][0]
    assert any("not a measurement" in f for f in lemur["flags"])
    pool = sorted(float(r["model_value"]) for r in maxleap.load_published() if "f_pool" in r["uses"])
    assert (lemur["f"]["low"], lemur["f"]["high"]) == (pool[0], pool[-1])
    assert lemur["f"]["central"] == pool[len(pool) // 2] and len(pool) % 2 == 1   # the median, a published value
    other = maxleap.estimate(*SEG)                                                # no group: borrowed and flagged too
    assert other["borrowed"] and "BORROWED" in other["flags"][0]
    assert other["range_m"] == lemur["range_m"]
    bushbaby = maxleap.estimate(0.058, 0.055, 0.031, 0.17, taxon_group="Bushbaby ")
    assert bushbaby["borrowed"] is False and bushbaby["f"]["kind"] == "own" and "BORROWED" not in bushbaby["flags"][0]
    mine = maxleap.estimate(*SEG, muscle_fraction=0.2)
    assert mine["f"]["kind"] == "user" and mine["f"]["low"] == mine["f"]["high"] == 0.2
    assert "supplied in the upload" in mine["flags"][0] and mine["range_m"]["low"] < mine["range_m"]["high"]
    loris = maxleap.estimate(0.065, 0.065, 0.018, 0.172, taxon_group="loris")
    assert loris["status"] == "cannot_estimate" and loris["central"] is None and loris["range_m"] is None
    assert "Cannot estimate" in loris["reason"] and loris["flags"] == [loris["reason"]]
    with pytest.raises(ValueError):
        maxleap.estimate(*SEG, taxon_group="dragon")
    with pytest.raises(ValueError):
        maxleap.estimate(*SEG, muscle_fraction=0.9)
    tiny = maxleap.estimate(0.25, 0.25, 0.25, 100.0, muscle_fraction=0.01)       # too little energy to lift off
    assert tiny["status"] == "cannot_leap" and "too small" in tiny["reason"]


def test_validation_numbers_reproduce_and_misses_are_reported():
    rows = maxleap.load_published()
    results = maxleap.validation()
    table = measure.load_segment_table()
    g = measure.ok_segment_rows(table).set_index("taxon").loc["GMOH"]
    d = float(g["L_m"]) * (1 - takeoff.C_CROUCH)
    w = maxleap.work_range(rows)
    f = maxleap.fraction_range("bushbaby", rows)
    main = {v["compared_with"]: v for v in results if v["test"] == "vertical jump"}
    assert set(main) == {"jump_galago_record", "jump_galago_forceplate"}
    record = main["jump_galago_record"]
    assert record["published_m"] == takeoff.H_ANCHOR_M == 2.25                    # the same record as Models A and B
    for v in main.values():
        for level in maxleap.LEVELS:
            assert v["predicted"][level] == pytest.approx(f[level] * w[level] / G - d)
        assert v["error_pct"] == pytest.approx(100 * (v["predicted"]["central"] - v["published_m"]) / v["published_m"])
        assert f"{abs(v['error_pct']):.0f} %" in v["sentence"]
    # the actual result, good or bad: the central value under-predicts both published jumps
    assert record["error_pct"] == pytest.approx(-35.9, abs=0.5) and "too low" in record["sentence"]
    assert main["jump_galago_forceplate"]["error_pct"] == pytest.approx(-17.1, abs=0.5)
    # checker finding (M9 a2): the uncited 25-40 % sentence is no longer the bushbaby's high fraction, so
    # both published jumps are OUTSIDE the range, and the files say so
    assert f["low"] == f["central"] == f["high"]
    for v in main.values():
        assert v["inside_low_high"] is False and "OUTSIDE" in v["sentence"]
        assert v["predicted"]["high"] < v["published_m"]
        assert v["high_error_pct"] == pytest.approx(100 * (v["predicted"]["high"] - v["published_m"]) / v["published_m"])
        assert v["needed_w_J_per_kg"] == pytest.approx(G * (v["published_m"] + d) / f["central"])
        assert v["needed_w_J_per_kg"] > w["high"] and f"{v['needed_w_J_per_kg']:.0f} J/kg" in v["sentence"]
    alt = [v for v in results if v["test"].startswith("vertical jump, second")]
    assert len(alt) == 2 and all(v["inside_low_high"] is False and "OUTSIDE" in v["sentence"] for v in alt)
    not_run = [v for v in results if not v["ran"]]
    assert any("Microcebus" in v["species"] and "NOT RUN" in v["sentence"] for v in not_run)
    assert any("no measured maximum" in v["sentence"] for v in not_run)
    lab = next(v for v in results if v["test"].startswith("lab task"))
    pub = reference.published_range_m()
    assert lab["published_m"] == pub["max_m"] and "not maxima" in lab["sentence"]
    line = maxleap.validation_line(results)
    assert "36 % too low" in line and "17 % too low" in line and "not a fit" in line
    assert "does NOT contain" in line and f"{main['jump_galago_record']['predicted']['high']:.2f} m" in line


def test_uncited_galago_fraction_is_a_labelled_sensitivity_row_only():
    """Checker finding: 'according to the literature ... 25-40%' has no species, muscle list, sample or source,
    and is above the whole-body muscle share in the same file. It feeds no estimate and no validation."""
    rows = {r["id"]: r for r in maxleap.load_published()}
    loose = rows["f_galago_range"]
    assert not any(u.startswith(("f_low", "f_central", "f_high", "f_pool")) for u in loose["uses"])
    assert loose["uses"] == ["f_sensitivity"]
    whole = maxleap._number(maxleap._one(list(rows.values()), "check_whole_body"))
    assert maxleap._number(loose) > whole                      # the reason it is not used
    assert set(rows["f_galago_table4"]["uses"]) >= {"f_low:bushbaby", "f_central:bushbaby", "f_high:bushbaby"}
    assert "two bushbabies" not in rows["f_galago_table4"]["sample_condition"]
    assert "45" in rows["w_frog_1997"]["sample_condition"] and "403" in rows["f_marmoset_bobbert"]["confidence"]
    sens = [r for r in maxleap.sensitivity()["rows"] if r["parameter"] == "muscle fraction f"]
    row = next(r for r in sens if r["value"] == maxleap._number(loose))
    assert "uncited" in row["label"] and "whole-body" in row["label"]
    # the lemur's own numbers never used it
    lemur = maxleap.estimate(*SEG, taxon_group="lemur")
    assert lemur["f"]["high"] < maxleap._number(loose)


def test_high_end_is_checked_and_flagged():
    lemur = maxleap.estimate(*SEG, taxon_group="lemur")
    high = {ch["check"]: ch for ch in lemur["checks_high"]}
    assert high["force"]["value"] == lemur["high"]["k"] and high["power"]["value"] == lemur["high"]["mean_power_W_per_kg_muscle"]
    assert high["force"]["verdict"] == "inside" and "peak" in high["force"]["text"].lower()
    assert high["power"]["ok"] is False
    flag = next(f for f in lemur["flags"] if f.startswith("High end"))
    assert f"{lemur['range_m']['high']:.1f} m" in flag and f"{lemur['high']['k']:.1f} body weights" in flag
    assert f"{lemur['high']['mean_power_W_per_kg_muscle']:.0f} W/kg" in flag and "Galago senegalensis" in flag
    slim = maxleap.slim(lemur)
    assert [c["check"] for c in slim["checks_high"]] == ["force", "power"] and "source" not in slim["checks_high"][0]
    text = maxleap.report_markdown()
    assert flag in text and "## Plausibility of the lemur's central and high leap" in text


def test_lab_line_user_fraction_flag_and_limits():
    results = maxleap.validation()
    line = maxleap.lab_line(results)
    lemur = maxleap.estimate(*SEG, taxon_group="lemur")
    pub = reference.published_range_m()
    assert pub["max_m"] > lemur["range_m"]["central"]
    assert f"{pub['max_m']:g} m" in line and f"{lemur['range_m']['high']:.1f} m" in line and "upper half" in line
    assert maxleap.summary()["lab_line"] == line
    top = max(float(r["model_value"]) for r in maxleap.load_published() if "f_pool" in r["uses"])
    big = maxleap.estimate(*SEG, muscle_fraction=top + 0.05)
    assert "above the highest" in big["flags"][0]
    assert "above the highest" not in maxleap.estimate(*SEG, muscle_fraction=top)["flags"][0]
    text = maxleap.report_markdown()
    limits = text[text.index("## Limits"):text.index("## Sources used")]
    assert "total hind-limb muscle" in limits and "extensor" in limits and "conservative" in limits
    assert "f_cmed_baker" in limits and "f_gmoh_baker" in limits and "f_galago_range" in limits
    assert "fixed before" not in text


def test_nothing_is_fitted_to_the_anchor_jump():
    """Model C never reads the 2.25 m record except to compare with it."""
    rows = [r for r in maxleap.load_published() if not any(u.startswith("validation") for u in r["uses"])]
    with_targets = maxleap.estimate(0.058, 0.055, 0.031, 0.17, taxon_group="bushbaby")
    without = maxleap.estimate(0.058, 0.055, 0.031, 0.17, taxon_group="bushbaby", rows=rows)
    assert with_targets["range_m"] == without["range_m"] and with_targets["rise_m"] == without["rise_m"]


def test_checks_and_sensitivity():
    lemur = maxleap.estimate(*SEG, taxon_group="lemur")
    checks = {ch["check"]: ch for ch in lemur["checks"]}
    assert checks["force"]["ok"] and checks["force"]["value"] == lemur["central"]["k"] < checks["force"]["published_high"]
    assert checks["power"]["value"] == lemur["central"]["mean_power_W_per_kg_muscle"]
    assert checks["power"]["ok"] is (checks["power"]["value"] <= checks["power"]["published_high"])
    if not checks["power"]["ok"]:
        assert any("tendon spring" in f for f in lemur["flags"])
    sens = maxleap.sensitivity()
    assert sens["animal"] == LEMUR["name"] and sens["central"]["max_range_m"] == lemur["range_m"]["central"]
    assert {r["parameter"] for r in sens["rows"]} == {"muscle fraction f", "muscle work w", "crouch fraction c",
                                                      "take-off angle"}
    assert sens["most"] == max(sens["spread_pct"], key=sens["spread_pct"].get)
    for r in sens["rows"]:
        if r["parameter"] == "take-off angle":
            assert r["max_range_m"] <= sens["central"]["max_range_m"] + 1e-9      # no angle beats the best one
        if r["parameter"] == "crouch fraction c" and r["value"] == takeoff.C_CROUCH:
            assert r["change_pct"] == pytest.approx(0.0, abs=1e-9)


def test_files(tmp_path):
    import pandas as pd

    csv_path, md_path = maxleap.write_results(tmp_path)
    df = pd.read_csv(csv_path)
    assert list(df.columns) == maxleap.CSV_COLUMNS and set(df["kind"]) == {"estimate", "validation", "sensitivity"}
    est = df[(df["kind"] == "estimate") & (df["animal"] == LEMUR["name"])].set_index("level")
    lemur = maxleap.estimate(*SEG, taxon_group="lemur")
    for level in maxleap.LEVELS:
        assert est.loc[level, "max_range_m"] == pytest.approx(lemur["range_m"][level])
    loris = df[(df["kind"] == "estimate") & (df["taxon_group"] == "loris")]
    assert len(loris) == 1 and loris.iloc[0]["status"] == "cannot_estimate"
    text = md_path.read_text(encoding="utf-8")
    for needle in (f"{lemur['range_m']['central']:.2f} m", f"{lemur['range_m']['low']:.2f} m",
                   f"{lemur['range_m']['high']:.2f} m", "BORROWED", "not measurements", "36 % too low", "NOT RUN",
                   "What changes the estimate most", "not a calibration"):
        assert needle in text, needle
    assert csv_path.read_bytes() == (maxleap.experiments.RESULTS_DIR / maxleap.CSV_NAME).read_bytes()
    assert text == (maxleap.experiments.RESULTS_DIR / maxleap.MD_NAME).read_text(encoding="utf-8")
