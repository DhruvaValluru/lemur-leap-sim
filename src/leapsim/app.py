"""Local web page for the leap simulator (SPEC M8). Start with: python -m leapsim.app

Uses only the Python standard library for the server. It listens on 127.0.0.1 only and
loads nothing from the internet. The browser draws; every number and every joint position is
computed here by leapsim.analyze, leapsim.reference and leapsim.simvideo.build_scene (which
call leapsim.takeoff and leapsim.flight). There is no physics in the JavaScript.

Endpoints
  GET  /               the page (web/index.html)
  GET  /static/<name>  a file of the web/ folder (flat list, looked up by exact name)
  GET  /api/reference  ?c=0.40 -> reference lemur numbers (with "max_estimate", the energy-budget
                       estimate of its maximum leap: central, low, high, flags), frames, notes,
                       and "maxleap" (explanation, validation, rule of the range)
  GET  /api/template   example CSV (the measured animals, built from results/segment_lengths.csv)
  POST /api/analyze    CSV or .xlsx bytes (?c=&filename=&frames_row=) or JSON {"csv" | "rows", "c",
                       "filename", "frames_row"} -> results, drawing for one row, results CSV
  GET  /api/inputs     ?c=0.40 -> what Models A and B were built from (leapsim.bones): per measured
                       animal the leg segments, mass, the two landmark rounds, a to-scale leg
                       diagram, the chain of numbers each model uses, and the picture captions with
                       their citation; the blocked animals with their reason
  GET  /api/bones/<animal>/<kind>   one of the committed overlay PNGs of results/landmark_review/
                       (kind = skeleton | leg), served as it is. The two words are looked up in a
                       fixed list (bones.bone_files); nothing from the request becomes a path
  GET  /api/video      the Python-rendered comparison video of the reference lemur: the files
                       results/leap_simulator.mp4 / .gif when they exist (?format=gif asks for the
                       GIF); with ?c= other than the default, or without those files, a GIF made
                       in memory
  POST /api/video      same body as /api/analyze -> a GIF (made in memory) of the chosen row
                       beside the reference lemur

The drawing: every actor of a scene carries "drawing" = simvideo.actor_drawing(actor), the packed
polygon list of leapsim.lemur (the same list the GIF and the MP4 paint) with the colour of every
role for the light and the dark theme. The page paints that list and nothing else.

Safety: request bodies over MAX_BODY_BYTES are refused (413); uploads are never written to
disk; no shell is called; errors are JSON without a traceback; user text is returned as JSON
data and the page inserts it with textContent only. A request that carries an Origin header
other than this server's own address is refused (403), so another web page open in the browser
cannot make this server work. Videos are rendered one at a time: a request that arrives while
one is being drawn gets 429 instead of queueing, and the last few GIFs are kept in memory.
Units in the JSON: m, kg, s, m/s, rad (degrees where the name ends in _deg).
"""

import argparse
import importlib.util
import json
import math
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from leapsim import analyze, bonecompare, bones, experiments, lemur, maxleap, reference, simvideo, takeoff

HOST = "127.0.0.1"           # never anything else
DEFAULT_PORT = 8765
MAX_BODY_BYTES = 2 * 1024 * 1024
DRAIN_BYTES = 16 * 1024 * 1024   # an oversize body is read and thrown away up to here, so the 413 arrives
SOCKET_TIMEOUT_S = 20
C_RANGE = (0.30, 0.50)       # the page's crouch slider; the API accepts the same range
SCENE_FRAMES = 121           # entries of each clip-position -> time table sent to the page
SCENE_POINTS = ("hip", "knee", "ankle", "toe")   # joint tracks kept in the answer (for checking; the page paints "drawing")
GIF_CACHE_SIZE = 3           # in-memory GIFs kept, newest first
RETRY_AFTER_S = 5            # sent with a 429
SCENE_DIGITS = 5             # coordinates rounded to 0.01 mm to keep the JSON small
WEB_DIR = Path(__file__).resolve().parent / "web"
VIDEO_TYPES = {".mp4": "video/mp4", ".gif": "image/gif"}
BONES_PREFIX = "/api/bones/"
IMAGE_CACHE = "private, max-age=3600"   # the overlay PNGs are committed files; the browser may keep them an hour
# lighter versions of simvideo.MODEL_COLOURS for lines and marks on the dark canvas (colour only)
MODEL_COLOURS_DARK = {reference.MAX_ESTIMATE: "#f0a3cf", reference.FORCE_LIMITED: "#35c9a0", "B": "#56b4e9",
                      "A": "#f28e4b"}
