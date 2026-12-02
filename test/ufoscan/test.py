#!/usr/bin/env python3
"""ufoscan.scan: a batch sr() maps SYN-ACK (0x12) -> open port, RST-ACK (0x14) -> closed; no reply -> neither."""
import sys, os
sys.path.insert(0, os.path.abspath("test"))
from _lib.deps import require

require("scapy", "the SYN scanner needs the optional scapy package")

from core.tools import ufoscan

err = []

class FakeTCP:
    def __init__(self, dport=0, sport=0, flags=0):
        self.dport = dport
        self.sport = sport
        self.flags = flags

class FakePkt:
    def __init__(self, tcp):
        self._tcp = tcp
    def haslayer(self, layer):
        return True
    def getlayer(self, layer):
        return self._tcp

def probe(dport):
    return FakePkt(FakeTCP(dport=dport, sport=40000))

def reply(flags):
    return FakePkt(FakeTCP(flags=flags))

orig_sr = ufoscan.sr
orig_send = ufoscan.send
try:
    ufoscan.send = lambda *a, **k: None

    ufoscan.sr = lambda *a, **k: ([(probe(80), reply(0x12)), (probe(22), reply(0x14))], [(probe(81), None)])
    openp, closed = ufoscan.scan("203.0.113.5", [22, 80, 81])
    if openp != [80]:
        err.append(f"SYN-ACK should open only port 80: {openp}")
    if closed != 1:
        err.append(f"RST-ACK should count one closed: {closed}")

    ufoscan.sr = lambda *a, **k: ([], [(probe(80), None)])
    openp, closed = ufoscan.scan("203.0.113.5", [80])
    if openp or closed:
        err.append(f"no reply should open/close nothing: open={openp} closed={closed}")
finally:
    ufoscan.sr = orig_sr
    ufoscan.send = orig_send

print(f"ufoscan scan: {'OK' if not err else 'FAILED'}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
