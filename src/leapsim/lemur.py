"""The drawn lemur (SPEC M8): pose rules and filled shapes for one leap.

Every NUMBER of a leap comes from leapsim.takeoff and leapsim.flight (through
kinematics.solve_leap). This module only decides where to draw things so that the picture
agrees with those numbers. It is the single source of truth for the drawing: matplotlib (GIF,
MP4) and the browser canvas both paint the list returned by shapes() and nothing else.

MODEL POINT = THE HIP. What the model fixes, in every tier:
  push-off  the hip starts at hip_crouch and travels exactly d = L (1 - c) in a straight line
            along the take-off angle theta with constant acceleration a = v^2 / (2 d), so it
            reaches takeoff_speed(d, k, theta) at take-off, where the leg is straight
            (hip-toe distance = L). The toe (mt4 head) is planted at (0, 0).
  flight    the hip follows the drag-free parabola and is back at take-off height after
            flight.leap_range_m.
  L1, L2, L3 keep their lengths in every frame.

The one free choice is phi, the direction toe -> hip at take-off. The old drawing used
phi = theta, which puts the crouched hip on the ray from the toe along theta and leaves no
room for a knee in front of the hip. Here phi > theta is chosen per animal, so the crouched
hip sits behind and above the foot. The crouched hip-toe distance is then
L sqrt(1 + (1-c)^2 - 2 (1-c) cos(phi - theta)), which equals c L only when phi = theta; the
drawing says so in one sentence (leap.notes). d and every number are unchanged.

Tiers (leap.tier), tried in this order (TIER_RULES holds what each one promises):
  'anatomical'  the crouched knee is in front of and below the hip (crouch_reads_anatomical),
                joint angles inside animal-like limits, a tuck and a feet-first landing, then
                a short settle back into the crouch when it joins the landing pose exactly.
  'adapted'     odd leg proportions: toe fixed, lengths exact, nothing under the ground, but
                joint angles may leave the normal range and the knee may sit behind the hip
                (both labelled on screen).
  'diagram'     always exists: the leg is drawn straight and the foot slides (labelled).
The crouched hip is behind the toe wherever an allowed phi puts it there (HIP_AHEAD_COST makes
that the first preference); it is a preference, not part of the gate, so a rare leg can start
with the hip a hair in front of the toe (under 0.005 L in the test sweeps) and stay 'anatomical'.
A known look issue, not an error: the straight leg is reached at full hip speed, so the knee
moves fastest in the last instants before take-off (square-root approach).

ILLUSTRATION ONLY (changes no number): every constant below, the body, arms, head, tail,
far-side limbs, the way the leg folds, and the settle after landing (landing forces are not
modelled). Units: m, s, rad. x forward, y up, ground y = 0, toe at the origin in push-off.
"""

import functools
import math

from leapsim import G

RAD = math.radians
DEG = math.degrees

TIERS = ("anatomical", "adapted", "diagram")

# ---- BODY constants, multiples of leg length L. ILLUSTRATION ONLY. -------------------------
TRUNK = 0.82            # hip joint to shoulder girdle
UPPER_ARM = 0.31
FOREARM = 0.33
HAND = 0.16
NECK = 0.22
HEAD = 0.345            # head length unit H (skull back to nose tip is about 1.1 H)
TAIL = 1.95
TAIL_SEG = 28           # links of the tail centre line at full detail
FAR_SHIFT = 0.06        # far-side limbs are drawn this far forward (pseudo depth)
HEEL_PAD = 0.035        # ankle joint height above the sole when the foot is flat
KNEE_FLEX_MAX = RAD(150.0)    # flexion = 180 deg minus the interior joint angle
ANKLE_FLEX_MAX = RAD(145.0)
SETTLE_S = 0.18         # illustrative settle after landing, s
SETTLE_HEEL_DOWN = 0.40       # fraction of the settle by which the foot is flat again
LAND_LEG_FRAC = 0.992         # hip-toe distance at landing / L, at most
LAND_LEG_MAX_LEAN = RAD(30.0)  # landing leg direction from vertical, at most
CROUCH_GATE_P = 0.04    # the crouch rule (crouch_reads_anatomical) holds over this first share of the push-off distance
KNEE_FWD_MIN = 0.02     # crouched knee at least this far in front of the hip, x L
HIP_AHEAD_COST = 4000.0  # phi choice: cost per leg length of crouched hip in front of the toe
SETTLE_JOIN_TOL = 1e-9  # the settle must start on the landing pose to within this, x L
POP_LIMIT = 0.03        # largest move relative to the hip between flight samples, x L
TAIL_FLOOR = 0.075      # tail centre line never below this, x L
TAIL_A = (RAD(96), RAD(172), RAD(186), RAD(118))    # tail base direction: crouch, take-off, mid-flight, landing
TAIL_C = (RAD(70), RAD(22), RAD(-18), RAD(55))      # extra turn from base to tip, same four keys
TAIL_LAG_PUSH, TAIL_LAG_FLIGHT = 0.55, 0.06         # how far the tail tip runs behind, as shares of push-off and flight
TAIL_PUSH_SHARE = 0.30 / 0.70                       # the tail's clock treats the push-off as at least this share of the flight

# ---- tier 2 ('adapted') constants. ILLUSTRATION ONLY. ---------------------------------------
R_HIP_SETBACK = 0.06
R_DELTA_MIN = RAD(4.0)
R_FOOT_U = ((0.92, 0.78), (0.80, 0.55), (0.65, 0.45), (0.50, 0.35), (1.0, 1.0), (0.3, 0.3), (0.1, 0.1), (0.0, 0.0))
R_KNEE_FLEX_MAX = RAD(160.0)
R_ANKLE_FLEX_MAX = RAD(145.0)
R_LIMIT_MARGIN = RAD(3.0)
R_HIP_HEIGHT_PER_SEG = 0.90
R_LAND_FWD = 0.34
R_TRUNK = 0.80
R_NECK = 0.15
R_UPPER_ARM, R_FOREARM, R_HAND = 0.28, 0.30, 0.12
R_TRUNK_CROUCH = RAD(15.0)
R_TRUNK_LAND = RAD(52.0)

# ---- on-screen sentences --------------------------------------------------------------------
CROUCH_NOTE = ("Drawing only: the hip starts {x:.2f} leg lengths from the toe, not c = {c:.2f}, because a knee "
               "needs room in front of the hip; it still travels exactly d = L(1 - c) = {d_mm:.1f} mm and no "
               "number changes.")
SETTLE_NOTE = "After landing: illustration only (landing forces are not modelled)."
TRAILING_NOTE = ("The legs cannot swing forward in the air here without touching the ground, so the landing is "
                 "drawn on the trailing legs.")
ADAPTED_NOTE = ("Unusual leg proportions: the leg is a simplified drawing. Not kept here: an animal's joint-angle "
                "range. Still kept: the planted toe, the three leg lengths, the hip path, nothing under the ground.")
KNEE_BEHIND_NOTE = "With these proportions the crouched knee does not sit in front of the hip."
DIAGRAM_NOTE = ("These leg proportions cannot fold on one spot, so the leg is drawn straight with the foot "
                "sliding: a diagram only. Not kept here: the planted toe. Still kept: the three leg lengths, the "
                "hip path, nothing under the ground.")
# what each tier promises, as keyword arguments of passes(); tests pin this table
TIER_RULES = {
    "anatomical": dict(limits=True, toe_fixed=True),
    "adapted": dict(limits=False, toe_fixed=True),
    "diagram": dict(limits=False, toe_fixed=False),
}
CROUCH_NOTE_SHORT = "Drawing only: the hip starts {x:.2f} leg lengths from the toe, not c = {c:.2f} (same reason)."
# the same sentence for a leg that is not drawn as an animal's (tier 'adapted'): no reason is claimed
CROUCH_NOTE_PLAIN = ("Drawing only: the hip starts {x:.2f} leg lengths from the toe, not c = {c:.2f}; it still travels "
                     "exactly d = L(1 - c) = {d_mm:.1f} mm and no number changes.")
CROUCH_NOTE_PLAIN_SHORT = "Drawing only: the hip starts {x:.2f} leg lengths from the toe, not c = {c:.2f}."
CROUCH_NOTE_TOL = 0.005

# ---- shapes: detail levels and key times ----------------------------------------------------
DETAIL = {
    "full": dict(cap=4, cap_big=6, tail=TAIL_SEG, spine=12, circ=18, small=10, tiny=6, drop=(),
                 n_push=20, n_flight=44, n_settle=8, blend_tol=0.002),
    "lite": dict(cap=2, cap_big=3, tail=14, spine=6, circ=10, small=6, tiny=5,
                 drop=("pupil", "ear_inner", "snout_dark", "shadow"), n_push=14, n_flight=34, n_settle=6,
                 blend_tol=0.005),
}
# Key poses are added between the base keys (n_push, n_flight, n_settle) until a straight-line
# blend of two neighbouring keys is within blend_tol leg lengths of the exact shapes half-way
# between them. An interval is halved at most KEY_DEPTH_MAX times (the knee moves without a
# speed limit in the last instant before take-off, so that one interval stops at the depth cap).
KEY_DEPTH_MAX = 12
PACK_ENCODING = "b64-zigzag-varint-delta"
COATS = ("ringtail", "plain")
UNITS_PER_L = 3000      # packed integer unit = L / 3000
SHADOW_ALPHA = 0.30
NDIGITS = 6

# ---- colour roles ---------------------------------------------------------------------------
SCENE_ROLES = ("sky", "ground", "ground_line", "outline", "shadow")
FIGURE_ROLES = ("fur", "fur_limb", "fur_far", "back", "belly", "face", "crown", "mask", "eye", "ear_inner",
                "skin", "skin_far", "ring_light", "ring_dark")
PALETTES = {
    "light": dict(sky="#eef1ea", ground="#b8ab94", ground_line="#6f6756", outline="#2b2725", shadow="#8f8571",
                  fur="#908a86", fur_limb="#a8a29c", fur_far="#6a6460", back="#84746a", belly="#f3efe8",
                  face="#fbfaf6", crown="#4b4644", mask="#1f1c1b", eye="#e58a1f", ear_inner="#d9cfc6",
                  skin="#55504d", skin_far="#3f3a38", ring_light="#f6f3ec", ring_dark="#1f1c1b"),
    "dark": dict(sky="#171d1a", ground="#3b362d", ground_line="#8d8672", outline="#d9d3c8", shadow="#0c0f0d",
                 fur="#9a948f", fur_limb="#b3ada6", fur_far="#716b66", back="#8c7b70", belly="#f1ece4",
                 face="#f8f6f1", crown="#57514e", mask="#262220", eye="#f0962a", ear_inner="#d9cfc6",
                 skin="#6a6460", skin_far="#4c4744", ring_light="#f4f0e8", ring_dark="#262220"),
}
PLAIN_COAT = dict(fur="#a5805a", fur_limb="#b99468", fur_far="#7d5f41", back="#8e6b49", belly="#ecdcc4",
                  face="#ead8bd", crown="#8e6b49", mask="#4a3626", ear_inner="#d2b596", skin="#4f3d2e",
                  skin_far="#3b2e23")
