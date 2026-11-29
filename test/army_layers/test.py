#!/usr/bin/env python3
"""The ARMY layers (aliens/droids/RPCs/UCAVs) and target URL parsing.

Two bugs found by actually running the CLI, both invisible to the suite because
every existing test passes --no-aliens/--no-droids/--no-rpcs/--no-ucavs:

1. send_extra_zombies() wrapped each roster as '[_real(...)]', so send_aliens()
   and friends received a list-of-list (or [None]) and died on their first
   element -- TypeError on None, AttributeError on a list -- with the round then
   waiting forever on extra_zombies_lock, which those dead threads never cleared.
2. parse_url_encoding() percent-encoded the netloc colon and the path
   separators, so every 'host:port' target and every target with a path became
   an unresolvable URL.

No network beyond loopback, no root."""
import sys, os, threading, time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import http.server, socketserver

err = []
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

class Server(socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

srv = Server(("127.0.0.1", 0), Handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

from core.main import UFONet
from urllib.parse import urlparse

app = UFONet()
app.start_ship_engine()
app.sem = threading.Semaphore(5)
app.options = app.create_options(["-a", "http://127.0.0.1:%d/" % port,
                                  "-r", "1", "--threads", "5", "--force-yes",
                                  "--no-purge", "--no-head"])
if not app.options:
    err.append("create_options refused the test args")
app.options.upload = False
app.options.download = False

# --- the layers are ENABLED here (no --no-aliens/... on purpose) --------------
before = dict(disablealiens=app.options.disablealiens,
              disabledroids=app.options.disabledroids,
              disablerpcs=app.options.disablerpcs,
              disableucavs=app.options.disableucavs)
if any(before.values()):
    err.append("the test needs the ARMY layers enabled by default: %r" % before)

base_threads = threading.active_count()
app.extra_zombies_lock = True
errors = []
_orig = threading.Thread

class Watched(_orig):
    def start(self):
        try:
            super().start()
        except BaseException as exc:  # noqa: BLE001 - recorded, not swallowed
            errors.append(exc)

app.send_extra_zombies()

if errors:
    err.append("send_extra_zombies raised: %r" % (errors[0],))
for flag in ("disablealiens", "disabledroids", "disablerpcs", "disableucavs"):
    if not getattr(app.options, flag):
        err.append("%s stayed enabled with a placeholder-only roster" % flag)
if app.extra_zombies_lock is not False:
    err.append("the round lock was never cleared: injection() would wait forever")
if threading.active_count() - base_threads > 0:
    err.append("a thread was started for a layer with no real entries")
for counter in ("total_aliens", "total_droids", "total_rpcs", "total_ucavs"):
    if getattr(app, counter) != 0:
        err.append("%s was counted as %r for an empty roster"
                   % (counter, getattr(app, counter)))

# --- a REAL roster reaches send_*() as a flat list of urls -------------------
app2 = UFONet()
app2.start_ship_engine()
app2.sem = threading.Semaphore(5)
app2.options = app2.create_options(["-a", "http://127.0.0.1:%d/" % port,
                                    "-r", "1", "--threads", "5", "--force-yes",
                                    "--no-purge", "--no-head"])
app2.options.upload = False
app2.options.download = False

seen = []
def _fake_extract():
    return ["http://127.0.0.1:%d/layer?url=" % port]
app2.extract_aliens = _fake_extract

def _fake_send_aliens(aliens):
    seen.append(list(aliens))

app2.send_aliens = _fake_send_aliens
app2.send_extra_zombies()
if not seen:
    err.append("a real alien roster did not reach send_aliens()")
else:
    flat = seen[0]
    if len(flat) != 1 or not isinstance(flat[0], str) or not flat[0].startswith("http"):
        err.append("send_aliens() got %r (want a flat list of urls)" % (flat,))
    if app2.total_aliens != 1:
        err.append("total_aliens was %r for a one-entry roster" % app2.total_aliens)
# the launched layer clears the lock only when it finishes: give it a moment
if app2.extra_zombies_lock is False:
    # fine: nothing else was launched (droids/RPCs/UCAVs are placeholders)
    pass

# --- target URL parsing keeps the target reachable ----------------------------
samples = [
    "http://127.0.0.1:%d/" % port,
    "http://127.0.0.1:%d/redir?url=x" % port,
    "http://127.0.0.1:%d/a/b?x=1&y=2" % port,
    "https://host.example.com/",
    "127.0.0.1:%d/path" % port,
]
for sample in samples:
    out = app.parse_url_encoding(sample)
    want = urlparse(sample if sample.startswith("http") else "http://" + sample)
    got = urlparse(out)
    if (want.scheme, want.netloc, want.path, want.query) != (got.scheme, got.netloc, got.path, got.query):
        err.append("%r was mangled into %r" % (sample, out))
    if "%3A" in out.split("://", 1)[1].split("/", 1)[0]:
        err.append("the host:port colon was encoded in %r" % out)

srv.shutdown()
srv.server_close()
print("army_layers checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)