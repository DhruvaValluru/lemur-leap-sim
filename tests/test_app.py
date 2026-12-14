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

from leapsim import analyze, app, reference, run_all, takeoff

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
    assert [a["model"] for a in scene["actors"]] == ["A", "B", "force_limited"]
    assert {a["who"] for a in scene["actors"]} == {"reference"}
    animal = data["reference"]["animal"]
    for a in scene["actors"]:
        assert a["range_m"] == pytest.approx(expected["models"][a["model"]]["max_range_m"], rel=1e-12)
        # last frame: the hip has landed exactly at the range (x = 0 is the hip at take-off)
        assert a["points"]["hip"][-1][0] == pytest.approx(a["range_m"], abs=1e-4)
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
        (who, m) for who in ("reference", "user") for m in ("A", "B", "force_limited")]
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
        assert "stick diagram" in text and "not an anatomical crouch" in text
        assert "not the animal's maximum force" in text
    assert "not a maximum" in data["model_labels"]["force_limited"]


def test_undrawable_row_is_not_animated(server):
    status, data = post_json(server, {"c": 0.37, "rows": [
        {"name": "longthigh", "mass_kg": 4.78, "L1_mm": 248.5, "L2_mm": 90.2, "L3_mm": 25.0}]})
    assert status == 200 and data["rows"][0]["drawable"] is False
    assert data["scene"]["user_row"] is None
    status, data = post_json(server, {"c": 0.37, "frames_row": 1, "rows": [
        {"name": "longthigh", "mass_kg": 4.78, "L1_mm": 248.5, "L2_mm": 90.2, "L3_mm": 25.0}]})
    assert status == 400 and "cannot be animated" in data["error"]


def test_page_script_queues_requests_and_keeps_the_last_good_source():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    assert "state.busy" not in js                    # a request in flight no longer drops the next one
    assert "state.queue" in js
