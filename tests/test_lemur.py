"""Tests for leapsim.lemur (SPEC M8): the drawn lemur obeys the model in every frame.

Committed segment table only; no data/, no network. Lengths in m, times in s, angles in rad.
"""

import json
import math
import random
import time

import pytest

from leapsim import G, flight, kinematics, lemur, reference, simvideo, takeoff

SIGNATURES = {
    "plan_leap": ["L1", "L2", "L3", "mass_kg", "c", "k", "theta"],
    "hip_at": ["leap", "t"],
    "pose": ["leap", "t", "tail_seg"],
    "validate": ["leap"],
    "shapes": ["leap", "t", "coat", "detail"],
    "key_times": ["leap", "detail"],
    "base_key_times": ["leap", "detail"],
    "blend_error_L": ["leap", "t0", "t1", "detail", "p0", "p1", "pm"],
    "encode_pack": ["packed"],
    "decode_pack": ["wire"],
    "crouch_reads_anatomical": ["hip", "knee", "ankle", "L"],
    "pack": ["leap", "coat", "detail", "x_shift"],
    "unpack": ["packed", "i"],
    "palette": ["theme", "coat", "tint"],
    "paint_matplotlib": ["ax", "shape_list", "pal", "line_px", "zorder", "dx"],
}
ANIMAL = reference.reference_animal()
MODELS = reference.solve_models(ANIMAL["L1_m"], ANIMAL["L2_m"], ANIMAL["L3_m"], ANIMAL["mass_kg"])
EXPECTED_PHI_DEG = {"force_limited": 68.4, "B": 70.0, "A": 70.6}     # from the design review
LEG = ("hip", "knee", "ankle", "toe")
JOINT_NAMES = lemur.LEG_POINTS + lemur.BODY_POINTS
KNEE_MAX, ANKLE_MAX = math.radians(150.0), math.radians(145.0)


def ref_leap(key, c=0.40):
    m = MODELS[key] if c == 0.40 else reference.solve_models(
        ANIMAL["L1_m"], ANIMAL["L2_m"], ANIMAL["L3_m"], ANIMAL["mass_kg"], c)[key]
    return lemur.plan_leap(ANIMAL["L1_m"], ANIMAL["L2_m"], ANIMAL["L3_m"], ANIMAL["mass_kg"], c, m["k"],
                           m["best_angle_rad"])


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def all_points(J):
    return [J[name] for name in JOINT_NAMES] + list(J["tail"])


def check_hard_rules(leap, n=60):
    """The rules every tier must meet, checked here independently of lemur.validate."""
    L, th = leap.L, leap.theta
    ux, uy = math.cos(th), math.sin(th)
    d = takeoff.pushoff_distance_m(leap.L1, leap.L2, leap.L3, leap.c)
    v = takeoff.takeoff_speed(d, leap.k, th)
    rng = flight.leap_range_m(v, th, 0.0)
    assert leap.d == d and leap.v == v and leap.range_m == rng
    x0, y0 = leap.hip_crouch_xy
    x1, y1 = leap.hip_takeoff_xy
    assert math.hypot(x1, y1) == pytest.approx(L, rel=1e-12)                     # straight leg at take-off
    assert dist(leap.hip_crouch_xy, leap.hip_takeoff_xy) == pytest.approx(d, rel=1e-12)
    assert leap.hip_landing_xy[0] - x1 == pytest.approx(rng, rel=1e-12) and leap.hip_landing_xy[1] == y1
    times = [leap.t_push * i / n for i in range(n + 1)] + [leap.t_push + leap.t_flight * (i + 0.5) / n for i in range(n)]
    times += [leap.t_land] + [leap.t_land + (leap.t_end - leap.t_land) * i / 8 for i in range(1, 9)] * leap.settle
    worst_kf = worst_af = 0.0
    for t in times:
        J = lemur.pose(leap, t)
        for pre in ("", "far_"):
            h, kn, an, to = (J[pre + name] for name in LEG)
            assert dist(h, kn) == pytest.approx(leap.L1, abs=1e-9 * L)
            assert dist(kn, an) == pytest.approx(leap.L2, abs=1e-9 * L)
            assert dist(an, to) == pytest.approx(leap.L3, abs=1e-9 * L)
            _, kf, af = lemur.leg_angles(h, kn, an, to)
            worst_kf, worst_af = max(worst_kf, kf), max(worst_af, af)
            assert kf >= -1e-7, (t, kf)                                           # the knee never hyper-extends
            if leap.tier == "anatomical":
                assert af >= -1e-7 and kf <= KNEE_MAX + 1e-7 and af <= ANKLE_MAX + 1e-7, (t, kf, af)
        assert min(p[1] for p in all_points(J)) >= -1e-9 * L, t                    # nothing under the ground
        hip = J["hip"]
        if t <= leap.t_push:
            s = min(0.5 * leap.accel * t * t, d)
            assert dist(hip, (x0 + s * ux, y0 + s * uy)) <= 1e-9 * L
            if leap.tier != "diagram":
                assert J["toe"] == (0.0, 0.0)                                      # planted toe
            else:
                assert J["toe"][1] == 0.0                                          # sliding, but on the ground
        elif t < leap.t_land:
            tf = t - leap.t_push
            assert dist(hip, (x1 + v * ux * tf, y1 + v * uy * tf - 0.5 * G * tf * tf)) <= 1e-9 * max(L, rng)
        elif t == leap.t_land:
            assert hip == leap.hip_landing_xy and J["toe"][1] == 0.0 and J["phase"] == "landed"
    J = lemur.pose(leap, leap.t_push)
    assert dist(J["hip"], J["toe"]) == pytest.approx(L, abs=1e-9 * L)
    return worst_kf, worst_af


