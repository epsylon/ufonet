#!/usr/bin/env python3
"""core.net: URL/split policy, I2P proxy selection, session pool, fetch safety."""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.abspath("test"))  # for _lib.local_target

import requests
from requests.adapters import HTTPAdapter

from _lib.local_target import http_target
from core.net import (
    I2P_HTTP_PROXY,
    I2P_ROUTER_URL,
    SessionPool,
    build_url,
    close_default_pool,
    fetch,
    is_i2p_entry,
    is_i2p_host,
    proxies_for,
    split_host_port,
)

err = []


def eq(got, want, what):
    if got != want:
        err.append("%s: got %r != want %r" % (what, got, want))


# ---------------------------------------------------------------- is_i2p_host
# Replicates the table from i2cncit/tests/test_validation.py::I2PTests
# (plus a trailing root dot, which is_i2p_host also tolerates).
for host in ("c2.i2p", "gateway.b32.i2p", "C2.I2P", "GATEWAY.B32.I2P", "gateway.i2p."):
    eq(is_i2p_host(host), True, "is_i2p_host(%r)" % host)
for host in ("i2p.example.com", "8.8.8.8", "example.i2pevil.com", "", "i2p"):
    eq(is_i2p_host(host), False, "is_i2p_host(%r)" % host)

# ------------------------------------------------------------ split_host_port
# Ports come back as *text* (None when absent); i2cncit's forms and bad forms
# are replicated from i2cncit/tests/test_validation.py::HostPortTests with
# that convention applied, plus scheme/userinfo/path handling the sibling's
# callers did before reaching split_host_port.
SPLIT_TABLE = [
    # i2cncit "forms"
    ("example.com", ("example.com", None)),
    ("example.com:8080", ("example.com", "8080")),
    ("[2001:db8::1]", ("2001:db8::1", None)),
    ("[2001:db8::1]:8080", ("2001:db8::1", "8080")),
    ("2001:db8::1", ("2001:db8::1", None)),
    # scheme / path / query / userinfo stripping
    ("[2001:db8::1]:443", ("2001:db8::1", "443")),
    ("http://x.y/path", ("x.y", None)),
    ("http://example.com:8080/p", ("example.com", "8080")),
    ("https://host:8443/a?b=c#f", ("host", "8443")),
    ("http://user@example.com:8080/", ("example.com", "8080")),
    ("  example.com:8080  ", ("example.com", "8080")),
    # .i2p entries keep their (soon to be dropped) port
    ("http://host.b32.i2p:8080", ("host.b32.i2p", "8080")),
    ("gateway.i2p", ("gateway.i2p", None)),
    # non-strings / empties
    (None, (None, None)),
    ("", (None, None)),
]
for entry, want in SPLIT_TABLE:
    eq(split_host_port(entry), want, "split_host_port(%r)" % (entry,))

# i2cncit "bad forms" -> (None, None)
BAD_SPLIT = [
    "host:",            # empty port text
    "host:abc",
    "host:99999",       # out of range
    "host:0",           # out of range
    "host:-1",
    "host: 80",
    "[2001:db8::1",     # unterminated bracket
    "[2001:db8::1]:abc",
    "http://host:0/x",
    "not a host:x",
    ":8080",            # empty host
    "[]:80",
    "http://",
]
for entry in BAD_SPLIT:
    eq(split_host_port(entry), (None, None), "split_host_port(%r)" % (entry,))

# ------------------------------------------------------------------ build_url
URL_TABLE = [
    # scheme added when missing, kept when present
    ("example.com", "", "http://example.com"),
    ("example.com:8080", "", "http://example.com:8080"),
    ("http://example.com", "", "http://example.com"),
    ("https://example.com/x", "", "https://example.com/x"),
    ("http://example.com/", "", "http://example.com/"),
    # path appended, never a double slash at the seam
    ("example.com", "/ping", "http://example.com/ping"),
    ("example.com", "ping", "http://example.com/ping"),
    ("example.com/", "/ping", "http://example.com/ping"),
    ("example.com/app/", "index.php", "http://example.com/app/index.php"),
    # IPv6: bracketed input and bare literals
    ("[2001:db8::1]:443", "", "http://[2001:db8::1]:443"),
    ("http://[2001:db8::1]:443/x", "", "http://[2001:db8::1]:443/x"),
    ("2001:db8::1", "", "http://[2001:db8::1]"),
    # i2cncit I2PTests::test_i2p_port_is_ignored: build_target_url(
    # "gateway.i2p:8080", "/run") == "http://gateway.i2p/run" -> same here
    ("http://gateway.i2p:8080", "/run", "http://gateway.i2p/run"),
    ("gateway.b32.i2p", "/ping", "http://gateway.b32.i2p/ping"),
    ("HTTP://C2.I2P:4444/x", "", "http://C2.I2P/x"),
]
for entry, path, want in URL_TABLE:
    eq(build_url(entry, path), want, "build_url(%r, %r)" % (entry, path))

