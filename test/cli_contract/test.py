#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI contract: the 97 legacy flags + banner + the new p2p flag group.

This is the *contract* test of the redesign: it drives the real `python3 ufonet`
entry point (never the internals) and checks the three things a user-facing
redesign must not break, plus the new opt-in decentralized (p2p) surface:

1. `python3 ufonet` with no arguments still prints exactly the same banner
   (md5 of stdout, no traceback on stderr) -- the "nothing changed" promise;
2. `--version` / `--help` keep the legacy contract (v2.0 codename, all 97
   legacy flags, `usage: ./ufonet` first line);
3. an unknown flag is still an argparse error (non-zero rc, no silent accept);
4. the p2p group (`--magnet` ... `--force-redeploy`) is advertised in --help
   and actually works end-to-end, offline, inside a sandbox directory:
   publish -> sync -> discover -> deploy-agent.

Everything runs against throwaway temp directories; nothing touches the
network and `botnet/zombies.txt` is hashed before/after to prove the sync pass
leaves the local rosters alone when there is nothing new to merge.

Run from the repo root:  PYTHONPATH=. python3 test/cli_contract/test.py
"""
import ast
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time

# repo root = three levels up from test/cli_contract/test.py
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# md5 of the stdout of `python3 ufonet` with no arguments (the banner).
# Bumped on purpose only when the banner itself changes.
# tracks the banner output; updated intentionally when the weapon list changes
# (the SACKPANIC/GETBULK/RUDY/PIPELINE additions are announced there)
BANNER_MD5 = "db0ad275cde2f836c8705477b735732d"

# The source of truth for the legacy surface: test/options/test.py. It is read
# with `ast` (never imported/executed) so that running that suite's module-level
# subprocesses twice is avoided and the two test suites can never drift apart.
OPTIONS_TEST = os.path.join(REPO, "test", "options", "test.py")

# The opt-in decentralized group added by the redesign (core/config.py).
P2P_FLAGS = [
    "--magnet", "--p2p-dir", "--p2p-sync", "--share-torrent",
    "--i2p-router", "--i2p-proxy", "--i2p-router-auth",
    "--discover-peers", "--peers-file",
    "--deploy-agent", "--manifest", "--manifest-key", "--force-redeploy",
]
P2P_GROUP_TITLE = "*Decentralized (p2p)*"

# `--p2p-dir` publishing: one gzip blob per attackable category (8 of them).
P2P_BLOBS = 8
ZOMBIES_FILE = os.path.join(REPO, "botnet", "zombies.txt")

err = []
timings = []


def run(args, combine=True, timeout=15):
    """Run `python3 ufonet <args>` from the repo root.

    `combine=True` merges stderr into stdout (the p2p pass prints its
    informational lines through print(), so a stray traceback must be visible in
    the same buffer we assert on); `combine=False` keeps the streams apart when
    the hash of stdout alone is the contract.
    """
    started = time.time()
    try:
        if combine:
            proc = subprocess.run(
                [sys.executable, "ufonet"] + list(args),
                cwd=REPO, timeout=timeout, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )
        else:
            proc = subprocess.run(
                [sys.executable, "ufonet"] + list(args),
                cwd=REPO, timeout=timeout, text=True, capture_output=True,
            )
    except subprocess.TimeoutExpired:
        err.append(f"{' '.join(args) or '(no args)'} timed out after {timeout}s")
        return None
    timings.append((round(time.time() - started, 2), " ".join(args) or "(no args)"))
    return proc


def legacy_flags():
    """The 97 legacy flags, read (not executed) from test/options/test.py."""
    try:
        with open(OPTIONS_TEST, "r", encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), OPTIONS_TEST)
    except (OSError, SyntaxError, ValueError) as exc:
        err.append(f"could not read {OPTIONS_TEST} ({type(exc).__name__}: {exc})")
        return []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "EXPECTED_FLAGS"
            for target in node.targets
        ):
            try:
                return list(ast.literal_eval(node.value))
            except (ValueError, SyntaxError) as exc:
                err.append(f"EXPECTED_FLAGS is not a literal list ({exc})")
                return []
    err.append(f"EXPECTED_FLAGS not found in {OPTIONS_TEST}")
    return []


def md5_file(path):
    with open(path, "rb") as handle:
        return hashlib.md5(handle.read()).hexdigest()


EXPECTED_FLAGS = legacy_flags()

# ---------------------------------------------------------------- 1) banner
r = run([], combine=False)
if r is not None:
    if r.returncode != 0:
        err.append(f"no-args run exited {r.returncode}")
    digest = hashlib.md5(r.stdout.encode("utf-8", "surrogateescape")).hexdigest()
    if digest != BANNER_MD5:
        err.append(f"banner md5 is {digest}, expected {BANNER_MD5}")
    if "Traceback (most recent call last)" in r.stderr:
        err.append(f"no-args run printed a traceback on stderr: {r.stderr.strip()[:200]}")

# -------------------------------------------------------------- 2) --version
r = run(["--version"], combine=False)
if r is not None:
    if r.returncode != 0:
        err.append(f"--version exited {r.returncode}")
    if "Version: 2.0" not in r.stdout:
        err.append("--version output missing 'Version: 2.0'")
    if "R3DST4R" not in r.stdout:
        err.append("--version output missing 'R3DST4R'")

# ---------------------------------------------------------------- 3) --help
r = run(["--help"], combine=False)
if r is not None:
    if r.returncode != 0:
        err.append(f"--help exited {r.returncode}")
    help_text = r.stdout
    missing_legacy = [f for f in EXPECTED_FLAGS if f not in help_text]
    if missing_legacy:
        err.append(f"--help is missing legacy flags: {missing_legacy}")
    missing_p2p = [f for f in P2P_FLAGS if f not in help_text]
    if missing_p2p:
        err.append(f"--help is missing p2p flags: {missing_p2p}")
    if P2P_GROUP_TITLE not in help_text:
        err.append(f"--help is missing the p2p group title {P2P_GROUP_TITLE!r}")
    # 7) the legacy banner/usage line is untouched
    if not help_text.startswith("usage: ./ufonet"):
        err.append(f"--help does not start with 'usage: ./ufonet': {help_text[:60]!r}")

# -------------------------------------------------- 4) unknown flag rejected
r = run(["--definitely-not-a-flag"])
if r is not None:
    if r.returncode == 0:
        err.append("--definitely-not-a-flag exited 0 (argparse must reject it)")
    elif r.returncode != 2:
        err.append(
            f"--definitely-not-a-flag exited {r.returncode}, expected argparse's usage error (2)"
        )

# ------------------------------------------- 5) p2p publish + sync (sandbox)
sandbox = tempfile.mkdtemp(prefix="ufonet-cli-contract-")
try:
    p2p_dir = os.path.join(sandbox, "shared")
    peers_file = os.path.join(sandbox, "peers.txt")

    zombies_before = md5_file(ZOMBIES_FILE)

    r = run(["--share-torrent", "--p2p-dir", p2p_dir, "--force-yes"])
    if r is not None:
        if r.returncode != 0:
            err.append(f"--share-torrent exited {r.returncode}")
        out = r.stdout
        if "Decentralized sharing pass" not in out:
            err.append("--share-torrent did not print the decentralized sharing pass banner")
        if "Published" not in out:
            err.append("--share-torrent did not print a 'Published' line")
        if "Traceback (most recent call last)" in out:
            err.append(f"--share-torrent printed a traceback: {out.strip()[-400:]}")
        published = sorted(os.listdir(p2p_dir)) if os.path.isdir(p2p_dir) else []
        if len(published) != P2P_BLOBS:
            err.append(f"expected {P2P_BLOBS} published blobs in {p2p_dir}, found {len(published)}: {published}")
        elif "community_zombies.txt.gz" not in published:
            err.append(f"community_zombies.txt.gz was not published (found {published})")
        for name in published:
            blob = os.path.join(p2p_dir, name)
            try:
                with open(blob, "rb") as handle:
                    if handle.read(2) != b"\x1f\x8b":
                        err.append(f"{name} is not a gzip blob")
            except OSError as exc:
                err.append(f"could not read {name} ({type(exc).__name__})")

    r = run(["--p2p-sync", "--p2p-dir", p2p_dir, "--force-yes"])
    if r is not None:
        if r.returncode != 0:
            err.append(f"--p2p-sync exited {r.returncode}")
        out = r.stdout
        if f"Found {P2P_BLOBS} shared roster(s)" not in out:
            err.append("--p2p-sync did not report finding every shared roster")
        if "up to date" not in out:
            err.append("--p2p-sync did not report the local lists as up to date")
        if "Traceback (most recent call last)" in out:
            err.append(f"--p2p-sync printed a traceback: {out.strip()[-400:]}")

    zombies_after = md5_file(ZOMBIES_FILE)
    if zombies_before != zombies_after:
        err.append("botnet/zombies.txt changed during the p2p sync pass")

    # ------------------------------ 6) peer discovery + deploy-agent (sandbox)
    r = run(["--discover-peers", "--peers-file", peers_file, "--force-yes"])
    if r is not None:
        if r.returncode != 0:
            err.append(f"--discover-peers exited {r.returncode}")
        out = r.stdout
        if "Discovered" not in out:
            err.append("--discover-peers did not print a 'Discovered' line")
        if "Traceback (most recent call last)" in out:
            err.append(f"--discover-peers printed a traceback: {out.strip()[-400:]}")
        if not os.path.isfile(peers_file):
            err.append(f"--discover-peers did not write {peers_file}")

    # no manifest is present in a clean checkout: the agent pass must abort
    # cleanly (a readable error, rc 0, no traceback) instead of crashing.
    agent_manifest = os.path.join(REPO, "payloads", "payload-manifest.json")
    if os.path.exists(agent_manifest):
        err.append(f"precondition: a manifest already exists at {agent_manifest} "
                   "(the clean 'No readable manifest' abort is only assertable without one)")
    r = run(["--deploy-agent", "--force-yes"])
    if r is not None:
        if r.returncode != 0:
            err.append(f"--deploy-agent exited {r.returncode}")
        out = r.stdout
        # F9: with no manifest AND no --manifest-key, the key check fires first
        # (the built-in key is public and forgeable) -- either clean abort counts.
        if "No readable manifest" not in out and "manifest-key" not in out:
            err.append("--deploy-agent did not abort cleanly (no key/manifest error)")
        if "Traceback (most recent call last)" in out:
            err.append(f"--deploy-agent printed a traceback: {out.strip()[-400:]}")
        if os.path.isdir(os.path.join(REPO, "payloads")):
            err.append("--deploy-agent created payloads/ while aborting cleanly")
finally:
    shutil.rmtree(sandbox, ignore_errors=True)

# ------------------------------------------------------------------- report
print(f"legacy flags tracked from test/options/test.py: {len(EXPECTED_FLAGS)}")
print(f"p2p flags advertised in --help: {len(P2P_FLAGS)}")
for duration, label in timings:
    print(f"[{duration:>5.2f}s] {label}")
print(f"total CLI time: {sum(d for d, _ in timings):.2f}s over {len(timings)} run(s)")

for e in err:
    print("FAIL:", e)

sys.exit(0 if not err else 1)