def test_lemur_imports_and_signatures(check):
    check("lemur", SIGNATURES)


# --- the reference lemur, three models ---------------------------------------------------------

@pytest.mark.parametrize("key", reference.MODEL_KEYS)
def test_reference_lemur_meets_every_hard_constraint(key):
    leap = ref_leap(key)
    L, L1, L2, L3 = leap.L, leap.L1, leap.L2, leap.L3
    th, tp, tf = leap.theta, leap.t_push, leap.t_flight
    assert leap.tier == "anatomical" and leap.flight_mode == "swing" and leap.settle is True
    assert math.degrees(leap.phi) == pytest.approx(EXPECTED_PHI_DEG[key], abs=2.5)
    d = takeoff.pushoff_distance_m(L1, L2, L3, 0.40)
    v = takeoff.takeoff_speed(d, leap.k, th)
    ux, uy = math.cos(th), math.sin(th)
    eps = 1e-7 * tp
    times = [leap.t_land * i / 399 for i in range(400)] + [tp - eps, tp, tp + eps, leap.t_land - eps, leap.t_land]
    for t in times:
        J = lemur.pose(leap, t)
        for pre in ("", "far_"):
            h, kn, an, to = (J[pre + name] for name in LEG)
            assert dist(h, kn) == pytest.approx(L1, abs=1e-9)
            assert dist(kn, an) == pytest.approx(L2, abs=1e-9)
            assert dist(an, to) == pytest.approx(L3, abs=1e-9)
            _, kf, af = lemur.leg_angles(h, kn, an, to)
            assert -1e-7 <= kf <= KNEE_MAX + 1e-7 and -1e-7 <= af <= ANKLE_MAX + 1e-7
        assert min(p[1] for p in all_points(J)) >= -1e-12
        for s in lemur.shapes(leap, t):
            if s["id"] != "shadow":
                assert min(y for _, y in s["points"]) >= 0.0, (t, s["id"])
        hip = J["hip"]
        if t <= tp:
            s = min(0.5 * leap.accel * t * t, d)
            assert J["toe"] == (0.0, 0.0) and J["far_toe"] == (lemur.FAR_SHIFT * L, 0.0)
            assert dist(hip, (leap.hip_crouch_xy[0] + s * ux, leap.hip_crouch_xy[1] + s * uy)) <= 1e-9
        elif t < leap.t_land:
            x = t - tp
            assert hip[0] == pytest.approx(leap.hip_takeoff_xy[0] + v * ux * x, abs=1e-9)
            assert hip[1] == pytest.approx(leap.hip_takeoff_xy[1] + v * uy * x - 0.5 * G * x * x, abs=1e-9)
    crouch, off, land = lemur.pose(leap, 0.0), lemur.pose(leap, tp), lemur.pose(leap, leap.t_land)
    assert dist(crouch["hip"], off["hip"]) == pytest.approx(d, abs=1e-12)            # hip travel = d = L (1 - c)
    assert d == pytest.approx(L * (1 - 0.40), rel=1e-15)
    assert dist(off["hip"], off["toe"]) == pytest.approx(L, abs=1e-12)               # straight leg at take-off
    assert off["knee_flex"] == pytest.approx(0.0, abs=1e-6) and off["ankle_flex"] == pytest.approx(0.0, abs=1e-6)
    h = 1e-6 * tp                                                                    # hip speed at take-off
    before = lemur.pose(leap, tp - h)["hip"]
    assert dist(before, off["hip"]) / h == pytest.approx(v, rel=1e-5)
    assert math.atan2(off["hip"][1] - before[1], off["hip"][0] - before[0]) == pytest.approx(th, abs=1e-5)
    assert land["hip"][0] - off["hip"][0] == pytest.approx(flight.leap_range_m(v, th, 0.0), rel=1e-12)
    assert land["hip"][1] == off["hip"][1]
    assert land["toe"][1] == 0.0 and land["far_toe"][1] == 0.0 and land["toe"][0] > land["hip"][0]   # feet forward
    # an anatomical crouch: hip behind the foot, knee in front of the hip and above the ground, trunk forward
    assert crouch["hip"][0] < 0.0 < crouch["knee"][0] and crouch["knee"][1] > 0.1 * L
    assert crouch["ankle"][1] == pytest.approx(lemur.HEEL_PAD * L, rel=1e-9)         # foot flat on its pad
    assert 0 < crouch["trunk"] < math.radians(50) and crouch["hand"][0] > crouch["shoulder"][0] - 0.2 * L
    # no pose jump across take-off or landing
    for t0 in (tp, leap.t_land):
        a, b = all_points(lemur.pose(leap, t0 - eps)), all_points(lemur.pose(leap, t0 + eps))
        assert max(dist(p, q) for p, q in zip(a, b)) < 1e-3 * L
    # the module's own worst-case report agrees
    w = lemur.validate(leap)
    assert lemur.passes(w) and w == leap.validation
    assert w["pop_L"] <= lemur.POP_LIMIT and w["seg_err_L"] <= 1e-9 and w["toe_drift_L"] <= 1e-9


