#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""core.p2p.torrent: i2psnark console client behaviour, all offline.

No sockets are opened: a scripted FakeSession stands in for requests.Session
and answers every GET/POST from a queue, so the CSRF-nonce, Authorization,
403-retry and readiness logic can be exercised deterministically.
"""
import os
import sys
import tempfile
import time
from collections import deque

err = []

from core.p2p.torrent import (
    I2PRouter,
    MagnetResult,
    parse_magnet_file,
    I2P_ROUTER_URL,
    I2P_HTTP_PROXY,
)

SNAKE_PAGE = '<html><body>I2P Router Console - snark</body></html>'
NONCE_PAGE = (
    '<form action="/i2psnark/" method="post">'
    '<input type="hidden" name="nonce" value="abc123">'
    '<input type="submit" name="action" value="Add Torrent">'
    "</form>"
)
MAGNET = "magnet:?xt=urn:btih:0123456789abcdef0123456789abcdef01234567"


class FakeResponse:
    """Just the attributes I2PRouter touches."""

    def __init__(self, status_code=200, text="", headers=None):
        self.status_code = status_code
        self.text = text
        self.headers = headers or {}


class FakeSession:
    """Scripted requests.Session: FIFO of responses, records every call."""

    def __init__(self):
        self.get_queue = deque()
        self.post_queue = deque()
        self.get_calls = []   # (url, timeout, headers)
        self.post_calls = []  # (url, data, timeout, headers, allow_redirects)

    def queue_get(self, *responses):
        for item in responses:
            self.get_queue.append(item)

    def queue_post(self, *responses):
        for item in responses:
            self.post_queue.append(item)

    def get(self, url, timeout=None, headers=None):
        self.get_calls.append((url, timeout, headers))
        if self.get_queue:
            item = self.get_queue.popleft()
            if isinstance(item, Exception):
                raise item
            return item
        return FakeResponse(200, SNAKE_PAGE)

    def post(self, url, data=None, timeout=None, headers=None,
             allow_redirects=False):
        self.post_calls.append((url, data, timeout, headers, allow_redirects))
        if self.post_queue:
            item = self.post_queue.popleft()
            if isinstance(item, Exception):
                raise item
            return item
        return FakeResponse(302, "")


def router_with(session, **kwargs):
    return I2PRouter("http://127.0.0.1:7657", session=session, **kwargs)


# -- constants -----------------------------------------------------------
if I2P_ROUTER_URL != "http://127.0.0.1:7657":
    err.append(f"I2P_ROUTER_URL is {I2P_ROUTER_URL!r}")
if I2P_HTTP_PROXY != "http://127.0.0.1:4444":
    err.append(f"I2P_HTTP_PROXY is {I2P_HTTP_PROXY!r}")
defaulted = I2PRouter("http://127.0.0.1:7657", session=FakeSession())
if defaulted.http_proxy != I2P_HTTP_PROXY:
    err.append(f"default http_proxy is {defaulted.http_proxy!r}")

# -- nonce() -------------------------------------------------------------
s = FakeSession()
s.queue_get(FakeResponse(200, NONCE_PAGE))
r = router_with(s)
if r.nonce() != "abc123":
    err.append(f"nonce() did not scrape 'abc123': got {r.nonce()!r}")
if s.get_calls[0][0] != "http://127.0.0.1:7657/i2psnark/":
    err.append(f"nonce() fetched the wrong URL: {s.get_calls[0][0]!r}")

s = FakeSession()
s.queue_get(FakeResponse(404, "not found"))
if router_with(s).nonce() is not None:
    err.append("nonce() should return None on a 404")

s = FakeSession()
s.queue_get(FakeResponse(200, "console without any nonce field"))
if router_with(s).nonce() is not None:
    err.append("nonce() should return None when the page has no nonce field")

# -- add_magnet(): success ------------------------------------------------
s = FakeSession()
s.queue_get(FakeResponse(200, NONCE_PAGE))
s.queue_post(FakeResponse(302, ""))
r = router_with(s)
result = r.add_magnet(MAGNET)
if not isinstance(result, MagnetResult):
    err.append(f"add_magnet returned {type(result).__name__}, not MagnetResult")
elif not result.ok or result.detail != "added":
    err.append(f"add_magnet success path returned {result!r}")
if MAGNET not in r.added():
    err.append(f"added() does not contain the magnet after adding: {r.added()!r}")

url, data, timeout, headers, allow_redirects = s.post_calls[0]
if url != "http://127.0.0.1:7657/i2psnark/":
    err.append(f"add_magnet POSTed to {url!r}")
if data.get("action") != "Add Torrent":
    err.append(f"POST action is {data.get('action')!r}")
if data.get("magnet") != MAGNET:
    err.append(f"POST magnet is {data.get('magnet')!r}")
if data.get("nonce") != "abc123":
    err.append(f"POST nonce is {data.get('nonce')!r} (CSRF safeguard broken)")
if allow_redirects is not False:
    err.append("add_magnet must POST with allow_redirects=False")
if headers.get("Referer") != "http://127.0.0.1:7657/i2psnark/":
    err.append(f"POST Referer is {headers.get('Referer')!r}")

# -- add_magnet(): 403 (stale nonce) then 200 -----------------------------
s = FakeSession()
s.queue_get(FakeResponse(200, NONCE_PAGE),
            FakeResponse(200, NONCE_PAGE.replace("abc123", "def456")))
s.queue_post(FakeResponse(403, "Forbidden - invalid nonce"),
             FakeResponse(200, SNAKE_PAGE))
r = router_with(s)
result = r.add_magnet(MAGNET)
if not result.ok:
    err.append(f"403-then-200 should report success, got {result!r}")
if len(s.post_calls) != 2:
    err.append(f"expected 1 retry after 403, saw {len(s.post_calls)} POSTs")
if MAGNET not in r.added():
    err.append("magnet missing from added() after the successful retry")
if s.post_calls[1][1].get("nonce") != "def456":
    err.append("retry did not refresh the CSRF nonce")

# -- add_magnet(): router 200 page carrying an error -----------------------
s = FakeSession()
s.queue_get(FakeResponse(200, NONCE_PAGE))
s.queue_post(FakeResponse(200, "Error adding torrent: duplicate magnet"))
result = router_with(s).add_magnet(MAGNET)
if result.ok or result.detail != "router reported an error":
    err.append(f"error page should be reported as failure, got {result!r}")

# -- add_magnet(): non-magnet input ---------------------------------------
s = FakeSession()
r = router_with(s)
result = r.add_magnet("http://notamagnet")
if result.ok or result.detail != "not a magnet link":
    err.append(f"non-magnet input returned {result!r}")
if s.get_calls or s.post_calls:
    err.append("add_magnet on a non-magnet link must not touch the network")

# -- add_magnet(): unreachable router -------------------------------------
import requests as _requests

s = FakeSession()
s.queue_get(_requests.ConnectionError("refused"))
if router_with(s).nonce() is not None:
    err.append("nonce() should return None when the console GET raises")

s = FakeSession()
s.queue_get(_requests.ConnectionError("refused"))
s.queue_post(_requests.ConnectionError("refused"))
result = router_with(s).add_magnet(MAGNET)
if result.ok or result.detail != "ConnectionError":
    err.append(f"unreachable router should fail, got {result!r}")

s = FakeSession()
s.queue_get(FakeResponse(200, NONCE_PAGE))
s.queue_post(FakeResponse(500, "I2P Router Console - internal error"))
result = router_with(s).add_magnet(MAGNET)
if result.ok or result.detail != "HTTP 500":
    err.append(f"HTTP 500 should fail, got {result!r}")

# -- ready() --------------------------------------------------------------
s = FakeSession()
s.queue_get(FakeResponse(200, "I2P Router Console - testing network ... integrating"))
if router_with(s).ready():
    err.append("ready() is True while the router is integrating")

s = FakeSession()
s.queue_get(FakeResponse(200, "I2P Router Console - Network: running"))
r = router_with(s)
if not r.ready():
    err.append("ready() is False for a running I2P Router Console")
if not r.reachable():
    err.append("reachable() is False for a 200 console page")

s = FakeSession()
s.queue_get(FakeResponse(500, "I2P Router Console - boom"))
if router_with(s).ready():
    err.append("ready() is True on HTTP 500")

s = FakeSession()
s.queue_get(FakeResponse(200, "Some other web server entirely"))
if router_with(s).ready():
    err.append("ready() is True on a page with no console marker")

# -- wait_ready() ---------------------------------------------------------
s = FakeSession()
s.queue_get(FakeResponse(200, "I2P Router Console - starting"))
started = time.monotonic()
if router_with(s).wait_ready(1.0):
    err.append("wait_ready(1.0) returned True for a router that never became ready")
elapsed = time.monotonic() - started
if elapsed > 3.0:
    err.append(f"wait_ready(1.0) took {elapsed:.1f}s (expected ~1s, never hangs)")

s = FakeSession()
s.queue_get(FakeResponse(200, "I2P Router Console - running"))
if not router_with(s).wait_ready(2.0):
    err.append("wait_ready returned False for an already-ready router")

# -- Authorization --------------------------------------------------------
s = FakeSession()
r = I2PRouter("http://127.0.0.1:7657", auth="user:pass", session=s)
if r._headers().get("Authorization") != "Basic user:pass":
    err.append(f"auth='user:pass' produced {r._headers().get('Authorization')!r}")

s = FakeSession()
r = I2PRouter("http://127.0.0.1:7657", auth="Basic xyz", session=s)
if r._headers().get("Authorization") != "Basic xyz":
    err.append("auth='Basic xyz' was not passed through unchanged")

s = FakeSession()
r = I2PRouter("http://127.0.0.1:7657", auth="user:pass", session=s)
s.queue_get(FakeResponse(200, SNAKE_PAGE))
r.reachable()
if s.get_calls[0][2].get("Authorization") != "Basic user:pass":
    err.append("Authorization header missing from the actual GET")

s = FakeSession()
if router_with(s)._headers().get("Authorization") is not None:
    err.append("no-auth client must not send an Authorization header")

# -- status() -------------------------------------------------------------
s = FakeSession()
s.queue_get(FakeResponse(200, "I2P Router Console - running"))
status = router_with(s).status()
if status["router"] != "http://127.0.0.1:7657":
    err.append(f"status()['router'] is {status['router']!r}")
if status["proxy"] != I2P_HTTP_PROXY:
    err.append(f"status()['proxy'] is {status['proxy']!r}")
if status["ready"] is not True:
    err.append(f"status()['ready'] is {status['ready']!r}")

# -- parse_magnet_file() --------------------------------------------------
tmpdir = tempfile.mkdtemp()
path = os.path.join(tmpdir, "magnets.txt")
MAGS = [
    "magnet:?xt=urn:btih:" + "a" * 40,
    "magnet:?xt=urn:btih:" + "b" * 40,
    "magnet:?xt=urn:btih:" + "c" * 40,
]
with open(path, "w") as fh:
    fh.write("# UFONet shared rosters\n")
    fh.write("\n")
    fh.write(MAGS[0] + "\n")
    fh.write("   \n")
    fh.write("# comment inside\n")
    fh.write(MAGS[1] + "\n")
    fh.write(MAGS[0] + "\n")          # duplicate
    fh.write(MAGS[2] + "\n")
    fh.write("#trailing comment\n")
parsed = parse_magnet_file(path)
if parsed != MAGS:
    err.append(f"parse_magnet_file returned {parsed!r}")
if len(set(parsed)) != len(parsed):
    err.append("parse_magnet_file returned duplicates")

if parse_magnet_file(os.path.join(tmpdir, "missing.txt")) != []:
    err.append("parse_magnet_file should return [] for a missing file")
os.remove(path)

print("nonce/add_magnet/ready/wait_ready/auth/status: exercised against FakeSession")
print(f"magnets parsed from a commented, duplicated file: {len(parsed)}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)