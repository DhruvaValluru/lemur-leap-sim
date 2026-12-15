"""Model C: an energy-budget ESTIMATE of the maximum leap (SPEC M9).

The question: how far can this animal leap at most? The method is an energy budget.

  E = w * f * m          energy available for one leap, J
      m  body mass, kg (measured)
      f  mass of the hind-limb muscles that power the leap / body mass (published)
      w  most work one kg of vertebrate skeletal muscle delivers in one contraction, J/kg (published)
  0.5 m v^2 = E - m g d sin(theta)      energy balance at take-off, d = L (1 - c)

Written with k = E / (m g d) this is exactly the project's push-off formula
v = sqrt(2 g d (k - sin(theta))) (takeoff.takeoff_speed), so the flight, the best angle and
the drawing all use the existing functions; k is then the MEAN push force, in body weights,
that the energy budget implies. Nothing is fitted to any jump.

Every published number is read from results/published_muscle.csv (one row per value, with
its quote and URL); none is typed here. Which rows are used is said in the file's used_for
column:
  w_low, w_central, w_high          the range of w
  f_low:<group>, f_central:<group>, f_high:<group>     a group's own published f
  f_pool                            the species f is BORROWED from when a group has none
  cannot_estimate:<group>           no defensible f exists: no estimate for that group
  f_alt:<group>                     a second published f, shown as a second validation run
  validation_target:<group>         a published jump the prediction is compared with
  check_force_peak, check_power_limit, check_power_galago    plausibility checks
Rule for the range (RANGE_RULE): low = lowest f x lowest w, central = central f x central w,
high = highest f x highest w. For a borrowed f: lowest, median and highest of the pool.

Units: m, kg, s, J, W, rad (degrees where a name ends in _deg); k in body weights.
"""

import csv
import math
import statistics
from pathlib import Path

from leapsim import G, experiments, flight, kinematics, measure, takeoff

PUBLISHED_CSV = experiments.RESULTS_DIR / "published_muscle.csv"
PUBLISHED_FILE = "results/published_muscle.csv"
CSV_NAME = "maxleap.csv"
MD_NAME = "maxleap.md"
KEY = "max_estimate"
LABEL = "Maximum estimate (Model C, energy budget; an estimate, not a measurement)"
SHORT = "Maximum estimate"
LEVELS = ("low", "central", "high")
DEFAULT_GROUP = "other"
# upload column taxon_group: which published muscle fraction applies. Not numbers.
GROUPS = {
    "bushbaby": "bushbabies (genus Galago)",
    "lemur": "the ring-tailed lemur or any other lemurid",
    "loris": "lorises",
    DEFAULT_GROUP: "this animal",
}
TAXON_GROUP = {"GMOH": "bushbaby", "LCAT": "lemur", "LTAR": "loris"}   # the measured animals
MUSCLE_FRACTION_RANGE = (0.01, 0.60)    # accepted range of an uploaded muscle_fraction
SENSITIVITY_C = (0.30, 0.40, 0.50)      # the crouch range of the page's slider and of experiment 2
SENSITIVITY_ANGLES_DEG = (30.0, 45.0, 60.0)
RANGE_RULE = (
    "Low = lowest muscle fraction x lowest muscle work; central = central x central; high = highest x "
    "highest. The values are published ones, read from " + PUBLISHED_FILE + "; none is fitted to a jump."
)
ESTIMATE_NOTE = (
    "An ESTIMATE from an energy budget, not a measurement: it assumes every leaping muscle delivers its "
    "full work once and nothing is lost. Standing leap, level landing, no air drag, no run-up."
)
ELASTIC_NOTE = (
    "A tendon spring can raise the POWER of a leap but not its ENERGY, so the energy budget also covers "
    "animals that use one."
)
CSV_COLUMNS = [
    "kind", "animal", "species", "taxon_group", "status", "level", "c", "mass_kg", "L_m", "d_m",
    "muscle_fraction_f", "muscle_work_w_J_per_kg", "energy_J", "implied_mean_force_k", "best_angle_deg",
    "takeoff_speed_ms", "max_range_m", "max_vertical_rise_m", "pushoff_time_s",
    "mean_power_W_per_kg_muscle", "f_source", "compared_with", "published_value_m", "error_pct",
    "inside_low_high", "note",
]


# =============================================================================================
# published values
# =============================================================================================
def load_published(path=None):
    """Rows of results/published_muscle.csv as dicts of text, plus 'uses' (list from used_for)."""
    path = PUBLISHED_CSV if path is None else Path(path)
    with open(path, newline="", encoding="utf-8") as handle:
        rows = [dict(r) for r in csv.DictReader(handle)]
    for r in rows:
        r["uses"] = [u.strip() for u in r["used_for"].split(";") if u.strip()]
    return rows


def _number(row, column="model_value"):
    try:
        x = float(row[column])
    except (TypeError, ValueError):
        raise ValueError(f"{PUBLISHED_FILE}: row {row['id']} has no number in {column}") from None
    if not math.isfinite(x) or x <= 0:
        raise ValueError(f"{PUBLISHED_FILE}: row {row['id']} {column} must be > 0, got {x}")
    return x


