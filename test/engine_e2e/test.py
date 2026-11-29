#!/usr/bin/env python3
"""Engine integration: the bounded dialer drives a real zombie round end-to-end
against the local test target server (botnet/zombies.txt pointed at it), with
herd stats, circuit breaking and the optional --rps pace all exercised. No
network beyond loopback, no root."""
import sys, os, threading, time, tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

err = []

# --- local target server (the same shape test/loic uses) ---------------------
from test._lib.local_target import CountingHandler
import http.server, socketserver

class Server(socketserver.TCPServer):
    allow_reuse_address = True

httpd = Server(("127.0.0.1", 0), CountingHandler)
port = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()

from core.main import UFONet

app = UFONet()
app.start_ship_engine()
import threading as _th
app.sem = _th.Semaphore(5)  # run() creates this; the dialer keeps it for the herd path

with tempfile.TemporaryDirectory() as tmp:
    # a small army that open-redirects to the local target, twice over
    zombies_file = os.path.join(tmp, "zombies.txt")
    with open(zombies_file, "w") as f:
        for i in range(6):
            f.write("http://127.0.0.1:%d/redir%d?url=\n" % (port, i))
    app.zombies_file = zombies_file

    app.options = app.create_options(["-a", "http://127.0.0.1:%d/" % port,
                                      "-r", "2", "--threads", "3", "--force-yes",
                                      "--no-aliens", "--no-droids", "--no-rpcs",
                                      "--no-ucavs", "--no-purge"])
    if not app.options:
        err.append("create_options refused the attack args")

    before_get = CountingHandler.counter["get"]
    t0 = time.time()
    app.injection(app.options.target, app.extract_zombies())
    elapsed = time.time() - t0

    if CountingHandler.counter["get"] <= before_get:
        err.append("no requests reached the local target through the dialer")
    if not (0.5 < elapsed < 120):
        err.append("the attack took %.1fs (expected a couple of seconds)" % elapsed)
    if getattr(app, "_dialer", None) is not None:
        err.append("the dialer was not retired after the attack")
    # the herd tallied the round, so the engine fed the stats path
    if app.herd.total_connections <= 0:
        err.append("herd recorded no connections")

# --- --rps paces the army ------------------------------------------------------
app2 = UFONet()
app2.start_ship_engine()
import threading as _th2
app2.sem = _th2.Semaphore(8)
with tempfile.TemporaryDirectory() as tmp:
    zf = os.path.join(tmp, "zombies.txt")
    with open(zf, "w") as f:
        for i in range(8):
            f.write("http://127.0.0.1:%d/r%d?url=%%s\n" % (port, i))
    app2.zombies_file = zf
    app2.options = app2.create_options(["-a", "http://127.0.0.1:%d/" % port,
                                        "-r", "1", "--threads", "8", "--rps", "4",
                                        "--force-yes", "--no-aliens", "--no-droids",
                                        "--no-rpcs", "--no-ucavs", "--no-purge"])
    t0 = time.time()
    app2.injection(app2.options.target, app2.extract_zombies())
    paced = time.time() - t0
    if paced < 0.9:
        err.append("--rps did not pace: 8 requests finished in %.2fs" % paced)

httpd.shutdown()
print("engine_e2e checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)