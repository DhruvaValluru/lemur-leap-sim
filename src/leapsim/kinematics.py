"""Articulated 2D leap for drawing (SPEC M8). Turns one leap into joint positions over time.

Every NUMBER comes from the existing physics: takeoff.pushoff_distance_m, takeoff.takeoff_speed
and flight.leap_range_m (see solve_leap). How the animal is drawn is decided in leapsim.lemur;
pose() and leap_frames() here delegate to it.

  MODEL POINT: the hip.
  push-off  the toe (mt4) stays on the ground at (0, 0); the hip travels exactly d = L (1 - c)
            in a straight line along the take-off direction with constant acceleration
            a = v^2 / (2 d), so its speed at full extension (hip-toe distance = L) is
            takeoff_speed.
  flight    the hip follows the drag-free parabola that leaves at (v, theta) and comes back
            to take-off height after the horizontal distance flight.leap_range_m(v, theta).
  landed    the model ends at the landing instant. Landing forces are NOT modelled; the short
            settle drawn afterwards is illustration only.

Units: metres, seconds, radians, kg, N. x is forward, y is up, the ground is y = 0 and the
origin is the toe during push-off. Range is measured between the hip at take-off and the hip
at landing (same height), which is exactly what leap_range_m returns.

Leg joints are solved so that hip-knee = L1, knee-ankle = L2 and ankle-toe = L3 in every frame.

WHAT IS MEASURED AND WHAT IS ILLUSTRATION: only the hip path, the planted toe and the three
leg lengths come from the model. The body, arms, head, tail, far-side limbs and the way the
leg folds are drawn for clarity and change no number. The straight leg at take-off points
along phi, which is steeper than the take-off direction theta, so that the crouched hip sits
behind and above the foot with the knee in front of it. The crouched hip-toe distance is then
L sqrt(1 + (1-c)^2 - 2 (1-c) cos(phi - theta)) instead of c L; the hip still travels exactly
d = L (1 - c), and the drawing says so in one sentence (meta["notes"]).
"""

import math

from leapsim import G, flight, lemur, takeoff

JOINTS = ("toe", "ankle", "knee", "hip")
FAR_JOINTS = ("far_toe", "far_ankle", "far_knee", "far_hip")
BODY_POINTS = ("shoulder", "elbow", "wrist", "hand", "head", "tail_tip")
POINTS = JOINTS + FAR_JOINTS + BODY_POINTS
PHASES = ("pushoff", "flight", "landed")


def solve_leap(L1, L2, L3, mass_kg, c, k, theta):
    """Scalars of one leap, all from takeoff.* and flight.leap_range_m. Returns a dict.

    L1, L2, L3: hip-knee, knee-ankle, ankle-mt4 in m. mass_kg: body mass in kg (only used
    for force_N = k * m * g). c: crouch fraction (ASSUMPTION). k: mean push-off force in body
    weights. theta: take-off angle in rad, 0 < theta < pi/2.

    Keys: L1_m, L2_m, L3_m, L_m, mass_kg, c, k, theta_rad, theta_deg, d_m, takeoff_speed_ms,
    accel_ms2 (hip acceleration in push-off), force_N, t_pushoff_s, t_flight_s, t_total_s,
    range_m, apex_rise_m (hip rise above take-off height). Where the hip is drawn at take-off
    and landing depends on the drawing plan (lemur.plan_leap), not on any number here.
    """
    if not mass_kg > 0:
        raise ValueError(f"mass must be > 0 kg, got {mass_kg}")
    if not 0.0 < theta < math.pi / 2:
        raise ValueError(f"take-off angle theta must satisfy 0 < theta < pi/2 rad, got {theta}")
    d = takeoff.pushoff_distance_m(L1, L2, L3, c)
    v = takeoff.takeoff_speed(d, k, theta)
    rng = flight.leap_range_m(v, theta, 0.0)
    L = L1 + L2 + L3
    vx, vy = v * math.cos(theta), v * math.sin(theta)
    t_push = 2.0 * d / v            # constant acceleration from rest over distance d
    t_flight = rng / vx             # the parabola lands where leap_range_m says
    return dict(
        L1_m=L1, L2_m=L2, L3_m=L3, L_m=L, mass_kg=mass_kg, c=c, k=k,
        theta_rad=theta, theta_deg=math.degrees(theta), d_m=d, takeoff_speed_ms=v,
        accel_ms2=v * v / (2.0 * d), force_N=k * mass_kg * G,
        t_pushoff_s=t_push, t_flight_s=t_flight, t_total_s=t_push + t_flight,
        range_m=rng, apex_rise_m=vy * t_flight / 4.0,
    )


