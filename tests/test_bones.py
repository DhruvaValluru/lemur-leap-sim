"""Tests for the "Bones and inputs" tab (SPEC M8, item 7): leapsim.bones, GET /api/inputs and
GET /api/bones/<animal>/<kind>. The server runs on 127.0.0.1 on a free port in a thread; only
committed files are read and no TIFF is opened."""

import hashlib
import http.client
import json
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pandas as pd
import pytest

from leapsim import app, bones, experiments, measure, simvideo, lemur, takeoff

REPO = Path(__file__).resolve().parents[1]
WEB = REPO / "src" / "leapsim" / "web"
REVIEW = REPO / "results" / "landmark_review"
SEGMENTS = pd.read_csv(REPO / "results" / "segment_lengths.csv", dtype={"dlc_id": str})
COMPARISON = pd.read_csv(REPO / "results" / "species_comparison.csv", dtype={"dlc_id": str})
OK = SEGMENTS[SEGMENTS["status"] == "ok"]
OK_IDS = [f"{t}_{d}" for t, d in zip(OK["taxon"], OK["dlc_id"])]
BLOCKED_IDS = [f"{t}_{d}" for t, d in zip(SEGMENTS["taxon"], SEGMENTS["dlc_id"]) if f"{t}_{d}" not in OK_IDS]
NEW_PARAMS = ("tab", "animal", "model", "zoom")


@pytest.fixture(scope="module")
def server():
    srv = app.make_server(0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    srv.server_close()
    thread.join(timeout=5)


def call(server, method, path, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=30)
    try:
        conn.request(method, path, headers=headers or {})
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()
    finally:
        conn.close()


def inputs(server, query=""):
    status, headers, body = call(server, "GET", "/api/inputs" + query)
    assert status == 200, body[:300]
    assert headers["Content-Type"].startswith("application/json")
    return json.loads(body)


# ---- the image endpoint ---------------------------------------------------------------------------

def test_the_whitelist_is_the_six_committed_overlays():
    files = bones.bone_files()
    assert sorted(files) == sorted((a, k) for a in OK_IDS for k in ("skeleton", "leg"))
    assert len(files) == 2 * len(OK_IDS) == 6
    for (animal, kind), path in files.items():
        assert path.parent == REVIEW and path.name == animal + ("" if kind == "skeleton" else "_leg") + ".png"


@pytest.mark.parametrize("animal", OK_IDS)
@pytest.mark.parametrize("kind", ["skeleton", "leg"])
def test_images_are_served_as_the_committed_bytes(server, animal, kind):
    status, headers, body = call(server, "GET", f"/api/bones/{animal}/{kind}")
    path = REVIEW / (animal + ("" if kind == "skeleton" else "_leg") + ".png")
    assert status == 200
    assert headers["Content-Type"] == "image/png"
    assert body == path.read_bytes()                       # not copied, not re-encoded
    assert headers["Cache-Control"] == app.IMAGE_CACHE and "no-store" not in headers["Cache-Control"]
    assert headers["ETag"] == '"' + hashlib.sha256(body).hexdigest()[:32] + '"'
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    status, headers2, again = call(server, "GET", f"/api/bones/{animal}/{kind}", {"If-None-Match": headers["ETag"]})
    assert status == 304 and again == b""
    status, headers3, head = call(server, "HEAD", f"/api/bones/{animal}/{kind}")
    assert status == 200 and head == b"" and int(headers3["Content-Length"]) == len(body)


@pytest.mark.parametrize("path", [
    "/api/bones/",
    "/api/bones/LCAT_6848",
    "/api/bones/LCAT_6848/",
    "/api/bones/LCAT_6848/skeleton/",
    "/api/bones/LCAT_6848/skeleton/x",
    "/api/bones/LCAT_6848/skeleton.png",
    "/api/bones/LCAT_6848/LCAT_6848.png",
    "/api/bones/LCAT_6848/README.md",
    "/api/bones/LCAT_6848/work",
    "/api/bones/lcat_6848/skeleton",
    "/api/bones/LCAT_6848/SKELETON",
    "/api/bones/HGG_1353/skeleton",
    "/api/bones/MMUR_7019/leg",
    "/api/bones/../landmark_review/LCAT_6848.png",
    "/api/bones/..%2F..%2Fpyproject.toml/skeleton",
    "/api/bones/%2e%2e/%2e%2e",
    "/api/bones/..\\..\\pyproject.toml/leg",
    "/api/bones/LCAT_6848/..%2FREADME.md",
    "/api/bones/LCAT_6848%2Fskeleton",
    "/api/bones/LCAT_6848/skeleton%00",
    "/api/bones//etc/passwd",
    "/api/bones/README.md/blocked.md",
    "/api/bones/_smoke/skeleton",
    "/api/bones/LCAT_6848/leg/../../../../pyproject.toml",
    "/api/bonesLCAT_6848/skeleton",
])
def test_everything_else_under_the_image_address_is_404(server, path):
    status, headers, body = call(server, "GET", path)
    assert status == 404
    assert headers["Content-Type"].startswith("application/json")
    assert not body.startswith(b"\x89PNG") and b"[project]" not in body and b"# " not in body
    assert headers["Cache-Control"] == "no-store"


def test_image_lookup_never_builds_a_path_from_the_request():
    for words in (("..", ".."), ("LCAT_6848", "../README"), ("", ""), ("LCAT_6848", "skeleton\x00"),
                  (str(REVIEW / "LCAT_6848"), "skeleton")):
        assert bones.image_bytes(*words) is None
    source = (REPO / "src" / "leapsim" / "app.py").read_text(encoding="utf-8")
    block = source.split("def _bone_image", 1)[1].split("def _static", 1)[0]
    assert "Path(" not in block and " / " not in block and "open(" not in block and "os." not in block


def test_images_other_methods_and_foreign_pages_are_refused(server):
    port = server.server_address[1]
    assert call(server, "POST", "/api/bones/LCAT_6848/skeleton", {"Content-Length": "0"})[0] == 404
    assert call(server, "DELETE", "/api/bones/LCAT_6848/skeleton")[0] == 405
    assert call(server, "GET", "/api/bones/LCAT_6848/skeleton", {"Origin": "http://evil.example"})[0] == 403
    assert call(server, "GET", "/api/inputs", {"Origin": "http://evil.example"})[0] == 403
    assert call(server, "GET", "/api/inputs", {"Host": f"evil.example:{port}"})[0] == 403


def test_no_image_is_packed_into_the_package():
    assert not [p for p in (REPO / "src").rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".tif",
                                                                           ".tiff", ".webp")]
    source = (REPO / "src" / "leapsim" / "bones.py").read_text(encoding="utf-8")
    assert "landmarking" not in source and "tifffile" not in source and "PIL" not in source
    assert "write_bytes" not in source and "write_text" not in source and 'open(path, "w' not in source


