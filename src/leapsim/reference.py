"""The reference leap used by the simulator (SPEC M8): one measured ring-tailed lemur.

What this is, plainly:
  - ONE animal, LCAT_6848 (Lemur catta), read from results/segment_lengths.csv. It is not a
    population average. It is the only true lemur (family Lemuridae) with a measured leg in
    this project; the other measured animals are a bushbaby and a loris.
  - "Realistic" means FORCE-LIMITED: the same push-off model as everywhere else, but with the
    force multiple k taken from a published sentence instead of from the bushbaby calibration.
  - The sentence is in the notes column of results/published_leaps.csv (LCAT row):
    "Vertical peak forces do not exceed 3 times weight force". It is free text, so the number
    is read with a regular expression; if the sentence is not there this module raises
    rather than supplying a number.
  - ASSUMPTION (see FORCE_ASSUMPTION): a published VERTICAL PEAK force, measured in RUNNING
    jumps and pooled over two species, is used as the model's MEAN force along the take-off
    direction for a STANDING leap. The result is an upper-bound style illustration for those
    lab jumps only (a mean force cannot be larger than the peak force, if the published value
    is a whole-body force). It is not a limit on what the animal can do and not a measurement.
    The abstract covers take-off AND landing forces and compares fore and hind limbs; it does
    not say whether "3 times weight force" is whole-body or per limb pair. "Submaximal" is this
    project's reading of running jumps of 0.5-2 m onto a platform; the abstract does not use
    the word. The force is NOT the animal's maximum, and real ring-tailed lemurs can leap
    farther.
  - The sentence was re-read on its source page on 2026-12-14 (machine-read by the builder
    and by two independent checkers; not by a person). See PROGRESS.md.

No number is typed here: lengths and mass come from results/segment_lengths.csv, the force
multiple and the published distance range from results/published_leaps.csv.
Units: m, kg, s, rad (degrees where the name ends in _deg).
"""

import math
import re

from leapsim import experiments, flight, kinematics, maxleap, measure, takeoff

REFERENCE_TAXON = "LCAT"
PUBLISHED_CSV = experiments.RESULTS_DIR / "published_leaps.csv"
FORCE_PATTERN = r"do not exceed (\d+(?:\.\d+)?) times weight force"
RANGE_PATTERN = r"^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)$"
FORCE_LIMITED = "force_limited"
MODEL_KEYS = ("A", "B", FORCE_LIMITED)      # the earlier hypotheses (kept as documented failures)
MAX_ESTIMATE = maxleap.KEY                  # "max_estimate": Model C, the headline (leapsim.maxleap)
ALL_KEYS = MODEL_KEYS + (MAX_ESTIMATE,)
MODEL_LABELS = {
    MAX_ESTIMATE: maxleap.LABEL,
    "A": "Model A (same force for all, bushbaby calibration)",
    "B": "Model B (bushbaby force scaled by mass)",
    FORCE_LIMITED: "Force-limited (lab-jump force, not a maximum; ASSUMPTION)",
}
ONE_ANIMAL_NOTE = (
    "The reference lemur is ONE measured animal, not a population average, and it is the only "
    "true lemur measured in this project."
)
FORCE_NOT_MAX_NOTE = (
    "That force was seen in what this project takes to be submaximal lab jumps (an inference: the "
    "abstract does not use the word); it is not the animal's maximum force, and real ring-tailed "
    "lemurs can leap farther than this."
)
FORCE_ASSUMPTION = (
    "ASSUMPTION: the published VERTICAL PEAK force for RUNNING jumps (two species pooled) is used "
    "as the model's MEAN force along the take-off direction for a STANDING leap. This is an "
    "upper-bound style illustration for those lab jumps only (a mean force cannot be larger than "
    "the peak force, if the published value is a whole-body force: the abstract covers take-off "
    "and landing and does not say whether it is whole-body or per limb). It is not a limit on what "
    "the animal can do and not a measurement. "
    + FORCE_NOT_MAX_NOTE
)
FIGURE_NOTE = (
    "The animal is an illustration: only the hip path, the planted toe and the three leg lengths come "
    "from the model; the body, arms, head, tail and the way the leg folds are drawn for clarity and "
    "change no number."
)


def _published_row(path=None):
    """The reference taxon's row of the committed published_leaps.csv as a dict of text."""
    import pandas as pd

    path = PUBLISHED_CSV if path is None else path
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    rows = df[df["taxon"] == REFERENCE_TAXON]
    if len(rows) != 1:
        raise ValueError(f"{path}: expected exactly one {REFERENCE_TAXON} row, found {len(rows)}")
    return {k: str(v) for k, v in rows.iloc[0].to_dict().items()}


