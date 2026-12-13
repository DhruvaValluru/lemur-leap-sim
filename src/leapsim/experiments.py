"""Species comparison and experiments (SPEC M5 and M6)."""

import math
from pathlib import Path

from leapsim import flight, measure, takeoff

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results"

# SPEC section 2 table: taxon -> (species, role)
SPECIES = {
    "GMOH": ("Galago moholi", "specialist leaper"),
    "HGG": ("Hapalemur griseus", "clinger and leaper"),
    "LCAT": ("Lemur catta", "generalist"),
    "MMUR": ("Microcebus murinus", "small leaper"),
    "LTAR": ("Loris tardigradus", "slow climber"),
}
MODELS = ("A", "B")
ANCHOR_TAXON = "GMOH"
NOT_FOUND = "no published value found"
ACCESSED = "2026-12-13"

INPUT_COLUMNS = ["taxon", "species", "role", "dlc_id", "status", "L_m", "mass_kg"]
MODEL_COLUMNS = [
    "d_m", "k", "best_angle_deg", "takeoff_speed_ms", "max_range_m",
    "vertical_takeoff_speed_ms", "max_vertical_rise_m",
]
COMPARISON_COLUMNS = INPUT_COLUMNS + ["model", "c"] + MODEL_COLUMNS
PUBLISHED_COLUMNS = ["taxon", "species", "value", "units", "kind", "refers_to", "source", "url", "quote", "accessed", "notes"]

# Hand-entered published leap values (SPEC M5). Every number was read on the page at the
# given URL on the accessed date; search notes are in logs/m5_sources.log. Nothing here is
# estimated or converted. "no published value found" means exactly that.
PUBLISHED = [
    {
        "taxon": "GMOH", "species": "Galago moholi",
        "value": "2.5", "units": "m",
        "kind": "leap distance, upper end ('up to and sometimes greater than'); direction not stated",
        "refers_to": "FLAG: lesser bushbabies (genus Galago) in general, not Galago moholi specifically",
        "source": "Gron KJ. 2008. Primate Factsheet: Lesser bushbaby (Galago). Primate Info Net, Wisconsin "
                  "National Primate Research Center (secondary; it cites Charles-Dominique 1977a and "
                  "Butynski & de Jong 2004, neither opened)",
        "url": "https://primate.wisc.edu/primate-info-net/pin-factsheets/pin-factsheet-lesser-bushbaby/",
        "quote": "Leaps can cover significant distances, up to and sometimes greater than 2.5 m (8.2 ft)",
    },
    {
        "taxon": "HGG", "species": "Hapalemur griseus",
        "value": NOT_FOUND, "units": "", "kind": "", "refers_to": "", "source": "", "url": "", "quote": "",
    },
    {
        "taxon": "LCAT", "species": "Lemur catta",
        "value": "0.5-2", "units": "m",
        "kind": "horizontal distances of running jumps set in a lab experiment (ground-level force plate and a raised "
                "platform 0.5 m high); typical task range, not a maximum",
        "refers_to": "FLAG: Lemur catta (n=3) and Eulemur fulvus (n=3) together",
        "source": "Franz TM, Demes B, Carlson KJ. The kinetics of leaping in strepsirrhine primates. Society for "
                  "Integrative and Comparative Biology meeting abstract (year not stated on the page)",
        "url": "https://sicb.org/?p=34611",
        "quote": "performing running jumps of 0.5 – 2 m distances",
        "notes": "running jumps; the model is a standing leap. The same abstract says: Vertical peak forces do not "
                 "exceed 3 times weight force",
    },
    {
        "taxon": "MMUR", "species": "Microcebus murinus",
        "value": "0.33", "units": "m",
        "kind": "maximal airborne performance in a lab leap to a nest (mean +/- 0.04 m, five males); "
                "direction not stated in the abstract",
        "refers_to": "Microcebus murinus",
        "source": "Legreneur P et al. 2010. Hindlimb interarticular coordinations in Microcebus murinus in maximal "
                  "leaping. J Exp Biol 213:1320-1327. doi:10.1242/jeb.041079 (abstract read on Europe PMC)",
        "url": "https://europepmc.org/article/MED/20348344",
        "quote": "The maximal airborne performance of the lemurs was 0.33+/-0.04 m",
        "notes": "abstract read via Europe PMC because the journal page refuses scripted access",
    },
    {
        "taxon": "LTAR", "species": "Loris tardigradus",
        "value": NOT_FOUND + " (qualitative: Lorisinae never seen to leap)", "units": "",
        "kind": "qualitative: leaping is absent from the locomotor repertoire; no distance is given",
        "refers_to": "subfamily Lorisinae, which includes Loris tardigradus (the paper's subject)",
        "source": "Sellers WI. 1996. A biomechanical investigation into the absence of leaping in the locomotor "
                  "repertoire of the slender loris (Loris tardigradus). Folia Primatol 67:1-14. "
                  "doi:10.1159/000157202 (abstract read on Europe PMC)",
        "url": "https://europepmc.org/article/MED/8990515",
        "quote": "members of the subfamily Lorisinae are never seen to leap",
        "notes": "abstract read via Europe PMC because the journal page refuses scripted access",
    },
]