def _used(rows, use):
    return [r for r in rows if use in r["uses"]]


def _one(rows, use):
    found = _used(rows, use)
    if len(found) != 1:
        raise ValueError(f"{PUBLISHED_FILE}: expected exactly one row used for {use!r}, found {len(found)}")
    return found[0]


def _source(row):
    return dict(id=row["id"], species=row["species"], value=row["value"], units=row["units"],
                quote=row["exact_quote"], citation=row["citation"], url=row["url"], confidence=row["confidence"])


def work_range(rows=None):
    """Published range of muscle work w (J per kg muscle): {low, central, high, sources: {level: row}}."""
    rows = load_published() if rows is None else rows
    picked = {level: _one(rows, f"w_{level}") for level in LEVELS}
    out = {level: _number(picked[level]) for level in LEVELS}
    if not out["low"] <= out["central"] <= out["high"]:
        raise ValueError(f"{PUBLISHED_FILE}: w_low <= w_central <= w_high does not hold")
    out["sources"] = {level: _source(picked[level]) for level in LEVELS}
    return out


def group_of(text):
    """The taxon_group key for a cell of the upload ('' = other). Raises ValueError if unknown."""
    key = str(text or "").strip().lower()
    if key == "":
        return DEFAULT_GROUP
    if key not in GROUPS:
        raise ValueError(f"unknown taxon_group {str(text)[:40]!r}; use one of: " + ", ".join(GROUPS))
    return key


def fraction_range(group=DEFAULT_GROUP, rows=None, muscle_fraction=None):
    """The muscle fraction f for a group: its own published values, a borrowed range, or none.

    Returns {status: 'ok' | 'cannot_estimate', kind: 'user' | 'own' | 'borrowed' | 'none', low,
    central, high, borrowed (bool), flag (one sentence for the screen), reason, sources}.
    muscle_fraction: a value from the upload; it replaces the published f (low = central = high).
    """
    rows = load_published() if rows is None else rows
    group = group_of(group)
    if muscle_fraction is not None:
        f = float(muscle_fraction)
        lo, hi = MUSCLE_FRACTION_RANGE
        if not lo <= f <= hi:
            raise ValueError(f"muscle_fraction {f:g} is outside the accepted range {lo:g}-{hi:g}")
        return dict(status="ok", kind="user", low=f, central=f, high=f, borrowed=False, reason="", sources=[],
                    flag=f"Muscle fraction {f:g} of body mass was supplied in the upload; it is not checked "
                         "against any publication.")
    blocked = _used(rows, f"cannot_estimate:{group}")
    if blocked:
        reason = (f"Cannot estimate: no published hind-limb muscle fraction exists for {GROUPS[group]} "
                  f"({PUBLISHED_FILE}, row {blocked[0]['id']}), and borrowing one from leaping species would not "
                  "be defensible.")
        return dict(status="cannot_estimate", kind="none", low=None, central=None, high=None, borrowed=False,
                    reason=reason, flag=reason, sources=[_source(blocked[0])])
    own = {level: _used(rows, f"f_{level}:{group}") for level in LEVELS}
    if all(own.values()):
        picked = {level: own[level][0] for level in LEVELS}
        vals = {level: _number(picked[level]) for level in LEVELS}
        if not vals["low"] <= vals["central"] <= vals["high"]:
            raise ValueError(f"{PUBLISHED_FILE}: f_low <= f_central <= f_high does not hold for {group}")
        species = picked["central"]["species"]
        return dict(status="ok", kind="own", borrowed=False, reason="", **vals,
                    sources=[_source(r) for r in {p["id"]: p for p in picked.values()}.values()],
                    flag=f"Muscle fraction published for {species}: {vals['central']:g} of body mass "
                         f"(published range {vals['low']:g}-{vals['high']:g}).")
    pool = _used(rows, "f_pool")
    if len(pool) < 3:
        raise ValueError(f"{PUBLISHED_FILE}: the borrowed pool (f_pool) needs at least 3 rows, found {len(pool)}")
    values = sorted(_number(r) for r in pool)
    names = ", ".join(r["species"].split(" (")[0] for r in pool)
    low, central, high = values[0], statistics.median(values), values[-1]
    return dict(status="ok", kind="borrowed", low=low, central=central, high=high, borrowed=True, reason="",
                sources=[_source(r) for r in pool],
                flag=f"Muscle fraction BORROWED from {len(pool)} other species ({names}): no value is published "
                     f"for {GROUPS[group]}. Lowest {low:g}, median {central:g}, highest {high:g} of body mass.")


# =============================================================================================
# physics (all through takeoff.* and flight.*)
# =============================================================================================
def energy_available(mass_kg, f, w):
    """Energy for one leap in J: w (J per kg muscle) x f (muscle mass / body mass) x mass (kg)."""
    for name, v in (("mass_kg", mass_kg), ("f", f), ("w", w)):
        if not v >= 0:
            raise ValueError(f"{name} must be >= 0, got {v}")
    return w * f * mass_kg


def implied_force_k(E, mass_kg, d):
    """The mean push force, in body weights, that spends E (J) over the push-off distance d (m)."""
    if not mass_kg > 0:
        raise ValueError(f"mass must be > 0 kg, got {mass_kg}")
    if not d > 0:
        raise ValueError(f"pushoff distance d must be > 0 m, got {d}")
    return E / (mass_kg * G * d)


