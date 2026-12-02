#!/usr/bin/env python3
"""Regression tests for UFONet's direct native HTTP attack modules."""
import contextlib
import io
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.mods._http_attack import (  # noqa: E402
    AttackError,
    AttackStats,
    bounded_float,
    bounded_int,
    parse_target,
    resolve_target,
)
from core.mods.http2_rapid import (  # noqa: E402
    HTTP2RAPID,
    encode_frame,
    encode_hpack_integer,
    encode_hpack_string,
    encode_request_headers,
    encode_rst_stream,
)
from core.mods.httpflood import HTTPFLOOD  # noqa: E402
from core.mods.rudy_slow import RUDYSLOW  # noqa: E402
from core.mods.slowloris import SLOWLORIS  # noqa: E402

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


# Target parsing
parsed = parse_target("https://example.com:8443/a/path?x=1")
check(parsed.host == "example.com", "hostname was not parsed")
check(parsed.port == 8443, "port was not parsed")
check(parsed.use_ssl is True, "HTTPS scheme was not detected")
check(parsed.path == "/a/path?x=1", "path/query was not retained")
check(parsed.authority == "example.com:8443", "non-default authority port missing")

parsed = parse_target("http://[2001:db8::1]:8080/")
check(parsed.host == "2001:db8::1", "IPv6 hostname was not parsed")
check(parsed.authority == "[2001:db8::1]:8080", "IPv6 authority was not bracketed")

rejects(lambda: parse_target(""), "empty target accepted")
rejects(lambda: parse_target("ftp://example.com/"), "non-HTTP scheme accepted")
rejects(lambda: parse_target("http://user:pass@example.com/"), "userinfo accepted")
rejects(lambda: parse_target("http://example.com/#fragment"), "fragment accepted")
rejects(lambda: parse_target("http://example.com/\r\nX-Test: 1"), "CRLF accepted")
rejects(lambda: parse_target("http://example.com:99999/"), "invalid port accepted")

# Private/special targets require an explicit lab opt-in.
rejects(
    lambda: resolve_target(parse_target("http://127.0.0.1/")),
    "loopback target accepted without explicit opt-in",
)
allowed = resolve_target(parse_target("http://127.0.0.1/"), allow_private=True)
check(bool(allowed.addresses), "private target opt-in did not resolve")

# Numeric bounds
check(bounded_int(5, "value", 1, 10) == 5, "valid integer rejected")
rejects(lambda: bounded_int(0, "value", 1, 10), "zero integer accepted")
rejects(lambda: bounded_int(11, "value", 1, 10), "large integer accepted")
check(bounded_float(0.5, "value", 0.1, 1.0) == 0.5, "valid float rejected")
rejects(lambda: bounded_float(2.0, "value", 0.1, 1.0), "large float accepted")

# HPACK and HTTP/2 frame encoding
check(encode_hpack_integer(10, 4) == b"\x0a", "HPACK integer prefix failed")
check(encode_hpack_integer(15, 4) == b"\x0f\x00", "HPACK integer prefix boundary failed")
check(encode_hpack_integer(16, 4) == b"\x0f\x01", "HPACK integer continuation failed")
check(encode_hpack_integer(127, 7) == b"\x7f\x00", "HPACK 7-bit boundary failed")
check(encode_hpack_integer(128, 7) == b"\x7f\x01", "HPACK 7-bit continuation failed")
check(encode_hpack_string("abc") == b"\x03abc", "HPACK string encoding failed")

headers = encode_request_headers("http", "/", "example.com")
check(headers.startswith(b"\x82\x86\x84\x01\x0bexample.com"), "HTTP HPACK static fields failed")
https_headers = encode_request_headers("https", "/x", "example.com:443")
check(https_headers.startswith(b"\x82\x87"), "HTTPS scheme HPACK failed")
check(b"\x04\x02/x" in https_headers, "custom path HPACK failed")

frame = encode_frame(0x01, 0x05, 1, b"abc")
check(frame == b"\x00\x00\x03\x01\x05\x00\x00\x00\x01abc", "HTTP/2 frame encoding failed")
rst = encode_rst_stream(3)
check(rst[3:9] == b"\x03\x00\x00\x00\x00\x03", "RST_STREAM header failed")
check(rst[9:] == b"\x00\x00\x00\x08", "RST_STREAM error code is not CANCEL")

# Module imports and constructor validation.
for module_name, class_name in (
    ("core.mods.httpflood", "HTTPFLOOD"),
    ("core.mods.slowloris", "SLOWLORIS"),
    ("core.mods.rudy_slow", "RUDYSLOW"),
    ("core.mods.http2_rapid", "HTTP2RAPID"),
):
    try:
        module = __import__(module_name, fromlist=[class_name])
        check(hasattr(module, class_name), module_name + " class missing")
    except Exception as exc:
        errors.append("%s import failed: %s" % (module_name, exc))

