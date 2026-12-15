"""Tests for leapsim.analyze (SPEC M8). Committed result files only; no data/, no network."""

import io
import json
import math
from pathlib import Path

import pandas as pd
import pytest

from leapsim import analyze, experiments, kinematics, reference
from leapsim.analyze import ValidationError

SIGNATURES = {
    "read_table": ["source", "filename"],
    "parse_rows": ["df"],
    "template_csv": ["table"],
    "honesty_notes": ["c"],
    "analyze_table": ["df", "c"],
    "analyze_source": ["source", "c", "filename"],
    "row_frames": ["row", "c", "times", "ndigits", "kw"],
    "results_frame": ["result"],
    "results_csv": ["result"],
    "main": ["argv"],
}
REPO = Path(__file__).resolve().parents[1]
COMPARISON = pd.read_csv(REPO / "results" / "species_comparison.csv")
SEGMENTS = pd.read_csv(REPO / "results" / "segment_lengths.csv").set_index("taxon")
GOOD = "name,mass_kg,L1_mm,L2_mm,L3_mm\nA,1.0,100,100,40\nB,0.2,60,55,30\n"


def problems(text, c=0.40, filename=None):
    with pytest.raises(ValidationError) as info:
        analyze.analyze_source(text, c, filename)
    assert isinstance(info.value, ValueError)
    return info.value.problems, str(info.value)


def test_analyze_imports_and_signatures(check):
    check("analyze", SIGNATURES)


def test_template_reproduces_the_committed_numbers_for_the_three_measured_animals():
    result = analyze.analyze_source(analyze.template_csv())
    assert [r["name"] for r in result["rows"]] == ["GMOH_3185", "LCAT_6848", "LTAR_1902"]
    assert result["c"] == 0.40 and result["n_rows"] == 3
    for r in result["rows"]:
        taxon = r["name"].split("_")[0]
        seg = SEGMENTS.loc[taxon]
        assert r["L_m"] == pytest.approx(seg["L_m"], rel=1e-12)
        assert r["mass_kg"] == seg["mass_kg"]
        assert r["rel_leg_length"] == pytest.approx(seg["rel_leg_length"], rel=1e-12)
        assert r["segments_assumed"] is False and r["drawable"] is True
        for model in ("A", "B"):
            row = COMPARISON[(COMPARISON.taxon == taxon) & (COMPARISON.model == model)].iloc[0]
            assert r["d_m"] == pytest.approx(row["d_m"], rel=1e-12)
            for col in experiments.MODEL_COLUMNS:
                assert r["models"][model][col] == pytest.approx(row[col], rel=1e-9), (taxon, model, col)
        fl = r["models"]["force_limited"]
        assert fl["k"] == result["k_force_limit"] == reference.published_force_limit()["k"]
        assert fl["max_range_m"] < r["models"]["B"]["max_range_m"] <= r["models"]["A"]["max_range_m"]
    # the reference block is the same animal as the LCAT row
    lcat = result["rows"][1]
    for key in analyze.MODEL_KEYS:
        assert result["reference"]["models"][key]["max_range_m"] == pytest.approx(
            lcat["models"][key]["max_range_m"], rel=1e-12)
    assert result["k_anchor"] == pytest.approx(COMPARISON.iloc[0]["k"], rel=1e-12)
    json.dumps(result, allow_nan=False)


def test_results_csv_has_user_rows_then_the_reference():
    result = analyze.analyze_source(analyze.template_csv())
    df = analyze.results_frame(result)
    assert list(df.columns) == analyze.RESULT_COLUMNS
    assert len(df) == 4 and list(df["is_reference"]) == [False, False, False, True]
    assert df.iloc[3]["name"] == "REFERENCE LCAT_6848"
    row = COMPARISON[(COMPARISON.taxon == "LCAT") & (COMPARISON.model == "B")].iloc[0]
    assert df.iloc[1]["B_max_range_m"] == pytest.approx(row["max_range_m"], rel=1e-9)
    assert df.iloc[1]["FL_k"] == 3.0
    text = analyze.results_csv(result)
    assert text.splitlines()[0] == ",".join(analyze.RESULT_COLUMNS)
    assert len(text.splitlines()) == 5