TINT_ROLES = ("fur", "fur_limb", "fur_far", "back", "crown")
TINT_WEIGHT = 0.45
LINE_PER_L = 0.024      # outline stroke width = clamp(LINE_PER_L * L in pixels, LINE_MIN_PX, LINE_MAX_PX)
LINE_MIN_PX, LINE_MAX_PX = 1.0, 4.0


# =============================================================================================
# small helpers (plain tuples and floats: fast, and JSON-able)
# =============================================================================================
def _e(a):
    return (math.cos(a), math.sin(a))


def _n(a):
    return (-math.sin(a), math.cos(a))


def _add(p, q, s=1.0):
    return (p[0] + s * q[0], p[1] + s * q[1])


def _sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def _ang(v):
    return math.atan2(v[1], v[0])


def _dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _wrap(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _clamp(x, lo, hi):
    return min(max(x, lo), hi)


def smooth(x):
    """Smoothstep 0 -> 1 with zero slope at both ends."""
    x = _clamp(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def _lerp(a, b, w):
    return a + (b - a) * w


def pchip(xs, ys, x):
    """Monotone cubic (Fritsch-Carlson) through the keys: no overshoot, smooth."""
    n = len(xs)
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    dl = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = dl[0], dl[-1]
    for i in range(1, n - 1):
        if dl[i - 1] * dl[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])
    i = 0
    while i < n - 2 and xs[i + 1] <= x:
        i += 1
    t = (x - xs[i]) / h[i]
    h00, h10 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t
    h01, h11 = -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]


def _interp(x, xs, ys):
    """Piecewise-linear interpolation (like numpy.interp)."""
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[-1]


# =============================================================================================
# the leap object and the model point
# =============================================================================================
class Leap:
    """One planned leap. Read-only for callers (plans are cached and shared).

    numbers: kinematics.solve_leap(...), every number of the model. notes_short: notes with
    the crouch sentence in its short form (for a second animal on the same screen). tier, flight_mode
    ('swing' | 'trailing' | 'rigid'), settle (bool), phi (rad), hip_crouch_xy, hip_takeoff_xy,
    hip_landing_xy, toe_landing_xy (m), t_push, t_flight, t_land, t_end (s),
    crouch_hip_toe_per_L, notes (list of sentences), settle_note (text or None),
    validation (the validate() result the tier was accepted with).
    """

    def __init__(self, numbers):
        n = self.numbers = numbers
        self.L1, self.L2, self.L3, self.L = n["L1_m"], n["L2_m"], n["L3_m"], n["L_m"]
        self.c, self.k, self.theta = n["c"], n["k"], n["theta_rad"]
        self.d, self.v, self.accel = n["d_m"], n["takeoff_speed_ms"], n["accel_ms2"]
        self.range_m = n["range_m"]
        self.t_push, self.t_flight = n["t_pushoff_s"], n["t_flight_s"]
        self.t_land = n["t_total_s"]
        self.t_end = self.t_land
        self.tier, self.flight_mode, self.settle = None, "swing", False
        self.notes, self.notes_short, self.settle_note, self.validation = [], [], None, None
        self._set_phi(self.theta)

    def _set_phi(self, phi):
        self.phi = phi
        self.hip_takeoff_xy = (self.L * math.cos(phi), self.L * math.sin(phi))
        ux, uy = _e(self.theta)
        self.hip_crouch_xy = (self.hip_takeoff_xy[0] - self.d * ux, self.hip_takeoff_xy[1] - self.d * uy)
        self.hip_landing_xy = (self.hip_takeoff_xy[0] + self.range_m, self.hip_takeoff_xy[1])
        self.crouch_hip_toe_per_L = math.hypot(*self.hip_crouch_xy) / self.L


def hip_at(leap, t):
    """The MODEL POINT at time t: (hip, phase, p, q, tau).

    Straight line with constant acceleration, then the drag-free parabola. p = fraction of the
    push-off distance covered, q = fraction of the push-off time, tau = fraction of the flight.
    """
    if t <= leap.t_push:
        s = min(0.5 * leap.accel * t * t, leap.d)
        ux, uy = _e(leap.theta)
        return (leap.hip_crouch_xy[0] + s * ux, leap.hip_crouch_xy[1] + s * uy), "pushoff", s / leap.d, \
            max(t, 0.0) / leap.t_push, 0.0
    if t >= leap.t_land:
        return leap.hip_landing_xy, "landed", 1.0, 1.0, 1.0
    tf = t - leap.t_push
    ux, uy = _e(leap.theta)
    x0, y0 = leap.hip_takeoff_xy
    return (x0 + leap.v * ux * tf, y0 + leap.v * uy * tf - 0.5 * G * tf * tf), "flight", 1.0, 1.0, tf / leap.t_flight


# =============================================================================================
# tier 1 'anatomical': leg inverse kinematics with one spare freedom (foot direction psi)
# =============================================================================================
def psi_window(hip, toe, L1, L2, L3):
    """Allowed toe->ankle directions (rad) on the heel-behind side, or None if out of reach."""
    w = _sub(hip, toe)
    s = math.hypot(*w)
    if s < 1e-12:
        return None
    eta = _ang(w)
    hi = (s * s + L3 * L3 - (L1 + L2) ** 2) / (2 * s * L3)     # ankle-hip distance <= L1 + L2
    dmin = abs(L1 - L2) + 0.12 * min(L1, L2)                   # never fold the knee completely flat
    lo = (s * s + L3 * L3 - dmin ** 2) / (2 * s * L3)
    if hi > 1 + 1e-12 or lo < -1 - 1e-12:
        return None
    bmax = math.acos(_clamp(hi, -1.0, 1.0))
    bmin = math.acos(_clamp(lo, -1.0, 1.0))
    if bmin > bmax:
        return None
    return eta + bmin, eta + bmax


def leg_ik(hip, toe, psi, L1, L2, L3):
    """(ankle, knee) with the knee on the forward (clockwise) side of ankle->hip, or None.

    psi (direction toe -> ankle) is clamped into the reachable window.
    """
    win = psi_window(hip, toe, L1, L2, L3)
    if win is None:
        return None
    psi = _clamp(psi, win[0], win[1])
    ankle = _add(toe, _e(psi), L3)
    w = _sub(hip, ankle)
    D = math.hypot(*w)
    if D < 1e-12:
        return ankle, _add(ankle, _e(RAD(60)), L2)
    w = (w[0] / D, w[1] / D)
    along = (D * D + L2 * L2 - L1 * L1) / (2 * D)
    off = math.sqrt(max(L2 * L2 - along * along, 0.0))
    knee = (ankle[0] + along * w[0] + off * w[1], ankle[1] + along * w[1] - off * w[0])
    return ankle, knee


def leg_angles(hip, knee, ankle, toe):
    """(thigh direction, knee flexion, ankle flexion) in rad; a straight leg is (a, 0, 0)."""
    a1, a2, a3 = _ang(_sub(knee, hip)), _ang(_sub(ankle, knee)), _ang(_sub(toe, ankle))
    kf, af = _wrap(a1 - a2), _wrap(a3 - a2)
    if kf < -math.pi + 1e-6:      # a fully folded joint is +180, never -180
        kf = math.pi
    if af < -math.pi + 1e-6:
        af = math.pi
    return a1, kf, af


def leg_fk(hip, a1, kf, af, L1, L2, L3):
    knee = _add(hip, _e(a1), L1)
    ankle = _add(knee, _e(a1 - kf), L2)
    toe = _add(ankle, _e(a1 - kf + af), L3)
    return knee, ankle, toe


def _psi0(leap):
    """Foot direction in the crouch: flat, with the ankle one heel pad above the ground."""
    return math.pi - math.asin(min(HEEL_PAD * leap.L / leap.L3, 0.5))


def _psi_push(leap, phi, p):
    """Foot direction in push-off: flat early, heel rising late, in line with the leg at take-off."""
    psi0 = _psi0(leap)
    return min(psi0 - (psi0 - phi) * p ** 1.5, math.pi)


def _pushoff_leg(leap, hip, p, phi):
    return leg_ik(hip, (0.0, 0.0), _psi_push(leap, phi, p), leap.L1, leap.L2, leap.L3)


def _landing_leg(leap, h):
    """Landing leg relative to the landing hip (height h): toe on the ground ahead, leg slightly bent."""
    L = leap.L
    rho = max(h, min(LAND_LEG_FRAC * L, h / math.cos(LAND_LEG_MAX_LEAN)))
    hip = (0.0, h)
    toe = (math.sqrt(max(rho * rho - h * h, 0.0)), 0.0)
    win = psi_window(hip, toe, leap.L1, leap.L2, leap.L3)
    if win is None:
        return None
    psi = min(win[0] + 0.5 * (win[1] - win[0]), math.pi)
    ankle, knee = leg_ik(hip, toe, psi, leap.L1, leap.L2, leap.L3)
    a1, kf, af = leg_angles(hip, knee, ankle, toe)
    if kf < -1e-7 or af < -1e-7 or kf > KNEE_FLEX_MAX or af > ANKLE_FLEX_MAX or min(ankle[1], knee[1]) < -1e-9 * L:
        return None
    return dict(toe_rel=_sub(toe, hip), a1=a1, kf=kf, af=af, psi=psi)


def crouch_reads_anatomical(hip, knee, ankle, L):
    """True if a crouched leg reads as an animal's: knee in front of and below the hip, ankle below the knee."""
    return knee[0] > hip[0] + KNEE_FWD_MIN * L and knee[1] < hip[1] and ankle[1] < knee[1]


