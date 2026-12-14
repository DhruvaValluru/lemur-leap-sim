"""Side-by-side video of the articulated leap (SPEC M8).

Shows the reference lemur (one measured Lemur catta) making the force-limited "realistic"
leap, beside what Model A and Model B predict for the SAME animal, on one clock. Optionally a
user's animal is added. Every position comes from leapsim.kinematics, whose numbers come from
leapsim.takeoff and leapsim.flight; nothing is computed here except where to draw.

Top panel: close-up of the force-limited leap (its own scale). Bottom panel: all leaps on one
scale. x = 0 is the hip at take-off, so the x axis reads leap distance directly.

Always writes a GIF (Pillow). Also writes an .mp4 beside it if an ffmpeg binary is already on
this machine; nothing is installed or downloaded. No TIFFs, no data/, no network.
"""

import shutil
import sys
from pathlib import Path

from leapsim import experiments, kinematics, reference, takeoff

RESULTS_DIR = experiments.RESULTS_DIR
GIF_NAME = "leap_simulator.gif"
N_FRAMES = 84          # frames from the start of push-off to the last landing
HOLD_FRAMES = 12       # still frames at the end
FRAME_MS = 50          # frame time in the file, ms
DPI = 80
GIF_COLOURS = 128      # palette size of each GIF frame
FIG_W = 9.6            # inches
CAPTION_LINE_IN = 0.165   # height of one caption line, inches
# Okabe-Ito colourblind-safe colours, one per model
MODEL_COLOURS = {reference.FORCE_LIMITED: "#009E73", "B": "#0072B2", "A": "#D55E00"}
SHORT = {reference.FORCE_LIMITED: "Force-limited", "B": "Model B", "A": "Model A"}
DRAW_ORDER = ("A", "B", reference.FORCE_LIMITED)   # the realistic leap is drawn last, on top
INK = "#222222"
MUTED = "#555555"
GROUND = "#8a8a8a"
BAND = "#b9b9b9"
LABEL_BOX = dict(facecolor="white", edgecolor="none", pad=1.2)


def ffmpeg_path():
    """Path of an ffmpeg binary already on this machine, or None. Nothing is installed."""
    return shutil.which("ffmpeg")


def _plain(text, limit=28):
    """A user-supplied name made safe for matplotlib text (no mathtext, one line, short)."""
    text = " ".join(str(text).split()).replace("$", r"\$")
    return text if len(text) <= limit else text[:limit - 3] + "..."


def build_scene(c=takeoff.C_CROUCH, table=None, user_row=None, n_frames=N_FRAMES):
    """Everything the video draws, as plain data. Returns a dict.

    times: n_frames instants (s) from the start of push-off to the last landing.
    actors: list of dicts with who ("reference" | "user"), name, model (key), label,
      colour, range_m, takeoff_s, landing_s and points {name: [[x, y], ...]} in metres,
      shifted so that the hip at take-off is at x = 0.
    reference: reference.reference_leap(c, table). caption: list of lines.
    user_row: one row of analyze.analyze_table(...)["rows"] (must be drawable), or None.
    """
    if n_frames < 2:
        raise ValueError("n_frames must be at least 2")
    ref = reference.reference_leap(c, table)
    animals = [("reference", ref["animal"], ref["models"])]
    if user_row is not None:
        animals.append(("user", user_row, user_row["models"]))
    t_max = max(m["pushoff_time_s"] + m["flight_time_s"] for _, _, models in animals for m in models.values())
    times = [t_max * i / (n_frames - 1) for i in range(n_frames)]
    actors = []
    for who, animal, models in animals:
        for key in DRAW_ORDER:
            m = models[key]
            fr = kinematics.leap_frames(animal["L1_m"], animal["L2_m"], animal["L3_m"], animal["mass_kg"], c,
                                        m["k"], m["best_angle_rad"], times=times)
            x0 = fr["meta"]["hip_takeoff_xy"][0]
            points = {name: [[x - x0, y] for x, y in pts] for name, pts in fr["points"].items()}
            actors.append(dict(
                who=who, name=_plain(animal["name"]), model=key, label=SHORT[key], colour=MODEL_COLOURS[key],
                range_m=fr["meta"]["range_m"], takeoff_s=fr["meta"]["t_pushoff_s"],
                landing_s=fr["meta"]["t_total_s"], L_m=fr["meta"]["L_m"],
                head_radius_m=fr["meta"]["head_radius_m"], points=points, k=m["k"]))
    a, pub, force = ref["animal"], ref["published_range"], ref["force"]
    pooled = pub["refers_to"].replace("FLAG: ", "")
    caption = [
        f"Reference animal: ONE measured {a['common_name']}, {a['name']} (leg {a['L_m']:.3f} m, {a['mass_kg']:g} kg); "
        "not a population average.",
        f"c = {c:.2f} is an ASSUMPTION. Force-limited uses k = {force['k']:g} body weights. ASSUMPTION: a published "
        "VERTICAL PEAK force",
        f"for RUNNING jumps ({pooled}) is used as the MEAN force of a STANDING leap:",
        "an upper-bound style illustration for those lab jumps only; not a limit on the animal, not a measurement.",
        reference.FORCE_NOT_MAX_NOTE,
        f"Models A and B use the bushbaby calibration (k = {ref['models']['A']['k']:.1f} for A), which is not "
        "believable.",
        reference.DIAGRAM_NOTE,
        "Body shape (trunk, head, arm, tail) and the way the leg folds are ILLUSTRATION ONLY. No drag, level "
        "landing, landing forces not modelled.",
    ]
    return dict(c=c, times=times, t_max=t_max, actors=actors, reference=ref, caption=caption,
                user_name=None if user_row is None else _plain(user_row["name"]))


