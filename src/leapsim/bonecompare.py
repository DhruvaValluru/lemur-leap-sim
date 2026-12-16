"""Same muscle, different bones (SPEC M10).

The question: if every animal had the SAME muscle, how much of the difference in leaping
would come from the BONES alone?

Every animal gets identical muscle inputs, read from results/published_muscle.csv:
  f  leg-muscle mass / body mass: the central value of the pooled published fractions
     (the median of the rows used for f_pool, the rule Model C uses for a borrowed fraction)
  w  muscle work per kg of muscle, J/kg (rows w_low, w_central, w_high)
  p  most power a kg of muscle gives directly, W/kg (row used for check_power_limit)
  k  peak take-off force in body weights (row used for check_force_peak), used as a MEAN
     push force: an ASSUMPTION, a mean is below its peak
A row gives p and k as a low and a high value only; the central value is their midpoint.

Three limits on the same push over the distance d = L (1 - c):
  energy  0.5 m v^2 = w f m - m g d sin(theta)                 (Model C, leapsim.maxleap)
  power   m v dv/dx = P / v - m g sin(theta), P = p f m        (constant power, integrated numerically)
  force   v^2 = 2 g d (k - sin(theta))                         (takeoff.takeoff_speed)
The leap is the SMALLEST of the limits that are available, and the one that gives it is
reported as the binding limit. Nothing is fitted to any jump.

What the bones do here: only the total leg length L enters, through d. The proportions
L1 : L2 : L3 are reported but do not change any number (no joint moment arms are modelled).
Body mass cancels: muscle is a fixed share of it, so the same leg gives the same leap at
any mass; only the joules, watts and newtons change.

Units: m, kg, s, J, W, N, rad (degrees where a name ends in _deg); k in body weights.
"""

import functools
import math
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

from leapsim import G, experiments, flight, maxleap, measure, reference, takeoff

CSV_NAME = "bone_comparison.csv"
PNG_NAME = "bone_comparison.png"
MD_NAME = "bone_comparison.md"
TITLE = "Same muscle, different bones"
LIMITS = ("energy", "power", "force")
LIMIT_LABELS = {"energy": "energy limit", "power": "power limit", "force": "force limit"}
LEVELS = maxleap.LEVELS
SWEEP_SCALES = tuple(round(0.5 + 0.1 * i, 1) for i in range(16))     # 0.5x to 2.0x of the leg length
START_SPEED_REL = 1e-3      # start speed of the power integration, as a share of (3 P d / m)^(1/3)
CONVERGENCE_REL = 1e-6      # the answer may not move by more than this when the start speed is 100x smaller
NO_POWER_MESSAGE = (
    "Power limit left out: " + maxleap.PUBLISHED_FILE + " has no row with a published maximum muscle power in "
    "W per kg of muscle, and none is invented."
)
NO_FORCE_MESSAGE = (
    "Force limit left out: " + maxleap.PUBLISHED_FILE + " has no row with a published peak take-off force in "
    "body weights, and none is invented."
)
CSV_COLUMNS = (
    ["kind", "animal", "species", "level", "c", "mass_kg", "L_m", "L1_share", "L2_share", "L3_share",
     "rel_leg_length_m_per_kg13", "d_m", "muscle_fraction_f", "muscle_work_w_J_per_kg",
     "muscle_power_p_W_per_kg", "force_k_body_weights"]
    + [f"{limit}_{col}" for limit in LIMITS for col in
       ("takeoff_speed_ms", "best_angle_deg", "range_m", "rise_m", "mean_force_body_weights",
        "mean_power_W_per_kg_muscle")]
    + ["leap_m", "rise_m", "binding_limit", "leap_vs_longest_leg_pct"]
)


# =============================================================================================
# the shared muscle (published values only)
# =============================================================================================
def _low_high(row):
    lo, hi = maxleap._number(row), maxleap._number(row, "model_value_high")
    if not lo <= hi:
        raise ValueError(f"{maxleap.PUBLISHED_FILE}: row {row['id']} has model_value above model_value_high")
    return dict(low=lo, central=0.5 * (lo + hi), high=hi, source_id=row["id"], quote=row["exact_quote"],
                citation=row["citation"], units=row["units"], secondary="not opened" in row["sample_condition"])


def shared_muscle(rows=None):
    """The one muscle every animal gets. JSON-able dict, all numbers from the published file.

    Keys: f {central, low, high, source_ids, rule}, w {low, central, high, source_ids},
    p (None or {low, central, high, source_id, ...}; W per kg muscle), k (None or the same; body
    weights), available (the limits that can be computed), messages (why a limit is missing),
    file.
    """
    rows = maxleap.load_published() if rows is None else rows
    pool = maxleap.fraction_range(maxleap.DEFAULT_GROUP, rows)
    work = maxleap.work_range(rows)
    out = dict(
        file=maxleap.PUBLISHED_FILE,
        f=dict(central=pool["central"], low=pool["low"], high=pool["high"],
               source_ids=[s["id"] for s in pool["sources"]],
               rule="median of the published fractions of the rows used for f_pool"),
        w=dict({level: work[level] for level in LEVELS},
               source_ids=[work["sources"][level]["id"] for level in LEVELS]),
        p=None, k=None, messages=[])
    power = [r for r in maxleap._used(rows, "check_power_limit")
             if "W/kg" in r["model_units"] and "muscle" in r["units"]]
    if power:
        out["p"] = _low_high(power[0])
    else:
        out["messages"].append(NO_POWER_MESSAGE)
    force = [r for r in maxleap._used(rows, "check_force_peak") if "body weight" in r["model_units"]]
    if force:
        out["k"] = _low_high(force[0])
    else:
        out["messages"].append(NO_FORCE_MESSAGE)
    out["available"] = [limit for limit in LIMITS if limit == "energy" or out[{"power": "p", "force": "k"}[limit]]]
    return out


