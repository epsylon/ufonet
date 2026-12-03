#!/usr/bin/env python3
"""Regression tests for UFONet's native network attack modules.

The three modules covered here (TELNETIAC, UDPFLOOD, TCPCONNECT) are direct
Python ports.  These checks exercise them against local loopback servers, so
no external network is involved.
"""
import contextlib
import io
import os
import socket
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.mods._attack_common import (  # noqa: E402
    AttackError,
    AttackStats,
    bounded_float,
    bounded_int,
    is_blocked_address,
    parse_host_port,
    resolve_addresses,
)
from core.mods.tcpconnect import TCPCONNECT  # noqa: E402
from core.mods.telnetiac import (  # noqa: E402
    DO,
    DONT,
    IAC,
    NOP,
    SB,
    SE,
    TELNETIAC,
    WILL,
    build_combined_payload,
    build_nop_interleave,
    build_payload,
    build_sb_bomb,
    build_will_do_storm,
)
from core.mods.udpflood import UDPFLOOD  # noqa: E402

errors = []


def check(condition, message):
    if not condition:
        errors.append(message)


def rejects(callable_, message):
    try:
        callable_()
    except (AttackError, ValueError, TypeError):
        return
    errors.append(message)


# ---------------------------------------------------------------- helpers ---
check(bounded_int(5, "value", 1, 10) == 5, "valid integer rejected")
rejects(lambda: bounded_int(0, "value", 1, 10), "zero integer accepted")
rejects(lambda: bounded_int(11, "value", 1, 10), "large integer accepted")
check(bounded_float(0.5, "value", 0.1, 1.0) == 0.5, "valid float rejected")
rejects(lambda: bounded_float(2.0, "value", 0.1, 1.0), "large float accepted")

check(is_blocked_address("127.0.0.1"), "loopback address not blocked")
check(is_blocked_address("10.0.0.1"), "private address not blocked")
check(is_blocked_address("169.254.169.254"), "link-local metadata not blocked")
check(not is_blocked_address("8.8.8.8"), "public address wrongly blocked")

host, port = parse_host_port("http://example.com:8443/path")
check(host == "example.com", "hostname not parsed")
check(port == 8443, "port not parsed")
host, port = parse_host_port("example.com")
check(host == "example.com" and port == 80, "bare host not parsed")
host, port = parse_host_port("example.com", 23)
check(host == "example.com" and port == 23, "default port not applied")
rejects(lambda: parse_host_port(""), "empty target accepted")
rejects(lambda: parse_host_port("example.com:99999"), "invalid port accepted")

# Private targets need an explicit opt-in.
rejects(
    lambda: resolve_addresses("127.0.0.1", 80),
    "loopback target accepted without explicit opt-in",
)
allowed = resolve_addresses("127.0.0.1", 80, allow_private=True)
check(bool(allowed), "private target opt-in did not resolve")

# ------------------------------------------------------ telnet IAC payload ---
storm = build_will_do_storm()
check(storm.count(bytes([IAC])) > 0, "WILL/DO storm has no IAC bytes")
check(bytes([IAC, WILL, 24]) in storm, "WILL TERMINAL-TYPE missing from storm")
check(bytes([IAC, DO, 24]) in storm, "DO TERMINAL-TYPE missing from storm")
check(bytes([IAC, DONT, 24]) in storm, "DONT missing from storm")

bomb = build_sb_bomb()
check(bytes([IAC, SB]) in bomb, "SB bomb has no sub-negotiation")
check(bomb.count(bytes([IAC, SB])) >= 3, "SB bomb opens too few sub-negotiations")
# The bomb must contain at least one sub-negotiation that never terminates.
check(bytes([IAC, SB, 31]) in bomb, "unterminated NAWS sub-negotiation missing")
check(bytes([IAC, SB, 24, 0]) in bomb, "unterminated TERMINAL-TYPE missing")