def species_inputs(table=None):
    """Model inputs, one row per taxon: lengths in m, the scanned individual's mass in kg.

    Blocked animals keep status 'blocked' and an empty L_m. No length is ever filled in.
    """
    table = measure.load_segment_table() if table is None else table
    df = table[["taxon", "dlc_id", "status", "L_m", "mass_kg"]].copy()
    df["species"] = [SPECIES[t][0] for t in df["taxon"]]
    df["role"] = [SPECIES[t][1] for t in df["taxon"]]
    return df[INPUT_COLUMNS].reset_index(drop=True)


def run_species_comparison(c=takeoff.C_CROUCH, table=None):
    """SPEC M5 table: one row per (taxon, model A or B). SI units; angles in degrees.

    c: ASSUMPTION, crouched hip-to-toe distance as a fraction of leg length.
    Model A: every species uses k_anchor (from GMOH and the 2.25 m anchor jump).
    Model B: k = k_anchor * (m / m_GMOH) ** (-1/3).
    Rows with status other than 'ok' have NaN in every model column.
    """
    import pandas as pd

    table = measure.load_segment_table() if table is None else table
    inputs = species_inputs(table)
    seg = table.set_index("taxon")
    anchor = seg.loc[ANCHOR_TAXON]
    if anchor["status"] != "ok":
        raise ValueError(f"anchor animal {ANCHOR_TAXON} has no measured leg; nothing can be modelled")
    d_anchor = takeoff.pushoff_distance_m(anchor["L1_m"], anchor["L2_m"], anchor["L3_m"], c)
    k_anchor = takeoff.calibrate_k(d_anchor, takeoff.H_ANCHOR_M)

    rows = []
    for inp in inputs.to_dict("records"):
        for model in MODELS:
            row = dict(inp, model=model, c=c, **{col: math.nan for col in MODEL_COLUMNS})
            if inp["status"] == "ok":
                s = seg.loc[inp["taxon"]]
                d = takeoff.pushoff_distance_m(s["L1_m"], s["L2_m"], s["L3_m"], c)
                k = k_anchor if model == "A" else takeoff.scaled_k(k_anchor, s["mass_kg"], anchor["mass_kg"])
                theta, rng = flight.best_angle(d, k)
                v_up = takeoff.takeoff_speed(d, k, math.pi / 2)
                row.update(
                    d_m=d, k=k,
                    best_angle_deg=math.degrees(theta),
                    takeoff_speed_ms=takeoff.takeoff_speed(d, k, theta),
                    max_range_m=rng,
                    vertical_takeoff_speed_ms=v_up,
                    max_vertical_rise_m=takeoff.vertical_rise_m(v_up),
                )
            rows.append(row)
    return pd.DataFrame(rows, columns=COMPARISON_COLUMNS)


def published_table():
    """The hand-entered published leap values as a DataFrame (text columns)."""
    import pandas as pd

    return pd.DataFrame([dict({"notes": ""}, **r, accessed=ACCESSED) for r in PUBLISHED], columns=PUBLISHED_COLUMNS)


