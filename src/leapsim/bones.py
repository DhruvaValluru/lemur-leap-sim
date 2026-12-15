"""What Models A and B were built from: the "Bones and inputs" tab of the simulator page (SPEC M8).

Everything here is read from committed files or is the output of an existing function:
  - leg segments, mass, relative leg length: results/segment_lengths.csv (measure.load_segment_table)
  - the two landmark rounds and their difference: data/landmarks/*.mrk.json (measure.compare_rounds)
  - the model chain L -> d -> k -> angle -> speed -> range, rise: reference.solve_models
    (which calls takeoff and flight; nothing is re-implemented)
  - the overlay figures: the PNG files of results/landmark_review/, served as they are
  - their citation, usage terms and the "placed by an AI model" sentence: read from
    results/landmark_review/README.md and data/README.md at request time
  - the reason an animal is blocked: results/landmark_review/blocked.md
No TIFF is read. No image is copied, changed or re-encoded. Nothing is typed in as a result.

The page shows the texts built here as they are; it does no arithmetic.
Units: lengths in m in the "numbers" entries (mm where the name ends in _mm), mass in kg,
angles in degrees where the name ends in _deg.
"""

import functools
import hashlib
import math
import re
import struct

from leapsim import analyze, experiments, maxleap, measure, reference, takeoff

REPO = measure.DEFAULT_SEGMENT_TABLE.parents[1]
REVIEW_DIR = experiments.RESULTS_DIR / "landmark_review"
LANDMARK_DIR = REPO / "data" / "landmarks"
WEIGHT_FILE = REPO / "data" / "dlc" / "DataRecord_3_DLC_Weight_File_05Feb2019.csv"
FIGURE_README = REVIEW_DIR / "README.md"
DATA_README = REPO / "data" / "README.md"
BLOCKED_FILE = REVIEW_DIR / "blocked.md"
KINDS = {"skeleton": "{animal}.png", "leg": "{animal}_leg.png"}     # the only image names ever served
KIND_TITLES = {"skeleton": "Whole animal", "leg": "Leg close-up"}
MODELS = experiments.MODELS                                          # ("A", "B")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

# Common names as README.md writes them ("Short answer") and reference.reference_animal; an animal
# that is not named there is shown with its scientific name only.
COMMON_NAMES = {"GMOH": "bushbaby", "LCAT": "ring-tailed lemur", "LTAR": "slender loris"}

AI_NOTE = "The landmark points were placed by an AI model. No human has checked them."
MARKS_NOTE = (
    "Four points per round mark the hip, the knee, the ankle and the base of the fourth toe (mt4). "
    "Round 1 is drawn as red circles, round 2 as yellow crosses. The three straight lines of each round "
    "join hip to knee, knee to ankle and ankle to mt4: those are the three lengths the models use. "
    "Axes are in millimetres."
)
# What is in each committed figure (written after looking at the six files; panel names are the
# titles printed in the figures).
PANELS = {
    ("GMOH_3185", "skeleton"): "Two views of the whole skeleton, from the side planes xz and yz. Each is a "
                               "brightest-voxel projection of the CT scan (MIP), so only bone shows.",
    ("GMOH_3185", "leg"): "The measured leg in three views (xy, xz, yz), brightest-voxel projections (MIP).",
    ("LCAT_6848", "skeleton"): "Two views of the whole skeleton (xy and xz), brightest-voxel projections of "
                               "the CT scan (MIP). The animal lies curled, with the measured leg on top.",
    ("LCAT_6848", "leg"): "The measured leg in three views (xy, xz, yz), brightest-voxel projections (MIP).",
    ("LTAR_1902", "skeleton"): "Two views of the whole animal (xz and yz). This scan is stained, so soft "
                               "tissue shows too; the panels are average projections (\"mean\"), like an X-ray.",
    ("LTAR_1902", "leg"): "Top row: the leg in three average projections. Below: single CT slices through "
                          "each of the four points (hip, knee, ankle, mt4), three slices per point.",
}
IMAGES_ABSENT = (
    "The overlay pictures are not on this computer. They are the files results/landmark_review/"
    "<animal>.png and <animal>_leg.png of the project repository (CT projections with the landmark "
    "points drawn on them). They are not packed into the Python package. Run the page from a copy of "
    "the repository to see them."
)
ATTRIBUTION_ABSENT = (
    "The citation files (results/landmark_review/README.md and data/README.md) are not on this "
    "computer, so the pictures are not shown: they may only be shown with their citation and usage terms."
)
NOT_USED = [
    "muscle size, muscle strength or muscle type",
    "tendon spring and other elastic storage",
    "behaviour: how the animal really leaps, how often, how hard it tries",
    "arm swing, tail, air drag, landing forces",
    "joint angles and bone shape: only three straight lengths are used",
]
# the leg diagram: knee and ankle folded to right angles. ILLUSTRATION ONLY; lengths are to scale.
DIAGRAM_THIGH_DEG = -45.0     # direction of hip -> knee (0 = forward, negative = down)
DIAGRAM_SHANK_DEG = -135.0    # direction of knee -> ankle
DIAGRAM_FOOT_DEG = 0.0        # direction of ankle -> mt4
SCALE_BAR_MM = 50.0
SEGMENT_NAMES = (("L1", "hip", "knee"), ("L2", "knee", "ankle"), ("L3", "ankle", "mt4"))
JOINT_TEXT = {"hip": "hip", "knee": "knee", "ankle": "ankle", "mt4": "base of the 4th toe (mt4)"}
DIAGRAM_NOTE = (
    "Lengths are to scale and every measured animal is drawn at the same scale. The fold of the leg "
    "(right angles at knee and ankle) is ILLUSTRATION ONLY: the models use the three lengths, not a pose."
)
KIND_LABELS = {"measured": "measured", "assumed": "assumed", "calibrated": "assumed (calibration)",
               "computed": "computed", "published": "published", "borrowed": "borrowed",
               "missing": "no published value"}