def _scan_phi(leap):
    """Choose phi for tier 1. Returns (phi, landing) or None."""
    L, th = leap.L, leap.theta
    ux, uy = _e(th)
    best = None
    for ddeg in range(0, 62, 2):
        phi = th + RAD(ddeg)
        if phi > RAD(86.0) and ddeg > 0:
            break
        hip1 = (L * math.cos(phi), L * math.sin(phi))
        ok, crouch = True, None
        for i in range(97):
            p = (i / 96) ** 2
            hip = (hip1[0] - (1 - p) * leap.d * ux, hip1[1] - (1 - p) * leap.d * uy)
            r = _pushoff_leg(leap, hip, p, phi)
            if r is None:
                ok = False
                break
            ankle, knee = r
            _, kf, af = leg_angles(hip, knee, ankle, (0.0, 0.0))
            if (kf < -1e-7 or af < -1e-7 or kf > KNEE_FLEX_MAX or af > ANKLE_FLEX_MAX
                    or ankle[1] < 0.0 or knee[1] < 0.03 * L or hip[1] < 0.12 * L):
                ok = False
                break
            if p <= CROUCH_GATE_P and not crouch_reads_anatomical(hip, knee, ankle, L):
                ok = False                # the knee must start in front of and below the hip
                break
            if i == 0:
                crouch = (hip, knee, kf, af)
        if not ok:
            continue
        hip, knee, kf0, af0 = crouch
        land = _landing_leg(leap, hip1[1])
        if land is None:
            continue
        ankle0 = DEG(math.pi - af0)
        cost = 2.0 * max(0.0, 40.0 - ankle0) + max(0.0, ddeg - 18.0) + 3.0 * max(0.0, 10.0 - ddeg)
        cost += HIP_AHEAD_COST * max(0.0, hip[0] / L)     # prefer the crouched hip behind the toe
        if best is None or cost < best[0]:
            best = (cost, phi, land)
    return None if best is None else (best[1], best[2])


def _ground_guard(hip, a1, kf, af, L1, L2, L3):
    """Smallest extra knee flexion that keeps knee, ankle and toe on or above the ground: (extra, ok)."""
    def low(x):
        kn, an, to = leg_fk(hip, a1, kf + x, af, L1, L2, L3)
        return min(to[1], an[1], kn[1])
    if low(0.0) >= -1e-9 * (L1 + L2 + L3):
        return 0.0, True
    lo, hi = 0.0, max(KNEE_FLEX_MAX - kf, 0.0)
    found = False
    for j in range(1, 81):
        x = hi * j / 80
        if low(x) >= 0.0:
            hi, found = x, True
            break
        lo = x
    if not found:
        return 0.0, False
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        if low(mid) >= 0.0:
            hi = mid
        else:
            lo = mid
    return hi, True


def _flight_leg(leap, tau, hip, far=False):
    """Leg joints in flight: (knee, ankle, toe, ok)."""
    L1, L2, L3 = leap.L1, leap.L2, leap.L3
    tr = leap._tr
    env = math.sin(math.pi * tau)
    if leap.flight_mode == "trailing":
        a1 = leap.phi - math.pi
        kf = tr["trail_kf"] * env * (0.8 if far else 1.0)
        kn, an, to = leg_fk(hip, a1, kf, 0.4 * kf, L1, L2, L3)
        return kn, an, to, min(kn[1], an[1], to[1]) >= -1e-9 * leap.L
    k = tr["flight"]
    if tau >= 1.0:
        land = leap._landing
        kn, an, to = leg_fk(hip, land["a1"], land["kf"], land["af"], L1, L2, L3)
        return kn, an, to, True
    a1, kf, af = (pchip(k["u"], k[name], tau) for name in ("a1", "kf", "af"))
    if far:
        a1, kf = a1 + RAD(9) * env, max(kf - RAD(10) * env, 0.0)
    x, ok = _ground_guard(hip, a1, kf, af, L1, L2, L3)
    kn, an, to = leg_fk(hip, a1, kf + x, af, L1, L2, L3)
    return kn, an, to, ok


def _arm_fk(sj, b1, ef, wf, L):
    elbow = _add(sj, _e(b1), UPPER_ARM * L)
    wrist = _add(elbow, _e(b1 + ef), FOREARM * L)
    hand = _add(wrist, _e(b1 + ef + wf), HAND * L)
    return elbow, wrist, hand


def _arm_lift(sj, b1, ef, wf, L):
    """Rotate the whole arm up just enough that elbow, wrist and hand stay above the ground."""
    floor = 0.02 * L

    def low(x):
        el, wr, ha = _arm_fk(sj, b1 + x, ef, wf, L)
        return min(el[1], wr[1], ha[1])
    if low(0.0) >= floor - 1e-12:
        return b1, _arm_fk(sj, b1, ef, wf, L)
    lo, hi = 0.0, None
    for j in range(1, 61):
        if low(RAD(3.0 * j)) >= floor:
            hi = RAD(3.0 * j)
            break
        lo = RAD(3.0 * j)
    if hi is None:
        return b1, _arm_fk(sj, b1, ef, wf, L)
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if low(mid) >= floor:
            hi = mid
        else:
            lo = mid
    return b1 + hi, _arm_fk(sj, b1 + hi, ef, wf, L)


def _shoulder_joint(hip, T, L):
    sp = _add(hip, _e(T), TRUNK * L)
    return (sp[0] + 0.05 * L * math.sin(T) - 0.04 * L * math.cos(T),
            sp[1] - 0.05 * L * math.cos(T) - 0.04 * L * math.sin(T))


def _crouch_trunk(leap):
    """Trunk angle in the crouch: low enough for the hands to reach the ground."""
    L = leap.L
    want = 0.90 * (UPPER_ARM + FOREARM) * L + 0.03 * L
    best, bt = None, None
    for i in range(0, 56):
        T = RAD(float(i))
        err = abs(_shoulder_joint(leap.hip_crouch_xy, T, L)[1] - want)
        if best is None or err < best:
            best, bt = err, T
    return _clamp(bt, RAD(4.0), RAD(50.0))


def _crouch_arm(leap, T0):
    """Arm angles with the palm on the ground under the shoulder (two-link IK, elbow back)."""
    L = leap.L
    sj = _shoulder_joint(leap.hip_crouch_xy, T0, L)
    r = 0.035 * L
    reach = (UPPER_ARM + FOREARM) * L
    wrist = (sj[0] + 0.10 * L, r)
    w = _sub(wrist, sj)
    D = math.hypot(*w)
    if D > 0.995 * reach:                    # ground out of reach: the arm hangs, nearly straight
        w = (w[0] / D * 0.995 * reach, w[1] / D * 0.995 * reach)
        D = 0.995 * reach
        wrist = _add(sj, w)
    D = max(D, abs(UPPER_ARM - FOREARM) * L + 1e-6)
    a = math.acos(_clamp((D * D + (UPPER_ARM * L) ** 2 - (FOREARM * L) ** 2) / (2 * D * UPPER_ARM * L), -1, 1))
    b1 = _ang(w) - a
    elbow = _add(sj, _e(b1), UPPER_ARM * L)
    b2 = _ang(_sub(wrist, elbow))
    ef = _wrap(b2 - b1)
    wf = _wrap(0.0 - b2) if wrist[1] < 2.5 * r else 0.3
    return b1, ef, wf


def _tracks(leap):
    """All tier-1 illustration key tracks, built once per leap."""
    th, phi = leap.theta, leap.phi
    T0 = _crouch_trunk(leap)
    T1 = min(th + RAD(13.0), RAD(80.0))
    b1c, efc, wfc = _crouch_arm(leap, T0)
    land = leap._landing
    a_to = phi - math.pi
    hd1 = min(th - RAD(22), RAD(40))
    push = dict(
        q=[0.0, 0.45, 0.75, 1.0],
        T=[T0, T0 + 0.25 * (T1 - T0), T0 + 0.70 * (T1 - T0), T1],
        b1=[b1c, RAD(-95), RAD(-45), T1 - RAD(38)],
        ef=[efc, RAD(75), RAD(60), RAD(28)],
        wf=[wfc, RAD(20), RAD(10), RAD(5)],
        nk=[RAD(42), RAD(34), RAD(22), RAD(12)],
        hd=[RAD(-6), RAD(0), RAD(8), hd1],
        arch=[0.11, 0.09, 0.05, 0.02],
    )
    flight = dict(
        u=[0.0, 0.16, 0.45, 0.80, 1.0],
        T=[T1, T1 - RAD(8), RAD(12), RAD(28), RAD(47)],
        a1=[a_to, a_to + RAD(8), RAD(-28), RAD(-30), land["a1"]],
        kf=[0.0, RAD(40), RAD(128), RAD(50), land["kf"]],
        af=[0.0, RAD(25), RAD(95), RAD(75), land["af"]],
        b1=[T1 - RAD(38), RAD(-8), RAD(-55), RAD(-28), RAD(-58)],
        ef=[RAD(28), RAD(35), RAD(72), RAD(30), RAD(24)],
        wf=[RAD(5), RAD(8), RAD(18), RAD(0), RAD(-10)],
        nk=[RAD(12), RAD(16), RAD(26), RAD(14), RAD(-8)],
        hd=[hd1, RAD(10), RAD(-2), RAD(-10), RAD(-18)],
        arch=[0.02, 0.03, 0.09, 0.06, 0.05],
    )
    trail_kf = min(RAD(70.0), max(KNEE_FLEX_MAX - (math.pi - phi), 0.0))
    return dict(T0=T0, T1=T1, push=push, flight=flight, trail_kf=trail_kf)


def _use_trailing(leap):
    leap.flight_mode = "trailing"
    T1 = leap._tr["T1"]
    leap._tr["flight"]["T"] = [T1, T1 - RAD(6), T1 - RAD(14), T1 - RAD(8), T1]


def _pose_anatomical(leap, t):
    L, L1, L2, L3 = leap.L, leap.L1, leap.L2, leap.L3
    if leap.settle and t > leap.t_land:
        return _pose_settle(leap, t)
    hip, phase, p, q, tau = hip_at(leap, t)
    tr = leap._tr
    sh = (FAR_SHIFT * L, 0.0)
    ok = True
    if phase == "pushoff":
        toe = (0.0, 0.0)
        ankle, knee = _pushoff_leg(leap, hip, p, leap.phi)
        k = tr["push"]

        def g(name):
            return pchip(k["q"], k[name], q)
        env = 0.0
        fknee, fankle, ftoe = _add(knee, sh), _add(ankle, sh), sh
    else:
        k = tr["flight"]

        def g(name):
            return pchip(k["u"], k[name], tau)
        knee, ankle, toe, ok = _flight_leg(leap, tau, hip)
        fknee, fankle, ftoe, ok2 = _flight_leg(leap, tau, _add(hip, sh), far=True)
        ok = ok and ok2
        if tau >= 1.0:
            if abs(toe[1]) < 1e-9 * L:
                toe = (toe[0], 0.0)
            if abs(ftoe[1]) < 1e-9 * L:
                ftoe = (ftoe[0], 0.0)
        env = math.sin(math.pi * tau) if tau < 1.0 else 0.0
    T = g("T")
    sp = _add(hip, _e(T), TRUNK * L)
    sj = _shoulder_joint(hip, T, L)
    ef, wf = g("ef"), g("wf")
    b1, (elbow, wrist, hand) = _arm_lift(sj, g("b1"), ef, wf, L)
    fsj = _add(sj, sh)
    _, (felbow, fwrist, fhand) = _arm_lift(fsj, b1 + RAD(10) * env, ef, wf, L)
    head = _add(_add(sp, _e(T + g("nk")), NECK * L), _e(T), 0.03 * L)
    return dict(phase=phase, t=t, tau=tau, hip=hip, knee=knee, ankle=ankle, toe=toe, far_hip=_add(hip, sh),
                far_knee=fknee, far_ankle=fankle, far_toe=ftoe, shoulder=sp, shoulder_joint=sj, elbow=elbow,
                wrist=wrist, hand=hand, far_shoulder=fsj, far_elbow=felbow, far_wrist=fwrist, far_hand=fhand,
                head=head, trunk=T, arch=g("arch"), head_dir=g("hd"), leg_ok=ok, _nk=g("nk"))