def _extent(actors, pad):
    xs = [x for a in actors for pts in a["points"].values() for x, _ in pts]
    ys = [y for a in actors for pts in a["points"].values() for _, y in pts]
    r = max(a["head_radius_m"] for a in actors)
    return min(xs) - r - pad, max(xs) + r + pad, max(ys) + r + pad


class _Figure:
    """The matplotlib figure and its artists; draw(i) moves them to frame i."""

    def __init__(self, scene):
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.lines import Line2D
        from matplotlib.patches import Circle, Rectangle

        self.scene, self.plt = scene, plt
        ref = scene["reference"]
        pub = ref["published_range"]
        actors = scene["actors"]
        close = [a for a in actors if a["model"] == reference.FORCE_LIMITED]

        # panel limits in metres (equal aspect in both)
        cx0, cx1, cy1 = _extent(close, 0.05)
        cx1 = max(cx1, pub["max_m"] + 0.12)
        close_levels = _label_levels([b["range_m"] for b in close], 0.22 * (cx1 - cx0))
        cy0 = -0.30 * max(1.0, (cx1 - cx0) / 2.9) * (1.0 + 0.45 * max(close_levels))
        wx0, wx1, wy1 = _extent(actors, 0.15)
        wide_levels = _label_levels([b["range_m"] for b in actors], 0.20 * (wx1 - wx0))
        wy0 = -(0.05 + 0.035 * (max(wide_levels) + 1)) * (wx1 - wx0)
        extra = CAPTION_LINE_IN * (len(scene["caption"]) - 1)     # room for the caption lines, inches
        left, right, top, gap, bottom = 0.72, 0.22, 0.98, 0.62, 1.29 + extra   # inches
        ax_w = FIG_W - left - right
        h_close = ax_w * (cy1 - cy0) / (cx1 - cx0)
        h_wide = ax_w * (wy1 - wy0) / (wx1 - wx0)
        fig_h = top + h_close + gap + h_wide + bottom
        self.fig = fig = plt.figure(figsize=(FIG_W, fig_h))
        self.ax_close = fig.add_axes([left / FIG_W, (bottom + h_wide + gap) / fig_h, ax_w / FIG_W, h_close / fig_h])
        self.ax_wide = fig.add_axes([left / FIG_W, bottom / fig_h, ax_w / FIG_W, h_wide / fig_h])
        a = ref["animal"]
        who = f"{a['common_name']} {a['name']}" + (f" and {scene['user_name']}" if scene["user_name"] else "")
        fig.text(0.5, 1 - 0.22 / fig_h, f"Leap simulator: {who}", ha="center", va="center", fontsize=13, color=INK)
        fig.text(0.5, 1 - 0.47 / fig_h, "a force-limited leap beside what Models A and B predict for the same animal",
                 ha="center", va="center", fontsize=9.5, color=MUTED)

        for ax, (x0, x1, y0, y1), step in ((self.ax_close, (cx0, cx1, cy0, cy1), 0.25),
                                           (self.ax_wide, (wx0, wx1, wy0, wy1), 1.0)):
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
            ax.set_aspect("equal")
            ax.axhline(0, color=GROUND, linewidth=1.3, zorder=1)
            ax.axhspan(y0, 0, color="#f3f1ec", zorder=0)
            for side in ("top", "right", "bottom"):
                ax.spines[side].set_visible(False)
            ax.spines["left"].set_bounds(0, y1)
            n = int(x1 / step)
            ax.set_xticks([i * step for i in range(0, n + 1)])
            ax.set_yticks([i * step for i in range(0, int(y1 / step) + 1)])
            ax.tick_params(colors=MUTED, labelsize=8.5, length=3)
            ax.grid(True, axis="x", color="#e1e1e1", linewidth=0.6)
            ax.set_axisbelow(True)
            ax.set_ylabel("Height (m)", fontsize=9, color=INK)
        self.ax_wide.set_xlabel("Horizontal distance from the hip at take-off (m)", fontsize=9.5, color=INK)
        self.ax_close.set_title("Close-up (own scale): the force-limited leap", loc="left", fontsize=9.5, color=INK, pad=4)
        self.ax_wide.set_title("All leaps on the same scale and the same clock", loc="left", fontsize=9.5, color=INK, pad=4)

        # published lab distances, drawn under the ground line of the close-up
        band_h = 0.045
        band_y = -0.125 - 0.075 * max(close_levels)
        self.ax_close.add_patch(Rectangle((pub["min_m"], band_y - band_h / 2), pub["max_m"] - pub["min_m"], band_h,
                                          color=BAND, zorder=2))
        self.ax_close.text(
            cx1 - 0.02, band_y - 0.8 * band_h, va="top", ha="right", fontsize=8, color=MUTED, linespacing=1.25,
            s=f"published lab running jumps, {pub['min_m']:g}-{pub['max_m']:g} m "
              f"({pub['refers_to'].replace('FLAG: ', '')})\ndistances set by the experimenters, not maximum leaps")
        self.clock = self.ax_close.text(0.008, 0.97, "", transform=self.ax_close.transAxes, ha="left", va="top",
                                        fontsize=9, color=MUTED)
        dt = scene["times"][1] - scene["times"][0]
        self.speed_note = f"playback at {dt * 1000.0 / FRAME_MS:.2f}x real speed"

        self.sets, self.dynamic = [], [self.clock]
        for ax, group, levels in ((self.ax_close, close, close_levels), (self.ax_wide, actors, wide_levels)):
            x0, x1 = ax.get_xlim()
            ppm = ax_w * 72.0 / (x1 - x0)   # points per metre in this panel
            for actor, level in zip(group, levels):
                self.sets.append(self._actor(ax, actor, ppm, level, Line2D, Circle, ax is self.ax_wide))

        handles = [Line2D([], [], color=MODEL_COLOURS[k], linewidth=5, solid_capstyle="round",
                          label=f"{SHORT[k]}: k = {ref['models'][k]['k']:.1f} body weights, "
                                f"{ref['models'][k]['max_range_m']:.2f} m")
                   for k in reversed(DRAW_ORDER)]
        if scene["user_name"]:
            handles.append(Line2D([], [], color=MUTED, linewidth=5, alpha=0.45, solid_capstyle="round",
                                  label=f"paler figures: {scene['user_name']} (same colours)"))
        fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, (0.36 + extra) / fig_h), ncol=2, fontsize=8.5,
                   frameon=False, labelcolor=INK, columnspacing=1.6, handlelength=1.6)
        for i, line in enumerate(scene["caption"]):
            fig.text(0.5, (0.20 + extra - CAPTION_LINE_IN * i) / fig_h, line, ha="center", va="center", fontsize=7.6, color=MUTED)

    def _actor(self, ax, a, ppm, level, Line2D, Circle, wide):
        user = a["who"] == "user"
        alpha = 0.45 if user else 1.0
        colour = a["colour"]
        z = 6 if a["model"] == reference.FORCE_LIMITED else 4

        def width(metres, least):
            return max(metres * ppm, least)

        L = a["L_m"]
        kw = dict(color=colour, alpha=alpha, solid_capstyle="round", solid_joinstyle="round")
        art = dict(
            path=ax.plot([], [], color=colour, alpha=0.5 * alpha, linewidth=1.0, linestyle=(0, (3, 2)), zorder=2)[0],
            tail=ax.plot([], [], linewidth=width(0.11 * L, 1.6), zorder=z, **kw)[0],
            arm=ax.plot([], [], linewidth=width(0.07 * L, 1.2), zorder=z, **kw)[0],
            trunk=ax.plot([], [], linewidth=width(0.22 * L, 2.6), zorder=z, **kw)[0],
            leg=ax.plot([], [], linewidth=width(0.10 * L, 1.6), zorder=z + 1, **kw)[0],
            joints=ax.plot([], [], "o", color="white", markeredgecolor=colour, alpha=alpha,
                           markersize=width(0.085 * L, 0.0), markeredgewidth=0.8, zorder=z + 2)[0],
            head=Circle((0, 0), a["head_radius_m"], color=colour, alpha=alpha, zorder=z),
        )
        ax.add_patch(art["head"])
        if wide and ppm * L < 30:
            art["joints"].set_visible(False)   # too small to show joint dots
        x0, x1 = ax.get_xlim()
        y_text = -(0.022 + 0.035 * level) * (x1 - x0) if wide else -0.03 - 0.075 * level
        art["mark"] = ax.plot([], [], "|", color=colour, alpha=alpha, markersize=11, markeredgewidth=2.0, zorder=5)[0]
        art["leader"] = ax.plot([], [], color=colour, alpha=alpha, linewidth=0.8, zorder=2)[0]
        art["landed"] = ax.text(a["range_m"], y_text, "", fontsize=8.5, color=colour,
                                alpha=alpha, fontweight="bold", ha="center", va="top", zorder=7, bbox=LABEL_BOX)
        art["leader_y"] = (0.0, y_text) if level else None
        # in the crowded same-scale panel the user's labels are the paler ones (see the legend)
        tag = f"{a['range_m']:.2f} m" if user and wide else (
            (a["name"] + ", " if user else "") + f"{a['label']}: {a['range_m']:.2f} m")
        if a["range_m"] > x0 + 0.88 * (x1 - x0):
            art["landed"].set_ha("right")
        self.dynamic += [v for v in art.values() if hasattr(v, "set_animated")]
        return dict(a=a, art=art, tag=tag)

    def draw(self, frame):
        scene = self.scene
        i = min(frame, len(scene["times"]) - 1)
        now = scene["times"][i]
        self.clock.set_text(f"t = {now:.3f} s after the start of push-off\n{self.speed_note}")
        for s in self.sets:
            a, art, p = s["a"], s["art"], s["a"]["points"]
            art["leg"].set_data(*zip(p["hip"][i], p["knee"][i], p["ankle"][i], p["toe"][i]))
            art["joints"].set_data(*zip(p["hip"][i], p["knee"][i], p["ankle"][i]))
            art["trunk"].set_data(*zip(p["hip"][i], p["shoulder"][i]))
            art["arm"].set_data(*zip(p["shoulder"][i], p["hand"][i]))
            art["tail"].set_data(*zip(p["hip"][i], p["tail_mid"][i], p["tail_tip"][i]))
            art["head"].center = tuple(p["head"][i])
            art["path"].set_data(*zip(*p["hip"][:i + 1]))
            if now >= a["landing_s"] - 1e-12:
                art["mark"].set_data([a["range_m"]], [0.0])
                art["landed"].set_text(s["tag"])
                if art["leader_y"]:
                    art["leader"].set_data([a["range_m"]] * 2, art["leader_y"])
            else:
                art["mark"].set_data([], [])
                art["landed"].set_text("")
                art["leader"].set_data([], [])
        return []

    def images(self, n_total):
        """Render frames 0 .. n_total-1 as PIL images. The fixed parts are drawn once."""
        from PIL import Image

        canvas = self.fig.canvas
        self.fig.set_dpi(DPI)
        for artist in self.dynamic:
            artist.set_animated(True)
        canvas.draw()
        background = canvas.copy_from_bbox(self.fig.bbox)
        order = sorted(self.dynamic, key=lambda artist: artist.get_zorder())   # stable: ties keep creation order
        out = []
        for frame in range(n_total):
            self.draw(frame)
            canvas.restore_region(background)
            for artist in order:
                artist.axes.draw_artist(artist)
            rgba = Image.frombuffer("RGBA", canvas.get_width_height(), bytes(canvas.buffer_rgba()), "raw", "RGBA", 0, 1)
            out.append(rgba.convert("RGB"))
        # one palette for the whole file, taken from the last frame (every leap has landed, so
        # every colour is present); per-frame palettes would let the colours drift
        palette = out[-1].quantize(colors=GIF_COLOURS, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        out = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in out]
        for artist in self.dynamic:
            artist.set_animated(False)
        return out

    def close(self):
        self.plt.close(self.fig)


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