# ---- absent files ---------------------------------------------------------------------------------

def test_without_the_picture_files_the_tab_explains_where_they_come_from(server, monkeypatch, tmp_path):
    monkeypatch.setattr(bones, "REVIEW_DIR", tmp_path)
    data = inputs(server)
    assert [a["id"] for a in data["animals"]] == OK_IDS          # the numbers are still there
    for a in data["animals"]:
        assert [i["available"] for i in a["images"]] == [False, False]
        assert all(i["url"] is None for i in a["images"])
    assert data["images_note"] == bones.IMAGES_ABSENT
    assert "results/landmark_review/" in data["images_note"] and "repository" in data["images_note"]
    for animal in OK_IDS:
        status, headers, body = call(server, "GET", f"/api/bones/{animal}/skeleton")
        assert status == 404 and headers["Content-Type"].startswith("application/json")


def test_without_the_citation_files_no_picture_is_offered(server, monkeypatch, tmp_path):
    monkeypatch.setattr(bones, "FIGURE_README", tmp_path / "README.md")
    data = inputs(server)
    assert all(not i["available"] for a in data["animals"] for i in a["images"])
    assert all(a["attribution"] is None for a in data["animals"])
    assert data["images_note"] == bones.ATTRIBUTION_ABSENT


def test_without_blocked_md_the_blocked_animals_are_still_listed(server, monkeypatch, tmp_path):
    monkeypatch.setattr(bones, "BLOCKED_FILE", tmp_path / "blocked.md")
    data = inputs(server)
    assert [b["id"] for b in data["blocked"]] == BLOCKED_IDS
    assert all(b["file"] == "results/segment_lengths.csv" for b in data["blocked"])


