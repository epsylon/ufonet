#!/usr/bin/env python3
"""Regression tests for the hardened legacy HTTP weapons.

The legacy count-based weapons (GOLDENEYE, LOIC, LORIS, RUDY, PIPELINE,
SLOWREAD) keep their original flags and semantics, but their transport was
rewritten:

  * TLS is verified by default and ``--insecure-tls`` is an explicit
    lab-only opt-out,
  * private / loopback / link-local / cloud-metadata targets are rejected
    unless the operator explicitly opts in,
  * every socket they open is closed again,
  * no request loop runs forever.

These checks run entirely against local loopback servers.
"""
import contextlib
import io
import os
import ssl
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "test"))

from _lib.local_target import http_target  # noqa: E402

from core.mods._http_attack import (  # noqa: E402
    AttackError,
    make_tls_context,
)
from core.mods.goldeneye import GOLDENEYE, meteorize  # noqa: E402
from core.mods.loic import LOIC, ionize  # noqa: E402
from core.mods.loris import LORIS  # noqa: E402
from core.mods.pipeline import PIPELINE  # noqa: E402
from core.mods.rapidreset import RAPIDRESET  # noqa: E402
from core.mods.rudy import RUDY  # noqa: E402
from core.mods.slowread import SLOWREAD  # noqa: E402

errors = []


def check(condition, message):
    if not condition:
        errors.append(message)


class _Holder(object):
    """Minimal stand-in for the old module-level holder objects."""

    def __init__(self, agents, **kwargs):
        self.agents = agents
        self.user_agent = agents[0]
        self.payload = ""
        self.attack_mode = "legacy"
        self.strict_tls = True
        self.allow_private = True
        self.timeout = 5.0
        self.concurrency = 2
        for key, value in kwargs.items():
            setattr(self, key, value)


# ------------------------------------------------------- TLS verification ---
strict_context = make_tls_context(True)
check(strict_context.check_hostname, "strict TLS context does not check hostnames")
check(strict_context.verify_mode == ssl.CERT_REQUIRED,
      "strict TLS context does not require certificates")
loose_context = make_tls_context(False)
check(loose_context.verify_mode == ssl.CERT_NONE,
      "the --insecure-tls opt-out does not disable verification")


# ------------------------------------------------- private target refusal ---
with http_target() as (port, counter):
    target = "http://127.0.0.1:%d/test" % port

    # GOLDENEYE
    holder = _Holder(["Mozilla/5.0 (UFONet-test)"], allow_private=False)
    with contextlib.redirect_stdout(io.StringIO()):
        meteorize(holder, target, 3, None)
    check(counter["get"] == 0,
          "GOLDENEYE sent requests to a private target without the opt-in")

    # LOIC
    holder = _Holder(["Mozilla/5.0 (UFONet-test)"], allow_private=False)
    with contextlib.redirect_stdout(io.StringIO()):
        ionize(holder, target, 3, None)
    check(counter["get"] == 0,
          "LOIC sent requests to a private target without the opt-in")

    # LORIS
    with contextlib.redirect_stdout(io.StringIO()):
        LORIS(allow_private=False).attacking(target, 2)
    check(counter["get"] == 0,
          "LORIS sent requests to a private target without the opt-in")

    # RUDY
    with contextlib.redirect_stdout(io.StringIO()):
        RUDY(allow_private=False).attacking(target, 2)
    check(counter["get"] == 0,
          "RUDY sent requests to a private target without the opt-in")

    # PIPELINE
    with contextlib.redirect_stdout(io.StringIO()):
        PIPELINE(allow_private=False).attacking(target, 2)
    check(counter["get"] == 0,
          "PIPELINE sent requests to a private target without the opt-in")

    # SLOWREAD
    with contextlib.redirect_stdout(io.StringIO()):
        SLOWREAD(allow_private=False).attacking(target, 2)
    check(counter["get"] == 0,
          "SLOWREAD sent requests to a private target without the opt-in")

    # RAPIDRESET
    with contextlib.redirect_stdout(io.StringIO()):
        RAPIDRESET(allow_private=False).attacking(target, 2)
    check(counter["get"] == 0,
          "RAPIDRESET sent requests to a private target without the opt-in")


