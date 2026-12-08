"""Serve the map on this computer and save feedback to feedback/feedback.csv.

    python3 app/serve.py            then open the address it prints
    python3 app/serve.py --port 8080

Listens on this machine only and has no login. Do not expose it to a network as it is.
"""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import build
import ftbdata
import report


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, kind="application/json"):
        data = (json.dumps(body) if kind == "application/json" else body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _local(self):
        # blocks other websites that point a hostname at 127.0.0.1
        port = self.server.server_address[1]
        return self.headers.get("Host") in ("127.0.0.1:%d" % port, "localhost:%d" % port)

    def do_GET(self):
        if not self._local():
            return self._send(403, {"error": "Forbidden"})
        path = self.path.split("?")[0]
        if path == "/":
            return self._send(200, build.render(server=True), "text/html")
        if path == "/report":
            return self._send(200, report.write()[0], "text/html")
        self._send(404, {"error": "Not found"})

    def do_POST(self):
        # requiring a JSON content type stops other websites from posting here with a plain form
        if not self._local() or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self._send(403, {"error": "Forbidden"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 20000:
                raise ValueError("Request is empty or too large.")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Bad request.")
            if self.path == "/api/feedback":
                ftbdata.add_feedback(ftbdata.make_feedback(payload))
            elif self.path == "/api/withdraw":
                if not ftbdata.withdraw_feedback(str(payload.get("feedback_id"))):
                    raise ValueError("That entry was not found.")
            else:
                return self._send(404, {"error": "Not found"})
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except OSError:
            return self._send(500, {"error": "Could not write the feedback file. Is it open in Excel?"})
        self._send(200, {"feedback": ftbdata.load_feedback()})


def open_server(port):
    """The requested port, or else the first free one from 8000 up."""
    for p in [port] if port else range(8000, 8100):
        try:
            return ThreadingHTTPServer(("127.0.0.1", p), Handler)
        except OSError:
            pass
    raise SystemExit("Port %d is in use. Leave out --port to pick a free one." % port if port
                     else "No free port between 8000 and 8099.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, help="default: first free port from 8000")
    args = ap.parse_args()
    ftbdata.latest_run()  # fail early with a clear message
    server = open_server(args.port)
    port = server.server_address[1]
    print("Map:    http://127.0.0.1:%d\nReport: http://127.0.0.1:%d/report\nCtrl+C to stop." % (port, port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
