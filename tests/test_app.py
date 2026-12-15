"""Tests for leapsim.app (SPEC M8, item 6). The server runs on 127.0.0.1 on a free port in a
thread; nothing leaves this machine and only committed files are read."""

import http.client
import json
import math
import re
import subprocess
import sys
import threading
from pathlib import Path

import pandas as pd
import pytest

from leapsim import analyze, app, reference, run_all, simvideo, takeoff

SIGNATURES = {
    "static_files": [],
    "parse_c": ["value"],
    "scene_payload": ["c", "user_row"],
    "reference_payload": ["c"],
    "analyze_payload": ["body", "content_type", "query"],
    "make_server": ["port"],
    "main": ["argv"],
}
REPO = Path(__file__).resolve().parents[1]
WEB = REPO / "src" / "leapsim" / "web"
COMPARISON = pd.read_csv(REPO / "results" / "species_comparison.csv")
MODEL_COLUMNS = ["d_m", "k", "best_angle_deg", "takeoff_speed_ms", "max_range_m", "vertical_takeoff_speed_ms",
                 "max_vertical_rise_m"]
XSS = '<img src=x onerror=alert(1)><script>alert("x")</script>'
SEGMENTS = ("toe", "ankle"), ("ankle", "knee"), ("knee", "hip")