def test_crouch_changes_calibration_like_the_committed_sweep():
    sweep = pd.read_csv(REPO / "results" / "exp2_sensitivity.csv")
    for c in (0.30, 0.50):
        result = analyze.analyze_source(analyze.template_csv(), c)
        for r in result["rows"]:
            for model in ("A", "B"):
                row = sweep[(sweep.taxon == r["name"].split("_")[0]) & (sweep.model == model)
                            & ((sweep.c - c).abs() < 1e-9)].iloc[0]
                assert r["models"][model]["max_range_m"] == pytest.approx(row["max_range_m"], rel=1e-9)
                assert r["models"][model]["k"] == pytest.approx(row["k"], rel=1e-9)
                assert r["models"][model]["k_le_12"] == bool(row["k_le_12"])


def test_leg_length_path_splits_with_reference_proportions():
    total = SEGMENTS.loc["LCAT", "L_m"] * 1000.0
    result = analyze.analyze_source(f"name,mass_kg,leg_length_mm\nmine,2.76,{float(total)!r}\n")
    r = result["rows"][0]
    assert r["segments_assumed"] is True
    assert any("segments assumed" in w for w in r["warnings"])
    for key in ("L1_m", "L2_m", "L3_m"):
        assert r[key] == pytest.approx(SEGMENTS.loc["LCAT", key], rel=1e-12)
    for key in analyze.MODEL_KEYS:
        assert r["models"][key]["max_range_m"] == pytest.approx(
            result["reference"]["models"][key]["max_range_m"], rel=1e-12)
    assert bool(analyze.results_frame(result).iloc[0]["segments_assumed"]) is True


def test_mixed_rows_segments_or_total():
    text = "name,mass_kg,L1_mm,L2_mm,L3_mm,leg_length_mm\na,1,100,100,40,\nb,1,,,,240\n"
    rows = analyze.analyze_source(text)["rows"]
    assert [r["segments_assumed"] for r in rows] == [False, True]
    assert rows[0]["L_m"] == pytest.approx(rows[1]["L_m"])
    assert rows[0]["models"]["B"]["max_range_m"] == pytest.approx(rows[1]["models"]["B"]["max_range_m"])


def test_headers_are_case_insensitive_and_trimmed_and_extra_columns_ignored():
    a = analyze.analyze_source(GOOD)
    b = analyze.analyze_source(" NAME , Mass_KG,l1_MM ,L2_mm,  L3_Mm,Notes\n A ,1.0, 100 ,100,40,x\nB,0.2,60,55,30,y\n")
    assert b["ignored_columns"] == ["Notes"] and a["ignored_columns"] == []
    assert [r["name"] for r in b["rows"]] == ["A", "B"]
    for ra, rb in zip(a["rows"], b["rows"]):
        assert ra["models"] == rb["models"]


def test_bom_latin1_semicolons_and_blank_lines():
    base = analyze.analyze_source(GOOD)["rows"]
    with_bom = analyze.analyze_source(b"\xef\xbb\xbf" + GOOD.encode("utf-8"))["rows"]
    assert [r["models"] for r in with_bom] == [r["models"] for r in base]
    assert analyze.analyze_source("﻿" + GOOD)["rows"][0]["name"] == "A"
    latin = "name,mass_kg,L1_mm,L2_mm,L3_mm\nlémur,1.0,100,100,40\n".encode("latin-1")
    assert analyze.analyze_source(latin)["rows"][0]["name"] == "lémur"
    utf8 = "name,mass_kg,L1_mm,L2_mm,L3_mm\nlémur,1.0,100,100,40\n".encode("utf-8")
    assert analyze.analyze_source(utf8)["rows"][0]["name"] == "lémur"
    semi = analyze.analyze_source(GOOD.replace(",", ";"))["rows"]
    assert [r["models"] for r in semi] == [r["models"] for r in base]
    blank = analyze.analyze_source("name,mass_kg,L1_mm,L2_mm,L3_mm\n\nA,1.0,100,100,40\n,,,,\nB,0.2,60,55,30\n\n")
    assert [r["name"] for r in blank["rows"]] == ["A", "B"]