def write_species_comparison(out_dir=None, c=takeoff.C_CROUCH):
    """Write species_comparison.csv and published_leaps.csv into out_dir; return both paths."""
    out_dir = RESULTS_DIR if out_dir is None else Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    comparison = out_dir / "species_comparison.csv"
    published = out_dir / "published_leaps.csv"
    run_species_comparison(c).to_csv(comparison, index=False)
    published_table().to_csv(published, index=False)
    return comparison, published


# ---- M6 experiments. All inputs come from results/segment_lengths.csv. Only GMOH and LCAT
# have measured legs; no leg length is ever supplied for HGG, MMUR or the real LTAR.

HYPOTHETICAL = "LTAR mass + GMOH proportions (hypothetical)"
SWAP_MASS_TAXON = "LTAR"
SENSITIVITY_CS = (0.30, 0.35, 0.40, 0.45, 0.50)
K_PEAK_LIMIT = 12.0  # top of the published peak takeoff force range, body weights
NOT_MEASURED_NOTE = "n = 2 measured species; HGG, MMUR, LTAR not measured"
SWAP_COLUMNS = ["taxon", "mass_kg", "rel_leg_length", "L_m", "model", "c"] + MODEL_COLUMNS
SENSITIVITY_COLUMNS = [
    "c", "k_anchor", "taxon", "model", "d_m", "k", "k_le_12", "best_angle_deg", "max_range_m",
    "max_vertical_rise_m", "rank", "order", "order_differs_from_c040",
]
SCATTER_COLUMNS = ["taxon", "kind", "mass_kg", "L_m", "rel_leg_length", "model", "c", "k", "max_range_m"]
# Okabe-Ito colourblind-safe colours; marker shape and line style separate the two models.
COLOURS = {"GMOH": "#0072B2", "LCAT": "#D55E00", HYPOTHETICAL: "#009E73"}
MODEL_MARKERS = {"A": "o", "B": "s"}
MODEL_LINES = {"A": "-", "B": "--"}
MODEL_NAMES = {"A": "Model A (same k for all)", "B": "Model B (k scaled by mass)"}


def _measured(table=None):
    """Rows with a measured leg, indexed by taxon. Raises if the anchor animal is missing."""
    table = measure.load_segment_table() if table is None else table
    seg = table[table["status"] == "ok"].set_index("taxon")
    if ANCHOR_TAXON not in seg.index:
        raise ValueError(f"anchor animal {ANCHOR_TAXON} has no measured leg; nothing can be modelled")
    return seg


def _k_anchor(seg, c):
    """k_anchor re-calibrated for this c: GMOH must rise H_ANCHOR_M from d = L_GMOH * (1 - c)."""
    return takeoff.calibrate_k(seg.loc[ANCHOR_TAXON, "L_m"] * (1 - c), takeoff.H_ANCHOR_M)


def _solve(L_m, mass_kg, model, c, k_anchor, m_anchor):
    """Model columns for one animal. d = L * (1 - c) in m; k in body weights."""
    d = L_m * (1 - c)
    k = k_anchor if model == "A" else takeoff.scaled_k(k_anchor, mass_kg, m_anchor)
    theta, rng = flight.best_angle(d, k)
    v_up = takeoff.takeoff_speed(d, k, math.pi / 2)
    return dict(
        d_m=d, k=k, best_angle_deg=math.degrees(theta),
        takeoff_speed_ms=takeoff.takeoff_speed(d, k, theta), max_range_m=rng,
        vertical_takeoff_speed_ms=v_up, max_vertical_rise_m=takeoff.vertical_rise_m(v_up),
    )


def _figure(title, caption, figsize=(7.5, 5.2)):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=figsize)
    fig.suptitle(title, fontsize=13, y=0.975)
    ax.set_title(caption, fontsize=9, color="#444444", pad=8)
    ax.grid(True, color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    return fig, ax


def _save(fig, df, out_dir, name):
    import matplotlib.pyplot as plt

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / f"{name}.csv", index=False)
    fig.savefig(out_dir / f"{name}.png", dpi=150)
    plt.close(fig)


