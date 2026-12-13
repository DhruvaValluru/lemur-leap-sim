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


def main():
    """Run the M5 comparison (the M6 experiments are added later)."""
    for path in write_species_comparison():
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