def make_video(out_path=None, c=takeoff.C_CROUCH, table=None, user_row=None, n_frames=N_FRAMES, mp4=None):
    """Write the comparison video as a GIF and return its path.

    out_path=None writes results/leap_simulator.gif. user_row: optional analysed row to draw
    beside the reference lemur. mp4: True/False forces or forbids the extra .mp4 (same name,
    .mp4 suffix); None writes it only if ffmpeg is already on this machine. The output is
    deterministic for fixed inputs in one environment.
    """
    out_path = RESULTS_DIR / GIF_NAME if out_path is None else Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    want_mp4 = ffmpeg_path() is not None if mp4 is None else bool(mp4)
    if want_mp4 and ffmpeg_path() is None:
        raise RuntimeError("mp4 requested but no ffmpeg binary is on this machine (none is installed here)")
    scene = build_scene(c, table, user_row, n_frames)
    view = _Figure(scene)
    try:
        frames = view.images(n_frames + HOLD_FRAMES)
        frames[0].save(out_path, format="GIF", save_all=True, append_images=frames[1:], duration=FRAME_MS, loop=0,
                       optimize=False, disposal=1)
        if want_mp4:
            from matplotlib.animation import FFMpegWriter, FuncAnimation

            try:
                anim = FuncAnimation(view.fig, view.draw, frames=n_frames + HOLD_FRAMES, interval=FRAME_MS, blit=False)
                anim.save(out_path.with_suffix(".mp4"), dpi=DPI, writer=FFMpegWriter(
                    fps=1000 / FRAME_MS, codec="libx264",
                    extra_args=["-pix_fmt", "yuv420p", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-fflags", "+bitexact"]))
            except Exception as exc:   # the GIF is the guaranteed output
                if mp4:
                    raise
                print(f"mp4 not written ({type(exc).__name__}: {exc}); the GIF is complete", file=sys.stderr)
    finally:
        view.close()
    return out_path


def save_stills(out_dir, count=6, c=takeoff.C_CROUCH, table=None, user_row=None, n_frames=N_FRAMES):
    """Write `count` evenly spaced frames of the video as PNG files; return their paths."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    scene = build_scene(c, table, user_row, n_frames)
    view = _Figure(scene)
    paths = []
    try:
        for j in range(count):
            i = round(j * (n_frames - 1) / max(count - 1, 1))
            view.draw(i)
            path = out_dir / f"frame_{i:03d}.png"
            view.fig.savefig(path, dpi=DPI)
            paths.append(path)
    finally:
        view.close()
    return paths


def main():
    """Write results/leap_simulator.gif (and .mp4 if ffmpeg is already installed)."""
    gif = make_video()
    print(f"wrote {gif}")
    if gif.with_suffix(".mp4").is_file():
        print(f"wrote {gif.with_suffix('.mp4')}")


if __name__ == "__main__":
    main()