def _arm_angles(J):
    b1 = _ang(_sub(J["elbow"], J["shoulder_joint"]))
    b2 = _ang(_sub(J["wrist"], J["elbow"]))
    b3 = _ang(_sub(J["hand"], J["wrist"]))
    return b1, _wrap(b2 - b1), _wrap(b3 - b2)


def _settle_legs(leap, w):
    """Hip and both legs during the settle, or None if a leg cannot reach."""
    A = leap._J_land
    e_out = 1.0 - (1.0 - _clamp(w, 0.0, 1.0)) ** 2
    hip = (_lerp(A["hip"][0], leap._hip_rest[0], e_out), _lerp(A["hip"][1], leap._hip_rest[1], e_out))
    fhip = (hip[0] + FAR_SHIFT * leap.L, hip[1])
    s = smooth(w / SETTLE_HEEL_DOWN)
    psi0 = _psi0(leap)
    near = leg_ik(hip, A["toe"], _lerp(leap._landing["psi"], psi0, s), leap.L1, leap.L2, leap.L3)
    psi_f = _ang(_sub(A["far_ankle"], A["far_toe"]))
    far = leg_ik(fhip, A["far_toe"], _lerp(psi_f, psi0, s), leap.L1, leap.L2, leap.L3)
    if near is None or far is None:
        return None
    return hip, near, fhip, far


def _plan_settle(leap):
    """True if the settle (planted feet, hip easing into the start crouch) is feasible."""
    if leap.flight_mode != "swing":
        return False
    leap._J_land = _pose_anatomical(leap, leap.t_land)
    leap._J_crouch = _pose_anatomical(leap, 0.0)
    leap._hip_rest = _add(leap._J_land["toe"], leap.hip_crouch_xy)
    if _settle_legs(leap, 0.0) is None:
        return False
    start = _pose_settle(leap, leap.t_land)     # must be the landing pose itself: no jump at touch-down
    if max(_dist(start[name], leap._J_land[name]) for name in LEG_POINTS + BODY_POINTS) > SETTLE_JOIN_TOL * leap.L:
        return False
    for i in range(33):
        r = _settle_legs(leap, i / 32.0)
        if r is None:
            return False
        hip, (ankle, knee), fhip, (fankle, fknee) = r
        for h, kn, an, to in ((hip, knee, ankle, leap._J_land["toe"]), (fhip, fknee, fankle, leap._J_land["far_toe"])):
            _, kf, af = leg_angles(h, kn, an, to)
            if kf < -1e-7 or af < -1e-7 or kf > KNEE_FLEX_MAX or af > ANKLE_FLEX_MAX:
                return False
            if min(kn[1], an[1], h[1]) < -1e-9 * leap.L:
                return False
    return True


def _pose_settle(leap, t):
    L = leap.L
    w = _clamp((t - leap.t_land) / SETTLE_S, 0.0, 1.0)
    s = smooth(w)
    A, B = leap._J_land, leap._J_crouch
    hip, (ankle, knee), fhip, (fankle, fknee) = _settle_legs(leap, w)
    T = _lerp(A["trunk"], B["trunk"], s)
    sp = _add(hip, _e(T), TRUNK * L)
    sj = _shoulder_joint(hip, T, L)
    a0, a1 = _arm_angles(A), _arm_angles(B)
    b1, ef, wf = (a0[i] + _wrap(a1[i] - a0[i]) * s for i in range(3))
    b1, (elbow, wrist, hand) = _arm_lift(sj, b1, ef, wf, L)
    fsj = (sj[0] + FAR_SHIFT * L, sj[1])
    _, (felbow, fwrist, fhand) = _arm_lift(fsj, b1, ef, wf, L)
    nk = _lerp(A["_nk"], B["_nk"], s)
    head = _add(_add(sp, _e(T + nk), NECK * L), _e(T), 0.03 * L)
    return dict(phase="landed", t=t, tau=1.0, hip=hip, knee=knee, ankle=ankle, toe=A["toe"], far_hip=fhip,
                far_knee=fknee, far_ankle=fankle, far_toe=A["far_toe"], shoulder=sp, shoulder_joint=sj,
                elbow=elbow, wrist=wrist, hand=hand, far_shoulder=fsj, far_elbow=felbow, far_wrist=fwrist,
                far_hand=fhand, head=head, trunk=T, arch=_lerp(A["arch"], B["arch"], s),
                head_dir=A["head_dir"] + _wrap(B["head_dir"] - A["head_dir"]) * s, leg_ok=True, _nk=nk)


# =============================================================================================
# tier 2 'adapted': closed-form leg with a fold fraction u (toe fixed, lengths exact)
# =============================================================================================
def _r_reach_min(L1, L2, L3):
    """Smallest hip-toe distance the three segments can fold to."""
    return max(0.0, 2.0 * max(L1, L2, L3) - (L1 + L2 + L3))


def _r_leg_ik(H, u, L1, L2, L3, heel_guard=True):
    """Ankle and knee RELATIVE TO THE TOE for a hip at H (relative to the toe), or None.

    The foot bend b = (toe->ankle direction) - (toe->hip direction) runs from 'knee folded as
    far as the segments allow' (u = 0) to the smaller of 'knee straight' and 'heel level with
    the toe' (u = 1). The knee is always on the forward side, so it never hyper-extends.
    """
    s = math.hypot(*H)
    Ltot = L1 + L2 + L3
    if s > Ltot * (1 + 1e-12) or s < _r_reach_min(L1, L2, L3) * (1 - 1e-12) or s < 1e-12:
        return None
    psi = math.atan2(H[1], H[0])

    def bend_for(D):
        return math.acos(_clamp((s * s + L3 * L3 - D * D) / (2.0 * s * L3), -1.0, 1.0))

    b_lo = bend_for(abs(L1 - L2))
    b_hi = bend_for(L1 + L2)
    if heel_guard:
        b_hi = min(b_hi, math.pi - psi)
    b = b_lo + u * max(b_hi - b_lo, 0.0)
    A = (L3 * math.cos(psi + b), L3 * math.sin(psi + b))
    wx, wy = H[0] - A[0], H[1] - A[1]
    D = math.hypot(wx, wy)
    if D < 1e-12:
        return A, (A[0] + L2, A[1])
    wx, wy = wx / D, wy / D
    along = (D * D + L2 * L2 - L1 * L1) / (2.0 * D)
    off = math.sqrt(max(L2 * L2 - along * along, 0.0))
    return A, (A[0] + along * wx + off * wy, A[1] + along * wy - off * wx)


def _flight_w(tau):
    return smooth(tau / 0.36), smooth((tau - 0.50) / 0.50)


def _r_hip_at(P, t):
    ux, uy = _e(P["theta"])
    if t <= P["t_push"]:
        dist = min(0.5 * P["accel"] * t * t, P["d"])
        return (P["hip0"][0] + dist * ux, P["hip0"][1] + dist * uy), dist / P["d"], None
    if t >= P["t_total"]:
        return P["hip_land"], 1.0, 1.0
    tf = t - P["t_push"]
    x0, y0 = P["hip_to"]
    return (x0 + P["v"] * ux * tf, y0 + P["v"] * uy * tf - 0.5 * G * tf * tf), 1.0, tf / P["t_flight"]


def _r_leg(P, hip, p, tau):
    """knee, ankle, toe, ok for a hip position; tau None = push-off."""
    L1, L2, L3, L = P["L1"], P["L2"], P["L3"], P["L"]
    if tau is None:
        toe = (0.0, 0.0)
        Hrel, u = hip, _lerp(P["u0"], P["u1"], smooth(p))
    else:
        w1, w2 = _flight_w(tau)
        reach = math.sin(math.pi * _clamp((tau - 0.55) / 0.45, 0.0, 1.0)) ** 2
        psi = P["phi"] + (P["psi_land"] - P["phi"]) * smooth((tau - 0.06) / 0.74)
        psi = min(psi + P["reach_rad"] * reach, RAD(172))
        s = L * (1 - w1) + P["s_tuck"] * (w1 - w2) + P["s_land"] * w2
        s = min(s, hip[1] / max(math.sin(psi), 1e-9))      # the toe never reaches below the ground
        s = min(max(s, 1.0005 * _r_reach_min(L1, L2, L3)), L)
        u = P["u1"] * (1 - w1) + P["u_tuck"] * (w1 - w2) + P["u_land"] * w2
        Hrel = (s * math.cos(psi), s * math.sin(psi))
        toe = (hip[0] - Hrel[0], hip[1] - Hrel[1])
        if tau >= 1.0 and abs(toe[1]) < 1e-9 * L:
            toe = (toe[0], 0.0)     # rounding dust only
    r = _r_leg_ik(Hrel, u, L1, L2, L3, P["heel_guard"])
    ok = r is not None
    if not ok:      # stand-in, never a crash; such a candidate is never accepted (lengths not kept)
        f = math.hypot(*Hrel) / L
        a = math.atan2(Hrel[1], Hrel[0])
        r = ((L3 * f * math.cos(a), L3 * f * math.sin(a)), ((L3 + L2) * f * math.cos(a), (L3 + L2) * f * math.sin(a)))
    return _add(toe, r[1]), _add(toe, r[0]), toe, ok