def test_without_the_landmark_files_the_rounds_are_left_out(monkeypatch, tmp_path):
    monkeypatch.setattr(bones, "LANDMARK_DIR", tmp_path)
    data = bones.inputs_payload()
    assert all(a["rounds"] is None for a in data["animals"])


def test_a_file_that_is_not_a_png_is_not_served(monkeypatch, tmp_path):
    (tmp_path / "LCAT_6848.png").write_text("not a picture", encoding="utf-8")
    monkeypatch.setattr(bones, "REVIEW_DIR", tmp_path)
    assert bones.image_bytes("LCAT_6848", "skeleton") is None
    with pytest.raises(ValueError):
        bones.png_size(tmp_path / "LCAT_6848.png")


# ---- /api/inputs: the numbers ---------------------------------------------------------------------

def test_inputs_lists_the_measured_animals_in_file_order(server):
    data = inputs(server)
    assert [a["id"] for a in data["animals"]] == OK_IDS and len(OK_IDS) == 3
    assert data["models"] == ["A", "B"] and data["c"] == takeoff.C_CROUCH
    assert data["images_note"] is None


@pytest.mark.parametrize("animal", OK_IDS)
def test_segments_and_mass_equal_the_committed_segment_table(server, animal):
    a = next(x for x in inputs(server)["animals"] if x["id"] == animal)
    row = OK[OK["taxon"] == a["taxon"]].iloc[0]
    for col in ("L1_m", "L2_m", "L3_m", "L_m", "mass_kg", "rel_leg_length", "max_round_diff_pct"):
        assert a["numbers"][col] == pytest.approx(row[col], rel=1e-12), col
    shown = {r["label"]: r["value"] for r in a["table"]}
    assert shown["L1, hip to knee"] == f"{row['L1_m'] * 1000:.1f} mm"
    assert shown["L2, knee to ankle"] == f"{row['L2_m'] * 1000:.1f} mm"
    assert shown["L3, ankle to base of 4th toe"] == f"{row['L3_m'] * 1000:.1f} mm"
    assert shown["Leg length L"] == f"{row['L_m'] * 1000:.1f} mm"
    assert shown["Adult body mass"] == f"{row['mass_kg']:g} kg"
    assert shown["Relative leg length"].startswith(f"{row['rel_leg_length']:.3f} ")
    assert a["dlc_id"] == row["dlc_id"] and a["species"] == experiments.SPECIES[a["taxon"]][0]


@pytest.mark.parametrize("animal", OK_IDS)
@pytest.mark.parametrize("model", ["A", "B"])
def test_model_chain_equals_the_committed_species_comparison(server, animal, model):
    a = next(x for x in inputs(server)["animals"] if x["id"] == animal)
    row = COMPARISON[(COMPARISON["taxon"] == a["taxon"]) & (COMPARISON["model"] == model)].iloc[0]
    chain = a["models"][model]
    for col in experiments.MODEL_COLUMNS:
        assert chain["numbers"][col] == pytest.approx(row[col], rel=1e-9), col
    shown = {s["key"]: s for s in chain["steps"]}
    assert shown["L"]["value"] == f"{row['L_m'] * 1000:.1f} mm" and shown["L"]["kind"] == "measured"
    assert shown["c"]["value"] == f"{row['c']:.2f}" and shown["c"]["kind"] == "assumed"
    assert shown["d"]["value"] == f"{row['d_m'] * 1000:.1f} mm"
    assert shown["k"]["value"] == f"{row['k']:.1f} body weights" and shown["k"]["kind"] == "calibrated"
    assert shown["angle"]["value"] == f"{row['best_angle_deg']:.1f}°"
    assert shown["speed"]["value"] == f"{row['takeoff_speed_ms']:.2f} m/s"
    assert shown["range"]["value"] == f"{row['max_range_m']:.2f} m"
    assert shown["rise"]["value"] == f"{row['max_vertical_rise_m']:.2f} m"
    order = [s["key"] for s in chain["steps"]]
    assert order == ["L", "c", "d"] + (["mass"] if model == "B" else []) + ["k", "angle", "speed", "range", "rise"]
    assert all(s["source"] and s["detail"] and s["kind_label"] for s in chain["steps"])
    assert "ASSUMPTION" in shown["c"]["source"] and "ASSUMPTION" in shown["k"]["source"]
    assert "Hall-Craggs 1965" in shown["k"]["source"] and "Galago senegalensis" in shown["k"]["source"]
    if model == "B":
        assert shown["mass"]["value"] == f"{row['mass_kg']:g} kg" and shown["mass"]["kind"] == "measured"
        anchor = OK[OK["taxon"] == experiments.ANCHOR_TAXON].iloc[0]
        assert f"{row['mass_kg'] / anchor['mass_kg']:.2f} times the mass" in shown["mass"]["detail"]
        assert "−1/3" in shown["k"]["detail"]
        assert chain["same_as_anchor"] == (a["taxon"] == experiments.ANCHOR_TAXON)
    else:
        assert f"{takeoff.H_ANCHOR_M:.2f} m" in shown["k"]["detail"] and "same for every animal" in shown["k"]["detail"]


