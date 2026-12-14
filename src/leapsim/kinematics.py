"""Articulated 2D leap for drawing (SPEC M8). Turns one leap into joint positions over time.

Every NUMBER comes from the existing physics: takeoff.pushoff_distance_m, takeoff.takeoff_speed
and flight.leap_range_m. This module only places points so that a drawing agrees with them:

  push-off  the toe (mt4) stays on the ground at (0, 0); the hip moves along the take-off
            direction from the crouched leg length c*L to the full length L with constant
            acceleration a = v^2 / (2 d), so its speed at full extension is takeoff_speed.
  flight    the hip follows the drag-free parabola that leaves at (v, theta) and comes back
            to take-off height after the horizontal distance flight.leap_range_m(v, theta).
  landed    the last flight pose is held. Landing forces are NOT modelled.

Units: metres, seconds, radians, kg, N. x is forward, y is up, the ground is y = 0 and the
origin is the toe during push-off. Range is measured between the hip at take-off and the hip
at landing (same height), which is exactly what leap_range_m returns.

Leg joints are solved by inverse kinematics, so hip-knee = L1, knee-ankle = L2 and
ankle-toe = L3 in every frame.

ILLUSTRATION ONLY (none of this changes any number):
  - the way the leg folds (POSE RULE constants below). Three segments between two fixed ends
    have a spare degree of freedom, so a rule is needed.
  - the trunk, head, arm and tail (BODY constants below), fixed multiples of leg length L.
  - KNOWN LIMIT OF THE DRAWING: the model puts the hip on the straight line from the toe along
    the take-off direction. In a flat side view a leg folded to c*L on that line can only keep
    its knee above the ground by folding it up and back, behind the hip. A real animal starts
    with its hip behind its feet and its knees out to the side. The push-off leg is therefore
    a diagram of the model, not an anatomical pose. In flight the knee folds forward.
"""

import math

from leapsim import G, flight, takeoff

JOINTS = ("toe", "ankle", "knee", "hip")
BODY_POINTS = ("shoulder", "head", "hand", "tail_mid", "tail_tip")
POINTS = JOINTS + BODY_POINTS
PHASES = ("pushoff", "flight", "landed")

# BODY constants, ILLUSTRATION ONLY: a drawing aid, fixed multiples of leg length L. They are
# not measurements of any animal and no result depends on them.
TRUNK_PER_L = 1.0          # hip to shoulder
HEAD_RADIUS_PER_L = 0.17   # head drawn as a circle of this radius
ARM_PER_L = 0.70           # shoulder to hand, one straight segment
TAIL_PER_L = 1.60          # hip to tail tip, two straight pieces
TRUNK_CROUCH_RAD = math.radians(55.0)    # trunk angle above horizontal at the start of push-off
TRUNK_LANDING_RAD = math.radians(60.0)   # trunk angle at landing
TRUNK_DIP_RAD = math.radians(15.0)       # extra forward lean in mid-flight
HEAD_TILT_RAD = math.radians(15.0)       # head carried this far below the trunk line
ARM_CROUCH_RAD = math.radians(-60.0)     # arm direction at the start of push-off
ARM_LANDING_RAD = math.radians(-20.0)    # arm direction at landing (reaching forward)
TAIL_START_RAD = math.radians(160.0)     # tail direction during push-off (up and back)
TAIL_END_RAD = math.radians(150.0)       # tail direction at landing
TAIL_SWING_RAD = math.radians(30.0)      # extra droop of the tail in mid-flight
TAIL_CURL_RAD = math.radians(20.0)       # upward bend of the outer half of the tail

# POSE RULE constants, ILLUSTRATION ONLY: how the spare degree of freedom of the leg is used.
FOOT_CROUCH_RAD = math.radians(160.0)    # toe-to-ankle direction at the start of push-off (heel low, behind the toe)
FOOT_TUCK_RAD = math.radians(60.0)       # ankle bend at full tuck in flight
TUCK_FRACTION = 0.55                     # hip-to-toe distance at full tuck, as a fraction of L
TUCK_RAMP = 0.35                         # fraction of the flight spent folding (and again unfolding)

_EPS = 1e-9


def _smooth(x):
    """Smoothstep 0 -> 1 with zero slope at both ends."""
    x = min(max(x, 0.0), 1.0)
    return x * x * (3.0 - 2.0 * x)


