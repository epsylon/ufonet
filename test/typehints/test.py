#!/usr/bin/env python3
"""Type-hints smoke test for the 11 extracted core modules.

Two jobs:

1. every one of the 11 files carries ``from __future__ import annotations``
   (PEP 563: no annotation is evaluated at import time, so the annotations
   added for static type checkers cost nothing at runtime);
2. annotating them changed no behaviour: each module still imports cleanly
   (in-process and through ``python3 -c "import <mod>"``) and a smoke call
   into its public API still returns what it always returned.

Run from the ufonet root:   PYTHONPATH=. python3 test/typehints/test.py
"""
import argparse
import ast
import hashlib
import importlib
import os
import subprocess
import sys
import tempfile

err = []

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE)) # ufonet root (parent of test/)

# The 11 modules this task annotates: (dotted module name, source file path).
TARGETS = [
    ("core.settings", "core/settings.py"),
    ("core.config", "core/config.py"),
    ("core.crypto", "core/crypto.py"),
    ("core.net", "core/net.py"),
    ("core.state", "core/state.py"),
    ("core.roster", "core/roster.py"),
    ("core.p2p", "core/p2p/__init__.py"),
    ("core.p2p.torrent", "core/p2p/torrent.py"),
    ("core.p2p.swarm", "core/p2p/swarm.py"),
    ("core.p2p.discovery", "core/p2p/discovery.py"),
    ("core.p2p.agent", "core/p2p/agent.py"),
]


def want(condition, message):
    """Raise an AssertionError unless *condition* holds (used inside check())."""
    if not condition:
        raise AssertionError(message)


def check(label, fn):
    """Run one smoke assertion, recording a FAIL line instead of dying."""
    try:
        fn()
    except Exception as e:
        err.append(f"{label}: {type(e).__name__}: {e}")


# --- 1) from __future__ import annotations in all 11 files -----------------
def _future_import_ok(path):
    """True when the file starts with its GPL docstring then the future import."""
    with open(path, "r", encoding="utf-8") as handle:
        source = handle.read()
    if "from __future__ import annotations" not in source:
        return False
    body = ast.parse(source).body
    docstring = body[0]
    is_docstring = (
        isinstance(docstring, ast.Expr)
        and isinstance(docstring.value, ast.Constant)
        and isinstance(docstring.value.value, str)
    )
    if not is_docstring or len(body) < 2:
        return False
    future = body[1]  # must be the first statement after the docstring
    return (
        isinstance(future, ast.ImportFrom)
        and future.module == "__future__"
        and any(alias.name == "annotations" for alias in future.names)
    )


for name, rel in TARGETS:
    path = os.path.join(ROOT, rel)
    check(f"future import in {rel}", lambda p=path: want(
        _future_import_ok(p), "from __future__ import annotations missing or misplaced"))

# --- 2) every module imports cleanly (in-process + fresh interpreter) -------
for name, _rel in TARGETS:
    check(f"import {name}", lambda n=name: importlib.import_module(n))

_env = dict(os.environ)
_env["PYTHONPATH"] = os.pathsep.join(
    [p for p in (ROOT, _env.get("PYTHONPATH")) if p]
)
for name, _rel in TARGETS:
    def _sub(n=name):
        proc = subprocess.run(
            [sys.executable, "-c", "import " + n],
            cwd=ROOT, env=_env, capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"python3 -c 'import {n}' exited {proc.returncode}: {proc.stderr.strip()}"
            )
        if proc.stdout or proc.stderr:
            raise AssertionError(f"import {n} was not silent: {proc.stdout}{proc.stderr}")
    check(f"python3 -c 'import {name}'", _sub)

# --- 3) per-module smoke assertions ----------------------------------------
from core import config, crypto, net, roster, settings, state
import core.p2p
from core.p2p import agent, discovery, swarm, torrent

CRYPTO_KEY = "U-NATi0n!"

# [core.settings] static paths/counting
check("settings.Settings().zombies_file", lambda: want(
    settings.Settings().zombies_file == "botnet/zombies.txt",
    "zombies_file != 'botnet/zombies.txt'"))
