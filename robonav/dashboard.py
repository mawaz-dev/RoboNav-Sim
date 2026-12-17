"""Local dashboard serving a bounded static planner API."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

from robonav.grid import parse_map, load_map
from robonav.jsonio import decode_json
from robonav.planner import plan
from robonav.simulation import simulate

ASSETS = Path(__file__).with_name("web")
ROOT = Path(__file__).resolve().parents[1]
MAX_BODY = 16_384
MAX_SIDE = 32
ASSET_ROUTES = {"/": ("index.html", "text/html; charset=utf-8"),
                "/app.js": ("app.js", "application/javascript; charset=utf-8"),
                "/style.css": ("style.css", "text/css; charset=utf-8")}


def presets():
    return [
        {"id": "demo", "label": "Warehouse demo", "map": "\n".join(load_map(ROOT / "maps/demo.txt").rows)},
        {"id": "weighted", "label": "Weighted detour", "map": "S~~G\n...."},
        {"id": "seed42", "label": "Seed 42 / connected", "map": "\n".join(load_map(ROOT / "maps/seed42.txt").rows)},
        {"id": "blocked", "label": "Unreachable control", "map": "S#G"},
    ]


def solve(payload):
    if not isinstance(payload, dict) or set(payload) != {"map", "algorithm"}:
        raise ValueError("Expected map and algorithm fields.")
    if payload["algorithm"] not in ("bfs", "dijkstra", "astar"):
        raise ValueError("Unsupported algorithm.")
    grid = parse_map(payload["map"])
    if grid.height > MAX_SIDE or grid.width > MAX_SIDE:
        raise ValueError("Dashboard supports maps up to 32×32.")
    result = plan(grid, payload["algorithm"])
    states = simulate(grid, result) if result.found else ()
    return {"map": list(grid.rows), "grid": grid.summary(), "plan": result.to_dict(),
            "states": [state.to_dict() for state in states]}


def compare_planners(payload):
    """Compute all three planners on exactly the same validated map."""
    if not isinstance(payload, dict) or set(payload) != {"map"}:
        raise ValueError("Expected only a map field.")
    return {algorithm: solve({"map": payload["map"], "algorithm": algorithm})
            for algorithm in ("bfs", "dijkstra", "astar")}


class Handler(BaseHTTPRequestHandler):
    # The dashboard is a local development tool, not a public API.
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def _send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, value):
        self._send(status, json.dumps(value, allow_nan=False).encode(), "application/json; charset=utf-8")

    def _local(self):
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        host = self.headers.get("Host")
        if len(self.headers.get_all("Host", [])) != 1 or host not in hosts:
            self._json(403, {"error": "Only local loopback hosts are accepted."})
            return False
        origin = self.headers.get("Origin")
        if len(self.headers.get_all("Origin", [])) > 1 or (origin is not None and origin != "http://" + host):
            self._json(403, {"error": "Cross-origin requests are not accepted."})
            return False
        return True

    def do_GET(self):
        if not self._local():
            return
        if self.path == "/api/presets":
            self._json(200, presets())
        elif self.path in ASSET_ROUTES:
            filename, content_type = ASSET_ROUTES[self.path]
            self._send(200, (ASSETS / filename).read_bytes(), content_type)
        else:
            self._json(404, {"error": "Not found."})

    def _body(self):
        if self.headers.get("Transfer-Encoding") is not None:
            raise ValueError("Transfer encoding is not supported.")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Content-Type must be application/json.")
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdecimal():
            raise ValueError("Expected one valid Content-Length header.")
        size = int(lengths[0])
        if not 1 <= size <= MAX_BODY:
            raise ValueError("Request exceeds the size limit or is empty.")
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ValueError("Incomplete request.")
        return decode_json(raw, max_bytes=MAX_BODY)

    def do_POST(self):
        if not self._local():
            return
        if self.path not in ("/api/plan", "/api/compare"):
            self._json(404, {"error": "Not found."})
            return
        try:
            payload = self._body()
            result = solve(payload) if self.path == "/api/plan" else compare_planners(payload)
        except (ValueError, UnicodeError, RecursionError, OSError) as exc:
            self._json(400, {"error": str(exc)})
            return
        self._json(200, result)


def make_server(port=8765, *, container_bind=False):
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError("Port must be an integer in 0–65535.")
    if type(container_bind) is not bool:
        raise ValueError("Container binding must be boolean.")
    # Explicit opt-in for Docker bridge networking. Publish only onto the
    # host loopback interface; the strict HTTP Host/Origin policy remains.
    return ThreadingHTTPServer(("0.0.0.0" if container_bind else "127.0.0.1", port), Handler)


def serve(port=8765, *, container_bind=False):
    with make_server(port, container_bind=container_bind) as server:
        if container_bind:
            print("Container mode: publish the port only to host 127.0.0.1.", flush=True)
        print(f"RoboNav dashboard: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