CHAIN_C = "C"                                   # the maximum estimate (leapsim.maxleap), shown first
CHAIN_MODELS = (CHAIN_C,) + MODELS


def _read(path):
    """Text of a committed file, or None when it is not here."""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def _paragraphs(text):
    """Blank-line separated blocks of a Markdown text, each as its list of lines."""
    return [block.splitlines() for block in re.split(r"\n\s*\n", text.strip())]


def _plain(lines):
    """Lines of one Markdown paragraph as one line of plain text (code ticks and emphasis marks removed)."""
    return re.sub(r"\s+", " ", " ".join(lines)).replace("`", "").strip()


def _table_rows(lines):
    """Cells of the body rows of a Markdown table."""
    rows = [[c.strip().replace("`", "") for c in line.strip().strip("|").split("|")] for line in lines]
    return [r for r in rows[1:] if not all(set(c) <= set("-: ") for c in r)]


def figure_attribution(animal_id, taxon):
    """Citation and usage terms of the overlay figures of one animal, as the committed files record them.

    Returns None when a file or the animal's entry is missing (then no picture is shown).
    Keys: figures_note (what the figures are, with the AI sentence), terms (who provided the scans,
    the usage agreement), specimen, species, media, doi, origin (paper and funding), citation
    (the manifest citation text of data/README.md), paper, files (where the texts are).
    """
    figure_text, data_text = _read(FIGURE_README), _read(DATA_README)
    if figure_text is None or data_text is None:
        return None
    found = {}
    for block in _paragraphs(figure_text):
        text = _plain(block)
        if block[0].lstrip().startswith("|"):
            for cells in _table_rows(block):
                if len(cells) == 5 and animal_id + ".png" in [name.strip() for name in cells[0].split(",")]:
                    found.update(specimen=cells[1], species=cells[2], media=cells[3], doi=cells[4])
        elif "placed by an AI model" in text:
            found["figures_note"] = text
        elif "MorphoSource Standard Usage Agreement" in text:
            found["terms"] = text
        elif text.startswith("Scans originally appearing"):
            found["origin"] = text
    bullets = re.findall(r"^- (.+?)(?=^- |\Z)", data_text, flags=re.S | re.M)
    for bullet in bullets:
        text = _plain(bullet.split("\n\n")[0].splitlines())
        m = re.match(r'^([A-Z]+(?:, [A-Z]+)*): "(.+)"$', text)
        if m and taxon in m.group(1).split(", "):
            found["citation"] = m.group(2)
        elif text.startswith("Yapuncich GS et al. 2019"):
            found["paper"] = text
    wanted = ("figures_note", "terms", "specimen", "species", "media", "doi", "origin", "citation", "paper")
    if any(key not in found for key in wanted):
        return None
    found["files"] = ["results/landmark_review/README.md", "data/README.md"]
    return found