def test_name_is_optional_and_kept_as_text():
    rows = analyze.analyze_source("mass_kg,L1_mm,L2_mm,L3_mm\n1,100,100,40\n")["rows"]
    assert rows[0]["name"] == "row 1"
    evil = '<img src=x onerror=alert(1)>'
    rows = analyze.analyze_source(f"name,mass_kg,L1_mm,L2_mm,L3_mm\n{evil},1,100,100,40\n007,1,100,100,40\n")["rows"]
    assert rows[0]["name"] == evil and rows[1]["name"] == "007"


def test_dataframe_with_numbers_is_accepted():
    df = pd.DataFrame({"Name": ["x"], "MASS_KG": [1.0], "L1_mm": [100], "L2_mm": [100.0], "L3_mm": [40]})
    assert analyze.analyze_table(df)["rows"][0]["L_m"] == pytest.approx(0.240)


@pytest.mark.parametrize("text,column,fragment", [
    ("name,L1_mm,L2_mm,L3_mm\na,100,100,40\n", "mass_kg", "column mass_kg: is missing"),
    ("name,mass_kg\na,1\n", "L1_mm, L2_mm, L3_mm", "are missing"),
    ("name,mass_kg,L1_mm,L2_mm\na,1,100,100\n", "L3_mm", "column L3_mm: is missing"),
    ("name,mass_kg,mass_KG,leg_length_mm\na,1,1,200\n", "mass_kg", "more than once"),
])
def test_missing_or_duplicate_columns(text, column, fragment):
    probs, message = problems(text)
    assert probs[0]["row"] is None and probs[0]["column"] == column
    assert fragment in message


@pytest.mark.parametrize("cells,row,column,fragment", [
    ("a,abc,100,100,40", 1, "mass_kg", "is not a number"),
    ("a,1,10O,100,40", 1, "L1_mm", "is not a number"),
    ("a,nan,100,100,40", 1, "mass_kg", "is not a number"),
    ("a,inf,100,100,40", 1, "mass_kg", "is not a number"),
    ("a,\"0,17\",100,100,40", 1, "mass_kg", "is not a number"),
    ("a,,100,100,40", 1, "mass_kg", "is empty"),
    ("a,1,100,,40", 1, "L2_mm", "is empty"),
    ("a,0,100,100,40", 1, "mass_kg", "must be greater than 0"),
    ("a,-2,100,100,40", 1, "mass_kg", "must be greater than 0"),
    ("a,1,100,100,-40", 1, "L3_mm", "must be greater than 0"),
    ("a,1,100,100,0", 1, "L3_mm", "must be greater than 0"),
    ("a,1,100,100,4", 1, "L3_mm", "outside the accepted range 5-250 mm"),
    ("a,1,251,100,40", 1, "L1_mm", "outside the accepted range 5-250 mm"),
    ("a,0.001,100,100,40", 1, "mass_kg", "outside the accepted range 0.01-100 kg"),
    ("a,2760,100,100,40", 1, "mass_kg", "outside the accepted range 0.01-100 kg"),
    ("ok,1,100,100,40\nbad,1,100,100,oops", 2, "L3_mm", "row 2, column L3_mm: is not a number"),
    ("x" * 101 + ",1,100,100,40", 1, "name", "longer than 100 characters"),
])
def test_bad_cells_name_row_and_column(cells, row, column, fragment):
    probs, message = problems("name,mass_kg,L1_mm,L2_mm,L3_mm\n" + cells + "\n")
    assert (probs[0]["row"], probs[0]["column"]) == (row, column)
    assert fragment in message and f"row {row}, column {column}" in message


def test_leg_length_errors():
    probs, message = problems("name,mass_kg,leg_length_mm\na,1,\n")
    assert (probs[0]["row"], probs[0]["column"]) == (1, "leg_length_mm") and "is empty" in message
    probs, message = problems("name,mass_kg,leg_length_mm\na,1,9000\n")
    assert "outside the accepted range 15-750 mm" in message
    probs, message = problems("name,mass_kg,leg_length_mm\na,1,20\n")     # splits to an L3 under 5 mm
    assert probs[0]["column"] == "leg_length_mm" and "assumed L3_mm" in message
    probs, message = problems("name,mass_kg,leg_length_mm\na,1,long\n")
    assert "row 1, column leg_length_mm: is not a number" in message