def solve_leap(L1, L2, L3, mass_kg, c, k, theta):
    """Scalars of one leap, all from takeoff.* and flight.leap_range_m. Returns a dict.

    L1, L2, L3: hip-knee, knee-ankle, ankle-mt4 in m. mass_kg: body mass in kg (only used
    for force_N = k * m * g). c: crouch fraction (ASSUMPTION). k: mean push-off force in body
    weights. theta: take-off angle in rad, 0 < theta < pi/2.

    Keys: L1_m, L2_m, L3_m, L_m, mass_kg, c, k, theta_rad, theta_deg, d_m, takeoff_speed_ms,
    accel_ms2 (hip acceleration in push-off), force_N, t_pushoff_s, t_flight_s, t_total_s,
    range_m, apex_rise_m (hip rise above take-off height), hip_takeoff_xy, hip_landing_xy.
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
    hip0 = (L * math.cos(theta), L * math.sin(theta))
    return dict(
        L1_m=L1, L2_m=L2, L3_m=L3, L_m=L, mass_kg=mass_kg, c=c, k=k,
        theta_rad=theta, theta_deg=math.degrees(theta), d_m=d, takeoff_speed_ms=v,
        accel_ms2=v * v / (2.0 * d), force_N=k * mass_kg * G,
        t_pushoff_s=t_push, t_flight_s=t_flight, t_total_s=t_push + t_flight,
        range_m=rng, apex_rise_m=vy * t_flight / 4.0,
        hip_takeoff_xy=hip0, hip_landing_xy=(hip0[0] + rng, hip0[1]),
    )


def _leg(hip, axis, s, bend, knee_side, L1, L2, L3):
    """Toe, ankle and knee for a hip at `hip`, with the toe a distance s behind it along `axis`.

    axis: direction from toe to hip (rad). bend: wanted angle between the foot and the axis
    (rad, heel on the counter-clockwise side); it is limited to what the segment lengths
    allow. knee_side: +1 puts the knee counter-clockwise of the ankle-to-hip line, -1 clockwise.
    """
    toe = (hip[0] - s * math.cos(axis), hip[1] - s * math.sin(axis))
    # ankle-to-hip distance D must satisfy |L1 - L2| <= D <= L1 + L2, with
    # D^2 = s^2 + L3^2 - 2 s L3 cos(bend)
    hi = (s * s + L3 * L3 - (L1 + L2) ** 2) / (2.0 * s * L3)
    lo = (s * s + L3 * L3 - (L1 - L2) ** 2) / (2.0 * s * L3)
    if hi > 1.0 + _EPS or lo < -1.0 - _EPS:
        raise ValueError(
            f"this leg cannot fold to a hip-to-toe distance of {s:.4f} m with segments "
            f"L1={L1:.4f}, L2={L2:.4f}, L3={L3:.4f} m, so it cannot be drawn")
    bend_max = math.acos(min(max(hi, -1.0), 1.0))
    bend_min = math.acos(min(max(lo, -1.0), 1.0))
    bend = min(max(bend, bend_min), bend_max)
    ankle = (toe[0] + L3 * math.cos(axis + bend), toe[1] + L3 * math.sin(axis + bend))
    wx, wy = hip[0] - ankle[0], hip[1] - ankle[1]
    D = math.hypot(wx, wy)
    if D < _EPS:   # hip on the ankle (only when L1 == L2): put the knee straight up
        return toe, ankle, (ankle[0], ankle[1] + L2)
    wx, wy = wx / D, wy / D
    along = (D * D + L2 * L2 - L1 * L1) / (2.0 * D)
    off = math.sqrt(max(L2 * L2 - along * along, 0.0))   # 0 when the leg is straight
    knee = (ankle[0] + along * wx - knee_side * off * wy, ankle[1] + along * wy + knee_side * off * wx)
    return toe, ankle, knee


def pose(leap, t):
    """Positions (m) of every point at time t (s) after the start of push-off.

    leap: the dict from solve_leap. Returns (phase, {name: (x, y)}) with the names in POINTS.
    t is clamped: before 0 gives the crouch, after landing gives the landing pose.
    """
    L1, L2, L3, L = leap["L1_m"], leap["L2_m"], leap["L3_m"], leap["L_m"]
    theta, d, v = leap["theta_rad"], leap["d_m"], leap["takeoff_speed_ms"]
    t_push, t_flight = leap["t_pushoff_s"], leap["t_flight_s"]
    landed = t >= t_push + t_flight
    t = min(max(t, 0.0), t_push + t_flight)
    ux, uy = math.cos(theta), math.sin(theta)

    if t <= t_push:
        phase = "pushoff"
        s = min(leap["c"] * L + 0.5 * leap["accel_ms2"] * t * t, L)
        p = (s - leap["c"] * L) / d
        hip = (s * ux, s * uy)
        toe, ankle, knee = _leg(hip, theta, s, (FOOT_CROUCH_RAD - theta) * (1.0 - p), +1, L1, L2, L3)
        toe = (0.0, 0.0)   # exactly on the ground point (it is, up to rounding)
        trunk = TRUNK_CROUCH_RAD + (theta - TRUNK_CROUCH_RAD) * _smooth(p)
        arm = ARM_CROUCH_RAD + (theta - ARM_CROUCH_RAD) * _smooth(p)
        tail = TAIL_START_RAD
    else:
        tf = t - t_push
        tau = 1.0 if landed else min(tf / t_flight, 1.0)
        phase = "landed" if landed else "flight"
        x0, y0 = leap["hip_takeoff_xy"]
        hip = (x0 + v * ux * tf, y0 + v * uy * tf * (1.0 - tau))
        if landed:
            hip = leap["hip_landing_xy"]
        fold = _smooth(tau / TUCK_RAMP) if tau < 0.5 else _smooth((1.0 - tau) / TUCK_RAMP)
        s = L - (1.0 - TUCK_FRACTION) * L * fold
        axis = theta + (math.pi - 2.0 * theta) * _smooth(tau)   # leg swings from behind to in front
        toe, ankle, knee = _leg(hip, axis, s, FOOT_TUCK_RAD * fold, -1, L1, L2, L3)
        if landed:
            toe = (toe[0], 0.0)   # touches the ground as the hip regains take-off height
        bump = math.sin(math.pi * tau)
        trunk = theta + (TRUNK_LANDING_RAD - theta) * _smooth(tau) - TRUNK_DIP_RAD * bump
        arm = theta + (ARM_LANDING_RAD - theta) * _smooth(tau)
        tail = TAIL_START_RAD + (TAIL_END_RAD - TAIL_START_RAD) * tau + TAIL_SWING_RAD * bump

    # BODY, ILLUSTRATION ONLY
    shoulder = (hip[0] + TRUNK_PER_L * L * math.cos(trunk), hip[1] + TRUNK_PER_L * L * math.sin(trunk))
    r = HEAD_RADIUS_PER_L * L
    head = (shoulder[0] + r * math.cos(trunk - HEAD_TILT_RAD), shoulder[1] + r * math.sin(trunk - HEAD_TILT_RAD))
    hand = (shoulder[0] + ARM_PER_L * L * math.cos(arm), shoulder[1] + ARM_PER_L * L * math.sin(arm))
    half = 0.5 * TAIL_PER_L * L
    tail_mid = (hip[0] + half * math.cos(tail), hip[1] + half * math.sin(tail))
    tail_tip = (tail_mid[0] + half * math.cos(tail - TAIL_CURL_RAD), tail_mid[1] + half * math.sin(tail - TAIL_CURL_RAD))
    return phase, dict(toe=toe, ankle=ankle, knee=knee, hip=hip, shoulder=shoulder, head=head, hand=hand,
                       tail_mid=tail_mid, tail_tip=tail_tip)


def leap_frames(L1, L2, L3, mass_kg, c, k, theta, times=None, n_pushoff=16, n_flight=48, ndigits=None):
    """Time series of the articulated leap as plain lists and floats (JSON-able).

    times: seconds after the start of push-off at which to sample (any sequence). With
    times=None the leap is sampled at n_pushoff evenly spaced instants from the crouch to
    take-off, then n_flight more up to landing, so frame n_pushoff - 1 is exactly take-off and
    the last frame is exactly landing. ndigits rounds the coordinates and times (None = full
    precision).

    Returns {
      "units": {"length": "m", "time": "s", "angle": "rad"},
      "meta": solve_leap(...) plus head_radius_m and, with times=None, takeoff_index,
      "t": [t0, t1, ...],
      "phase": ["pushoff" | "flight" | "landed", ...],
      "points": {name: [[x, y], ...] for name in POINTS},
    }
    Raises ValueError if the inputs are not physical or the leg cannot be folded to c * L.
    """
    leap = solve_leap(L1, L2, L3, mass_kg, c, k, theta)
    meta = dict(leap, hip_takeoff_xy=list(leap["hip_takeoff_xy"]), hip_landing_xy=list(leap["hip_landing_xy"]),
                head_radius_m=HEAD_RADIUS_PER_L * leap["L_m"])
    if times is None:
        if n_pushoff < 2 or n_flight < 1:
            raise ValueError("need n_pushoff >= 2 and n_flight >= 1")
        tp, tf = leap["t_pushoff_s"], leap["t_flight_s"]
        times = [tp * i / (n_pushoff - 1) for i in range(n_pushoff)]
        times += [tp + tf * i / n_flight for i in range(1, n_flight)] + [tp + tf]
        meta["takeoff_index"] = n_pushoff - 1
    times = [float(t) for t in times]

    def rnd(x):
        return float(x) if ndigits is None else round(float(x), ndigits)

    phases, points = [], {name: [] for name in POINTS}
    for t in times:
        phase, pts = pose(leap, t)
        phases.append(phase)
        for name in POINTS:
            points[name].append([rnd(pts[name][0]), rnd(pts[name][1])])
    return {
        "units": {"length": "m", "time": "s", "angle": "rad"},
        "meta": meta,
        "t": [rnd(t) for t in times],
        "phase": phases,
        "points": points,
    }
