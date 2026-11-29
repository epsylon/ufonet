#!/usr/bin/env python3
"""Camofox browser client: google-redirect unwrapping, dead-server behavior,
and (with a fake in-process server) the tab/search/link flow. No network."""
import sys, os, json, threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from core.browser import (Camofox, BrowserError, google_redirect_target,
                          SEARCH_MACROS, DEFAULT_BROWSER_URL)

err = []

# --- google redirect unwrapping ----------------------------------------------
REDIRECT_CASES = [
    ("https://www.google.com/url?q=http://evil.example/x&sa=t", "http://evil.example/x"),
    ("https://google.com/url?q=https://a.b32.i2p/bots", "https://a.b32.i2p/bots"),
    ("https://www.google.com/url?url=http://not-this/", None),
    ("http://example.com/url?q=http://x/", None),
    ("https://www.google.com/url?q=notaurl", None),
    ("https://www.google.com/search?q=x", None),
    ("https://www.google.com/url?q=", None),
]
for url, want in REDIRECT_CASES:
    got = google_redirect_target(url)
    if got != want:
        err.append("redirect(%r) = %r, want %r" % (url, got, want))

# --- dead server: BrowserError, never a crash --------------------------------
dead = Camofox(base_url="http://127.0.0.1:1", timeout=2)
if dead.healthy():
    err.append("a dead server reported healthy")
for call in (lambda: dead.create_tab(),
             lambda: dead.search_links("x"),
             lambda: dead.page_links("http://x")):
    try:
        call()
        err.append("dead server call did not raise")
    except BrowserError:
        pass
    except Exception as exc:
        err.append("dead server raised %s, expected BrowserError" % type(exc).__name__)

# --- fake server: the whole tab/navigate/links flow ---------------------------
class FakeHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def _json(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"
        payload = json.loads(body or b"{}")
        if self.path == "/tabs":
            self._json(200, {"tabId": "tab-42"})
        elif self.path == "/tabs/tab-42/navigate":
            if payload.get("macro") != "@google_search":
                self._json(400, {"error": "unknown macro"})
            else:
                self._json(200, {"ok": True})
        else:
            self._json(404, {"error": "no such tab"})
    def do_GET(self):
        if self.path.startswith("/tabs/tab-42/links"):
            self._json(200, {"links": [
                {"href": "http://zombie-1.example/open.php?url="},
                {"href": "https://www.google.com/url?q=http://zombie-2.example/redir"},
                {"href": "ftp://not-http.example/"},
                "http://zombie-3.example/plain",
                {"href": 42},
            ]})
        elif self.path == "/health":
            self._json(200, {"status": "ok"})
        else:
            self._json(404, {"error": "nope"})
    def do_DELETE(self):
        self._json(200, {"ok": True})

server = HTTPServer(("127.0.0.1", 0), FakeHandler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    client = Camofox(base_url="http://127.0.0.1:%d" % port, access_key="k")
    if not client.healthy():
        err.append("fake server not healthy")
    links = client.search_links("proxy.php?url=", engine="google", limit=10)
    if "http://zombie-1.example/open.php?url=" not in links:
        err.append("search_links missed the http result: %r" % links)
    if "http://zombie-3.example/plain" not in links:
        err.append("search_links missed the string-form result")
    if any(h.startswith("ftp://") for h in links):
        err.append("search_links returned a non-http link")
    if len(client._tabs) != 0:
        err.append("search_links left a tab open")
    page = client.page_links("http://zombie.example/", limit=2)
    if len(page) != 2:
        err.append("page_links ignored the limit: %r" % page)
finally:
    server.shutdown()

if SEARCH_MACROS.get("google") != "@google_search":
    err.append("macro table wrong")
if not DEFAULT_BROWSER_URL.endswith(":9377"):
    err.append("default browser url wrong")

print("browser checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)