# =============================================================================================
# the power limit: m v dv/dx = P/v - m g sin(theta)
# =============================================================================================
def _integrate_power(d, q, sines, start_rel, g):
    """Speeds (m/s) at x = d for each sin(theta) in sines. q = P / m in W per kg of BODY mass.

    The equation m v dv/dx = P/v - m g sin(theta) is integrated in the variable y = v^3, where it
    is regular at the start: dy/dx = 3 q - 3 g sin(theta) y^(1/3). Start: speed start_rel x
    (3 q d)^(1/3) at x = 0.
    """
    a = g * np.asarray(sines, dtype=float)
    y0 = np.full(a.shape, (start_rel ** 3) * 3.0 * q * d)

    def rhs(_x, y):
        return 3.0 * q - 3.0 * a * np.cbrt(np.maximum(y, 0.0))

    sol = solve_ivp(rhs, (0.0, d), y0, method="RK45", rtol=1e-10, atol=1e-14 * 3.0 * q * d)
    if not sol.success:
        raise RuntimeError(f"power-limited push: the integration failed ({sol.message})")
    return np.cbrt(sol.y[:, -1])


def power_takeoff_speed(d, q, theta, g=G):
    """Take-off speed in m/s of a push at constant power over the distance d (m).

    q: power per kg of BODY mass, W/kg (= p x f). theta: take-off angle, rad. g: gravity, m/s^2
    (0 switches gravity off: then v^3 = 3 q d exactly). The integration starts from a small
    positive speed and is repeated with a 100 times smaller one; RuntimeError if the two answers
    differ by more than CONVERGENCE_REL.
    """
    if not d > 0:
        raise ValueError(f"pushoff distance d must be > 0 m, got {d}")
    if not q > 0:
        raise ValueError(f"power per kg of body mass must be > 0 W/kg, got {q}")
    s = [math.sin(theta)]
    v = float(_integrate_power(d, q, s, START_SPEED_REL, g)[0])
    v_fine = float(_integrate_power(d, q, s, START_SPEED_REL / 100.0, g)[0])
    if abs(v - v_fine) > CONVERGENCE_REL * v_fine:
        raise RuntimeError(f"power-limited push did not converge: {v} against {v_fine} m/s")
    return v_fine


@functools.lru_cache(maxsize=4096)
def _power_best(d, q):
    """(best angle rad, take-off speed m/s, range m, straight-up speed m/s) of the power-limited push.

    The range is searched on a 1 degree grid (one integration for all angles at once) and the
    best angle refined with a parabola through the three highest points.
    """
    degrees = np.arange(0.0, 91.0)
    thetas = np.radians(degrees)
    speeds = _integrate_power(d, q, np.sin(thetas), START_SPEED_REL, G)
    ranges = np.array([flight.leap_range_m(float(v), float(t), 0.0) for v, t in zip(speeds, thetas)])
    i = int(np.clip(np.argmax(ranges), 1, len(ranges) - 2))
    r0, r1, r2 = ranges[i - 1], ranges[i], ranges[i + 1]
    bend = r0 - 2.0 * r1 + r2
    theta = float(thetas[i] + (0.5 * (r0 - r2) / bend if bend < 0 else 0.0) * math.radians(1.0))
    v = power_takeoff_speed(d, q, theta)        # the convergence check runs here, at the angle that is used
    return theta, v, flight.leap_range_m(v, theta, 0.0), float(speeds[-1])     # speeds[-1]: straight up


# =============================================================================================
# the three limits for one leg
# =============================================================================================
def _limit(v, theta, range_m, v_up, k_mean, power):
    return dict(takeoff_speed_ms=v, best_angle_deg=math.degrees(theta), max_range_m=range_m,
                max_vertical_rise_m=takeoff.vertical_rise_m(v_up), implied_force_k=k_mean,
                implied_power_W_per_kg_muscle=power)