def takeoff_speed_energy(E, mass_kg, d, theta):
    """Take-off speed in m/s from 0.5 m v^2 = E - m g d sin(theta); 0.0 if there is no leap.

    E: energy in J. d: push-off distance in m. theta: take-off angle in rad. When the energy
    does not cover the lift through the push-off (E <= m g d sin(theta)) the animal does not
    leave the ground and 0.0 is returned.
    """
    k = implied_force_k(E, mass_kg, d)
    if k <= math.sin(theta):
        return 0.0
    return takeoff.takeoff_speed(d, k, theta)


def solve(L1, L2, L3, mass_kg, c, f, w):
    """One energy-budget leap. Returns the columns of the other models plus the energy terms.

    Keys: experiments.MODEL_COLUMNS (d_m, k = implied mean force, best_angle_deg,
    takeoff_speed_ms, max_range_m, vertical_takeoff_speed_ms, max_vertical_rise_m),
    best_angle_rad, pushoff_time_s, flight_time_s, apex_rise_m, f, w, energy_J,
    mean_power_W_per_kg_muscle (w / push-off time), leaps (False if E is 0).
    """
    d = takeoff.pushoff_distance_m(L1, L2, L3, c)
    E = energy_available(mass_kg, f, w)
    k = implied_force_k(E, mass_kg, d)
    out = dict(d_m=d, k=k, f=f, w=w, energy_J=E, leaps=bool(k > 0))
    if k <= 0:
        out.update(best_angle_deg=0.0, best_angle_rad=0.0, takeoff_speed_ms=0.0, max_range_m=0.0,
                   vertical_takeoff_speed_ms=0.0, max_vertical_rise_m=0.0, pushoff_time_s=math.inf,
                   flight_time_s=0.0, apex_rise_m=0.0, mean_power_W_per_kg_muscle=0.0)
        return out
    theta, rng = flight.best_angle(d, k)
    v_up = takeoff_speed_energy(E, mass_kg, d, math.pi / 2)
    leap = kinematics.solve_leap(L1, L2, L3, mass_kg, c, k, theta)
    out.update(
        best_angle_deg=math.degrees(theta), best_angle_rad=theta, takeoff_speed_ms=leap["takeoff_speed_ms"],
        max_range_m=rng, vertical_takeoff_speed_ms=v_up, max_vertical_rise_m=takeoff.vertical_rise_m(v_up),
        pushoff_time_s=leap["t_pushoff_s"], flight_time_s=leap["t_flight_s"], apex_rise_m=leap["apex_rise_m"],
        mean_power_W_per_kg_muscle=w / leap["t_pushoff_s"])
    return out


def _checks(central, rows):
    """Plausibility of the central leap against published force and power values (text + numbers)."""
    out = []
    force = _used(rows, "check_force_peak")
    if force:
        lo, hi = _number(force[0]), _number(force[0], "model_value_high")
        k = central["k"]
        verdict = "below" if k < lo else ("inside" if k <= hi else "above")
        out.append(dict(
            check="force", value=k, published_low=lo, published_high=hi, verdict=verdict, ok=bool(k <= hi),
            source=_source(force[0]),
            text=f"Implied MEAN push force {k:.1f} body weights; published PEAK take-off forces of leaping "
                 f"strepsirhines are {lo:g} to {hi:g} body weights. A mean must be below the peak: "
                 + ("plausible." if k <= hi else "this mean is ABOVE the published peak range (measured on "
                    "animals of 1 kg and more), a warning that the leap may ask more force than legs give.")))
    power = _used(rows, "check_power_limit")
    if power:
        lo, hi = _number(power[0]), _number(power[0], "model_value_high")
        p = central["mean_power_W_per_kg_muscle"]
        galago = _used(rows, "check_power_galago")
        extra = (f" Bushbabies are reported at up to {_number(galago[0]):g} W/kg, through elastic storage."
                 if galago else "")
        out.append(dict(
            check="power", value=p, published_low=lo, published_high=hi, ok=bool(p <= hi),
            verdict="within" if p <= hi else "above", source=_source(power[0]),
            text=f"Implied mean muscle power {p:.0f} W/kg over a push of {central['pushoff_time_s'] * 1000.0:.0f} ms; "
                 f"muscle alone delivers about {lo:g}-{hi:g} W/kg. "
                 + ("Within what muscle can deliver directly." if p <= hi else
                    "Above that: the animal would need a tendon spring (elastic storage) or a longer push to "
                    "reach this leap. Whether it has one is not known here.") + extra))
    return out