def test_every_problem_is_reported_and_long_lists_are_cut():
    probs, message = problems("name,mass_kg,L1_mm,L2_mm,L3_mm\na,x,100,100,40\nb,1,y,100,40\n")
    assert [(p["row"], p["column"]) for p in probs] == [(1, "mass_kg"), (2, "L1_mm")]
    many = "name,mass_kg,L1_mm,L2_mm,L3_mm\n" + "a,x,100,100,40\n" * 15
    probs, message = problems(many)
    assert len(probs) == 15 and "and 5 more problem(s)" in message


def test_empty_file_and_no_rows_and_too_many_rows():
    for text in ("", "   \n \n", b"", b"\xef\xbb\xbf"):
        assert "the file is empty" in problems(text)[1]
    assert "no data rows" in problems("name,mass_kg,L1_mm,L2_mm,L3_mm\n")[1]
    assert "no data rows" in problems("name,mass_kg,L1_mm,L2_mm,L3_mm\n,,,,\n")[1]
    line = "a,1,100,100,40\n"
    assert analyze.analyze_source("name,mass_kg,L1_mm,L2_mm,L3_mm\n" + line * 200)["n_rows"] == 200
    assert "201 data rows; the limit is 200" in problems("name,mass_kg,L1_mm,L2_mm,L3_mm\n" + line * 201)[1]


def test_file_types():
    assert "is not supported" in problems(GOOD, filename="animals.xls")[1]
    assert "is not supported" in problems(GOOD, filename="animals.pdf")[1]
    assert analyze.analyze_source(GOOD, filename="Animals.CSV")["n_rows"] == 2
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        probs, message = problems(b"PK\x03\x04", filename="animals.xlsx")
        assert "openpyxl is not installed" in message and "CSV" in message
    else:
        assert "could not read the Excel file" in problems(b"not a workbook", filename="animals.xlsx")[1]


def test_bad_crouch_fraction():
    for c in (0, 1, -0.1, 1.5, "abc", None):
        probs, message = problems(GOOD, c)
        assert probs[0]["column"] == "c"
    assert analyze.analyze_source(GOOD, "0.35")["c"] == 0.35


def test_odd_leg_keeps_its_numbers_and_is_still_drawn():
    """A thigh too long to fold used to be 'not drawable'; now it gets a simpler, labelled drawing."""
    r = analyze.analyze_source("name,mass_kg,L1_mm,L2_mm,L3_mm\nodd,1,250,5,5\n")["rows"][0]
    assert r["drawable"] is True and not any("cannot be drawn" in w for w in r["warnings"])
    assert r["models"]["force_limited"]["max_range_m"] > 0
    frames = analyze.row_frames(r, 0.40, n_pushoff=6, n_flight=8)
    for key, fr in frames.items():
        assert fr["meta"]["tier"] in ("adapted", "diagram") and fr["meta"]["notes"]
        assert fr["meta"]["range_m"] == pytest.approx(r["models"][key]["max_range_m"], rel=1e-12)
        assert all(y >= -1e-12 for pts in fr["points"].values() for _, y in pts)


def test_row_frames_agree_with_the_table():
    result = analyze.analyze_source(GOOD)
    for r in result["rows"]:
        frames = analyze.row_frames(r, result["c"], ndigits=6, n_flight=20)
        assert set(frames) == set(analyze.MODEL_KEYS)
        for key, fr in frames.items():
            hip = fr["points"]["hip"]
            assert hip[-1][0] - hip[fr["meta"]["takeoff_index"]][0] == pytest.approx(
                r["models"][key]["max_range_m"], abs=1e-5)
            assert fr["meta"]["takeoff_speed_ms"] == pytest.approx(r["models"][key]["takeoff_speed_ms"], rel=1e-12)
    json.dumps(frames, allow_nan=False)


def test_notes_carry_the_warnings():
    notes = " ".join(analyze.honesty_notes(0.40))
    k_anchor = COMPARISON.iloc[0]["k"]
    assert f"{k_anchor:.1f} body weights" in notes and "not believable" in notes
    for word in ("leg length and body mass only", "ASSUMPTION", "no human has checked", "ILLUSTRATION ONLY",
                 "ONE measured animal", "VERTICAL PEAK"):
        assert word in notes, word
    assert "c = 0.35" in " ".join(analyze.honesty_notes(0.35))