def blocked_reasons():
    """{animal id: one-line reason} read from results/landmark_review/blocked.md ({} if it is not here)."""
    text = _read(BLOCKED_FILE)
    if text is None:
        return {}
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^- ([A-Z]+_\d+): (.+)$", text, flags=re.M)}


def bone_files(table=None):
    """{(animal id, kind): path} of the overlay PNGs that may be served and that exist here.

    The keys are built from the measured animals of the segment table and KINDS; a request is
    answered by looking its two words up in this dict, so no request text ever becomes a path.
    """
    table = measure.load_segment_table() if table is None else table
    files = {}
    for r in measure.ok_segment_rows(table).to_dict("records"):
        animal = f"{r['taxon']}_{r['dlc_id']}"
        for kind, pattern in KINDS.items():
            path = REVIEW_DIR / pattern.format(animal=animal)
            if path.is_file():
                files[(animal, kind)] = path
    return files


def png_size(path):
    """(width, height) in pixels read from the header of a PNG file."""
    with open(path, "rb") as f:
        head = f.read(24)
    if len(head) < 24 or head[:8] != PNG_MAGIC or head[12:16] != b"IHDR":
        raise ValueError(f"{path.name} is not a PNG file")
    return struct.unpack(">II", head[16:24])


def image_bytes(animal, kind):
    """(bytes, ETag) of one whitelisted overlay PNG, or None when (animal, kind) is not one of them."""
    path = bone_files().get((animal, kind))
    if path is None:
        return None
    data = path.read_bytes()
    if data[:8] != PNG_MAGIC:
        return None
    return data, '"' + hashlib.sha256(data).hexdigest()[:32] + '"'


@functools.lru_cache(maxsize=1)
def _weights():
    from leapsim import data

    return data.load_weights(WEIGHT_FILE) if WEIGHT_FILE.is_file() else None


def mass_record(dlc_id, mass_kg):
    """How the mass of the table was obtained: {"how", "n_weights" (None when it cannot be confirmed)}.

    The number of weights is counted with the rule of data.adult_mass_kg (adult, not pregnant) and
    is reported only when data.adult_mass_kg gives the table's mass for this animal here.
    """
    how = ("Median of this animal's adult, non-pregnant weights in the Duke Lemur Center weight file "
           "(data.adult_mass_kg).")
    n = None
    try:
        from leapsim import data

        df = _weights()
        if df is not None and math.isclose(data.adult_mass_kg(df, dlc_id), mass_kg, rel_tol=1e-12):
            rows = df[(df["dlc_id"] == str(dlc_id)) & (df["age_category"] == "adult") & (df["preg_status"] != "P")]
            n = int(rows["weight_g"].notna().sum())
    except (KeyError, ValueError, OSError):
        n = None
    return dict(how=how, n_weights=n)


def rounds(animal_id):
    """measure.compare_rounds of the two committed landmark rounds, or None when they are not here."""
    paths = [LANDMARK_DIR / f"{animal_id}_r{k}.mrk.json" for k in (1, 2)]
    if not all(p.is_file() for p in paths):
        return None
    return measure.compare_rounds(measure.load_landmarks(paths[0]), measure.load_landmarks(paths[1]))


def _leg_points_mm(L1, L2, L3):
    """Joint positions of the diagram in mm (x forward, y up, hip at 0, 0)."""
    pts, x, y = {"hip": (0.0, 0.0)}, 0.0, 0.0
    for (_, _, joint), length, deg in zip(SEGMENT_NAMES, (L1, L2, L3),
                                          (DIAGRAM_THIGH_DEG, DIAGRAM_SHANK_DEG, DIAGRAM_FOOT_DEG)):
        x += length * 1000.0 * math.cos(math.radians(deg))
        y += length * 1000.0 * math.sin(math.radians(deg))
        pts[joint] = (x, y)
    return pts