def estimate(L1, L2, L3, mass_kg, c=takeoff.C_CROUCH, taxon_group=DEFAULT_GROUP, muscle_fraction=None, rows=None):
    """Low, central and high estimate of the maximum leap of one animal. JSON-able dict.

    Keys: key, label, short, status ('ok' | 'cannot_estimate' | 'cannot_leap'), reason,
    taxon_group, borrowed, f {low, central, high, kind, sources}, w {low, central, high,
    sources}, central / low / high (solve(...) dicts, or None), range_m and rise_m
    ({low, central, high}), flags (sentences for the screen), checks, rule, headline.
    """
    rows = load_published() if rows is None else rows
    group = group_of(taxon_group)
    f = fraction_range(group, rows, muscle_fraction)
    w = work_range(rows)
    base = dict(key=KEY, label=LABEL, short=SHORT, taxon_group=group, borrowed=f["borrowed"], rule=RANGE_RULE,
                f={k: f[k] for k in ("low", "central", "high", "kind", "sources")}, w=w,
                central=None, low=None, high=None, range_m=None, rise_m=None, checks=[])
    if f["status"] != "ok":
        return dict(base, status="cannot_estimate", reason=f["reason"], flags=[f["reason"]],
                    headline="No maximum-leap estimate: " + f["reason"])
    solved = {level: solve(L1, L2, L3, mass_kg, c, f[level], w[level]) for level in LEVELS}
    for level in LEVELS:
        solved[level]["label"] = LABEL
    range_m = {level: solved[level]["max_range_m"] for level in LEVELS}
    rise_m = {level: solved[level]["max_vertical_rise_m"] for level in LEVELS}
    if not solved["central"]["max_vertical_rise_m"] > 0:
        reason = ("Cannot leap in this model: the energy budget is too small to lift the body through the "
                  "push-off distance.")
        return dict(base, status="cannot_leap", reason=reason, flags=[f["flag"], reason],
                    headline="No maximum-leap estimate: " + reason)
    checks = _checks(solved["central"], rows)
    flags = [f["flag"], ESTIMATE_NOTE] + [ch["text"] for ch in checks if not ch["ok"]]
    return dict(
        base, status="ok", reason="", central=solved["central"], low=solved["low"], high=solved["high"],
        range_m=range_m, rise_m=rise_m, checks=checks, flags=flags,
        headline=f"about {range_m['central']:.1f} m (range {range_m['low']:.1f} to {range_m['high']:.1f} m); "
                 f"straight up about {rise_m['central']:.1f} m ({rise_m['low']:.1f} to {rise_m['high']:.1f} m)")


def slim(estimate):
    """The estimate in a small form, for a table of many animals: the sources are named by their
    row id in results/published_muscle.csv instead of quoted, the low and high leaps are kept as
    range_m and rise_m only, and the texts that are the same for every animal are left out."""
    out = {k: v for k, v in estimate.items() if k not in ("rule", "label", "short", "low", "high")}
    if estimate["central"] is not None:
        out["central"] = {k: v for k, v in estimate["central"].items() if k != "label"}
    out["f"] = {k: v for k, v in estimate["f"].items() if k != "sources"}
    out["f"]["source_ids"] = [src["id"] for src in estimate["f"]["sources"]]
    out["w"] = {k: v for k, v in estimate["w"].items() if k != "sources"}
    out["w"]["source_ids"] = [estimate["w"]["sources"][level]["id"] for level in LEVELS]
    out["checks"] = [dict({k: v for k, v in ch.items() if k != "source"}, source_id=ch["source"]["id"])
                     for ch in estimate["checks"]]
    return out


COMPACT_DIGITS = 4      # decimals of the leap distances in the compact form (0.1 mm)


def compact(estimate):
    """The few values a table line shows: status, where f comes from, low/central/high leap and rise
    in m (rounded to COMPACT_DIGITS decimals). The full estimate stays with the chosen animal."""
    out = dict(status=estimate["status"], borrowed=estimate["borrowed"], f=dict(kind=estimate["f"]["kind"]),
               range_m=None, rise_m=None, central=None)
    for key in ("range_m", "rise_m"):
        if estimate[key] is not None:
            out[key] = {level: round(estimate[key][level], COMPACT_DIGITS) for level in LEVELS}
    if out["range_m"] is not None:
        out["central"] = dict(max_range_m=out["range_m"]["central"])
    return out


# =============================================================================================
# the measured animals, the validation and the sensitivity table
# =============================================================================================
def measured_estimates(c=takeoff.C_CROUCH, table=None, rows=None):
    """estimate(...) for every measured animal: [{animal, taxon, species, mass_kg, L_m, estimate}]."""
    table = measure.load_segment_table() if table is None else table
    rows = load_published() if rows is None else rows
    out = []
    for r in measure.ok_segment_rows(table).to_dict("records"):
        est = estimate(float(r["L1_m"]), float(r["L2_m"]), float(r["L3_m"]), float(r["mass_kg"]), c,
                       TAXON_GROUP.get(r["taxon"], DEFAULT_GROUP), rows=rows)
        out.append(dict(animal=f"{r['taxon']}_{r['dlc_id']}", taxon=r["taxon"],
                        species=experiments.SPECIES[r["taxon"]][0], mass_kg=float(r["mass_kg"]),
                        L_m=float(r["L_m"]), estimate=est))
    return out


def _pct(predicted, published):
    return 100.0 * (predicted - published) / published