_RENDER_LOCK = threading.Lock()   # matplotlib draws one video at a time
_GIF_CACHE = {}                   # key -> GIF bytes (insertion order = age)
_GIF_CACHE_LOCK = threading.Lock()
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class ApiError(Exception):
    """A request that is refused: HTTP status plus the JSON body to send."""

    def __init__(self, status, message, problems=None, headers=None):
        super().__init__(message)
        self.status = status
        self.headers = headers or {}
        self.body = {"error": message,
                     "problems": problems or [{"row": None, "column": None, "message": message}]}


def static_files():
    """{name: path} of the files directly inside web/ that may be served. No sub-folders."""
    return {p.name: p for p in sorted(WEB_DIR.iterdir())
            if p.is_file() and p.suffix in CONTENT_TYPES and not p.name.startswith(".")}


def parse_c(value):
    """The crouch fraction from a request, inside C_RANGE; default takeoff.C_CROUCH."""
    if value is None or value == "":
        return takeoff.C_CROUCH
    try:
        c = float(value)
    except (TypeError, ValueError):
        c = math.nan
    if isinstance(value, bool) or not math.isfinite(c) or not C_RANGE[0] <= c <= C_RANGE[1]:
        msg = f"column c: the crouch fraction must be a number from {C_RANGE[0]:.2f} to {C_RANGE[1]:.2f}"
        raise ApiError(400, msg, [{"row": None, "column": "c", "message": msg}])
    return c


def scene_payload(c, user_row=None):
    """simvideo.build_scene as rounded JSON-able data for the canvas (positions in m, times in s).

    Each actor carries "drawing" (simvideo.actor_drawing: packed polygons + palettes) and
    "points", the leg joints (SCENE_POINTS) at "times". The scene carries "timeline"
    (simvideo.clip_timeline of all actors) with "times", the simulation time at SCENE_FRAMES
    evenly spaced clip fractions, and "timelines" (simvideo.view_timelines), one per view of
    the page, each with its own "times" table, so the page maps clip position to time by
    table lookup only.
    """
    scene = simvideo.build_scene(c=c, user_row=user_row, n_frames=SCENE_FRAMES)

    def rnd(x):
        return round(float(x), SCENE_DIGITS)

    actors = []
    for a in scene["actors"]:
        b = {k: v for k, v in a.items() if k != "points"}
        if a["who"] == "user":
            b["name"] = str(user_row["name"])      # the raw text; the page shows it with textContent
        b["points"] = {name: [[rnd(x), rnd(y)] for x, y in a["points"][name]] for name in SCENE_POINTS}
        b["drawing"] = simvideo.actor_drawing(a)
        actors.append(b)
    timelines = {
        name: dict(tl, times=[rnd(simvideo.clip_time(tl, i / (SCENE_FRAMES - 1))) for i in range(SCENE_FRAMES)])
        for name, tl in scene["timelines"].items()}
    return dict(c=scene["c"], times=[rnd(t) for t in scene["times"]], t_max=scene["t_max"], actors=actors,
                timeline=scene["timeline"], timelines=timelines,
                settle_note=lemur.SETTLE_NOTE, line_per_L=lemur.LINE_PER_L,
                line_px_range=[lemur.LINE_MIN_PX, lemur.LINE_MAX_PX],
                caption=scene["caption"], user_row=None if user_row is None else user_row["row"])


def prerendered():
    """{suffix: path} of the reference video files that run_all wrote and that exist here."""
    found = {}
    for suffix, name in ((".mp4", simvideo.MP4_NAME), (".gif", simvideo.GIF_NAME)):
        path = simvideo.RESULTS_DIR / name
        if path.is_file():
            found[suffix] = path
    return found


