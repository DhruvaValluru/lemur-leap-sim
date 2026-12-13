"""Figures and animation (SPEC M7).

One leap per MEASURED species (status 'ok' in the segment table). Species with no measured
leg are named in the caption and never drawn. No TIFFs, no data/, no network.
Units: metres, seconds, m/s, radians. No drag, level landing.
"""

import math
from pathlib import Path

from leapsim import G, experiments, takeoff

RESULTS_DIR = experiments.RESULTS_DIR
MODEL_TITLES = {"A": "Model A (same force for all)", "B": "Model B (size-scaled force)"}
FLIGHT_FRAMES = 48     # frames from takeoff to the last landing
HOLD_FRAMES = 12       # still frames at the end
FRAME_MS = 40          # GIF frame time, ms
TRAIL = 12             # frames over which the bright part of the trail fades
# In-flight name tag offsets (points), cycled in order of decreasing range so that two
# near-identical paths get tags on different sides, all clear of the trail behind the dot.
TAG_OFFSETS = ((26, 12), (22, -22), (-6, -26))
LABEL_BOX = dict(facecolor="white", edgecolor="none", pad=1.5)   # keeps leader lines from striking through text
INK = "#222222"
MUTED = "#555555"
GROUND = "#8a8a8a"


def caption(c, table=None):
    """Caption used on both figures. c is the ASSUMPTION; the counts come from the segment table."""
    return f"c = {c:.2f} (ASSUMPTION); {experiments.not_measured_note(table)}"


def trajectories(model="B", c=takeoff.C_CROUCH, table=None):
    """Projectile path at the best angle for each measured species.

    Returns {taxon: dict} with speed_ms, theta_rad, range_m, flight_time_s, apex_m, species,
    mass_kg and xy(t) -> (x, y) in metres at time t in seconds (clamped to the flight).
    Speeds, angles and ranges come from experiments.run_species_comparison.
    """
    if model not in MODEL_TITLES:
        raise ValueError(f"model must be 'A' or 'B', got {model!r}")
    comp = experiments.run_species_comparison(c, table)
    comp = comp[(comp.status == "ok") & (comp.model == model)]
    out = {}
    for r in comp.itertuples():
        v, theta = r.takeoff_speed_ms, math.radians(r.best_angle_deg)
        vx, vy = v * math.cos(theta), v * math.sin(theta)
        t_flight = 2 * vy / G

        def xy(t, vx=vx, vy=vy, t_flight=t_flight):
            t = min(max(t, 0.0), t_flight)
            return vx * t, vy * t - 0.5 * G * t * t

        out[r.taxon] = dict(species=r.species, mass_kg=r.mass_kg, speed_ms=v, theta_rad=theta,
                            range_m=r.max_range_m, flight_time_s=t_flight, apex_m=vy * vy / (2 * G), xy=xy)
    return out


