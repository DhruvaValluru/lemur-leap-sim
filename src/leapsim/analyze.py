"""Run the leap model on a user's own table of animals (SPEC M8).

Input table, one animal per row. Headers are case-insensitive and trimmed:
  name            text (optional; "row N" is used if absent or empty)
  mass_kg         body mass in kg (required, 0.01-100)
  L1_mm, L2_mm, L3_mm   hip-knee, knee-ankle, ankle-mt4 in mm (each 5-250)
  leg_length_mm   OR the total leg length in mm; it is then split into L1, L2, L3 using the
                  reference lemur's proportions and the row is flagged "segments assumed"
  muscle_fraction optional: mass of the hind-limb muscles that power the leap / body mass
                  (0.01-0.60), for the maximum estimate; empty = a published or borrowed value
  taxon_group     optional: bushbaby, lemur, loris or other (empty = other); picks the published
                  muscle fraction; without one the borrowed default is used and flagged

All physics is in leapsim.takeoff and leapsim.flight (through experiments._solve). Models A
and B use the bushbaby calibration re-done at the chosen c, exactly like the committed
results; the force-limited case uses the published force limit (see leapsim.reference).

Nothing is written to disk except by the command line: python -m leapsim.analyze in.csv --out DIR
Units of the results: m, kg, s, m/s, degrees for angles, k in body weights.
"""

import argparse
import csv
import io
import math
import re
import sys
import warnings
from pathlib import Path

from leapsim import bonecompare, experiments, kinematics, maxleap, measure, reference, takeoff