def limits():
    return dict(c_min=C_RANGE[0], c_max=C_RANGE[1], c_default=takeoff.C_CROUCH, max_rows=analyze.MAX_ROWS,
                max_body_bytes=MAX_BODY_BYTES, segment_range_mm=list(analyze.SEGMENT_RANGE_MM),
                muscle_fraction_range=list(maxleap.MUSCLE_FRACTION_RANGE), taxon_groups=list(maxleap.GROUPS),
                mass_range_kg=list(analyze.MASS_RANGE_KG),
                xlsx=importlib.util.find_spec("openpyxl") is not None)   # the page offers .xlsx only if True


def reference_payload(c):
    """Body of GET /api/reference."""
    k_anchor, m_anchor = reference.anchor(c)
    return dict(c=c, reference=reference.reference_leap(c), scene=scene_payload(c),
                notes=analyze.honesty_notes(c), k_anchor=k_anchor, m_anchor_kg=m_anchor,
                k_peak_limit=experiments.K_PEAK_LIMIT,
                model_keys=list(reference.MODEL_KEYS), model_labels=dict(reference.MODEL_LABELS),
                main_model=reference.MAX_ESTIMATE, maxleap=maxleap_payload(c),
                same_muscle=bonecompare.page_payload(c),
                model_short=dict(simvideo.SHORT), model_colours=dict(simvideo.MODEL_COLOURS),
                model_colours_dark=dict(MODEL_COLOURS_DARK), limits=limits(),
                video=sorted(suffix[1:] for suffix in prerendered()))


def maxleap_payload(c):
    """What the headline of the page says about the maximum estimate, apart from the numbers of
    each animal (those travel with the animal as "max_estimate"): the one-line explanation, the
    validation, the rule for the range and where the published inputs are."""
    info = maxleap.summary(c)
    return dict(
        title="Estimated maximum leap", label=info["label"], short=info["short"],
        explanation="Energy budget: body mass x the share of it that is leaping muscle x the most work a kg of "
                    "muscle can do, all spent on one standing leap.",
        note=info["note"], elastic=info["elastic"], rule=info["rule"], file=info["file"],
        validation_line=info["validation_line"], lab_line=info["lab_line"],
        validation=[dict(test=v["test"], ran=v["ran"], sentence=v["sentence"], error_pct=v["error_pct"],
                         inside_low_high=v["inside_low_high"]) for v in info["validation"]],
        report="results/" + maxleap.MD_NAME, n_published_rows=info["n_published_rows"])


def _rows_to_frame(rows):
    """JSON rows ([{column: value}, ...]) as a DataFrame of text cells."""
    import pandas as pd

    if not isinstance(rows, list) or not rows:
        raise ApiError(400, "rows must be a non-empty list of objects")
    if len(rows) > analyze.MAX_ROWS:
        raise ApiError(400, f"{len(rows)} rows were sent; the limit is {analyze.MAX_ROWS}")
    columns, clean = [], []
    for n, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ApiError(400, f"row {n}: must be an object of column names and values")
        line = {}
        for key, value in row.items():
            if isinstance(value, (dict, list)):
                msg = f"row {n}, column {str(key)[:40]}: must be text or a number"
                raise ApiError(400, msg, [{"row": n, "column": str(key)[:40], "message": msg}])
            key = str(key)
            if key not in columns:
                columns.append(key)
            line[key] = "" if value is None else str(value)
        clean.append(line)
    return pd.DataFrame([[line.get(col, "") for col in columns] for line in clean], columns=columns, dtype=str)