@pytest.fixture(scope="module")
def server():
    srv = app.make_server(0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    srv.server_close()
    thread.join(timeout=5)


def call(server, method, path, body=None, headers=None):
    """One request with the path sent exactly as written. Returns (status, headers, bytes)."""
    port = server.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()
    finally:
        conn.close()


def post_csv(server, text, query=""):
    data = text if isinstance(text, bytes) else text.encode("utf-8")
    status, headers, body = call(server, "POST", "/api/analyze" + query, data, {"Content-Type": "text/csv"})
    assert headers["Content-Type"].startswith("application/json")
    return status, json.loads(body)


def post_json(server, payload):
    status, _, body = call(server, "POST", "/api/analyze", json.dumps(payload).encode(),
                           {"Content-Type": "application/json"})
    return status, json.loads(body)


def test_app_imports_and_signatures(check):
    check("app", SIGNATURES)


def test_binds_loopback_only(server):
    assert app.HOST == "127.0.0.1"
    assert server.server_address[0] == "127.0.0.1"


def test_index_page(server):
    status, headers, body = call(server, "GET", "/")
    text = body.decode("utf-8")
    assert status == 200 and headers["Content-Type"].startswith("text/html")
    assert "<canvas" in text and 'src="/static/app.js"' in text and 'href="/static/style.css"' in text
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize("name, kind", [("app.js", "text/javascript"), ("style.css", "text/css"),
                                        ("template.csv", "text/csv"), ("index.html", "text/html")])
def test_static_files(server, name, kind):
    status, headers, body = call(server, "GET", f"/static/{name}")
    assert status == 200 and headers["Content-Type"].startswith(kind)
    assert body == (WEB / name).read_bytes()


def test_template_is_built_from_the_committed_segment_table(server):
    status, headers, body = call(server, "GET", "/api/template")
    assert status == 200 and headers["Content-Type"].startswith("text/csv")
    assert body.decode("utf-8") == analyze.template_csv()
    assert (WEB / "template.csv").read_text(encoding="utf-8") == analyze.template_csv()


def test_reference_endpoint(server):
    status, _, body = call(server, "GET", "/api/reference")
    data = json.loads(body)
    assert status == 200
    expected = reference.reference_leap()
    assert data["c"] == takeoff.C_CROUCH
    assert data["reference"]["force"]["k"] == reference.published_force_limit()["k"]
    for key in reference.MODEL_KEYS:
        assert data["reference"]["models"][key]["max_range_m"] == expected["models"][key]["max_range_m"]
    assert data["reference"]["published_range"] == reference.published_range_m()
    assert data["notes"] == analyze.honesty_notes()
    # the three assumptions that must be on screen are in the notes the page shows
    notes = " ".join(data["notes"])
    assert "leg length and body mass only" in notes
    assert f"{data['k_anchor']:.1f} body weights" in notes and "not believable" in notes
    assert "no human has checked" in notes
    scene = data["scene"]
    assert len(scene["times"]) == app.SCENE_FRAMES
    # Models A and B and the main leap: since M9 that is the maximum estimate; the force-limited
    # leap is its landing mark on the ground
    assert [a["model"] for a in scene["actors"]] == ["A", "B", "max_estimate"]
    assert [m["model"] for m in scene["actors"][-1]["marks"]] == ["force_limited"]
    assert scene["actors"][-1]["marks"][0]["range_m"] == expected["models"]["force_limited"]["max_range_m"]
    assert {a["who"] for a in scene["actors"]} == {"reference"}
    animal = data["reference"]["animal"]
    for a in scene["actors"]:
        solved = expected["max_estimate"]["central"] if a["model"] == "max_estimate" else expected["models"][a["model"]]
        assert a["range_m"] == pytest.approx(solved["max_range_m"], rel=1e-12)
        # the hip lands exactly at the range (x = 0 is the hip at take-off); the frames after the
        # landing instant are the illustrative settle, where the hip eases a little forward
        plan = simvideo.actor_leap(a)
        assert plan.hip_landing_xy[0] - plan.hip_takeoff_xy[0] == pytest.approx(a["range_m"], rel=1e-12)
        assert a["range_m"] <= a["points"]["hip"][-1][0] <= a["range_m"] + 0.4 * a["L_m"]
        assert a["settle"] is True and a["tier"] == "anatomical" and a["end_s"] > a["landing_s"]
        for (p, q), length in zip(SEGMENTS, (animal["L3_m"], animal["L2_m"], animal["L1_m"])):
            for (x1, y1), (x2, y2) in zip(a["points"][p], a["points"][q]):
                assert math.hypot(x2 - x1, y2 - y1) == pytest.approx(length, abs=1e-4)


def test_reference_endpoint_follows_c(server):
    status, _, body = call(server, "GET", "/api/reference?c=0.30")
    data = json.loads(body)
    assert status == 200 and data["c"] == 0.30
    assert data["reference"]["models"]["force_limited"]["max_range_m"] == \
        reference.reference_leap(0.30)["models"]["force_limited"]["max_range_m"]


@pytest.mark.parametrize("c", ["0.29", "0.51", "abc", "nan", "inf", "-1"])
def test_c_outside_the_slider_range_is_refused(server, c):
    status, _, body = call(server, "GET", f"/api/reference?c={c}")
    data = json.loads(body)
    assert status == 400 and data["problems"][0]["column"] == "c"
    status, data = post_csv(server, analyze.template_csv(), f"?c={c}")
    assert status == 400 and data["problems"][0]["column"] == "c"


def test_posting_the_template_returns_the_committed_numbers(server):
    status, data = post_csv(server, (WEB / "template.csv").read_bytes())
    assert status == 200
    assert [r["name"] for r in data["rows"]] == ["GMOH_3185", "LCAT_6848", "LTAR_1902"]
    for r in data["rows"]:
        taxon = r["name"].split("_")[0]
        for model in ("A", "B"):
            row = COMPARISON[(COMPARISON["taxon"] == taxon) & (COMPARISON["model"] == model)].iloc[0]
            assert r["L_m"] == pytest.approx(row["L_m"], rel=1e-9)
            for col in MODEL_COLUMNS:
                assert r["models"][model][col] == pytest.approx(row[col], rel=1e-9), (taxon, model, col)
    assert data["results_csv"] == analyze.results_csv(analyze.analyze_source(analyze.template_csv()))
    assert data["notes"] == analyze.honesty_notes()
    # frames for the first drawable row, beside the reference lemur, on one clock
    scene = data["scene"]
    assert scene["user_row"] == 1
    assert [(a["who"], a["model"]) for a in scene["actors"]] == [
        (who, m) for who in ("reference", "user") for m in ("A", "B", "max_estimate")]
    assert all(len(pts) == len(scene["times"]) for a in scene["actors"] for pts in a["points"].values())


def test_frames_row_selects_the_animated_animal(server):
    status, data = post_csv(server, analyze.template_csv(), "?frames_row=3")
    assert status == 200 and data["scene"]["user_row"] == 3
    user = [a for a in data["scene"]["actors"] if a["who"] == "user"]
    assert {a["name"] for a in user} == {"LTAR_1902"}
    for a in user:
        assert a["range_m"] == pytest.approx(data["rows"][2]["models"][a["model"]]["max_range_m"], rel=1e-12)
    for bad in ("9", "x"):
        status, data = post_csv(server, analyze.template_csv(), f"?frames_row={bad}")
        assert status == 400 and "error" in data


def test_json_rows_and_json_csv_give_the_same_numbers_as_the_file(server):
    _, from_file = post_csv(server, analyze.template_csv())
    rows = pd.read_csv(WEB / "template.csv", dtype=str).to_dict("records")
    status, from_rows = post_json(server, {"rows": rows, "c": 0.4})
    assert status == 200
    status, from_text = post_json(server, {"csv": analyze.template_csv(), "filename": "mine.csv"})
    assert status == 200
    assert from_rows["rows"] == from_file["rows"] == from_text["rows"]


def test_manual_entry_with_total_leg_length(server):
    status, data = post_json(server, {"rows": [{"name": "mine", "mass_kg": 2.0, "leg_length_mm": 300}], "c": 0.45})
    assert status == 200 and data["c"] == 0.45
    row = data["rows"][0]
    assert row["segments_assumed"] is True and row["L_m"] == pytest.approx(0.300)
    assert any("segments assumed" in w for w in row["warnings"])


def test_bad_csv_gives_400_naming_row_and_column(server):
    status, data = post_csv(server, "name,mass_kg,L1_mm,L2_mm,L3_mm\nok,1.0,100,100,40\nbad,heavy,100,100,40\n")
    assert status == 400
    assert data["problems"] == [p for p in data["problems"] if set(p) == {"row", "column", "message"}]
    assert (data["problems"][0]["row"], data["problems"][0]["column"]) == (2, "mass_kg")
    assert "row 2, column mass_kg" in data["error"]
    assert "Traceback" not in json.dumps(data)


@pytest.mark.parametrize("body, needle", [
    (b"", "empty"),
    (b"name,L1_mm,L2_mm,L3_mm\na,1,2,3\n", "mass_kg"),
    (b"name,mass_kg\na,1\n", "L1_mm"),
    (b"name,mass_kg,L1_mm,L2_mm,L3_mm\na,1,100,100,4000\n", "L3_mm"),
    (b"\x00\xff\xfe binary \x00", "mass_kg"),
])
def test_other_bad_uploads_give_400(server, body, needle):
    status, data = post_csv(server, body)
    assert status == 400 and needle in data["error"]


@pytest.mark.parametrize("payload", [b"{not json", b"[1, 2]", b'{"rows": []}', b'{"rows": "x"}', b'{"rows": [1]}',
                                     b'{"rows": [{"mass_kg": {"a": 1}}]}', b'{"nothing": 1}', b'{"csv": 5}'])
def test_bad_json_gives_400(server, payload):
    status, _, body = call(server, "POST", "/api/analyze", payload, {"Content-Type": "application/json"})
    assert status == 400 and "error" in json.loads(body)


def test_too_many_json_rows(server):
    rows = [{"mass_kg": 1, "leg_length_mm": 300}] * (analyze.MAX_ROWS + 1)
    status, data = post_json(server, {"rows": rows})
    assert status == 400 and str(analyze.MAX_ROWS) in data["error"]


def test_oversize_body_gives_413(server):
    big = b"name,mass_kg,leg_length_mm\n" + b"a,1,300\n" * 400_000   # about 3 MB
    assert len(big) > app.MAX_BODY_BYTES
    status, _, body = call(server, "POST", "/api/analyze", big, {"Content-Type": "text/csv"})
    assert status == 413 and "2 MB" in json.loads(body)["error"]
    # the server is still fine afterwards
    assert call(server, "GET", "/api/template")[0] == 200


def test_body_at_the_limit_is_read(server):
    pad = b"\n" * (app.MAX_BODY_BYTES - len(analyze.template_csv().encode()))
    status, data = post_csv(server, analyze.template_csv().encode() + pad)
    assert status == 200 and data["n_rows"] == 3


def test_missing_content_length_gives_411(server):
    port = server.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        conn.putrequest("POST", "/api/analyze")
        conn.putheader("Content-Type", "text/csv")
        conn.endheaders()
        assert conn.getresponse().status == 411
    finally:
        conn.close()


@pytest.mark.parametrize("path", [
    "/static/../../pyproject.toml",
    "/static/../app.py",
    "/static/..%2F..%2Fpyproject.toml",
    "/static/%2e%2e/%2e%2e/pyproject.toml",
    "/static/..\\..\\pyproject.toml",
    "/static//etc/passwd",
    "/static/",
    "/static/nope.js",
    "/../pyproject.toml",
    "/static/template.csv/../../app.py",
    "/app.py",
    "/api/nothing",
])
def test_path_traversal_and_unknown_paths_give_404(server, path):
    status, headers, body = call(server, "GET", path)
    assert status == 404
    assert headers["Content-Type"].startswith("application/json")
    assert b"[project]" not in body and b"import " not in body


def test_static_list_is_only_the_web_folder():
    files = app.static_files()
    assert set(files) == {"index.html", "app.js", "style.css", "template.csv"}
    assert all(p.parent == app.WEB_DIR for p in files.values())


def test_wrong_host_header_is_refused(server):
    status, _, body = call(server, "GET", "/", headers={"Host": "evil.example"})
    assert status == 403 and b"<canvas" not in body
    status, _, _ = call(server, "POST", "/api/analyze", analyze.template_csv().encode(),
                        {"Host": "evil.example", "Content-Type": "text/csv"})
    assert status == 403


def test_other_methods_and_post_paths_are_refused(server):
    assert call(server, "PUT", "/api/analyze", b"x")[0] == 405
    assert call(server, "DELETE", "/")[0] == 405
    assert call(server, "POST", "/", b"x")[0] == 404
    assert call(server, "POST", "/static/app.js", b"x")[0] == 404


def test_xss_name_comes_back_as_data_and_the_page_never_parses_it(server):
    status, data = post_csv(server, f'name,mass_kg,leg_length_mm\n"{XSS.replace(chr(34), chr(34) * 2)}",2,300\n')
    assert status == 200
    assert data["rows"][0]["name"] == XSS
    assert {a["name"] for a in data["scene"]["actors"] if a["who"] == "user"} == {XSS}
    status, headers, _ = call(server, "POST", "/api/analyze", b"name,mass_kg,leg_length_mm\nx,2,300\n",
                              {"Content-Type": "text/html"})
    assert headers["Content-Type"].startswith("application/json")   # never served back as HTML
    js = (WEB / "app.js").read_text(encoding="utf-8")
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function",
                   "DOMParser", "srcdoc", "setTimeout(\"", "setTimeout('"):
        assert banned not in js, banned
    assert "textContent" in js


