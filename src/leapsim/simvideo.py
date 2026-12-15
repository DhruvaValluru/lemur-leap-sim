"""Side-by-side video of the leaping lemur (SPEC M8, M9).

Shows the reference lemur (one measured Lemur catta) making its estimated maximum leap (Model C,
leapsim.maxleap: the main animal, with a faint band on the ground from the low to the high
estimate), beside the earlier hypotheses for the SAME animal (force-limited, Model A, Model B),
on one clock. An animal with no maximum estimate keeps the force-limited leap as its main one. Optionally a user's animal
is added (plain brown coat; the ringed tail is the reference ring-tailed lemur only).

Every number comes from leapsim.takeoff and leapsim.flight (through kinematics.solve_leap).
Every drawn shape comes from leapsim.lemur.shapes(), the single source of truth for the
drawing; this module only paints that list (lemur.paint_matplotlib) and lays out the page.

Top left: close-up of the force-limited leap. Top right: clock, speed tag and legend. Bottom:
all leaps on one scale. x = 0 is the hip at take-off, so the x axis reads leap distance.

Clip timeline (clip_timeline, shared with the web page): the push-off is shown in slow motion
for the first PUSH_FRACTION of the clip, then the flight runs in real time. The factor is
printed on screen. The page's close-up and "yours vs the lemur" views have their own timelines
(view_timelines): they end when their own animals have landed and settled, and their flight is
slowed CLOSE_FLIGHT_SLOWDOWN times (also printed on screen).

Always writes a GIF (Pillow). Also writes an H.264 .mp4 beside it when the optional extra
"video" is installed: pip install -e '.[video]' (imageio-ffmpeg, which carries its own ffmpeg).
An ffmpeg that merely happens to be on the machine is not used, so a plain install never
rewrites the committed .mp4. No TIFFs, no data/, no network.
"""

import functools
import io
import subprocess
import sys
import textwrap
from pathlib import Path

from leapsim import experiments, kinematics, lemur, maxleap, reference, takeoff

RESULTS_DIR = experiments.RESULTS_DIR
GIF_NAME = "leap_simulator.gif"
MP4_NAME = "leap_simulator.mp4"
FPS = 30                # frames per second of the clip
PUSH_FRACTION = 0.30    # share of the clip that shows the push-off (slow motion)
CLOSE_FLIGHT_SLOWDOWN = 2.0   # flight and settle in the page's close-up and versus views: slowed this many times
HOLD_START_S = 0.6      # still time on the crouch, wall clock
HOLD_END_S = 0.8        # still time on the last frame, wall clock
DPI = 100
FIG_W = 12.8            # inches; 1280 px wide
CLOSE_W = 7.55          # width of the close-up panel, inches
CLOSE_H_MAX = 3.25      # tallest close-up panel, inches
GIF_COLOURS = 256       # one palette for the whole file
MP4_CRF = 20            # H.264 quality (lower = better)
CAPTION_WRAP = 205      # characters per caption line
CAPTION_LINE_IN = 0.155   # height of one caption line, inches
TAG_BASE_IN = 0.10      # name tag of the lowest rank: this far above its animal, inches
TAG_STEP_IN = 0.13      # each further rank of a stacked name tag, inches
TAG_ROOM_IN = 0.16      # room kept for one line of tag text, inches
# Okabe-Ito colourblind-safe colours, one per model
MAX = reference.MAX_ESTIMATE
MODEL_COLOURS = {MAX: "#AA3377", reference.FORCE_LIMITED: "#009E73", "B": "#0072B2", "A": "#D55E00"}
SHORT = {MAX: "Maximum estimate", reference.FORCE_LIMITED: "Force-limited", "B": "Model B", "A": "Model A"}
# The animals drawn for one animal: Models A and B and its main leap, drawn last, on top. The main
# leap is the maximum estimate; an animal with no estimate keeps the force-limited leap instead
# (FALLBACK_ORDER). Next to a maximum estimate the force-limited leap is not drawn as a fourth
# animal: it is a landing mark on the ground (actor "marks"), with its numbers in the legend.
DRAW_ORDER = ("A", "B", MAX)
FALLBACK_ORDER = ("A", "B", reference.FORCE_LIMITED)
LEGEND_ORDER = (MAX, reference.FORCE_LIMITED, "B", "A")
BAND_ALPHA = 0.30       # the low-high band of the maximum estimate on the ground
THEME = "light"
INK = "#222222"
MUTED = "#555555"
BAND = "#8d8672"
PAGE = "#ffffff"


def ffmpeg_path():
    """Path of the ffmpeg program of the optional extra `video` (imageio-ffmpeg), or None.

    Nothing is installed or downloaded here. An ffmpeg found elsewhere on the machine is NOT
    used: its build would decide the bytes of results/leap_simulator.mp4, and a plain install
    must leave that committed file alone.
    """
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:   # not installed, or it has no program for this machine
        return None


def _plain(text, limit=28):
    """A user-supplied name made safe for matplotlib text (no mathtext, one line, short)."""
    text = " ".join(str(text).split()).replace("$", r"\$")
    return text if len(text) <= limit else text[:limit - 3] + "..."