def test_cli_writes_csv_and_video(tmp_path, capsys):
    src = tmp_path / "in.csv"
    src.write_text(GOOD, encoding="utf-8")
    out = tmp_path / "out"
    assert analyze.main([str(src), "--out", str(out), "--c", "0.4"]) == 0
    text = capsys.readouterr().out
    csv = out / analyze.RESULTS_CSV_NAME
    gif = out / analyze.VIDEO_NAME
    assert f"wrote {csv}" in text and f"wrote {gif}" in text and "NOTE: " in text
    df = pd.read_csv(csv)
    assert len(df) == 3 and df.iloc[0]["name"] == "A"
    assert math.isclose(df.iloc[0]["FL_k"], 3.0)
    assert gif.read_bytes()[:6] in (b"GIF89a", b"GIF87a")


def test_cli_reports_validation_errors(tmp_path, capsys):
    src = tmp_path / "bad.csv"
    src.write_text("name,mass_kg,L1_mm,L2_mm,L3_mm\na,zz,100,100,40\n", encoding="utf-8")
    assert analyze.main([str(src), "--out", str(tmp_path / "out")]) == 2
    assert "ERROR: row 1, column mass_kg: is not a number" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
    assert analyze.main([str(tmp_path / "missing.csv"), "--out", str(tmp_path / "out")]) == 2
    assert "file not found" in capsys.readouterr().err


# --- regression tests for the M8 check findings (attempt 3) -------------------------------------

def test_leg_that_used_to_fold_under_the_ground_is_drawn_above_it():
    """These proportions put the knee under the ground in the old stick drawing; nothing is under it now."""
    r = analyze.analyze_source("name,mass_kg,L1_mm,L2_mm,L3_mm\nlongthigh,4.78,248.5,90.2,25.0\n", 0.37)["rows"][0]
    assert r["drawable"] is True and not any("cannot be drawn" in w for w in r["warnings"])
    for key, m in r["models"].items():
        fr = kinematics.leap_frames(r["L1_m"], r["L2_m"], r["L3_m"], r["mass_kg"], 0.37, m["k"], m["best_angle_rad"],
                                    n_pushoff=30, n_flight=60)
        assert all(y >= -1e-12 for pts in fr["points"].values() for _, y in pts)
        assert all(y >= 0.0 for frame in fr["shapes"] for s in frame if s["id"] != "shadow" for _, y in s["points"])
        assert fr["meta"]["tier"] in ("anatomical", "adapted", "diagram")
        assert fr["points"]["toe"][0] == [0.0, 0.0] or fr["meta"]["tier"] == "diagram"
    assert r["models"]["force_limited"]["max_range_m"] > 0
    for good in analyze.analyze_source(analyze.template_csv())["rows"]:
        assert good["drawable"] is True


@pytest.mark.parametrize("line, row", [("A,50,100,100,40,45", 1), ("A,2,100,100,40,99,99,99", 1),
                                       ("ok,1,100,100,40\nB,2,100,100,40,7", 2)])
def test_row_with_more_fields_than_the_header_is_refused(line, row):
    probs, message = problems("name,mass_kg,L1_mm,L2_mm,L3_mm\n" + line + "\n")
    assert probs[0]["row"] == row and f"row {row}" in message
    assert "more fields than the header" in message


def test_trailing_separators_are_not_extra_fields():
    base = analyze.analyze_source(GOOD)["rows"]
    trailing = analyze.analyze_source(GOOD.replace("\n", ",,\n").replace("L3_mm,,", "L3_mm"))["rows"]
    assert [(r["name"], r["mass_kg"], r["models"]) for r in trailing] == [(r["name"], r["mass_kg"], r["models"])
                                                                         for r in base]