def test_calibration_is_the_bushbaby_anchor_of_the_committed_table(server):
    cal = inputs(server)["calibration"]
    anchor = OK[OK["taxon"] == experiments.ANCHOR_TAXON].iloc[0]
    k_a = COMPARISON[(COMPARISON["taxon"] == experiments.ANCHOR_TAXON) & (COMPARISON["model"] == "A")].iloc[0]["k"]
    assert cal["animal"] == f"GMOH_{anchor['dlc_id']}" and cal["h_m"] == takeoff.H_ANCHOR_M == 2.25
    assert cal["k_anchor"] == pytest.approx(k_a, rel=1e-12)
    assert cal["m_anchor_kg"] == pytest.approx(anchor["mass_kg"])
    assert cal["d_anchor_m"] == pytest.approx(anchor["L_m"] * (1 - takeoff.C_CROUCH), rel=1e-12)
    assert "not believable" in cal["warning"]


def test_inputs_follow_the_crouch_fraction(server):
    base, other = inputs(server), inputs(server, "?c=0.30")
    assert other["c"] == 0.30
    table = measure.load_segment_table()
    want = experiments.run_species_comparison(0.30, table)
    for a in other["animals"]:
        for model in ("A", "B"):
            row = want[(want["taxon"] == a["taxon"]) & (want["model"] == model)].iloc[0]
            for col in experiments.MODEL_COLUMNS:
                assert a["models"][model]["numbers"][col] == pytest.approx(row[col], rel=1e-9)
            assert {s["key"]: s["value"] for s in a["models"][model]["steps"]}["c"] == "0.30"
    assert other["animals"][1]["models"]["A"]["numbers"]["d_m"] > base["animals"][1]["models"]["A"]["numbers"]["d_m"]
    for bad in ("0.29", "0.51", "abc", "nan"):
        status, headers, body = call(server, "GET", f"/api/inputs?c={bad}")
        assert status == 400 and json.loads(body)["problems"][0]["column"] == "c"


@pytest.mark.parametrize("animal", OK_IDS)
def test_rounds_equal_the_committed_landmark_files(server, animal):
    a = next(x for x in inputs(server)["animals"] if x["id"] == animal)
    lm = [measure.load_landmarks(REPO / "data" / "landmarks" / f"{animal}_r{k}.mrk.json") for k in (1, 2)]
    want = measure.compare_rounds(*lm)
    assert [r["segment"] for r in a["rounds"]["rows"]] == ["L1", "L2", "L3"]
    for r in a["rounds"]["rows"]:
        seg = want["segments"][r["segment"]]
        assert r["numbers"] == pytest.approx(seg)
        assert r["r1"] == f"{seg['r1_mm']:.1f} mm" and r["r2"] == f"{seg['r2_mm']:.1f} mm"
        assert r["diff"] == f"{seg['pct_diff']:.2f} %" and r["ok"] is True
        mean_mm = (seg["r1_mm"] + seg["r2_mm"]) / 2
        assert a["numbers"][r["segment"] + "_m"] * 1000 == pytest.approx(mean_mm, rel=1e-9)   # table = mean of rounds
    assert a["rounds"]["max_diff_pct"] == pytest.approx(a["numbers"]["max_round_diff_pct"], rel=1e-9)
    assert f"within {measure.AGREE_PCT:g} %" in a["rounds"]["rule"] and "rule is met" in a["rounds"]["rule"]
    assert "no human has checked them" in a["rounds"]["what"]