def _r_score(P, n_push=48, n_flight=64):
    """Sample one candidate: (ik_ok, ground_ok, limits_ok, crouch_ok, depth)."""
    L = P["L"]
    ground_ok = limits_ok = crouch_ok = True
    depth = 0.0
    ts = [P["t_push"] * i / n_push for i in range(n_push + 1)] + \
         [P["t_push"] + P["t_flight"] * i / n_flight for i in range(1, n_flight + 1)]
    ux, uy = _e(P["theta"])
    q = -(P["hip0"][0] * ux + P["hip0"][1] * uy)      # where the hip passes closest to the toe
    if 0.0 < q < P["d"]:
        ts.append(math.sqrt(2.0 * q / P["accel"]))
    for i, t in enumerate(ts):
        hip, p, tau = _r_hip_at(P, t)
        knee, ankle, toe, ok = _r_leg(P, hip, p, tau)
        if not ok:
            return False, False, False, False, 9.0
        low = min(knee[1], ankle[1], toe[1])
        depth = max(depth, -low / L)
        if low < -1e-9 * L or (tau is None and knee[1] < 0.004 * L) or hip[1] < 0.02 * L:
            ground_ok = False
        _, kf, af = leg_angles(hip, knee, ankle, toe)
        if (kf > R_KNEE_FLEX_MAX - R_LIMIT_MARGIN or af > R_ANKLE_FLEX_MAX - R_LIMIT_MARGIN
                or kf < -1e-6 or af < -1e-6):
            limits_ok = False
        if i == 0 and (knee[0] <= hip[0] + 0.05 * L or hip[0] > 0.02 * L or knee[1] < 0.08 * L):
            crouch_ok = False
    return True, ground_ok, limits_ok, crouch_ok, depth


def _r_plan(leap):
    """The tier-2 pose plan (a dict), or None when the leg cannot be posed with the toe fixed."""
    L1, L2, L3, L = leap.L1, leap.L2, leap.L3, leap.L
    theta, c, d, rng = leap.theta, leap.c, leap.d, leap.range_m
    rmin = _r_reach_min(L1, L2, L3)
    base = dict(L1=L1, L2=L2, L3=L3, L=L, theta=theta, d=d, v=leap.v, accel=leap.accel, t_push=leap.t_push,
                t_flight=leap.t_flight, t_total=leap.t_land)

    def candidate(delta, u0, u1):
        P = dict(base, u0=u0, u1=u1, heel_guard=True, phi=theta + delta)
        phi = P["phi"]
        hip_to = (L * math.cos(phi), L * math.sin(phi))
        P["hip_to"] = hip_to
        P["hip0"] = (hip_to[0] - d * math.cos(theta), hip_to[1] - d * math.sin(theta))
        P["hip_land"] = (hip_to[0] + rng, hip_to[1])
        h = hip_to[1]
        s_land = math.hypot(h, min(R_LAND_FWD * L, 0.9 * L * abs(math.cos(phi))))
        s_land = max(min(max(s_land, 1.02 * rmin), 0.9995 * L), h)
        P["s_land"] = s_land
        P["psi_land"] = math.pi - math.asin(min(h / s_land, 1.0))
        P["s_tuck"] = min(max(0.50 * L, 1.10 * rmin), L)
        P["u_tuck"], P["u_land"] = 0.25, 0.60
        P["reach_rad"] = RAD(10)
        return P

    phi_a = math.acos(_clamp((1 - c) * math.cos(theta) - R_HIP_SETBACK, -1.0, 1.0))
    phi_b = math.asin(min(R_HIP_HEIGHT_PER_SEG * max(L1, L2) / L + (1 - c) * math.sin(theta), 1.0))
    d_mono = math.acos(1 - c)             # up to here the hip-toe distance only grows
    d_max = math.acos((1 - c) / 2.0)      # beyond here the hip would have to start farther than L
    delta0 = min(max(phi_a - theta, phi_b - theta, R_DELTA_MIN), 0.9 * d_mono)
    strict_d = [_lerp(delta0, 0.9 * d_mono, j / 4.0) for j in range(5)]
    all_d = strict_d + [delta0 * f for f in (0.75, 0.5, 0.25)] + \
        [_lerp(0.9 * d_mono, 0.985 * d_max, j / 6.0) for j in range(1, 7)]
    for dl in strict_d:
        for u0, u1 in R_FOOT_U[:4]:
            P = candidate(dl, u0, u1)
            if all(_r_score(P)[:4]):
                return P
    for dl in all_d:
        for u0, u1 in R_FOOT_U:
            P = candidate(dl, u0, u1)
            ik_ok, ground_ok, _, _, _ = _r_score(P)
            if ik_ok and ground_ok:
                return P
    return None


def _key4(q, tau, crouch, takeoff_v, mid, land):
    """Blend four keyframes: crouch -> take-off in push-off (tau None), then tuck and landing."""
    if tau is None:
        return _lerp(crouch, takeoff_v, smooth(q))
    w1, w2 = _flight_w(tau)
    return takeoff_v * (1 - w1) + mid * (w1 - w2) + land * w2


def _body_scalars(leap, q, tau):
    """Trunk, head and arm parameters for tiers 2 and 3. ILLUSTRATION ONLY."""
    theta = leap.theta
    tr_to = _clamp(theta + RAD(6), RAD(15), RAD(80))
    tr_mid = _clamp(0.55 * theta, RAD(8), RAD(40))
    return dict(
        trunk=_key4(q, tau, R_TRUNK_CROUCH, tr_to, tr_mid, R_TRUNK_LAND),
        arch=_key4(q, tau, 0.17, 0.03, 0.13, 0.09),
        head=_key4(q, tau, RAD(-4), tr_to - RAD(38), tr_mid - RAD(30), RAD(-14)),
        neck=_key4(q, tau, RAD(38), RAD(12), RAD(22), RAD(-8)),
        arm=_key4(q, tau, RAD(-84), tr_to - RAD(48), RAD(-42), RAD(-40)),
        elbow=_key4(q, tau, RAD(12), RAD(24), RAD(50), RAD(28)),
    )


def _pose_simple(leap, t):
    """Tiers 2 and 3: simple leg, continuous-by-construction body with clamped arms."""
    L, L1, L2, L3 = leap.L, leap.L1, leap.L2, leap.L3
    hip, phase, p, q, tau = hip_at(leap, t)
    ok = True
    if leap.tier == "adapted":
        knee, ankle, toe, ok = _r_leg(leap._P, hip, p, None if phase == "pushoff" else tau)
    else:
        if phase == "pushoff":      # straight leg, the toe slides along the ground to the origin
            toe = (hip[0] - math.sqrt(max(L * L - hip[1] ** 2, 0.0)), 0.0)
            u = ((hip[0] - toe[0]) / L, (hip[1] - toe[1]) / L)
        else:                       # rigid leg trailing along the take-off direction
            u = _e(leap.theta)
            toe = (hip[0] - L * u[0], hip[1] - L * u[1])
            if abs(toe[1]) < 1e-9 * L:
                toe = (toe[0], 0.0)
        knee, ankle = _add(hip, u, -L1), _add(hip, u, -(L1 + L2))
    b = _body_scalars(leap, q, None if phase == "pushoff" else tau)
    T = b["trunk"]
    sp = _add(hip, _e(T), R_TRUNK * L)
    sj = _add(sp, _e(T - math.pi / 2), 0.05 * L)
    head = _add(sp, _e(T + b["neck"]), R_NECK * L)
    sh = (FAR_SHIFT * L, 0.0)
    fsj = _add(sj, sh)
    floor = 0.02 * L
    arms = []
    for origin, da in ((sj, 0.0), (fsj, RAD(14))):
        ua = b["arm"] + da
        elbow = _add(origin, _e(ua), R_UPPER_ARM * L)
        wrist = _add(elbow, _e(ua + b["elbow"]), R_FOREARM * L)
        hand = _add(wrist, _e(ua + b["elbow"] + RAD(14)), R_HAND * L)
        arms.append(tuple((pt[0], max(pt[1], floor)) for pt in (elbow, wrist, hand)))
    (elbow, wrist, hand), (felbow, fwrist, fhand) = arms
    return dict(phase=phase, t=t, tau=tau, hip=hip, knee=knee, ankle=ankle, toe=toe, far_hip=_add(hip, sh),
                far_knee=_add(knee, sh), far_ankle=_add(ankle, sh), far_toe=_add(toe, sh), shoulder=sp,
                shoulder_joint=sj, elbow=elbow, wrist=wrist, hand=hand, far_shoulder=fsj, far_elbow=felbow,
                far_wrist=fwrist, far_hand=fhand, head=head, trunk=T, arch=b["arch"], head_dir=b["head"],
                leg_ok=ok)


# =============================================================================================
# tail (all tiers): keyed base direction and curl, evaluated later in time toward the tip
# =============================================================================================
def _tail_keys(leap, t):
    t = _clamp(t, 0.0, leap.t_end)
    A, C = TAIL_A, TAIL_C
    if t <= leap.t_push:
        w = smooth(t / leap.t_push)
        return _lerp(A[0], A[1], w), _lerp(C[0], C[1], w)
    if t <= leap.t_land:
        tau = (t - leap.t_push) / leap.t_flight
        w1, w2 = _flight_w(tau)
        return (A[1] * (1 - w1) + A[2] * (w1 - w2) + A[3] * w2, C[1] * (1 - w1) + C[2] * (w1 - w2) + C[3] * w2)
    w = smooth((t - leap.t_land) / SETTLE_S)
    return _lerp(A[3], A[0], w), _lerp(C[3], C[0], w)


def _tail(leap, J, t, nseg):
    L, T = leap.L, J["trunk"]
    base = _add(_add(J["hip"], _e(T), -0.10 * L), _n(T), 0.05 * L)
    base = (base[0], max(base[1], 0.0))
    # The lag runs on a clock on which the push-off lasts at least TAIL_PUSH_SHARE of the flight
    # (S >= 1 stretches it). With S = 1 this is simply t - lag * sg. Without the stretch a very
    # short push-off (large k) would make the whole whip play out in the first frame of flight.
    S = max(1.0, TAIL_PUSH_SHARE * leap.t_flight / leap.t_push)
    lag = TAIL_LAG_PUSH * S * leap.t_push + TAIL_LAG_FLIGHT * leap.t_flight
    chi = S * t if t <= leap.t_push else S * leap.t_push + (t - leap.t_push)
    seg = TAIL * L / nseg
    floor = TAIL_FLOOR * L
    pts = [base]
    for i in range(nseg):
        sg = (i + 0.5) / nseg
        x = chi - lag * sg
        a0, c0 = _tail_keys(leap, x / S if x <= S * leap.t_push else leap.t_push + (x - S * leap.t_push))
        nxt = _add(pts[-1], _e(a0 + c0 * sg), seg)
        pts.append((nxt[0], max(nxt[1], floor)))
    return pts


# =============================================================================================
# public: plan, pose, validate
# =============================================================================================
LEG_POINTS = ("hip", "knee", "ankle", "toe", "far_hip", "far_knee", "far_ankle", "far_toe")
BODY_POINTS = ("shoulder", "shoulder_joint", "elbow", "wrist", "hand", "far_shoulder", "far_elbow", "far_wrist",
               "far_hand", "head")


