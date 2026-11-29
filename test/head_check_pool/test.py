#!/usr/bin/env python3
"""A1 remainder: connect_zombies() (the head-check path) runs on the bounded
pool, and the waits that used to hang behind herd.no_more_zombies() are gone.

No network beyond loopback, no root."""
import sys, os, threading, time, tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

err = []

from test._lib.local_target import CountingHandler
import http.server, socketserver

class Server(socketserver.TCPServer):
    allow_reuse_address = True

httpd = Server(("127.0.0.1", 0), CountingHandler)
port = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()

from core.main import UFONet
from core.zombie import Zombie
from core.engine import ZombieDialer, TokenBucket, FailureTracker

app = UFONet()
app.start_ship_engine()
app.sem = threading.Semaphore(5)  # run() creates this; the dialer keeps it for the herd path

base_threads = threading.active_count()
heads_seen = lambda: CountingHandler.counter["head"]

def _boom(zombie):
    """A zombie that always refuses to answer (A2: circuit-breaker food)."""
    raise ValueError(zombie)

with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    zombies_file = os.path.join(tmp, "zombies.txt")
    army = ["http://127.0.0.1:%d/redir%d?url=" % (port, i) for i in range(8)]
    with open(zombies_file, "w") as f:
        for z in army:
            f.write(z + "\n")
    app.zombies_file = zombies_file

    app.options = app.create_options(["-a", "http://127.0.0.1:%d/" % port,
                                      "-r", "1", "--threads", "3", "--force-yes",
                                      "--no-aliens", "--no-droids", "--no-rpcs",
                                      "--no-ucavs", "--no-purge"])
    if not app.options:
        err.append("create_options refused the test args")
    # run() sets these two before anything dispatches zombies
    app.options.upload = False
    app.options.download = False

    # --- 1) connect_zombies() queues on the pool instead of spawning threads --
    # the snapshot contract: a pool worker picks the job up later, so the
    # head/payload/attack_mode flags must be captured when the zombie is built
    app.head = True
    app.payload = True
    app.attack_mode = True
    snapshot = Zombie(app, army[0])
    app.head = False
    app.payload = False
    app.attack_mode = False
    if (snapshot.head, snapshot.payload, snapshot.attack_mode) != (True, True, True):
        err.append("the request flags are not snapshotted: %r"
                   % ((snapshot.head, snapshot.payload, snapshot.attack_mode),))
    app.head = True
    for z in army:
        app.connect_zombies(z)
    dialer = app._dialer
    if dialer is None:
        err.append("connect_zombies() did not create the dialer")
    if dialer is not None:
        if dialer.outstanding() != len(army):
            err.append("queued %d jobs, expected %d" % (dialer.outstanding(), len(army)))
        if threading.active_count() - base_threads > dialer.workers:
            err.append("one thread per zombie is back (%d live vs %d workers)"
                       % (threading.active_count() - base_threads, dialer.workers))
        n_threads = threading.active_count()

        # --- 2) the drain waits for the pool, not for active_count() ---------
        t0 = time.time()
        app._drain_dialer()
        if dialer.outstanding() != 0:
            err.append("the drain returned with work still outstanding")
        if time.time() - t0 > app.expire_timing + 10:
            err.append("the drain took %.1fs" % (time.time() - t0))
        # every queued zombie was actually dialled through the herd
        if app.herd.total_connections < len(army):
            err.append("herd recorded %d connections for %d zombies"
                       % (app.herd.total_connections, len(army)))
        if heads_seen() != len(army):
            err.append("the local target saw %d HEADs for %d zombies"
                       % (heads_seen(), len(army)))

        # --- 3) retire stops the pool ---------------------------------------
        app._retire_dialer()
        if getattr(app, "_dialer", None) is not None:
            err.append("_retire_dialer() left the pool alive")
        if threading.active_count() > n_threads:
            err.append("the retired pool kept its workers alive")

    # --- 4) testing() (HEAD + payload head-checks) completes and does not hang -
    t0 = time.time()
    app.testing(army)
    took = time.time() - t0
    if took > 60:
        err.append("testing() took %.1fs (the no_more_zombies wait is hanging)" % took)
    if getattr(app, "_dialer", None) is not None:
        err.append("testing() left the dialer running")
    # the payload phase really dialled through the pool: the head/payload flags
    # are snapshotted at submit time, not read by the worker when it picks up
    if CountingHandler.counter["get"] < len(army):
        err.append("the payload phase sent %d GETs for %d zombies (flag snapshot lost)"
                   % (CountingHandler.counter["get"], len(army)))

    # --- 5) a job that never finishes still drains (bounded by --expire) ------
    stuck = ZombieDialer(workers=1)
    stuck.start()
    hang = threading.Event()
    try:
        stuck.submit("http://127.0.0.1:%d/hang" % port, lambda z: hang.wait(120))
        if stuck.drain(timeout=1):
            err.append("drain() reported success for a job that never finished")
        if stuck.outstanding() != 1:
            err.append("the timed-out job was not counted as outstanding")
    finally:
        hang.set()
        stuck.stop(wait=True)

    # --- 6) A2: a zombie that keeps failing is skipped, not re-dialled -------
    ft = FailureTracker(threshold=2)
    breaker = ZombieDialer(workers=1, failures=ft)
    seen = []
    skipped = []
    try:
        breaker.start()
        for _ in range(3):
            breaker.submit("dead", lambda z, _log=seen: (_log.append(z), _boom(z))[1],
                           on_skip=lambda z, _log=skipped: _log.append(z))
        breaker.drain(timeout=5)
        if len(seen) != 2:
            err.append("the circuit breaker dialled %d times (expected 2)" % len(seen))
        if len(skipped) != 1:
            err.append("the circuit breaker skipped %d times (expected 1)" % len(skipped))
        if ft.snapshot().get("dead") != 2:
            err.append("failures recorded: %r" % ft.snapshot())
    finally:
        breaker.stop(wait=True)

    # --- 7) --rps paces the queue -------------------------------------------
    paced = ZombieDialer(workers=1, limiter=TokenBucket(rate=20.0, burst=1.0))
    try:
        paced.start()
        t0 = time.time()
        for _ in range(10):
            paced.submit("x", lambda z: None)
        paced.drain(timeout=10)
        if time.time() - t0 < 0.35:
            err.append("10 jobs at 20 rps finished in %.2fs (the limiter is not pacing)"
                       % (time.time() - t0))
    finally:
        paced.stop(wait=True)

print("head_check_pool checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)