def validation(c=takeoff.C_CROUCH, table=None, rows=None):
    """Compare the formula with published jumps. Nothing is fitted; misses are reported as they are.

    Returns a list of dicts: test, animal, compared_with, published_m, predicted {low, central,
    high} (m, or None), error_pct (central against the published value), inside_low_high,
    f_used, ran (bool), sentence, source.
    """
    from leapsim import reference

    table = measure.load_segment_table() if table is None else table
    rows = load_published() if rows is None else rows
    by_taxon = {m["taxon"]: m for m in measured_estimates(c, table, rows)}
    w = work_range(rows)
    out = []
    seg = experiments._measured(table)
    for taxon, group in TAXON_GROUP.items():
        targets = _used(rows, f"validation_target:{group}")
        if not targets or taxon not in by_taxon:
            continue
        m, r = by_taxon[taxon], seg.loc[taxon]
        est = m["estimate"]
        for t in targets:
            pub = _number(t)
            rise = est["rise_m"]
            err = _pct(rise["central"], pub)
            inside = bool(rise["low"] <= pub <= rise["high"])
            out.append(dict(
                test="vertical jump", animal=m["animal"], species=m["species"], compared_with=t["id"],
                published_m=pub, predicted=dict(rise), error_pct=err, inside_low_high=inside,
                f_used=dict(low=est["f"]["low"], central=est["f"]["central"], high=est["f"]["high"]), ran=True,
                source=_source(t),
                sentence=f"{m['species']} ({m['animal']} leg, f = {est['f']['central']:g}): predicted straight-up "
                         f"rise {rise['central']:.2f} m (range {rise['low']:.2f} to {rise['high']:.2f} m) against "
                         f"the published {pub:.2f} m ({t['species']}; {t['id']}). The central value is "
                         f"{abs(err):.0f} % {'too low' if err < 0 else 'too high'}; the published jump is "
                         f"{'inside' if inside else 'OUTSIDE'} the low-high range."))
            for alt in _used(rows, f"f_alt:{group}"):
                f_alt = _number(alt)
                alt_rise = {level: solve(float(r["L1_m"]), float(r["L2_m"]), float(r["L3_m"]), float(r["mass_kg"]),
                                         c, f_alt, w[level])["max_vertical_rise_m"] for level in LEVELS}
                err = _pct(alt_rise["central"], pub)
                inside = bool(alt_rise["low"] <= pub <= alt_rise["high"])
                out.append(dict(
                    test="vertical jump, second published muscle fraction", animal=m["animal"], species=m["species"],
                    compared_with=t["id"], published_m=pub, predicted=alt_rise, error_pct=err, inside_low_high=inside,
                    f_used=dict(low=f_alt, central=f_alt, high=f_alt), ran=True, source=_source(alt),
                    sentence=f"With the other published muscle fraction ({alt['species']}, f = {f_alt:g}, row "
                             f"{alt['id']}): predicted rise {alt_rise['central']:.2f} m (range "
                             f"{alt_rise['low']:.2f} to {alt_rise['high']:.2f} m) against {pub:.2f} m: "
                             f"{abs(err):.0f} % {'too low' if err < 0 else 'too high'}, "
                             f"{'inside' if inside else 'OUTSIDE'} the range. The two published fractions disagree "
                             "about fourfold and the reason is not settled, so both runs are shown."))
    for t in [r for r in rows if any(u.startswith("validation_not_run:") for u in r["uses"])]:
        out.append(dict(
            test="not run", animal="", species=t["species"], compared_with=t["id"], published_m=_number(t),
            predicted=None, error_pct=None, inside_low_high=None, f_used=None, ran=False, source=_source(t),
            sentence=f"{t['species']}, published {t['value']} {t['units']}: NOT RUN. {t['sample_condition']}"))
    ref_taxon = reference.REFERENCE_TAXON
    if ref_taxon in by_taxon and by_taxon[ref_taxon]["estimate"]["status"] == "ok":
        m, pub = by_taxon[ref_taxon], reference.published_range_m()
        rng = m["estimate"]["range_m"]
        central_inside = bool(pub["min_m"] <= rng["central"] <= pub["max_m"])
        top_inside = bool(rng["low"] <= pub["max_m"] <= rng["high"])
        out.append(dict(
            test="lab task distances (not maxima)", animal=m["animal"], species=m["species"],
            compared_with="results/published_leaps.csv", published_m=pub["max_m"], predicted=dict(rng),
            error_pct=_pct(rng["central"], pub["max_m"]), inside_low_high=top_inside, f_used=None, ran=True,
            source=dict(id="published_leaps LCAT", species=pub["refers_to"], value=f"{pub['min_m']:g}-{pub['max_m']:g}",
                        units="m", quote=pub["quote"], citation=pub["source"], url=pub["url"], confidence=""),
            sentence=f"{m['species']} ({m['animal']}): estimated standing leap {rng['central']:.2f} m (range "
                     f"{rng['low']:.2f} to {rng['high']:.2f} m). Published lab RUNNING jumps "
                     f"({pub['refers_to'].replace('FLAG: ', '')}) covered {pub['min_m']:g} to {pub['max_m']:g} m; "
                     "these are task distances, not maxima, and a run-up adds energy this standing-leap model "
                     f"does not have. The central estimate is {'inside' if central_inside else 'outside'} that "
                     f"range; the longest lab jump ({pub['max_m']:g} m) is "
                     + ("longer than the central estimate, so the central value is not an upper limit on what "
                        "these animals do, and it is " if pub["max_m"] > rng["central"] else "")
                     + f"{'inside' if top_inside else 'OUTSIDE'} the low-high range."))
    for t in _used(rows, "no_value:lemur_leap"):
        out.append(dict(
            test="observed maximum", animal="", species=t["species"], compared_with=t["id"], published_m=None,
            predicted=None, error_pct=None, inside_low_high=None, f_used=None, ran=False, source=_source(t),
            sentence=f"{t['species']}: no measured maximum leap was found in anything that could be opened, so the "
                     "estimate for this species has no direct check."))
    return out


