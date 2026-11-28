#!/usr/bin/env python3
"""Hostile-input guards for the p2p layer: rate limiter, blob caps, name/entry
validation, outbound URL policy, circuit breaker. Sandboxed, no network."""
import sys, os, gzip, tempfile, time

from core.p2p.guard import (
    RateLimiter, safe_shared_name, safe_gunzip_text, valid_entry, cap_entries,
    url_is_allowed, CircuitBreaker, SWARM_LIMITER, MAX_BLOB_BYTES,
    MAX_ENTRY_LEN, MAX_ENTRIES_PER_CATEGORY, MAX_PAYLOAD_BYTES, MAX_PEERS,
    MAX_MANIFEST_ENTRIES, MAX_MAGNET_FILE_BYTES,
)

err = []

# --- rate limiter -----------------------------------------------------------
rl = RateLimiter(limit=3, window=60.0)
for _ in range(3):
    if not rl.allow("b", "k"):
        err.append("limiter refused within the window")
if rl.allow("b", "k"):
    err.append("limiter allowed a 4th call in the window")
if rl.remaining("b", "k") != 0:
    err.append("remaining() wrong after saturation")
rl2 = RateLimiter(limit=1, window=1.0, max_keys=10)
for i in range(100):
    rl2.allow("b", "key%d" % i)
if len(rl2._hits) > 10:
    err.append("eviction cap broken: %d keys" % len(rl2._hits))
rl2.reset()
if rl2._hits:
    err.append("reset() did not clear")

# --- shared-dir file names --------------------------------------------------
for bad in ("../evil.txt", "/etc/passwd", "a/b.txt", "a\\b.txt", ".", "..", "", " x ", "\x00"):
    if safe_shared_name(bad) is not None:
        err.append("unsafe name accepted: %r" % bad)
if safe_shared_name("community_zombies.txt.gz") != "community_zombies.txt.gz":
    err.append("good name rejected")

# --- gzip caps --------------------------------------------------------------
with tempfile.TemporaryDirectory() as d:
    bomb = os.path.join(d, "community_zombies.txt.gz")
    with gzip.open(bomb, "wb") as f:
        f.write(b"A" * (MAX_BLOB_BYTES + 10))
    text, why = safe_gunzip_text(bomb)
    if text is not None or "exceeds" not in why:
        err.append("gzip bomb not refused: %r / %r" % (text, why))

    good = os.path.join(d, "community_aliens.txt.gz")
    with gzip.open(good, "wb") as f:
        f.write(b"http://x\nhttp://y\n")
    text, why = safe_gunzip_text(good)
    if text != "http://x\nhttp://y\n" or why:
        err.append("good blob failed: %r / %r" % (text, why))

    junk = os.path.join(d, "community_droids.txt.gz")
    with open(junk, "wb") as f:
        f.write(b"this is not gzip")
    text, why = safe_gunzip_text(junk)
    if text is not None:
        err.append("non-gzip accepted")

# --- entry validation -------------------------------------------------------
if not valid_entry("http://example.com/x"):
    err.append("good entry rejected")
if not valid_entry("<TBD:dork-page.php?url=>"):
    err.append("dork template rejected (current zombies.txt placeholders must pass)")
for bad in ("bad\x00entry", "x" * (MAX_ENTRY_LEN + 1), "  spaced  ", "", 42, None):
    if valid_entry(bad):
        err.append("bad entry accepted: %r" % (bad,))

entries, dropped = cap_entries(["e%d" % i for i in range(10)], cap=3)
if len(entries) != 3 or dropped != 7:
    err.append("cap_entries wrong: %d/%d" % (len(entries), dropped))
entries, dropped = cap_entries(["a"], cap=MAX_ENTRIES_PER_CATEGORY)
if dropped != 0:
    err.append("cap_entries dropped under the cap")

# --- outbound URL policy ----------------------------------------------------
for good in ("http://example.com/x", "https://a.b32.i2p/bots", "http://host.example"):
    ok, why = url_is_allowed(good)
    if not ok:
        err.append("good url refused: %s (%s)" % (good, why))
for bad in ("file:///etc/passwd", "http://127.0.0.1:7657/", "http://169.254.169.254/latest/",
            "http://user:pw@example.com/", "ftp://x/", "http://10.0.0.1/", "http://[::1]/",
            "http://", "not a url", 42):
    ok, why = url_is_allowed(bad)
    if ok:
        err.append("bad url allowed: %r" % (bad,))
ok, _ = url_is_allowed("http://127.0.0.1:7657/", allow_private=True)
if not ok:
    err.append("allow_private override broken")
ok, _ = url_is_allowed("http://gateway.i2p:8080/")
if not ok:
    err.append(".i2p peer must be dialled via the router proxy")

# --- circuit breaker --------------------------------------------------------
cb = CircuitBreaker(threshold=2)
cb.record_failure("peer-a")
if cb.tripped("peer-a"):
    err.append("breaker tripped early")
cb.record_failure("peer-a")
if not cb.tripped("peer-a"):
    err.append("breaker did not trip at threshold")
cb.record_success("peer-a")
if cb.tripped("peer-a"):
    err.append("breaker did not reset on success")

# --- shared process limiter -------------------------------------------------
if not SWARM_LIMITER.allow("p2p-pass", "local"):
    err.append("process limiter refused the first call")

# --- cap constants are sane (guard against an accidental 0/None edit) --------
for name, value, floor in (
    ("MAX_BLOB_BYTES", MAX_BLOB_BYTES, 1024),
    ("MAX_ENTRY_LEN", MAX_ENTRY_LEN, 64),
    ("MAX_ENTRIES_PER_CATEGORY", MAX_ENTRIES_PER_CATEGORY, 100),
    ("MAX_PAYLOAD_BYTES", MAX_PAYLOAD_BYTES, 1024 * 1024),
    ("MAX_PEERS", MAX_PEERS, 10),
    ("MAX_MANIFEST_ENTRIES", MAX_MANIFEST_ENTRIES, 10),
    ("MAX_MAGNET_FILE_BYTES", MAX_MAGNET_FILE_BYTES, 1024),
):
    if not isinstance(value, int) or value < floor:
        err.append("%s is not a sane cap: %r" % (name, value))

print("guard checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