def limits(L1, L2, L3, mass_kg, muscle=None, c=takeoff.C_CROUCH, level="central"):
    """The energy, power and force limit of one leg with the shared muscle, and the smallest.

    L1, L2, L3 in m, mass_kg in kg, muscle = shared_muscle(...), c the crouch fraction
    (ASSUMPTION), level one of low / central / high (which w, p and k; f is always the central one).
    Returns {L_m, d_m, mass_kg, rel_leg_length, proportions [L1/L, L2/L, L3/L], level, f, w, p, k,
    limits: {energy | power | force: {takeoff_speed_ms, best_angle_deg, max_range_m,
    max_vertical_rise_m, implied_force_k (mean push force, body weights),
    implied_power_W_per_kg_muscle (mean over the push)} or None if not available},
    leap_m, rise_m (smallest of the limits), binding (its name), binding_label,
    energy_J, power_W, force_N (what the shared muscle gives this body mass)}.
    """
    muscle = shared_muscle() if muscle is None else muscle
    if not mass_kg > 0:
        raise ValueError(f"mass must be > 0 kg, got {mass_kg}")
    d = takeoff.pushoff_distance_m(L1, L2, L3, c)
    L = L1 + L2 + L3
    f, w = muscle["f"]["central"], muscle["w"][level]
    p = muscle["p"][level] if muscle["p"] else None
    k = muscle["k"][level] if muscle["k"] else None
    found = dict.fromkeys(LIMITS)

    e = maxleap.solve(L1, L2, L3, mass_kg, c, f, w)
    found["energy"] = dict(
        takeoff_speed_ms=e["takeoff_speed_ms"], best_angle_deg=e["best_angle_deg"], max_range_m=e["max_range_m"],
        max_vertical_rise_m=e["max_vertical_rise_m"], implied_force_k=e["k"],
        implied_power_W_per_kg_muscle=e["mean_power_W_per_kg_muscle"])
    if p is not None:
        q = p * f                                                  # W per kg of body mass
        theta, v, rng, v_up = _power_best(float(d), float(q))
        found["power"] = _limit(v, theta, rng, v_up, (0.5 * v * v + G * d * math.sin(theta)) / (G * d), p)
    if k is not None:
        theta, rng = flight.best_angle(d, k)
        v = takeoff.takeoff_speed(d, k, theta)
        v_up = takeoff.takeoff_speed(d, k, math.pi / 2) if k > 1 else 0.0
        # constant force: the push lasts 2 d / v and does the work m g d k
        found["force"] = _limit(v, theta, rng, v_up, k, G * k * v / (2.0 * f))
    have = [name for name in LIMITS if found[name] is not None]
    binding = min(have, key=lambda name: found[name]["max_range_m"])
    return dict(
        L_m=L, d_m=d, mass_kg=mass_kg, rel_leg_length=L / mass_kg ** (1.0 / 3.0),
        proportions=[L1 / L, L2 / L, L3 / L], level=level, f=f, w=w, p=p, k=k, limits=found,
        leap_m=found[binding]["max_range_m"], rise_m=min(found[name]["max_vertical_rise_m"] for name in have),
        binding=binding, binding_label=LIMIT_LABELS[binding],
        energy_J=w * f * mass_kg, power_W=None if p is None else p * f * mass_kg,
        force_N=None if k is None else k * mass_kg * G)


def compact(lim):
    """The few values a table line and a bar group show (leaps in m, 4 decimals)."""
    def m(name):
        return None if lim["limits"][name] is None else round(lim["limits"][name]["max_range_m"], 4)

    return dict(mass_kg=lim["mass_kg"], L_m=lim["L_m"], rel_leg_length=round(lim["rel_leg_length"], 4),
                energy_m=m("energy"), power_m=m("power"), force_m=m("force"), leap_m=round(lim["leap_m"], 4),
                binding=lim["binding"], energy_J=round(lim["energy_J"], 3))


def common_mass_kg(table=None):
    """The one body mass of the 'same body mass' view: the measured reference lemur's, kg."""
    return reference.reference_animal(table)["mass_kg"]


def row_compact(L1, L2, L3, mass_kg, c=takeoff.C_CROUCH, muscle=None, common_kg=None):
    """{real, common}: compact(limits(...)) at the animal's own mass and at the common mass."""
    muscle = shared_muscle() if muscle is None else muscle
    common_kg = common_mass_kg() if common_kg is None else common_kg
    return dict(real=compact(limits(L1, L2, L3, mass_kg, muscle, c)),
                common=compact(limits(L1, L2, L3, common_kg, muscle, c)))


# =============================================================================================
# the measured animals, the sweep and the differences
# =============================================================================================
def compare(table=None, c=takeoff.C_CROUCH, rows=None, levels=LEVELS):
    """The measured animals with the shared muscle.

    Returns {c, muscle, common_mass_kg, animals: [{animal, taxon, species, mass_kg, L1_m, L2_m, L3_m,
    L_m, proportions, real: {level: limits}, common: {level: limits}}], sweep: [{scale, L_m,
    limits(...) keys}] (leg length 0.5x to 2x of the reference lemur's, same proportions and
    mass), differences (see _differences)}.
    """
    table = measure.load_segment_table() if table is None else table
    muscle = shared_muscle(rows)
    common_kg = common_mass_kg(table)
    animals = []
    for r in measure.ok_segment_rows(table).to_dict("records"):
        seg = (float(r["L1_m"]), float(r["L2_m"]), float(r["L3_m"]))
        mass = float(r["mass_kg"])
        animals.append(dict(
            animal=f"{r['taxon']}_{r['dlc_id']}", taxon=r["taxon"], species=experiments.SPECIES[r["taxon"]][0],
            mass_kg=mass, L1_m=seg[0], L2_m=seg[1], L3_m=seg[2], L_m=sum(seg),
            proportions=[x / sum(seg) for x in seg],
            real={level: limits(*seg, mass, muscle, c, level) for level in levels},
            common={level: limits(*seg, common_kg, muscle, c, level) for level in levels}))
    ref = reference.reference_animal(table)
    sweep = []
    for scale in SWEEP_SCALES:
        lim = limits(ref["L1_m"] * scale, ref["L2_m"] * scale, ref["L3_m"] * scale, common_kg, muscle, c)
        sweep.append(dict(lim, scale=scale))
    return dict(c=c, muscle=muscle, common_mass_kg=common_kg, reference=ref["name"], animals=animals, sweep=sweep,
                differences=_differences(animals, muscle, levels))


