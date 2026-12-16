"""M9: the maximum estimate (Model C) reaches the table, the API, the scene, the Bones tab and the page."""
import http.client
import json
import threading
from pathlib import Path

import pandas as pd
import pytest

from leapsim import analyze, app, bones, maxleap, reference, run_all, simvideo

REPO = Path(__file__).resolve().parents[1]
WEB = REPO / "src" / "leapsim" / "web"
HEAD = "name,mass_kg,L1_mm,L2_mm,L3_mm"
LEG = "2.2,120,118,45"


@pytest.fixture(scope="module")
def server():
    httpd = app.make_server(port=0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address
    httpd.shutdown()
    httpd.server_close()


def call(server, method, path, body=None, headers=None):
    conn = http.client.HTTPConnection(server[0], server[1], timeout=120)
    conn.request(method, path, body=body, headers=headers or {})
    resp = conn.getresponse()
    data = resp.read()
    conn.close()
    return resp.status, json.loads(data)


def one(text):
    return analyze.analyze_source(text)["rows"][0]


def test_every_analysed_row_carries_the_estimate_with_its_range_and_flags():
    row = one(f"{HEAD}\nmine,{LEG}\n")
    est = row["max_estimate"]
    assert est["key"] == reference.MAX_ESTIMATE == maxleap.KEY and est["status"] == "ok"
    assert est["range_m"]["low"] <= est["range_m"]["central"] <= est["range_m"]["high"]
    assert est["rise_m"]["low"] <= est["rise_m"]["central"] <= est["rise_m"]["high"]
    # no muscle fraction and no group given: the default is borrowed, and says so
    assert est["borrowed"] is True and est["taxon_group"] == maxleap.DEFAULT_GROUP
    assert any("BORROWED" in flag for flag in est["flags"])
    assert maxleap.ESTIMATE_NOTE in est["flags"]
    # the same numbers as the module computes directly, for the same inputs
    direct = maxleap.estimate(row["L1_m"], row["L2_m"], row["L3_m"], row["mass_kg"], analyze.takeoff.C_CROUCH)
    assert est["range_m"] == direct["range_m"] and est["rise_m"] == direct["rise_m"]
    # the earlier hypotheses are still there, unchanged in shape
    assert set(row["models"]) == set(reference.MODEL_KEYS)


def test_upload_columns_muscle_fraction_and_taxon_group():
    assert {"muscle_fraction", "taxon_group"} <= set(analyze.OPTIONAL_COLUMNS) <= set(analyze.INPUT_COLUMNS)
    own = one(f"{HEAD},muscle_fraction\nmine,{LEG},0.2\n")["max_estimate"]
    assert own["borrowed"] is False and own["f"]["kind"] == "user"
    assert own["f"]["low"] == own["f"]["central"] == own["f"]["high"] == 0.2
    assert not any("BORROWED" in flag for flag in own["flags"])
    base = one(f"{HEAD}\nmine,{LEG}\n")["max_estimate"]
    assert own["range_m"]["central"] > base["range_m"]["central"]          # 0.2 is above the borrowed median
    bush = one(f"{HEAD},taxon_group\nmine,{LEG},bushbaby\n")["max_estimate"]
    assert bush["taxon_group"] == "bushbaby" and bush["borrowed"] is False
    lemur_group = one(f"{HEAD},taxon_group\nmine,{LEG},lemur\n")["max_estimate"]
    assert lemur_group["borrowed"] is True
    loris = one(f"{HEAD},taxon_group\nmine,{LEG},loris\n")
    assert loris["max_estimate"]["status"] == "cannot_estimate" and loris["max_estimate"]["range_m"] is None
    assert any("Cannot estimate" in w for w in loris["warnings"])
    # a loris with its own muscle fraction can be estimated
    assert one(f"{HEAD},taxon_group,muscle_fraction\nmine,{LEG},loris,0.1\n")["max_estimate"]["status"] == "ok"


@pytest.mark.parametrize("header, cell", [("muscle_fraction", "0.9"), ("muscle_fraction", "0"),
                                          ("muscle_fraction", "lots"), ("taxon_group", "dragon")])
def test_bad_optional_values_are_refused_with_the_row_named(header, cell):
    with pytest.raises(analyze.ValidationError) as err:
        analyze.analyze_source(f"{HEAD},{header}\nmine,{LEG},{cell}\n")
    assert header in str(err.value) and "row 1" in str(err.value).lower()


def test_template_and_result_tables():
    assert (WEB / "template.csv").read_text(encoding="utf-8") == analyze.template_csv()
    result = analyze.analyze_source(analyze.template_csv())
    plain, with_max = analyze.results_frame(result), analyze.results_frame_max(result)
    assert not [c for c in plain.columns if c.startswith("MAX_")]           # the old table is unchanged
    assert [c for c in with_max.columns if not c.startswith("MAX_")] == list(plain.columns)
    assert [c for c in with_max.columns if c.startswith("MAX_")] == list(analyze.MAX_COLUMNS)
    users = with_max[~with_max["is_reference"].astype(bool)].reset_index(drop=True)
    assert len(users) == len(result["rows"])
    assert [r["max_estimate"]["status"] for r in result["rows"]] == ["ok", "ok", "cannot_estimate"]   # the loris
    for i, row in enumerate(result["rows"]):
        assert users["MAX_status"][i] == row["max_estimate"]["status"]
        if row["max_estimate"]["status"] != "ok":
            assert pd.isna(users["MAX_range_central_m"][i])                 # an empty cell, never a made-up number
            continue
        assert users["MAX_range_central_m"][i] == pytest.approx(row["max_estimate"]["range_m"]["central"], rel=1e-12)
        assert users["MAX_range_low_m"][i] <= users["MAX_range_central_m"][i] <= users["MAX_range_high_m"][i]
    # the two halves the page pastes together have one line per animal each
    assert len(analyze.max_columns_csv(result).splitlines()) == len(analyze.results_csv(result).splitlines())


def test_reference_answer_has_the_headline_and_what_it_rests_on(server):
    status, data = call(server, "GET", "/api/reference")
    assert status == 200 and data["main_model"] == reference.MAX_ESTIMATE
    est = data["reference"]["max_estimate"]
    table = pd.read_csv(REPO / "results" / maxleap.CSV_NAME)
    animal = data["reference"]["animal"]["name"]
    for level in maxleap.LEVELS:                    # the page shows the numbers of results/maxleap.csv
        line = table[(table["kind"] == "estimate") & (table["animal"] == animal) & (table["level"] == level)]
        assert len(line) == 1
        assert est["range_m"][level] == pytest.approx(line["max_range_m"].iloc[0], rel=1e-9)
        assert est["rise_m"][level] == pytest.approx(line["max_vertical_rise_m"].iloc[0], rel=1e-9)
    assert est["range_m"]["low"] < est["range_m"]["central"] < est["range_m"]["high"]     # a range, not one number
    assert est["borrowed"] is True and "BORROWED" in est["flags"][0]         # shown on screen
    info = data["maxleap"]
    assert info["validation_line"] == maxleap.validation_line(maxleap.validation())
    assert "not a fit" in info["validation_line"] and "too low" in info["validation_line"]
    assert info["lab_line"] == maxleap.lab_line(maxleap.validation()) and "upper half" in info["lab_line"]
    assert est["checks_high"] and any(flag.startswith("High end") for flag in est["flags"])
    assert info["file"] == maxleap.PUBLISHED_FILE and info["n_published_rows"] == len(maxleap.load_published())
    tests_run = {v["test"] for v in info["validation"]}
    assert {"vertical jump", "not run"} <= tests_run                         # the miss and the test not run are both sent
    assert set(data["reference"]["verdicts"]) >= set(reference.MODEL_KEYS)
    assert set(data["limits"]["taxon_groups"]) == set(maxleap.GROUPS)


def test_scene_plays_the_estimate_with_its_band_and_marks_the_force_limited_leap():
    row = one(f"{HEAD}\nmine,{LEG}\n")
    scene = simvideo.build_scene(user_row=row, n_frames=4)
    for who, owner in (("reference", reference.reference_leap()), ("user", row)):
        mains = [a for a in scene["actors"] if a["who"] == who and a["main"]]
        assert [a["model"] for a in mains] == [reference.MAX_ESTIMATE]
        est = owner["max_estimate"]
        assert mains[0]["range_m"] == pytest.approx(est["range_m"]["central"], rel=1e-12)
        assert mains[0]["band"] == dict(low_m=est["range_m"]["low"], high_m=est["range_m"]["high"])
        mark = mains[0]["marks"][0]
        assert mark["model"] == reference.FORCE_LIMITED
        assert mark["range_m"] == owner["models"][reference.FORCE_LIMITED]["max_range_m"]
        assert all(a["band"] is None and a["marks"] == [] for a in scene["actors"] if a["who"] == who and not a["main"])
    assert any("maximum estimate" in line.lower() for line in scene["caption"])
    # an animal with no estimate keeps the force-limited leap as its main leap, and has no band
    loris = one(f"{HEAD},taxon_group\nmine,{LEG},loris\n")
    user = [a for a in simvideo.build_scene(user_row=loris, n_frames=4)["actors"] if a["who"] == "user"]
    assert [a["model"] for a in user] == list(simvideo.FALLBACK_ORDER)
    assert [a["model"] for a in user if a["main"]] == [reference.FORCE_LIMITED] and all(a["band"] is None for a in user)


def test_analyze_answer_keeps_the_whole_estimate_for_the_chosen_animal_only(server):
    body = f"{HEAD}\nfirst,{LEG}\nsecond,3.0,130,128,50\n".encode()
    status, data = call(server, "POST", "/api/analyze?frames_row=2", body, {"Content-Type": "text/csv"})
    assert status == 200 and data["scene"]["user_row"] == 2
    first, second = data["rows"]
    assert second["max_estimate"]["flags"] and second["max_estimate"]["checks"]
    assert set(first["max_estimate"]) == {"status", "borrowed", "f", "range_m", "rise_m", "central"}
    full = analyze.analyze_source(body.decode())["rows"][0]["max_estimate"]
    for level in maxleap.LEVELS:
        assert first["max_estimate"]["range_m"][level] == pytest.approx(full["range_m"][level], abs=1e-4)
    assert len(data["max_columns_csv"].splitlines()) == len(data["results_csv"].splitlines())


def test_bones_tab_has_the_model_c_chain():
    data = bones.inputs_payload()
    assert data["chain_models"][0] == bones.CHAIN_C and set(data["chain_models"]) == {"C", "A", "B"}
    lemur_chain = next(a for a in data["animals"] if a["taxon"] == reference.REFERENCE_TAXON)["models"]["C"]
    kinds = [step["kind"] for step in lemur_chain["steps"]]
    assert "borrowed" in kinds and "published" in kinds and "measured" in kinds
    text = json.dumps(lemur_chain)
    assert maxleap.PUBLISHED_FILE in text and "BORROWED" in text
    loris = next(a for a in data["animals"] if a["taxon"] == "LTAR")["models"]["C"]
    assert "missing" in [step["kind"] for step in loris["steps"]]


def test_run_all_writes_the_estimate_files():
    assert {maxleap.CSV_NAME, maxleap.MD_NAME} <= set(run_all.REGENERATED)
    assert (REPO / "results" / "published_muscle.csv").exists()


def test_page_puts_the_estimate_first_and_the_failed_hypotheses_behind_a_heading():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert "Estimated maximum leap" in html and "Earlier hypotheses that failed, and why" in html
    assert html.index('id="headline"') < html.index('id="failed"')
    assert '<details class="failed" id="failed">' in html                   # collapsed until opened
    js = (WEB / "app.js").read_text(encoding="utf-8")
    for name in ("renderHeadline", "validation_line", "lab_line", "est.flags", "range_m.low", "range_m.high", ".band",
                 ".marks"):
        assert name in js, name
    # the page paints; it computes no leap: no physics constants or formulas in the script
    for banned in ("9.80665", "Math.sin(2", "muscle_fraction *", "* 60"):
        assert banned not in js, banned


def test_readme_and_spec_quote_the_numbers_of_the_result_file():
    table = pd.read_csv(REPO / "results" / maxleap.CSV_NAME)
    est = table[table["kind"] == "estimate"]
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "How far can a ring-tailed lemur leap at most?" in readme
    section = readme[readme.index("### Maximum leap estimate, Model C"):readme.index("### Leg segments")]
    for animal in ("LCAT_6848", "GMOH_3185"):
        rows = est[est["animal"] == animal].set_index("level")
        cells = " | ".join(f"{rows['max_range_m'][level]:.2f}" for level in maxleap.LEVELS)
        assert f"| {cells} | {rows['max_vertical_rise_m']['central']:.2f} |" in section, animal
    lemur_rows = est[est["animal"] == "LCAT_6848"].set_index("level")["max_range_m"]
    assert (f"low\n{lemur_rows['low']:.2f} m, central {lemur_rows['central']:.2f} m, high {lemur_rows['high']:.2f} m"
            in readme)
    assert "no estimate" in section and "BORROWED" in section and "not a measurement" in section
    # the validation is quoted with its real errors, the miss included
    checks = {(v["compared_with"], round(v["error_pct"])) for v in maxleap.validation() if v["error_pct"] is not None}
    for pct in {abs(p) for _, p in checks}:
        assert f"{pct} %" in section, pct
    assert "outside the\n  range" in section or "outside the range" in section
    assert "fixed before the numbers were seen" not in readme                 # no file supports that claim
    vertical = [v for v in maxleap.validation() if v["test"] == "vertical jump"]
    assert vertical and not any(v["inside_low_high"] for v in vertical)
    flat = " ".join(readme.split())
    assert "both are outside the low-high range" in flat and f"{vertical[0]['predicted']['high']:.2f} m" in flat
    spec = (REPO / "SPEC.md").read_text(encoding="utf-8")
    assert "### M9 Maximum leap estimate (Model C)" in spec and "Validation rule" in spec and "Pass rule" in spec
    guide = (REPO / "EXTRA_ADDITIONS.md").read_text(encoding="utf-8")
    assert "`muscle_fraction`" in guide and "`taxon_group`" in guide