@pytest.mark.parametrize("animal", OK_IDS)
def test_mass_count_uses_the_rule_of_the_data_module(server, animal):
    from leapsim import data

    a = next(x for x in inputs(server)["animals"] if x["id"] == animal)
    weights = REPO / "data" / "dlc" / "DataRecord_3_DLC_Weight_File_05Feb2019.csv"
    if not weights.is_file():
        assert a["mass"]["n_weights"] is None
        return
    df = data.load_weights(weights)
    rows = df[(df["dlc_id"] == a["dlc_id"]) & (df["age_category"] == "adult") & (df["preg_status"] != "P")]
    grams = rows["weight_g"].dropna()
    assert a["mass"]["n_weights"] == len(grams) > 0
    assert grams.median() / 1000 == pytest.approx(a["numbers"]["mass_kg"]) == data.adult_mass_kg(df, a["dlc_id"])
    assert f"{len(grams)} weights" in next(r["note"] for r in a["table"] if r["label"] == "Adult body mass")
    assert "Median" in a["mass"]["how"] and "non-pregnant" in a["mass"]["how"]


def test_mass_count_is_left_out_when_it_cannot_be_confirmed(monkeypatch, tmp_path):
    bones._weights.cache_clear()
    monkeypatch.setattr(bones, "WEIGHT_FILE", tmp_path / "none.csv")
    try:
        assert bones.mass_record("6848", 2.76)["n_weights"] is None
    finally:
        bones._weights.cache_clear()
    assert bones.mass_record("6848", 1.0)["n_weights"] is None     # a mass the weight file does not give


@pytest.mark.parametrize("animal", OK_IDS)
def test_leg_diagram_is_to_scale_and_shares_one_scale(server, animal):
    data = inputs(server)
    a = next(x for x in data["animals"] if x["id"] == animal)
    d = a["diagram"]
    assert [s["name"] for s in d["segments"]] == ["L1", "L2", "L3"]
    assert [j["name"] for j in d["joints"]] == ["hip", "knee", "ankle", "mt4"]
    for s in d["segments"]:
        length = ((s["to"][0] - s["from"][0]) ** 2 + (s["to"][1] - s["from"][1]) ** 2) ** 0.5
        assert length == pytest.approx(a["numbers"][s["name"] + "_m"] * 1000, abs=2e-3)      # mm
        assert s["value"] == f"{a['numbers'][s['name'] + '_m'] * 1000:.1f} mm"
    for first, second in zip(d["segments"], d["segments"][1:]):
        assert first["to"] == second["from"]                                                 # one chain
    assert all(x["diagram"]["bounds"] == d["bounds"] for x in data["animals"])               # one scale for all
    x0, y0, x1, y1 = d["bounds"]
    assert all(x0 - 1e-6 <= j["xy"][0] <= x1 + 1e-6 and y0 - 1e-6 <= j["xy"][1] <= y1 + 1e-6 for j in d["joints"])
    assert "ILLUSTRATION ONLY" in d["note"] and "same scale" in d["note"]
    assert d["scale_bar"]["label"] == f"{d['scale_bar']['mm']:g} mm"


# ---- captions, attribution, blocked animals -------------------------------------------------------