def pose(leap, t, tail_seg=TAIL_SEG):
    """All points at time t (s after the start of push-off; clamped to [0, leap.t_end]).

    Returns a dict: phase ('pushoff' | 'flight' | 'landed'; the settle is part of 'landed'),
    t, tau, the points in LEG_POINTS and BODY_POINTS as (x, y) in m, tail (list of tail_seg + 1
    points), trunk and head_dir (rad), arch, knee_flex and ankle_flex (rad, near leg).
    """
    t = _clamp(float(t), 0.0, leap.t_end)
    J = _pose_anatomical(leap, t) if leap.tier == "anatomical" else _pose_simple(leap, t)
    J["tail"] = _tail(leap, J, t, tail_seg)
    _, J["knee_flex"], J["ankle_flex"] = leg_angles(J["hip"], J["knee"], J["ankle"], J["toe"])
    return J


_GROUND_POINTS = ("hip", "knee", "ankle", "toe", "far_knee", "far_ankle", "far_toe", "elbow", "wrist", "hand",
                  "far_elbow", "far_wrist", "far_hand", "head", "shoulder")
_POP_POINTS = ("knee", "ankle", "toe", "far_knee", "far_ankle", "far_toe", "wrist", "hand", "head")


def validate(leap):
    """Worst-case errors of the drawing over the whole clip, as a dict (lengths in units of L).

    Samples push-off at p = (i/96)^2 (97 instants), the flight at 385 uniform instants and the
    settle at 33. Keys: seg_err_L, toe_drift_L (push-off and settle), min_y_L, knee_flex_min,
    knee_flex_max, ankle_flex_min, ankle_flex_max (rad, near and far legs), pop_L (largest move
    of a leg joint, wrist, hand, head or tail tip relative to the hip between two flight
    samples), leg_ok.
    """
    L = leap.L
    w = dict(seg_err_L=0.0, toe_drift_L=0.0, min_y_L=math.inf, knee_flex_min=math.inf, knee_flex_max=-math.inf,
             ankle_flex_min=math.inf, ankle_flex_max=-math.inf, pop_L=0.0, leg_ok=True)

    def visit(J):
        w["leg_ok"] = w["leg_ok"] and J["leg_ok"]
        for pre in ("", "far_"):
            h, kn, an, to = J[pre + "hip"], J[pre + "knee"], J[pre + "ankle"], J[pre + "toe"]
            err = max(abs(_dist(h, kn) - leap.L1), abs(_dist(kn, an) - leap.L2), abs(_dist(an, to) - leap.L3))
            w["seg_err_L"] = max(w["seg_err_L"], err / L)
            _, kf, af = leg_angles(h, kn, an, to)
            w["knee_flex_min"], w["knee_flex_max"] = min(w["knee_flex_min"], kf), max(w["knee_flex_max"], kf)
            w["ankle_flex_min"], w["ankle_flex_max"] = min(w["ankle_flex_min"], af), max(w["ankle_flex_max"], af)
        low = min(min(J[name][1] for name in _GROUND_POINTS), min(p[1] for p in J["tail"]))
        w["min_y_L"] = min(w["min_y_L"], low / L)

    for i in range(97):
        J = pose(leap, leap.t_push * i / 96)
        visit(J)
        w["toe_drift_L"] = max(w["toe_drift_L"], math.hypot(*J["toe"]) / L,
                               _dist(J["far_toe"], (FAR_SHIFT * L, 0.0)) / L)
    prev = None
    for i in range(385):
        J = pose(leap, leap.t_land if i == 384 else leap.t_push + leap.t_flight * i / 384)
        visit(J)
        rel = [_sub(J[name], J["hip"]) for name in _POP_POINTS] + [_sub(J["tail"][-1], J["hip"])]
        if prev is not None:
            w["pop_L"] = max(w["pop_L"], max(_dist(a, b) for a, b in zip(rel, prev)) / L)
        prev = rel
    if leap.settle:
        for i in range(33):
            J = pose(leap, leap.t_land + SETTLE_S * i / 32)
            visit(J)
            w["toe_drift_L"] = max(w["toe_drift_L"], _dist(J["toe"], leap.toe_landing_xy) / L)
    return w


def passes(w, limits=True, toe_fixed=True, knee_max=KNEE_FLEX_MAX, ankle_max=ANKLE_FLEX_MAX):
    """True if a validate() result meets the hard rules (optionally without limits / fixed toe)."""
    ok = w["leg_ok"] and w["seg_err_L"] <= 1e-9 and w["min_y_L"] >= -1e-9 and w["pop_L"] <= POP_LIMIT
    if toe_fixed:
        ok = ok and w["toe_drift_L"] <= 1e-9
    if limits:
        ok = (ok and w["knee_flex_min"] >= -1e-7 and w["ankle_flex_min"] >= -1e-7
              and w["knee_flex_max"] <= knee_max + 1e-7 and w["ankle_flex_max"] <= ankle_max + 1e-7)
    return bool(ok)


def _try_anatomical(leap):
    found = _scan_phi(leap)
    if found is None:
        return False
    phi, landing = found
    leap._set_phi(phi)
    leap.tier, leap._landing = "anatomical", landing
    leap._tr = _tracks(leap)
    for mode in ("swing", "trailing"):
        leap.settle, leap.t_end = False, leap.t_land
        if mode == "trailing":
            _use_trailing(leap)
        else:
            leap.flight_mode = "swing"
        leap.toe_landing_xy = _pose_anatomical(leap, leap.t_land)["toe"]
        if mode == "swing" and _plan_settle(leap):
            leap.settle, leap.t_end = True, leap.t_land + SETTLE_S
        w = validate(leap)
        if passes(w):
            leap.validation = w
            return True
    return False


def _try_adapted(leap):
    leap.tier, leap.flight_mode, leap.settle, leap.t_end = "adapted", "swing", False, leap.t_land
    P = _r_plan(leap)
    if P is None:
        return False
    leap._set_phi(P["phi"])
    leap._P = P
    leap.toe_landing_xy = _pose_simple(leap, leap.t_land)["toe"]
    w = validate(leap)
    if passes(w, **TIER_RULES["adapted"]):
        leap.validation = w
        return True
    return False


def _make_diagram(leap):
    leap.tier, leap.flight_mode, leap.settle, leap.t_end = "diagram", "rigid", False, leap.t_land
    leap._set_phi(leap.theta)
    leap.toe_landing_xy = _pose_simple(leap, leap.t_land)["toe"]
    leap.validation = validate(leap)


@functools.lru_cache(maxsize=256)
def _plan(L1, L2, L3, mass_kg, c, k, theta):
    from leapsim import kinematics   # late import: kinematics delegates its drawing to this module

    leap = Leap(kinematics.solve_leap(L1, L2, L3, mass_kg, c, k, theta))
    if not _try_anatomical(leap):
        if not _try_adapted(leap):
            _make_diagram(leap)
    notes, short = [], []
    if abs(leap.crouch_hip_toe_per_L - leap.c) > CROUCH_NOTE_TOL:
        # "because a knee needs room in front of the hip" is said only where the knee is drawn there
        full, brief = ((CROUCH_NOTE, CROUCH_NOTE_SHORT) if leap.tier == "anatomical"
                       else (CROUCH_NOTE_PLAIN, CROUCH_NOTE_PLAIN_SHORT))
        notes.append(full.format(x=leap.crouch_hip_toe_per_L, c=leap.c, d_mm=leap.d * 1000.0))
        short.append(brief.format(x=leap.crouch_hip_toe_per_L, c=leap.c))
    if leap.tier == "adapted":
        notes.append(ADAPTED_NOTE)
        J = pose(leap, 0.0)
        if not crouch_reads_anatomical(J["hip"], J["knee"], J["ankle"], leap.L):
            notes.append(KNEE_BEHIND_NOTE)
    if leap.tier == "diagram":
        notes.append(DIAGRAM_NOTE)
    if leap.flight_mode == "trailing":
        notes.append(TRAILING_NOTE)
    leap.notes = notes
    leap.notes_short = short + notes[len(short):]
    leap.settle_note = SETTLE_NOTE if leap.settle else None
    return leap


def plan_leap(L1, L2, L3, mass_kg, c, k, theta):
    """Plan the drawing of one leap (cached). Returns a Leap; never raises for a physical leap.

    L1, L2, L3 in m, mass in kg, c crouch fraction (ASSUMPTION), k mean push-off force in body
    weights, theta take-off angle in rad. Every number is kinematics.solve_leap(...), held in
    leap.numbers; the plan only decides how the animal is drawn (tier, phi, landing, settle).
    """
    return _plan(float(L1), float(L2), float(L3), float(mass_kg), float(c), float(k), float(theta))


# =============================================================================================
# shapes: the single source of truth for painting. Every shape is a closed polygon in metres.
# =============================================================================================
def _arc(c, r, a0, a1, n):
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + 1)]


def _circle(c, r, n):
    return _arc(c, r, 0.0, 2 * math.pi, n)[:-1]


def _capsule(p, q, r1, r2, n):
    """Tapered capsule: circle r1 at p, circle r2 at q, joined by the outer tangents (2n + 2 points)."""
    dist = _dist(p, q)
    if dist <= abs(r1 - r2) + 1e-12:      # one circle swallows the other: same point count
        c, r = (p, r1) if r1 >= r2 else (q, r2)
        return _circle(c, r, 2 * n + 2)
    a = _ang(_sub(q, p))
    gam = math.acos(_clamp((r1 - r2) / dist, -1.0, 1.0))
    return _arc(p, r1, a + gam, a + 2 * math.pi - gam, n) + _arc(q, r2, a - gam, a + gam, n)