@pytest.mark.parametrize("key", reference.MODEL_KEYS)
def test_motion_is_continuous(key):
    """At 400 steps per phase nothing moves more than a small step relative to the hip."""
    leap = ref_leap(key)
    for t0, t1 in ((0.0, leap.t_push), (leap.t_push, leap.t_land), (leap.t_land, leap.t_end)):
        prev, worst = None, 0.0
        for i in range(401):
            J = lemur.pose(leap, t0 + (t1 - t0) * i / 400)
            rel = [(p[0] - J["hip"][0], p[1] - J["hip"][1]) for p in all_points(J)]
            if prev is not None:
                worst = max(worst, max(dist(p, q) for p, q in zip(rel, prev)))
            prev = rel
        assert worst < 0.08 * leap.L, (t0, worst / leap.L)     # a pose jump would be a large fraction of L


@pytest.mark.parametrize("key", reference.MODEL_KEYS)
def test_settle_after_landing(key):
    leap = ref_leap(key)
    L = leap.L
    assert leap.t_end == pytest.approx(leap.t_land + lemur.SETTLE_S) and leap.settle_note == lemur.SETTLE_NOTE
    land, crouch, end = lemur.pose(leap, leap.t_land), lemur.pose(leap, 0.0), lemur.pose(leap, leap.t_end)
    assert land["hip"] == leap.hip_landing_xy and land["toe"] == leap.toe_landing_xy     # the model's landing stays
    for i in range(41):
        J = lemur.pose(leap, leap.t_land + lemur.SETTLE_S * i / 40)
        assert J["phase"] == "landed"
        assert J["toe"] == land["toe"] and J["far_toe"] == land["far_toe"]                # planted feet
        for pre in ("", "far_"):
            h, kn, an, to = (J[pre + name] for name in LEG)
            assert dist(h, kn) == pytest.approx(leap.L1, abs=1e-9)
            assert dist(kn, an) == pytest.approx(leap.L2, abs=1e-9)
            assert dist(an, to) == pytest.approx(leap.L3, abs=1e-9)
        assert min(p[1] for p in all_points(J)) >= -1e-12
    for name in JOINT_NAMES:                         # ends in the start crouch, relative to the planted toe
        a = (end[name][0] - end["toe"][0], end[name][1] - end["toe"][1])
        b = (crouch[name][0] - crouch["toe"][0], crouch[name][1] - crouch["toe"][1])
        assert dist(a, b) <= 1e-9 * L, name
    assert 0.0 < end["hip"][0] - land["hip"][0] < land["toe"][0] - land["hip"][0]   # the hip eases forward, not past the foot
    assert lemur.pose(leap, leap.t_end + 5.0) == end                  # time is clamped


def test_tail_counterbalances():
    """Raised in the crouch, streaming behind in flight, raised again for the landing."""
    leap = ref_leap("force_limited")
    def tip(t):
        J = lemur.pose(leap, t)
        return J["tail"][-1][0] - J["hip"][0], J["tail"][-1][1] - J["hip"][1]
    crouch, mid, end = tip(0.0), tip(leap.t_push + 0.5 * leap.t_flight), tip(leap.t_end)
    assert crouch[1] > 0.6 * leap.L and end[1] > 0.6 * leap.L          # held up
    assert mid[0] < -1.5 * leap.L and abs(mid[1]) < 0.5 * leap.L       # trailing behind
    assert len(lemur.pose(leap, 0.0)["tail"]) == lemur.TAIL_SEG + 1
    assert len(lemur.pose(leap, 0.0, tail_seg=14)["tail"]) == 15


# --- every valid input ---------------------------------------------------------------------------

def check_tier(leap):
    w = leap.validation
    assert leap.tier in lemur.TIERS
    assert lemur.passes(w, limits=leap.tier == "anatomical", toe_fixed=leap.tier != "diagram"), (leap.tier, w)
    assert lemur.passes(w, **lemur.TIER_RULES[leap.tier])
    # 'anatomical' means what it says: the crouched knee is in front of and below the hip
    crouch = lemur.pose(leap, 0.0)
    reads = lemur.crouch_reads_anatomical(crouch["hip"], crouch["knee"], crouch["ankle"], leap.L)
    if leap.tier == "anatomical":
        assert reads, (leap.L1, leap.L2, leap.L3, leap.c, leap.k, leap.theta)
        assert crouch["knee"][0] > crouch["hip"][0] and crouch["knee"][1] < crouch["hip"][1]
        assert crouch["ankle"][1] < crouch["knee"][1]
    # a knee that is not in front of the hip is said on screen (only the labelled 'adapted' tier can have one)
    assert (lemur.KNEE_BEHIND_NOTE in leap.notes) == (leap.tier == "adapted" and not reads)
    if leap.settle:      # the settle starts on the landing pose itself: no jump at touch-down
        a, b = lemur.pose(leap, leap.t_land), lemur._pose_settle(leap, leap.t_land)
        assert max(dist(a[name], b[name]) for name in JOINT_NAMES) <= 1e-9 * leap.L
    assert w["pop_L"] <= lemur.POP_LIMIT                                # no pose jump, in every tier
    kf, af = check_hard_rules(leap, n=24)
    said = any(note.startswith("Drawing only: the hip starts") for note in leap.notes)
    assert said == (abs(leap.crouch_hip_toe_per_L - leap.c) > 0.005)
    delta = leap.phi - leap.theta
    assert leap.crouch_hip_toe_per_L == pytest.approx(
        math.sqrt(1 + (1 - leap.c) ** 2 - 2 * (1 - leap.c) * math.cos(delta)), rel=1e-9)
    assert (lemur.ADAPTED_NOTE in leap.notes) == (leap.tier == "adapted")
    assert (lemur.DIAGRAM_NOTE in leap.notes) == (leap.tier == "diagram")
    assert (lemur.TRAILING_NOTE in leap.notes) == (leap.flight_mode == "trailing")
    json.dumps(leap.notes)