def leg_diagram(row, bounds):
    """Shape list of the to-scale leg diagram of one animal (all coordinates in mm).

    segments: name, from, to, mid (label anchor), side (where the label goes), label, value.
    joints: name, label, xy. bounds: (x0, y0, x1, y1) shared by every measured animal, so the
    page draws them all at one scale. scale_bar: mm and label.
    """
    pts = _leg_points_mm(row["L1_m"], row["L2_m"], row["L3_m"])
    sides = {"L1": "right", "L2": "left", "L3": "below"}
    segments = []
    for name, a, b in SEGMENT_NAMES:
        (ax, ay), (bx, by) = pts[a], pts[b]
        segments.append({
            "name": name, "from": [round(ax, 3), round(ay, 3)], "to": [round(bx, 3), round(by, 3)],
            "mid": [round(0.5 * (ax + bx), 3), round(0.5 * (ay + by), 3)], "side": sides[name],
            "label": f"{name} {a} to {b}", "value": f"{row[name + '_m'] * 1000.0:.1f} mm"})
    joints = [{"name": j, "label": j, "xy": [round(pts[j][0], 3), round(pts[j][1], 3)]} for j in pts]
    return dict(segments=segments, joints=joints, bounds=[round(v, 3) for v in bounds],
                scale_bar=dict(mm=SCALE_BAR_MM, label=f"{SCALE_BAR_MM:g} mm"), note=DIAGRAM_NOTE,
                total=f"L = L1 + L2 + L3 = {row['L_m'] * 1000.0:.1f} mm")


def _diagram_bounds(rows):
    xs, ys = [], []
    for r in rows:
        for x, y in _leg_points_mm(r["L1_m"], r["L2_m"], r["L3_m"]).values():
            xs.append(x)
            ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def _step(key, label, value, detail, source, kind):
    return dict(key=key, label=label, value=value, detail=detail, source=source, kind=kind,
                kind_label=KIND_LABELS[kind])


def model_chain(row, model, solved, c, calibration):
    """The numbers one model uses for one animal, in order, each with where it comes from.

    row: the animal's row of the segment table. solved: reference.solve_models(...)[model].
    Returns {"model", "label", "steps": [...], "numbers": the solver's values, "same_as_anchor"}.
    """
    name = f"{row['taxon']}_{row['dlc_id']}"
    L_mm, d_mm = row["L_m"] * 1000.0, solved["d_m"] * 1000.0
    k_anchor = calibration["k_anchor"]
    steps = [
        _step("L", "Leg length L", f"{L_mm:.1f} mm",
              f"L1 + L2 + L3 = {row['L1_m'] * 1000.0:.1f} + {row['L2_m'] * 1000.0:.1f} + "
              f"{row['L3_m'] * 1000.0:.1f} mm, the three straight lines in the pictures above.",
              "results/segment_lengths.csv (landmarks placed by an AI model, not checked by a human)", "measured"),
        _step("c", "Crouch fraction c", f"{c:.2f}",
              "How folded the leg is before the push, as a fraction of leg length. Nobody measured it for "
              "these animals. Change it with the slider on the Simulator tab.",
              "ASSUMPTION (takeoff.C_CROUCH is 0.40)", "assumed"),
        _step("d", "Push-off distance d", f"{d_mm:.1f} mm",
              f"d = L × (1 − c) = {L_mm:.1f} mm × (1 − {c:.2f}): how far the hip travels while the foot "
              "is still on the ground.", "takeoff.pushoff_distance_m", "computed"),
    ]
    if model == "A":
        steps.append(_step(
            "k", "Push-off force k", f"{solved['k']:.1f} body weights",
            f"The same for every animal. It is the force the {calibration['common_name']} "
            f"{calibration['animal']} would need to rise {calibration['h_m']:.2f} m in a straight-up jump: "
            f"k = 1 + h / d = 1 + {calibration['h_m']:.2f} m / {calibration['d_anchor_m'] * 1000.0:.1f} mm "
            f"= {k_anchor:.1f}.",
            f"ASSUMPTION: {calibration['source']}. {calibration['limit']}", "calibrated"))
    else:
        ratio = row["mass_kg"] / calibration["m_anchor_kg"]
        steps.append(_step(
            "mass", "Body mass m", f"{row['mass_kg']:g} kg",
            f"{ratio:.2f} times the mass of the {calibration['common_name']} {calibration['animal']} "
            f"({calibration['m_anchor_kg']:g} kg).",
            "results/segment_lengths.csv (Duke Lemur Center weight records)", "measured"))
        steps.append(_step(
            "k", "Push-off force k", f"{solved['k']:.1f} body weights",
            f"The {calibration['common_name']}'s force ({k_anchor:.1f} body weights, from its "
            f"{calibration['h_m']:.2f} m straight-up jump) made smaller for a heavier animal: k = "
            f"{k_anchor:.1f} × (mass ratio) to the power −1/3 = {k_anchor:.1f} × {ratio:.2f}^(−1/3) = "
            f"{solved['k']:.1f}. The idea: muscle force grows with muscle cross-section (mass to the 2/3), "
            "so force per body weight falls as mass to the −1/3.",
            f"ASSUMPTION: {calibration['source']}, and the −1/3 scaling rule (takeoff.scaled_k). "
            f"{calibration['limit']}", "calibrated"))
    steps += [
        _step("angle", "Best take-off angle", f"{solved['best_angle_deg']:.1f}°",
              "The angle that gives the longest leap for this d and k (found numerically).",
              "flight.best_angle", "computed"),
        _step("speed", "Take-off speed", f"{solved['takeoff_speed_ms']:.2f} m/s",
              "The speed the hip has reached when the leg is straight, at the best angle.",
              "takeoff.takeoff_speed", "computed"),
        _step("range", "Leap distance", f"{solved['max_range_m']:.2f} m",
              "A drag-free flight from that speed and angle, landing at take-off height.",
              "flight (through flight.best_angle)", "computed"),
        _step("rise", "Rise in a straight-up jump", f"{solved['max_vertical_rise_m']:.2f} m",
              f"If the same push went straight up instead: take-off at "
              f"{solved['vertical_takeoff_speed_ms']:.2f} m/s, then height gained after take-off.",
              "takeoff.vertical_rise_m", "computed"),
    ]
    numbers = {col: float(solved[col]) for col in experiments.MODEL_COLUMNS}
    return dict(model=model, label=reference.MODEL_LABELS[model], steps=steps, numbers=numbers,
                same_as_anchor=bool(model == "B" and row["taxon"] == experiments.ANCHOR_TAXON), animal=name)


