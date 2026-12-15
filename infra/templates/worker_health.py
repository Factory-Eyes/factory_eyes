"""Tiny /health endpoint for background workers (no FastAPI needed).

Copy this file into your worker package and use it like this:

    from .worker_health import start_health_server, heartbeat

    start_health_server()          # once, at startup
    while True:
        msg = consumer.poll(1.0)
        heartbeat()                # every loop, even when there is no message
        ...

GET /health answers 200 while the main loop keeps calling heartbeat(), and 503
if the loop has been stuck for longer than `stale_after_s` seconds, so Docker
marks a frozen worker as unhealthy instead of trusting it forever.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_last_beat = time.monotonic()


def heartbeat() -> None:
    global _last_beat
    _last_beat = time.monotonic()


def start_health_server(port: int = 8000, stale_after_s: float = 60.0) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # the name is required by http.server
            if self.path != "/health":
                self.send_response(404)
                self.end_headers()
                return
            age = time.monotonic() - _last_beat
            ok = age <= stale_after_s
            body = json.dumps({"status": "ok" if ok else "stuck",
                               "seconds_since_heartbeat": round(age, 1)}).encode()
            self.send_response(200 if ok else 503)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # keep health checks out of the logs
            pass

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, name="health", daemon=True).start()
    return server