def _flat(path):
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8").replace("`", ""))


@pytest.mark.parametrize("animal", OK_IDS)
def test_captions_carry_the_recorded_citation_and_the_not_checked_sentence(server, animal):
    a = next(x for x in inputs(server)["animals"] if x["id"] == animal)
    figure_readme, data_readme = _flat(REVIEW / "README.md"), _flat(REPO / "data" / "README.md")
    att = a["attribution"]
    for key in ("figures_note", "terms", "origin"):
        assert att[key] in figure_readme, key                      # word for word as recorded
    assert att["citation"] in data_readme and att["paper"] in data_readme
    row = next(line for line in (REVIEW / "README.md").read_text(encoding="utf-8").splitlines()
               if f"`{animal}.png`" in line)
    for key in ("specimen", "species", "media", "doi"):
        assert att[key] in row, key
    assert att["species"] == a["species"] and a["dlc_id"] in att["specimen"] == a["specimen"]
    assert "placed by an AI model and have not been checked by a human" in att["figures_note"]
    assert "Commercial use" in att["terms"] and "Duke Lemur Center" in att["terms"]
    assert "Duke Lemur Center" in att["citation"] and "MorphoSource" in att["citation"]
    assert ("1552848" in att["citation"]) == (a["taxon"] == "LTAR")
    assert a["ai_note"] == bones.AI_NOTE == "The landmark points were placed by an AI model. No human has checked them."
    assert [i["kind"] for i in a["images"]] == ["skeleton", "leg"]
    for image in a["images"]:
        assert image["available"] and image["url"] == f"/api/bones/{animal}/{image['kind']}"
        assert image["ai_note"] == bones.AI_NOTE
        assert att["media"] in image["credit"] and att["doi"] in image["credit"]
        assert "Duke Lemur Center" in image["credit"] and "MorphoSource" in image["credit"]
        assert "commercial" in image["credit"]
        assert "red circles" in image["marks"] and "yellow crosses" in image["marks"]
        assert "hip to knee" in image["marks"] and "ankle to mt4" in image["marks"]
        assert image["what"] and a["species"] in image["alt"] and att["specimen"] in image["alt"]
        assert (image["width"], image["height"]) == bones.png_size(bones.bone_files()[(animal, image["kind"])])
    assert a["common_name"] in (REPO / "README.md").read_text(encoding="utf-8")


def test_png_size_reads_the_header():
    from PIL import Image

    for path in bones.bone_files().values():
        with Image.open(path) as im:
            assert bones.png_size(path) == im.size


def test_blocked_animals_come_from_the_committed_files(server):
    data = inputs(server)
    assert [b["id"] for b in data["blocked"]] == BLOCKED_IDS and len(BLOCKED_IDS) == 2
    text = (REVIEW / "blocked.md").read_text(encoding="utf-8")
    for b in data["blocked"]:
        assert f"- {b['id']}: {b['reason']}" in text
        assert b["file"] == "results/landmark_review/blocked.md" and b["status"] == "blocked"
        row = SEGMENTS[SEGMENTS["taxon"] == b["taxon"]].iloc[0]
        assert b["mass"] == f"{row['mass_kg']:g} kg" and b["species"] == experiments.SPECIES[b["taxon"]][0]
        assert "L_m" not in b and "numbers" not in b               # no length is ever filled in
    assert not set(BLOCKED_IDS) & {animal for animal, _ in bones.bone_files()}


def test_inputs_say_what_is_measured_assumed_and_not_used(server):
    lists = inputs(server)["inputs"]
    assert any("leg lengths" in t and bones.AI_NOTE in t for t in lists["measured"])
    assert any("mass" in t for t in lists["measured"])
    assert any(t.startswith("c = 0.40") for t in lists["assumed"])
    assert any("calibration" in t and "Hall-Craggs" in t for t in lists["assumed"])
    joined = " ".join(lists["not_used"])
    for word in ("muscle", "tendon", "behaviour"):
        assert word in joined, word
    assert "not believable" in lists["warning"]


# ---- the page -------------------------------------------------------------------------------------

def test_page_has_accessible_tabs_and_the_bones_panel():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert html.count('role="tablist"') == 1 and html.count('role="tab"') == 2
    assert html.count('role="tabpanel"') == 2
    for tab, panel in (("tab-sim", "panel-sim"), ("tab-bones", "panel-bones")):
        assert re.search(rf'<button[^>]*id="{tab}"[^>]*aria-controls="{panel}"', html), tab
        assert re.search(rf'<div[^>]*id="{panel}"[^>]*aria-labelledby="{tab}"', html), panel
    assert re.search(r'id="tab-sim"[^>]*aria-selected="true"', html)
    assert re.search(r'id="tab-bones"[^>]*aria-selected="false"[^>]*tabindex="-1"', html)
    assert re.search(r'id="panel-bones"[^>]*hidden', html)
    assert ">Simulator<" in html and ">Bones and inputs<" in html
    assert "<dialog" in html and 'id="zoom-close"' in html and 'aria-labelledby="zoom-title"' in html
    assert 'name="bmodel" value="A"' in html and 'name="bmodel" value="B"' in html
    # everything that was on the page before is inside the Simulator panel, unchanged in order
    sim = html.split('id="panel-sim"', 1)[1].split('id="panel-bones"', 1)[0]
    for ident in ("leap", "play", "scrub", "your-animals", "crouch", "notes", "results", "bars"):
        assert f'id="{ident}"' in sim, ident


def test_page_script_handles_tabs_keys_deep_links_and_the_enlarged_picture():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    guide = (REPO / "EXTRA_ADDITIONS.md").read_text(encoding="utf-8")
    for name in NEW_PARAMS:
        assert f'params.get("{name}")' in js, name
        assert f"`{name}=" in guide, name
    for needle in ("/api/inputs", "ArrowRight", "ArrowLeft", "aria-selected", "location.hash", "replaceState",
                   "showModal", "naturalWidth", "data-ready"):
        assert needle in js, needle
    assert "window.open" not in js and 'target="_blank"' not in js and "_blank" not in js   # no new window
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert banned not in js, banned
    assert not re.search(r"9\.8|gravity|Math\.(sin|cos|tan|sqrt|atan|asin|acos|pow|cbrt|hypot)\b", js)
    # the picture address comes from the Python side, never glued together from the address bar
    assert "/api/bones" not in js