def max_chain(row, estimate, c):
    """The numbers the maximum estimate (Model C, leapsim.maxleap) uses for one animal, in order.

    Same shape as model_chain. estimate: maxleap.estimate(...) for this animal. With no estimate
    the chain stops at the missing muscle fraction and says why.
    """
    name = f"{row['taxon']}_{row['dlc_id']}"
    L_mm = row["L_m"] * 1000.0
    d_mm = L_mm * (1 - c)
    steps = [
        _step("mass", "Body mass m", f"{row['mass_kg']:g} kg", "The adult mass of the scanned individual.",
              "results/segment_lengths.csv (Duke Lemur Center weight records)", "measured"),
    ]
    ok = estimate["status"] == "ok"
    f, w = estimate["f"], estimate["w"]
    ids = ", ".join(src["id"] for src in f["sources"])
    if f["kind"] == "none" or f["central"] is None:
        steps.append(_step("f", "Muscle fraction f", "no value", estimate["reason"],
                           f"{maxleap.PUBLISHED_FILE} (row {ids})", "missing"))
    else:
        kind = {"borrowed": "borrowed", "own": "published", "user": "assumed"}[f["kind"]]
        steps.append(_step(
            "f", "Muscle fraction f", f"{f['central']:g} of body mass ({f['low']:g} to {f['high']:g})",
            "The mass of the hind-limb muscles that power a leap, divided by body mass. No muscle was measured "
            "in this project. " + estimate["flags"][0],
            f"{maxleap.PUBLISHED_FILE} (rows {ids}), each with its quote and URL", kind))
        steps.append(_step(
            "w", "Muscle work w", f"{w['central']:g} J per kg of muscle ({w['low']:g} to {w['high']:g})",
            "The most mechanical work a kilogram of vertebrate skeletal muscle has been found to deliver in one "
            f"jump. Low: {w['sources']['low']['species']}. Central and high: {w['sources']['high']['species']}, "
            "per kg of all hind-limb muscle and per kg of the muscle that powers the jump. Not measured on a lemur.",
            f"{maxleap.PUBLISHED_FILE} (rows " + ", ".join(w["sources"][lv]["id"] for lv in maxleap.LEVELS) + ")",
            "published"))
    if ok:
        lo, mid, hi = estimate["low"], estimate["central"], estimate["high"]
        steps.append(_step(
            "E", "Energy for one leap E", f"{mid['energy_J']:.1f} J ({lo['energy_J']:.1f} to {hi['energy_J']:.1f})",
            f"E = w × f × m = {w['central']:g} × {f['central']:g} × {row['mass_kg']:g}. " + maxleap.ESTIMATE_NOTE,
            "maxleap.energy_available", "computed"))
    steps += [
        _step("L", "Leg length L", f"{L_mm:.1f} mm",
              f"L1 + L2 + L3 = {row['L1_m'] * 1000.0:.1f} + {row['L2_m'] * 1000.0:.1f} + "
              f"{row['L3_m'] * 1000.0:.1f} mm, the three straight lines in the pictures above.",
              "results/segment_lengths.csv (landmarks placed by an AI model, not checked by a human)", "measured"),
        _step("c", "Crouch fraction c", f"{c:.2f}",
              "How folded the leg is before the push, as a fraction of leg length. Nobody measured it for "
              "these animals. It matters little here: the energy is fixed, c only sets how much of it is spent "
              "lifting the body during the push.", "ASSUMPTION (takeoff.C_CROUCH is 0.40)", "assumed"),
        _step("d", "Push-off distance d", f"{d_mm:.1f} mm",
              f"d = L × (1 − c) = {L_mm:.1f} mm × (1 − {c:.2f}).", "takeoff.pushoff_distance_m", "computed"),
    ]
    numbers = None
    if ok:
        steps += [
            _step("angle", "Best take-off angle", f"{mid['best_angle_deg']:.1f}°",
                  "The angle that gives the longest leap (found numerically).", "flight.best_angle", "computed"),
            _step("speed", "Take-off speed", f"{mid['takeoff_speed_ms']:.2f} m/s",
                  "From the energy balance ½ m v² = E − m g d sin(angle): the energy left after lifting the body "
                  "through the push.", "maxleap.takeoff_speed_energy (takeoff.takeoff_speed)", "computed"),
            _step("range", "Estimated maximum leap",
                  f"{mid['max_range_m']:.2f} m ({lo['max_range_m']:.2f} to {hi['max_range_m']:.2f})",
                  "A drag-free flight from that speed and angle, landing at take-off height. " + maxleap.RANGE_RULE,
                  "flight (through flight.best_angle)", "computed"),
            _step("rise", "Rise in a straight-up jump",
                  f"{mid['max_vertical_rise_m']:.2f} m ({lo['max_vertical_rise_m']:.2f} to "
                  f"{hi['max_vertical_rise_m']:.2f})",
                  "If the same energy went straight up: E / (m g) − d.", "takeoff.vertical_rise_m", "computed"),
        ]
        for ch in estimate["checks"]:
            steps.append(_step(
                "check_" + ch["check"], "Check: " + ("mean push force" if ch["check"] == "force" else "muscle power"),
                f"{ch['value']:.1f} body weights" if ch["check"] == "force" else f"{ch['value']:.0f} W per kg of muscle",
                ch["text"], f"{maxleap.PUBLISHED_FILE} (row {ch['source']['id']})", "computed"))
        numbers = {col: float(mid[col]) for col in experiments.MODEL_COLUMNS}
    return dict(model=CHAIN_C, label=maxleap.LABEL, steps=steps, numbers=numbers, same_as_anchor=False, animal=name,
                status=estimate["status"], reason=estimate["reason"], flags=list(estimate["flags"]),
                range_m=estimate["range_m"], rise_m=estimate["rise_m"])