def _differences(animals, muscle, levels=LEVELS):
    """How far apart the animals are, in per cent, with the central shared muscle.

    Returns {longest (animal with the longest leg), leap_pct {animal: leap against the longest
    leg's leap, %}, by_limit_pct {limit: {animal: %}}, leap_spread_pct and limit_spread_pct
    ((max - min) / max, %), leg_pct {animal: leg length against the longest, %},
    mass_changes_leap (bool: does the common mass give a different leap anywhere)}.
    """
    longest = max(animals, key=lambda a: a["L_m"])

    def pct(value, base):
        return 100.0 * (value - base) / base

    def spread(values):
        return 100.0 * (max(values) - min(values)) / max(values)

    central = {a["animal"]: a["common"]["central"] for a in animals}
    base = central[longest["animal"]]
    by_limit = {limit: {name: pct(lim["limits"][limit]["max_range_m"], base["limits"][limit]["max_range_m"])
                        for name, lim in central.items()} for limit in muscle["available"]}
    return dict(
        longest=longest["animal"],
        leap_pct={name: pct(lim["leap_m"], base["leap_m"]) for name, lim in central.items()},
        leg_pct={a["animal"]: pct(a["L_m"], longest["L_m"]) for a in animals},
        by_limit_pct=by_limit,
        leap_spread_pct=spread([lim["leap_m"] for lim in central.values()]),
        limit_spread_pct={limit: spread([lim["limits"][limit]["max_range_m"] for lim in central.values()])
                          for limit in muscle["available"]},
        mass_changes_leap=any(abs(a["real"][level]["leap_m"] - a["common"][level]["leap_m"]) > 1e-9
                              for a in animals for level in levels))


# =============================================================================================
# words (written here once; the page and the write-up only place them)
# =============================================================================================
def muscle_line(muscle):
    """One sentence: the muscle every animal gets, and where each number is in the file."""
    f, w, p, k = muscle["f"], muscle["w"], muscle["p"], muscle["k"]
    text = (f"Every animal gets the same muscle: leg muscle {f['central']:g} of body mass (the median of the "
            f"{len(f['source_ids'])} published fractions, rows {', '.join(f['source_ids'])}), muscle work "
            f"{w['central']:g} J per kg of muscle (range {w['low']:g} to {w['high']:g}; rows "
            f"{', '.join(dict.fromkeys(w['source_ids']))})")
    if p:
        text += (f", muscle power {p['central']:g} W per kg of muscle (midpoint of the published "
                 f"{p['low']:g} to {p['high']:g}; row {p['source_id']}"
                 + ("; a secondary source: the range as another paper summarises it, the original papers were "
                    "not opened" if p.get("secondary") else "") + ")")
    if k:
        text += (f", and a mean push force of at most {k['central']:g} body weights (midpoint of the published "
                 f"PEAK forces {k['low']:g} to {k['high']:g}; row {k['source_id']})")
    return text + f". All from {muscle['file']}."


def never_leaps_notes():
    """One sentence for each measured taxon whose row in results/published_leaps.csv says, in its
    quote, that the animals are never seen to leap. Words from that file only."""
    out = []
    for row in experiments.PUBLISHED:
        if "never seen to leap" in row.get("quote", ""):
            common = experiments.SPECIES[row["taxon"]][0]
            out.append(
                f"The figure for the {common} leg is what its leg length would allow with the shared muscle, not a "
                f"leap the animal makes: the published source says \"{row['quote']}\" (results/published_leaps.csv, "
                f"row {row['taxon']}).")
    return out


def force_sensitivity(result):
    """What the force limit would be with the OTHER published force figure, which is not used.

    The lab running jumps of results/published_leaps.csv (reference.published_force_limit) give a
    smaller k. Returns None if that sentence is missing, else {k, file, animals: [{animal, species,
    force_m, leap_m, binding, would_bind (bool: this force limit is below the leap)}]}; central
    values at the common mass. Nothing here changes a number of the comparison.
    """
    try:
        pub = reference.published_force_limit()
    except ValueError:
        return None
    out = []
    for a in result["animals"]:
        lim = a["common"]["central"]
        _theta, rng = flight.best_angle(lim["d_m"], pub["k"])
        out.append(dict(animal=a["animal"], species=a["species"], force_m=rng, leap_m=lim["leap_m"],
                        binding=lim["binding"], would_bind=rng < lim["leap_m"]))
    return dict(k=pub["k"], file=pub["file"], animals=out)