def _analysis(body, content_type, query):
    """(result, c, chosen row or None) for the body of a POST. Raises ApiError (400) for bad input."""
    c, filename, frames_row = query.get("c"), query.get("filename"), query.get("frames_row")
    try:
        if content_type.split(";")[0].strip().lower() == "application/json":
            try:
                req = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, ValueError, RecursionError):
                raise ApiError(400, "the request body is not valid JSON") from None
            if not isinstance(req, dict):
                raise ApiError(400, "the JSON body must be an object with \"csv\" or \"rows\"")
            c, frames_row = req.get("c", c), req.get("frames_row", frames_row)
            c = parse_c(c)
            if "rows" in req:
                result = analyze.analyze_table(_rows_to_frame(req["rows"]), c)
            elif isinstance(req.get("csv"), str):
                name = req.get("filename", filename)
                result = analyze.analyze_source(req["csv"], c, name if isinstance(name, str) else None)
            else:
                raise ApiError(400, "the JSON body needs \"csv\" (text) or \"rows\" (a list)")
        else:
            c = parse_c(c)
            result = analyze.analyze_source(bytes(body), c, filename)
    except analyze.ValidationError as exc:
        raise ApiError(400, str(exc), exc.problems) from None

    drawable = [r for r in result["rows"] if r["drawable"]]
    chosen = None
    if frames_row not in (None, ""):
        try:
            wanted = int(frames_row)
        except (TypeError, ValueError, OverflowError):
            raise ApiError(400, "frames_row must be a row number") from None
        chosen = next((r for r in drawable if r["row"] == wanted), None)
        if chosen is None:
            raise ApiError(400, f"row {wanted} cannot be animated (no such row, or its leg cannot be drawn)")
    elif drawable:
        chosen = drawable[0]
    return result, c, chosen


def analyze_payload(body, content_type, query):
    """Body of POST /api/analyze. Raises ApiError (400) for anything wrong with the input."""
    result, c, chosen = _analysis(body, content_type, query)
    result["scene"] = scene_payload(c, chosen)
    result["results_csv"] = analyze.results_csv(result)
    # the maximum-estimate columns, line for line beside results_csv (the page pastes them together)
    result["max_columns_csv"] = analyze.max_columns_csv(result)
    # the chosen animal keeps its whole estimate (flags, checks); the other table lines carry the few
    # numbers a line shows, so that 200 animals stay inside the size budget of one answer
    result["rows"] = [r if (chosen is not None and r["row"] == chosen["row"]) else
                      dict(r, max_estimate=maxleap.compact(r["max_estimate"])) for r in result["rows"]]
    result["limits"] = limits()
    # same muscle, different bones: the measured animals and the paragraph at this c. A very long table
    # keeps the numbers of its first rows and of the chosen one only (the size budget of one answer).
    result["same_muscle"] = bonecompare.page_update(c)
    n = len(result["rows"])
    if n > bonecompare.WIRE_ALL_ROWS:
        keep = bonecompare.WIRE_FIRST_ROWS
        result["rows"] = [r if (i < keep or (chosen is not None and r["row"] == chosen["row"])) else
                          {k: v for k, v in r.items() if k != "same_muscle"} for i, r in enumerate(result["rows"])]
        result["same_muscle"]["rows_note"] = (
            f"Your table has {n} animals. To keep the answer small, this section shows the first {keep} of them "
            "and the one being played.")
    return result


def _gif(c, user_row=None):
    """GIF bytes for (c, row): from the small cache, or rendered now. One render at a time;
    a request that finds the renderer busy is refused with 429 instead of waiting in a queue."""
    key = (round(float(c), 6),) + (() if user_row is None else tuple(
        (str(user_row["name"]),) + tuple(float(user_row[k]) for k in ("mass_kg", "L1_m", "L2_m", "L3_m"))))
    with _GIF_CACHE_LOCK:
        if key in _GIF_CACHE:
            _GIF_CACHE[key] = _GIF_CACHE.pop(key)      # newest again
            return _GIF_CACHE[key]
    if not _RENDER_LOCK.acquire(blocking=False):
        raise ApiError(429, "a video is being drawn right now; try again in a few seconds",
                       headers={"Retry-After": str(RETRY_AFTER_S)})
    try:
        data = simvideo.gif_bytes(c=c, user_row=user_row)
    finally:
        _RENDER_LOCK.release()
    with _GIF_CACHE_LOCK:
        _GIF_CACHE[key] = data
        while len(_GIF_CACHE) > GIF_CACHE_SIZE:
            _GIF_CACHE.pop(next(iter(_GIF_CACHE)))
    return data