def calibration(c, table):
    """The one fitted value of Models A and B and what it rests on (see takeoff.calibrate_k)."""
    seg = experiments._measured(table)
    k_anchor, m_anchor = reference.anchor(c, table)
    row = seg.loc[experiments.ANCHOR_TAXON]
    return dict(
        animal=f"{experiments.ANCHOR_TAXON}_{row['dlc_id']}", taxon=experiments.ANCHOR_TAXON,
        species=experiments.SPECIES[experiments.ANCHOR_TAXON][0],
        common_name=COMMON_NAMES[experiments.ANCHOR_TAXON],
        h_m=takeoff.H_ANCHOR_M, record_mass_kg=takeoff.M_ANCHOR_RECORD_KG,
        d_anchor_m=float(row["L_m"]) * (1 - c), k_anchor=k_anchor, m_anchor_kg=m_anchor,
        k_peak_limit=experiments.K_PEAK_LIMIT,
        source=f"a {takeoff.M_ANCHOR_RECORD_KG:.3f} kg bushbaby that jumped {takeoff.H_ANCHOR_M:.2f} m straight "
               "up (Hall-Craggs 1965, as cited in Aerts 1998)",
        limit="Known limit: the record is for Galago senegalensis and the scan is Galago moholi.",
        warning=next(n for n in analyze.honesty_notes(c) if n.startswith("Models A and B rest")),
    )