# i2cncit TargetPolicyTests::test_malformed_entries_are_refused rejects these
# outright; ufonet agrees on the impossible ones and only adds a scheme
# where i2cncit refused schemes by policy.
for entry in ("", None, "   ", "ftp://example.com", "://example.com",
              "http://", "http://user@example.com/", "host:0", "host:abc",
              "host:99999", "http://host:0/x"):
    eq(build_url(entry), None, "build_url(%r)" % (entry,))

# --------------------------------------------------------------- is_i2p_entry
for entry in ("gateway.i2p", "gateway.b32.i2p:4444", "http://gateway.i2p/ping",
              "HTTP://C2.I2P", "c2.i2p."):
    eq(is_i2p_entry(entry), True, "is_i2p_entry(%r)" % (entry,))
for entry in ("example.com", "example.com:8080", "i2p.example.com", "", None):
    eq(is_i2p_entry(entry), False, "is_i2p_entry(%r)" % (entry,))

# ---------------------------------------------------------------- proxies_for
eq(proxies_for("alice.b32.i2p"),
   {"http": I2P_HTTP_PROXY, "https": I2P_HTTP_PROXY},
   "proxies_for(.i2p entry, defaults, None)")
eq(proxies_for("alice.b32.i2p", I2P_HTTP_PROXY, None),
   {"http": I2P_HTTP_PROXY, "https": I2P_HTTP_PROXY},
   "proxies_for(.i2p entry) explicit args")
eq(proxies_for("http://alice.b32.i2p:8080/ping"),
   {"http": I2P_HTTP_PROXY, "https": I2P_HTTP_PROXY},
   "proxies_for(.i2p entry with scheme/port/path)")
eq(proxies_for("a.i2p", "http://127.0.0.1:4445"),
   {"http": "http://127.0.0.1:4445", "https": "http://127.0.0.1:4445"},
   "proxies_for(.i2p entry, custom i2p proxy)")
# I2P routing wins over an explicit proxy: .i2p must not leave via clearnet.
eq(proxies_for("a.b32.i2p", I2P_HTTP_PROXY, "http://127.0.0.1:8118"),
   {"http": I2P_HTTP_PROXY, "https": I2P_HTTP_PROXY},
   "proxies_for(.i2p entry) must ignore explicit proxy")
# clearnet: explicit proxy, with and without a scheme
eq(proxies_for("example.com", I2P_HTTP_PROXY, "http://127.0.0.1:8118"),
   {"http": "http://127.0.0.1:8118", "https": "http://127.0.0.1:8118"},
   "proxies_for(clearnet, explicit proxy with scheme)")
eq(proxies_for("example.com", I2P_HTTP_PROXY, "127.0.0.1:8118"),
   {"http": "http://127.0.0.1:8118", "https": "http://127.0.0.1:8118"},
   "proxies_for(clearnet, explicit proxy normalized)")
eq(proxies_for("example.com", I2P_HTTP_PROXY, "https://127.0.0.1:8118"),
   {"http": "https://127.0.0.1:8118", "https": "https://127.0.0.1:8118"},
   "proxies_for(clearnet, explicit https proxy kept)")
eq(proxies_for("example.com", I2P_HTTP_PROXY, "socks5://127.0.0.1:9050"),
   {"http": "socks5://127.0.0.1:9050", "https": "socks5://127.0.0.1:9050"},
   "proxies_for(clearnet, explicit non-http scheme kept)")
# no proxy configured / unusable proxy value
eq(proxies_for("example.com", I2P_HTTP_PROXY, None), None,
   "proxies_for(clearnet, no explicit proxy)")