def sensitivity_line(result):
    """force_sensitivity as one sentence ('' if there is nothing to say)."""
    sens = force_sensitivity(result)
    if sens is None or not result["muscle"]["k"]:
        return ""
    parts = "; ".join(f"{a['species']} leg {a['force_m']:.2f} m (" + ("below" if a["would_bind"] else "above")
                      + f" its leap of {a['leap_m']:.2f} m)" for a in sens["animals"])
    binds = [a["species"] for a in sens["animals"] if a["would_bind"]]
    return (f"Sensitivity, not used: which limit binds depends on the force figure. The other published force "
            f"figure in this project is {sens['k']:g} body weights, from lab running jumps that were not maximal "
            f"({sens['file']}, notes of the lemur row), so it is left out. With it the force limit would be: {parts}. "
            + (f"The force limit would then set the leap for: {', '.join(binds)}." if binds else
               "The binding limits would not change."))


def assumptions(c, muscle):
    """The assumptions of this comparison, one sentence each. c None: the sentence about c names the
    page's slider instead of a value (the page keeps these sentences while the slider moves)."""
    out = [
        "Identical muscle for every animal is the point of the comparison, not a finding: no muscle was measured "
        "in this project, and real species differ in muscle.",
        (f"c = {c:.2f} is an ASSUMPTION" if c is not None else
         f"The crouch fraction c (the slider on this page, {takeoff.C_CROUCH:.2f} unless moved) is an ASSUMPTION")
        + " (crouched hip-to-toe distance as a fraction of leg length), the same for every animal, so the "
          "push-off distance is the same share of every leg.",
    ]
    if muscle["p"]:
        out.append(
            f"ASSUMPTION: the central muscle power ({muscle['p']['central']:g} W/kg) is the midpoint of the published "
            f"range {muscle['p']['low']:g} to {muscle['p']['high']:g} W/kg; the power is taken as constant through "
            "the push, with no tendon spring. A spring loaded before take-off lets an animal beat this limit "
            "(bushbabies are reported to), so the power limit describes muscle working directly.")
    if muscle["k"]:
        out.append(
            f"ASSUMPTION: the force limit uses a published PEAK force ({muscle['k']['low']:g} to "
            f"{muscle['k']['high']:g} body weights, midpoint {muscle['k']['central']:g}) as the MEAN force of the "
            "push. A mean is below its peak, so this limit is generous.")
    out += [
        "These numbers are not predictions of what the species do, and they do not rank the species. A real "
        "bushbaby leaps far beyond the figure for the bushbaby leg here: it has more leg muscle than the shared "
        "value and is reported to use a tendon spring (results/maxleap.md). The comparison isolates the leg length.",
        *never_leaps_notes(),
        "The headline estimate for the lemur (results/maxleap.md) uses the same muscle fraction and muscle work: it "
        "is the energy limit of the lemur leg in this table. The leap in this section is lower because it adds "
        + ("the power limit with no tendon spring." if muscle["p"] else "the other limits.") + " The two figures "
        "answer different questions and do not contradict each other.",
        "Inherited from Model C (results/maxleap.md): the central muscle work is per kg of ALL hind-limb muscle, "
        "while the pooled muscle fractions count the extensor muscles only (both recorded in "
        + muscle["file"] + ").",
        "ASSUMPTION: the leap is the smallest of the limits, each taken at its own best take-off angle.",
        "Standing leap, level landing, no air drag, no run-up. One animal per species; leg lengths from AI-placed "
        "landmarks that no human has checked. Nothing is fitted to any jump.",
    ] + list(muscle["messages"])
    return out


CAN_SEE = (
    "What the model can see of the bones: the total leg length L (hip to knee + knee to ankle + ankle to the "
    "base of the fourth toe). A longer leg gives a longer push, and a longer push lets the same muscle deliver "
    "its work at a lower force and a lower power."
)
CANNOT_SEE = (
    "What it cannot see: the proportions L1 : L2 : L3 are shown but do not change any number, because no joint "
    "moment arms or muscle attachments are modelled. Neither are bone strength, joint ranges, the foot's lever, "
    "tendons, the tail or the trunk. Relative leg length (L / mass^(1/3)) is shown but does not enter either: "
    "with muscle a fixed share of body mass, body mass cancels out of the leap."
)