def run_swap(c=takeoff.C_CROUCH, table=None, out_dir=None):
    """Experiment 1 (swap): a hypothetical animal with LTAR's mass and GMOH's L / m^(1/3).

    L_swap = rel_GMOH * m_LTAR ** (1/3). Only LTAR's MASS is used; the real LTAR leg was not
    measured, so there is no row for the real LTAR and no comparison with it.
    Returns GMOH reference rows and the hypothetical rows, both models. If out_dir is given,
    writes exp1_swap.csv and exp1_swap.png there.
    """
    import pandas as pd

    table = measure.load_segment_table() if table is None else table
    seg = _measured(table)
    anchor = seg.loc[ANCHOR_TAXON]
    m_swap = float(table.set_index("taxon").loc[SWAP_MASS_TAXON, "mass_kg"])
    rel = anchor["L_m"] / anchor["mass_kg"] ** (1 / 3)
    k_anchor = _k_anchor(seg, c)
    animals = [(ANCHOR_TAXON, anchor["mass_kg"], anchor["L_m"]), (HYPOTHETICAL, m_swap, rel * m_swap ** (1 / 3))]
    rows = [
        dict(taxon=name, mass_kg=m, rel_leg_length=rel, L_m=L, model=model, c=c,
             **_solve(L, m, model, c, k_anchor, anchor["mass_kg"]))
        for name, m, L in animals for model in MODELS
    ]
    df = pd.DataFrame(rows, columns=SWAP_COLUMNS)
    if out_dir is not None:
        _save(_plot_swap(df, c), df, out_dir, "exp1_swap")
    return df


def _plot_swap(df, c):
    fig, ax = _figure(
        "Experiment 1: loris mass with bushbaby leg proportions",
        f"c = {c:.2f} (ASSUMPTION). {NOT_MEASURED_NOTE}.\n"
        "The real loris leg was not measured, so the hypothetical cannot be compared with the real loris.",
        figsize=(7.5, 5.6),
    )
    names = [ANCHOR_TAXON, HYPOTHETICAL]
    ticks = [f"GMOH (measured)\n{df[df.taxon == ANCHOR_TAXON].mass_kg.iloc[0]:.3f} kg",
             f"LTAR mass + GMOH proportions\n(hypothetical) {df[df.taxon == HYPOTHETICAL].mass_kg.iloc[0]:.3f} kg"]
    width = 0.36
    for j, model in enumerate(MODELS):
        for i, name in enumerate(names):
            r = df[(df.taxon == name) & (df.model == model)].iloc[0]
            x = i + (j - 0.5) * width
            hyp = name == HYPOTHETICAL
            ax.bar(x, r.max_range_m, width * 0.92, color="white" if hyp else COLOURS[name],
                   edgecolor=COLOURS[name], linewidth=1.8, hatch="//" if model == "B" else None,
                   alpha=1.0 if hyp else (1.0 if model == "A" else 0.55))
            ax.text(x, r.max_range_m + 0.06, f"{model}\n{r.max_range_m:.2f} m", ha="center", va="bottom", fontsize=9)
    from matplotlib.patches import Patch

    ax.legend(handles=[Patch(facecolor="#bbbbbb", edgecolor="black", label=MODEL_NAMES["A"]),
                       Patch(facecolor="#eeeeee", edgecolor="black", hatch="//", label=MODEL_NAMES["B"]),
                       Patch(facecolor="white", edgecolor=COLOURS[HYPOTHETICAL], linewidth=1.8,
                             label="hollow bar = hypothetical animal")],
              loc="upper center", fontsize=8.5, framealpha=0.95)
    ax.set_xticks(range(len(names)), ticks)
    ax.set_ylabel("Predicted maximum leap range (m)")
    ax.set_ylim(0, df.max_range_m.max() * 1.5)
    ax.grid(axis="x", visible=False)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    return fig


def _order(rows):
    """Taxa sorted by max range, longest first."""
    return [r["taxon"] for r in sorted(rows, key=lambda r: -r["max_range_m"])]