eq(proxies_for("example.com"), None, "proxies_for(clearnet, defaults)")
for bad in ("", "   ", None, 8118, "http://", "!!!", "http://:8118"):
    eq(proxies_for("example.com", I2P_HTTP_PROXY, bad), None,
       "proxies_for(clearnet, unusable proxy %r)" % (bad,))

# --------------------------------------------------------------- SessionPool
pool = SessionPool()
s1 = pool.session()
s2 = pool.session()
eq(s1 is s2, True, "SessionPool.session() reuses one session per thread")
eq(isinstance(s1, requests.Session), True, "SessionPool.session() returns a Session")
for scheme in ("http://", "https://"):
    adapter = s1.get_adapter(scheme)
    eq(isinstance(adapter, HTTPAdapter), True,
       "SessionPool mounts an HTTPAdapter for %s" % scheme)
    eq(getattr(adapter, "_pool_connections", None), 8,
       "SessionPool adapter pool_connections=8 (%s)" % scheme)
    eq(getattr(adapter, "_pool_maxsize", None), 8,
       "SessionPool adapter pool_maxsize=8 (%s)" % scheme)

box = {}


def worker():
    box["session"] = pool.session()


t = threading.Thread(target=worker)
t.start()
t.join()
eq(box.get("session") is s1, False, "a different thread gets its own session")
eq(isinstance(box.get("session"), requests.Session), True,
   "worker thread session is a Session")

try:
    pool.close()
except Exception as exc:
    err.append("SessionPool.close() raised: %r" % (exc,))
eq(pool.session() is s1, False, "close() retires the old session")
eq(isinstance(pool.session(), requests.Session), True,
   "session() still works after close()")
pool.close()

# --------------------------------------------------------------------- fetch
# dead port: no raise, (False, None), fast
t0 = time.time()
ok, resp = fetch("http://127.0.0.1:1/x", timeout=1)
elapsed = time.time() - t0
eq(ok, False, "fetch(dead port) ok flag")
eq(resp, None, "fetch(dead port) response")
eq(elapsed < 5, True, "fetch(dead port) was slow (%.1fs)" % elapsed)

# dead proxy: also reported, not raised
ok, resp = fetch("http://127.0.0.1:1/x", timeout=1,
                 proxies={"http": "http://127.0.0.1:1/", "https": "http://127.0.0.1:1/"})
eq((ok, resp), (False, None), "fetch(dead proxy)")

with http_target() as (port, counter):
    ok, resp = fetch("http://127.0.0.1:%d/" % port, timeout=5)
    eq(ok, True, "fetch(local target) ok flag")
    eq(resp is not None and resp.status_code == 200, True,
       "fetch(local target) status")
    eq(resp is not None and resp.text == "ok", True, "fetch(local target) body")

    # caller-supplied session + headers travel with the request
    local_pool = SessionPool()
    ok, resp = fetch("http://127.0.0.1:%d/" % port, timeout=5,
                     headers={"X-Test": "net"}, session=local_pool.session())
    eq((ok, resp is not None and resp.status_code == 200), (True, True),
       "fetch(caller session) status")
    eq(counter["headers"][-1].get("X-Test"), "net", "fetch(caller headers)")
    local_pool.close()

    # an .i2p URL plus a proxy dict travel with fetch, which still never
    # raises (a deliberately dead proxy here, so the outcome is deterministic
    # whether or not a real I2P router listens on 127.0.0.1:4444).
    url = build_url("gateway.i2p:8080", "/ping")
    eq(url, "http://gateway.i2p/ping", "build_url(.i2p entry with a port)")
    proxies = proxies_for("gateway.i2p")
    eq(proxies, {"http": I2P_HTTP_PROXY, "https": I2P_HTTP_PROXY},
       "proxies_for(.i2p) for the proxied fetch")
    ok, resp = fetch(url, timeout=2,
                     proxies={"http": "http://127.0.0.1:1/", "https": "http://127.0.0.1:1/"})
    eq((ok, resp), (False, None), "fetch(.i2p url through a dead proxy)")

eq(counter["get"] >= 2, True, "local target saw the successful GETs")

try:
    close_default_pool()
except Exception as exc:
    err.append("close_default_pool() raised: %r" % (exc,))

eq(I2P_HTTP_PROXY, "http://127.0.0.1:4444", "I2P_HTTP_PROXY constant")
eq(I2P_ROUTER_URL, "http://127.0.0.1:7657", "I2P_ROUTER_URL constant")

print("net checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)