check("settings.Settings().BOTNET_FILES", lambda: want(
    len(settings.Settings().BOTNET_FILES) == 8,
    "BOTNET_FILES does not hold the 8 categories"))
check("settings.count_lines(real file) > 0", lambda: want(
    settings.count_lines("botnet/zombies.txt") > 0,
    "count_lines(botnet/zombies.txt) == 0"))
check("settings.count_lines(missing) == 0", lambda: want(
    settings.count_lines("no/such/file/here.txt") == 0,
    "count_lines(missing) != 0"))

# [core.config] CLI parser + banner counters
check("config.build_parser().prog", lambda: want(
    config.build_parser().prog == "./ufonet",
    "build_parser().prog != './ufonet'"))
check("config.parse_args(['-a','http://x'])", lambda: want(
    isinstance(config.parse_args(["-a", "http://x"]), argparse.Namespace),
    "parse_args did not return a Namespace"))
check("config.extract_tools()/extract_weapons()", lambda: want(
    (config.extract_tools(), config.extract_weapons()) == (16, 40),  # 40 weapons after SACKPANIC/GETBULK/RUDY/PIPELINE
    f"({config.extract_tools()}, {config.extract_weapons()}) != (16, 40)"))

# [core.crypto] AES-256-CFB + HMAC-SHA1 helpers
check("crypto.derive_keys() sizes", lambda: want(
    [len(k) for k in crypto.derive_keys(CRYPTO_KEY)] == [32, 32],
    "derive_keys did not return two 32-byte keys"))
check("crypto encrypt/decrypt round-trip", lambda: want(
    crypto.decrypt(CRYPTO_KEY, crypto.encrypt(CRYPTO_KEY, "ufonet")) == "ufonet",
    "decrypt(encrypt(text)) != text"))
check("crypto.decrypt(tampered) is None", lambda: want(
    crypto.decrypt(CRYPTO_KEY, crypto.encrypt(CRYPTO_KEY, "ufonet")[:-4] + "AAAA") is None,
    "tampered blob did not return None"))

# [core.net] URL normalisation + I2P proxy selection
check("net.build_url('10.0.0.1:8080')", lambda: want(
    net.build_url("10.0.0.1:8080") == "http://10.0.0.1:8080",
    "build_url('10.0.0.1:8080') wrong"))
check("net.split_host_port('example.com:8080')", lambda: want(
    net.split_host_port("example.com:8080") == ("example.com", "8080"),
    "split_host_port wrong"))
check("net.proxies_for('gateway.i2p')", lambda: want(
    net.proxies_for("gateway.i2p") == {"http": "http://127.0.0.1:4444",
                                       "https": "http://127.0.0.1:4444"},
    "proxies_for(.i2p) did not pick the router proxy"))
check("net.SessionPool().session()", lambda: want(
    hasattr(net.SessionPool().session(), "get"),
    "SessionPool().session() is not a requests.Session"))

# [core.state] per-run mutable state
check("state.RunState().snapshot() is a dict", lambda: want(
    isinstance(state.RunState().snapshot(), dict),
    "RunState().snapshot() is not a dict"))
check("state.field_names() matches snapshot keys", lambda: want(
    len(state.RunState().snapshot()) == len(state.field_names()) == 60,
    f"{len(state.RunState().snapshot())} snapshot keys vs {len(state.field_names())} field names"))

def _state_add_discarded():
    run = state.RunState()
    run.add_discarded("1.2.3.4")
    run.add_discarded("5.6.7.8")
    if run.discardzombies != ["1.2.3.4", "5.6.7.8"] or run.num_discard_zombies != 2:
        raise AssertionError(f"add_discarded -> {run.discardzombies!r}/{run.num_discard_zombies}")
    run.reset()
    if run.discardzombies != [] or run.num_discard_zombies != 0:
        raise AssertionError("reset() did not restore the discard bookkeeping")
check("state.RunState.add_discarded()/reset()", _state_add_discarded)

# [core.roster] bot list I/O
check("roster.read_entries('botnet/zombies.txt') is a list", lambda: want(
    isinstance(roster.read_entries("botnet/zombies.txt"), list),
    "read_entries did not return a list"))
