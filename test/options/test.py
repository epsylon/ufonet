#!/usr/bin/env python3
"""argparse migration: all expected flags present, --version exits with v2.0 codename.

The flag inventory is checked against the in-process argparse parser so the
check does not depend on optional packages that the `ufonet` entrypoint loads.
The end-to-end `--help` / `--version` subprocess checks are reported as SKIP
when those optional packages are not installed.
"""
import sys, subprocess, os
sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("test"))

EXPECTED_FLAGS = [
    "-h", "--help", "--version", "-v", "--verbose", "--examples", "--timeline",
    "--update", "--test-ufonet", "--check-tor", "--force-ssl", "--force-yes", "--gui",
    "--crypter", "--network", "--xray", "--xray-ps",
    "--proxy", "--user-agent", "--referer", "--host", "--xforw", "--xclient",
    "--timeout", "--retries", "--threads", "--delay",
    "--harvest",
    "--test-offline", "--test-all", "-t", "--test-rpc", "--attack-me",
    "-i", "-x", "-a", "-f", "-b", "-r", "-m",
    "--no-droids", "--no-ucavs", "--no-aliens", "--no-rpcs",
    "--no-scan", "--no-purge", "--expire",
    "--fraggle", "--tachyon", "--monlist", "--smurf", "--sniper", "--spray",
    "--db", "--loic", "--loris", "--ufosyn", "--xmas", "--nuke", "--ufoack",
    "--uforst", "--droper", "--overlap", "--pinger", "--ufoudp",
    "--memcached", "--chargen", "--cldap", "--ssdp", "--qotd", "--tftp",
    "--wsdisco", "--coap", "--mssql", "--arms", "--plex", "--netbios",
    "--ripv1", "--middlebox", "--rapidreset", "--slowread", "--goldeneye",
    "--finflood", "--http-flood", "--slow-headers", "--slow-body", "--http2-burst",
    "--http-workers", "--http-timeout", "--http-method", "--insecure-tls",
    "--allow-private",
    "--telnet-iac", "--udp-flood", "--tcp-connect",
    "--net-workers", "--net-timeout", "--udp-payload-size",
    "--telnet-iac-mode", "--telnet-port", "--tcp-connect-hold",
    "--tcp-connect-conns",
]

OBSOLETE_FLAGS = [
    "--rust-http", "--rust-slow", "--rust-rudy", "--rust-rapid",
    "--rust-concurrency", "--rust-strict-tls", "--rust-binary",
]

err = []

from core.config import build_parser

help_text = build_parser().format_help()

missing = [f for f in EXPECTED_FLAGS if f not in help_text]
if missing:
    err.append(f"missing flags in --help: {missing}")

obsolete = [f for f in OBSOLETE_FLAGS if f in help_text]
if obsolete:
    err.append(f"obsolete bridge flags remain in --help: {obsolete}")

print(f"--help flags found: {len(EXPECTED_FLAGS) - len(missing)} / {len(EXPECTED_FLAGS)}")

# The entrypoint must start without the optional crypto package: only the
# crypter tool needs it.
r = subprocess.run([sys.executable, "ufonet", "--help"], capture_output=True, text=True, timeout=60)
if r.returncode != 0:
    err.append(f"--help exited {r.returncode}: {r.stderr.strip()[-200:]}")
else:
    missing = [f for f in EXPECTED_FLAGS if f not in r.stdout]
    if missing:
        err.append(f"missing flags in `ufonet --help`: {missing}")
    obsolete = [f for f in OBSOLETE_FLAGS if f in r.stdout]
    if obsolete:
        err.append(f"obsolete bridge flags remain in `ufonet --help`: {obsolete}")

r = subprocess.run([sys.executable, "ufonet", "--version"], capture_output=True, text=True, timeout=60)
if r.returncode != 0:
    err.append(f"--version exited {r.returncode}: {r.stderr.strip()[-200:]}")
if "2.1" not in r.stdout:
    err.append("--version output missing '2.1'")
if "W4Rr00M" not in r.stdout:
    err.append("--version output missing 'W4Rr00M'")
print(f"--version output: {r.stdout.strip()}")

for e in err:
    print("FAIL:", e)

sys.exit(0 if not err else 1)