def run_sensitivity(cs=SENSITIVITY_CS, table=None, out_dir=None):
    """Experiment 2 (sensitivity): sweep the ASSUMPTION c and re-rank the measured species.

    k_anchor is RE-CALIBRATED at every c (d_GMOH changes with c, so k_anchor = 1 + H / d does),
    which keeps GMOH's vertical rise at the 2.25 m anchor for every c.
    One row per (c, measured taxon, model). rank 1 = longest max range. order is the ranking
    as text; order_differs_from_c040 compares it with the same model's order at c = C_CROUCH.
    k_le_12: is k at or below 12 body weights (top of the published peak force range)?
    """
    import pandas as pd

    seg = _measured(table)
    m_anchor = seg.loc[ANCHOR_TAXON, "mass_kg"]

    def at(c, model):
        k_anchor = _k_anchor(seg, c)
        return [dict(c=c, k_anchor=k_anchor, taxon=t, model=model,
                     **_solve(s["L_m"], s["mass_kg"], model, c, k_anchor, m_anchor))
                for t, s in seg.iterrows()]

    baseline = {model: _order(at(takeoff.C_CROUCH, model)) for model in MODELS}
    rows = []
    for c in cs:
        for model in MODELS:
            group = at(c, model)
            order = _order(group)
            for r in group:
                r.update(rank=order.index(r["taxon"]) + 1, order=" > ".join(order),
                         order_differs_from_c040=order != baseline[model], k_le_12=bool(r["k"] <= K_PEAK_LIMIT))
            rows.extend(group)
    df = pd.DataFrame(rows, columns=SENSITIVITY_COLUMNS)
    if out_dir is not None:
        _save(_plot_sensitivity(df), df, out_dir, "exp2_sensitivity")
    return df


def _plot_sensitivity(df):
    fig, ax = _figure(
        "Experiment 2: predicted range as the crouch assumption c changes",
        f"c is an ASSUMPTION. k_anchor is re-calibrated at each c.\n{NOT_MEASURED_NOTE}.\n"
        "GMOH is the calibration animal, so its Model A and Model B lines are the same.",
        figsize=(7.5, 5.6),
    )
    for taxon in sorted(set(df.taxon)):
        for model in MODELS:
            g = df[(df.taxon == taxon) & (df.model == model)].sort_values("c")
            ax.plot(g.c, g.max_range_m, MODEL_LINES[model], marker=MODEL_MARKERS[model], color=COLOURS[taxon],
                    markersize=9 if model == "A" else 5.5, linewidth=1.8,
                    markerfacecolor=COLOURS[taxon] if model == "A" else "white", markeredgewidth=1.6,
                    label=f"{taxon}, Model {model}")
    ax.set_xticks(sorted(set(df.c)))
    ax.set_xlabel("c (ASSUMPTION): crouched hip-to-toe distance / leg length")
    ax.set_ylabel("Predicted maximum leap range (m)")
    ax.set_ylim(0, df.max_range_m.max() * 1.12)
    ax.legend(loc="center right", bbox_to_anchor=(1.0, 0.66), fontsize=9, framealpha=0.95)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    return fig


def run_scatter(c=takeoff.C_CROUCH, table=None, out_dir=None):
    """Experiment 3 (scatter): relative leg length L / m^(1/3) against predicted max range.

    Rows: the two measured species (kind 'measured') and the swap animal (kind
    'hypothetical'), both models. Two measured points cannot support a trend or correlation.
    """
    import pandas as pd

    comp = run_species_comparison(c, table)
    comp = comp[comp.status == "ok"]
    rows = [dict(taxon=r.taxon, kind="measured", mass_kg=r.mass_kg, L_m=r.L_m,
                 rel_leg_length=r.L_m / r.mass_kg ** (1 / 3), model=r.model, c=c, k=r.k, max_range_m=r.max_range_m)
            for r in comp.itertuples()]
    swap = run_swap(c, table)
    rows += [dict(taxon=r.taxon, kind="hypothetical", mass_kg=r.mass_kg, L_m=r.L_m,
                  rel_leg_length=r.rel_leg_length, model=r.model, c=c, k=r.k, max_range_m=r.max_range_m)
             for r in swap[swap.taxon == HYPOTHETICAL].itertuples()]
    df = pd.DataFrame(rows, columns=SCATTER_COLUMNS)
    if out_dir is not None:
        _save(_plot_scatter(df, c), df, out_dir, "exp3_scatter")
    return df