check("roster.load_all() -> dict[str, list[str]]", lambda: want(
    sorted(roster.load_all()) == ["aliens", "dnss", "droids", "ntps", "rpcs", "snmps", "ucavs", "zombies"],
    "load_all() did not cover the 8 categories"))
check("roster.merge_entries()", lambda: want(
    roster.merge_entries(["a", "b", "a"], ["b", "c", "# note"]) == ["a", "b", "c"],
    "merge_entries dedupe/order wrong"))

def _roster_write_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "zombies.txt")
        if roster.write_entries(path, ["1.2.3.4", "5.6.7.8"]) != 2:
            raise AssertionError("write_entries did not report 2 entries")
        if roster.read_entries(path) != ["1.2.3.4", "5.6.7.8"]:
            raise AssertionError(f"read_entries after write: {roster.read_entries(path)!r}")
        if roster.merge_category_file(path, ["5.6.7.8", "9.9.9.9"], dry_run=True) != (1, ["9.9.9.9"]):
            raise AssertionError("merge_category_file dry-run preview wrong")
check("roster.write_entries()/merge_category_file()", _roster_write_roundtrip)

# [core.p2p] docstring-only package
check("core.p2p.__name__", lambda: want(
    core.p2p.__name__ == "core.p2p", "core.p2p.__name__ wrong"))
check("core.p2p has no __all__ (docstring-only)", lambda: want(
    not hasattr(core.p2p, "__all__"),
    "core.p2p exposes __all__ (no longer docstring-only)"))
check("from core.p2p.torrent import I2PRouter (documented import)", lambda: want(
    importlib.import_module("core.p2p.torrent").I2PRouter is torrent.I2PRouter,
    "documented submodule import broken"))

# [core.p2p.torrent] i2psnark console client + magnet file parsing
check("torrent.I2PRouter(...).status()['router']", lambda: want(
    torrent.I2PRouter("http://127.0.0.1:7657").status()["router"] == "http://127.0.0.1:7657",
    "status()['router'] is not the configured base URL"))
check("torrent.I2PRouter(...).status() keys", lambda: want(
    sorted(torrent.I2PRouter("http://127.0.0.1:4445").status()) == ["proxy", "reachable", "ready", "router"],
    "status() keys changed"))
check("torrent.parse_magnet_file(missing) == []", lambda: want(
    torrent.parse_magnet_file("data/no/such/magnets.txt") == [],
    "parse_magnet_file(missing) != []"))

def _torrent_parse_magnets():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "magnets.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("# a comment\n\nmagnet:?xt=urn:btih:aaaa\nmagnet:?xt=urn:btih:aaaa\nmagnet:?xt=urn:btih:bbbb\n")
        if torrent.parse_magnet_file(path) != ["magnet:?xt=urn:btih:aaaa", "magnet:?xt=urn:btih:bbbb"]:
            raise AssertionError(f"parse_magnet_file: {torrent.parse_magnet_file(path)!r}")
check("torrent.parse_magnet_file() dedupe/comment skipping", _torrent_parse_magnets)

# [core.p2p.swarm] roster sharing over I2P torrents
def _swarm_scan_empty():
    with tempfile.TemporaryDirectory() as tmp:
        if swarm.scan_shared(tmp) != {}:
            raise AssertionError(f"scan_shared of an empty folder: {swarm.scan_shared(tmp)!r}")
check("swarm.scan_shared(<empty tmp dir>) == {}", _swarm_scan_empty)
check("swarm.CATEGORY_ALIASES['dns.txt'] == 'dnss'", lambda: want(
    swarm.CATEGORY_ALIASES["dns.txt"] == "dnss",
    "CATEGORY_ALIASES wrong for the Settings spelling"))
check("swarm.merge_into_army({}, {}) == {}", lambda: want(
    swarm.merge_into_army({}, {}, dry_run=True) == {},
    "merge_into_army of nothing is not {}"))