def reference_video(query):
    """(bytes, content type, file name) for GET /api/video.

    The files run_all wrote are served as they are when the request is for the default crouch
    fraction (the .mp4 first, unless ?format=gif). Otherwise a GIF is rendered in memory.
    """
    c = parse_c(query.get("c"))
    wanted = (query.get("format") or "").lower()
    if wanted not in ("", "mp4", "gif"):
        raise ApiError(400, "format must be mp4 or gif")
    files = prerendered() if c == takeoff.C_CROUCH else {}
    for suffix in ((".gif",) if wanted == "gif" else (".mp4", ".gif")):
        if suffix in files:
            return files[suffix].read_bytes(), VIDEO_TYPES[suffix], files[suffix].name
    if wanted == "mp4":
        raise ApiError(404, "no .mp4 has been rendered here (python -m leapsim.run_all with the optional "
                            "extra \"video\" writes it); ask for format=gif")
    return _gif(c), VIDEO_TYPES[".gif"], f"leap_simulator_c{c:.2f}.gif"


def row_video(body, content_type, query):
    """(bytes, content type, file name) for POST /api/video: a GIF of the chosen row beside the reference."""
    _, c, chosen = _analysis(body, content_type, query)
    if chosen is None:
        raise ApiError(400, "no row to animate")
    return _gif(c, chosen), VIDEO_TYPES[".gif"], f"leap_row{chosen['row']}_c{c:.2f}.gif"