SEGMENTS_M = (0.005, 0.020, 0.060, 0.125, 0.250)


@pytest.mark.parametrize("L1", SEGMENTS_M)
def test_sweep_of_extreme_legs_never_fails(L1):
    """Segments 5-250 mm cubed x c x k at the best angle, plus 20 and 60 degrees at k = 3."""
    tiers = set()
    for L2 in SEGMENTS_M:
        for L3 in SEGMENTS_M:
            for c in (0.30, 0.40, 0.50):
                d = takeoff.pushoff_distance_m(L1, L2, L3, c)
                cases = [(k, flight.best_angle(d, k)[0]) for k in (3.0, 10.7, 27.0)]
                cases += [(3.0, math.radians(20.0)), (3.0, math.radians(60.0))]
                for k, theta in cases:
                    leap = lemur.plan_leap(L1, L2, L3, 1.0, c, k, theta)
                    check_tier(leap)
                    tiers.add(leap.tier)
    assert tiers and tiers <= set(lemur.TIERS)


def test_lemur_like_legs_are_drawn_anatomically():
    """300 seeded lemur-like legs: every hard rule, and at least 98 % in the anatomical tier."""
    rnd = random.Random(7)
    n = good = 0
    while n < 300:
        L = rnd.uniform(0.03, 0.6)
        f3, f1 = rnd.uniform(0.06, 0.28), rnd.uniform(0.30, 0.50)
        f2 = 1 - f1 - f3
        if not 0.28 <= f2 <= 0.55:
            continue
        c, k = rnd.uniform(0.30, 0.50), rnd.choice([3.0, 5.0, 10.7, 27.0])
        leap = lemur.plan_leap(f1 * L, f2 * L, f3 * L, 1.0, c, k, flight.best_angle(L * (1 - c), k)[0])
        check_tier(leap)
        n += 1
        good += leap.tier == "anatomical"
    assert good >= 0.98 * n


def test_random_legs_with_all_three_models():
    """Seeded random legs (segments 5-250 mm, thigh/shank 0.6-1.5), the three models' own k and angle."""
    rnd = random.Random(20261214)
    done = 0
    while done < 40:
        L2 = rnd.uniform(0.005, 0.250)
        L1 = L2 * rnd.uniform(0.6, 1.5)
        L3 = rnd.uniform(0.005, 0.250)
        if not 0.005 <= L1 <= 0.250:
            continue
        mass, c = rnd.uniform(0.05, 20.0), rnd.uniform(0.30, 0.50)
        for m in reference.solve_models(L1, L2, L3, mass, c).values():
            leap = lemur.plan_leap(L1, L2, L3, mass, c, m["k"], m["best_angle_rad"])
            check_tier(leap)
            assert leap.range_m == pytest.approx(m["max_range_m"], rel=1e-9)
        done += 1


def test_fallback_tiers_exist_and_are_labelled():
    adapted = lemur.plan_leap(0.250, 0.060, 0.020, 1.0, 0.40, 3.0, flight.best_angle(0.330 * 0.6, 3.0)[0])
    diagram = lemur.plan_leap(0.250, 0.005, 0.005, 1.0, 0.40, 3.0, flight.best_angle(0.260 * 0.6, 3.0)[0])
    assert adapted.tier == "adapted" and lemur.ADAPTED_NOTE in adapted.notes and adapted.settle is False
    assert diagram.tier == "diagram" and diagram.notes == [lemur.DIAGRAM_NOTE]
    assert diagram.phi == diagram.theta and diagram.crouch_hip_toe_per_L == pytest.approx(0.40)
    for leap in (adapted, diagram):
        assert leap.t_end == leap.t_land and leap.settle_note is None
        ids = [s["id"] for s in lemur.shapes(leap, 0.0, "plain")]
        for t in lemur.key_times(leap):
            sh = lemur.shapes(leap, t, "plain")
            assert [s["id"] for s in sh] == ids
            assert all(math.isfinite(v) for s in sh for p in s["points"] for v in p)
    # the diagram gives up only the fixed toe: it slides along the ground to the origin
    xs = [lemur.pose(diagram, diagram.t_push * i / 10)["toe"][0] for i in range(11)]
    assert xs[0] < -0.1 * diagram.L and xs == sorted(xs) and xs[-1] == pytest.approx(0.0, abs=1e-9)


# --- shapes: the single source of truth -----------------------------------------------------------

COUNTS = {("full", "ringtail"): (60, 506), ("full", "plain"): (33, 452),
          ("lite", "ringtail"): (42, 275), ("lite", "plain"): (29, 249)}