def _animal(row, c, table, cal, bounds, files):
    animal_id, taxon = f"{row['taxon']}_{row['dlc_id']}", row["taxon"]
    species, role = experiments.SPECIES[taxon]
    common = COMMON_NAMES.get(taxon)
    attribution = figure_attribution(animal_id, taxon)
    images = []
    for kind in KINDS:
        path = files.get((animal_id, kind))
        entry = dict(kind=kind, title=KIND_TITLES[kind], file=f"results/landmark_review/{KINDS[kind].format(animal=animal_id)}",
                     available=bool(path is not None and attribution is not None), url=None, width=None, height=None)
        if entry["available"]:
            width, height = png_size(path)
            who = f"{common} ({species})" if common else species
            entry.update(
                url=f"/api/bones/{animal_id}/{kind}", width=width, height=height,
                alt=f"{KIND_TITLES[kind]} of the {who}, specimen {attribution['specimen']}: CT picture with "
                    "the landmark points of both rounds and the three leg lines drawn on it.",
                what=PANELS.get((animal_id, kind), ""), marks=MARKS_NOTE, ai_note=AI_NOTE,
                credit=f"CT scan: Duke Lemur Center, from MorphoSource, media {attribution['media']}, "
                       f"{attribution['doi']}. Not for commercial use without the Duke Lemur Center's approval.")
        images.append(entry)

    mass = mass_record(row["dlc_id"], row["mass_kg"])
    n = mass["n_weights"]
    table_rows = [
        dict(label="L1, hip to knee", value=f"{row['L1_m'] * 1000.0:.1f} mm", note="mean of the two rounds", kind="measured"),
        dict(label="L2, knee to ankle", value=f"{row['L2_m'] * 1000.0:.1f} mm", note="mean of the two rounds", kind="measured"),
        dict(label="L3, ankle to base of 4th toe", value=f"{row['L3_m'] * 1000.0:.1f} mm", note="mean of the two rounds",
             kind="measured"),
        dict(label="Leg length L", value=f"{row['L_m'] * 1000.0:.1f} mm", note="L1 + L2 + L3", kind="measured"),
        dict(label="Adult body mass", value=f"{row['mass_kg']:g} kg",
             note=mass["how"] + (f" {n} weights." if n is not None else ""), kind="measured"),
        dict(label="Relative leg length", value=f"{row['rel_leg_length']:.3f} m per kg^(1/3)",
             note="L divided by the cube root of the mass", kind="computed"),
    ]
    for r in table_rows:
        r["kind_label"] = KIND_LABELS[r["kind"]]

    cmp = rounds(animal_id)
    round_table = None
    if cmp is not None:
        round_table = dict(
            rows=[dict(segment=name, label=f"{name}, {a} to {b}",
                       r1=f"{cmp['segments'][name]['r1_mm']:.1f} mm", r2=f"{cmp['segments'][name]['r2_mm']:.1f} mm",
                       diff=f"{cmp['segments'][name]['pct_diff']:.2f} %",
                       ok=bool(cmp["segments"][name]["pct_diff"] <= measure.AGREE_PCT),
                       numbers=dict(cmp["segments"][name]))
                  for name, a, b in SEGMENT_NAMES],
            max_diff_pct=cmp["max_round_diff_pct"], agree=cmp["agree_5pct"],
            rule=f"Rule: the two rounds must agree within {measure.AGREE_PCT:g} % on every segment. Largest "
                 f"difference here: {cmp['max_round_diff_pct']:.2f} %, "
                 + ("so the rule is met." if cmp["agree_5pct"] else "so the rule is NOT met."),
            what="The four points were placed twice by an AI model, in two independent rounds. Agreement "
                 "between the rounds shows the points are repeatable. It does not show they are in the right "
                 "place: no human has checked them.",
            files=[f"data/landmarks/{animal_id}_r{k}.mrk.json" for k in (1, 2)])

    solved = reference.solve_models(row["L1_m"], row["L2_m"], row["L3_m"], row["mass_kg"], c, table)
    estimate = maxleap.estimate(row["L1_m"], row["L2_m"], row["L3_m"], row["mass_kg"], c,
                                maxleap.TAXON_GROUP.get(taxon, maxleap.DEFAULT_GROUP))
    chains = {m: model_chain(row, m, solved[m], c, cal) for m in MODELS}
    chains[CHAIN_C] = max_chain(row, estimate, c)
    return dict(
        id=animal_id, taxon=taxon, dlc_id=str(row["dlc_id"]), species=species, common_name=common, role=role,
        title=(f"{common[0].upper()}{common[1:]}" if common else species),
        specimen=None if attribution is None else attribution["specimen"],
        is_anchor=bool(taxon == experiments.ANCHOR_TAXON), is_reference=bool(taxon == reference.REFERENCE_TAXON),
        images=images, attribution=attribution, ai_note=AI_NOTE,
        numbers={k: float(row[k]) for k in ("L1_m", "L2_m", "L3_m", "L_m", "mass_kg", "rel_leg_length",
                                             "max_round_diff_pct")},
        mass=mass, table=table_rows, rounds=round_table, diagram=leg_diagram(row, bounds),
        models=chains,
    )


