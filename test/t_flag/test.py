#!/usr/bin/env python3
"""'-t <file>' end-to-end: it must read AND rewrite only botnet/*.txt files.

H4 locked -t to a bare basename, which also refused its own documented form
('botnet/zombies.txt') and left the bare form resolving against the current
dir; the flag was unusable either way. This runs the real CLI against a local
zombie that answers HEAD and a dead one, and checks the file was rebuilt with
only the live entry. No network beyond loopback, no root."""
import sys, os, threading, subprocess

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import http.server, socketserver

err = []
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UFONET = os.path.join(ROOT, "ufonet")

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()
    def do_GET(self):
        body = b"see https://www.whitehouse.gov"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

class Server(socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

srv = Server(("127.0.0.1", 0), Handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

live = "http://127.0.0.1:%d/redir?url=" % port
dead = "http://127.0.0.1:1/dead?url="
name = "t_flag_regression.txt"     # scratch roster inside botnet/, as -t requires
path = os.path.join(ROOT, "botnet", name)


def _cleanup():
    for suffix in ("", ".tmp"):
        try:
            os.remove(path + suffix)
        except OSError:
            pass


try:
    with open(path, "w") as f:
        f.write(live + "\n")
        f.write(dead + "\n")

    # --- the documented 'botnet/<name>.txt' form is accepted -----------------
    r = subprocess.run([sys.executable, UFONET, "--force-yes", "-t",
                        os.path.join("botnet", name)],
                       capture_output=True, text=True, timeout=240, cwd=ROOT)
    out = r.stdout + r.stderr
    if "only accepts botnet" in out or "Cannot found" in out:
        err.append("-t refused a botnet/*.txt path:\n" + out[-400:])
    elif "Working [Zombies]: 1" not in out:
        err.append("the live zombie was not found:\n" + out[-400:])

    try:
        with open(path) as f:
            kept = [line.strip() for line in f if line.strip()]
    except OSError as exc:
        kept = None
        err.append("the roster was not rewritten: %s" % exc)
    if kept is not None and kept != [live]:
        err.append("the rewritten roster is %r (expected only the live zombie)" % kept)

    # --- a bare 'name.txt' is resolved inside botnet/, not against the cwd ---
    _cleanup()
    with open(path, "w") as f:
        f.write(dead + "\n")
    r = subprocess.run([sys.executable, UFONET, "--force-yes", "-t", name],
                       capture_output=True, text=True, timeout=240, cwd=ROOT)
    out = r.stdout + r.stderr
    if "only accepts botnet" in out or "Cannot found" in out:
        err.append("the bare -t form did not resolve inside botnet/:\n" + out[-400:])

    # --- a path outside botnet/ is still refused (H4 holds) -------------------
    r = subprocess.run([sys.executable, UFONET, "--force-yes", "-t", "/etc/hostname"],
                       capture_output=True, text=True, timeout=120, cwd=ROOT)
    if "only accepts botnet" not in (r.stdout + r.stderr):
        err.append("a path outside botnet/ was not refused")
finally:
    _cleanup()

srv.shutdown()
srv.server_close()
print("t_flag checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)