@pytest.mark.parametrize("detail,coat", sorted(COUNTS))
def test_shapes_keep_ids_and_point_counts_in_every_frame(detail, coat):
    leap = ref_leap("force_limited")
    first = lemur.shapes(leap, 0.0, coat, detail)
    assert (len(first), sum(len(s["points"]) for s in first)) == COUNTS[(detail, coat)]
    assert len({s["id"] for s in first}) == len(first)
    layers = [s["layer"] for s in first if s["id"] != "shadow"]
    assert layers == sorted(layers) and set(layers) == {0, 1, 2, 3, 4, 5}       # list order is paint order
    roles = set(lemur.SCENE_ROLES + lemur.FIGURE_ROLES)
    for t in lemur.key_times(leap, detail):
        sh = lemur.shapes(leap, t, coat, detail)
        assert [(s["id"], s["layer"], s["stroke"], s["fill"], len(s["points"])) for s in sh] == \
               [(s["id"], s["layer"], s["stroke"], s["fill"], len(s["points"])) for s in first]
        for s in sh:
            assert s["kind"] == "polygon" and s["fill"] in roles and len(s["points"]) >= 3
            assert all(math.isfinite(v) and round(v, 6) == v for p in s["points"] for v in p)
            assert len({tuple(p) for p in s["points"]}) >= 3, (t, s["id"])     # not collapsed to a line or point
            xs, ys = [p[0] for p in s["points"]], [p[1] for p in s["points"]]
            assert max(xs) - min(xs) < 2.5 * leap.L and max(ys) - min(ys) < 2.5 * leap.L
            assert ("alpha" in s) == (s["id"] == "shadow")
            if s["id"] != "shadow":
                assert min(ys) >= 0.0
    ids = {s["id"] for s in first}
    assert {"torso", "neck", "skull", "muzzle", "ear", "eye", "nose", "leg_thigh", "leg_shank", "leg_foot",
            "leg_digits", "arm_upper", "arm_fore", "arm_hand", "far_leg_thigh", "far_arm_upper"} <= ids
    if coat == "ringtail":
        rings = [s for s in first if s["id"].startswith("tail_")]
        assert len(rings) == lemur.DETAIL[detail]["tail"]
        assert {s["fill"] for s in rings} == {"ring_light", "ring_dark"} and rings[-1]["fill"] == "ring_dark"
    else:
        assert [s["fill"] for s in first if s["id"] == "tail"] == ["fur"]


def test_limbs_have_thickness_and_taper():
    leap = ref_leap("force_limited")
    sh = {s["id"]: s for s in lemur.shapes(leap, leap.t_push)}

    def area(points):
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))) / 2

    assert area(sh["leg_thigh"]["points"]) > area(sh["leg_shank"]["points"]) > area(sh["leg_foot"]["points"]) > 0
    assert area(sh["arm_upper"]["points"]) > area(sh["arm_fore"]["points"]) > area(sh["arm_hand"]["points"]) > 0
    assert area(sh["torso"]["points"]) > 5 * area(sh["leg_shank"]["points"])


def test_pack_round_trip_and_key_times():
    for key, coat, detail, n_base in (("force_limited", "ringtail", "full", 72), ("A", "plain", "lite", 54)):
        leap = ref_leap(key)
        base = lemur.base_key_times(leap, detail)
        assert len(base) == n_base and base == sorted(base) and base[0] == 0.0 and base[-1] == leap.t_end
        n = lemur.DETAIL[detail]["n_push"]
        assert base[n - 1] == leap.t_push and base[n - 1] - base[n - 2] < base[1] - base[0]   # bunched toward take-off
        ts = lemur.key_times(leap, detail)
        n_keys = len(ts)
        # the stored keys are the base grid plus keys added in between for the blend (see the next test)
        assert set(base) <= set(ts) and n_base < n_keys <= 4 * n_base
        assert ts == sorted(ts) and len(set(ts)) == n_keys and ts[0] == 0.0 and ts[-1] == leap.t_end
        assert leap.t_push in ts and leap.t_land in ts                      # exact take-off and landing keys
        n = ts.index(leap.t_push) + 1
        packed = lemur.pack(leap, coat, detail)
        json.dumps(packed, allow_nan=False)
        assert packed["unit_m"] == leap.L / 3000 and len(packed["q"]) == len(packed["t"]) == n_keys
        assert all(isinstance(v, int) for v in packed["q"][3])
        x0 = leap.hip_takeoff_xy[0]
        tol = packed["unit_m"] / 2 + 1.5e-6          # half a unit plus the 6-decimal rounding of both sides
        for i in (0, n - 1, n_keys // 2, n_keys - 1):
            want = lemur.shapes(leap, ts[i], coat, detail)
            got = lemur.unpack(packed, i)
            assert [(s["id"], s["layer"], s["stroke"], s["fill"]) for s in got] == \
                   [(s["id"], s["layer"], s["stroke"], s["fill"]) for s in want]
            for a, b in zip(got, want):
                assert a.get("alpha") == b.get("alpha")
                for (xa, ya), (xb, yb) in zip(a["points"], b["points"]):
                    assert abs(xa - (xb - x0)) <= tol and abs(ya - yb) <= tol
        i_off = ts.index(leap.t_push)
        assert packed["hip"][i_off][0] == 0.0 and packed["phase"][i_off] == "pushoff"
        assert packed["hip"][ts.index(leap.t_land)][0] == pytest.approx(leap.range_m, abs=1e-6)
        assert packed["phase"][-1] == "landed"


def template_leaps():
    from leapsim import analyze
    out = []
    for r in analyze.analyze_source(analyze.template_csv())["rows"]:
        for key, m in r["models"].items():
            out.append((key, lemur.plan_leap(r["L1_m"], r["L2_m"], r["L3_m"], r["mass_kg"], 0.40, m["k"],
                                             m["best_angle_rad"])))
    return out


def test_blend_between_stored_keys_stays_close_to_the_exact_pose():
    """What the page shows between two keys is a straight-line blend. Measured here, not assumed:
    half-way between every pair of neighbouring keys the blended shapes are within blend_tol leg
    lengths of lemur.shapes() at that instant, and a blended leg segment keeps its length to 0.75 %
    (full detail, the close-up animal) or 1.5 % (lite detail, the small Model A and B animals)."""
    seen = {"full": 0.0, "lite": 0.0}
    for key, leap in [(k, ref_leap(k)) for k in reference.MODEL_KEYS] + template_leaps():
        detail = "full" if key == "force_limited" else "lite"
        tol = lemur.DETAIL[detail]["blend_tol"]
        ts = lemur.key_times(leap, detail)
        for t0, t1 in zip(ts, ts[1:]):
            assert lemur.blend_error_L(leap, t0, t1, detail) <= tol * (1 + 1e-9), (key, t0, t1)
            A, B = lemur.pose(leap, t0), lemur.pose(leap, t1)
            mid = {name: (0.5 * (A[name][0] + B[name][0]), 0.5 * (A[name][1] + B[name][1])) for name in LEG}
            for (p, q), length in zip((("hip", "knee"), ("knee", "ankle"), ("ankle", "toe")), (leap.L1, leap.L2, leap.L3)):
                seen[detail] = max(seen[detail], abs(dist(mid[p], mid[q]) - length) / length)
    assert lemur.DETAIL["full"]["blend_tol"] == 0.002 and lemur.DETAIL["lite"]["blend_tol"] == 0.005
    assert seen["full"] <= 0.0075 and seen["lite"] <= 0.015, seen
    # blend_error_L is an independent measurement: against shapes() directly, for one interval
    leap = ref_leap("force_limited")
    ts = lemur.key_times(leap)
    i = ts.index(leap.t_land)
    lo, hi, mid = (lemur.shapes(leap, t, "plain") for t in (ts[i], ts[i + 1], 0.5 * (ts[i] + ts[i + 1])))
    worst = max(dist((0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])), m)
                for sa, sb, sm in zip(lo, hi, mid) if sa["layer"] >= 0
                for a, b, m in zip(sa["points"], sb["points"], sm["points"])) / leap.L
    assert worst == pytest.approx(lemur.blend_error_L(leap, ts[i], ts[i + 1]), abs=5e-6) and worst <= 0.002


