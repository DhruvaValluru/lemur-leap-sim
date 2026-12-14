"""Local web page for the leap simulator (SPEC M8). Start with: python -m leapsim.app

Uses only the Python standard library for the server. It listens on 127.0.0.1 only and
loads nothing from the internet. The browser draws; every number and every joint position is
computed here by leapsim.analyze, leapsim.reference and leapsim.simvideo.build_scene (which
call leapsim.takeoff and leapsim.flight). There is no physics in the JavaScript.

Endpoints
  GET  /               the page (web/index.html)
  GET  /static/<name>  a file of the web/ folder (flat list, looked up by exact name)
  GET  /api/reference  ?c=0.40 -> reference lemur numbers, frames, notes
  GET  /api/template   example CSV (the measured animals, built from results/segment_lengths.csv)
  POST /api/analyze    CSV bytes (?c=&filename=&frames_row=) or JSON {"csv" | "rows", "c",
                       "filename", "frames_row"} -> results, frames for one row, results CSV

Safety: request bodies over MAX_BODY_BYTES are refused (413); uploads are never written to
disk; no shell is called; errors are JSON without a traceback; user text is returned as JSON
data and the page inserts it with textContent only.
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

from leapsim import analyze, reference, simvideo, takeoff

HOST = "127.0.0.1"           # never anything else
DEFAULT_PORT = 8765
MAX_BODY_BYTES = 2 * 1024 * 1024
DRAIN_BYTES = 16 * 1024 * 1024   # an oversize body is read and thrown away up to here, so the 413 arrives
SOCKET_TIMEOUT_S = 20
C_RANGE = (0.30, 0.50)       # the page's crouch slider; the API accepts the same range
SCENE_FRAMES = 121           # frames sent to the page for one animation
SCENE_DIGITS = 5             # coordinates rounded to 0.01 mm to keep the JSON small
WEB_DIR = Path(__file__).resolve().parent / "web"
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

    def __init__(self, status, message, problems=None):
        super().__init__(message)
        self.status = status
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
    """simvideo.build_scene as rounded JSON-able data for the canvas (positions in m, times in s)."""
    scene = simvideo.build_scene(c=c, user_row=user_row, n_frames=SCENE_FRAMES)

    def rnd(x):
        return round(float(x), SCENE_DIGITS)

    actors = []
    for a in scene["actors"]:
        b = {k: v for k, v in a.items() if k != "points"}
        if a["who"] == "user":
            b["name"] = str(user_row["name"])      # the raw text; the page shows it with textContent
        b["points"] = {name: [[rnd(x), rnd(y)] for x, y in pts] for name, pts in a["points"].items()}
        actors.append(b)
    return dict(c=scene["c"], times=[rnd(t) for t in scene["times"]], t_max=scene["t_max"], actors=actors,
                caption=scene["caption"], user_row=None if user_row is None else user_row["row"])


def limits():
    return dict(c_min=C_RANGE[0], c_max=C_RANGE[1], c_default=takeoff.C_CROUCH, max_rows=analyze.MAX_ROWS,
                max_body_bytes=MAX_BODY_BYTES, segment_range_mm=list(analyze.SEGMENT_RANGE_MM),
                mass_range_kg=list(analyze.MASS_RANGE_KG),
                xlsx=importlib.util.find_spec("openpyxl") is not None)   # the page offers .xlsx only if True


def reference_payload(c):
    """Body of GET /api/reference."""
    k_anchor, m_anchor = reference.anchor(c)
    return dict(c=c, reference=reference.reference_leap(c), scene=scene_payload(c),
                notes=analyze.honesty_notes(c), k_anchor=k_anchor, m_anchor_kg=m_anchor,
                model_keys=list(reference.MODEL_KEYS), model_labels=dict(reference.MODEL_LABELS),
                model_short=dict(simvideo.SHORT), model_colours=dict(simvideo.MODEL_COLOURS), limits=limits())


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


def analyze_payload(body, content_type, query):
    """Body of POST /api/analyze. Raises ApiError (400) for anything wrong with the input."""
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
    result["scene"] = scene_payload(c, chosen)
    result["results_csv"] = analyze.results_csv(result)
    result["limits"] = limits()
    return result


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
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        if close:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, payload, close=False):
        body = json.dumps(payload, allow_nan=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", close)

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

    def _guarded(self, work):
        try:
            if not self._host_ok():
                return self._error(403, "this server only answers requests for 127.0.0.1", close=True)
            work()
        except ApiError as exc:
            self._json(exc.status, exc.body)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception as exc:   # never a traceback to the browser
            print(f"leapsim.app: internal error ({type(exc).__name__})", file=sys.stderr)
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
        self._error(404, "not found")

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
        if url.path != "/api/analyze":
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
        self._json(200, analyze_payload(body, self.headers.get("Content-Type") or "", query))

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