def _swarm_publish_scan():
    with tempfile.TemporaryDirectory() as tmp:
        path = swarm.publish_snapshot(tmp, "zombies", ["1.2.3.4", "5.6.7.8", "1.2.3.4"])
        if not path or not os.path.basename(path) == "community_zombies.txt.gz":
            raise AssertionError(f"publish_snapshot returned {path!r}")
        if swarm.scan_shared(tmp) != {"zombies": ["1.2.3.4", "5.6.7.8"]}:
            raise AssertionError(f"scan_shared after publish: {swarm.scan_shared(tmp)!r}")
        if swarm.share_report(tmp)["snapshots"] != 1:
            raise AssertionError(f"share_report: {swarm.share_report(tmp)!r}")
check("swarm.publish_snapshot()/scan_shared() round-trip", _swarm_publish_scan)

# [core.p2p.discovery] community peer discovery
check("discovery.normalize_peer('10.0.0.1')", lambda: want(
    discovery.normalize_peer("10.0.0.1") == discovery.Peer("10.0.0.1", "clearnet", "manual"),
    f"normalize_peer: {discovery.normalize_peer('10.0.0.1')!r}"))
check("discovery.normalize_peer('user@host') is None", lambda: want(
    discovery.normalize_peer("user@host.example") is None,
    "normalize_peer accepted a userinfo prefix"))
check("discovery.load_peers_file(missing) == []", lambda: want(
    discovery.load_peers_file("data/no/such/peers.txt") == [],
    "load_peers_file(missing) != []"))
check("discovery.decrypt_globalnet_entry() round-trip", lambda: want(
    discovery.decrypt_globalnet_entry(crypto.encrypt(CRYPTO_KEY, "10.0.0.1"), CRYPTO_KEY) == "10.0.0.1",
    "decrypt_globalnet_entry round-trip failed"))
check("discovery.decrypt_globalnet_entry(junk) is None", lambda: want(
    discovery.decrypt_globalnet_entry("!!!not-base64!!!", CRYPTO_KEY) is None,
    "decrypt_globalnet_entry did not refuse junk"))

# [core.p2p.agent] signed manifests + auto-redeploy
def _agent_manifest():
    with tempfile.TemporaryDirectory() as tmp:
        manifest = agent.build_manifest(tmp)
        if manifest.get("version") != agent.MANIFEST_VERSION or manifest.get("entries") != []:
            raise AssertionError(f"build_manifest(empty dir): {manifest!r}")
        signature = agent.sign_manifest(manifest, CRYPTO_KEY)
        if not agent.verify_manifest(manifest, CRYPTO_KEY, signature):
            raise AssertionError("verify_manifest refused its own signature")
        if agent.verify_manifest(manifest, "wrong-key", signature):
            raise AssertionError("verify_manifest accepted a bad key")
        if agent.load_manifest(os.path.join(tmp, "nope.json")) != ({}, ""):
            raise AssertionError("load_manifest(missing) != ({}, '')")
        if agent.deploy_plan(tmp, manifest) != []:
            raise AssertionError("deploy_plan of an empty manifest is not []")
check("agent build/sign/verify/load manifest", _agent_manifest)

def _agent_hash_file():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "payload.bin")
        with open(path, "wb") as handle:
            handle.write(b"ufonet-payload")
        expected = hashlib.sha256(b"ufonet-payload").hexdigest()
        if agent.hash_file(path) != expected:
            raise AssertionError(f"hash_file: {agent.hash_file(path)} != {expected}")
        if agent.hash_file(os.path.join(tmp, "missing.bin")) != "":
            raise AssertionError("hash_file(missing) != ''")
check("agent.hash_file() matches hashlib.sha256", _agent_hash_file)

def _agent_redeploy_bad_signature():
    with tempfile.TemporaryDirectory() as tmp:
        result = agent.redeploy(
            os.path.join(tmp, "payloads"),
            agent.build_manifest(tmp),
            CRYPTO_KEY,
            signature="00" * 20,
        )
        if result.get("ok") is not False or result.get("reason") != "bad signature":
            raise AssertionError(f"redeploy did not fail closed: {result!r}")
check("agent.redeploy() fails closed on a bad signature", _agent_redeploy_bad_signature)

print(f"typehints: modules checked = {len(TARGETS)}")
for _name, _rel in TARGETS:
    print(f"  future-annotations: {_rel}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)