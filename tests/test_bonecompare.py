"""Same muscle, different bones (SPEC M10): three limits with identical muscle for every animal."""

import csv
import math
import shutil
from pathlib import Path

import pytest
from scipy.optimize import minimize_scalar

from leapsim import G, analyze, bonecompare, experiments, flight, maxleap, measure, reference, run_all, takeoff

REPO = Path(__file__).resolve().parents[1]
LEMUR = reference.reference_animal()
SEG = (LEMUR["L1_m"], LEMUR["L2_m"], LEMUR["L3_m"])
RESULT = bonecompare.compare()


def edited_rows(tmp_path, change):
    """Rows of a temporary copy of the published file after change(row) was applied to every row."""
    path = tmp_path / "published_muscle.csv"
    shutil.copy(maxleap.PUBLISHED_CSV, path)
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    kept = [r for r in rows if change(r) is not False]
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(kept)
    return maxleap.load_published(path)


def test_shared_muscle_comes_from_the_published_file():
    m = bonecompare.shared_muscle()
    by_id = {r["id"]: r for r in maxleap.load_published()}
    pool = sorted(float(by_id[i]["model_value"]) for i in m["f"]["source_ids"])
    assert len(pool) >= 3 and m["f"]["central"] == pool[len(pool) // 2]           # the median of the pool
    assert m["w"]["central"] == float(by_id[m["w"]["source_ids"][1]]["model_value"])
    p_row, k_row = by_id[m["p"]["source_id"]], by_id[m["k"]["source_id"]]
    assert "W/kg" in p_row["units"] and "muscle" in p_row["units"]                # W per kg of MUSCLE
    assert (m["p"]["low"], m["p"]["high"]) == (float(p_row["model_value"]), float(p_row["model_value_high"]))
    assert m["p"]["central"] == pytest.approx(0.5 * (m["p"]["low"] + m["p"]["high"]))
    assert (m["k"]["low"], m["k"]["high"]) == (float(k_row["model_value"]), float(k_row["model_value_high"]))
    assert m["available"] == list(bonecompare.LIMITS) and m["messages"] == []


def test_every_animal_gets_identical_muscle_inputs():
    assert len(RESULT["animals"]) == 3
    seen = set()
    for a in RESULT["animals"]:
        for key in ("real", "common"):
            for level in bonecompare.LEVELS:
                lim = a[key][level]
                seen.add((level, lim["f"], lim["w"], lim["p"], lim["k"]))
    assert len(seen) == len(bonecompare.LEVELS)                                   # one muscle per level, for all
    assert len({lim["f"] for a in RESULT["animals"] for lim in a["real"].values()}) == 1
    assert {a["common"]["central"]["mass_kg"] for a in RESULT["animals"]} == {LEMUR["mass_kg"]}
    table = measure.ok_segment_rows(measure.load_segment_table())
    assert [a["mass_kg"] for a in RESULT["animals"]] == [float(x) for x in table["mass_kg"]]


def test_energy_limit_is_model_c_with_the_same_f_and_w():
    m = bonecompare.shared_muscle()
    for mass in (0.17, 2.76):
        lim = bonecompare.limits(*SEG, mass, m)
        c = maxleap.solve(*SEG, mass, takeoff.C_CROUCH, m["f"]["central"], m["w"]["central"])
        e = lim["limits"]["energy"]
        assert e["max_range_m"] == pytest.approx(c["max_range_m"], rel=1e-12)
        assert e["takeoff_speed_ms"] == pytest.approx(c["takeoff_speed_ms"], rel=1e-12)
        assert e["max_vertical_rise_m"] == pytest.approx(c["max_vertical_rise_m"], rel=1e-12)
        assert e["implied_force_k"] == pytest.approx(c["k"])
    # the lemur's own Model C central uses the same pool median and the same w: the same number
    own = maxleap.estimate(*SEG, LEMUR["mass_kg"], taxon_group="lemur")
    assert bonecompare.limits(*SEG, LEMUR["mass_kg"])["limits"]["energy"]["max_range_m"] == pytest.approx(
        own["range_m"]["central"])


def test_power_ode_converges_and_matches_the_closed_form_without_gravity():
    for d, q in ((0.0864, 45.5), (0.178, 45.5), (0.5, 12.0)):
        for theta in (0.0, 0.6, math.pi / 2):
            v = bonecompare.power_takeoff_speed(d, q, theta, g=0.0)
            assert v ** 3 == pytest.approx(3.0 * q * d, rel=1e-7)                 # v^3 = 3 P d / m
        # horizontal push: gravity does no work along the push, the same closed form
        assert bonecompare.power_takeoff_speed(d, q, 0.0) ** 3 == pytest.approx(3.0 * q * d, rel=1e-7)
        # start speed 100 and 10 000 times smaller: the same answer
        s = [math.sin(0.7)]
        coarse = bonecompare._integrate_power(d, q, s, bonecompare.START_SPEED_REL, G)[0]
        fine = bonecompare._integrate_power(d, q, s, bonecompare.START_SPEED_REL / 1e4, G)[0]
        assert coarse == pytest.approx(fine, rel=bonecompare.CONVERGENCE_REL)
        # with gravity the speed is lower, and stays below the speed at which all the power only lifts
        up = bonecompare.power_takeoff_speed(d, q, math.pi / 2)
        assert 0 < up < bonecompare.power_takeoff_speed(d, q, 0.0) and up < q / G
    # energy balance of the push: P t = 0.5 m v^2 + m g d sin(theta); checked through the implicit closed form
    d, q, theta = 0.178, 45.5, 0.75
    v, a = bonecompare.power_takeoff_speed(d, q, theta), G * math.sin(theta)
    u = q / a
    assert (-v * v / 2 - u * v - u * u * math.log(1 - v / u)) / a == pytest.approx(d, rel=1e-6)
    with pytest.raises(ValueError):
        bonecompare.power_takeoff_speed(0.0, q, theta)


def test_power_best_angle_is_the_numerical_optimum():
    d, q = 0.178, 45.5
    theta, v, rng, v_up = bonecompare._power_best(d, q)
    res = minimize_scalar(lambda t: -flight.leap_range_m(bonecompare.power_takeoff_speed(d, q, t), t, 0.0),
                          bounds=(0.2, 1.2), method="bounded", options={"xatol": 1e-8})
    assert rng == pytest.approx(-res.fun, rel=1e-7) and theta == pytest.approx(res.x, abs=2e-3)
    assert rng == pytest.approx(flight.leap_range_m(v, theta, 0.0))
    assert v_up == pytest.approx(bonecompare.power_takeoff_speed(d, q, math.pi / 2), rel=1e-6)


def test_force_limit_uses_the_takeoff_function():
    m = bonecompare.shared_muscle()
    lim = bonecompare.limits(*SEG, 2.76, m)
    f = lim["limits"]["force"]
    theta = math.radians(f["best_angle_deg"])
    assert f["takeoff_speed_ms"] == pytest.approx(takeoff.takeoff_speed(lim["d_m"], m["k"]["central"], theta))
    assert f["takeoff_speed_ms"] ** 2 == pytest.approx(2 * G * lim["d_m"] * (m["k"]["central"] - math.sin(theta)))
    assert f["max_range_m"] == pytest.approx(flight.best_angle(lim["d_m"], m["k"]["central"])[1])
    assert f["implied_force_k"] == m["k"]["central"]
    # the implied mean forces and powers of the other limits are consistent with their own push
    p = lim["limits"]["power"]
    assert p["implied_power_W_per_kg_muscle"] == m["p"]["central"] and 0 < p["implied_force_k"] < m["k"]["high"]


def test_leap_is_the_smallest_limit_and_the_binding_one_is_named():
    for a in RESULT["animals"]:
        for key in ("real", "common"):
            for lim in a[key].values():
                ranges = {name: one["max_range_m"] for name, one in lim["limits"].items() if one is not None}
                assert lim["leap_m"] == min(ranges.values())
                assert ranges[lim["binding"]] == lim["leap_m"]
                assert lim["binding_label"] == bonecompare.LIMIT_LABELS[lim["binding"]]
                assert lim["rise_m"] == min(one["max_vertical_rise_m"] for one in lim["limits"].values())
                assert 0.05 < lim["leap_m"] < 10.0                                # physically possible, m
    # a muscle with a very low force cap: the force limit binds
    m = bonecompare.shared_muscle()
    weak = dict(m, k=dict(m["k"], central=1.2))
    assert bonecompare.limits(*SEG, 2.76, weak)["binding"] == "force"
    strong = dict(m, k=None, p=None, available=["energy"])
    only = bonecompare.limits(*SEG, 2.76, strong)
    assert only["binding"] == "energy" and only["limits"]["power"] is None and only["limits"]["force"] is None


def test_a_longer_leg_never_lowers_the_power_or_force_limited_leap():
    sweep = RESULT["sweep"]
    assert [s["scale"] for s in sweep] == list(bonecompare.SWEEP_SCALES)
    assert sweep[0]["scale"] == 0.5 and sweep[-1]["scale"] == 2.0
    for limit in ("power", "force"):
        values = [s["limits"][limit]["max_range_m"] for s in sweep]
        assert all(b > a for a, b in zip(values, values[1:])), limit
    # the energy limit barely moves (a longer push only costs a little more lifting)
    energy = [s["limits"]["energy"]["max_range_m"] for s in sweep]
    assert all(b <= a for a, b in zip(energy, energy[1:]))
    assert (max(energy) - min(energy)) / max(energy) < 0.25
    one = next(s for s in sweep if s["scale"] == 1.0)
    assert one["leap_m"] == pytest.approx(bonecompare.limits(*SEG, LEMUR["mass_kg"])["leap_m"])


def test_only_total_leg_length_enters_and_body_mass_cancels():
    L = sum(SEG)
    a = bonecompare.limits(*SEG, 2.76)
    b = bonecompare.limits(0.5 * L, 0.2 * L, 0.3 * L, 0.3)       # other proportions, other mass, same L
    assert b["leap_m"] == pytest.approx(a["leap_m"], rel=1e-9) and b["binding"] == a["binding"]
    assert b["proportions"] == pytest.approx([0.5, 0.2, 0.3]) and sum(a["proportions"]) == pytest.approx(1.0)
    assert a["rel_leg_length"] == pytest.approx(L / 2.76 ** (1 / 3))
    assert b["energy_J"] == pytest.approx(a["energy_J"] * 0.3 / 2.76)             # the joules do change
    assert RESULT["differences"]["mass_changes_leap"] is False
    for an in RESULT["animals"]:
        assert an["real"]["central"]["leap_m"] == pytest.approx(an["common"]["central"]["leap_m"])
    assert "do not change any number" in bonecompare.CANNOT_SEE and "moment arms" in bonecompare.CANNOT_SEE


def test_values_come_from_the_csv(tmp_path):
    def more_power(r):
        if r["id"] == "power_muscle_limit":
            r["model_value"], r["model_value_high"] = "500", "800"

    rows = edited_rows(tmp_path, more_power)
    m = bonecompare.shared_muscle(rows)
    assert (m["p"]["low"], m["p"]["central"], m["p"]["high"]) == (500.0, 650.0, 800.0)
    base = bonecompare.limits(*SEG, 2.76)
    new = bonecompare.limits(*SEG, 2.76, m)
    assert new["limits"]["power"]["max_range_m"] > base["limits"]["power"]["max_range_m"] * 1.3
    assert new["limits"]["energy"]["max_range_m"] == pytest.approx(base["limits"]["energy"]["max_range_m"])

    def other_work_and_force(r):
        if r["id"] == "w_frog_total_hindlimb":
            r["model_value"] = "50"
        if r["id"] == "force_peak_strepsirhines":
            r["model_value"], r["model_value_high"] = "2", "4"

    rows = edited_rows(tmp_path, other_work_and_force)
    changed = bonecompare.compare(rows=rows)
    assert changed["muscle"]["w"]["central"] == 50.0 and changed["muscle"]["k"]["central"] == 3.0
    lim = changed["animals"][0]["real"]["central"]
    assert lim["w"] == 50.0 and lim["k"] == 3.0
    assert lim["limits"]["energy"]["max_range_m"] < RESULT["animals"][0]["real"]["central"]["limits"]["energy"]["max_range_m"]
    assert bonecompare.results_frame(changed).to_csv() != bonecompare.results_frame(RESULT).to_csv()


def test_missing_power_row_leaves_the_limit_out_with_a_message(tmp_path):
    rows = edited_rows(tmp_path, lambda r: r["id"] != "power_muscle_limit")
    m = bonecompare.shared_muscle(rows)
    assert m["p"] is None and m["available"] == ["energy", "force"]
    assert m["messages"] == [bonecompare.NO_POWER_MESSAGE] and "left out" in bonecompare.NO_POWER_MESSAGE
    result = bonecompare.compare(rows=rows)
    for a in result["animals"]:
        lim = a["real"]["central"]
        assert lim["limits"]["power"] is None and lim["binding"] in ("energy", "force") and lim["p"] is None
    page = bonecompare.page_payload(rows=rows)
    assert page["available"] == ["energy", "force"] and bonecompare.NO_POWER_MESSAGE in page["messages"]
    assert bonecompare.NO_POWER_MESSAGE in page["assumptions"]
    assert page["animals"][0]["same_muscle"]["real"]["power_m"] is None
    text = bonecompare.report_markdown(result)
    assert bonecompare.NO_POWER_MESSAGE in text and "left out" in text
    assert "power limits differ" not in bonecompare.paragraph(result)
    frame = bonecompare.results_frame(result)
    assert frame["power_range_m"].isna().all()
    bonecompare.figure(result, tmp_path / "x.png")
    assert (tmp_path / "x.png").stat().st_size > 10_000
    # a power row in other units is not used either
    rows = edited_rows(tmp_path, lambda r: r.update(units="W/kg body") if r["id"] == "power_muscle_limit" else None)
    assert bonecompare.shared_muscle(rows)["p"] is None


def test_differences_and_words():
    diff = RESULT["differences"]
    assert diff["longest"] == LEMUR["name"] and diff["leap_pct"][LEMUR["name"]] == 0.0
    by = {a["animal"]: a for a in RESULT["animals"]}
    for name, pct in diff["leap_pct"].items():
        expected = 100.0 * (by[name]["common"]["central"]["leap_m"] / by[LEMUR["name"]]["common"]["central"]["leap_m"] - 1)
        assert pct == pytest.approx(expected)
    assert diff["limit_spread_pct"]["energy"] < 15 < diff["limit_spread_pct"]["force"]   # bones barely matter in energy
    text = bonecompare.paragraph(RESULT)
    for a in RESULT["animals"]:
        lim = a["common"]["central"]
        assert f"{lim['leap_m']:.2f} m, set by the {lim['binding_label']}" in text
    assert "bones barely matter" in text and "push-off distance" in text and "Body mass does not change" in text
    notes = " ".join(bonecompare.assumptions(0.4, RESULT["muscle"]))
    assert notes.count("ASSUMPTION") >= 4 and "PEAK" in notes and "Nothing is fitted" in notes
    line = bonecompare.muscle_line(RESULT["muscle"])
    for row_id in ("power_muscle_limit", "force_peak_strepsirhines", "w_frog_total_hindlimb", "f_galago_table4"):
        assert row_id in line


def test_files_written_by_run_all_and_the_committed_ones(tmp_path):
    for name in (bonecompare.CSV_NAME, bonecompare.PNG_NAME, bonecompare.MD_NAME):
        assert name in run_all.REGENERATED
    csv_path, png_path, md_path = bonecompare.write_results(tmp_path)
    assert csv_path.read_bytes() == (REPO / "results" / bonecompare.CSV_NAME).read_bytes()
    assert md_path.read_text(encoding="utf-8") == (REPO / "results" / bonecompare.MD_NAME).read_text(encoding="utf-8")
    assert png_path.stat().st_size > 20_000
    with open(csv_path, newline="", encoding="utf-8") as handle:
        lines = list(csv.DictReader(handle))
    assert list(lines[0].keys()) == bonecompare.CSV_COLUMNS
    kinds = [r["kind"] for r in lines]
    assert kinds.count("real_mass") == kinds.count("common_mass") == 9 and kinds.count("leg_length_sweep") == 16
    for r in lines:
        assert float(r["leap_m"]) == pytest.approx(min(float(r[f"{k}_range_m"]) for k in bonecompare.LIMITS), abs=1e-6)
        assert r["binding_limit"] in bonecompare.LIMITS
    text = md_path.read_text(encoding="utf-8")
    for a in RESULT["animals"]:
        assert f"**{a['real']['central']['leap_m']:.2f}**" in text
    for heading in ("## The answer", "## What the model can and cannot see of the bones", "## Assumptions and limits"):
        assert heading in text
    assert bonecompare.CAN_SEE in text and bonecompare.CANNOT_SEE in text


def test_analysed_rows_and_the_page_data_carry_the_new_fields():
    result = analyze.analyze_source(analyze.template_csv())
    page = bonecompare.page_payload()
    assert [r["same_muscle"] for r in result["rows"]] == [a["same_muscle"] for a in page["animals"]]
    for r in result["rows"]:
        sm = r["same_muscle"]
        assert set(sm) == {"real", "common"}
        for key in ("real", "common"):
            one = sm[key]
            assert one["leap_m"] == min(one["energy_m"], one["power_m"], one["force_m"])
            assert one[one["binding"] + "_m"] == one["leap_m"]
        assert sm["real"]["mass_kg"] == r["mass_kg"] and sm["common"]["mass_kg"] == page["common_mass_kg"]
        assert sm["real"]["rel_leg_length"] == pytest.approx(r["rel_leg_length"], abs=1e-4)
    assert page["title"] == "Same muscle, different bones" and page["limits"] == ["energy", "power", "force"]
    assert page["paragraph"] == bonecompare.paragraph(RESULT) and len(page["assumptions"]) >= 5
    assert set(page["mass_note"]) == {"real", "common"} and "cancels" in page["mass_note"]["common"]
    assert any("slider" in text and "ASSUMPTION" in text for text in page["assumptions"])
    update = bonecompare.page_update(0.35)
    assert set(update) == {"c", "paragraph", "animals"} and update["c"] == 0.35
    assert update["paragraph"] != page["paragraph"]                  # the numbers follow the crouch fraction
    assert update["animals"][0]["same_muscle"]["real"]["power_m"] > page["animals"][0]["same_muscle"]["real"]["power_m"]


def test_api_answers_carry_the_section(tmp_path):
    import json

    from leapsim import app

    ref = app.reference_payload(0.40)
    assert ref["same_muscle"] == bonecompare.page_payload(0.40)
    json.dumps(ref["same_muscle"])
    body = json.dumps({"c": 0.45, "csv": analyze.template_csv()}).encode()
    answer = app.analyze_payload(body, "application/json", {})
    assert answer["same_muscle"] == bonecompare.page_update(0.45)
    assert all(set(r["same_muscle"]) == {"real", "common"} for r in answer["rows"])
    # a table longer than WIRE_ALL_ROWS: the first rows and the chosen one keep their numbers, and it is said
    n = bonecompare.WIRE_ALL_ROWS + 5
    rows = [{"name": f"a{i}", "mass_kg": 1 + i / 100, "L1_mm": 100 + i / 10, "L2_mm": 100, "L3_mm": 40} for i in range(n)]
    body = json.dumps({"c": 0.40, "rows": rows, "frames_row": n}).encode()
    answer = app.analyze_payload(body, "application/json", {})
    have = [r["row"] for r in answer["rows"] if "same_muscle" in r]
    assert have == list(range(1, bonecompare.WIRE_FIRST_ROWS + 1)) + [n]
    assert f"{n} animals" in answer["same_muscle"]["rows_note"]


def test_spec_readme_and_page_name_the_section():
    spec = (REPO / "SPEC.md").read_text(encoding="utf-8")
    assert "### M10 Same muscle, different bones" in spec
    for phrase in ("identical muscle inputs", "no tuned parameter", "binding limit", "can and cannot see"):
        assert phrase in spec.split("### M10 Same muscle, different bones")[1]
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "### Same muscle, different bones" in readme
    section = readme.split("### Same muscle, different bones")[1].split("\n### ")[0]
    for a in RESULT["animals"]:
        assert f"{a['common']['central']['leap_m']:.2f} m" in section
    assert f"{RESULT['differences']['limit_spread_pct']['energy']:.0f} %" in section
    html = (REPO / "src" / "leapsim" / "web" / "index.html").read_text(encoding="utf-8")
    assert 'id="same-muscle"' in html and "Same muscle, different bones" in html
    assert html.index('id="headline"') < html.index('id="same-muscle"') < html.index('id="sim-title"')
    assert 'name="sm-mass"' in html and "real body mass" in html and "same body mass" in html
    js = (REPO / "src" / "leapsim" / "web" / "app.js").read_text(encoding="utf-8")
    assert "same_muscle" in js and "sm-bars" in js


def test_check_findings_loris_caveat_headline_link_secondary_source_and_force_sensitivity(tmp_path):
    # the loris figure carries the published "never seen to leap" sentence, on the page and in the write-up
    quote = next(r["quote"] for r in experiments.PUBLISHED if r["taxon"] == "LTAR")
    assert "never seen to leap" in quote
    for c in (0.4, None):
        notes = " ".join(bonecompare.assumptions(c, RESULT["muscle"]))
        assert quote in notes and "row LTAR" in notes and "Loris tardigradus leg" in notes
        assert "headline" in notes and "energy limit of the lemur leg" in notes and "no tendon spring" in notes
        assert "ALL hind-limb muscle" in notes and "extensor" in notes
    page = bonecompare.page_payload()
    assert any(quote in text for text in page["assumptions"])
    # the headline really is this section's energy limit for the lemur
    lemur = next(a for a in RESULT["animals"] if a["animal"] == LEMUR["name"])
    assert lemur["real"]["central"]["limits"]["energy"]["max_range_m"] == pytest.approx(
        maxleap.estimate(LEMUR["L1_m"], LEMUR["L2_m"], LEMUR["L3_m"], LEMUR["mass_kg"])["central"]["max_range_m"])
    assert "secondary source" in bonecompare.muscle_line(RESULT["muscle"])
    # the unused lab force figure: computed, reported, and it changes no number of the comparison
    sens = bonecompare.force_sensitivity(RESULT)
    assert sens["k"] == reference.published_force_limit()["k"] < RESULT["muscle"]["k"]["low"]
    for s, a in zip(sens["animals"], RESULT["animals"]):
        d = a["common"]["central"]["d_m"]
        assert s["force_m"] == pytest.approx(flight.best_angle(d, sens["k"])[1])
        assert s["would_bind"] == (s["force_m"] < a["common"]["central"]["leap_m"])
        assert a["common"]["central"]["k"] == RESULT["muscle"]["k"]["central"]
    line = bonecompare.sensitivity_line(RESULT)
    assert "not used" in line and f"{sens['k']:g} body weights" in line
    md = bonecompare.write_results(tmp_path)[2].read_text()
    assert line in md and quote in md
    committed = (experiments.RESULTS_DIR / bonecompare.MD_NAME).read_text()
    assert line in committed and quote in committed
    readme = (experiments.RESULTS_DIR.parent / "README.md").read_text()
    assert "never seen to leap" in readme.split("### Same muscle, different bones")[1].split("\n### ")[0]