MAX_ROWS = 200
MAX_SHEET_ROWS = 5 * MAX_ROWS    # physical rows of an .xlsx sheet that are looked at (blank ones included)
MAX_SHEET_COLUMNS = 64
# An .xlsx is a zip. One that unpacks to more than this is refused before anything is parsed
# (200 animals need well under 1 MB; openpyxl scans a whole sheet that does not state its size).
MAX_XLSX_UNPACKED_BYTES = 8 * 1024 * 1024
XLSX_MAGIC = b"PK\x03\x04"
# removed from names: control characters and the characters that reorder text on screen
NAME_STRIP = re.compile("[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
MAX_NAME_CHARS = 100
SEGMENT_RANGE_MM = measure.RANGE_MM      # (5.0, 250.0), the same rule as the measured animals
MASS_RANGE_KG = (0.01, 100.0)
SEGMENT_COLUMNS = ("l1_mm", "l2_mm", "l3_mm")
DISPLAY = {"name": "name", "mass_kg": "mass_kg", "l1_mm": "L1_mm", "l2_mm": "L2_mm", "l3_mm": "L3_mm",
           "leg_length_mm": "leg_length_mm", "muscle_fraction": "muscle_fraction", "taxon_group": "taxon_group"}
OPTIONAL_COLUMNS = ("muscle_fraction", "taxon_group")    # for the maximum estimate (leapsim.maxleap); may be absent or empty
INPUT_COLUMNS = tuple(DISPLAY.values())
MODEL_KEYS = reference.MODEL_KEYS        # ("A", "B", "force_limited")
CSV_PREFIX = {"A": "A", "B": "B", reference.FORCE_LIMITED: "FL"}
CSV_MODEL_COLUMNS = ("k", "best_angle_deg", "takeoff_speed_ms", "max_range_m", "max_vertical_rise_m")
RESULT_COLUMNS = (
    ["row", "name", "is_reference", "mass_kg", "L1_mm", "L2_mm", "L3_mm", "segments_assumed", "L_m",
     "rel_leg_length", "c", "d_m"]
    + [f"{CSV_PREFIX[m]}_{col}" for m in MODEL_KEYS for col in CSV_MODEL_COLUMNS]
)
MAX_COLUMNS = ["MAX_status", "MAX_taxon_group", "MAX_muscle_fraction_source", "MAX_range_low_m", "MAX_range_central_m",
               "MAX_range_high_m", "MAX_rise_low_m", "MAX_rise_central_m", "MAX_rise_high_m", "MAX_flags"]
RESULTS_CSV_NAME = "leap_results.csv"
FORMULA_STARTS = ("=", "+", "-", "@")     # a spreadsheet would run a cell that starts with one of these
VIDEO_NAME = "leap_comparison.gif"


class ValidationError(ValueError):
    """The uploaded table cannot be used. str(error) names the row and column of each problem.

    problems: list of {"row": int or None, "column": str or None, "message": str}. Row 1 is
    the first row under the header.
    """

    SHOWN = 10

    def __init__(self, problems):
        if isinstance(problems, str):
            problems = [dict(row=None, column=None, message=problems)]
        self.problems = list(problems)
        text = "; ".join(p["message"] for p in self.problems[:self.SHOWN])
        if len(self.problems) > self.SHOWN:
            text += f"; and {len(self.problems) - self.SHOWN} more problem(s)"
        super().__init__(text)


def _problem(row, column, what):
    where = f"row {row}, column {column}" if row is not None else f"column {column}"
    return dict(row=row, column=column, message=f"{where}: {what}")


def _decode(data):
    """Uploaded bytes to text: UTF-16 if it starts with that byte-order mark (spreadsheet
    "Unicode text" exports), else UTF-8 (with or without a byte-order mark), else Latin-1."""
    if bytes(data[:2]) in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            raise ValidationError("the file starts like UTF-16 text but cannot be decoded; "
                                  "save it as CSV (UTF-8) and upload that") from None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def read_table(source, filename=None):
    """Read an uploaded table into a DataFrame of text cells. Never writes anything.

    source: CSV text (str), raw bytes, or a pathlib.Path. filename: the upload's name, used
    only to tell .csv from .xlsx when source is text or bytes (bytes that start like a zip
    are read as .xlsx whatever the name). Excel (.xlsx) is accepted only if openpyxl is already
    installed (optional extra "excel"); .xls and other types are refused.
    Raises ValidationError for an empty or unreadable file.
    """
    import pandas as pd

    if isinstance(source, Path):
        filename = source.name if filename is None else filename
        if not source.is_file():
            raise ValidationError(f"file not found: {source.name}")
        source = source.read_bytes()
    suffix = Path(filename).suffix.lower() if filename else ".csv"
    if isinstance(source, (bytes, bytearray)) and bytes(source[:4]) == XLSX_MAGIC and suffix in (".csv", ".txt", ""):
        suffix = ".xlsx"      # an Excel workbook sent without its file name
    if suffix == ".xlsx":
        if isinstance(source, str):
            raise ValidationError("an .xlsx upload must be sent as bytes, not text")
        return _read_xlsx(bytes(source))
    if suffix not in (".csv", ".txt", ""):
        raise ValidationError(f"file type {suffix} is not supported; upload a .csv file")
    text = _decode(source) if isinstance(source, (bytes, bytearray)) else str(source)
    text = text.lstrip("﻿")
    if not text.strip():
        raise ValidationError("the file is empty")
    header = text.lstrip().splitlines()[0]
    sep = next((s for s in (";", "\t") if s in header and "," not in header), ",")
    _check_field_counts(text, sep)
    try:
        # index_col=False: a row is never shifted left to make an index out of extra fields
        with warnings.catch_warnings():
            # the only fields dropped here are empty trailing ones; _check_field_counts refused the rest
            warnings.simplefilter("ignore", pd.errors.ParserWarning)
            df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False, sep=sep, skip_blank_lines=True,
                             index_col=False)
    except Exception as exc:
        raise ValidationError(f"could not read the file as CSV ({type(exc).__name__}): {exc}") from None
    df.attrs["decimal_comma"] = sep != ","    # a comma inside a cell can only be a decimal comma then
    return df