def test_page_script_parses_with_the_new_tab():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed; the script is still checked in a browser by hand")
    done = subprocess.run([node, "--check", str(WEB / "app.js")], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_page_and_styles_still_load_nothing_from_outside():
    for name in ("index.html", "app.js", "style.css"):
        text = (WEB / name).read_text(encoding="utf-8")
        assert not re.search(r"https?://|//cdn|@import|url\(", text), name


def test_docs_describe_the_new_tab_and_spec_lists_the_endpoints():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    section = readme.split("## Simulator", 1)[1].split("## How to run", 1)[0]
    for phrase in ("Bones and inputs", "/api/inputs", "no human has checked"):
        assert phrase in section, phrase
    assert "Bones and inputs" in (REPO / "EXTRA_ADDITIONS.md").read_text(encoding="utf-8")
    spec = (REPO / "SPEC.md").read_text(encoding="utf-8")
    m8 = spec.split("M8 Simulator and upload UI", 1)[1].split("## 7.", 1)[0]
    for phrase in ("Bones and inputs", "/api/inputs", "/api/bones/", "/api/video"):
        assert phrase in m8, phrase
    doc = app.__doc__
    assert "/api/inputs" in doc and "/api/bones/" in doc


# ---- leftover nit: the video's name tag at the apex ---------------------------------------------------

def test_video_name_tags_stay_above_their_animal_through_the_whole_flight():
    """Lower panel: the tag of the highest leap (Model A) used to be pushed down onto the animal's head
    near the apex. Every tag drawn above an animal must clear that animal's top in every frame."""
    scene = simvideo.build_scene()
    fig = simvideo._Figure(scene)
    try:
        wide = [s for s in fig.sets if s["ax"] is fig.ax_wide]
        assert {s["a"]["model"] for s in wide} == {"A", "B", "force_limited"}
        checked = 0
        for now in scene["times"]:
            fig.render(now)
            for s in wide:
                shapes = lemur.shapes(s["leap"], now, s["a"]["coat"], s["detail"])
                top = max(p[1] for sh in shapes if sh["layer"] >= 0 for p in sh["points"])
                name = s["art"]["name"]
                assert name.get_va() == "bottom"
                assert name.get_position()[1] >= top + 0.5 * s["tag_dy"], (s["a"]["model"], now)
                assert name.get_position()[1] <= s["tag_max"] + 1e-9
                checked += 1
        assert checked == 3 * len(scene["times"])
    finally:
        fig.close()
