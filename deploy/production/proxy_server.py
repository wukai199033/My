from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import urllib.request
import urllib.error
import socket
import os
import sys

API_TARGET = os.environ.get("API_TARGET", "http://localhost:8000")
STATIC_DIR = os.environ.get("STATIC_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "admin", "dist"))
LISTEN_PORT = int(os.environ.get("LISTEN_PORT", "80"))

class ProxyHandler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def do_GET(self):
        if self.path.startswith("/api/") or self.path.startswith("/uploads/"):
            self._proxy_request()
        elif self.path.startswith("/docs") or self.path.startswith("/redoc") or self.path.startswith("/openapi.json") or self.path == "/healthz":
            self._proxy_request()
        else:
            path = self.translate_path(self.path)
            if not os.path.exists(path) or os.path.isdir(path):
                self.path = "/index.html"
            super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/") or self.path.startswith("/uploads/"):
            self._proxy_request()
        else:
            super().do_POST()

    def do_PUT(self):
        if self.path.startswith("/api/"):
            self._proxy_request()
        else:
            super().do_PUT()

    def do_DELETE(self):
        if self.path.startswith("/api/"):
            self._proxy_request()
        else:
            super().do_DELETE()

    def do_PATCH(self):
        if self.path.startswith("/api/"):
            self._proxy_request()
        else:
            super().do_PATCH()

    def do_OPTIONS(self):
        if self.path.startswith("/api/"):
            self._proxy_request()
        else:
            super().do_OPTIONS()

    def _proxy_request(self):
        target_url = f"{API_TARGET}{self.path}"
        if self.headers.get("Content-Type"):
            pass

        body = None
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length > 0:
            body = self.rfile.read(content_length)

        req = urllib.request.Request(target_url, data=body, method=self.command)

        skip_headers = {"host", "connection", "content-length", "transfer-encoding"}
        for key, value in self.headers.items():
            if key.lower() not in skip_headers:
                req.add_header(key, value)

        timeout = socket.getdefaulttimeout() or 30
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                self.send_response(resp.status)
                for key, value in resp.headers.items():
                    if key.lower() not in {"transfer-encoding"}:
                        self.send_header(key, value)
                self.end_headers()
                body_data = resp.read()
                self.wfile.write(body_data)
        except urllib.error.HTTPError as e:
            self.send_response(e.code)
            for key, value in e.headers.items():
                if key.lower() not in {"transfer-encoding"}:
                    self.send_header(key, value)
            self.end_headers()
            try:
                self.wfile.write(e.read())
            except Exception:
                pass
        except (urllib.error.URLError, socket.timeout, OSError, ConnectionError, ConnectionAbortedError):
            try:
                self.send_response(502)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"error": "upstream unreachable"}')
            except (OSError, ConnectionError, ConnectionAbortedError):
                pass

    def log_message(self, format, *args):
        sys.stderr.write(f"[proxy] {self.address_string()} - {format % args}\n")


if __name__ == "__main__":
    os.chdir(STATIC_DIR)
    server = ThreadingHTTPServer(("0.0.0.0", LISTEN_PORT), ProxyHandler)
    print(f"Production proxy server running on http://0.0.0.0:{LISTEN_PORT}")
    print(f"  Static files: {STATIC_DIR}")
    print(f"  API target:   {API_TARGET}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()