# =============================================================================================
# clip timeline (Python defines it; the GIF, the MP4 and the web page all use it)
# =============================================================================================
def _timeline(t_push_max, t_max, flight_slowdown):
    duration = (t_max - t_push_max) * flight_slowdown / (1.0 - PUSH_FRACTION)
    return dict(push_fraction=PUSH_FRACTION, t_push_max_s=t_push_max, t_max_s=t_max, duration_s=duration,
                pushoff_slowdown=PUSH_FRACTION * duration / t_push_max, flight_slowdown=flight_slowdown, fps=FPS,
                n_frames=max(int(round(duration * FPS)) + 1, 2), hold_start_s=HOLD_START_S, hold_end_s=HOLD_END_S)


def view_timelines(actors):
    """One clip timeline per view of the page, as {name: clip_timeline-style dict}.

    'models': every actor on one clock, flight in real time (the GIF and the MP4 use this one).
    'closeup_reference', 'closeup_user', 'versus': only the main leap(s) shown there (the maximum
    estimate, or the force-limited leap of an animal that has no estimate);
    the clip ends when they have landed and settled, and the part after the push-off is slowed
    CLOSE_FLIGHT_SLOWDOWN times ("flight_slowdown"), so the flight is not over in a few frames.
    The user views exist only when the scene has a user animal.
    """
    def one(group, slow):
        return _timeline(max(a["takeoff_s"] for a in group), max(a["end_s"] for a in group), slow)

    close = {who: [a for a in actors if a["who"] == who and a["main"]]
             for who in ("reference", "user")}
    out = dict(models=one(actors, 1.0), closeup_reference=one(close["reference"], CLOSE_FLIGHT_SLOWDOWN))
    if close["user"]:
        out["closeup_user"] = one(close["user"], CLOSE_FLIGHT_SLOWDOWN)
        out["versus"] = one(close["reference"] + close["user"], CLOSE_FLIGHT_SLOWDOWN)
    return out


def clip_timeline(t_push_max, t_max):
    """How clip time maps to simulation time. Returns a JSON-able dict.

    t_push_max: the longest push-off among the visible animals (s). t_max: the latest end of
    any animal's clip (s). The clip fraction s in [0, 1] maps linearly on two pieces:
    [0, PUSH_FRACTION] -> [0, t_push_max] (slow motion) and [PUSH_FRACTION, 1] ->
    [t_push_max, t_max] (real time). Keys: push_fraction, t_push_max_s, t_max_s, duration_s
    (wall clock of the moving part), pushoff_slowdown (the N of 'slow motion x N'),
    flight_slowdown (1.0 here: real time), fps, n_frames, hold_start_s, hold_end_s.
    """
    return _timeline(t_push_max, t_max, 1.0)


def clip_time(timeline, s):
    """Simulation time (s) at clip fraction s in [0, 1]."""
    s = min(max(float(s), 0.0), 1.0)
    f, tp, tm = timeline["push_fraction"], timeline["t_push_max_s"], timeline["t_max_s"]
    if s <= f:
        return tp * s / f
    return tm if s >= 1.0 else tp + (tm - tp) * (s - f) / (1.0 - f)


# =============================================================================================
# scene
# =============================================================================================
def actor_leap(actor):
    """The drawing plan (lemur.Leap, cached) of a scene actor."""
    return lemur.plan_leap(*actor["leap_args"])


@functools.lru_cache(maxsize=64)
def _packed(leap_args, coat, detail):
    return lemur.encode_pack(lemur.pack(lemur.plan_leap(*leap_args), coat, detail))


def actor_drawing(actor):
    """What a painter needs for one actor, JSON-able: {"pack": ..., "palette": {theme: {...}}}.

    The pack is lemur.encode_pack(lemur.pack(...)): every key pose as integers in the compact
    wire form (lemur.decode_pack gives the plain lists back; x = 0 is the hip at take-off).
    The palettes carry every colour role for the light and the dark theme, tint already mixed
    in, so the page does no colour arithmetic. Packs are cached; do not modify the result.
    """
    return dict(pack=_packed(tuple(actor["leap_args"]), actor["coat"], actor["detail"]),
                palette={theme: lemur.palette(theme, actor["coat"], actor["tint"]) for theme in lemur.PALETTES})