def published_force_limit(path=None):
    """Force limit in body weights read from the committed published_leaps.csv.

    Returns {"k", "quote", "source", "url", "refers_to", "file", "column"}. k is parsed from
    free text in the notes column. Raises ValueError if the sentence is missing.
    """
    row = _published_row(path)
    m = re.search(FORCE_PATTERN, row["notes"])
    if not m:
        raise ValueError(
            f"published_leaps.csv has no force sentence matching {FORCE_PATTERN!r} for {REFERENCE_TAXON}; "
            "no force value is invented")
    start = row["notes"].find("Vertical peak forces")
    quote = row["notes"][start:] if start >= 0 else m.group(0)
    return dict(k=float(m.group(1)), quote=quote, source=row["source"], url=row["url"],
                refers_to=row["refers_to"], file="results/published_leaps.csv", column="notes")


def published_range_m(path=None):
    """Published lab jump distances for the reference species, from the same CSV row.

    Returns {"min_m", "max_m", "kind", "quote", "refers_to", "source", "url", "file"}.
    Raises ValueError if the value column is not 'a-b' in metres.
    """
    row = _published_row(path)
    m = re.match(RANGE_PATTERN, row["value"].strip())
    if not m or row["units"].strip() != "m":
        raise ValueError(f"published_leaps.csv value {row['value']!r} {row['units']!r} is not a range in m")
    return dict(min_m=float(m.group(1)), max_m=float(m.group(2)), kind=row["kind"], quote=row["quote"],
                refers_to=row["refers_to"], source=row["source"], url=row["url"],
                file="results/published_leaps.csv")


def reference_animal(table=None):
    """The measured reference animal from the segment table (lengths in m, mass in kg)."""
    table = measure.load_segment_table() if table is None else table
    seg = experiments._measured(table)
    if REFERENCE_TAXON not in seg.index:
        raise ValueError(f"reference animal {REFERENCE_TAXON} has no measured leg in the segment table")
    r = seg.loc[REFERENCE_TAXON]
    L1, L2, L3 = float(r["L1_m"]), float(r["L2_m"]), float(r["L3_m"])
    L, mass = L1 + L2 + L3, float(r["mass_kg"])
    return dict(
        name=f"{REFERENCE_TAXON}_{r['dlc_id']}", taxon=REFERENCE_TAXON, dlc_id=str(r["dlc_id"]),
        species=experiments.SPECIES[REFERENCE_TAXON][0], common_name="ring-tailed lemur",
        L1_m=L1, L2_m=L2, L3_m=L3, L_m=L, mass_kg=mass,
        rel_leg_length=L / mass ** (1.0 / 3.0), n_animals=1, file="results/segment_lengths.csv",
        note=ONE_ANIMAL_NOTE,
    )


def segment_proportions(table=None):
    """(L1/L, L2/L, L3/L) of the reference animal; used to split a total leg length."""
    a = reference_animal(table)
    return a["L1_m"] / a["L_m"], a["L2_m"] / a["L_m"], a["L3_m"] / a["L_m"]


def anchor(c=takeoff.C_CROUCH, table=None):
    """(k_anchor, m_anchor) for Models A and B at this c, from the committed bushbaby row."""
    table = measure.load_segment_table() if table is None else table
    seg = experiments._measured(table)
    return float(experiments._k_anchor(seg, c)), float(seg.loc[experiments.ANCHOR_TAXON, "mass_kg"])


def solve_models(L1, L2, L3, mass_kg, c=takeoff.C_CROUCH, table=None):
    """Model A, Model B and the force-limited case for one animal. Returns {key: dict}.

    Each dict has experiments.MODEL_COLUMNS (d_m, k, best_angle_deg, takeoff_speed_ms,
    max_range_m, vertical_takeoff_speed_ms, max_vertical_rise_m) plus best_angle_rad,
    pushoff_time_s, flight_time_s, apex_rise_m and label. All physics is in takeoff/flight.
    """
    k_anchor, m_anchor = anchor(c, table)
    k_limit = published_force_limit()["k"]
    L = L1 + L2 + L3
    out = {}
    for key in MODEL_KEYS:
        if key == FORCE_LIMITED:
            # same solver, with the published limit in place of the calibrated force
            res = experiments._solve(L, mass_kg, "A", c, k_limit, m_anchor)
        else:
            res = experiments._solve(L, mass_kg, key, c, k_anchor, m_anchor)
        res = {name: float(value) for name, value in res.items()}
        theta = math.radians(res["best_angle_deg"])
        leap = kinematics.solve_leap(L1, L2, L3, mass_kg, c, res["k"], theta)
        out[key] = dict(res, best_angle_rad=theta, pushoff_time_s=leap["t_pushoff_s"],
                        flight_time_s=leap["t_flight_s"], apex_rise_m=leap["apex_rise_m"],
                        label=MODEL_LABELS[key])
    return out