def test_wire_form_of_a_pack_is_lossless_and_small():
    for key, coat, detail in (("force_limited", "ringtail", "full"), ("A", "plain", "lite")):
        packed = lemur.pack(ref_leap(key), coat, detail)
        wire = lemur.encode_pack(packed)
        assert "q" not in wire and wire["enc"] == lemur.PACK_ENCODING and len(wire["q64"]) == len(packed["t"])
        assert all(isinstance(text, str) for text in wire["q64"])
        assert lemur.decode_pack(json.loads(json.dumps(wire))) == packed          # exactly, through JSON
        assert len(json.dumps(wire, separators=(",", ":"))) < 0.45 * len(json.dumps(packed, separators=(",", ":")))
    with pytest.raises(ValueError):
        lemur.decode_pack(dict(wire, enc="something else"))
    assert lemur._varint_unb64(lemur._varint_b64([0, 1, -1, 63, -64, 64, 300, -300, 70000, -70000])) == \
        [0, 1, -1, 63, -64, 64, 300, -300, 70000, -70000]


def test_shapes_never_jump_between_close_instants():
    """No shape point pops: the foot's dorsal side used to flip in mid-flight (a 0.06 L jump in no time).
    A jump keeps its size however finely time is cut; real motion shrinks with the step."""
    def rel(leap, t):
        J = lemur.pose(leap, t)
        return [(x - J["hip"][0], y - J["hip"][1]) for sh in lemur.shapes(leap, t, "plain", "lite")
                for x, y in sh["points"] if sh["layer"] >= 0]

    def worst_step(leap, t0, t1, n):
        prev, worst = rel(leap, t0), (0.0, t0, t0)
        for i in range(1, n + 1):
            t = t0 + (t1 - t0) * i / n
            cur = rel(leap, t)
            move = max(dist(a, b) for a, b in zip(prev, cur))
            if move > worst[0]:
                worst = (move, t0 + (t1 - t0) * (i - 1) / n, t)
            prev = cur
        return worst

    for key in reference.MODEL_KEYS:
        leap = ref_leap(key)
        move, a, b = worst_step(leap, leap.t_push, leap.t_end, 1500)
        for _ in range(3):                       # cut the worst step into 16, three times over (4096 times finer)
            move, a, b = worst_step(leap, a, b, 16)
        assert move < 0.002 * leap.L, (key, move / leap.L, a)
    leap = ref_leap("force_limited")             # the close-up animal: nothing moves fast enough to look like a pop
    assert worst_step(leap, leap.t_push, leap.t_end, 1500)[0] < 0.05 * leap.L     # the toes peel off fastest


def test_anatomical_tier_always_has_the_knee_in_front_of_the_hip():
    """Foot share of the leg from 10 % to 70 %: a long foot cannot crouch like an animal, so it must
    leave the anatomical tier and say so, never be shown unlabelled with the knee behind the hip."""
    tiers = {}
    for i in range(13):
        f3 = 0.10 + 0.05 * i
        for ratio in (0.7, 1.0, 1.4):                       # thigh / shank
            L = 0.30
            L2 = L * (1 - f3) / (1 + ratio)
            L1, L3 = ratio * L2, f3 * L
            if min(L1, L2, L3) < 0.005 or max(L1, L2, L3) > 0.250:
                continue
            for c in (0.30, 0.40, 0.50):
                for k in (3.0, 10.7, 27.0):
                    leap = lemur.plan_leap(L1, L2, L3, 2.0, c, k, flight.best_angle(L * (1 - c), k)[0])
                    check_tier(leap)
                    tiers.setdefault(round(f3, 2), set()).add(leap.tier)
    assert tiers[0.15] == {"anatomical"}                    # lemur-like
    assert all("anatomical" not in tiers[f] for f in tiers if f >= 0.5)
    # the two legs the check named: both were 'anatomical' with the knee behind the hip
    for args in ((0.04, 0.06, 0.22, 3.0, 0.4, 3.0, math.radians(40.4)),
                 (0.027547, 0.03034, 0.220965, 0.090005, 0.49184, 3.0, 0.705146)):
        leap = lemur.plan_leap(*args)
        check_tier(leap)
        assert leap.tier == "adapted" and lemur.ADAPTED_NOTE in leap.notes and lemur.KNEE_BEHIND_NOTE in leap.notes