# --------------------------------------------------- exact request counts ---
with http_target() as (port, counter):
    target = "http://127.0.0.1:%d/test" % port
    rounds = 9

    holder = _Holder(["Mozilla/5.0 (UFONet-test)"])
    with contextlib.redirect_stdout(io.StringIO()):
        meteorize(holder, target, rounds, None)
    deadline = time.time() + 5
    while counter["get"] < rounds and time.time() < deadline:
        time.sleep(0.05)
    check(counter["get"] == rounds,
          "GOLDENEYE did not fire exactly %d requests (got %d)"
          % (rounds, counter["get"]))

with http_target() as (port, counter):
    target = "http://127.0.0.1:%d/test" % port
    rounds = 9

    holder = _Holder(["Mozilla/5.0 (UFONet-test)"])
    with contextlib.redirect_stdout(io.StringIO()):
        ionize(holder, target, rounds, None)
    deadline = time.time() + 5
    while counter["get"] < rounds and time.time() < deadline:
        time.sleep(0.05)
    check(counter["get"] == rounds,
          "LOIC did not fire exactly %d pulses (got %d)"
          % (rounds, counter["get"]))


# ---------------------------------------------------------- bounded loops ---
# The legacy weapons must not run forever: every loop has an upper bound.
from core.mods.loris import tractor  # noqa: E402
from core.mods.pipeline import pipelined  # noqa: E402
from core.mods.rudy import slow_post  # noqa: E402

check(callable(tractor), "LORIS tractor() is missing")
check(callable(pipelined), "PIPELINE pipelined() is missing")
check(callable(slow_post), "RUDY slow_post() is missing")

# The LORIS re-link loop must stop on its own even when the target is dead.
loris = LORIS(allow_private=True)
loris.max_seconds = 1.0
start = time.time()
with contextlib.redirect_stdout(io.StringIO()):
    tractor(loris, "127.0.0.1:1", 2, 1.0)
elapsed = time.time() - start
check(elapsed < 20.0,
      "LORIS did not stop within its bounded window (took %.1fs)" % elapsed)


# --------------------------------------------------------- module surface ---
for module_name, class_name in (
    ("core.mods.goldeneye", "GOLDENEYE"),
    ("core.mods.loic", "LOIC"),
    ("core.mods.loris", "LORIS"),
    ("core.mods.rudy", "RUDY"),
    ("core.mods.pipeline", "PIPELINE"),
    ("core.mods.slowread", "SLOWREAD"),
    ("core.mods.rapidreset", "RAPIDRESET"),
):
    try:
        module = __import__(module_name, fromlist=[class_name])
        check(hasattr(module, class_name), module_name + " class missing")
    except Exception as exc:
        errors.append("%s import failed: %s" % (module_name, exc))

# The legacy weapons must accept the shared TLS/private policy.
for class_name, module in (
    ("GOLDENEYE", GOLDENEYE),
    ("LOIC", LOIC),
    ("LORIS", LORIS),
    ("RUDY", RUDY),
    ("PIPELINE", PIPELINE),
    ("SLOWREAD", SLOWREAD),
    ("RAPIDRESET", RAPIDRESET),
):
    try:
        instance = module(strict_tls=False, allow_private=True)
        check(instance.strict_tls is False,
              class_name + " ignored the strict_tls option")
        check(instance.allow_private is True,
              class_name + " ignored the allow_private option")
    except TypeError as exc:
        errors.append("%s does not accept the shared TLS/private policy: %s"
                      % (class_name, exc))

print("Legacy weapon hardening checks: %s" % ("OK" if not errors else "FAILED"))
for error in errors:
    print("FAIL:", error)
sys.exit(0 if not errors else 1)