def validation_line(results):
    """One plain line for the screen: how the formula did on the bushbaby."""
    main = [v for v in results if v["test"] == "vertical jump"]
    if not main:
        return "Validation: no published jump could be compared."
    parts = [f"{abs(v['error_pct']):.0f} % {'too low' if v['error_pct'] < 0 else 'too high'} against the published "
             f"{v['published_m']:.2f} m" for v in main]
    v = main[0]
    inside = all(x["inside_low_high"] for x in main)
    return (f"Check on the bushbaby (not a fit): the same formula predicts a {v['predicted']['central']:.2f} m "
            f"straight-up jump, " + " and ".join(parts) + f"; the low-high range ({v['predicted']['low']:.2f} to "
            f"{v['predicted']['high']:.2f} m) " + ("contains" if inside else "does NOT contain")
            + (" them." if len(main) > 1 else " it.")
            + (" So the central value is more likely too low than too high." if all(x["error_pct"] < 0 for x in main)
               else ""))


def sensitivity(c=takeoff.C_CROUCH, table=None, rows=None):
    """One-at-a-time changes around the central estimate of the reference lemur.

    Returns {animal, central (solve dict), rows: [{parameter, value, label, max_range_m,
    max_vertical_rise_m, change_pct}], most (parameter with the widest spread), spread_pct}.
    """
    from leapsim import reference

    rows = load_published() if rows is None else rows
    a = reference.reference_animal(table)
    seg = (a["L1_m"], a["L2_m"], a["L3_m"], a["mass_kg"])
    f, w = fraction_range(TAXON_GROUP[a["taxon"]], rows), work_range(rows)
    central = solve(*seg, c, f["central"], w["central"])
    out = []

    def add(parameter, value, label, s, range_m=None):
        rng = s["max_range_m"] if range_m is None else range_m
        out.append(dict(parameter=parameter, value=value, label=label, max_range_m=rng,
                        max_vertical_rise_m=s["max_vertical_rise_m"],
                        change_pct=_pct(rng, central["max_range_m"])))

    f_values = {_number(r): r for r in _used(rows, "f_pool")}
    f_values.update({_number(r): r for r in rows if any(u.startswith("f_high:") for u in r["uses"])})
    for value in sorted(f_values):
        r = f_values[value]
        add("muscle fraction f", value, f"{value:g} ({r['species'].split(' (')[0]}, {r['id']})",
            solve(*seg, c, value, w["central"]))
    w_values = {}
    for r in _used(rows, "w_context"):
        w_values.setdefault(_number(r), r)
    for value in sorted(w_values):
        r = w_values[value]
        add("muscle work w", value, f"{value:g} J/kg ({r['species'].split(' (')[0]}, {r['id']})",
            solve(*seg, c, f["central"], value))
    for value in SENSITIVITY_C:
        add("crouch fraction c", value, f"{value:.2f} (assumption)", solve(*seg, value, f["central"], w["central"]))
    d, E = central["d_m"], central["energy_J"]
    for deg in SENSITIVITY_ANGLES_DEG:
        theta = math.radians(deg)
        v = takeoff_speed_energy(E, a["mass_kg"], d, theta)
        add("take-off angle", deg, f"{deg:g} degrees (best is {central['best_angle_deg']:.1f})", central,
            flight.leap_range_m(v, theta, 0.0))
    spread = {}
    for r in out:
        spread.setdefault(r["parameter"], []).append(r["max_range_m"])
    spread_pct = {p: 100.0 * (max(v) - min(v)) / central["max_range_m"] for p, v in spread.items()}
    return dict(animal=a["name"], central=central, rows=out, spread_pct=spread_pct,
                most=max(spread_pct, key=spread_pct.get))


def summary(c=takeoff.C_CROUCH, table=None, rows=None):
    """What the page and the write-up show: the measured animals, the validation, the rule, the sources."""
    rows = load_published() if rows is None else rows
    results = validation(c, table, rows)
    return dict(
        c=c, key=KEY, label=LABEL, short=SHORT, rule=RANGE_RULE, note=ESTIMATE_NOTE, elastic=ELASTIC_NOTE,
        file=PUBLISHED_FILE, animals=measured_estimates(c, table, rows), validation=results,
        validation_line=validation_line(results), groups=dict(GROUPS),
        muscle_fraction_range=list(MUSCLE_FRACTION_RANGE),
        n_published_rows=len(rows))