def plan(leap):
    """The drawing plan (lemur.Leap, cached) for a solve_leap dict."""
    return lemur.plan_leap(leap["L1_m"], leap["L2_m"], leap["L3_m"], leap["mass_kg"], leap["c"], leap["k"],
                           leap["theta_rad"])


def _points(J):
    pts = {name: J[name] for name in POINTS if name != "tail_tip"}
    pts["tail_tip"] = J["tail"][-1]
    return pts


def pose(leap, t):
    """Positions (m) of every point at time t (s) after the start of push-off.

    leap: the dict from solve_leap. Returns (phase, {name: (x, y)}) with the names in POINTS.
    t is clamped: before 0 gives the crouch, after the end of the clip gives the last pose.
    """
    J = lemur.pose(plan(leap), t)
    return J["phase"], _points(J)


def leap_frames(L1, L2, L3, mass_kg, c, k, theta, times=None, n_pushoff=16, n_flight=48, ndigits=None,
                shapes=True, coat="ringtail", detail="full"):
    """Time series of the articulated leap as plain lists and floats (JSON-able).

    times: seconds after the start of push-off at which to sample (any sequence). With
    times=None the leap is sampled at n_pushoff evenly spaced instants from the crouch to
    take-off, then n_flight more up to landing, so frame n_pushoff - 1 is exactly take-off and
    the last frame is exactly landing (pass times up to meta["t_end_s"] to see the settle).
    ndigits rounds the point coordinates and times (None = full precision).
    shapes: also return the filled shapes of every frame. coat: 'ringtail' (ringed tail, the
    reference ring-tailed lemur only) or 'plain'. detail: 'full' or 'lite'.

    Returns {
      "units": {"length": "m", "time": "s", "angle": "rad"},
      "meta": solve_leap(...) plus tier, flight_mode, settle, phi_rad, hip_crouch_xy,
              hip_takeoff_xy, hip_landing_xy, toe_landing_xy, crouch_hip_toe_per_L, notes,
              settle_note, t_end_s and, with times=None, takeoff_index and landing_index,
      "t": [t0, t1, ...],
      "phase": ["pushoff" | "flight" | "landed", ...],
      "points": {name: [[x, y], ...] for name in POINTS},
      "shapes": [lemur.shapes(...) per frame] (only with shapes=True),
      "coat", "detail", "roles": {"scene": [...], "figure": [...]},
      "palette": {"light": {role: "#rrggbb"}, "dark": {...}},
    }
    Never raises for a physical leap: a leg that cannot be posed is drawn in a simpler,
    labelled tier (meta["tier"], meta["notes"]).
    """
    numbers = solve_leap(L1, L2, L3, mass_kg, c, k, theta)
    drawing = plan(numbers)
    meta = dict(
        numbers, tier=drawing.tier, flight_mode=drawing.flight_mode, settle=drawing.settle, phi_rad=drawing.phi,
        hip_crouch_xy=list(drawing.hip_crouch_xy), hip_takeoff_xy=list(drawing.hip_takeoff_xy),
        hip_landing_xy=list(drawing.hip_landing_xy), toe_landing_xy=list(drawing.toe_landing_xy),
        crouch_hip_toe_per_L=drawing.crouch_hip_toe_per_L, notes=list(drawing.notes),
        settle_note=drawing.settle_note, t_end_s=drawing.t_end)
    if times is None:
        if n_pushoff < 2 or n_flight < 1:
            raise ValueError("need n_pushoff >= 2 and n_flight >= 1")
        tp, tf = numbers["t_pushoff_s"], numbers["t_flight_s"]
        times = [tp * i / (n_pushoff - 1) for i in range(n_pushoff)]
        times += [tp + tf * i / n_flight for i in range(1, n_flight)] + [numbers["t_total_s"]]
        meta["takeoff_index"] = n_pushoff - 1
        meta["landing_index"] = len(times) - 1
    times = [float(t) for t in times]

    def rnd(x):
        return float(x) if ndigits is None else round(float(x), ndigits)

    phases, points, shape_frames = [], {name: [] for name in POINTS}, []
    for t in times:
        J = lemur.pose(drawing, t)
        phases.append(J["phase"])
        for name, (x, y) in _points(J).items():
            points[name].append([rnd(x), rnd(y)])
        if shapes:
            shape_frames.append(lemur.shapes(drawing, t, coat, detail))
    out = {
        "units": {"length": "m", "time": "s", "angle": "rad"},
        "meta": meta,
        "t": [rnd(t) for t in times],
        "phase": phases,
        "points": points,
        "coat": coat,
        "detail": detail,
        "roles": {"scene": list(lemur.SCENE_ROLES), "figure": list(lemur.FIGURE_ROLES)},
        "palette": {theme: lemur.palette(theme, coat) for theme in lemur.PALETTES},
    }
    if shapes:
        out["shapes"] = shape_frames
    return out
