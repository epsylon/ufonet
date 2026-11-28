#!/usr/bin/env python3
"""GUI protections: --gui-token gate (Bearer / ?token=), per-IP rate limit, and
the legacy no-token behavior staying untouched. Unit checks run against a fake
socket; one subprocess check drives the real server."""
import sys, os, socket, subprocess, time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from core.webgui import ClientThread
from core.p2p.guard import RateLimiter

err = []

class FakeSocket:
    def __init__(self, request_bytes):
        self._request = request_bytes
        self.sent = []
        self.closed = False
    def recv(self, n):
        data, self._request = self._request, b""
        return data
    def send(self, payload):
        self.sent.append(payload)
    def close(self):
        self.closed = True

def drive(request, token="", limiter=None, ip="10.0.0.9"):
    """Run one ClientThread against a fake socket; return (status, body)."""
    sock = FakeSocket(request if isinstance(request, bytes) else request.encode())
    thread = ClientThread(ip, 9999, sock, token=token, limiter=limiter)
    # Pages() in __init__ touches config files; patch it away for the gate test
    thread.pages = type("P", (), {"get": staticmethod(lambda req: {"code": "200 OK", "ctype": "text/html", "html": "PAGE", "run": ""})})()
    thread.run()
    raw = b"".join(sock.sent).decode("utf-8", "replace")
    status = raw.split("\r\n", 1)[0] if raw else ""
    return status, raw

REQ = "GET /cmd_list_army HTTP/1.0\r\n\r\n"

# --- 1) no token configured: legacy behavior, page served ------------------
status, body = drive(REQ)
if "200" not in status or "PAGE" not in body:
    err.append("no-token mode must serve the page as before: %r" % status)

# --- 2) token configured: unauthenticated is refused BEFORE Pages.get ------
status, body = drive(REQ, token="s3cret")
if "403" not in status or "PAGE" in body:
    err.append("unauthenticated request reached the page: %r" % status)

# --- 3) token configured: wrong token refused ------------------------------
status, _ = drive(REQ, token="s3cret")
status, _ = drive("GET /?token=nope HTTP/1.0\r\n\r\n", token="s3cret")
if "403" not in status:
    err.append("wrong token accepted")

# --- 4) accepted forms: Bearer header and ?token= --------------------------
for good in ("GET / HTTP/1.0\r\nAuthorization: Bearer s3cret\r\n\r\n",
             "GET /?token=s3cret HTTP/1.0\r\n\r\n"):
    status, body = drive(good, token="s3cret")
    if "200" not in status or "PAGE" not in body:
        err.append("authorized request refused: %r" % status)

# --- 5) per-IP rate limit --------------------------------------------------
limiter = RateLimiter(limit=5, window=60.0)
statuses = [drive(REQ, token="", limiter=limiter)[0] for _ in range(7)]
if not any("429" in s for s in statuses):
    err.append("rate limiter never tripped")
if any("429" in s for s in statuses[:5]):
    err.append("rate limiter tripped inside the allowed window")

# --- 6) end-to-end against the real server ---------------------------------
proc = subprocess.Popen(
    [sys.executable, "ufonet", "--gui", "--gui-token", "e2e-secret"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    preexec_fn=os.setsid,
)
def http_get(path, timeout=8, extra_headers=""):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(("127.0.0.1", 9999))
        s.sendall(("GET " + path + " HTTP/1.0\r\n" + extra_headers + "\r\n").encode())
        chunks = []
        while True:
            data = s.recv(65536)
            if not data:
                break
            chunks.append(data)
        return b"".join(chunks).decode("utf-8", "replace")
    finally:
        s.close()
try:
    ready = False
    for _ in range(40):
        try:
            http_get("/")
            ready = True
            break
        except OSError:
            time.sleep(0.25)
    if not ready:
        err.append("GUI server did not come up")
    else:
        body = http_get("/")
        if "403" not in body.split("\r\n", 1)[0]:
            err.append("e2e: no-token request served a page")
        body = http_get("/", extra_headers="Authorization: Bearer e2e-secret")
        if "200" not in body.split("\r\n", 1)[0]:
            err.append("e2e: Bearer token refused")
finally:
    try:
        os.killpg(os.getpgid(proc.pid), 15)
    except OSError:
        pass

print("gui_auth checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)