def _axes(fig_w, x_max, y_max, title, cap, y_min=-0.55, extra_top=0.0):
    """Equal-aspect axes in metres with a drawn ground line; returns (fig, ax)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    x_lo, x_hi = -0.03 * x_max, 1.06 * x_max
    left, right, bottom, top = 0.75, 0.2, 0.55, 0.8 + extra_top   # margins, inches
    ax_w = fig_w - left - right
    ax_h = ax_w * (y_max - y_min) / (x_hi - x_lo)
    fig_h = ax_h + bottom + top
    fig = plt.figure(figsize=(fig_w, fig_h))
    ax = fig.add_axes([left / fig_w, bottom / fig_h, ax_w / fig_w, ax_h / fig_h])
    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(y_min, y_max)
    ax.set_aspect("equal")
    fig.text(0.5, 1 - 0.27 / fig_h, title, ha="center", va="center", fontsize=13, color=INK)
    fig.text(0.5, 1 - 0.55 / fig_h, cap, ha="center", va="center", fontsize=9, color=MUTED)
    ax.axhline(0, color=GROUND, linewidth=1.2, zorder=1)
    ax.grid(True, color="#e3e3e3", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right", "bottom"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_bounds(0, y_max)   # the height axis starts at the ground
    ax.set_yticks([y for y in (0, 0.5, 1, 1.5, 2, 2.5, 3) if y <= y_max])
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.set_xlabel("Horizontal distance (m)", fontsize=10, color=INK)
    ax.set_ylabel("Height (m)", fontsize=10, color=INK)
    return fig, ax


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


def _legend_label(taxon, t):
    return f"{taxon}  {t['species']}, {t['mass_kg']:.3f} kg"


def make_animation(out_path=None, model="B", c=takeoff.C_CROUCH, table=None):
    """Write the leap animation as a GIF (PillowWriter, no ffmpeg); return its path.

    out_path=None writes results/leaps.gif. All animals share the axes (metres) and the
    clock, and take off from the same point at t = 0. Playback is at half speed.
    """
    import numpy as np

    tr = trajectories(model, c, table)
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation, PillowWriter
    from matplotlib.collections import LineCollection
    from matplotlib.colors import to_rgb

    out_path = RESULTS_DIR / "leaps.gif" if out_path is None else Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    t_max = max(t["flight_time_s"] for t in tr.values())
    x_max = max(t["range_m"] for t in tr.values())
    y_max = max(t["apex_m"] for t in tr.values()) + 0.75
    times = np.linspace(0.0, t_max, FLIGHT_FRAMES)
    dt = times[1] - times[0]
    levels = dict(zip(tr, _label_levels([t["range_m"] for t in tr.values()], 0.22 * x_max)))
    fig, ax = _axes(7.2, x_max, y_max, f"Predicted maximum leap, {MODEL_TITLES[model]}", caption(c, table),
                    y_min=-0.55 - 0.42 * max(levels.values()))
    clock = ax.text(0.012, 0.03, "", transform=ax.transAxes, ha="left", va="bottom", fontsize=9, color=MUTED)
    speed_note = f"playback at {dt * 1000 / FRAME_MS:.2f}x real speed"

    rank = {x: i for i, x in enumerate(sorted(tr, key=lambda x: -tr[x]["range_m"]))}
    actors = {}
    for taxon, t in tr.items():
        colour = experiments.COLOURS[taxon]
        pts = np.array([t["xy"](s) for s in times])
        trail = LineCollection([], linewidths=2.2, capstyle="butt", zorder=3)
        ax.add_collection(trail)
        (dot,) = ax.plot([], [], "o", color=colour, markersize=10, markeredgecolor="white", markeredgewidth=1.5,
                         zorder=5, label=_legend_label(taxon, t))
        dx, dy = TAG_OFFSETS[rank[taxon] % len(TAG_OFFSETS)]
        tag = ax.annotate(taxon, xy=(0, 0), xytext=(dx, dy), textcoords="offset points", fontsize=9,
                          fontweight="bold", color=colour, ha="left" if dx > 0 else "center", va="center",
                          zorder=6, arrowprops=dict(arrowstyle="-", color=colour, linewidth=0.9, shrinkA=1,
                                                    shrinkB=6))
        (cross,) = ax.plot([], [], "|", color=colour, markersize=14, markeredgewidth=2.2, zorder=4)
        y_text = -0.1 - 0.42 * levels[taxon]
        landed = ax.text(t["range_m"], y_text, "", fontsize=9, color=colour, fontweight="bold", ha="center",
                         va="top", zorder=6, bbox=LABEL_BOX)
        (leader,) = ax.plot([], [], color=colour, linewidth=0.9, zorder=2)
        actors[taxon] = dict(taxon=taxon, t=t, pts=pts, trail=trail, dot=dot, tag=tag, cross=cross, landed=landed,
                             rgb=to_rgb(colour), leader=leader,
                             leader_y=(-0.07, y_text) if levels[taxon] else None)
    ax.legend(loc="upper right", fontsize=8.5, frameon=False, labelcolor=INK, borderaxespad=0.2, handletextpad=0.3)

    def draw(frame):
        i = min(frame, FLIGHT_FRAMES - 1)
        now = times[i]
        clock.set_text(f"t = {now:.2f} s\n{speed_note}")
        for a in actors.values():
            t = a["t"]
            x, y = t["xy"](now)
            a["dot"].set_data([x], [y])
            a["tag"].xy = (x, y)
            n = min(i, int(math.ceil(t["flight_time_s"] / dt)))
            pts = np.vstack([a["pts"][:n + 1], [[x, y]]]) if n < i else a["pts"][:i + 1]
            segs = np.stack([pts[:-1], pts[1:]], axis=1) if len(pts) > 1 else np.empty((0, 2, 2))
            age = (len(segs) - 1 - np.arange(len(segs)))
            alpha = np.clip(1.0 - age / TRAIL, 0.22, 1.0)
            a["trail"].set_segments(segs)
            a["trail"].set_color([(*a["rgb"], al) for al in alpha])
            if now >= t["flight_time_s"] - 1e-12:
                a["cross"].set_data([t["range_m"]], [0.0])
                a["tag"].set_visible(False)
                if a["leader_y"]:
                    a["leader"].set_data([t["range_m"]] * 2, a["leader_y"])
                a["landed"].set_text(f"{a['taxon']} lands\n{t['range_m']:.2f} m")
        return []

    anim = FuncAnimation(fig, draw, frames=FLIGHT_FRAMES + HOLD_FRAMES, interval=FRAME_MS, blit=False)
    anim.save(out_path, writer=PillowWriter(fps=1000 / FRAME_MS), dpi=100)
    plt.close(fig)
    return out_path


def make_static(out_path=None, c=takeoff.C_CROUCH, table=None):
    """Write the static figure (full trajectories, Model A dashed, Model B solid); return its path."""
    import numpy as np

    both = {model: trajectories(model, c, table) for model in experiments.MODELS}
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    out_path = RESULTS_DIR / "leaps.png" if out_path is None else Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    x_max = max(t["range_m"] for tr in both.values() for t in tr.values())
    y_max = max(t["apex_m"] for tr in both.values() for t in tr.values()) + 0.5
    landings = {}
    for model, tr in both.items():
        for taxon, t in tr.items():
            landings.setdefault((taxon, round(t["range_m"], 6)), []).append(model)
    marks = sorted(landings.items(), key=lambda kv: kv[0][1])
    levels = _label_levels([rng for (_, rng), _ in marks], 0.17 * x_max)
    fig, ax = _axes(9.0, x_max, y_max, "Predicted maximum leap, Model A (dashed) and Model B (solid)",
                    caption(c, table) + "\nNo drag, level landing, best angle. GMOH is the calibration animal: "
                    "its Model A and Model B paths are the same.", y_min=-0.95 - 0.5 * max(levels),
                    extra_top=0.18)
    styles = {"A": dict(linestyle=(0, (5, 3)), linewidth=2.0), "B": dict(linestyle="-", linewidth=2.0)}
    for model, tr in both.items():
        for taxon, t in tr.items():
            s = np.linspace(0.0, t["flight_time_s"], 120)
            pts = np.array([t["xy"](v) for v in s])
            same = taxon == experiments.ANCHOR_TAXON
            if not (same and model == "A"):
                ax.plot(pts[:, 0], pts[:, 1], color=experiments.COLOURS[taxon], zorder=3,
                        solid_capstyle="round", **styles[model])
            if same and model == "A":   # identical path: overlay dashes in white on the solid line
                ax.plot(pts[:, 0], pts[:, 1], color="white", zorder=4, linestyle=(0, (5, 9)), linewidth=0.9)
    for ((taxon, rng), models), level in zip(marks, levels):
        colour = experiments.COLOURS[taxon]
        y_text = -0.14 - 0.5 * level
        ax.plot([rng], [0], "|", color=colour, markersize=14, markeredgewidth=2.2, zorder=5)
        if level:
            ax.plot([rng, rng], [-0.1, y_text + 0.03], color=colour, linewidth=0.8, zorder=2)
        who = "Models A and B" if len(models) == 2 else f"Model {models[0]}"
        ax.text(rng, y_text, f"{taxon}, {who}\n{rng:.2f} m", ha="right" if rng > 0.9 * x_max else "center",
                va="top", fontsize=9, color=INK, bbox=LABEL_BOX)
    handles = [Line2D([], [], color=experiments.COLOURS[x], linewidth=2.4, label=_legend_label(x, both["B"][x]))
               for x in both["B"]]
    handles += [Line2D([], [], color=MUTED, label=f"Model {m}: " + MODEL_TITLES[m].split("(")[1].rstrip(")"),
                       **styles[m]) for m in experiments.MODELS]
    # Below the ground line, where no trajectory can run (every path has height >= 0).
    ax.legend(handles=handles, loc="lower left", fontsize=8.5, frameon=False, labelcolor=INK, ncol=1,
              borderaxespad=0.6, handlelength=2.6)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def main():
    """Produce the figures and the leap animation in results/."""
    for path in (make_animation(), make_static()):
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