# =============================================================================================
# files
# =============================================================================================
def results_frame(c=takeoff.C_CROUCH, table=None, rows=None):
    """results/maxleap.csv as a DataFrame: estimates (3 levels per animal), validation, sensitivity."""
    import pandas as pd

    rows = load_published() if rows is None else rows
    lines = []
    for m in measured_estimates(c, table, rows):
        est = m["estimate"]
        base = dict(kind="estimate", animal=m["animal"], species=m["species"], taxon_group=est["taxon_group"],
                    status=est["status"], c=c, mass_kg=m["mass_kg"], L_m=m["L_m"], f_source=est["f"]["kind"])
        if est["status"] != "ok":
            lines.append(dict(base, note=est["reason"]))
            continue
        for level in LEVELS:
            s = est[level]
            lines.append(dict(
                base, level=level, d_m=s["d_m"], muscle_fraction_f=s["f"], muscle_work_w_J_per_kg=s["w"],
                energy_J=s["energy_J"], implied_mean_force_k=s["k"], best_angle_deg=s["best_angle_deg"],
                takeoff_speed_ms=s["takeoff_speed_ms"], max_range_m=s["max_range_m"],
                max_vertical_rise_m=s["max_vertical_rise_m"], pushoff_time_s=s["pushoff_time_s"],
                mean_power_W_per_kg_muscle=s["mean_power_W_per_kg_muscle"],
                note=est["flags"][0] if level == "central" else ""))
    for v in validation(c, table, rows):
        base = dict(kind="validation", animal=v["animal"], species=v["species"], c=c, compared_with=v["compared_with"],
                    published_value_m=v["published_m"], status="ran" if v["ran"] else "not run")
        if v["predicted"] is None:
            lines.append(dict(base, note=v["sentence"]))
            continue
        vertical = v["test"].startswith("vertical")
        for level in LEVELS:
            line = dict(base, level=level, note=v["sentence"] if level == "central" else "",
                        muscle_fraction_f=None if v["f_used"] is None else v["f_used"][level])
            line["max_vertical_rise_m" if vertical else "max_range_m"] = v["predicted"][level]
            if level == "central":
                line.update(error_pct=v["error_pct"], inside_low_high=v["inside_low_high"])
            lines.append(line)
    sens = sensitivity(c, table, rows)
    for r in sens["rows"]:
        lines.append(dict(kind="sensitivity", animal=sens["animal"], c=c, level=r["parameter"],
                          max_range_m=r["max_range_m"], max_vertical_rise_m=r["max_vertical_rise_m"],
                          error_pct=r["change_pct"], note=f"{r['parameter']} = {r['label']}; error_pct is the change "
                                                          "of the leap distance from the central estimate"))
    return pd.DataFrame(lines, columns=CSV_COLUMNS)


def _cite(src):
    return f"{src['citation']}. {src['url']}".strip()