def build_scene(c=takeoff.C_CROUCH, table=None, user_row=None, n_frames=None):
    """Everything the video draws, as plain JSON-able data. Returns a dict.

    timeline: clip_timeline(...) of all actors; timelines: view_timelines(actors). times: n_frames instants (s) from the start of push-off to
      the end of the last animal's clip, spaced by the timeline (None = timeline["n_frames"]).
    actors: list of dicts with who ("reference" | "user"), name, model (key), label, colour,
      range_m, k, L_m, takeoff_s, landing_s, end_s, tier, flight_mode, settle, notes, main (the
      animal's main leap: its maximum estimate, else its force-limited leap), marks (on the main
      actor: leaps shown as a landing mark only, [{model, label, colour, range_m, k}]), band ({low_m,
      high_m}: low and high estimate of the landing point, on the maximum-estimate actor only),
      notes_short, settle_note, same_leap (keys of the other models with exactly the same leap for
      this animal), coat ('ringtail' | 'plain'), detail ('full' | 'lite'), tint (model colour or
      None), leap_args (for actor_leap / actor_drawing) and points {name: [[x, y], ...]} in
      metres at `times`, shifted so that the hip at take-off is at x = 0.
    reference: reference.reference_leap(c, table). caption: list of sentences.
    user_row: one row of analyze.analyze_table(...)["rows"], or None.
    """
    ref = reference.reference_leap(c, table)
    animals = [("reference", ref["animal"], ref["models"], ref["max_estimate"])]
    if user_row is not None:
        animals.append(("user", user_row, user_row["models"], user_row["max_estimate"]))
    actors = []
    for who, animal, models, estimate in animals:
        has_max = estimate["status"] == "ok"
        main_key = MAX if has_max else reference.FORCE_LIMITED
        fl = models[reference.FORCE_LIMITED]
        marks = [dict(model=reference.FORCE_LIMITED, label=SHORT[reference.FORCE_LIMITED],
                      colour=MODEL_COLOURS[reference.FORCE_LIMITED], range_m=float(fl["max_range_m"]),
                      k=float(fl["k"]))] if has_max else []
        for key in (DRAW_ORDER if has_max else FALLBACK_ORDER):
            m = estimate["central"] if key == MAX else models[key]
            args = [float(animal["L1_m"]), float(animal["L2_m"]), float(animal["L3_m"]), float(animal["mass_kg"]),
                    float(c), float(m["k"]), float(m["best_angle_rad"])]
            leap = lemur.plan_leap(*args)
            actors.append(dict(
                who=who, name=_plain(animal["name"]), model=key, label=SHORT[key], colour=MODEL_COLOURS[key],
                range_m=leap.range_m, k=m["k"], L_m=leap.L, takeoff_s=leap.t_push, landing_s=leap.t_land,
                end_s=leap.t_end, tier=leap.tier, flight_mode=leap.flight_mode, settle=leap.settle,
                notes=list(leap.notes), notes_short=list(leap.notes_short), settle_note=leap.settle_note,
                coat="ringtail" if who == "reference" else "plain", main=bool(key == main_key),
                marks=marks if key == main_key else [],
                band=dict(low_m=estimate["range_m"]["low"], high_m=estimate["range_m"]["high"]) if key == MAX else None,
                detail="full" if key == main_key else "lite", tint=None if key == main_key else MODEL_COLOURS[key],
                leap_args=args,
                head_radius_m=0.37 * lemur.HEAD * leap.L))
    for a in actors:
        # models that give this animal exactly the same leap (same inputs, so the same numbers):
        # only these may share one name tag joined by "="
        a["same_leap"] = [b["model"] for b in actors
                          if b is not a and b["who"] == a["who"] and b["leap_args"] == a["leap_args"]]
    timelines = view_timelines(actors)
    timeline = timelines["models"]
    n_frames = timeline["n_frames"] if n_frames is None else int(n_frames)
    if n_frames < 2:
        raise ValueError("n_frames must be at least 2")
    times = [clip_time(timeline, i / (n_frames - 1)) for i in range(n_frames)]
    for a in actors:
        leap = actor_leap(a)
        x0 = leap.hip_takeoff_xy[0]
        points = {name: [] for name in kinematics.POINTS + ("tail_mid",)}
        for t in times:
            J = lemur.pose(leap, t)
            pts = kinematics._points(J)
            pts["tail_mid"] = J["tail"][len(J["tail"]) // 2]   # for the old stick canvas only
            for name, (x, y) in pts.items():
                points[name].append([x - x0, y])
        a["points"] = points

    an, pub, force = ref["animal"], ref["published_range"], ref["force"]
    pooled = pub["refers_to"].replace("FLAG: ", "")
    est = ref["max_estimate"]
    caption = [
        f"Reference animal: ONE measured {an['common_name']}, {an['name']} (leg {an['L_m']:.3f} m, "
        f"{an['mass_kg']:g} kg); not a population average. Leg lengths from AI-placed landmarks, no human check.",
        f"Maximum estimate (Model C, energy budget): {est['headline']}. " + est["flags"][0],
        maxleap.ESTIMATE_NOTE,
        f"c = {c:.2f} is an ASSUMPTION. Force-limited uses k = {force['k']:g} body weights. ASSUMPTION: a published "
        f"VERTICAL PEAK force for RUNNING jumps ({pooled}) is used as the MEAN force of a STANDING leap: "
        "an upper-bound style illustration for those lab jumps only; not a limit on the animal, not a measurement.",
        reference.FORCE_NOT_MAX_NOTE,
        f"Models A and B use the bushbaby calibration (k = {ref['models']['A']['k']:.1f} for A), which is not "
        "believable.",
        reference.FIGURE_NOTE + " ILLUSTRATION ONLY. No drag, level landing, landing forces not modelled.",
    ]
    seen = set()
    for a in actors:
        if not a["main"]:
            continue
        for note in a["notes"]:
            text = note if a["who"] == "reference" else f"{a['name']}: {note}"
            if text not in seen:
                seen.add(text)
                caption.append(text)
    return dict(c=c, times=times, t_max=timeline["t_max_s"], timeline=timeline, timelines=timelines, actors=actors,
                reference=ref,
                caption=caption, user_name=None if user_row is None else _plain(user_row["name"]))


@functools.lru_cache(maxsize=64)
def _extent(leap_args, coat):
    """(x_min, x_max, y_max) in metres of everything drawn for one leap, x = 0 at the take-off hip."""
    leap = lemur.plan_leap(*leap_args)
    x0 = leap.hip_takeoff_xy[0]
    xs, ys = [], []
    for t in lemur.key_times(leap, "lite"):
        for s in lemur.shapes(leap, t, coat, "lite"):
            xs += [p[0] for p in s["points"]]
            ys += [p[1] for p in s["points"]]
    return min(xs) - x0, max(xs) - x0, max(ys)


def _extents(actors, pad):
    ex = [_extent(tuple(a["leap_args"]), a["coat"]) for a in actors]
    return min(e[0] for e in ex) - pad, max(e[1] for e in ex) + pad, max(e[2] for e in ex) + pad


def _label_levels(xs, gap):
    """Row (0 = top) for each landing label so labels closer than gap metres do not overlap."""
    last, levels = {}, [0] * len(xs)
    for i in sorted(range(len(xs)), key=lambda j: xs[j]):
        level = 0
        while level in last and xs[i] - last[level] < gap:
            level += 1
        last[level] = xs[i]
        levels[i] = level
    return levels


def _nice_step(span, target=9):
    for step in (0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 25.0, 50.0):
        if span / step <= target:
            return step
    return 100.0


# =============================================================================================
# figure
# =============================================================================================
class _Figure:
    """The matplotlib figure; render(t) paints the scene at simulation time t."""

    def __init__(self, scene):
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.lines import Line2D
        from matplotlib.patches import Rectangle

        self.scene, self.plt = scene, plt
        self.pal = pal = lemur.palette(THEME)
        ref, actors, tl = scene["reference"], scene["actors"], scene["timeline"]
        pub = ref["published_range"]
        close = [a for a in actors if a["main"]]
        bands = [a for a in actors if a["band"]]
        Lmax = max(a["L_m"] for a in actors)
        caption = []
        for sentence in scene["caption"]:
            caption += textwrap.wrap(sentence, CAPTION_WRAP)

        # ---- layout, inches -------------------------------------------------------------------
        left, right, top, gap, xlabel = 0.62, 0.22, 0.86, 0.50, 0.42
        bottom = 0.14 + CAPTION_LINE_IN * len(caption)
        cx0, cx1, cy1 = _extents(close, 0.10 * Lmax)
        close_levels = _label_levels([a["range_m"] for a in close], 0.30 * (cx1 - cx0))
        strip_in = 0.36 + 0.20 * (max(close_levels) + 1)            # ground strip under the close-up
        if CLOSE_W * cy1 / (cx1 - cx0) + strip_in > CLOSE_H_MAX:    # too tall: show more ground to the right
            cx1 = cx0 + CLOSE_W * cy1 / (CLOSE_H_MAX - strip_in)
        cy0 = -strip_in * (cx1 - cx0) / CLOSE_W
        h_close = CLOSE_W * (cy1 - cy0) / (cx1 - cx0)
        ax_w = FIG_W - left - right
        wx0, wx1, wy1 = _extents(actors, 0.25 * Lmax)
        wx1 = max([wx1, pub["max_m"] + 0.1] + [a["band"]["high_m"] + 0.1 for a in bands])
        wide_levels = _label_levels([a["range_m"] for a in actors], 0.085 * (wx1 - wx0))
        wstrip_in = 0.36 + 0.19 * (max(wide_levels) + 1)
        # head room for the highest name tag (see _actor: tag_dy of the top rank, plus tag_room), so the
        # tag of the highest leap is never pushed down onto the animal at the apex
        wy1 = max(wy1, wy1 - 0.25 * Lmax + (TAG_BASE_IN + TAG_STEP_IN * (len(DRAW_ORDER) - 1) + 2 * TAG_ROOM_IN)
                  * (wx1 - wx0) / ax_w)
        wy0 = -wstrip_in * (wx1 - wx0) / ax_w
        h_wide = ax_w * (wy1 - wy0) / (wx1 - wx0)
        fig_h = top + h_close + gap + h_wide + xlabel + bottom
        fig_h = 2 * int(-(-fig_h * DPI // 2)) / DPI                 # even number of pixels (H.264 needs it)
        self.fig = fig = plt.figure(figsize=(FIG_W, fig_h), dpi=DPI, facecolor=PAGE)
        y_close = bottom + xlabel + h_wide + gap
        self.ax_close = fig.add_axes([left / FIG_W, y_close / fig_h, CLOSE_W / FIG_W, h_close / fig_h])
        self.ax_wide = fig.add_axes([left / FIG_W, (bottom + xlabel) / fig_h, ax_w / FIG_W, h_wide / fig_h])
        an = ref["animal"]
        who = f"{an['common_name']} {an['name']}" + (f" and {scene['user_name']}" if scene["user_name"] else "")
        fig.text(left / FIG_W, 1 - 0.24 / fig_h, f"Leap simulator: {who}", ha="left", va="center", fontsize=14,
                 color=INK, fontweight="bold")
        fig.text(left / FIG_W, 1 - 0.47 / fig_h,
                 "the estimated maximum leap (energy budget) beside the earlier hypotheses for the same animal; "
                 "the animal is an illustration, the hip path and the distances are the model",
                 ha="left", va="center", fontsize=9,
                 color=MUTED)

        for ax, (x0, x1, y0, y1) in ((self.ax_close, (cx0, cx1, cy0, cy1)), (self.ax_wide, (wx0, wx1, wy0, wy1))):
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
            ax.set_aspect("equal")
            ax.set_facecolor(pal["sky"])
            ax.add_patch(Rectangle((x0, y0), x1 - x0, -y0, color=pal["ground"], zorder=1, linewidth=0))
            ax.axhline(0, color=pal["ground_line"], linewidth=1.2, zorder=3)
            for side in ("top", "right", "bottom", "left"):
                ax.spines[side].set_visible(False)
            step = _nice_step(x1 - x0)
            ticks = [i * step for i in range(int(x0 / step), int(x1 / step) + 1)]
            ax.set_xticks(ticks)
            ax.set_yticks([i * step for i in range(0, int(y1 / step) + 1)])
            ax.tick_params(colors=MUTED, labelsize=8, length=3)
            for x in ticks:                                     # distance ticks on the ground line
                ax.plot([x, x], [0, -0.07 * (x1 - x0) / (CLOSE_W if ax is self.ax_close else ax_w)],
                        color=pal["ground_line"], linewidth=1.0, zorder=3)
            ax.set_ylabel("Height (m)", fontsize=8.5, color=INK)
        self.ax_wide.set_xlabel("Horizontal distance from the hip at take-off (m)", fontsize=9, color=INK)
        names = " and ".join(dict.fromkeys(("the reference lemur" if a["who"] == "reference" else a["name"])
                                           for a in close))
        kinds = " / ".join(dict.fromkeys(a["label"].lower() for a in close))
        self.ax_close.set_title(f"Close-up: the {kinds} leap of {names}", loc="left", fontsize=9.5,
                                color=INK, pad=4)
        # low to high estimate of the landing point: a faint band on the ground of both lanes
        for ax, width_in in ((self.ax_close, CLOSE_W), (self.ax_wide, ax_w)):
            x0, x1 = ax.get_xlim()
            mpi = (x1 - x0) / width_in
            for a in bands:
                lo, hi = max(a["band"]["low_m"], x0), min(a["band"]["high_m"], x1)
                if hi > lo:
                    ax.add_patch(Rectangle((lo, -0.07 * mpi), hi - lo, 0.14 * mpi, color=a["colour"],
                                           alpha=BAND_ALPHA, zorder=3.5, linewidth=0))
        self.ax_wide.set_title("All leaps on the same scale and the same clock; distances are measured at the hip",
                               loc="left", fontsize=9.5,
                               color=INK, pad=4)

        # published lab distances: a bar just under the ground line of both lanes
        for ax, width_in, levels in ((self.ax_close, CLOSE_W, close_levels), (self.ax_wide, ax_w, wide_levels)):
            x0, x1 = ax.get_xlim()
            mpi = (x1 - x0) / width_in                               # metres per inch
            y = -(0.20 + 0.20 * (max(levels) + 1) + 0.03) * mpi if ax is self.ax_close else \
                -(0.20 + 0.19 * (max(levels) + 1) + 0.03) * mpi
            lo, hi = max(pub["min_m"], x0), min(pub["max_m"], x1)
            if hi > lo:
                ax.add_patch(Rectangle((lo, y - 0.035 * mpi), hi - lo, 0.07 * mpi, color=BAND, zorder=4, linewidth=0))
                ax.text(hi + 0.06 * mpi if hi + 2.6 * mpi < x1 else lo - 0.06 * mpi, y,
                        f"published lab jumps {pub['min_m']:g}-{pub['max_m']:g} m",
                        ha="left" if hi + 2.6 * mpi < x1 else "right", va="center", fontsize=7.5, color=INK, zorder=4)

        # ---- information panel, right of the close-up ---------------------------------------------
        px = (left + CLOSE_W + 0.30) / FIG_W
        py = (y_close + h_close) / fig_h

        def line(dy_in):
            return py - dy_in / fig_h

        self.clock = fig.text(px, line(0.16), "", ha="left", va="center", fontsize=17, color=INK, family="monospace")
        self.tag = fig.text(px, line(0.56), "", ha="left", va="center", fontsize=10.5, color="white",
                            fontweight="bold", bbox=dict(boxstyle="round,pad=0.35", facecolor=INK, edgecolor="none"))
        self.after = fig.text(px, line(0.92), "", ha="left", va="center", fontsize=8.5, color=MUTED, style="italic")
        y = 1.28
        est = ref["max_estimate"]
        marked = {m["model"] for a in actors if a["who"] == "reference" for m in a["marks"]}
        for a in actors:                                    # leaps shown as a mark only: an open triangle on the ground
            for mark in a["marks"]:
                self.ax_wide.plot([mark["range_m"]], [0.0], marker="v", markersize=7, markerfacecolor="none",
                                  markeredgecolor=mark["colour"], markeredgewidth=1.6, linestyle="none", zorder=39,
                                  clip_on=False)
        for key in LEGEND_ORDER:
            if key == MAX and est["status"] != "ok":
                continue
            m = est["central"] if key == MAX else ref["models"][key]
            fig.add_artist(Rectangle((px, line(y + 0.065)), 0.16 / FIG_W, 0.13 / fig_h, transform=fig.transFigure,
                                     color=MODEL_COLOURS[key], linewidth=0))
            text = (f"{SHORT[key]}: {m['max_range_m']:.2f} m (range {est['range_m']['low']:.2f}-"
                    f"{est['range_m']['high']:.2f} m)" if key == MAX else
                    f"{SHORT[key]}: k = {m['k']:.1f} body weights, {m['max_range_m']:.2f} m"
                    + (" (open mark)" if key in marked else ""))
            fig.text(px + 0.26 / FIG_W, line(y), text, ha="left", va="center", fontsize=9.5, color=INK,
                     fontweight="bold" if key == MAX else "normal")
            y += 0.24
        notes = ["Colours mark the model (name tag, hip path, landing mark);", "the earlier hypotheses are tinted."]
        if bands:
            notes.append("Faint band on the ground: low to high estimate of the landing.")
        if scene["user_name"]:
            notes.append(f"Ringed tail: the reference lemur. Plain brown: {scene['user_name']}.")
        notes += textwrap.wrap(
            f"Grey bar: published lab running jumps, {pub['min_m']:g}-{pub['max_m']:g} m "
            f"({pub['refers_to'].replace('FLAG: ', '')}); task distances in a lab setup, not maximum leaps.", 62)
        y += 0.06
        for text in notes:
            fig.text(px, line(y), text, ha="left", va="center", fontsize=8, color=MUTED)
            y += 0.17
        for i, text in enumerate(caption):
            fig.text(left / FIG_W, (bottom - 0.12 - CAPTION_LINE_IN * i) / fig_h, text, ha="left", va="center",
                     fontsize=7.4, color=MUTED)
        slow = tl["pushoff_slowdown"]
        self.tag_push = (f"slow motion x {slow:.1f} until the last take-off ({tl['t_push_max_s']:.3f} s)"
                         if slow >= 1.05 else "real time")
        self.tag_flight = "real time"

        # ---- actors -------------------------------------------------------------------------------
        self.static_dynamic = [self.clock, self.tag, self.after]
        self.sets = []
        for ax, group, levels, width_in in ((self.ax_close, close, close_levels, CLOSE_W),
                                            (self.ax_wide, actors, wide_levels, ax_w)):
            x0, x1 = ax.get_xlim()
            ppm = width_in * DPI / (x1 - x0)                         # pixels per metre
            for order, (a, level) in enumerate(zip(group, levels)):
                self.sets.append(self._actor(ax, a, ppm, level, order, len(group), Line2D))
        self._background = None

    def _actor(self, ax, a, ppm, level, order, count, Line2D):
        wide = ax is self.ax_wide
        leap = actor_leap(a)
        colour = a["colour"]
        x0, x1 = ax.get_xlim()
        mpi = DPI / ppm                                              # metres per inch
        hx0 = leap.hip_takeoff_xy[0]
        ts = [leap.t_end * i / 240 for i in range(241)]
        trail = [(t,) + tuple(lemur.hip_at(leap, min(t, leap.t_land))[0]) for t in ts if t <= leap.t_land]
        art = dict(
            trail=ax.plot([], [], color=colour, linewidth=1.3, linestyle=(0, (3, 2)), zorder=5, alpha=0.9)[0],
            mark=ax.plot([], [], marker="v", color=colour, markersize=7, markeredgecolor="white",
                         markeredgewidth=0.6, linestyle="none", zorder=40)[0],
            leader=ax.plot([], [], color=colour, linewidth=0.9, zorder=4)[0],
        )
        step = 0.19 if wide else 0.20
        y_text = -(0.13 + step * level) * mpi
        art["landed"] = ax.text(a["range_m"], y_text, "", fontsize=8.5, color=colour, fontweight="bold", ha="center",
                                va="top", zorder=41,
                                bbox=dict(facecolor=self.pal["ground"], edgecolor="none", pad=1.0, alpha=0.85))
        if a["range_m"] > x0 + 0.90 * (x1 - x0):
            art["landed"].set_ha("right")
        show_tag = wide or count > 1
        tag_text = a["label"] if a["who"] == "reference" else f"{_plain(a['name'], 14)}: {a['label']}"
        art["name"] = ax.text(0, 0, tag_text if show_tag else "", fontsize=7.5, color=colour, fontweight="bold",
                              ha="center", va="bottom", zorder=42)
        user = a["who"] == "user"
        # name tags of one animal's three models are stacked; in the crowded same-scale lane the
        # user's tags go under the animal while it is high enough, the reference's stay above
        order_of = DRAW_ORDER if a["model"] in DRAW_ORDER else FALLBACK_ORDER
        rank = len(order_of) - 1 - order_of.index(a["model"]) if wide else 0
        label = f"{a['range_m']:.2f} m" if wide else \
            ((a["name"] + ", " if user else "") + f"{a['label']}: hip travelled {a['range_m']:.2f} m")
        return dict(a=a, ax=ax, leap=leap, art=art, trail=trail, hx0=hx0, label=label, leader_y=(0.0, y_text),
                    line_px=lemur.line_px(a["L_m"] * ppm), pal=lemur.palette(THEME, a["coat"], a["tint"]),
                    tag_dy=(TAG_BASE_IN + TAG_STEP_IN * rank) * mpi, tag_max=ax.get_ylim()[1] - TAG_ROOM_IN * mpi,
                    tag_below=wide and user, tag_room=TAG_ROOM_IN * mpi,
                    tag_far=(TAG_BASE_IN + TAG_STEP_IN * (rank + 3)) * mpi,
                    detail=a["detail"] if wide else "full",
                    z=20.0 + order)

    def render(self, now):
        """Paint the scene at simulation time `now` (s); return an RGB PIL image."""
        from PIL import Image

        canvas = self.fig.canvas
        if self._background is None:
            for s in self.sets:
                for artist in s["art"].values():
                    artist.set_animated(True)
            for artist in self.static_dynamic:
                artist.set_animated(True)
            canvas.draw()
            self._background = canvas.copy_from_bbox(self.fig.bbox)
        tl = self.scene["timeline"]
        self.clock.set_text(f"t = {now:.3f} s")
        self.tag.set_text(self.tag_push if now < tl["t_push_max_s"] - 1e-12 else self.tag_flight)
        after = [s for s in self.sets if s["ax"] is self.ax_close and s["a"]["settle_note"]
                 and now > s["a"]["landing_s"] + 1e-12]
        self.after.set_text(lemur.SETTLE_NOTE if after else "")
        temp = []
        drawn = []
        for s in self.sets:
            shape_list = lemur.shapes(s["leap"], now, s["a"]["coat"], s["detail"])
            xy = [p for sh in shape_list if sh["layer"] >= 0 for p in sh["points"]]
            xs = [p[0] - s["hx0"] for p in xy]
            drawn.append((shape_list, min(xs), max(xs), max(p[1] for p in xy), min(p[1] for p in xy)))
        for s, (shape_list, left, right, top, low) in zip(self.sets, drawn):
            a, art, leap, ax = s["a"], s["art"], s["leap"], s["ax"]
            # a name tag above the animal also clears every other animal of the panel that stands
            # on the same spot (push-off): the lift fades out as the animals move apart
            for other, (_, left2, right2, top2, _) in zip(self.sets, drawn):
                if other is not s and other["ax"] is ax and top2 > top:
                    share = (min(right, right2) - max(left, left2)) / max(right - left, 1e-12)
                    top += (top2 - top) * min(1.0, max(0.0, 4.0 * share))
            temp.append((ax, lemur.paint_matplotlib(ax, shape_list, s["pal"], s["line_px"], zorder=s["z"], dx=-s["hx0"])))
            J = lemur.pose(leap, now)
            hip = (J["hip"][0] - s["hx0"], J["hip"][1])
            pts = [(x - s["hx0"], y) for t, x, y in s["trail"] if t <= now]
            if now <= leap.t_land:
                pts.append(hip)
            art["trail"].set_data([p[0] for p in pts], [p[1] for p in pts])
            tag_x = 0.5 * (hip[0] + J["head"][0] - s["hx0"])
            if s["tag_below"] and low - s["tag_dy"] - s["tag_room"] > 0:
                art["name"].set_va("top")
                art["name"].set_position((tag_x, low - s["tag_dy"]))
            else:
                art["name"].set_va("bottom")
                art["name"].set_position((tag_x, min(top + (s["tag_far"] if s["tag_below"] else s["tag_dy"]), s["tag_max"])))
            if now >= a["landing_s"] - 1e-12:
                art["mark"].set_data([a["range_m"]], [0.0])
                art["landed"].set_text(s["label"])
                art["leader"].set_data([a["range_m"]] * 2, s["leader_y"])
            else:
                art["mark"].set_data([], [])
                art["landed"].set_text("")
                art["leader"].set_data([], [])
        canvas.restore_region(self._background)
        for s, (ax, polys) in zip(self.sets, temp):
            art = s["art"]
            ax.draw_artist(art["trail"])
            ax.draw_artist(art["leader"])
        for ax, polys in temp:
            for artist in polys:
                ax.draw_artist(artist)
        for s in self.sets:
            for name in ("mark", "landed", "name"):
                s["ax"].draw_artist(s["art"][name])
        for artist in self.static_dynamic:
            self.fig.draw_artist(artist)
        for ax, polys in temp:
            for artist in polys:
                artist.remove()
        w, h = canvas.get_width_height()
        rgba = Image.frombuffer("RGBA", (w, h), bytes(canvas.buffer_rgba()), "raw", "RGBA", 0, 1)
        return rgba.convert("RGB")

    def images(self):
        """One RGB image per scene time."""
        return [self.render(t) for t in self.scene["times"]]

    def close(self):
        self.plt.close(self.fig)


# =============================================================================================
# files
# =============================================================================================
def _write_gif(path, images, timeline):
    from PIL import Image

    # one palette for the whole file, from the first, a middle and the last frame together
    picks = [images[0], images[len(images) // 3], images[-1]]
    w, h = images[0].size
    sheet = Image.new("RGB", (w * len(picks), h))
    for i, im in enumerate(picks):
        sheet.paste(im, (i * w, 0))
    palette = sheet.quantize(colors=GIF_COLOURS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    frames = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]
    # GIF frame times are whole hundredths of a second: 30, 30, 40 ms averages 1/30 s
    durations = [(30, 30, 40)[i % 3] for i in range(len(frames))]
    durations[0] += int(round(timeline["hold_start_s"] * 1000))
    durations[-1] = int(round(timeline["hold_end_s"] * 1000))
    frames[0].save(path, format="GIF", save_all=True, append_images=frames[1:], duration=durations, loop=0,
                   optimize=False, disposal=1)


def _write_mp4(path, images, timeline, exe):
    """H.264, yuv420p, even dimensions, 30 fps; plays in QuickTime and in browsers."""
    w, h = images[0].size
    if w % 2 or h % 2:
        raise RuntimeError(f"frame size {w}x{h} is not even")
    cmd = [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS),
           "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", str(MP4_CRF), "-pix_fmt", "yuv420p",
           "-threads", "1", "-movflags", "+faststart", "-map_metadata", "-1", "-fflags", "+bitexact",
           "-flags:v", "+bitexact", str(path)]
    sequence = [images[0]] * int(round(timeline["hold_start_s"] * FPS)) + list(images) + \
               [images[-1]] * int(round(timeline["hold_end_s"] * FPS))
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for im in sequence:
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    err = proc.stderr.read().decode("utf-8", "replace")
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed: {err.strip()[:300]}")


def make_video(out_path=None, c=takeoff.C_CROUCH, table=None, user_row=None, n_frames=None, mp4=None):
    """Write the comparison video as a GIF and return its path.

    out_path=None writes results/leap_simulator.gif. user_row: optional analysed row to draw
    beside the reference lemur. n_frames: frames of the moving part (None = 30 per second of
    the clip timeline). mp4: True/False forces or forbids the extra .mp4 (same name, .mp4
    suffix); None writes it when the optional extra "video" is installed (ffmpeg_path()). The GIF is deterministic for
    fixed inputs in one environment; the .mp4 holds the same frames (its bytes depend on the
    ffmpeg build and are not compared).
    """
    out_path = RESULTS_DIR / GIF_NAME if out_path is None else Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    exe = None if mp4 is False else ffmpeg_path()
    if mp4 and exe is None:
        raise RuntimeError("mp4 requested but no ffmpeg program was found: install the optional extra \"video\" with "
                           "pip install -e '.[video]' (imageio-ffmpeg)")
    scene = build_scene(c, table, user_row, n_frames)
    view = _Figure(scene)
    try:
        images = view.images()
    finally:
        view.close()
    _write_gif(out_path, images, scene["timeline"])
    if exe is not None:
        target = out_path.with_suffix(".mp4")
        try:
            _write_mp4(target, images, scene["timeline"], exe)
        except Exception as exc:   # the GIF is the guaranteed output
            if target.exists():
                target.unlink()
            if mp4:
                raise
            print(f"mp4 not written ({type(exc).__name__}: {exc}); the GIF is complete", file=sys.stderr)
    return out_path


def gif_bytes(c=takeoff.C_CROUCH, table=None, user_row=None, n_frames=None):
    """The comparison video as GIF bytes, made in memory (nothing is written). Used by the local page."""
    scene = build_scene(c, table, user_row, n_frames)
    view = _Figure(scene)
    try:
        images = view.images()
    finally:
        view.close()
    buffer = io.BytesIO()
    _write_gif(buffer, images, scene["timeline"])
    return buffer.getvalue()


def save_stills(out_dir, count=6, c=takeoff.C_CROUCH, table=None, user_row=None, n_frames=None):
    """Write `count` evenly spaced frames of the video as PNG files; return their paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scene = build_scene(c, table, user_row, n_frames)
    n = len(scene["times"])
    view = _Figure(scene)
    paths = []
    try:
        for j in range(count):
            i = round(j * (n - 1) / max(count - 1, 1))
            path = out_dir / f"frame_{i:03d}.png"
            view.render(scene["times"][i]).save(path)
            paths.append(path)
    finally:
        view.close()
    return paths


def main():
    """Write results/leap_simulator.gif (and .mp4 when the optional extra "video" is installed)."""
    gif = make_video()
    print(f"wrote {gif}")
    if gif.with_suffix(".mp4").is_file():
        print(f"wrote {gif.with_suffix('.mp4')}")
    else:
        print("no ffmpeg program: the .mp4 was skipped (pip install -e '.[video]' adds one)")


if __name__ == "__main__":
    main()