def test_tier_rules_are_pinned_and_said_on_screen():
    """What each fallback gives up is fixed here and written in its note, so it cannot widen silently."""
    assert lemur.TIER_RULES == {"anatomical": dict(limits=True, toe_fixed=True),
                                "adapted": dict(limits=False, toe_fixed=True),
                                "diagram": dict(limits=False, toe_fixed=False)}
    assert "Not kept here: an animal's joint-angle range" in lemur.ADAPTED_NOTE
    assert "Not kept here: the planted toe" in lemur.DIAGRAM_NOTE
    for note in (lemur.ADAPTED_NOTE, lemur.DIAGRAM_NOTE):
        assert "the three leg lengths, the hip path, nothing under the ground" in note
    # every tier, relaxed or not: lengths, ground, no pose jump (passes() checks them before any option)
    bad = dict(lemur.validate(ref_leap("force_limited")), seg_err_L=1e-6)
    assert not any(lemur.passes(bad, **rules) for rules in lemur.TIER_RULES.values())
    adapted = lemur.plan_leap(0.250, 0.060, 0.020, 1.0, 0.40, 3.0, flight.best_angle(0.330 * 0.6, 3.0)[0])
    assert adapted.tier == "adapted" and adapted.validation["toe_drift_L"] <= 1e-9


def test_crouched_hip_stays_behind_the_toe_across_the_c_slider():
    for c in (0.30, 0.35, 0.40, 0.45, 0.50):
        for key in reference.MODEL_KEYS:
            leap = ref_leap(key, c)
            assert leap.tier == "anatomical" and lemur.pose(leap, 0.0)["hip"][0] <= 0.0, (c, key)
    short = ref_leap("force_limited").notes_short
    assert short[0].startswith("Drawing only: the hip starts") and "(same reason)" in short[0]
    assert len(short[0]) < 0.6 * len(ref_leap("force_limited").notes[0])


def test_payload_sizes():
    def size(scene):
        return sum(len(json.dumps(simvideo.actor_drawing(a), separators=(",", ":"))) for a in scene["actors"])

    ref_only = simvideo.build_scene(n_frames=2)
    assert size(ref_only) <= 0.75e6
    from leapsim import analyze
    row = analyze.analyze_source("name,mass_kg,L1_mm,L2_mm,L3_mm\nsifaka,6.0,200,190,80\n")["rows"][0]
    assert size(simvideo.build_scene(user_row=row, n_frames=2)) <= 1.5e6


def test_scene_is_built_quickly_from_cold():
    from leapsim import analyze
    row = analyze.analyze_source("name,mass_kg,L1_mm,L2_mm,L3_mm\nsifaka,6.0,200,190,80\n")["rows"][0]
    lemur._plan.cache_clear()
    simvideo._packed.cache_clear()
    start = time.perf_counter()
    scene = simvideo.build_scene(user_row=row, n_frames=2)
    drawings = [simvideo.actor_drawing(a) for a in scene["actors"]]
    assert time.perf_counter() - start < 2.5
    assert len(drawings) == 6


def test_illustration_constants_change_no_number(monkeypatch):
    args = (ANIMAL["L1_m"], ANIMAL["L2_m"], ANIMAL["L3_m"], ANIMAL["mass_kg"], 0.40, MODELS["force_limited"]["k"],
            MODELS["force_limited"]["best_angle_rad"])
    before = dict(kinematics.solve_leap(*args))
    plan_before = dict(lemur.plan_leap(*args).numbers)
    assert before == plan_before
    shapes_before = lemur.shapes(lemur.plan_leap(*args), 0.0)
    lemur._plan.cache_clear()
    changes = dict(TRUNK=1.1, UPPER_ARM=0.25, FOREARM=0.28, HAND=0.2, NECK=0.3, HEAD=0.4, TAIL=1.5, FAR_SHIFT=0.1,
                   HEEL_PAD=0.06, KNEE_FLEX_MAX=math.radians(140), ANKLE_FLEX_MAX=math.radians(150),
                   SETTLE_S=0.3, LAND_LEG_FRAC=0.95, TAIL_FLOOR=0.1, TAIL_LAG_PUSH=0.3, R_TRUNK=1.0)
    for name, value in changes.items():
        assert getattr(lemur, name) != value
        monkeypatch.setattr(lemur, name, value)
    try:
        changed = lemur.plan_leap(*args)
        assert dict(changed.numbers) == before                     # bit-identical numbers
        assert kinematics.solve_leap(*args) == before
        assert changed.d == before["d_m"] and changed.v == before["takeoff_speed_ms"]
        assert changed.range_m == before["range_m"] and changed.t_land == before["t_total_s"]
        assert dist(changed.hip_crouch_xy, changed.hip_takeoff_xy) == pytest.approx(before["d_m"], rel=1e-12)
        assert changed.hip_landing_xy[0] - changed.hip_takeoff_xy[0] == pytest.approx(before["range_m"], rel=1e-12)
        assert lemur.shapes(changed, 0.0) != shapes_before          # the drawing did change
    finally:
        lemur._plan.cache_clear()
        simvideo._packed.cache_clear()
        simvideo._extent.cache_clear()


