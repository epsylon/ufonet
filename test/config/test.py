#!/usr/bin/env python3
"""core/config.py holds the CLI definition; core/options.py delegates to it."""
import contextlib
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.exists(os.path.join(ROOT, "botnet", "zombies.txt")):
    os.chdir(ROOT) # botnet/data files are read with relative paths
sys.path.insert(0, ROOT)

import argparse

from core import config

BANNER_TAG = '{(D)enial(OFF)ensive(S)ervice[ToolKit]}-{by_(io=psy+/03c8.net)}'
MOTTO_TAG = '8======D  $1nce: 2013 <-'
ART_TAG = "888     888 8888888888 .d88888b.  888b    888          888    "

err = []


def capture(func, *args):
    """Run func capturing stdout; returns (result, printed_text)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = func(*args)
    return res, buf.getvalue()


def line_count(path):
    with open(path) as f:
        return len(f.readlines())


# --- 1. empty argv -> banner + False --------------------------------------
options, out = capture(config.parse_args, [])
if options is not False:
    err.append(f"parse_args([]) returned {options!r}, expected False")
for tag in (BANNER_TAG, MOTTO_TAG, ART_TAG):
    if tag not in out:
        err.append(f"banner missing tag: {tag!r}")
if out.count("=" * 75) < 2:
    err.append("banner missing '='*75 separators")

# --- 2. real flag -> namespace --------------------------------------------
options, out = capture(config.parse_args, ["-a", "http://x"])
if out:
    err.append("parse_args(['-a', ...]) printed a banner")
if not isinstance(options, argparse.Namespace):
    err.append(f"parse_args(['-a','http://x']) returned {type(options).__name__}")
else:
    if options.target != "http://x":
        err.append(f"options.target == {options.target!r}")
    if options.timeout is not None:
        err.append(f"options.timeout == {options.timeout!r}, expected None (default)")
    if options.rounds is not None:
        err.append(f"options.rounds == {options.rounds!r}, expected None (default)")

# --- 3. --version exits ---------------------------------------------------
raised = False
buf = io.StringIO()
try:
    with contextlib.redirect_stdout(buf):
        config.parse_args(["--version"])
except SystemExit:
    raised = True
if not raised:
    err.append("parse_args(['--version']) did not raise SystemExit")
if "2.0" not in buf.getvalue() or "R3DST4R" not in buf.getvalue():
    err.append(f"--version output unexpected: {buf.getvalue()!r}")

# --- 4. help text ---------------------------------------------------------
parser = config.build_parser()
help_text = parser.format_help()
for token in ("-a", "[DDoS] attack a target", "*Extra Attack(s)*", "-r ROUNDS",
              "usage:", "*Tools*", "*Research Target*"):
    if token not in help_text:
        err.append(f"format_help() missing {token!r}")
if parser.prog != "./ufonet":
    err.append(f"parser.prog == {parser.prog!r}")

for attr, path in [
    ("zombies", "botnet/zombies.txt"), ("aliens", "botnet/aliens.txt"),
    ("droids", "botnet/droids.txt"), ("ucavs", "botnet/ucavs.txt"),
    ("rpcs", "botnet/rpcs.txt"), ("dnss", "botnet/dns.txt"),
    ("ntps", "botnet/ntp.txt"), ("snmps", "botnet/snmp.txt"),
    ("dorks", "botnet/dorks.txt"), ("nodes", "data/nodes.txt"),
    ("globalnet", "data/globalnet.txt"),
]:
    value = getattr(parser, attr, None)
    if not isinstance(value, int):
        err.append(f"parser.{attr} == {value!r}, expected int")
    elif value != line_count(path):
        err.append(f"parser.{attr} == {value}, != lines of {path} ({line_count(path)})")
if not isinstance(parser.total_botnet, str):
    err.append("parser.total_botnet is not a str")
if int(parser.total_botnet) != sum(int(getattr(parser, a)) for a in
                                   ("zombies", "aliens", "droids", "ucavs", "rpcs", "dnss", "ntps", "snmps")):
    err.append(f"parser.total_botnet == {parser.total_botnet} does not match the sum")

# --- 5. core/options.py delegates -----------------------------------------
from core.options import UFONetOptions

p = UFONetOptions()
res, out = capture(p.get_options, [])
if res is not False:
    err.append(f"UFONetOptions().get_options([]) returned {res!r}, expected False")
if BANNER_TAG not in out:
    err.append("UFONetOptions().get_options([]) banner missing tag")
if not isinstance(p.zombies, int):
    err.append(f"p.zombies == {p.zombies!r}, expected int")
elif p.zombies != line_count("botnet/zombies.txt"):
    err.append(f"p.zombies == {p.zombies}, != lines of botnet/zombies.txt")

ns = p.get_options(["-a", "http://x"])
if getattr(ns, "target", None) != "http://x":
    err.append(f"UFONetOptions().get_options(['-a','http://x']).target == {getattr(ns, 'target', None)!r}")

# the wrapper must expose the very same parser definition
if p.format_help() != help_text:
    err.append("UFONetOptions().format_help() differs from build_parser().format_help()")
if p.description != parser.description or p.motto != parser.motto or p.version != parser.version:
    err.append("UFONetOptions() description/motto/version differ from build_parser()")

for e in err:
    print("FAIL:", e)

print(f"banner_tag={BANNER_TAG[:20]}... | zombies={getattr(p, 'zombies', None)} "
      f"| total_botnet={parser.total_botnet} | errors={len(err)}")
sys.exit(0 if not err else 1)