def _bezier(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def _normals(pts):
    """(left normals, unit tangents) of a centre line: central differences, one-sided at the ends."""
    n = len(pts)
    nrm, tan = [], []
    for i in range(n):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        m = max(math.hypot(dx, dy), 1e-15)
        tan.append((dx / m, dy / m))
        nrm.append((-dy / m, dx / m))
    return nrm, tan


def _ribbon(pts, up, down, ncap):
    """Closed outline around a centre line with half-widths up (left side) and down (right side)."""
    nrm, tan = _normals(pts)
    left = [_add(p, nv, u) for p, nv, u in zip(pts, nrm, up)]
    right = [_add(p, nv, -dn) for p, nv, dn in zip(pts, nrm, down)]
    out = list(left)
    for end, sign in ((-1, 1.0), (0, -1.0)):
        if end == 0:
            out += right[::-1]
        c, a = pts[end], _ang(tan[end])
        r1, r2 = up[end], down[end]
        mid = _add(c, nrm[end], 0.5 * (r1 - r2))
        out += [_add(mid, _e(a + sign * math.pi / 2 - math.pi * i / ncap), 0.5 * (r1 + r2)) for i in range(1, ncap)]
    return out


def _leg_shapes(leap, D, prefix, J, far, fills, layer, tdir, tnrm):
    L, L1, L2, L3 = leap.L, leap.L1, leap.L2, leap.L3
    pre = "far_" if far else ""
    hip, knee, ankle, toe = J[pre + "hip"], J[pre + "knee"], J[pre + "ankle"], J[pre + "toe"]
    r_hip = min(0.150 * L, 0.75 * L1 + 0.02 * L)
    r_knee = min(0.064 * L, 0.5 * max(L1, L2) + 0.01 * L)
    r_ank = min(0.040 * L, 0.5 * L3 + 0.006 * L, 0.5 * L2 + 0.006 * L)
    r_toe = min(0.026 * L, 0.45 * L3 + 0.004 * L)
    # foot: the measured toe point lies ON THE SOLE; the thickness is on the dorsal side
    fd = _ang(_sub(toe, ankle))
    dors = _n(fd)       # the dorsal side is the left of ankle -> toe in every pose (never flipped: no jump)
    g = _clamp((0.05 * L - toe[1]) / (0.05 * L), 0.0, 1.0)      # 1 = toe on the ground
    up = (g * 0.0 + (1 - g) * dors[0], g * 1.0 + (1 - g) * dors[1])
    m = max(math.hypot(*up), 1e-12)
    toe_c = _add(toe, (up[0] / m, up[1] / m), r_toe)
    dl = _clamp(0.9 * L3, 0.07 * L, 0.16 * L)
    dd = fd + _wrap(0.0 - fd) * g + (1 - g) * RAD(-12)
    tip = _add(toe_c, _e(dd), dl)
    tip = (tip[0], max(tip[1], 0.018 * L))
    haunch = _add(_add(hip, tnrm, 0.035 * L), tdir, -0.02 * L)
    return [
        (f"{prefix}_thigh", _capsule(haunch, knee, r_hip, r_knee, D["cap_big"]), fills[0], layer, True),
        (f"{prefix}_shank", _capsule(knee, ankle, 0.97 * r_knee, 0.95 * r_ank, D["cap"]), fills[1], layer, True),
        (f"{prefix}_foot", _capsule(ankle, toe_c, r_ank, r_toe, D["cap"]), fills[2], layer, True),
        (f"{prefix}_digits", _capsule(toe_c, tip, r_toe, 0.018 * L, D["cap"]), fills[2], layer, True),
    ]


def _arm_shapes(L, D, prefix, sj, elbow, wrist, hand, fills, layer):
    return [
        (f"{prefix}_upper", _capsule(sj, elbow, 0.075 * L, 0.048 * L, D["cap"]), fills[0], layer, True),
        (f"{prefix}_fore", _capsule(elbow, wrist, 0.048 * L, 0.032 * L, D["cap"]), fills[1], layer, True),
        (f"{prefix}_hand", _capsule(wrist, hand, 0.032 * L, 0.020 * L, D["cap"]), fills[2], layer, True),
    ]


def _build(leap, t, coat, detail):
    """(shapes with unrounded points, pose). Same ids and point counts in every frame."""
    if coat not in COATS:
        raise ValueError(f"coat must be one of {COATS}, got {coat!r}")
    if detail not in DETAIL:
        raise ValueError(f"detail must be one of {tuple(DETAIL)}, got {detail!r}")
    D = DETAIL[detail]
    L = leap.L
    J = pose(leap, t, D["tail"])
    S = []
    T = J["trunk"]
    tdir, tnrm = _e(T), _n(T)

    # layer 0: tail
    tp = J["tail"]
    n = len(tp) - 1
    wd = [L * _interp(i / n, (0, 0.06, 0.3, 0.85, 1.0), (0.050, 0.066, 0.074, 0.074, 0.055)) for i in range(n + 1)]
    nrm, tan = _normals(tp)
    left = [_add(p, nv, w) for p, nv, w in zip(tp, nrm, wd)]
    right = [_add(p, nv, -w) for p, nv, w in zip(tp, nrm, wd)]
    a = _ang(tan[-1])
    tip = [_add(tp[-1], _e(a + math.pi / 2 - math.pi * j / 4), wd[-1]) for j in range(1, 4)]
    if coat == "ringtail":
        for i in range(n):
            poly = [left[i], left[i + 1]] + (tip if i == n - 1 else []) + [right[i + 1], right[i]]
            S.append((f"tail_{i}", poly, "ring_dark" if (i % 2 == 1 or i == n - 1) else "ring_light", 0, True))
    else:
        S.append(("tail", left + tip + right[::-1], "fur", 0, True))

    # layer 1: far-side limbs
    S += _arm_shapes(L, D, "far_arm", J["far_shoulder"], J["far_elbow"], J["far_wrist"], J["far_hand"],
                     ("fur_far", "fur_far", "skin_far"), 1)
    S += _leg_shapes(leap, D, "far_leg", J, True, ("fur_far", "fur_far", "skin_far"), 1, tdir, tnrm)

    # layer 2: body
    hip, sp, head = J["hip"], J["shoulder"], J["head"]
    p0 = _add(_add(hip, tnrm, 0.03 * L), tdir, -0.03 * L)
    p3 = _add(sp, tnrm, 0.02 * L)
    bow = 1.33 * J["arch"] * TRUNK * L
    c1 = _add(_add(p0, _sub(p3, p0), 0.33), tnrm, bow)
    c2 = _add(_add(p0, _sub(p3, p0), 0.67), tnrm, bow)
    m = D["spine"]
    spine = _bezier(p0, c1, c2, p3, m)
    us = [i / m for i in range(m + 1)]
    up = [L * _interp(u, (0, 0.25, 0.6, 1.0), (0.130, 0.145, 0.135, 0.110)) for u in us]
    dn = [L * _interp(u, (0, 0.25, 0.6, 1.0), (0.140, 0.190, 0.195, 0.145)) for u in us]
    S.append(("torso", _ribbon(spine, up, dn, 4), "fur", 2, True))
    hd = J["head_dir"]
    hx, hy = _e(hd), _n(hd)
    H = HEAD * L

    def hp(x, y):
        return (head[0] + H * (x * hx[0] + y * hy[0]), head[1] + H * (x * hx[1] + y * hy[1]))

    S.append(("neck", _capsule(_add(sp, tdir, -0.02 * L), hp(-0.10, 0.0), 0.135 * L, 0.33 * H, D["cap_big"]),
              "fur", 2, True))
    S.append(("ear", [hp(-0.30, 0.18), hp(-0.36, 0.42), hp(-0.30, 0.60), hp(-0.20, 0.66), hp(-0.08, 0.58),
                      hp(0.02, 0.40), hp(0.02, 0.20)], "face", 2, True))
    S.append(("skull", _circle(head, 0.37 * H, D["circ"]), "face", 2, True))
    S.append(("muzzle", _capsule(hp(0.22, -0.10), hp(0.74, -0.17), 0.235 * H, 0.085 * H, D["cap_big"]),
              "face", 2, True))

    # layer 3: markings (no stroke)
    nrm_s, _ = _normals(spine)
    lo_edge = [_add(p, nv, -w) for p, nv, w in zip(spine, nrm_s, dn)]
    hi_edge = [_add(p, nv, -w * _interp(u, (0, 0.3, 1.0), (0.75, 0.42, 0.10)))
               for p, nv, w, u in zip(spine, nrm_s, dn, us)]
    k0 = max(1, int(round(0.19 * m)))
    S.append(("belly", hi_edge[k0:] + lo_edge[k0:][::-1], "belly", 3, False))
    hi2 = [_add(p, nv, w) for p, nv, w in zip(spine, nrm_s, up)]
    lo2 = [_add(p, nv, w * _interp(u, (0, 0.15, 0.8, 1.0), (0.9, 0.25, 0.15, 0.6)))
           for p, nv, w, u in zip(spine, nrm_s, up, us)]
    S.append(("saddle", hi2[1:m] + lo2[1:m][::-1], "back", 3, False))
    throat0 = _add(_add(sp, tnrm, -0.07 * L), tdir, -0.01 * L)
    S.append(("throat", _capsule(throat0, hp(-0.05, -0.22), 0.07 * L, 0.20 * H, D["cap"]), "belly", 3, False))
    S.append(("ear_inner", [hp(-0.27, 0.26), hp(-0.30, 0.44), hp(-0.24, 0.55), hp(-0.14, 0.52), hp(-0.06, 0.38),
                            hp(-0.06, 0.26)], "ear_inner", 3, False))
    S.append(("face", _circle(head, 0.355 * H, D["circ"]), "face", 3, False))
    S.append(("muzzle_top", _capsule(hp(0.22, -0.10), hp(0.74, -0.17), 0.222 * H, 0.075 * H, D["cap_big"]),
              "face", 3, False))
    crown = _arc(head, 0.372 * H, hd + RAD(62), hd + RAD(215), D["small"])
    S.append(("crown", crown + [hp(-0.20, -0.06), hp(-0.10, 0.12), hp(0.02, 0.22)], "crown", 3, False))
    ns = D["small"]
    patch = [hp(0.12 + 0.165 * math.cos(b) + 0.05 * math.sin(b), 0.045 + 0.115 * math.sin(b) - 0.05 * math.cos(b))
             for b in (2 * math.pi * i / ns for i in range(ns))]
    S.append(("eye_patch", patch, "mask", 3, False))
    S.append(("eye", _circle(hp(0.12, 0.05), 0.068 * H, D["small"]), "eye", 3, False))
    S.append(("pupil", _circle(hp(0.13, 0.05), 0.032 * H, D["tiny"]), "mask", 3, False))
    S.append(("snout_dark", _capsule(hp(0.52, -0.09), hp(0.74, -0.14), 0.07 * H, 0.06 * H, 2), "crown", 3, False))
    S.append(("nose", _circle(hp(0.77, -0.165), 0.082 * H, D["tiny"] + 2), "mask", 3, False))

    # layer 4: near leg, layer 5: near arm
    S += _leg_shapes(leap, D, "leg", J, False, ("fur", "fur_limb", "skin"), 4, tdir, tnrm)
    S += _arm_shapes(L, D, "arm", J["shoulder_joint"], J["elbow"], J["wrist"], J["hand"],
                     ("fur", "fur_limb", "skin"), 5)

    out = []
    if "shadow" not in D["drop"]:
        s = 1.0 / (1.0 + 0.35 * max(hip[1] / L - 0.5, 0.0))      # shrinks with height, constant alpha
        cx = 0.5 * (hip[0] + sp[0])
        shadow = [(cx + 0.75 * L * s * math.cos(b), -0.035 * L + 0.035 * L * s * math.sin(b))
                  for b in (2 * math.pi * i / 12 for i in range(12))]
        out.append(dict(id="shadow", kind="polygon", layer=-1, stroke=False, fill="shadow", points=shadow,
                        alpha=SHADOW_ALPHA))
    for sid, poly, fill, layer, stroke in S:
        if sid in D["drop"]:
            continue
        # clamp, never clip: the point count of a shape must not change
        out.append(dict(id=sid, kind="polygon", layer=layer, stroke=stroke, fill=fill,
                        points=[(x, max(y, 0.0)) for x, y in poly]))
    return out, J


def shapes(leap, t, coat="ringtail", detail="full"):
    """The filled shapes of the animal at time t: an ordered list of dicts.

    Each: {id, kind: 'polygon', layer, stroke (bool), fill (a colour role), points [[x, y], ...]
    in metres rounded to 6 decimals, and alpha for the shadow only}. Ids, order and point
    counts are the same in every frame of one (coat, detail). Paint by the painter rule (see
    paint_matplotlib): layers ascending; in each layer stroke first, then fill.
    """
    out, _ = _build(leap, t, coat, detail)
    for s in out:
        s["points"] = [[round(x, NDIGITS), round(y, NDIGITS)] for x, y in s["points"]]
    return out


def base_key_times(leap, detail="full"):
    """The fixed grid of key times (s): bunched toward take-off, exact take-off, landing and end."""
    D = DETAIL[detail]
    n = D["n_push"]
    xs = [i / (n - 1) for i in range(n)]
    ts = [leap.t_push * (2 * x - x * x) for x in xs]
    ts[-1] = leap.t_push
    ts += [leap.t_push + leap.t_flight * j / D["n_flight"] for j in range(1, D["n_flight"])] + [leap.t_land]
    if leap.settle:
        ts += [leap.t_land + SETTLE_S * j / D["n_settle"] for j in range(1, D["n_settle"])] + [leap.t_end]
    return ts


def _animal_points(leap, t, detail):
    sh, _ = _build(leap, t, "plain", detail)      # the coat changes colours and tail grouping, not positions
    return [p for s in sh if s["layer"] >= 0 for p in s["points"]]


def blend_error_L(leap, t0, t1, detail="full", p0=None, p1=None, pm=None):
    """How far (in leg lengths) the straight-line blend of the shapes at t0 and t1 is from the
    exact shapes half-way between them: the largest distance over all points of the animal."""
    p0 = _animal_points(leap, t0, detail) if p0 is None else p0
    p1 = _animal_points(leap, t1, detail) if p1 is None else p1
    pm = _animal_points(leap, 0.5 * (t0 + t1), detail) if pm is None else pm
    return max(math.hypot(0.5 * (a[0] + b[0]) - m[0], 0.5 * (a[1] + b[1]) - m[1]) for a, b, m in zip(p0, p1, pm)) / leap.L


@functools.lru_cache(maxsize=512)
def _key_times(leap, detail):
    tol = DETAIL[detail]["blend_tol"]
    base = base_key_times(leap, detail)
    pts = [_animal_points(leap, t, detail) for t in base]
    out = [base[0]]

    def refine(t0, t1, p0, p1, depth):
        tm = 0.5 * (t0 + t1)
        pm = _animal_points(leap, tm, detail)
        if depth < KEY_DEPTH_MAX and blend_error_L(leap, t0, t1, detail, p0, p1, pm) > tol:
            refine(t0, tm, p0, pm, depth + 1)
            out.append(tm)
            refine(tm, t1, pm, p1, depth + 1)

    for i in range(len(base) - 1):
        refine(base[i], base[i + 1], pts[i], pts[i + 1], 0)
        out.append(base[i + 1])
    return tuple(out)


def key_times(leap, detail="full"):
    """Times (s) of the stored poses: the base grid (exact take-off, landing and end), plus as
    many keys in between as a straight-line blend needs to stay within DETAIL[detail]["blend_tol"]
    leg lengths of the exact shapes (see KEY_DEPTH_MAX)."""
    return list(_key_times(leap, detail))


def pack(leap, coat="ringtail", detail="full", x_shift=None):
    """All key poses of one animal as a compact JSON-able dict.

    x_shift (m) is subtracted from every x; None uses the hip x at take-off, so x = 0 is the
    take-off point and x reads leap distance. Returns {template: [{id, layer, stroke, fill, n,
    alpha?}], unit_m: L / 3000, t: [...], phase: [...], hip: [[x, y], ...] (6 decimals), q:
    [flat integer list per key]}. A point in metres is hip + q * unit_m, shapes in template
    order, n points each. A player shows the last key with t <= T, or blends two neighbouring
    keys linearly point by point (same shape, same point); it computes no pose of its own.
    The keys are dense enough for that blend (key_times, blend_error_L). encode_pack() makes
    the compact form that is sent to the page.
    """
    if x_shift is None:
        x_shift = leap.hip_takeoff_xy[0]
    unit = leap.L / UNITS_PER_L
    template, ts, phases, hips, qs = None, key_times(leap, detail), [], [], []
    for t in ts:
        sh, J = _build(leap, t, coat, detail)
        if template is None:
            template = [dict({k: s[k] for k in ("id", "layer", "stroke", "fill")}, n=len(s["points"]),
                             **({"alpha": s["alpha"]} if "alpha" in s else {})) for s in sh]
        hx, hy = round(J["hip"][0] - x_shift, NDIGITS), round(J["hip"][1], NDIGITS)
        flat = []
        for s in sh:
            for x, y in s["points"]:
                flat.append(int(round((x - x_shift - hx) / unit)))
                flat.append(int(round((y - hy) / unit)))
        phases.append(J["phase"])
        hips.append([hx, hy])
        qs.append(flat)
    return dict(template=template, unit_m=unit, t=[round(t, 6) for t in ts], phase=phases, hip=hips, q=qs)


def unpack(packed, i):
    """Key pose i of a pack() result as a shapes() style list (x already shifted by x_shift)."""
    unit, (hx, hy), flat = packed["unit_m"], packed["hip"][i], packed["q"][i]
    out, j = [], 0
    for tpl in packed["template"]:
        pts = [[hx + flat[j + 2 * m] * unit, hy + flat[j + 2 * m + 1] * unit] for m in range(tpl["n"])]
        j += 2 * tpl["n"]
        s = dict(id=tpl["id"], kind="polygon", layer=tpl["layer"], stroke=tpl["stroke"], fill=tpl["fill"], points=pts)
        if "alpha" in tpl:
            s["alpha"] = tpl["alpha"]
        out.append(s)
    return out


def _varint_b64(values):
    import base64

    out = bytearray()
    for v in values:
        z = 2 * v if v >= 0 else -2 * v - 1          # zigzag: small numbers of either sign stay small
        while z >= 0x80:
            out.append((z & 0x7F) | 0x80)
            z >>= 7
        out.append(z)
    return base64.b64encode(bytes(out)).decode("ascii")


def _varint_unb64(text):
    import base64

    out, z, shift = [], 0, 0
    for byte in base64.b64decode(text):
        z |= (byte & 0x7F) << shift
        if byte & 0x80:
            shift += 7
        else:
            out.append(z // 2 if z % 2 == 0 else -(z + 1) // 2)
            z, shift = 0, 0
    return out


def encode_pack(packed):
    """A pack() result in its compact wire form (lossless): "q" is replaced by "q64", one text
    per key pose. Key 0 holds its integers, every later key the difference from the key before;
    each list is zigzag varint bytes in base64 ("enc": PACK_ENCODING). decode_pack() undoes it."""
    q = packed["q"]
    rows = [_varint_b64(q[0])] + [_varint_b64([b - a for a, b in zip(q[i - 1], q[i])]) for i in range(1, len(q))]
    out = {k: v for k, v in packed.items() if k != "q"}
    out.update(enc=PACK_ENCODING, q64=rows)
    return out


def decode_pack(wire):
    """The pack() dict back from encode_pack() output, exactly."""
    if wire.get("enc") != PACK_ENCODING:
        raise ValueError(f"unknown pack encoding {wire.get('enc')!r}")
    q, prev = [], None
    for text in wire["q64"]:
        row = _varint_unb64(text)
        if prev is not None:
            row = [a + b for a, b in zip(prev, row)]
        q.append(row)
        prev = row
    out = {k: v for k, v in wire.items() if k not in ("q64", "enc")}
    out["q"] = q
    return out


# =============================================================================================
# colours and the painter rule
# =============================================================================================
def _mix(c1, c2, w):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * w)) for x, y in zip(a, b))