def report_markdown(c=takeoff.C_CROUCH, table=None, rows=None):
    """results/maxleap.md: the estimate in plain language. Every number is computed here from the files."""
    rows = load_published() if rows is None else rows
    info, sens = summary(c, table, rows), sensitivity(c, table, rows)
    w = work_range(rows)
    by_id = {r["id"]: r for r in rows}
    lines = [
        "# How far can a ring-tailed lemur leap at most? (Model C, energy budget)",
        "",
        "Written by `python -m leapsim.run_all` (leapsim.maxleap). Numbers: `results/maxleap.csv`. Published inputs, "
        f"each with its quote and URL: `{PUBLISHED_FILE}` ({len(rows)} rows).",
        "",
        "## The estimate",
        "",
    ]
    for m in info["animals"]:
        est = m["estimate"]
        if est["status"] != "ok":
            lines.append(f"- **{m['species']} ({m['animal']})**: no estimate. {est['reason']}")
            continue
        r, h, s = est["range_m"], est["rise_m"], est["central"]
        lines.append(
            f"- **{m['species']} ({m['animal']}, {m['mass_kg']:g} kg, leg {m['L_m'] * 1000:.0f} mm)**: standing leap "
            f"of about **{r['central']:.1f} m** (low {r['low']:.2f} m, central {r['central']:.2f} m, high "
            f"{r['high']:.2f} m); straight up about {h['central']:.1f} m (low {h['low']:.2f}, central "
            f"{h['central']:.2f}, high {h['high']:.2f} m). Central inputs: f = {s['f']:g}, w = {s['w']:g} J/kg, "
            f"take-off {s['takeoff_speed_ms']:.2f} m/s at {s['best_angle_deg']:.1f} degrees. {est['flags'][0]}")
    lines += [
        "",
        "These are estimates, not measurements. One animal per species; leg lengths from AI-placed landmarks that "
        "no human has checked.",
        "",
        "## Method",
        "",
        "- Energy for one leap: E = w x f x m. m is body mass, f the mass of the hind-limb muscles that power the "
        "leap as a fraction of body mass, w the most work a kg of vertebrate muscle delivers in one contraction.",
        "- Energy balance at take-off: 0.5 m v^2 = E - m g d sin(angle), with the push-off distance d = L (1 - c) "
        f"and c = {c:.2f} (an ASSUMPTION). The flight is the same drag-free arc as in the rest of the project, and "
        "the take-off angle is the one that gives the longest leap (found numerically).",
        f"- {ESTIMATE_NOTE}",
        f"- {ELASTIC_NOTE}",
        f"- {RANGE_RULE}",
        f"- Muscle work w: low {w['low']:g} J/kg ({w['sources']['low']['species']}), central {w['central']:g} J/kg "
        f"and high {w['high']:g} J/kg ({w['sources']['high']['species']}; per kg of all hind-limb muscle, and per "
        "kg of the muscle that can power the jump). A bonobo study reports more "
        f"({by_id['w_bonobo']['value']} J/kg), so the high value is not a hard ceiling; it is in the sensitivity "
        "table only."
        if "w_bonobo" in by_id else "",
        "- Muscle fraction f: a species' own published value where one exists. None exists for the ring-tailed "
        "lemur or any lemurid, so its f is BORROWED (see the flag on its line above). For lorises no defensible "
        "value exists, so no estimate is made.",
        "",
        "## Validation (a check, not a calibration)",
        "",
        "The same formula is applied to the bushbaby with the bushbaby's own published muscle fraction, and "
        "compared with published jumps. Nothing was adjusted afterwards.",
        "",
    ]
    lines += [f"- {v['sentence']}" for v in info["validation"]]
    main = [v for v in info["validation"] if v["test"] == "vertical jump"]
    if main:
        est = next(m["estimate"] for m in info["animals"] if m["animal"] == main[0]["animal"])
        s = est["central"]
        ceiling = solve_rise_only(s["d_m"], est["f"]["central"], w["high"])
        lines += [
            "",
            f"What this means: with the tabulated f = {est['f']['central']:g}, even the highest muscle work "
            f"({w['high']:g} J/kg) gives a rise of {ceiling:.2f} m. The formula reaches the published jumps only if "
            "the bushbaby's leaping muscle is a larger share of its body than the tabulated value (the literature "
            f"range goes to {est['f']['high']:g}) or its muscle delivers more than {w['high']:g} J/kg. So the "
            "central value of this model tends to be too LOW for a specialised leaper, and the upper half of the "
            "range should be taken seriously. " + info["validation_line"],
        ]
    lines += ["", "## Plausibility of the lemur's central leap", ""]
    ref = next((m for m in info["animals"] if m["estimate"]["status"] == "ok"
                and m["animal"] == sens["animal"]), None)
    if ref:
        lines += [f"- {ch['text']}" for ch in ref["estimate"]["checks"]]
    lines += [
        "",
        f"## What changes the estimate most ({sens['animal']}, one input at a time)",
        "",
        f"Central: {sens['central']['max_range_m']:.2f} m leap, {sens['central']['max_vertical_rise_m']:.2f} m "
        "straight up.",
        "",
        "| Input | Value | Leap (m) | Straight up (m) | Change of the leap |",
        "|---|---|---|---|---|",
    ]
    for r in sens["rows"]:
        lines.append(f"| {r['parameter']} | {r['label']} | {r['max_range_m']:.2f} | {r['max_vertical_rise_m']:.2f} | "
                     f"{r['change_pct']:+.0f} % |")
    order = sorted(sens["spread_pct"], key=sens["spread_pct"].get, reverse=True)
    lines += [
        "",
        "Spread of the leap across the values shown, as a share of the central leap: "
        + "; ".join(f"{p} {sens['spread_pct'][p]:.0f} %" for p in order) + f". The estimate depends most on "
        f"**{sens['most']}**. For the take-off angle rows the straight-up column does not change.",
        "",
        "## Limits",
        "",
        "- No muscle was measured in this project. f and w come from other animals and other laboratories.",
        "- The lemur's muscle fraction is borrowed; a real value for Lemur catta would narrow the range more than "
        "anything else.",
        "- A standing leap on level ground: no run-up, no height drop, no branch spring, no drag. Wild leaps "
        "between trees often lose height, which lengthens them.",
        "- One animal per species; landmarks placed by an AI model, not checked by a human; c is assumed.",
        "",
        "## Sources used in the numbers",
        "",
    ]
    used = [r for r in rows if r["exact_quote"] and "context" not in r["uses"]]
    seen = []
    for r in used:
        text = _cite(_source(r))
        if text not in seen:
            seen.append(text)
            lines.append(f"- {text}")
    lines.append("")
    return "\n".join(line for line in lines if line is not None)


def solve_rise_only(d, f, w):
    """Straight-up rise in m after take-off for push-off distance d: f w / g - d (0 if not positive)."""
    return takeoff.vertical_rise_m(takeoff_speed_energy(energy_available(1.0, f, w), 1.0, d, math.pi / 2))


def write_results(out_dir=None, c=takeoff.C_CROUCH, table=None, rows=None):
    """Write maxleap.csv and maxleap.md into out_dir (default results/); return both paths."""
    out_dir = experiments.RESULTS_DIR if out_dir is None else Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = load_published() if rows is None else rows
    csv_path, md_path = out_dir / CSV_NAME, out_dir / MD_NAME
    results_frame(c, table, rows).to_csv(csv_path, index=False, lineterminator="\n")
    md_path.write_text(report_markdown(c, table, rows), encoding="utf-8")
    return csv_path, md_path