def _plot_scatter(df, c):
    from matplotlib.lines import Line2D

    fig, ax = _figure(
        "Experiment 3: relative leg length against predicted range",
        f"c = {c:.2f} (ASSUMPTION). {NOT_MEASURED_NOTE}.\n"
        "Two measured animals cannot show a trend. The hollow marker is a hypothetical, not a measured animal.",
        figsize=(7.5, 5.8),
    )
    for r in df[df.kind == "measured"].itertuples():
        ax.plot(r.rel_leg_length, r.max_range_m, MODEL_MARKERS[r.model], color=COLOURS[r.taxon],
                markersize=11 if r.model == "A" else 7, markeredgecolor="black", markeredgewidth=0.8,
                linestyle="none", zorder=3 if r.model == "A" else 4)
    for r in df[df.kind == "hypothetical"].itertuples():
        ax.plot(r.rel_leg_length, r.max_range_m, "D", markersize=20, markerfacecolor="none",
                markeredgecolor=COLOURS[HYPOTHETICAL], markeredgewidth=2, linestyle="none", zorder=2)
    lcat = df[df.taxon == "LCAT"].set_index("model")
    gmoh = df[df.taxon == ANCHOR_TAXON].set_index("model")
    hyp = df[df.kind == "hypothetical"].set_index("model")
    for model in MODELS:
        ax.annotate(f"LCAT, Model {model}: {lcat.loc[model, 'max_range_m']:.2f} m",
                    (lcat.loc[model, "rel_leg_length"], lcat.loc[model, "max_range_m"]),
                    xytext=(12, 0), textcoords="offset points", va="center", fontsize=9)
    ax.annotate(f"GMOH, Models A and B: {gmoh.loc['A', 'max_range_m']:.2f} m\n(same point by calibration)",
                (gmoh.loc["A", "rel_leg_length"], gmoh.loc["A", "max_range_m"]),
                xytext=(-16, 26), textcoords="offset points", ha="right", va="bottom", fontsize=9,
                arrowprops=dict(arrowstyle="-", color="#666666", linewidth=0.8))
    ax.annotate(f"hypothetical (LTAR mass + GMOH proportions):\nA {hyp.loc['A', 'max_range_m']:.2f} m, "
                f"B {hyp.loc['B', 'max_range_m']:.2f} m; sits on the GMOH point",
                (gmoh.loc["A", "rel_leg_length"], gmoh.loc["A", "max_range_m"]),
                xytext=(-16, -30), textcoords="offset points", ha="right", va="top", fontsize=9,
                color=COLOURS[HYPOTHETICAL], arrowprops=dict(arrowstyle="-", color=COLOURS[HYPOTHETICAL], linewidth=0.8))
    handles = [
        Line2D([], [], marker="o", color=COLOURS["GMOH"], linestyle="none", markersize=9, label="GMOH (measured)"),
        Line2D([], [], marker="o", color=COLOURS["LCAT"], linestyle="none", markersize=9, label="LCAT (measured)"),
        Line2D([], [], marker="o", color="#888888", linestyle="none", markersize=10, label="circle = Model A"),
        Line2D([], [], marker="s", color="#888888", linestyle="none", markersize=7, label="square = Model B"),
        Line2D([], [], marker="D", markerfacecolor="none", markeredgecolor=COLOURS[HYPOTHETICAL], markeredgewidth=2,
               linestyle="none", markersize=11, label="hollow diamond = hypothetical"),
    ]
    ax.legend(handles=handles, loc="upper right", fontsize=8.5, framealpha=0.95)
    lo, hi = df.rel_leg_length.min(), df.rel_leg_length.max()
    ax.set_xlim(lo - 0.25 * (hi - lo), hi + 0.25 * (hi - lo))
    ax.set_ylim(0, df.max_range_m.max() * 1.3)
    ax.set_xlabel("Relative leg length L / m^(1/3)  (m / kg^(1/3))")
    ax.set_ylabel("Predicted maximum leap range (m)")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    return fig


def main():
    """Run the M5 comparison and the three M6 experiments; write everything into results/."""
    for path in write_species_comparison():
        print(f"wrote {path}")
    for name, run in (("exp1_swap", run_swap), ("exp2_sensitivity", run_sensitivity), ("exp3_scatter", run_scatter)):
        df = run(out_dir=RESULTS_DIR)
        print(f"wrote {RESULTS_DIR / name}.csv and .png")
        print(df.to_string(index=False))


if __name__ == "__main__":
    main()
