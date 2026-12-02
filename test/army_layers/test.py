#!/usr/bin/env python3
"""ARMY layers deployment and target URL parsing.

send_extra_zombies() hands each roster (aliens/droids/RPCs/UCAVs) to its sender
as a flat list of urls, counts only real entries, and releases the round lock
when no layer is deployed. parse_url_encoding() keeps a 'host:port' and the
path/query intact so the target stays reachable. No network, no root.
"""
import sys, os, threading, time
from urllib.parse import urlparse

err = []

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from core.main import UFONet

ARGS = ["-a", "http://127.0.0.1:8080/", "-r", "1", "--threads", "5",
        "--force-yes", "--no-purge"]

app = UFONet()
app.options = app.create_options(ARGS)
if not app.options:
    err.append("create_options refused the test args")
else:
    app.extract_aliens = lambda: []
    app.extract_droids = lambda: []
    app.extract_rpcs = lambda: []
    app.extract_ucavs = lambda: []
    base_threads = threading.active_count()
    app.extra_zombies_lock = True
    app.send_extra_zombies()
    for flag in ("disablealiens", "disabledroids", "disablerpcs", "disableucavs"):
        if not getattr(app.options, flag):
            err.append("%s stayed enabled with an empty roster" % flag)
    if app.extra_zombies_lock is not False:
        err.append("the round lock was never cleared with no layer deployed")
    if threading.active_count() - base_threads > 0:
        err.append("a thread was started for a layer with no real entries")
    for counter in ("total_aliens", "total_droids", "total_rpcs", "total_ucavs"):
        if getattr(app, counter) != 0:
            err.append("%s was counted as %r for an empty roster" % (counter, getattr(app, counter)))

app2 = UFONet()
app2.options = app2.create_options(ARGS)
if app2.options:
    seen = []
    app2.extract_aliens = lambda: ["http://127.0.0.1:8080/layer?url="]
    app2.extract_droids = lambda: []
    app2.extract_rpcs = lambda: []
    app2.extract_ucavs = lambda: []
    app2.send_aliens = lambda roster: seen.append(list(roster))
    app2.extra_zombies_lock = True
    app2.send_extra_zombies()
    time.sleep(0.5)
    if not seen:
        err.append("a real alien roster did not reach send_aliens()")
    else:
        flat = seen[0]
        if len(flat) != 1 or not isinstance(flat[0], str) or not flat[0].startswith("http"):
            err.append("send_aliens() got %r (want a flat list of urls)" % (flat,))
    if app2.total_aliens != 1:
        err.append("total_aliens was %r for a one-entry roster" % app2.total_aliens)

samples = [
    "http://127.0.0.1:8080/",
    "http://127.0.0.1:8080/redir?url=x",
    "http://127.0.0.1:8080/a/b?x=1&y=2",
    "https://host.example.com/",
    "127.0.0.1:8080/path",
]
for sample in samples:
    out = app.parse_url_encoding(sample)
    want = urlparse(sample if sample.startswith("http") else "http://" + sample)
    got = urlparse(out)
    if (want.scheme, want.netloc, want.path, want.query) != (got.scheme, got.netloc, got.path, got.query):
        err.append("%r was mangled into %r" % (sample, out))
    if "%3A" in out.split("://", 1)[1].split("/", 1)[0]:
        err.append("the host:port colon was encoded in %r" % out)

print("army_layers checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