def test_utf16_spreadsheet_export_is_read():
    base = analyze.analyze_source(GOOD)["rows"]
    for codec in ("utf-16", "utf-16-le", "utf-16-be"):
        data = GOOD.replace(",", "\t").encode(codec)
        if codec != "utf-16":
            data = ("﻿".encode(codec)) + data
        rows = analyze.analyze_source(data)["rows"]
        assert [(r["name"], r["models"]) for r in rows] == [(r["name"], r["models"]) for r in base], codec
    assert "UTF-16" in problems(b"\xff\xfea")[1]         # odd length: said plainly, not 'column missing'


def test_decimal_comma_with_semicolons_is_read_and_elsewhere_explained():
    point = analyze.analyze_source("name;mass_kg;L1_mm;L2_mm;L3_mm\nA;2.76;124.8;125.5;46.5\n")["rows"][0]
    comma = analyze.analyze_source("name;mass_kg;L1_mm;L2_mm;L3_mm\nA;2,76;124,8;125,5;46,5\n")["rows"][0]
    assert comma["mass_kg"] == 2.76 and comma["models"] == point["models"]
    # two commas are never a number, and in a comma-separated file a decimal comma is refused with a hint
    assert "is not a number" in problems("name;mass_kg;L1_mm;L2_mm;L3_mm\nA;2,7,6;124;125;46\n")[1]
    probs, message = problems('name,mass_kg,L1_mm,L2_mm,L3_mm\nA,"0,17",100,100,40\n')
    assert (probs[0]["row"], probs[0]["column"]) == (1, "mass_kg")
    assert "is not a number" in message and "decimal comma" in message and "decimal point" in message


@pytest.mark.parametrize("cell", ["1_0", "1__0", "１２", "0x10", "1e", "--1", "1.2.3", "+", "."])
def test_only_plain_decimal_numbers_are_numbers(cell):
    probs, message = problems(f"name,mass_kg,L1_mm,L2_mm,L3_mm\nA,{cell},100,100,40\n")
    assert (probs[0]["row"], probs[0]["column"]) == (1, "mass_kg") and "is not a number" in message


@pytest.mark.parametrize("cell, value", [("10", 10.0), ("1.5", 1.5), (".5", 0.5), ("2.", 2.0), ("1e1", 10.0),
                                         ("+3", 3.0), (" 4 ", 4.0)])
def test_plain_decimal_numbers_are_still_read(cell, value):
    assert analyze.analyze_source(f"name,mass_kg,L1_mm,L2_mm,L3_mm\nA,{cell},100,100,40\n")["rows"][0]["mass_kg"] == value


@pytest.mark.parametrize("text", ["Name;Mass_KG;Leg_Length_mm\n=cmd,2,300\n", "name,mass_kg,leg_length_mm\nA;2;300\n",
                                  "name\tmass_kg\tleg_length_mm\nA,2,300\n"])
def test_mixed_separators_are_named(text):
    probs, message = problems(text)
    assert probs[0]["row"] == 1 and "different separators" in message


@pytest.mark.parametrize("name", ["=1+1", "+SUM(A1)", "-2+3", "@cmd", "=cmd|' /C calc'!A0", "\t=1"])
def test_results_csv_does_not_start_a_cell_with_a_formula(name):
    result = analyze.analyze_table(pd.DataFrame([dict(name=name, mass_kg=2, leg_length_mm=300)]))
    assert result["rows"][0]["name"] == name.strip()             # the data itself is unchanged
    out = pd.read_csv(io.StringIO(analyze.results_csv(result)), dtype=str, keep_default_na=False)
    assert out.loc[0, "name"] == "'" + name.strip()
    assert out.loc[1, "name"].startswith("REFERENCE ")
    plain = analyze.analyze_table(pd.DataFrame([dict(name="a-b=c", mass_kg=2, leg_length_mm=300)]))
    assert analyze.results_frame(plain).loc[0, "name"] == "a-b=c"


def test_notes_say_illustration_and_not_a_maximum_force():
    notes = " ".join(analyze.honesty_notes(0.40))
    for word in ("The animal is an illustration", "only the hip path, the planted toe and the three leg lengths",
                 "change no number", "a knee needs room in front of the hip", "exactly d = L(1 - c)",
                 "landing forces are not modelled", "submaximal lab jumps", "not the animal's maximum force",
                 "can leap farther"):
        assert word in notes, word
    assert "stick diagram" not in notes
