#!/usr/bin/env python3
"""Unit tests for the taken/adapted attack modules without their own test dir.

The slow HTTP mods (rudy/pipeline) do a single local connection against
127.0.0.1 and must run to completion. The native mods (dukenuke/telnetiac/
ultraudp) must REFUSE a private/loopback target by default (scope guard), so
attacking('127.0.0.1') is expected to raise on them. Also checks clean import,
class presence, instantiation and parse_target() host/port parsing.
"""
import sys, io, contextlib

TAKEN = [
    ("rudy",      "RUDY"),
    ("pipeline",  "PIPELINE"),
    ("dukenuke",  "DUKENUKE"),
    ("telnetiac", "TELNETIAC"),
    ("ultraudp",  "ULTRAUDP"),
]
GUARDED = {"dukenuke", "telnetiac", "ultraudp"}  # refuse private/loopback by default

err = []
ok = 0

for modname, classname in TAKEN:
    try:
        mod = __import__("core.mods." + modname, fromlist=[classname])
    except Exception as e:
        err.append(modname + ": import failed -> " + type(e).__name__ + ": " + str(e))
        continue
    cls = getattr(mod, classname, None)
    if cls is None:
        err.append(modname + ": missing class " + classname)
        continue
    try:
        inst = cls()
    except Exception as e:
        err.append(modname + ": instantiation failed -> " + type(e).__name__ + ": " + str(e))
        continue
    buf = io.StringIO()
    raised = None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            inst.attacking("127.0.0.1", 1)
    except SystemExit:
        raised = "SystemExit"
    except Exception as e:
        raised = e
    if modname in GUARDED:
        if raised is not None and raised != "SystemExit" and "private" in str(raised).lower():
            ok += 1
        elif raised is None:
            err.append(modname + ": expected refusal of loopback target, but attacking() completed")
        else:
            err.append(modname + ": unexpected -> " + type(raised).__name__ + ": " + str(raised))
    else:
        if raised is None or raised == "SystemExit":
            ok += 1
        else:
            err.append(modname + ": attacking() raised -> " + type(raised).__name__ + ": " + str(raised))

from core.mods.rudy import parse_target as rudy_pt
from core.mods.pipeline import parse_target as pipe_pt

cases = [
    ("http://example.com/path",   ("example.com", 80)),
    ("https://example.com",       ("example.com", 443)),
    ("http://example.com:8080/x", ("example.com", 8080)),
    ("example.com:1234",          ("example.com", 1234)),
]
for pt, label in ((rudy_pt, "rudy"), (pipe_pt, "pipeline")):
    for url, expected in cases:
        got = pt(url)
        if got != expected:
            err.append(label + ".parse_target(" + repr(url) + ") -> " + str(got) + ", expected " + str(expected))
        else:
            ok += 1

if err:
    print("[FAIL] taken_mods:")
    for e in err:
        print("  - " + e)
    sys.exit(1)
print("[OK] taken_mods: " + str(ok) + " checks passed")