def _sheet_text(value):
    """One worksheet cell as text, the way the CSV reader would have delivered it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return str(value)


def _read_xlsx(data):
    """First sheet of an .xlsx workbook as a DataFrame of text cells (row 1 = header).

    Reads at most MAX_SHEET_ROWS rows and MAX_SHEET_COLUMNS columns in streaming mode and
    stops as soon as there are more than MAX_ROWS data rows, so a huge sheet is refused
    quickly instead of being loaded.
    """
    import zipfile

    import pandas as pd

    try:
        import openpyxl
    except ImportError:
        raise ValidationError(
            "Excel files are not supported here because openpyxl is not installed "
            "(pip install -e '.[excel]' adds it); save the sheet as CSV and upload that") from None
    bad = ValidationError("could not read the Excel file: it is not a valid .xlsx workbook; save the sheet as CSV "
                          "and upload that")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            unpacked = sum(info.file_size for info in z.infolist())
    except (zipfile.BadZipFile, OSError, ValueError):
        raise bad from None
    if unpacked > MAX_XLSX_UNPACKED_BYTES:
        raise ValidationError(f"the Excel file unpacks to more than {MAX_XLSX_UNPACKED_BYTES // (1024 * 1024)} MB; "
                              "save the sheet as CSV and upload that")
    rows, n_data = [], 0
    try:
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        try:
            sheet = book.worksheets[0]
            for i, cells in enumerate(sheet.iter_rows(max_row=MAX_SHEET_ROWS + 1, max_col=MAX_SHEET_COLUMNS,
                                                      values_only=True)):
                if i >= MAX_SHEET_ROWS:
                    raise ValidationError(f"the sheet has more than {MAX_SHEET_ROWS} rows; the limit is "
                                          f"{MAX_ROWS} animals")
                line = [_sheet_text(v) for v in cells]
                if not rows:
                    if not any(cell.strip() for cell in line):
                        continue                      # blank rows above the header
                elif any(cell.strip() for cell in line):
                    n_data += 1
                    if n_data > MAX_ROWS:
                        raise ValidationError(f"the file has more than {MAX_ROWS} data rows; the limit is {MAX_ROWS}")
                rows.append(line)
        finally:
            book.close()
    except ValidationError:
        raise
    except Exception:
        raise bad from None
    if not rows:
        raise ValidationError("the file is empty")
    width = max(len(r) for r in rows)
    while width > 1 and not any(len(r) >= width and r[width - 1].strip() for r in rows):
        width -= 1                                    # drop columns that are empty in every row
    rows = [(r + [""] * width)[:width] for r in rows]
    header = [name.strip() or f"Unnamed: {j}" for j, name in enumerate(rows[0])]
    return pd.DataFrame(rows[1:], columns=header, dtype=str)


def _check_field_counts(text, sep):
    """Refuse rows that do not line up with the header, instead of reading shifted values.

    Row 1 is the first row under the header (blank lines are not counted, as in parse_rows).
    Empty trailing fields (a separator at the end of the line) are allowed.
    """
    names = {",": "commas", ";": "semicolons", "\t": "tabs"}
    try:
        lines = [r for r in csv.reader(io.StringIO(text), delimiter=sep) if any(cell.strip() for cell in r) or len(r) > 1]
    except csv.Error as exc:
        raise ValidationError(f"could not read the file as CSV: {exc}") from None
    if not lines:
        return
    width = len(lines[0])
    problems = []
    for n, fields in enumerate(lines[1:], start=1):
        other = [s for s in names if s != sep and s in fields[0]] if fields else []
        if width > 1 and len(fields) == 1 and other:
            problems.append(dict(row=n, column=None, message=(
                f"row {n}: the header and the rows seem to use different separators (the header uses "
                f"{names[sep]}, this row uses {names[other[0]]}); use one separator in the whole file")))
        elif len(fields) > width and any(cell.strip() for cell in fields[width:]):
            problems.append(dict(row=n, column=None, message=(
                f"row {n}: has {len(fields)} fields, more fields than the header ({width} columns); "
                "the values would be read in the wrong columns")))
    if problems:
        raise ValidationError(problems)


NUMBER_PATTERN = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
DECIMAL_COMMA_PATTERN = re.compile(r"[+-]?[0-9]+,[0-9]+")


def _number(cell, decimal_comma=False):
    """The cell as a finite float, or None. Only plain decimal numbers count: ASCII digits, one
    decimal point, an optional exponent (so no "1_0", no "nan", no other scripts' digits).
    decimal_comma=True also reads one decimal comma ("2,76"), for semicolon or tab files."""
    text = str(cell).strip()
    if decimal_comma and DECIMAL_COMMA_PATTERN.fullmatch(text):
        text = text.replace(",", ".")
    if not NUMBER_PATTERN.fullmatch(text):
        return None
    x = float(text)
    return x if math.isfinite(x) else None


def _cell(record, key):
    v = record.get(key, "")
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    return str(v).strip()


def _checked(record, key, row, lo, hi, unit, problems, decimal_comma=False):
    """A cell as a number inside [lo, hi], or None after recording why not."""
    col, raw = DISPLAY[key], _cell(record, key)
    x = _number(raw, decimal_comma)
    if raw == "":
        problems.append(_problem(row, col, "is empty"))
    elif x is None and DECIMAL_COMMA_PATTERN.fullmatch(raw):
        problems.append(_problem(row, col, f"is not a number ({raw[:40]!r}): decimal comma found; "
                                           "use a decimal point"))
    elif x is None:
        problems.append(_problem(row, col, f"is not a number ({raw[:40]!r}); use digits with a decimal point"))
    elif x <= 0:
        problems.append(_problem(row, col, f"must be greater than 0, got {x:g}"))
    elif not lo <= x <= hi:
        problems.append(_problem(row, col, f"{x:g} {unit} is outside the accepted range {lo:g}-{hi:g} {unit}"))
    else:
        return x
    return None


def parse_rows(df):
    """Validate a table and return the animals as dicts in SI units.

    Returns (rows, ignored_columns). Each row: row (1-based), name, mass_kg, L1_m, L2_m, L3_m,
    L_m, segments_assumed. Raises ValidationError listing every problem found.
    """
    if df is None or len(df.columns) == 0:
        raise ValidationError("the file is empty")
    keys = [str(col).strip().lower() for col in df.columns]
    dupes = sorted({DISPLAY.get(k, k) for k in keys if keys.count(k) > 1 and k in DISPLAY})
    if dupes:
        raise ValidationError([_problem(None, d, "appears more than once in the header") for d in dupes])
    have = set(keys)
    problems = []
    if "mass_kg" not in have:
        problems.append(_problem(None, "mass_kg", "is missing (body mass in kg is required)"))
    seg_present = [k for k in SEGMENT_COLUMNS if k in have]
    if "leg_length_mm" not in have:
        if not seg_present:
            problems.append(_problem(None, "L1_mm, L2_mm, L3_mm", "are missing; give all three, or leg_length_mm instead"))
        else:
            problems += [_problem(None, DISPLAY[k], "is missing; give L1_mm, L2_mm and L3_mm, or leg_length_mm instead")
                         for k in SEGMENT_COLUMNS if k not in have]
    if problems:
        raise ValidationError(problems)

    data = df.copy()
    data.columns = keys
    records = [(i + 1, rec) for i, rec in enumerate(data.to_dict("records"))]
    records = [(n, rec) for n, rec in records if any(_cell(rec, k) for k in DISPLAY if k in have)]
    if not records:
        raise ValidationError("the file has a header but no data rows")
    if len(records) > MAX_ROWS:
        raise ValidationError(f"the file has {len(records)} data rows; the limit is {MAX_ROWS}")

    p1, p2, p3 = reference.segment_proportions()
    lo, hi = SEGMENT_RANGE_MM
    comma = bool(getattr(df, "attrs", {}).get("decimal_comma", False))
    rows = []
    for n, rec in records:
        before = len(problems)
        name = NAME_STRIP.sub("", _cell(rec, "name")).strip() or f"row {n}"
        if len(name) > MAX_NAME_CHARS:
            problems.append(_problem(n, "name", f"is longer than {MAX_NAME_CHARS} characters"))
        mass = _checked(rec, "mass_kg", n, *MASS_RANGE_KG, "kg", problems, comma)
        filled = [k for k in SEGMENT_COLUMNS if _cell(rec, k)]
        total_given = bool(_cell(rec, "leg_length_mm"))
        assumed = False
        if len(filled) == len(SEGMENT_COLUMNS) or (seg_present and not total_given):
            segs = [_checked(rec, k, n, lo, hi, "mm", problems, comma) for k in SEGMENT_COLUMNS]
        elif total_given:
            assumed = True
            total = _checked(rec, "leg_length_mm", n, 3 * lo, 3 * hi, "mm", problems, comma)
            segs = [None] * 3 if total is None else [total * p1, total * p2, total * p3]
            for k, s in zip(SEGMENT_COLUMNS, segs):
                if s is not None and not lo <= s <= hi:
                    problems.append(_problem(
                        n, "leg_length_mm", f"gives an assumed {DISPLAY[k]} of {s:.1f} mm, outside the accepted "
                        f"range {lo:g}-{hi:g} mm"))
        else:
            segs = [None] * 3
            problems.append(_problem(n, "leg_length_mm", "is empty"))
        fraction, group = None, maxleap.DEFAULT_GROUP
        if _cell(rec, "muscle_fraction"):
            fraction = _checked(rec, "muscle_fraction", n, *maxleap.MUSCLE_FRACTION_RANGE, "of body mass", problems, comma)
        try:
            group = maxleap.group_of(_cell(rec, "taxon_group"))
        except ValueError as exc:
            problems.append(_problem(n, "taxon_group", str(exc)))
        if len(problems) == before:
            L1, L2, L3 = (s / 1000.0 for s in segs)
            rows.append(dict(row=n, name=name, mass_kg=mass, L1_m=L1, L2_m=L2, L3_m=L3, L_m=L1 + L2 + L3,
                             segments_assumed=assumed, muscle_fraction=fraction, taxon_group=group))
    if problems:
        raise ValidationError(problems)
    ignored = [str(col).strip() for col, k in zip(df.columns, keys) if k not in DISPLAY]
    return rows, ignored


def template_csv(table=None):
    """Example upload as CSV text: the measured animals of the segment table, lengths in mm.

    Built from results/segment_lengths.csv at full precision, so analysing it reproduces the
    committed results at c = 0.40.
    """
    table = measure.load_segment_table() if table is None else table
    lines = ["name,mass_kg,L1_mm,L2_mm,L3_mm,taxon_group"]
    for r in measure.ok_segment_rows(table).to_dict("records"):
        cells = [f"{r['taxon']}_{r['dlc_id']}", repr(float(r["mass_kg"]))]
        cells += [repr(float(r[col]) * 1000.0) for col in ("L1_m", "L2_m", "L3_m")]
        cells.append(maxleap.TAXON_GROUP.get(r["taxon"], maxleap.DEFAULT_GROUP))
        lines.append(",".join(cells))
    return "\n".join(lines) + "\n"


def honesty_notes(c=takeoff.C_CROUCH):
    """Plain-language limits to show beside any result. Numbers come from the model, not typed."""
    k_anchor, _ = reference.anchor(c)
    return [
        "The maximum estimate (Model C) is an energy budget: body mass x a published muscle fraction x a published "
        "muscle work. " + maxleap.ESTIMATE_NOTE + " No muscle was measured in this project; where no value is "
        "published for a species the fraction is BORROWED from other species and flagged.",
        "The earlier models (A, B, force-limited) use leg length and body mass only: no muscle, no tendon spring, "
        "no arm swing, no tail, no air drag, level landing.",
        f"c = {c:.2f} is an ASSUMPTION (crouched hip-to-toe distance as a fraction of leg length).",
        f"Models A and B rest on a bushbaby calibration of {k_anchor:.1f} body weights of MEAN force, which is "
        f"not believable: it is far above the top of the published PEAK range ({experiments.K_PEAK_LIMIT:g} "
        "body weights). Their distances are too long.",
        reference.FORCE_ASSUMPTION,
        reference.ONE_ANIMAL_NOTE,
        "Leg lengths of the measured animals come from landmarks placed by an AI model on CT images; "
        "no human has checked them.",
        reference.FIGURE_NOTE + " ILLUSTRATION ONLY.",
        "In the drawing the hip does not start c leg lengths from the toe: a knee needs room in front of the "
        "hip, so the crouched hip sits behind and above the foot. It still travels exactly d = L(1 - c), and "
        "no number changes. The settle after landing is illustration only (landing forces are not modelled).",
    ]


def analyze_table(df, c=takeoff.C_CROUCH):
    """Run Model A, Model B and the force-limited case on every row of a user table.

    df: DataFrame with the input columns (see the module text). c: crouch fraction, ASSUMPTION.
    Returns a JSON-able dict:
      c, k_anchor, m_anchor_kg, k_force_limit, n_rows, ignored_columns, notes (list of text),
      rows: [ {row, name, mass_kg, L1_m, L2_m, L3_m, L_m, segments_assumed, muscle_fraction, taxon_group,
               max_estimate (maxleap.estimate: status, central, low, high, range_m, rise_m, flags),
               rel_leg_length, same_muscle ({real, common}: bonecompare.compact, the three limits with the
               muscle every animal shares, at the animal's own mass and at the common mass),
               d_m, models: {"A" | "B" | "force_limited": {k, best_angle_deg, best_angle_rad,
               takeoff_speed_ms, max_range_m, max_vertical_rise_m, vertical_takeoff_speed_ms,
               d_m, pushoff_time_s, flight_time_s, apex_rise_m, k_le_12, label}},
               drawable, warnings: [text]} ],
      reference: reference.reference_leap(c)
    Raises ValidationError (a ValueError) with row and column for any bad input.
    """
    try:
        c = float(c)
    except (TypeError, ValueError):
        raise ValidationError([_problem(None, "c", "the crouch fraction is not a number")]) from None
    if not 0.0 < c < 1.0:
        raise ValidationError([_problem(None, "c", f"the crouch fraction must be between 0 and 1, got {c:g}")])
    rows, ignored = parse_rows(df)
    k_anchor, m_anchor = reference.anchor(c)
    published = maxleap.load_published()
    shared = bonecompare.shared_muscle(published)      # one muscle for every animal (SPEC M10)
    common_kg = bonecompare.common_mass_kg()
    out_rows = []
    for r in rows:
        models = reference.solve_models(r["L1_m"], r["L2_m"], r["L3_m"], r["mass_kg"], c)
        estimate = maxleap.slim(maxleap.estimate(r["L1_m"], r["L2_m"], r["L3_m"], r["mass_kg"], c, r["taxon_group"],
                                                 r["muscle_fraction"], published))
        # why there is no estimate, when there is none; the flags of an estimate travel with it
        warnings = [estimate["reason"]] if estimate["status"] != "ok" else []
        for key in MODEL_KEYS:
            models[key]["k_le_12"] = bool(models[key]["k"] <= experiments.K_PEAK_LIMIT)
        over = [key for key in ("A", "B") if not models[key]["k_le_12"]]
        if over:
            warnings.append(
                "Model " + " and ".join(over) + f" need{'s' if len(over) == 1 else ''} a mean force above "
                f"{experiments.K_PEAK_LIMIT:g} body weights (top of the published peak range): not believable.")
        if r["segments_assumed"]:
            warnings.append("segments assumed: leg_length_mm was split into L1, L2, L3 using the reference "
                            "lemur's proportions (affects the drawing only, not the numbers).")
        # every leg can be drawn: lemur.plan_leap always has a tier (the simplest is a labelled
        # diagram), and the tier and its notes travel with the scene actor
        drawable = True
        out_rows.append(dict(
            r, rel_leg_length=r["L_m"] / r["mass_kg"] ** (1.0 / 3.0), d_m=models["A"]["d_m"], models=models,
            max_estimate=estimate, drawable=drawable, warnings=warnings,
            same_muscle=bonecompare.row_compact(r["L1_m"], r["L2_m"], r["L3_m"], r["mass_kg"], c, shared, common_kg)))
    return dict(
        c=c, k_anchor=k_anchor, m_anchor_kg=m_anchor, k_force_limit=reference.published_force_limit()["k"],
        n_rows=len(out_rows), ignored_columns=ignored, notes=honesty_notes(c), rows=out_rows,
        reference=reference.reference_leap(c),
    )


def analyze_source(source, c=takeoff.C_CROUCH, filename=None):
    """read_table + analyze_table: CSV text, bytes or a Path in, the analyze_table dict out."""
    return analyze_table(read_table(source, filename), c)


def row_frames(row, c, times=None, ndigits=None, **kw):
    """Articulated frames for one analysed row: {model key: kinematics.leap_frames(...)}.

    row: one entry of analyze_table(...)["rows"] (or reference_leap()["animal"] merged with
    its models). Every row is drawable; odd legs are drawn in a simpler, labelled tier.
    """
    return {
        key: kinematics.leap_frames(row["L1_m"], row["L2_m"], row["L3_m"], row["mass_kg"], c, m["k"],
                                    m["best_angle_rad"], times=times, ndigits=ndigits, **kw)
        for key, m in row["models"].items()
    }


def _max_cells(estimate):
    cells = dict(MAX_status=estimate["status"], MAX_taxon_group=estimate["taxon_group"],
                 MAX_muscle_fraction_source=estimate["f"]["kind"], MAX_flags=" | ".join(estimate["flags"]))
    if estimate["status"] == "ok":
        for level in maxleap.LEVELS:
            cells[f"MAX_range_{level}_m"] = estimate["range_m"][level]
            cells[f"MAX_rise_{level}_m"] = estimate["rise_m"][level]
    return cells


def results_frame(result):
    """Flat results table (RESULT_COLUMNS): one line per user row, then the reference lemur.

    A name that starts with = + - or @ gets a leading single quote here (and so in the results
    CSV), so that a spreadsheet does not run it as a formula. analyze_table keeps the name as given."""
    return _results_frame(result, False)


def results_frame_max(result):
    """results_frame plus the MAX_COLUMNS (the maximum estimate: status, low, central and high leap
    and straight-up rise in m, and its flags), placed after the row's inputs."""
    return _results_frame(result, True)


def _results_frame(result, with_max):
    """See results_frame.

    A name that starts with = + - or @ gets a leading single quote here (and so in the results
    CSV), so that a spreadsheet does not run it as a formula. analyze_table keeps the name as given."""
    import pandas as pd

    ref = result["reference"]
    lines = []
    for r in result["rows"] + [dict(ref["animal"], row="", models=ref["models"], segments_assumed=False,
                                    d_m=ref["models"]["A"]["d_m"], name=f"REFERENCE {ref['animal']['name']}",
                                    is_reference=True)]:
        name = str(r["name"])
        if name.startswith(FORMULA_STARTS):
            name = "'" + name     # so a spreadsheet shows the text instead of running it as a formula
        line = dict(row=r["row"], name=name, is_reference=bool(r.get("is_reference", False)),
                    mass_kg=r["mass_kg"], L1_mm=r["L1_m"] * 1000.0, L2_mm=r["L2_m"] * 1000.0,
                    L3_mm=r["L3_m"] * 1000.0, segments_assumed=r["segments_assumed"], L_m=r["L_m"],
                    rel_leg_length=r["rel_leg_length"], c=result["c"], d_m=r["d_m"])
        for key in MODEL_KEYS:
            for col in CSV_MODEL_COLUMNS:
                line[f"{CSV_PREFIX[key]}_{col}"] = r["models"][key][col]
        if with_max:
            line.update(_max_cells(r["max_estimate"] if "max_estimate" in r else ref["max_estimate"]))
        lines.append(line)
    columns = RESULT_COLUMNS[:12] + MAX_COLUMNS + RESULT_COLUMNS[12:] if with_max else RESULT_COLUMNS
    return pd.DataFrame(lines, columns=columns)


def results_csv(result):
    """results_frame as CSV text (units in the column names: mm, m, kg, m/s, deg; k in body weights)."""
    return results_frame(result).to_csv(index=False, lineterminator="\n")


def results_csv_max(result):
    """results_frame_max as CSV text: the same table with the maximum-estimate columns."""
    return results_frame_max(result).to_csv(index=False, lineterminator="\n")


def max_columns_csv(result):
    """Only the maximum-estimate columns (without the long flags), one line per line of results_csv,
    in the same order. The page pastes the two side by side for its download; it is small."""
    columns = [col for col in MAX_COLUMNS if col != "MAX_flags"]
    return results_frame_max(result)[columns].to_csv(index=False, lineterminator="\n")


def main(argv=None):
    """Command line: python -m leapsim.analyze input.csv --out out_dir [--c 0.40] [--row N]"""
    parser = argparse.ArgumentParser(
        prog="python -m leapsim.analyze",
        description="Run the leap model on a CSV of animals; write a results CSV and a comparison video.")
    parser.add_argument("input", help="CSV with mass_kg and L1_mm, L2_mm, L3_mm (or leg_length_mm)")
    parser.add_argument("--out", required=True, help="folder for the results (created if missing)")
    parser.add_argument("--c", type=float, default=takeoff.C_CROUCH,
                        help="crouch fraction, ASSUMPTION (default %(default).2f)")
    parser.add_argument("--row", type=int, default=None,
                        help="which data row to animate beside the reference lemur (default: the first drawable row)")
    args = parser.parse_args(argv)
    try:
        result = analyze_source(Path(args.input), args.c)
    except ValidationError as exc:
        print("ERROR: " + "\nERROR: ".join(p["message"] for p in exc.problems), file=sys.stderr)
        return 2
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / RESULTS_CSV_NAME
    csv_path.write_text(results_csv_max(result), encoding="utf-8")
    print(f"wrote {csv_path}")
    for r in result["rows"]:
        fl = r["models"][reference.FORCE_LIMITED]
        print(f"  row {r['row']} {r['name']}: maximum estimate {r['max_estimate']['headline']}")
        print(f"  row {r['row']} {r['name']}: earlier hypotheses: force-limited {fl['max_range_m']:.2f} m, "
              f"Model B {r['models']['B']['max_range_m']:.2f} m, Model A {r['models']['A']['max_range_m']:.2f} m")
    candidates = [r for r in result["rows"] if r["drawable"] and (args.row is None or r["row"] == args.row)]
    if not candidates:
        print("no drawable row to animate; no video written", file=sys.stderr)
        return 0 if args.row is None else 2
    from leapsim import simvideo

    gif = simvideo.make_video(out_dir / VIDEO_NAME, c=result["c"], user_row=candidates[0])
    print(f"wrote {gif}")
    if gif.with_suffix(".mp4").is_file():
        print(f"wrote {gif.with_suffix('.mp4')}")
    for note in result["notes"]:
        print("NOTE: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
