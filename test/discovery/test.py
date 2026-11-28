#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""core.p2p.discovery: peer normalization, globalnet decryption, discovery, proxies, roster fetch.

No sockets are opened: the roster fetches go through injected fakes, so the
'never raises' contract and the URL/proxy selection can be exercised offline.

Run from the ufonet root:  PYTHONPATH=. python3 test/discovery/test.py
"""
import dataclasses
import os
import sys
import tempfile

from core.crypto import encrypt
from core.net import I2P_HTTP_PROXY
from core.settings import Settings
import core.p2p.discovery as discovery
from core.p2p.discovery import (
    PEERS_FILE,
    GLOBALNET_MSG_SEP,
    KIND_CLEARNET,
    KIND_I2P,
    SOURCE_NODES,
    SOURCE_GLOBALNET,
    SOURCE_MANUAL,
    Peer,
    normalize_peer,
    decrypt_globalnet_entry,
    load_peers_file,
    discover_peers,
    save_peers,
    peer_proxies,
    fetch_peer_roster,
)

err = []


def eq(got, want, what):
    if got != want:
        err.append("%s: got %r != want %r" % (what, got, want))


# ---------------------------------------------------------------- constants
eq(PEERS_FILE, "data/peers.txt", "PEERS_FILE")
eq(GLOBALNET_MSG_SEP, "#$#", "GLOBALNET_MSG_SEP (must match UFONet.globalnet_msg_sep)")
eq(Settings().nodes_file, "data/nodes.txt", "Settings nodes_file (discover_peers default)")
eq(Settings().globalnet_file, "data/globalnet.txt", "Settings globalnet_file (discover_peers default)")
eq((KIND_CLEARNET, KIND_I2P), ("clearnet", "i2p"), "kind constants")
eq((SOURCE_NODES, SOURCE_GLOBALNET, SOURCE_MANUAL), ("nodes", "globalnet", "manual"), "source constants")
eq(normalize_peer.__defaults__, (SOURCE_MANUAL,), "normalize_peer default source")

# ---------------------------------------------------------- Peer dataclass
p = normalize_peer("10.0.0.1")
eq(isinstance(p, Peer), True, "normalize_peer returns a Peer")
eq((p.address, p.kind, p.source), ("10.0.0.1", "clearnet", "manual"), "fresh Peer fields")
try:
    p.address = "mutated"
    err.append("Peer must be frozen (dataclasses.FrozenInstanceError)")
except dataclasses.FrozenInstanceError:
    pass
eq(len({p, normalize_peer("10.0.0.1")}), 1, "Peer is hashable + dedupes in a set")
eq(normalize_peer("10.0.0.1", source=SOURCE_NODES).source, "nodes", "explicit source tag")

# ------------------------------------------------- 1. normalize_peer table
# (entry, expected address, expected kind) -- accepted and rejected rows.
# Rule (see the module docstring): core.net.build_url decides; the address
# keeps the entry's scheme when it had one and is scheme-less otherwise, and
# an .i2p host never carries a port.
NORMALIZE_TABLE = [
    # accepted -- bare host / host:port
    ("10.0.0.1", "10.0.0.1", "clearnet"),
    ("10.0.0.1:8080", "10.0.0.1:8080", "clearnet"),
    ("  10.0.0.1  ", "10.0.0.1", "clearnet"),          # surrounding space
    ("host.example", "host.example", "clearnet"),
    # accepted -- with a scheme (URL kept verbatim, build_url normalised)
    ("http://host.example", "http://host.example", "clearnet"),
    ("https://host.example:8443", "https://host.example:8443", "clearnet"),
    ("http://host.example:80/path", "http://host.example:80/path", "clearnet"),
    # accepted -- I2P destinations
    ("alice.b32.i2p", "alice.b32.i2p", "i2p"),
    ("gateway.i2p", "gateway.i2p", "i2p"),
    ("gateway.i2p:8080", "gateway.i2p", "i2p"),          # i2p names carry no port
    # rejected -- malformed port / empty / junk host / bad scheme / userinfo
    ("host:0", None, None),
    ("host:abc", None, None),
    ("host:99999", None, None),
    ("", None, None),
    ("   ", None, None),
    ("http://", None, None),
    ("https://", None, None),
    ("ftp://host.example", None, None),
    ("user@host.example", None, None),
    ("!!! not a host !!!", None, None),
]
for entry, want_addr, want_kind in NORMALIZE_TABLE:
    peer = normalize_peer(entry)
    if want_addr is None:
        eq(peer, None, "normalize_peer(%r) must be None" % entry)
        continue
    eq(peer is not None, True, "normalize_peer(%r) rejected" % entry)
    if peer is None:
        continue
    eq(peer.address, want_addr, "normalize_peer(%r).address" % entry)
    eq(peer.kind, want_kind, "normalize_peer(%r).kind" % entry)
    eq(peer.source, "manual", "normalize_peer(%r).source" % entry)

# non-string input is refused, not crashed on
for bad in (None, 42, b"10.0.0.1", ["10.0.0.1"]):
    eq(normalize_peer(bad), None, "normalize_peer(%r) must be None" % (bad,))

# stability: an accepted address re-normalises to the very same Peer
for entry, want_addr, _kind in NORMALIZE_TABLE:
    if want_addr is None:
        continue
    peer = normalize_peer(entry)
    eq(normalize_peer(peer.address, source=peer.source), peer,
       "normalize_peer must be idempotent for %r" % entry)

# IPv6 literals keep the brackets build_url gives them (a bare literal gains
# them, a bracketed one keeps them) so the address stays URL-safe + stable
v6 = normalize_peer("2001:db8::1")
eq((v6.kind, v6.address), ("clearnet", "[2001:db8::1]"), "bare IPv6 literal")
v6p = normalize_peer("[2001:db8::1]:8443")
eq(v6p.address if v6p else None, "[2001:db8::1]:8443", "bracketed IPv6 with port")
v6u = normalize_peer("[2001:db8::1")
eq(v6u, None, "unterminated bracket is rejected")

# --------------------------------------- 2. decrypt_globalnet_entry (mirror)
KEY = Settings().crypto_key                       # "U-NATi0n!"
eq(KEY, "U-NATi0n!", "Settings default crypto_key")

blob = encrypt(KEY, "peer.example")
eq(decrypt_globalnet_entry(blob, KEY), "peer.example", "valid blob decrypts")
eq(decrypt_globalnet_entry(encrypt(KEY, "gateway.i2p"), KEY), "gateway.i2p", "i2p blob decrypts")
# failure modes: garbage, an unpadded-but-invalid payload (binascii.Error path),
# a MAC mismatch (wrong key), empty repair and non-string input.
eq(decrypt_globalnet_entry("garbage", KEY), None, "garbage text is not a blob")
eq(decrypt_globalnet_entry("!!!!", KEY), None, "invalid base64 padding is not a blob")
eq(decrypt_globalnet_entry("", KEY), None, "empty entry is not a blob")
eq(decrypt_globalnet_entry(encrypt("wrong-key!", "1.2.3.4"), KEY), None,
   "blob encrypted with another key must not decrypt")
eq(decrypt_globalnet_entry(None, KEY), None, "non-string entry is refused")

# ------------------------------- 3. discover_peers (temp nodes/globalnet)
tmpdir = tempfile.mkdtemp()
nodes_path = os.path.join(tmpdir, "nodes.txt")
globalnet_path = os.path.join(tmpdir, "globalnet.txt")

with open(nodes_path, "w") as fh:
    fh.write("# UFONet community nodes\n")
    fh.write("\n")
    fh.write("203.0.113.9\n")                     # bare IP
    fh.write("10.0.0.5:8080\n")                   # IP:PORT
    fh.write("alice.b32.i2p\n")                   # .i2p destination
    fh.write("   \n")
    fh.write("203.0.113.9\n")                     # duplicate inside the file
    fh.write("host:abc\n")                        # malformed port -> dropped
    fh.write("plain junk line\n")                 # spaces -> dropped
    fh.write("#a trailing comment\n")

with open(globalnet_path, "w") as fh:
    fh.write("# globalnet streams: owner#$#comment#$#warp#$#enc_ip\n")
    fh.write("psy#$#hello#$#warp#$#" + encrypt(KEY, "gateway.i2p") + "\n")
    fh.write("psy#$#hello#$#warp#$#" + encrypt(KEY, "203.0.113.77") + "\n")
    fh.write("only#$#two\n")                      # no address slot -> skipped
    fh.write("eve#$#hi#$#warp#$#" + encrypt("wrong-key", "1.2.3.4") + "\n")  # undecryptable
    fh.write("bob.b32.i2p\n")                     # raw entry, no separator
    fh.write(encrypt(KEY, "10.9.9.9:9999") + "\n")  # bare blob, no separator
    fh.write("203.0.113.9\n")                     # duplicate of nodes.txt
    fh.write("host:0\n")                          # junk

peers = discover_peers(nodes_path, globalnet_path, KEY)
got = [(peer.address, peer.kind, peer.source) for peer in peers]
want = [
    ("203.0.113.9", "clearnet", "nodes"),         # nodes.txt first, first-seen order
    ("10.0.0.5:8080", "clearnet", "nodes"),
    ("alice.b32.i2p", "i2p", "nodes"),
    ("gateway.i2p", "i2p", "globalnet"),          # decrypted stream slot
    ("203.0.113.77", "clearnet", "globalnet"),
    ("bob.b32.i2p", "i2p", "globalnet"),          # raw line, no separator
    ("10.9.9.9:9999", "clearnet", "globalnet"),   # bare blob, no separator
]
eq(got, want, "discover_peers (nodes + decrypted globalnet, deduped)")
eq(len([a for a, _k, _s in got if a == "1.2.3.4"]), 0, "undecryptable stream slot must be dropped")

# empty arguments must fall back to Settings(): point the stub at the temp files
class _FakeSettings:
    nodes_file = nodes_path
    globalnet_file = globalnet_path
    crypto_key = KEY

saved_settings = discovery.Settings
discovery.Settings = lambda: _FakeSettings
try:
    defaulted = discover_peers()
finally:
    discovery.Settings = saved_settings
eq([(peer.address, peer.kind, peer.source) for peer in defaulted], want,
   "discover_peers() with no arguments must use Settings() paths/key")

# a missing pair of files is an empty discovery, not an exception
eq(discover_peers(os.path.join(tmpdir, "nope.txt"), os.path.join(tmpdir, "nope2.txt"), KEY), [],
   "discover_peers on missing files")

# ------------------------------------------------------ 4. peer_proxies
i2p_peer = Peer("alice.b32.i2p", "i2p", "manual")
clearnet_peer = Peer("10.0.0.1:8080", "clearnet", "manual")
I2P_DICT = {"http": I2P_HTTP_PROXY, "https": I2P_HTTP_PROXY}

eq(peer_proxies(i2p_peer), I2P_DICT, "i2p peer dials through the router proxy")
eq(peer_proxies(i2p_peer, clearnet_proxy="http://127.0.0.1:8118"), I2P_DICT,
   "an explicit clearnet proxy is ignored for an i2p peer")
eq(peer_proxies(i2p_peer, i2p_http_proxy="127.0.0.1:4445"),
   {"http": "http://127.0.0.1:4445", "https": "http://127.0.0.1:4445"},
   "a custom i2p proxy is normalised with a scheme")
eq(peer_proxies(clearnet_peer), None, "clearnet peer without a proxy dials direct")
eq(peer_proxies(clearnet_peer, clearnet_proxy="http://127.0.0.1:8118"),
   {"http": "http://127.0.0.1:8118", "https": "http://127.0.0.1:8118"},
   "clearnet peer with an explicit proxy")
eq(peer_proxies(clearnet_peer, clearnet_proxy="not a proxy"), None,
   "an unparseable proxy means no proxy")

# ------------------------------------------- 5. fetch_peer_roster (fakes)
ROSTER = "203.0.113.9\nalice.b32.i2p\n10.0.0.5:8080\n"


class FakeResponse:
    """Just the attribute fetch_peer_roster touches."""

    def __init__(self, text=""):
        self.text = text


class FakeFetcher:
    """Scripted core.net.fetch: records every call, answers from a queue."""

    def __init__(self, reply=None, raises=None):
        self.calls = []
        self.reply = reply
        self.raises = raises

    def __call__(self, url, *, timeout=10, proxies=None):
        self.calls.append((url, timeout, proxies))
        if self.raises is not None:
            raise self.raises
        return self.reply


fake = FakeFetcher(reply=(True, FakeResponse(ROSTER)))
ok, text = fetch_peer_roster(i2p_peer, fetcher=fake)
eq((ok, text), (True, ROSTER), "i2p roster fetch")
eq(len(fake.calls), 1, "one fetch per roster call")
eq(fake.calls[0][0], "http://alice.b32.i2p/bots", "i2p roster URL (proxy drops any port)")
eq(fake.calls[0][1], 10, "default timeout")
eq(fake.calls[0][2], I2P_DICT, "i2p roster goes through the router proxy")

fake = FakeFetcher(reply=(True, FakeResponse(ROSTER)))
ok, text = fetch_peer_roster(clearnet_peer, path="/ufonet/bots", timeout=3,
                             fetcher=fake)
eq((ok, text), (True, ROSTER), "clearnet roster fetch with a custom path")
eq(fake.calls[0][0], "http://10.0.0.1:8080/ufonet/bots", "custom roster path")
eq(fake.calls[0][1], 3, "timeout is forwarded")
eq(fake.calls[0][2], None, "clearnet peer without a proxy dials direct")

fake = FakeFetcher(reply=(True, FakeResponse(ROSTER)))
ok, text = fetch_peer_roster(clearnet_peer, path="bots", fetcher=fake)
eq((ok, text), (True, ROSTER), "a path without a leading slash is accepted")

# every failure mode is a (False, detail) tuple, never an exception
fake = FakeFetcher(raises=ConnectionError("refused"))
eq(fetch_peer_roster(i2p_peer, fetcher=fake), (False, "ConnectionError"),
   "a raising fetcher reports the exception type")
fake = FakeFetcher(raises=OSError("boom"))
eq(fetch_peer_roster(i2p_peer, fetcher=fake)[0], False, "a generic error still fails cleanly")
fake = FakeFetcher(reply=(False, None))
eq(fetch_peer_roster(i2p_peer, fetcher=fake), (False, "no response"),
   "a transport failure is reported")
fake = FakeFetcher(reply=(True, None))
eq(fetch_peer_roster(i2p_peer, fetcher=fake), (False, "no response"),
   "a None response is reported")
fake = FakeFetcher(reply=(True, FakeResponse("")))
eq(fetch_peer_roster(i2p_peer, fetcher=fake), (True, ""), "an empty roster is still ok")
weird = FakeFetcher(reply=(True, FakeResponse(ROSTER)))
eq(fetch_peer_roster(Peer("!!", "clearnet", "manual"), fetcher=weird), (False, "unusable peer address"),
   "an unusable address never reaches the fetcher")
eq(weird.calls, [], "no fetch is attempted for an unusable address")

# ------------------------------------ 6. save_peers / load_peers_file
peers_path = os.path.join(tmpdir, "peers.txt")
roundtrip = [
    Peer("10.0.0.1", "clearnet", "manual"),
    Peer("10.0.0.5:8080", "clearnet", "manual"),
    Peer("alice.b32.i2p", "i2p", "manual"),
    Peer("http://gateway.example:8080", "clearnet", "manual"),
]
eq(save_peers(peers_path, roundtrip), 4, "save_peers returns the number written")
with open(peers_path) as fh:
    written = fh.read().splitlines()
eq(written, [peer.address for peer in roundtrip],
   "save_peers writes one plain address per line (no comments)")
eq(load_peers_file(peers_path), roundtrip, "save -> load roundtrip preserves order")
loaded = load_peers_file(peers_path, source=SOURCE_NODES)
eq([(peer.address, peer.kind) for peer in loaded],
   [(peer.address, peer.kind) for peer in roundtrip], "load keeps addresses/kinds")
eq({peer.source for peer in loaded}, {SOURCE_NODES}, "load tags the requested source")

# load_peers_file: comments, blank lines, junk and duplicates are all handled
mixed_path = os.path.join(tmpdir, "mixed.txt")
with open(mixed_path, "w") as fh:
    fh.write("# comment\n")
    fh.write("\n")
    fh.write("10.9.9.9\n")
    fh.write("   10.9.9.9   \n")                 # duplicate, whitespace padded
    fh.write("host:abc\n")                        # junk -> dropped
    fh.write("\t\n")
    fh.write("gateway.i2p\n")
    fh.write("#tail\n")
eq([peer.address for peer in load_peers_file(mixed_path)], ["10.9.9.9", "gateway.i2p"],
   "load_peers_file skips comments/junk, dedupes by address, keeps order")
eq(load_peers_file(os.path.join(tmpdir, "missing.txt")), [], "missing peers file is empty")

# save_peers never raises: an unwritable path is -1
eq(save_peers(os.path.join(tmpdir, "no", "such", "dir", "peers.txt"), roundtrip), -1,
   "save_peers reports -1 on OSError")
eq(save_peers(peers_path, []), 0, "save_peers([]) writes nothing")

for path in (nodes_path, globalnet_path, peers_path, mixed_path):
    os.remove(path)
os.rmdir(tmpdir)

print(f"peer discovery checks: {'OK' if not err else 'FAILED'} ({len(NORMALIZE_TABLE)} normalize rows, "
      f"{len(want)} discovered peers)")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)