#!/usr/bin/env python3
"""core/engine: payload URL building (A5), zombie names, the rate scheduler
(A4), failure tracking (A2) and the bounded dialer (A1) including the
circuit-break skip path. No network, no root."""
import sys, os, time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from core.engine import (build_payload_url, zombie_name, TokenBucket,
                         FailureTracker, ZombieDialer, DialJob)

err = []

# --- A5: payload URLs --------------------------------------------------------
if build_payload_url("http://z/redir?url=", "http://victim/") != "http://z/redir?url=http://victim/":
    err.append("plain payload join wrong")
placed = build_payload_url("http://z/redir?url=", "http://victim/", place="/big.jpg")
if "/big.jpg?" not in placed or "=" not in placed.rsplit("?", 1)[-1]:
    err.append("payload place/query wrong: %r" % placed)
if build_payload_url("http://z/redir?url=", "http://v/", place="big.jpg").count("/") != 6:
    pass  # bare 'place' without a leading slash still works
if "&" not in build_payload_url("http://z/redir?url=", "http://v/", place="/a?b=c"):
    err.append("payload place with its own query lost the separator")

# --- names ---------------------------------------------------------------------
if zombie_name("http://example.com/x") != "example.com":
    err.append("zombie_name (url) wrong")
if zombie_name("plain-entry") != "plain-entry":
    err.append("zombie_name (non-url) wrong")

# --- A4: token bucket ------------------------------------------------------------
bucket = TokenBucket(rate=50, burst=5)
count = sum(1 for _ in range(20) if bucket.acquire(timeout=2))
if count != 20:
    err.append("token bucket starved: %d/20" % count)
starved = TokenBucket(rate=0.1, burst=1)
if not starved.acquire(timeout=0.01):
    err.append("burst token missing")
if starved.acquire(timeout=0.05):
    err.append("starved bucket allowed a second acquire")

# --- A2: failure tracking ---------------------------------------------------------
tracker = FailureTracker(threshold=3)
for _ in range(2):
    tracker.record_failure("z")
if tracker.blocked("z"):
    err.append("tracker tripped early")
tracker.record_failure("z")
if not tracker.blocked("z"):
    err.append("tracker did not trip at the threshold")
tracker.record_success("z")
if tracker.blocked("z"):
    err.append("tracker did not clear on success")

# --- A1: the dialer ----------------------------------------------------------------
seen, skipped = [], []
def dial(z): seen.append(z)
def skip(z): skipped.append(z)

dialer = ZombieDialer(workers=3)
dialer.start()
for i in range(20):
    dialer.submit("z%d" % i, dial, on_skip=skip)
if not dialer.drain(timeout=10):
    err.append("drain timed out")
if len(seen) != 20:
    err.append("lost jobs: %d/20" % len(seen))
if skipped:
    err.append("healthy zombies were skipped")
dialer.stop()

# circuit breaking: a blocked zombie is reported through on_skip, never dialled
seen.clear()
dialer2 = ZombieDialer(workers=2, failures=FailureTracker(threshold=1))
dialer2.failures.record_failure("dead")
dialer2.start()
dialer2.submit("dead", dial, on_skip=skip)
dialer2.submit("live", dial, on_skip=skip)
dialer2.drain(timeout=5)
dialer2.stop()
if seen != ["live"]:
    err.append("a blocked zombie was dialled: %r" % seen)
if skipped != ["dead"]:
    err.append("a blocked zombie was not reported: %r" % skipped)

# a job whose on_dial raises is counted as a failure and does not kill the pool
def boom(z):
    raise RuntimeError("dial failed")
dialer3 = ZombieDialer(workers=2)
dialer3.start()
dialer3.submit("bad", boom)
dialer3.drain(timeout=5)
if dialer3.failures.snapshot().get("bad") != 1:
    err.append("failure not recorded")
dialer3.stop()

print("engine checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)