def paragraph(result):
    """One plain paragraph: with the same muscle, how different are the leaps, and which limit causes it."""
    animals, diff, muscle = result["animals"], result["differences"], result["muscle"]
    by = {a["animal"]: a for a in animals}
    longest = by[diff["longest"]]
    parts = []
    for a in animals:
        lim = a["common"]["central"]
        text = f"{a['species']} leg ({a['L_m'] * 1000:.0f} mm): {lim['leap_m']:.2f} m, set by the {lim['binding_label']}"
        if a is not longest:
            text += f" ({abs(diff['leap_pct'][a['animal']]):.0f} % {'shorter' if diff['leap_pct'][a['animal']] < 0 else 'longer'})"
        parts.append(text)
    energy = diff["limit_spread_pct"]["energy"]
    text = ("With identical muscle the leaps are: " + "; ".join(parts) + ". The percentages are against the "
            f"longest leg ({longest['species']}). ")
    short = min(animals, key=lambda a: a["L_m"])
    ahead = diff["by_limit_pct"]["energy"][short["animal"]]
    text += (f"On energy alone the bones barely matter: the energy limits differ by only {energy:.0f} %, because "
             "the same share of muscle gives nearly the same take-off speed whatever the leg length"
             + (f" (the shortest leg is even {ahead:.0f} % ahead there, having less far to lift the body during "
                "the push)" if ahead > 0 else "") + ". ")
    others = [limit for limit in muscle["available"] if limit != "energy"]
    if others:
        text += ("The difference comes from the push-off distance: " + " and ".join(
            f"the {LIMIT_LABELS[limit]}s differ by {diff['limit_spread_pct'][limit]:.0f} %" for limit in others)
            + ". A short leg has to deliver the same work over a shorter push, which takes more force and more "
              "power than the muscle has. ")
    text += ("Body mass does not change these leaps: the same leg gives the same distance at its real mass and at "
             f"the common mass ({result['common_mass_kg']:g} kg); only the joules, watts and newtons change."
             if not diff["mass_changes_leap"] else
             "Body mass changes these leaps; see the table.")
    return text


WIRE_ALL_ROWS = 150         # a table of up to this many animals: every row carries its numbers in the answer
WIRE_FIRST_ROWS = 15        # a longer one: the first rows and the chosen one (one answer stays under its size budget)


def page_update(c=takeoff.C_CROUCH, table=None, rows=None):
    """The parts of page_payload that change with c: {c, paragraph, animals}. Sent with every
    analysis; the sentences that do not change stay as the page first loaded them."""
    full = page_payload(c, table, rows)
    return {key: full[key] for key in ("c", "paragraph", "animals")}


def page_payload(c=takeoff.C_CROUCH, table=None, rows=None):
    """What the page shows in the section 'Same muscle, different bones' (central values)."""
    result = compare(table, c, rows, levels=("central",))
    muscle = result["muscle"]
    return dict(
        title=TITLE, c=c, common_mass_kg=result["common_mass_kg"], limits=list(LIMITS),
        available=muscle["available"], limit_labels=dict(LIMIT_LABELS), messages=list(muscle["messages"]),
        muscle=dict(f=muscle["f"]["central"], w=muscle["w"]["central"],
                    p=muscle["p"]["central"] if muscle["p"] else None,
                    k=muscle["k"]["central"] if muscle["k"] else None),
        muscle_line=muscle_line(muscle), paragraph=paragraph(result), assumptions=assumptions(None, muscle),
        can_see=CAN_SEE, cannot_see=CANNOT_SEE,
        mass_note={"real": "Each animal at its own body mass.",
                   "common": f"Every leg on a body of {result['common_mass_kg']:g} kg (the lemur's), so only the bones "
                             "differ. The leaps do not change: body mass cancels when muscle is a fixed share of it."},
        animals=[dict(name=f"{a['species']} ({a['animal']})", animal=a["animal"],
                      proportions=[round(x, 3) for x in a["proportions"]],
                      same_muscle=dict(real=compact(a["real"]["central"]), common=compact(a["common"]["central"])))
                 for a in result["animals"]],
        report="results/" + MD_NAME, file="results/" + CSV_NAME)


# =============================================================================================
# files
# =============================================================================================
def results_frame(result):
    """results/bone_comparison.csv as a DataFrame: animals at their real and at the common mass
    (low, central, high) and the leg-length sweep (central)."""
    import pandas as pd

    diff = result["differences"]

    def line(kind, name, species, lim, pct=None):
        out = dict(
            kind=kind, animal=name, species=species, level=lim["level"], c=result["c"], mass_kg=lim["mass_kg"],
            L_m=lim["L_m"], L1_share=lim["proportions"][0], L2_share=lim["proportions"][1],
            L3_share=lim["proportions"][2], rel_leg_length_m_per_kg13=lim["rel_leg_length"], d_m=lim["d_m"],
            muscle_fraction_f=lim["f"], muscle_work_w_J_per_kg=lim["w"], muscle_power_p_W_per_kg=lim["p"],
            force_k_body_weights=lim["k"], leap_m=lim["leap_m"], rise_m=lim["rise_m"], binding_limit=lim["binding"],
            leap_vs_longest_leg_pct=pct)
        for limit in LIMITS:
            one = lim["limits"][limit]
            if one is None:
                continue
            out.update({
                f"{limit}_takeoff_speed_ms": one["takeoff_speed_ms"], f"{limit}_best_angle_deg": one["best_angle_deg"],
                f"{limit}_range_m": one["max_range_m"], f"{limit}_rise_m": one["max_vertical_rise_m"],
                f"{limit}_mean_force_body_weights": one["implied_force_k"],
                f"{limit}_mean_power_W_per_kg_muscle": one["implied_power_W_per_kg_muscle"]})
        return out

    lines = []
    for kind, key in (("real_mass", "real"), ("common_mass", "common")):
        for a in result["animals"]:
            for level in LEVELS:
                lines.append(line(kind, a["animal"], a["species"], a[key][level],
                                  diff["leap_pct"][a["animal"]] if level == "central" else None))
    for s in result["sweep"]:
        lines.append(line("leg_length_sweep", f"{result['reference']} leg x {s['scale']:g}", "", s))
    return pd.DataFrame(lines, columns=CSV_COLUMNS).round(6)