class Handler(BaseHTTPRequestHandler):
    server_version = "leapsim"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = SOCKET_TIMEOUT_S

    def log_message(self, format, *args):   # noqa: A002  (quiet: nothing about requests is stored or printed)
        pass

    # --- replies -------------------------------------------------------------------------
    def _send(self, status, body, content_type, close=False, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        headers = dict(SECURITY_HEADERS)
        headers.update(extra or {})          # a reply may replace one of them (the images: Cache-Control)
        for name, value in headers.items():
            self.send_header(name, value)
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, payload, close=False, extra=None):
        body = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", close, extra)

    def _error(self, status, message, close=False):
        self._json(status, ApiError(status, message).body, close)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by http.server itself (unknown method, bad request line, over-long
        address) are answered like every other error: JSON, with the security headers."""
        try:
            phrase = HTTPStatus(code).phrase.lower()
        except ValueError:
            phrase = "request refused"
        try:
            self._error(code, phrase, close=True)
        except OSError:
            self.close_connection = True

    def _host_ok(self):
        """Only requests addressed to this machine by its loopback name are answered."""
        host = (self.headers.get("Host") or "").strip().lower()
        port = self.server.server_address[1]
        return host in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _origin_ok(self):
        """A browser names the page a request comes from in Origin. Only this server's own page
        may ask; tools that send no Origin (curl, the tests) are not browsers and are allowed."""
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        port = self.server.server_address[1]
        return origin.strip().lower() in {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}

    def _guarded(self, work):
        try:
            if not self._host_ok():
                return self._error(403, "this server only answers requests for 127.0.0.1", close=True)
            if not self._origin_ok():
                return self._error(403, "this server only answers its own page", close=True)
            work()
        except ApiError as exc:
            self._json(exc.status, exc.body, close=exc.status == 429, extra=exc.headers)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception as exc:   # never a traceback to the browser; the terminal gets the reason
            detail = str(exc).replace("\n", " ")[:300]
            print(f"leapsim.app: internal error ({type(exc).__name__}: {detail})", file=sys.stderr)
            try:
                self._error(500, "internal error; see the terminal that runs leapsim.app", close=True)
            except OSError:
                self.close_connection = True

    # --- GET -----------------------------------------------------------------------------
    def do_GET(self):   # noqa: N802
        self._guarded(self._get)

    do_HEAD = do_GET    # noqa: N815

    def _get(self):
        url = urlsplit(self.path)
        query = {k: v[-1] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
        path = url.path
        if path in ("/", "/index.html"):
            return self._static("index.html")
        if path.startswith("/static/"):
            return self._static(path[len("/static/"):])
        if path == "/api/reference":
            return self._json(200, reference_payload(parse_c(query.get("c"))))
        if path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")    # no icon; an empty answer, not an error
        if path == "/api/template":
            return self._send(200, analyze.template_csv().encode("utf-8"), CONTENT_TYPES[".csv"],
                              extra={"Content-Disposition": 'attachment; filename="leap_template.csv"'})
        if path == "/api/inputs":
            return self._json(200, bones.inputs_payload(parse_c(query.get("c"))))
        if path.startswith(BONES_PREFIX):
            return self._bone_image(path[len(BONES_PREFIX):])
        if path == "/api/video":
            body, kind, name = reference_video(query)
            return self._send(200, body, kind, extra={"Content-Disposition": f'attachment; filename="{name}"'})
        self._error(404, "not found")

    def _bone_image(self, rest):
        # exact lookup of (animal, kind) in the list of committed overlay files: "..", "/", encoded
        # forms and every other name never match, and no request text is joined to a folder
        words = rest.split("/")
        found = bones.image_bytes(words[0], words[1]) if len(words) == 2 else None
        if found is None:
            return self._error(404, "not found")
        data, etag = found
        extra = {"Cache-Control": IMAGE_CACHE, "ETag": etag}
        if self.headers.get("If-None-Match") == etag:
            return self._send(304, b"", "image/png", extra=extra)
        self._send(200, data, "image/png", extra=extra)

    def _static(self, name):
        # exact-name lookup in the list of files inside web/: "..", "/" and encoded forms never match
        path = static_files().get(name)
        if path is None:
            return self._error(404, "not found")
        self._send(200, path.read_bytes(), CONTENT_TYPES[path.suffix])

    # --- POST ----------------------------------------------------------------------------
    def do_POST(self):   # noqa: N802
        self._guarded(self._post)

    def _post(self):
        url = urlsplit(self.path)
        if url.path not in ("/api/analyze", "/api/video"):
            return self._error(404, "not found", close=True)
        raw = self.headers.get("Content-Length")
        raw = "" if raw is None else raw.strip()
        if not (raw.isascii() and raw.isdigit()):
            return self._error(411, "Content-Length is required, as a whole number of bytes", close=True)
        length = int(raw)
        if length > MAX_BODY_BYTES:
            remaining = min(length, DRAIN_BYTES)
            while remaining > 0:
                chunk = self.rfile.read(min(65536, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
            return self._error(
                413, f"the upload is larger than the limit of {MAX_BODY_BYTES // (1024 * 1024)} MB", close=True)
        body = self.rfile.read(length)
        if len(body) != length:
            return self._error(400, "the request body was cut short", close=True)
        query = {k: v[-1] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
        content_type = self.headers.get("Content-Type") or ""
        if url.path == "/api/video":
            data, kind, name = row_video(body, content_type, query)
            return self._send(200, data, kind, extra={"Content-Disposition": f'attachment; filename="{name}"'})
        self._json(200, analyze_payload(body, content_type, query))

    def _refuse(self):
        self._guarded(lambda: self._error(405, "method not allowed", close=True))

    do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refuse   # noqa: N815


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(port=DEFAULT_PORT):
    """A server bound to 127.0.0.1:port (0 = any free port). Call serve_forever() on it."""
    return Server((HOST, int(port)), Handler)


def main(argv=None):
    """Command line: python -m leapsim.app [--port N] [--no-browser]"""
    parser = argparse.ArgumentParser(
        prog="python -m leapsim.app",
        description="Local page for the leap simulator. Listens on 127.0.0.1 only; nothing is uploaded anywhere.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help="port on 127.0.0.1 (default %(default)s; 0 picks a free one)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = parser.parse_args(argv)
    try:
        server = make_server(args.port)
    except OSError as exc:
        print(f"ERROR: cannot listen on {HOST}:{args.port} ({exc.strerror or exc}); try --port 0", file=sys.stderr)
        return 1
    url = f"http://{HOST}:{server.server_address[1]}/"
    print(f"leapsim.app: serving {url}  (this computer only; press Ctrl+C to stop)", flush=True)
    if not args.no_browser:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