def test_page_loads_nothing_from_outside_and_has_no_inline_script():
    for name in ("index.html", "app.js", "style.css"):
        text = (WEB / name).read_text(encoding="utf-8")
        assert not re.search(r"https?://|//cdn|@import|url\(", text), name
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert re.findall(r"<script\b[^>]*>", html) == ['<script src="/static/app.js" defer>']
    assert "<style" not in html and " style=" not in html and not re.search(r"\son[a-z]+=", html)


def test_javascript_has_no_physics():
    """The page only draws: gravity, force and the model formulas appear nowhere in the script."""
    js = (WEB / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"9\.8|gravity|Math\.(sin|cos|tan|sqrt|atan|asin|acos)\b", js)


def test_internal_error_gives_json_without_a_traceback(server, monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise RuntimeError("secret detail /some/path")

    monkeypatch.setattr(analyze, "analyze_source", boom)
    status, headers, body = call(server, "POST", "/api/analyze", b"x", {"Content-Type": "text/csv"})
    assert status == 500 and headers["Content-Type"].startswith("application/json")
    assert b"Traceback" not in body and b"secret" not in body and b"RuntimeError" not in body
    assert "error" in json.loads(body)


def test_app_source_writes_nothing_and_calls_no_shell():
    src = (REPO / "src" / "leapsim" / "app.py").read_text(encoding="utf-8")
    for banned in ("subprocess", "os.system", "popen", "write_text", "write_bytes", "open(", "tempfile",
                   "0.0.0.0", "eval(", "exec(", "pickle"):
        assert banned not in src.replace("webbrowser.open", ""), banned


def test_run_all_does_not_start_the_app():
    assert "app" not in vars(run_all)
    assert "leapsim.app" not in (REPO / "src" / "leapsim" / "run_all.py").read_text(encoding="utf-8")


def test_web_folder_is_declared_as_package_data():
    text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    assert '[tool.setuptools.package-data]' in text and 'leapsim = ["web/*"]' in text


def test_command_line_serves_the_page_without_opening_a_browser():
    proc = subprocess.Popen([sys.executable, "-m", "leapsim.app", "--port", "0", "--no-browser"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        line = proc.stdout.readline()
        m = re.search(r"http://127\.0\.0\.1:(\d+)/", line)
        assert m, line
        conn = http.client.HTTPConnection("127.0.0.1", int(m.group(1)), timeout=30)
        conn.request("GET", "/")
        resp = conn.getresponse()
        assert resp.status == 200 and b"<canvas" in resp.read()
        conn.close()
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        proc.stdout.close()
        proc.stderr.close()


def test_readme_simulator_numbers_match_the_generated_table():
    """The README's reference-lemur table is the REFERENCE row of results/leap_simulator_table.csv."""
    table = pd.read_csv(REPO / "results" / "leap_simulator_table.csv")
    ref = table[table["is_reference"]].iloc[0]
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    section = readme.split("## Simulator", 1)[1].split("## How to run", 1)[0]
    for label, p in (("Force-limited", "FL"), ("Model B", "B"), ("Model A", "A")):
        line = (f"| {label} | {ref[p + '_k']:.1f} | {ref[p + '_best_angle_deg']:.1f} | "
                f"{ref[p + '_takeoff_speed_ms']:.2f} | {ref[p + '_max_range_m']:.2f} | "
                f"{ref[p + '_max_vertical_rise_m']:.2f} |")
        assert line in section, line
    pub = reference.published_range_m()
    assert f"{pub['min_m']:g} to {pub['max_m']:g} m" in section
    assert reference.published_force_limit()["quote"] in " ".join(section.split())
    assert pub["min_m"] <= ref["FL_max_range_m"] <= pub["max_m"]
    for phrase in ("ONE measured animal", "ASSUMPTION", "ILLUSTRATION ONLY", "no human has checked",
                   "python -m leapsim.app"):
        assert phrase in section, phrase
    guide = (REPO / "EXTRA_ADDITIONS.md").read_text(encoding="utf-8")
    assert "## H. Using the simulator with your own animals" in guide
    for col in analyze.INPUT_COLUMNS:
        assert f"`{col}`" in guide, col


# --- regression tests for the M8 check findings (attempt 3) -------------------------------------

def test_shifted_columns_are_refused_not_silently_misread(server):
    status, data = post_csv(server, "name,mass_kg,L1_mm,L2_mm,L3_mm\nA,50,100,100,40,45\n")
    assert status == 400 and data["problems"][0]["row"] == 1
    assert "more fields than the header" in data["error"]


@pytest.mark.parametrize("frames_row", ["1e999", "-1e999", "NaN", "[1]", '"x"', "1.5e400", "{}"])
def test_bad_frames_row_gives_400(server, frames_row):
    body = ('{"rows":[{"mass_kg":2,"L1_mm":100,"L2_mm":100,"L3_mm":40}],"frames_row":' + frames_row + "}").encode()
    status, _, raw = call(server, "POST", "/api/analyze", body, {"Content-Type": "application/json"})
    assert status == 400 and "error" in json.loads(raw)


def test_deeply_nested_json_gives_400(server):
    for body in (b"[" * 100_000, b'{"rows":' + b"[" * 100_000):
        status, _, raw = call(server, "POST", "/api/analyze", body, {"Content-Type": "application/json"})
        assert status == 400 and "not valid JSON" in json.loads(raw)["error"]
    assert call(server, "GET", "/api/template")[0] == 200


@pytest.mark.parametrize("value", [b"\xb2", b"\xc2\xb2", b"1\xb2", b"+5", b"-1", b"1.0", b"abc", b""])
def test_bad_content_length_never_gives_500(server, value):
    import socket as socket_module

    port = server.server_address[1]
    with socket_module.create_connection(("127.0.0.1", port), timeout=30) as sock:
        sock.sendall(b"POST /api/analyze HTTP/1.1\r\nHost: 127.0.0.1:" + str(port).encode() +
                     b"\r\nContent-Type: text/csv\r\nContent-Length: " + value + b"\r\nConnection: close\r\n\r\n")
        reply = b""
        while chunk := sock.recv(65536):
            reply += chunk
    head, _, body = reply.partition(b"\r\n\r\n")
    assert head.split()[1] == b"411", head[:80]
    assert "Content-Length" in json.loads(body)["error"]


def raw_request(server, request):
    import socket as socket_module

    with socket_module.create_connection(("127.0.0.1", server.server_address[1]), timeout=30) as sock:
        sock.sendall(request)
        reply = b""
        while chunk := sock.recv(65536):
            reply += chunk
    if not reply.startswith(b"HTTP/"):
        # a request line the server cannot parse is answered in HTTP/0.9 style: the body alone
        return None, "", reply
    head, _, body = reply.partition(b"\r\n\r\n")
    return int(head.split()[1]), head.decode("latin-1"), body


@pytest.mark.parametrize("request_bytes, status", [
    (b"TRACE /api/analyze HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n", 501),
    (b"FOO / HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n", 501),
    (b"GET / HTTP/1.1 extra words\r\n\r\n", 400),
    (b"GET /" + b"a" * 70_000 + b" HTTP/1.1\r\n\r\n", 414),
])
def test_server_level_errors_are_json_with_the_security_headers(server, request_bytes, status):
    got, head, body = raw_request(server, request_bytes)
    if got is None:      # unparseable request line: no status line or headers exist to send, only the JSON body
        assert status == 400 and json.loads(body)["error"] == "bad request"
    else:
        assert got == status
        assert "application/json" in head and "X-Content-Type-Options: nosniff" in head
    data = json.loads(body)
    assert data["error"] and "<" not in body.decode() and "Traceback" not in body.decode()


def test_favicon_is_an_empty_answer_not_an_error(server):
    status, headers, body = call(server, "GET", "/favicon.ico")
    assert status == 204 and body == b""


def test_formula_name_is_quoted_in_the_results_csv_only(server):
    status, data = post_json(server, {"rows": [{"name": "=1+1", "mass_kg": 2, "leg_length_mm": 300}]})
    assert status == 200 and data["rows"][0]["name"] == "=1+1"
    assert "\n1,'=1+1," in data["results_csv"] and "\n1,=1+1," not in data["results_csv"]


def test_xlsx_is_offered_only_when_it_can_be_read(server):
    import importlib.util

    status, _, body = call(server, "GET", "/api/reference")
    have = importlib.util.find_spec("openpyxl") is not None
    assert json.loads(body)["limits"]["xlsx"] is have
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert ".xlsx" not in html                       # the page adds it only when the server says so
    assert "limits.xlsx" in (WEB / "app.js").read_text(encoding="utf-8").replace("lim.xlsx", "limits.xlsx")


def test_every_output_carries_the_diagram_and_force_notes(server):
    status, _, body = call(server, "GET", "/api/reference")
    data = json.loads(body)
    for text in (" ".join(data["notes"]), " ".join(data["scene"]["caption"])):
        assert "The animal is an illustration" in text and "change no number" in text
        assert "stick diagram" not in text
        assert "not the animal's maximum force" in text
    assert "not a maximum" in data["model_labels"]["force_limited"]


def test_odd_leg_is_animated_in_a_labelled_tier(server):
    """Every row can be drawn now: an odd leg gets a simpler drawing and says so."""
    for rows in ([{"name": "longthigh", "mass_kg": 4.78, "L1_mm": 248.5, "L2_mm": 90.2, "L3_mm": 25.0}],
                 [{"name": "allthigh", "mass_kg": 1.0, "L1_mm": 250, "L2_mm": 5, "L3_mm": 5}]):
        status, data = post_json(server, {"c": 0.37, "frames_row": 1, "rows": rows})
        assert status == 200 and data["rows"][0]["drawable"] is True
        assert data["scene"]["user_row"] == 1
        user = [a for a in data["scene"]["actors"] if a["who"] == "user"]
        assert len(user) == 3
        for a in user:
            assert a["tier"] in ("anatomical", "adapted", "diagram") and a["coat"] == "plain"
            assert (a["tier"] == "anatomical") or a["notes"]
            assert all(y >= -1e-9 for pts in a["points"].values() for _, y in pts)
    assert any(a["tier"] != "anatomical" for a in user)
    status, data = post_json(server, {"c": 0.37, "frames_row": 7, "rows": rows})
    assert status == 400 and "cannot be animated" in data["error"]


def test_page_script_queues_requests_and_keeps_the_last_good_source():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    assert "state.busy" not in js                    # a request in flight no longer drops the next one
    assert "state.queue" in js


# --- M8 attempt 6: the page paints the shape list; video endpoints; Excel; screenshot parameters ---

def test_scene_carries_the_shape_list_the_video_paints(server):
    """Every actor has the packed polygons of leapsim.lemur and both palettes: one source of truth."""
    from leapsim import lemur

    status, _, body = call(server, "GET", "/api/reference")
    scene = json.loads(body)["scene"]
    assert len(body) <= 850_000                                  # reference only (packs + joint points)
    assert scene["timeline"] == json.loads(json.dumps(simvideo.build_scene()["timeline"]))
    assert scene["settle_note"] == lemur.SETTLE_NOTE and scene["line_per_L"] == lemur.LINE_PER_L
    for i, s in enumerate(scene["times"]):                       # the page maps clip position to time by this table
        assert s == pytest.approx(simvideo.clip_time(scene["timeline"], i / (app.SCENE_FRAMES - 1)), abs=1e-5)
    for a in scene["actors"]:
        plan = simvideo.actor_leap(a)
        wire = a["drawing"]["pack"]
        assert wire["enc"] == lemur.PACK_ENCODING and "q" not in wire        # the compact form travels
        pack = lemur.decode_pack(wire)                                        # ... and unpacks to exactly lemur.pack
        assert pack == json.loads(json.dumps(lemur.pack(plan, a["coat"], a["detail"])))
        assert set(a["drawing"]["palette"]) == {"light", "dark"}
        for theme in ("light", "dark"):
            assert a["drawing"]["palette"][theme] == lemur.palette(theme, a["coat"], a["tint"])
            assert {t["fill"] for t in pack["template"]} <= set(a["drawing"]["palette"][theme])
        n_points = sum(t["n"] for t in pack["template"])
        assert all(len(q) == 2 * n_points for q in pack["q"]) and len(pack["q"]) == len(pack["t"])
        assert pack["t"][0] == 0 and pack["t"][-1] == pytest.approx(a["end_s"], abs=1e-6)
        # take-off and landing are stored poses, so a blend between two keys never crosses them
        assert any(abs(t - a["takeoff_s"]) < 1e-6 for t in pack["t"])
        assert any(abs(t - a["landing_s"]) < 1e-6 for t in pack["t"])
        # nothing below the ground in any stored pose (a linear blend of two such poses stays above too)
        # (the ground shadow, layer -1, lies on the ground strip and is not part of the animal)
        body_y = []
        for tpl in pack["template"]:
            body_y += [tpl["layer"] >= 0] * tpl["n"]
        for (hx, hy), q in zip(pack["hip"], pack["q"]):
            assert min(hy + v * pack["unit_m"] for v, keep in zip(q[1::2], body_y) if keep) >= -pack["unit_m"]
        # the unpacked toe-side shapes follow the plan: key pose 0 equals lemur.shapes at t = 0
        first = lemur.unpack(pack, 0)
        direct = lemur.shapes(plan, 0.0, a["coat"], a["detail"])
        x0 = plan.hip_takeoff_xy[0]
        for got, want in zip(first, direct):
            assert got["id"] == want["id"]
            for (gx, gy), (wx, wy) in zip(got["points"], want["points"]):
                assert gx == pytest.approx(wx - x0, abs=2 * pack["unit_m"])
                assert gy == pytest.approx(wy, abs=2 * pack["unit_m"])


def test_scene_has_one_time_table_per_view(server):
    status, data = post_csv(server, analyze.template_csv())
    scene = data["scene"]
    expected = simvideo.build_scene(user_row=analyze.analyze_source(analyze.template_csv())["rows"][0])["timelines"]
    assert set(scene["timelines"]) == set(expected) == {"models", "closeup_reference", "closeup_user", "versus"}
    for name, tl in scene["timelines"].items():
        times = tl.pop("times")
        assert tl == json.loads(json.dumps(expected[name]))
        assert len(times) == app.SCENE_FRAMES and times == sorted(times)
        for i, t in enumerate(times):
            assert t == pytest.approx(simvideo.clip_time(expected[name], i / (app.SCENE_FRAMES - 1)), abs=1e-5)
    assert scene["timelines"]["models"] == scene["timeline"]
    # the joint tracks that stay in the answer are the leg joints; the page paints "drawing" only
    assert all(tuple(a["points"]) == app.SCENE_POINTS for a in scene["actors"])
    js = (WEB / "app.js").read_text(encoding="utf-8")
    for needle in ("timelines", "closeup_reference", "closeup_user", "flight_slowdown", "q64", "notes_short",
                   "hip travelled", "hip at take-off", "k_peak_limit"):
        assert needle in js, needle
    assert "landed at" not in js                         # the mark is the hip, and the label says so
    ref = json.loads(call(server, "GET", "/api/reference")[2])
    assert ref["k_peak_limit"] == 12.0 and set(ref["scene"]["timelines"]) == {"models", "closeup_reference"}


def test_analyze_answer_stays_small_even_for_200_rows(server):
    """The budget is 1.5 MB per answer. 200 animals is the row limit, so this is the largest answer."""
    import random

    rnd = random.Random(3)
    rows = [{"name": f"animal number {i} with a long descriptive name", "mass_kg": round(rnd.uniform(0.05, 20), 3),
             "L1_mm": round(rnd.uniform(40, 240), 2), "L2_mm": round(rnd.uniform(40, 240), 2),
             "L3_mm": round(rnd.uniform(15, 90), 2)} for i in range(analyze.MAX_ROWS)]
    rows[0].update(L1_mm=124.86, L2_mm=125.54, L3_mm=46.56)        # a lemur-like first row: full-size drawing
    status, _, body = call(server, "POST", "/api/analyze", json.dumps({"c": 0.4, "frames_row": 1, "rows": rows}).encode(),
                           {"Content-Type": "application/json"})
    assert status == 200 and json.loads(body)["n_rows"] == analyze.MAX_ROWS
    assert len(body) <= 1_500_000, len(body)


def test_requests_from_another_web_page_are_refused(server):
    """A browser names the asking page in Origin. Any page but this server's own gets 403."""
    port = server.server_address[1]
    csv_body = analyze.template_csv().encode()
    for origin in ("https://example.org", "http://127.0.0.1:1", "null", f"https://127.0.0.1:{port}"):
        for method, path, body in (("POST", "/api/analyze", csv_body), ("POST", "/api/video", csv_body),
                                   ("GET", "/api/reference", None), ("GET", "/api/video?c=0.33", None)):
            status, _, answer = call(server, method, path, body, {"Origin": origin, "Content-Type": "text/csv"})
            assert status == 403 and "own page" in json.loads(answer)["error"], (origin, path)
    for origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
        assert call(server, "POST", "/api/analyze", csv_body, {"Origin": origin, "Content-Type": "text/csv"})[0] == 200
    assert call(server, "GET", "/api/template")[0] == 200            # no Origin (curl, the tests): allowed


def test_video_requests_do_not_queue_and_are_cached(server, monkeypatch):
    """One render at a time: a second request gets 429 at once. The same video again comes from memory."""
    calls = []
    started, release = threading.Event(), threading.Event()

    def slow_gif(c, user_row=None):
        calls.append(c)
        started.set()
        assert release.wait(20)
        return b"GIF89a" + str(c).encode()

    monkeypatch.setattr(simvideo, "gif_bytes", slow_gif)
    monkeypatch.setattr(app, "_GIF_CACHE", {})
    first = {}
    worker = threading.Thread(target=lambda: first.update(answer=call(server, "GET", "/api/video?c=0.31")))
    worker.start()
    assert started.wait(20)
    status, headers, body = call(server, "GET", "/api/video?c=0.32")          # while the first is being drawn
    assert status == 429 and headers["Retry-After"] == str(app.RETRY_AFTER_S)
    assert "being drawn" in json.loads(body)["error"]
    assert call(server, "GET", "/api/reference")[0] == 200                    # everything else still answers
    release.set()
    worker.join(30)
    assert first["answer"][0] == 200 and first["answer"][2] == b"GIF89a0.31"
    assert call(server, "GET", "/api/video?c=0.31")[2] == b"GIF89a0.31" and calls == [0.31]     # from the cache
    for c in ("0.32", "0.33", "0.34"):
        assert call(server, "GET", f"/api/video?c={c}")[0] == 200
    assert len(app._GIF_CACHE) == app.GIF_CACHE_SIZE == 3 and (0.31,) not in app._GIF_CACHE    # oldest dropped
    assert (WEB / "app.js").read_text(encoding="utf-8").count("429") >= 1                       # the page says "busy"


def test_internal_error_names_the_reason_in_the_terminal_only(server, monkeypatch, capsys):
    def broken(c):
        raise FileNotFoundError(2, "No such file or directory", "/somewhere/results/segment_lengths.csv")

    monkeypatch.setattr(app, "reference_payload", broken)
    status, _, body = call(server, "GET", "/api/reference")
    assert status == 500 and "segment_lengths" not in body.decode() and "Traceback" not in body.decode()
    err = capsys.readouterr().err
    assert "FileNotFoundError" in err and "/somewhere/results/segment_lengths.csv" in err


def test_analyze_answer_with_a_user_animal_stays_small(server):
    status, _, body = call(server, "POST", "/api/analyze", analyze.template_csv().encode(),
                           {"Content-Type": "text/csv"})
    assert status == 200 and len(body) <= 1_500_000
    scene = json.loads(body)["scene"]
    assert [a["coat"] for a in scene["actors"]] == ["ringtail"] * 3 + ["plain"] * 3
    assert all("drawing" in a for a in scene["actors"])


def test_model_colours_for_both_themes(server):
    data = json.loads(call(server, "GET", "/api/reference")[2])
    assert data["model_colours"] == simvideo.MODEL_COLOURS
    assert set(data["model_colours_dark"]) == set(reference.ALL_KEYS) == set(reference.MODEL_KEYS) | {"max_estimate"}
    assert all(re.fullmatch(r"#[0-9a-f]{6}", v) for v in data["model_colours_dark"].values())


def _xlsx_bytes(rows, header):
    import io

    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def test_real_xlsx_round_trip_gives_the_same_numbers_as_the_csv(server):
    table = pd.read_csv(WEB / "template.csv")
    data = _xlsx_bytes(table.values.tolist(), list(table.columns))     # numbers stored as numbers, like Excel does
    assert data[:2] == b"PK"
    status, _, body = call(server, "POST", "/api/analyze?filename=animals.xlsx", data, {
        "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"})
    from_xlsx = json.loads(body)
    assert status == 200, from_xlsx
    _, from_csv = post_csv(server, analyze.template_csv())
    assert [r["name"] for r in from_xlsx["rows"]] == [r["name"] for r in from_csv["rows"]]
    for a, b in zip(from_xlsx["rows"], from_csv["rows"]):
        assert a["mass_kg"] == b["mass_kg"]
        for key in ("L1_m", "L2_m", "L3_m", "L_m"):
            assert a[key] == pytest.approx(b[key], rel=1e-12)
        for model in reference.MODEL_KEYS:
            for col in MODEL_COLUMNS:
                assert a["models"][model][col] == pytest.approx(b["models"][model][col], rel=1e-12)
    assert from_xlsx["limits"]["xlsx"] is True
    # the same file through the library and the command-line reader
    assert analyze.analyze_source(data, filename="animals.xlsx")["n_rows"] == 3


def test_xlsx_errors_name_row_and_column(server):
    data = _xlsx_bytes([["ok", 1.0, 100, 100, 40], ["bad", "heavy", 100, 100, 40]],
                       ["name", "mass_kg", "L1_mm", "L2_mm", "L3_mm"])
    status, _, body = call(server, "POST", "/api/analyze?filename=a.xlsx", data, {"Content-Type": "text/csv"})
    problems = json.loads(body)["problems"]
    assert status == 400 and (problems[0]["row"], problems[0]["column"]) == (2, "mass_kg")
    status, _, body = call(server, "POST", "/api/analyze?filename=a.xlsx", b"PK\x03\x04 not a workbook",
                           {"Content-Type": "text/csv"})
    assert status == 400 and "could not read the Excel file" in json.loads(body)["error"]


def _many_row_xlsx(n_rows):
    """A workbook whose first sheet holds a header and n_rows rows of ten numeric cells, built by
    replacing the sheet XML of a real workbook (as an attacker would; it compresses very well)."""
    import io
    import zipfile

    pytest.importorskip("openpyxl")
    base = _xlsx_bytes([["a", 1.0, 100, 100, 40]], ["name", "mass_kg", "L1_mm", "L2_mm", "L3_mm"])
    row = "<row>" + "<c><v>1</v></c>" * 10 + "</row>"
    header = '<row>' + "".join(f'<c t="inlineStr"><is><t>{h}</t></is></c>'
                               for h in ("mass_kg", "L1_mm", "L2_mm", "L3_mm")) + "</row>"
    sheet = ('<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/'
             'spreadsheetml/2006/main"><sheetData>' + header + row * n_rows + "</sheetData></worksheet>")
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(base)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            dst.writestr(item.filename, sheet if item.filename == "xl/worksheets/sheet1.xml" else src.read(item.filename))
    return out.getvalue()


def test_huge_xlsx_sheet_is_refused_quickly(server):
    """300,000 rows in a 200 KB file used to hold a server thread for about 19 s before the refusal."""
    import time

    for n_rows, message in ((300_000, "unpacks to more than 8 MB"), (30_000, f"the limit is {analyze.MAX_ROWS}")):
        data = _many_row_xlsx(n_rows)
        assert len(data) < 400_000
        t0 = time.perf_counter()
        status, _, body = call(server, "POST", "/api/analyze?filename=bomb.xlsx", data, {"Content-Type": "text/csv"})
        took = time.perf_counter() - t0
        assert status == 400 and message in json.loads(body)["error"], json.loads(body)["error"]
        assert took < 2.0, (n_rows, took)
    # blank rows do not count as animals, but a sheet is never read past MAX_SHEET_ROWS rows
    blanks = _xlsx_bytes([[None] * 5] * (analyze.MAX_SHEET_ROWS + 5), ["name", "mass_kg", "L1_mm", "L2_mm", "L3_mm"])
    with pytest.raises(analyze.ValidationError, match=f"more than {analyze.MAX_SHEET_ROWS} rows"):
        analyze.read_table(blanks, "blanks.xlsx")
    assert analyze.read_table(_many_row_xlsx(analyze.MAX_ROWS), "ok.xlsx").shape == (analyze.MAX_ROWS, 10)
    # an .xlsx whose parts unpack to more than the cap is refused before anything is parsed
    import io
    import zipfile

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (analyze.MAX_XLSX_UNPACKED_BYTES + 1))
    assert len(out.getvalue()) < 200_000
    with pytest.raises(analyze.ValidationError, match="unpacks to more than"):
        analyze.read_table(out.getvalue(), "zipbomb.xlsx")


def test_xlsx_is_recognised_without_its_file_name_and_blank_rows_are_skipped(server):
    table = pd.read_csv(WEB / "template.csv")
    rows = table.values.tolist()
    data = _xlsx_bytes(rows[:1] + [[None] * 5] + rows[1:], list(table.columns))      # a blank line inside
    for query in ("", "?filename=table.csv"):
        status, _, body = call(server, "POST", "/api/analyze" + query, data, {"Content-Type": "application/octet-stream"})
        answer = json.loads(body)
        assert status == 200, answer
        assert [r["name"] for r in answer["rows"]] == ["GMOH_3185", "LCAT_6848", "LTAR_1902"]
        assert [r["row"] for r in answer["rows"]] == [1, 3, 4]       # row numbers are the sheet's own lines
    status, _, body = call(server, "POST", "/api/analyze?filename=fake.xlsx", b"just some text", {"Content-Type": "text/csv"})
    error = json.loads(body)["error"]
    assert status == 400 and "not a valid .xlsx workbook" in error
    for internal in ("BadZipFile", "KeyError", "newline=", "Traceback"):
        assert internal not in error


def test_control_and_text_direction_characters_are_removed_from_names(server):
    status, data = post_json(server, {"rows": [
        {"name": "be\u0007ep\u202e gnp.exe", "mass_kg": 1, "L1_mm": 100, "L2_mm": 100, "L3_mm": 40},
        {"name": "\u202e\u0000", "mass_kg": 1, "L1_mm": 100, "L2_mm": 100, "L3_mm": 40},
        {"name": "Zoë 狐猴", "mass_kg": 1, "L1_mm": 100, "L2_mm": 100, "L3_mm": 40}]})
    assert status == 200
    assert [r["name"] for r in data["rows"]] == ["beep gnp.exe", "row 2", "Zoë 狐猴"]
    assert "\u202e" not in data["results_csv"] and "\u0007" not in data["results_csv"]


def test_xlsx_without_openpyxl_gives_a_clear_message(server, monkeypatch):
    data = _xlsx_bytes([["a", 1.0, 100, 100, 40]], ["name", "mass_kg", "L1_mm", "L2_mm", "L3_mm"])
    monkeypatch.setitem(sys.modules, "openpyxl", None)           # importing it now fails, as on a bare install
    status, _, body = call(server, "POST", "/api/analyze?filename=a.xlsx", data, {"Content-Type": "text/csv"})
    answer = json.loads(body)
    assert status == 400
    assert "openpyxl is not installed" in answer["error"] and "save the sheet as CSV" in answer["error"]


def test_optional_extras_are_declared():
    text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    section = text.split("[project.optional-dependencies]", 1)[1].split("\n[", 1)[0]
    assert 'video = ["imageio-ffmpeg"]' in section and 'excel = ["openpyxl"]' in section
    base = text.split("dependencies = ", 1)[1].split("\n", 1)[0]
    assert "openpyxl" not in base and "imageio" not in base       # optional, never required


def test_video_endpoint_serves_the_python_rendered_reference_video(server):
    files = app.prerendered()
    assert ".gif" in files                                       # run_all always writes the GIF
    status, headers, body = call(server, "GET", "/api/video?format=gif")
    assert status == 200 and headers["Content-Type"] == "image/gif" and body[:6] == b"GIF89a"
    assert body == files[".gif"].read_bytes()
    assert "attachment" in headers["Content-Disposition"] and headers["X-Content-Type-Options"] == "nosniff"
    status, headers, body = call(server, "GET", "/api/video")
    assert status == 200
    if ".mp4" in files:                                          # only with the optional extra "video"
        assert headers["Content-Type"] == "video/mp4" and body[4:8] == b"ftyp"
        assert call(server, "GET", "/api/video?format=mp4")[2] == body
    else:
        assert headers["Content-Type"] == "image/gif"
    data = json.loads(call(server, "GET", "/api/reference")[2])
    assert data["video"] == sorted(s[1:] for s in files)
    for bad in ("/api/video?format=avi", "/api/video?c=0.9", "/api/video?c=x"):
        status, headers, body = call(server, "GET", bad)
        assert status == 400 and headers["Content-Type"].startswith("application/json")


def _gif_frames(data):
    import io

    from PIL import Image

    with Image.open(io.BytesIO(data)) as im:
        return im.n_frames, im.size


def test_video_endpoint_renders_other_crouch_fractions_in_memory(server, monkeypatch):
    monkeypatch.setattr(app, "prerendered", lambda: pytest.fail("a file was used for a non-default c"))
    status, headers, body = call(server, "GET", "/api/video?c=0.35")
    assert status == 200 and headers["Content-Type"] == "image/gif"
    frames, size = _gif_frames(body)
    assert frames == simvideo.build_scene(0.35)["timeline"]["n_frames"] and size[0] == 1280


def test_video_endpoint_without_files_falls_back_to_a_gif(server, monkeypatch):
    monkeypatch.setattr(app, "prerendered", dict)
    monkeypatch.setattr(app, "_gif", lambda c, user_row=None: b"GIF89a-stub")
    status, headers, body = call(server, "GET", "/api/video")
    assert status == 200 and headers["Content-Type"] == "image/gif" and body == b"GIF89a-stub"
    status, _, body = call(server, "GET", "/api/video?format=mp4")
    assert status == 404 and "format=gif" in json.loads(body)["error"]


def test_video_of_an_uploaded_row_is_a_gif_made_in_memory(server):
    status, headers, body = call(server, "POST", "/api/video?frames_row=3", analyze.template_csv().encode(),
                                 {"Content-Type": "text/csv"})
    assert status == 200 and headers["Content-Type"] == "image/gif"
    assert 'filename="leap_row3_c0.40.gif"' in headers["Content-Disposition"]
    row = analyze.analyze_source(analyze.template_csv())["rows"][2]
    frames, _ = _gif_frames(body)
    assert frames == simvideo.build_scene(user_row=row)["timeline"]["n_frames"]
    assert body == simvideo.gif_bytes(user_row=row)              # the same frames the command line would draw
    status, headers, body = call(server, "POST", "/api/video", b"name,mass_kg\nx,1\n", {"Content-Type": "text/csv"})
    assert status == 400 and headers["Content-Type"].startswith("application/json")
    assert call(server, "POST", "/api/video?frames_row=9", analyze.template_csv().encode(),
                {"Content-Type": "text/csv"})[0] == 400
    big = b"name,mass_kg,leg_length_mm\n" + b"a,1,300\n" * 400_000
    assert call(server, "POST", "/api/video", big, {"Content-Type": "text/csv"})[0] == 413


PAGE_PARAMS = ("t", "autoplay", "demo", "view", "theme", "row")


def test_screenshot_parameters_are_read_by_the_page_and_documented():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    guide = (REPO / "EXTRA_ADDITIONS.md").read_text(encoding="utf-8")
    for name in PAGE_PARAMS:
        assert f'params.get("{name}")' in js, name
        assert f"`{name}=" in guide, name
    for value in ("template", "closeup", "models", "versus", "light", "dark"):
        assert f'"{value}"' in js and value in guide, value


def test_page_has_the_player_controls_and_they_are_labelled():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    for control in ("play", "restart", "step-back", "step-forward", "scrub", "record", "theme", "file", "crouch",
                    "download"):
        assert re.search(rf'id="{control}"', html), control
    for value in ("0.1", "0.25", "1"):
        assert f'name="speed" value="{value}"' in html
    for value in ("closeup", "models", "versus"):
        assert f'name="view" value="{value}"' in html
    # every input has a label: wrapped in <label>, or pointed at with for=, or aria-label
    for tag in re.findall(r"<input\b[^>]*>", html):
        ident = re.search(r'id="([^"]+)"', tag)
        labelled = "aria-label" in tag or (ident and f'for="{ident.group(1)}"' in html)
        wrapped = re.search(r"<label\b[^>]*>(?:(?!</label>).)*" + re.escape(tag), html, re.S)
        assert labelled or wrapped, tag
    for button in re.findall(r"<button\b[^>]*>(.*?)</button>", html, re.S):
        assert re.sub(r"<[^>]+>", "", button).strip(), "a button without text"
    for hint in ("Space", "Home"):
        assert hint in html                                      # the keyboard shortcuts are written on the page


def test_page_script_records_the_canvas_only_when_the_browser_can():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    for needle in ("MediaRecorder", "captureStream", "isTypeSupported", "/api/video", "prefers-reduced-motion",
                   "devicePixelRatio", "drawing.pack", "drawing.palette"):
        assert needle in js, needle
    assert "a.points" not in js and "P.hip" not in js            # the old stick figure is gone


def test_page_script_parses():
    import shutil

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed; the script is still checked in a browser by hand")
    done = subprocess.run([node, "--check", str(WEB / "app.js")], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_readme_no_longer_says_the_page_draws_a_stick_figure():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "still draws the earlier stick figure" not in readme
    section = readme.split("## Simulator", 1)[1].split("## How to run", 1)[0]
    for phrase in ("Record video", "leapsim[excel]", "leapsim[video]", ".xlsx"):
        assert phrase in section, phrase


def _page_function(name):
    """Source text of one top-level function of the page script (two-space indent inside the wrapper)."""
    js = (WEB / "app.js").read_text(encoding="utf-8")
    found = re.search(rf"^  function {name}\(.*?^  }}$", js, re.S | re.M)
    assert found, name
    return found.group(0)


def _run_node(script):
    import shutil

    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed; the page is still checked in a browser by hand")
    done = subprocess.run([node, "-e", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_page_joins_name_tags_only_for_equal_leaps_not_for_equal_pixels():
    """At t = 0 all three models stand on the same pixels; that is not an equality of leaps."""
    source = _page_function("tagGroups")
    assert "same_leap" in source and "left" not in source and "top" not in source    # numbers decide, not pixels
    scene = simvideo.build_scene(user_row=analyze.analyze_source(
        (WEB / "template.csv").read_text(encoding="utf-8"))["rows"][0], n_frames=4)
    # every animal on exactly the same pixels, as before push-off
    actors = [dict(left=10, right=50, top=80, a=dict(who=a["who"], model=a["model"], same_leap=a["same_leap"]))
              for a in scene["actors"]]
    out = _run_node(source + f"""
      var actors = {json.dumps(actors)};
      var label = function (k) {{ return k; }};
      var ref = tagGroups(actors.filter(function (P) {{ return P.a.who === "reference"; }}).reverse(), label);
      var user = tagGroups(actors.filter(function (P) {{ return P.a.who === "user"; }}).reverse(), label);
      console.log(JSON.stringify({{ ref: ref.map(function (g) {{ return g.text; }}),
                                   user: user.map(function (g) {{ return g.text; }}) }}));
    """)
    assert sorted(out["ref"]) == ["A", "B", "max_estimate"]               # three different leaps: three tags
    assert not any("=" in text for text in out["ref"])
    same = {a["model"]: a["same_leap"] for a in scene["actors"] if a["who"] == "user"}
    assert same["A"] == ["B"]                                             # the anchor animal: A and B coincide
    assert sorted(out["user"]) == ["B = A", "max_estimate"]


def test_page_shortens_a_lane_title_that_does_not_fit():
    out = _run_node(_page_function("fitTitle") + """
      var ctx = { measureText: function (t) { return { width: 7 * t.length }; } };
      var long = "Reference lemur (ring-tailed lemur LCAT_6848): one animal, three models";
      console.log(JSON.stringify([fitTitle(ctx, [long, "Reference lemur: three models"], 900),
                                  fitTitle(ctx, [long, "Reference lemur: three models"], 300),
                                  fitTitle(ctx, [long, "Reference lemur: three models"], 150)]));
    """)
    assert out[0].endswith("three models") and "LCAT_6848" in out[0]
    assert out[1] == "Reference lemur: three models"
    assert out[2].endswith(" ...") and 7 * len(out[2]) <= 150             # cut at a word, never mid-word
    js = (WEB / "app.js").read_text(encoding="utf-8")
    assert js.count("titleShort:") >= 5 and "fitTitle(ctx, [lane.title, lane.titleShort]" in js


def test_explanation_list_flows_in_columns_without_row_gaps():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    rule = re.search(r"\.explain ol \{([^}]*)\}", css).group(1)
    assert "column-count: 2" in rule and "grid" not in rule
    assert "break-inside: avoid" in css