def verdicts(models, pub, estimate=None):
    """One line per earlier hypothesis: why it does not answer "how far at most?". {key: text}."""
    a, b, fl = models["A"], models["B"], models[FORCE_LIMITED]
    limit = experiments.K_PEAK_LIMIT
    out = {
        "A": f"Failed: it needs a MEAN push of {a['k']:.1f} body weights, "
             + (f"above the top of the published PEAK range ({limit:g}), so its {a['max_range_m']:.2f} m is "
                "not believable." if a["k"] > limit else
                f"taken from another species' record jump; its {a['max_range_m']:.2f} m was never checked.")
             + " The force was fitted to one bushbaby jump and then given to every animal.",
        "B": f"Failed: the same fitted bushbaby force, only scaled by body mass ({b['k']:.1f} body weights here, "
             f"{b['max_range_m']:.2f} m). "
             + ("Still above the published peak range." if b["k"] > limit else
                "A fitted number scaled by a rule is still not a property of this animal.")
             + " It has no input that says how much muscle the animal has.",
        FORCE_LIMITED: f"Not a maximum: it uses a force seen in ordinary lab jumps and gives "
                       f"{fl['max_range_m']:.2f} m"
                       + (f", less than the {pub['max_m']:g} m the animals actually jumped in that lab."
                          if fl["max_range_m"] < pub["max_m"] else ".")
                       + " It says what a gentle push gives, not what the animal can do.",
    }
    if estimate is not None and estimate["status"] == "ok":
        out[MAX_ESTIMATE] = ("The headline: an energy budget from published muscle data, with a low-high range. "
                             "An estimate, not a measurement.")
    return out


def reference_leap(c=takeoff.C_CROUCH, table=None):
    """Everything the simulator shows about the reference lemur, as a JSON-able dict.

    Keys: animal, c, models (A, B, force_limited), max_estimate (maxleap.estimate for this animal:
    Model C, the headline), verdicts (one line per earlier hypothesis), force (published_force_limit),
    published_range (published_range_m), within_published_range (force-limited range inside
    the published lab range), assumptions (list of text).
    """
    animal = reference_animal(table)
    models = solve_models(animal["L1_m"], animal["L2_m"], animal["L3_m"], animal["mass_kg"], c, table)
    force, pub = published_force_limit(), published_range_m()
    rng = models[FORCE_LIMITED]["max_range_m"]
    estimate = maxleap.estimate(animal["L1_m"], animal["L2_m"], animal["L3_m"], animal["mass_kg"], c,
                                maxleap.TAXON_GROUP[REFERENCE_TAXON])
    estimate = dict(maxleap.slim(estimate), low=estimate["low"], high=estimate["high"], label=estimate["label"])
    return dict(
        animal=animal, c=c, models=models, max_estimate=estimate, verdicts=verdicts(models, pub, estimate),
        force=force, published_range=pub,
        within_published_range=bool(pub["min_m"] <= rng <= pub["max_m"]),
        assumptions=[
            f"c = {c:.2f} is an ASSUMPTION (crouched hip-to-toe distance as a fraction of leg length).",
            FORCE_ASSUMPTION,
            ONE_ANIMAL_NOTE,
            f"The published distances ({pub['min_m']:g}-{pub['max_m']:g} m) are running jumps set by the "
            f"experimenters, not maximum leaps, and cover {pub['refers_to'].replace('FLAG: ', '')}.",
        ],
    )


def reference_frames(c=takeoff.C_CROUCH, table=None, times=None, ndigits=None, **kw):
    """Articulated frames of the reference lemur for each model: {key: kinematics.leap_frames(...)}."""
    animal = reference_animal(table)
    models = solve_models(animal["L1_m"], animal["L2_m"], animal["L3_m"], animal["mass_kg"], c, table)
    return {
        key: kinematics.leap_frames(animal["L1_m"], animal["L2_m"], animal["L3_m"], animal["mass_kg"], c,
                                    m["k"], m["best_angle_rad"], times=times, ndigits=ndigits, **kw)
        for key, m in models.items()
    }