nop = build_nop_interleave()
check(bytes([IAC, NOP]) in nop, "NOP interleave has no NOP bytes")
check(nop.count(bytes([IAC, NOP])) >= 64, "NOP interleave too short")

combined = build_combined_payload()
check(len(combined) > len(storm), "combined payload is not larger than the storm")
check(bytes([IAC, SB]) in combined, "combined payload has no sub-negotiation")
check(bytes([IAC, NOP]) in combined, "combined payload has no NOP bytes")

check(build_payload("storm") == storm, "build_payload(storm) mismatch")
check(build_payload("sb") == bomb, "build_payload(sb) mismatch")
check(build_payload("nop") == nop, "build_payload(nop) mismatch")
check(build_payload("combined") == combined, "build_payload(combined) mismatch")
rejects(lambda: build_payload("nope"), "invalid IAC mode accepted")

# -------------------------------------------------------- module contracts ---
rejects(lambda: TELNETIAC(concurrency=0), "TELNETIAC accepted zero workers")
rejects(lambda: TELNETIAC(mode="nope"), "TELNETIAC accepted an invalid mode")
rejects(lambda: TELNETIAC(port=0), "TELNETIAC accepted port 0")
rejects(lambda: TELNETIAC(port=99999), "TELNETIAC accepted an invalid port")
rejects(lambda: UDPFLOOD(concurrency=0), "UDPFLOOD accepted zero workers")
rejects(lambda: UDPFLOOD(payload_size=0), "UDPFLOOD accepted a zero payload")
rejects(lambda: UDPFLOOD(payload_size=999999), "UDPFLOOD accepted an oversized payload")
rejects(lambda: TCPCONNECT(concurrency=0), "TCPCONNECT accepted zero workers")
rejects(lambda: TCPCONNECT(hold_seconds=0), "TCPCONNECT accepted a zero hold")

for module_name, class_name in (
    ("core.mods.telnetiac", "TELNETIAC"),
    ("core.mods.udpflood", "UDPFLOOD"),
    ("core.mods.tcpconnect", "TCPCONNECT"),
):
    try:
        module = __import__(module_name, fromlist=[class_name])
        check(hasattr(module, class_name), module_name + " class missing")
    except Exception as exc:
        errors.append("%s import failed: %s" % (module_name, exc))

# ------------------------------------------------------ local integration ---
# A loopback TCP server that accepts connections and records the bytes.
received = []
server_ready = threading.Event()


class _Handler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(64)
        self.port = self.sock.getsockname()[1]
        self.stop = False

    def run(self):
        server_ready.set()
        while not self.stop:
            try:
                self.sock.settimeout(0.2)
                conn, _addr = self.sock.accept()
            except (socket.timeout, OSError):
                continue
            try:
                conn.settimeout(0.5)
                data = conn.recv(4096)
                if data:
                    received.append(data)
            except OSError:
                pass
            finally:
                try:
                    conn.close()
                except OSError:
                    pass

    def close(self):
        self.stop = True
        try:
            self.sock.close()
        except OSError:
            pass


server = _Handler()
server.start()
server_ready.wait(5)

# TELNETIAC against the local server.
output = io.StringIO()
try:
    with contextlib.redirect_stdout(output):
        result = TELNETIAC(
            concurrency=2,
            timeout=2,
            mode="combined",
            port=server.port,
            allow_private=True,
        ).attacking("127.0.0.1", 1)
    check(result is True, "TELNETIAC local run did not complete")
    deadline = time.time() + 3
    while not received and time.time() < deadline:
        time.sleep(0.05)
    check(bool(received), "TELNETIAC sent no bytes to the local server")
    if received:
        check(b"\xff" in received[0], "TELNETIAC payload has no IAC byte")
    check("Ready:" in output.getvalue(), "TELNETIAC summary missing readiness line")
    check("Complete:" in output.getvalue(), "TELNETIAC summary missing completion line")
finally:
    server.close()

