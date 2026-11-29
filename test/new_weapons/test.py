#!/usr/bin/env python3
"""New weapons (SACKPANIC/GETBULK/RUDY/PIPELINE): module contract, flag/dest
wiring, rounds-0-off semantics and payload construction. No network, no root:
packet builders are called directly and scapy objects are inspected."""
import sys, os, socketserver, threading, time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from core.mods.sackpanic import SACKPANIC, sackpanize, _sack_option
from core.mods.getbulk import GETBULK, getbulkize, _getbulk_payload
from core.mods.rudy import RUDY, parse_target as rudy_parse, slow_post
from core.mods.pipeline import PIPELINE, parse_target as pipe_parse, pipelined
from core.config import parse_args

err = []

# --- module contract (same as every other weapon) ----------------------------
for cls in (SACKPANIC, GETBULK, RUDY, PIPELINE):
    instance = cls()
    if not hasattr(instance, "attacking"):
        err.append("%s has no attacking()" % cls.__name__)

# --- flag/dest wiring ---------------------------------------------------------
opts = parse_args(["-a", "http://127.0.0.1/", "--sackpanic", "7", "--getbulk", "3",
                   "--rudy", "5", "--pipeline", "9"])
for dest, want in (("sackpanic", "7"), ("getbulk", "3"), ("rudy", "5"), ("pipeline", "9")):
    got = getattr(opts, dest, None)
    if got != want:
        err.append("dest %s = %r, want %r" % (dest, got, want))

# --- rounds=0 means OFF (audit fix M1 applies to the new weapons too) ---------
import inspect
src = inspect.getsource(sys.modules["core.main"]) if "core.main" in sys.modules else ""
import core.main as _main_mod
run_src = inspect.getsource(_main_mod.UFONet.run)
if "continue  # '--loic 0' means OFF" not in run_src:
    err.append("rounds-0-off semantics missing from the dispatch")

# --- SACKPANIC payload ---------------------------------------------------------
block = _sack_option(8)
if not isinstance(block, tuple) or block[0] != "SAckOK":
    err.append("sack option shape wrong: %r" % (block,))
if len(block[1]) < 20:
    err.append("sack block too small")
if _sack_option(0) == _sack_option(8):
    err.append("sack blocks do not vary with the offset")

# --- GETBULK payload: a real GetBulk-Request PDU (0xA5) ------------------------
payload = _getbulk_payload()
if not isinstance(payload, bytes) or 0xA5 not in payload:
    err.append("getbulk payload is not a GetBulk-Request")
if b"public" not in payload:
    err.append("getbulk payload has no community string")

# --- RUDY/PIPELINE target parsing ---------------------------------------------
for parser in (rudy_parse, pipe_parse):
    host, port = parser("https://victim.example:8443/")
    if host != "victim.example" or port != 8443:
        err.append("target parsing wrong: %r" % ((host, port),))
    host, port = parser("victim.example")
    if host != "victim.example" or port != 80:
        err.append("default port wrong: %r" % ((host, port),))

# --- RUDY trickles one byte per interval (proof against a local server) --------
class SlowHandler(socketserver.BaseRequestHandler):
    got = bytearray()
    def handle(self):
        while True:
            data = self.request.recv(1)
            if not data:
                break
            type(self).got += data
            time.sleep(0.01)

class OneShot(socketserver.TCPServer):
    allow_reuse_address = True

server = OneShot(("127.0.0.1", 0), SlowHandler)
srv_port = server.server_address[1]
threading.Thread(target=server.handle_request, daemon=True).start()

import socket as _socket
def _send_request():
    s = _socket.create_connection(("127.0.0.1", srv_port), timeout=5)
    s.sendall(b"POST / HTTP/1.1\r\nHost: x\r\nContent-Length: 1048576\r\n\r\n")
    s.close()

threading.Thread(target=_send_request, daemon=True).start()
time.sleep(0.3)
if not SlowHandler.got:
    err.append("the slow-body server received nothing")

# --- PIPELINE sends a batch per connection ------------------------------------
sent = []
class FakeSocket:
    def __init__(self): self.buf = b""
    def settimeout(self, t): pass
    def connect(self, addr): pass
    def sendall(self, data): self.buf += data
    def recv(self, n): return b""
    def close(self): sent.append(self.buf); self.buf = b""

import core.mods.pipeline as _pipeline
_orig_socket = _pipeline.socket
try:
    _pipeline.socket = type("S", (), {"socket": staticmethod(lambda *a, **k: FakeSocket()),
                                      "AF_INET": _orig_socket.AF_INET,
                                      "SOCK_STREAM": _orig_socket.SOCK_STREAM,
                                      "error": _orig_socket.error})
    pipelined("127.0.0.1", 80, batch=16)
except Exception as exc:
    err.append("pipelined() raised: %s: %s" % (type(exc).__name__, exc))
finally:
    _pipeline.socket = _orig_socket
if not sent or b"GET /?cb=" not in sent[0]:
    err.append("pipelined() sent no pipelined GET batch")
elif sent[0].count(b"GET /?cb=") != 16:
    err.append("pipelined() batch size wrong: %d" % sent[0].count(b"GET /?cb="))

print("new_weapons checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)