rejects(lambda: HTTPFLOOD(concurrency=0), "HTTPFLOOD accepted zero workers")
rejects(lambda: SLOWLORIS(timeout=0), "SLOWLORIS accepted zero timeout")
rejects(lambda: RUDYSLOW(content_length=0), "RUDYSLOW accepted zero content length")
rejects(lambda: HTTP2RAPID(burst_size=0), "HTTP2RAPID accepted zero burst size")

# Thread-safe stats.
stats = AttackStats()
stats.increment("sent")
stats.increment("sent", 2)
check(stats.get("sent") == 3, "AttackStats counter failed")
check(stats.snapshot().get("sent") == 3, "AttackStats snapshot failed")

# Local HTTP integration: no external network, verifies requests were sent.
class CountingHandler(BaseHTTPRequestHandler):
    count = 0

    def do_GET(self):
        CountingHandler.count += 1
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, _format, *_args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), CountingHandler)
server_thread = threading.Thread(target=server.serve_forever, daemon=True)
server_thread.start()
try:
    target = "http://127.0.0.1:%d/native-test" % server.server_port
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        result = HTTPFLOOD(
            concurrency=2,
            timeout=2,
            allow_private=True,
        ).attacking(target, 1)
    check(result is True, "HTTPFLOOD local run did not complete")
    check(CountingHandler.count > 0, "HTTPFLOOD sent no local requests")
    check("sent=" in output.getvalue(), "HTTPFLOOD summary missing counters")
finally:
    server.shutdown()
    server.server_close()
    server_thread.join(timeout=2)

# End-to-end dispatcher check: the CLI must launch each native module against
# a local target and report it as launched/completed.
import subprocess  # noqa: E402

e2e_server = ThreadingHTTPServer(("127.0.0.1", 0), CountingHandler)
e2e_thread = threading.Thread(target=e2e_server.serve_forever, daemon=True)
e2e_thread.start()
try:
    e2e_target = "http://127.0.0.1:%d/e2e" % e2e_server.server_port
    for flag, label in (
        ("--http-flood", "HTTPFLOOD"),
        ("--slow-headers", "SLOWLORIS"),
        ("--slow-body", "RUDYSLOW"),
        ("--http2-burst", "HTTP2RAPID"),
    ):
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "ufonet"),
                    "-m",
                    e2e_target,
                    flag,
                    "1",
                    "--allow-private",
                    "--http-workers",
                    "2",
                ],
                capture_output=True,
                text=True,
                timeout=90,
                cwd=str(ROOT),
            )
        except subprocess.TimeoutExpired:
            errors.append("%s dispatcher run timed out" % flag)
            continue
        if result.returncode != 0:
            errors.append(
                "%s dispatcher run exited %d: %s"
                % (flag, result.returncode, result.stderr.strip()[-300:])
            )
            continue
        if "[%s] Ready:" % label not in result.stdout:
            errors.append("%s dispatcher run did not start the module" % flag)
        if "launched:" not in result.stdout:
            errors.append("%s dispatcher run produced no launch summary" % flag)
finally:
    e2e_server.shutdown()
    e2e_server.server_close()
    e2e_thread.join(timeout=2)

# The subprocess bridge and its CLI must not remain in the public framework.
check(not (ROOT / "core" / "mods" / "rustdo.py").exists(), "bridge module still exists")
from core.config import build_parser, parse_args  # noqa: E402

native_options = parse_args([
    "-m",
    "http://example.com",
    "--http-flood",
    "5",
    "--slow-headers",
    "6",
    "--slow-body",
    "7",
    "--http2-burst",
    "8",
])
check(native_options.http_flood == 5, "native HTTP flood option was not parsed")
check(native_options.slow_headers == 6, "native slow-header option was not parsed")
check(native_options.slow_body == 7, "native slow-body option was not parsed")
check(native_options.http2_burst == 8, "native HTTP/2 option was not parsed")

help_text = build_parser().format_help()
for removed_flag in (
    "--rust-http",
    "--rust-slow",
    "--rust-rudy",
    "--rust-rapid",
    "--rust-concurrency",
    "--rust-strict-tls",
    "--rust-binary",
):
    check(removed_flag not in help_text, "obsolete bridge flag remains: " + removed_flag)

print("Native HTTP module checks: %s" % ("OK" if not errors else "FAILED"))
for error in errors:
    print("FAIL:", error)
sys.exit(0 if not errors else 1)