# UDPFLOOD against a local UDP socket.
udp_server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp_server.bind(("127.0.0.1", 0))
udp_server.settimeout(3)
udp_port = udp_server.getsockname()[1]
datagrams = []
udp_ready = threading.Event()


def _udp_reader():
    udp_ready.set()
    try:
        while True:
            data, _addr = udp_server.recvfrom(65535)
            datagrams.append(data)
    except (socket.timeout, OSError):
        pass


udp_thread = threading.Thread(target=_udp_reader, daemon=True)
udp_thread.start()
udp_ready.wait(5)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        result = UDPFLOOD(
            concurrency=2,
            timeout=2,
            payload_size=64,
            allow_private=True,
        ).attacking("127.0.0.1:%d" % udp_port, 1)
    check(result is True, "UDPFLOOD local run did not complete")
    deadline = time.time() + 3
    while not datagrams and time.time() < deadline:
        time.sleep(0.05)
    check(bool(datagrams), "UDPFLOOD sent no datagrams to the local socket")
    if datagrams:
        check(len(datagrams[0]) == 64, "UDPFLOOD payload size was not honoured")
finally:
    udp_server.close()

# TCPCONNECT against the local server.
received.clear()
tcp_server = _Handler()
tcp_server.start()
server_ready.wait(5)
try:
    with contextlib.redirect_stdout(io.StringIO()):
        result = TCPCONNECT(
            concurrency=2,
            timeout=2,
            hold_seconds=1,
            allow_private=True,
        ).attacking("127.0.0.1:%d" % tcp_server.port, 1)
    check(result is True, "TCPCONNECT local run did not complete")
    check(bool(received), "TCPCONNECT sent no request to the local server")
    if received:
        check(received[0].startswith(b"GET "), "TCPCONNECT did not send an HTTP request")
finally:
    tcp_server.close()

# The private-target guard must hold for the network modules too.
rejects(
    lambda: UDPFLOOD(allow_private=False).attacking("127.0.0.1:9", 1),
    "UDPFLOOD accepted a loopback target without the opt-in",
)
rejects(
    lambda: TELNETIAC(allow_private=False).attacking("127.0.0.1", 1),
    "TELNETIAC accepted a loopback target without the opt-in",
)
rejects(
    lambda: TCPCONNECT(allow_private=False).attacking("127.0.0.1", 1),
    "TCPCONNECT accepted a loopback target without the opt-in",
)

# Thread-safe stats.
stats = AttackStats()
stats.increment("sent")
stats.increment("sent", 2)
check(stats.get("sent") == 3, "AttackStats counter failed")
check(stats.snapshot().get("sent") == 3, "AttackStats snapshot failed")

# The CLI must expose the three new weapons.
from core.config import build_parser, parse_args  # noqa: E402

options = parse_args([
    "-m",
    "http://example.com",
    "--telnet-iac",
    "5",
    "--udp-flood",
    "6",
    "--tcp-connect",
    "7",
])
check(options.telnet_iac == 5, "telnet-iac option was not parsed")
check(options.udp_flood == 6, "udp-flood option was not parsed")
check(options.tcp_connect == 7, "tcp-connect option was not parsed")
check(options.net_workers == 32, "net-workers default changed")
check(options.telnet_iac_mode == "combined", "telnet-iac-mode default changed")

help_text = build_parser().format_help()
for flag in (
    "--telnet-iac",
    "--udp-flood",
    "--tcp-connect",
    "--net-workers",
    "--net-timeout",
    "--udp-payload-size",
    "--telnet-iac-mode",
    "--telnet-port",
    "--tcp-connect-hold",
    "--tcp-connect-conns",
):
    check(flag in help_text, "flag missing from --help: " + flag)

print("Native network module checks: %s" % ("OK" if not errors else "FAILED"))
for error in errors:
    print("FAIL:", error)
sys.exit(0 if not errors else 1)