COLOURS = {"energy": "#4c78a8", "power": "#e17c05", "force": "#54a24b"}


def figure(result, path):
    """results/bone_comparison.png: bars per animal for each limit (the binding one outlined),
    and the leap against the leg length at one body mass."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    muscle, animals = result["muscle"], result["animals"]
    have = muscle["available"]
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    fig.suptitle(f"{TITLE}: identical muscle for every animal (c = {result['c']:.2f}, ASSUMPTION)", fontsize=13)
    width = 0.8 / len(have)
    for j, limit in enumerate(have):
        for i, a in enumerate(animals):
            lim = a["common"]["central"]
            v = lim["limits"][limit]["max_range_m"]
            binds = lim["binding"] == limit
            x = i + (j - (len(have) - 1) / 2) * width
            ax.bar(x, v, width * 0.92, color=COLOURS[limit], edgecolor="black" if binds else "none",
                   linewidth=2.2 if binds else 0, label=LIMIT_LABELS[limit] if i == 0 else None)
            ax.text(x, v, f"{v:.2f}" + ("\nleap" if binds else ""), ha="center", va="bottom", fontsize=8.5)
    ax.set_xticks(range(len(animals)))
    ax.set_xticklabels([f"{a['species']}\n{a['animal']}, leg {a['L_m'] * 1000:.0f} mm" for a in animals], fontsize=9)
    ax.set_ylabel("standing leap distance (m)")
    ax.set_title("Each limit for each leg. Black outline = the smallest, which is the leap.\n"
                 "Central values; the same at the real and at the common body mass.", fontsize=9, color="#444444")
    ax.margins(y=0.18)
    ax.grid(True, axis="y", color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(fontsize=9, loc="upper right")

    xs = [s["L_m"] * 1000 for s in result["sweep"]]
    for limit in have:
        ax2.plot(xs, [s["limits"][limit]["max_range_m"] for s in result["sweep"]], color=COLOURS[limit],
                 linewidth=1.6, label=LIMIT_LABELS[limit])
    ax2.plot(xs, [s["leap_m"] for s in result["sweep"]], color="black", linewidth=2.6, linestyle="--",
             label="leap = smallest limit")
    for a in animals:
        lim = a["common"]["central"]
        ax2.plot([a["L_m"] * 1000], [lim["leap_m"]], "o", color="black", markersize=7)
        ax2.annotate(a["animal"], (a["L_m"] * 1000, lim["leap_m"]), textcoords="offset points", xytext=(6, -12),
                     fontsize=8.5)
    ax2.set_xlabel("total leg length L (mm)")
    ax2.set_ylabel("standing leap distance (m)")
    ax2.set_title(f"Leap against leg length at one body mass ({result['common_mass_kg']:g} kg):\n"
                  f"the {result['reference']} leg scaled 0.5x to 2x, same muscle. Dots: the measured legs.",
                  fontsize=9, color="#444444")
    ax2.grid(True, color="#dddddd", linewidth=0.6)
    ax2.set_axisbelow(True)
    ax2.set_ylim(bottom=0)
    ax2.legend(fontsize=9, loc="lower right")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return Path(path)


def report_markdown(result):
    """results/bone_comparison.md in plain language. Every number is computed from the files."""
    muscle, animals, diff = result["muscle"], result["animals"], result["differences"]
    have = muscle["available"]

    def cell(lim, limit):
        return "left out" if lim["limits"][limit] is None else f"{lim['limits'][limit]['max_range_m']:.2f}"

    lines = [
        f"# {TITLE}",
        "",
        "Written by `python -m leapsim.run_all` (leapsim.bonecompare). Numbers: `results/" + CSV_NAME + "`. Picture: "
        "`results/" + PNG_NAME + "`. Published inputs, each with its quote and URL: `" + muscle["file"] + "`.",
        "",
        "## The question",
        "",
        "If every animal had the same muscle, how much of the difference in leaping would come from the bones alone?",
        "",
        "## The answer",
        "",
        paragraph(result),
        "",
        "## The muscle every animal gets",
        "",
        muscle_line(muscle),
        "",
        "## Method",
        "",
        "Three limits on the same push over the distance d = L (1 - c). The leap is the smallest of them.",
        "",
        "- Energy limit: 0.5 m v^2 = w f m - m g d sin(angle). This is Model C (`results/maxleap.md`) with the "
        "shared f and w.",
    ]
    if muscle["p"]:
        lines.append("- Power limit: the muscle pushes at constant power P = p f m, so m v dv/dx = P / v - m g sin(angle), "
                     "integrated numerically along the push from a small start speed (repeated with a start speed 100 "
                     "times smaller as a convergence check).")
    if muscle["k"]:
        lines.append("- Force limit: the mean push force is at most k body weights, so v^2 = 2 g d (k - sin(angle)).")
    lines += [f"- {m}" for m in muscle["messages"]]
    lines += [
        "- Each limit is taken at the take-off angle that gives it the longest leap, found numerically. The flight is "
        "the same drag-free arc as in the rest of the project.",
        "",
        "## The three animals (central values)",
        "",
        "| Animal | Body mass (kg) | Leg L (mm) | L1 : L2 : L3 (% of L) | L / mass^(1/3) | Energy limit (m) | "
        "Power limit (m) | Force limit (m) | Leap = smallest (m) | Binding limit | Against the longest leg |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for a in animals:
        lim = a["real"]["central"]
        lines.append(
            f"| {a['species']} ({a['animal']}) | {a['mass_kg']:g} | {a['L_m'] * 1000:.1f} | "
            + " : ".join(f"{100 * x:.0f}" for x in a["proportions"]) + f" | {lim['rel_leg_length']:.3f} | "
            f"{cell(lim, 'energy')} | {cell(lim, 'power')} | {cell(lim, 'force')} | **{lim['leap_m']:.2f}** | "
            f"{lim['binding']} | " + ("the longest leg |" if a["animal"] == diff["longest"] else
                                         f"{diff['leap_pct'][a['animal']]:+.0f} % |"))
    lines += [
        "",
        f"The same legs on one body mass ({result['common_mass_kg']:g} kg, the lemur's), so that only the bones differ:",
        "",
        "| Leg of | L / mass^(1/3) | Energy limit (m) | Power limit (m) | Force limit (m) | Leap = smallest (m) | "
        "Binding limit | Energy budget (J) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for a in animals:
        lim = a["common"]["central"]
        lines.append(
            f"| {a['species']} ({a['animal']}) | {lim['rel_leg_length']:.3f} | {cell(lim, 'energy')} | "
            f"{cell(lim, 'power')} | {cell(lim, 'force')} | **{lim['leap_m']:.2f}** | {lim['binding']} | "
            f"{lim['energy_J']:.1f} |")
    lines += [
        "",
        ("The leaps in the two tables are the same. Body mass cancels: the muscle is a fixed share of body mass, so "
         "energy, power and force all grow in step with the weight they have to move."
         if not diff["mass_changes_leap"] else "The leaps in the two tables differ; body mass matters here."),
        "",
        "Low to high (lowest and highest published muscle work, power and force; the muscle fraction stays the "
        "same):",
        "",
    ]
    for a in animals:
        lo, hi = a["common"]["low"], a["common"]["high"]
        lines.append(f"- {a['species']} ({a['animal']}): {lo['leap_m']:.2f} m ({lo['binding_label']}) to "
                     f"{hi['leap_m']:.2f} m ({hi['binding_label']}).")
    lines += [
        "",
        "Spread between the three legs, (largest - smallest) / largest: "
        + "; ".join(f"{LIMIT_LABELS[limit]} {diff['limit_spread_pct'][limit]:.0f} %" for limit in have)
        + f"; the leap {diff['leap_spread_pct']:.0f} %.",
        "",
        *([sensitivity_line(result), ""] if sensitivity_line(result) else []),
        "## Leap against leg length",
        "",
        f"The {result['reference']} leg scaled from 0.5 to 2 times its length, same proportions, same body mass "
        f"({result['common_mass_kg']:g} kg), same muscle:",
        "",
        "| Leg length | L (mm) | Energy limit (m) | Power limit (m) | Force limit (m) | Leap (m) | Binding limit |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in result["sweep"]:
        lines.append(f"| x {s['scale']:g} | {s['L_m'] * 1000:.0f} | {cell(s, 'energy')} | {cell(s, 'power')} | "
                     f"{cell(s, 'force')} | {s['leap_m']:.2f} | {s['binding']} |")
    lines += [
        "",
        "## What the model can and cannot see of the bones",
        "",
        f"- {CAN_SEE}",
        f"- {CANNOT_SEE}",
        "",
        "## Assumptions and limits",
        "",
    ]
    lines += [f"- {text}" for text in assumptions(result["c"], muscle)]
    lines.append("")
    return "\n".join(lines)


def write_results(out_dir=None, c=takeoff.C_CROUCH, table=None, rows=None):
    """Write bone_comparison.csv, .png and .md into out_dir (default results/); return the paths."""
    out_dir = experiments.RESULTS_DIR if out_dir is None else Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    result = compare(table, c, rows)
    csv_path, png_path, md_path = out_dir / CSV_NAME, out_dir / PNG_NAME, out_dir / MD_NAME
    results_frame(result).to_csv(csv_path, index=False, lineterminator="\n")
    figure(result, png_path)
    md_path.write_text(report_markdown(result), encoding="utf-8")
    return csv_path, png_path, md_path