def inputs_payload(c=takeoff.C_CROUCH, table=None):
    """Body of GET /api/inputs: what Models A and B were built from, for every animal of the segment table.

    animals: the measured ones (status ok), in the order of the file. blocked: the others, with the
    one-line reason of blocked.md. calibration: the fitted force and its source. inputs: what is
    measured, what is assumed, what is not used.
    """
    table = measure.load_segment_table() if table is None else table
    ok_rows = measure.ok_segment_rows(table).to_dict("records")
    files = bone_files(table)
    cal = calibration(c, table)
    bounds = _diagram_bounds(ok_rows)
    animals = [_animal(r, c, table, cal, bounds, files) for r in ok_rows]
    reasons = blocked_reasons()
    blocked = []
    for r in table[table["status"] != "ok"].to_dict("records"):
        animal_id = f"{r['taxon']}_{r['dlc_id']}"
        blocked.append(dict(
            id=animal_id, taxon=r["taxon"], dlc_id=str(r["dlc_id"]), species=experiments.SPECIES[r["taxon"]][0],
            role=experiments.SPECIES[r["taxon"]][1], status=str(r["status"]), mass=f"{r['mass_kg']:g} kg",
            reason=reasons.get(animal_id, "No leg was measured for this animal (results/segment_lengths.csv)."),
            file="results/landmark_review/blocked.md" if animal_id in reasons else "results/segment_lengths.csv"))
    shown = any(i["available"] for a in animals for i in a["images"])
    have_text = all(a["attribution"] is not None for a in animals)
    return dict(
        c=c, c_default=takeoff.C_CROUCH, models=list(MODELS), chain_models=list(CHAIN_MODELS),
        chain_short={CHAIN_C: "Maximum estimate (C)", **{m: f"Model {m}" for m in MODELS}},
        chain_notes={
            CHAIN_C: maxleap.validation_line(maxleap.validation(c, table)),
            **{m: cal["warning"] for m in MODELS}},
        max_inputs=dict(
            measured=["Adult body mass of the scanned individual.",
                      "Three leg lengths from landmark points on a CT scan of that individual. " + AI_NOTE],
            assumed=["The muscle fraction f and the muscle work w are PUBLISHED values from other animals "
                     f"({maxleap.PUBLISHED_FILE}); no muscle was measured here. Where a species has no published "
                     "fraction it is borrowed from other species and flagged.",
                     maxleap.ESTIMATE_NOTE, f"c = {c:.2f}, the crouch fraction.", maxleap.RANGE_RULE],
            not_used=["The bushbaby record jump: it is used only to CHECK this model, never to set a number.",
                      "A run-up, a height drop, a springy branch, arm swing, the tail, air drag."]),
        model_labels={m: reference.MODEL_LABELS[m] for m in MODELS},
        model_short={m: f"Model {m}" for m in MODELS},
        animals=animals, blocked=blocked, calibration=cal,
        images_note=None if shown else (IMAGES_ABSENT if have_text else ATTRIBUTION_ABSENT),
        ai_note=AI_NOTE,
        inputs=dict(
            measured=[
                "Three leg lengths per animal (hip to knee, knee to ankle, ankle to the base of the fourth "
                "toe), from landmark points on a CT scan of ONE individual. " + AI_NOTE,
                "Adult body mass of that same individual, from the Duke Lemur Center weight records.",
            ],
            assumed=[
                f"c = {c:.2f}, the crouch fraction. Nobody measured it for these animals.",
                "The calibration: " + cal["source"] + " sets the push-off force. " + cal["limit"],
                "Model A: every animal pushes with the same force in body weights. Model B: that force "
                "shrinks with body mass to the power −1/3.",
                "A constant force over the whole push, a drag-free flight, a landing at take-off height.",
            ],
            not_used=list(NOT_USED),
            warning=cal["warning"],
        ),
        sources=dict(segments="results/segment_lengths.csv", landmarks="data/landmarks/",
                     figures="results/landmark_review/", comparison="results/species_comparison.csv"),
    )