def palette(theme="light", coat="ringtail", tint=None):
    """Colour of every role as '#rrggbb' for a theme ('light' | 'dark') and coat.

    tint: a model colour; the fur roles are mixed 45 % toward it (used for Model A and B).
    """
    if theme not in PALETTES:
        raise ValueError(f"theme must be one of {tuple(PALETTES)}, got {theme!r}")
    if coat not in COATS:
        raise ValueError(f"coat must be one of {COATS}, got {coat!r}")
    p = dict(PALETTES[theme])
    if coat == "plain":
        p.update(PLAIN_COAT)
    if tint:
        for role in TINT_ROLES:
            p[role] = _mix(p[role], tint, TINT_WEIGHT)
    return p


def line_px(leg_px):
    """Outline stroke width in pixels for a leg length in pixels (half of it shows outside the fill)."""
    return _clamp(LINE_PER_L * leg_px, LINE_MIN_PX, LINE_MAX_PX)


def paint_matplotlib(ax, shape_list, pal, line_px, zorder=10.0, dx=0.0):
    """Paint a shapes() list on a matplotlib axes by the painter rule; return the new artists.

    The rule (the canvas painter is the same): layers ascending; in each layer first stroke
    every shape that has stroke = true in the 'outline' colour with round joins, then fill
    every shape of the layer in its role colour with no edge. Only the outer outline of each
    layer survives, so limbs merge into one silhouette. line_px is the stroke width in pixels;
    dx (m) shifts the drawing in x.
    """
    from matplotlib.collections import PolyCollection

    lw = line_px * 72.0 / ax.figure.dpi
    layers = sorted({s["layer"] for s in shape_list})
    artists = []
    for li, layer in enumerate(layers):
        grp = [s for s in shape_list if s["layer"] == layer]
        polys = [[(x + dx, y) for x, y in s["points"]] for s in grp]
        stroked = [p for p, s in zip(polys, grp) if s["stroke"]]
        z = zorder + li * 0.02
        if stroked:
            artists.append(PolyCollection(stroked, closed=True, facecolors="none", edgecolors=pal["outline"],
                                          linewidths=lw, joinstyle="round", zorder=z))
        alpha = grp[0].get("alpha")
        artists.append(PolyCollection(polys, closed=True, facecolors=[pal[s["fill"]] for s in grp],
                                      edgecolors="none", linewidths=0, alpha=alpha, zorder=z + 0.01))
    for art in artists:
        ax.add_collection(art, autolim=False)
    return artists