def test_crouch_sentence_is_shown_exactly_when_the_distance_differs():
    leap = ref_leap("force_limited")
    assert leap.crouch_hip_toe_per_L == pytest.approx(0.55, abs=0.02)
    assert leap.notes == [
        f"Drawing only: the hip starts {leap.crouch_hip_toe_per_L:.2f} leg lengths from the toe, not c = 0.40, "
        f"because a knee needs room in front of the hip; it still travels exactly d = L(1 - c) = "
        f"{leap.d * 1000:.1f} mm and no number changes."]
    diagram = lemur.plan_leap(0.250, 0.005, 0.005, 1.0, 0.40, 3.0, flight.best_angle(0.260 * 0.6, 3.0)[0])
    assert diagram.tier == "diagram" and not any("the hip starts" in n for n in diagram.notes)


# --- colours and the painter ----------------------------------------------------------------------

def test_palettes():
    hexa = set("0123456789abcdef")
    for theme in ("light", "dark"):
        for coat in ("ringtail", "plain"):
            pal = lemur.palette(theme, coat)
            assert set(pal) == set(lemur.SCENE_ROLES + lemur.FIGURE_ROLES)
            assert all(v[0] == "#" and len(v) == 7 and set(v[1:]) <= hexa for v in pal.values())
            tinted = lemur.palette(theme, coat, tint="#0072B2")
            assert {r for r in pal if pal[r] != tinted[r]} == set(lemur.TINT_ROLES)
    assert lemur.palette("light")["fur"] == "#908a86" and lemur.palette("dark")["outline"] == "#d9d3c8"
    assert lemur.palette("light", "plain")["fur"] == "#a5805a"
    assert lemur.palette("light", "plain")["sky"] == lemur.palette("light")["sky"]       # the coat changes the animal only
    assert lemur.palette("light", tint="#ffffff")["fur"] == lemur._mix("#908a86", "#ffffff", 0.45)
    with pytest.raises(ValueError):
        lemur.palette("sepia")
    with pytest.raises(ValueError):
        lemur.shapes(ref_leap("A"), 0.0, coat="striped")
    assert lemur.line_px(10) == 1.0 and lemur.line_px(100) == pytest.approx(2.4) and lemur.line_px(1000) == 4.0


def test_painter_strokes_then_fills_each_layer():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    leap = ref_leap("force_limited")
    sh = lemur.shapes(leap, 0.0)
    fig, ax = plt.subplots(dpi=100)
    try:
        artists = lemur.paint_matplotlib(ax, sh, lemur.palette("light"), 2.0)
        layers = sorted({s["layer"] for s in sh})
        stroked = [layer for layer in layers if any(s["stroke"] for s in sh if s["layer"] == layer)]
        assert len(artists) == len(layers) + len(stroked)
        z = [a.get_zorder() for a in artists]
        assert z == sorted(z) and len(set(z)) == len(z)
        widths = {round(float(a.get_linewidths()[0]), 6) for a in artists}
        assert widths == {0.0, round(2.0 * 72.0 / 100.0, 6)}       # px -> points; fills have no edge
        assert sum(len(a.get_paths()) for a in artists if a.get_linewidths()[0] == 0) == len(sh)
    finally:
        plt.close(fig)


def test_crouch_sentence_claims_knee_room_only_where_the_knee_is_drawn_in_front():
    """An 'adapted' leg may have its knee behind the hip: its sentence must not give knee room as the reason."""
    adapted = lemur.plan_leap(0.04, 0.06, 0.22, 3.0, 0.4, 3.0, math.radians(40.4))
    assert adapted.tier == "adapted" and lemur.KNEE_BEHIND_NOTE in adapted.notes
    assert adapted.notes[0].startswith("Drawing only: the hip starts") and "exactly d = L(1 - c)" in adapted.notes[0]
    for text in adapted.notes + adapted.notes_short:
        assert "knee needs room" not in text and "same reason" not in text
    assert adapted.notes_short[0] == lemur.CROUCH_NOTE_PLAIN_SHORT.format(x=adapted.crouch_hip_toe_per_L, c=adapted.c)
    anatomical = ref_leap("force_limited")
    assert "because a knee needs room in front of the hip" in anatomical.notes[0]


def test_crouched_hip_is_behind_the_toe_at_the_deepest_crouch_setting():
    """c = 0.50 with the Model A force used to start with the hip in front of the toe (a cost trade-off)."""
    named = lemur.plan_leap(0.06728, 0.21017, 0.10289, 3.96, 0.5, 27.0, math.radians(45))
    assert named.tier == "anatomical" and lemur.pose(named, 0.0)["hip"][0] <= 0.0
    worst = 0.0
    for L, f3, share in ((0.12, 0.10, 0.45), (0.20, 0.18, 0.50), (0.30, 0.25, 0.55), (0.45, 0.15, 0.60),
                         (0.08, 0.28, 0.40)):
        L3 = L * f3
        L1 = (L - L3) * share
        L2 = L - L3 - L1
        for c in (0.45, 0.50):
            for k, theta in ((3.0, None), (27.0, math.radians(45)), (1.2, math.radians(60))):
                theta = flight.best_angle(L * (1 - c), k)[0] if theta is None else theta
                leap = lemur.plan_leap(L1, L2, L3, 2.0, c, k, theta)
                if leap.tier == "anatomical":
                    worst = max(worst, lemur.pose(leap, 0.0)["hip"][0] / leap.L)
    assert worst <= 0.005                      # a preference, not a gate: the module text gives this bound
