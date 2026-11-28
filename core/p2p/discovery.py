#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA

Community peer discovery for UFONet's decentralized (p2p) sharing layer.

Legacy UFONet discovered its community "nodes" (the blackholes/proxies it
shared zombie rosters through) by slurping two flat files:

* ``data/nodes.txt``  -- a plain list of ``IP[:PORT]`` entries, refreshed from
  a single hardcoded server (see ``UFONet.update_gui_data`` / ``downloading``
  in core/main.py);
* ``data/globalnet.txt`` -- a 4-field stream per line,
  ``owner#$#comment#$#warp#$#enc_ip``, where the address slot is encrypted with
  ``self.crypto_key`` (the ``#$#`` separator is ``self.globalnet_msg_sep``,
  core/main.py ~line 155). Reading it is ``UFONet.downloading_nodes_list``
  (core/main.py ~3441-3480); writing it appends the re-encrypted stream of the
  nodes that answered (core/main.py ~3858-3865).

The redesign keeps those two files as *sources* but turns each address into a
typed :class:`Peer`, because a peer is no longer necessarily clearnet: an
address may be a ``.i2p`` destination that only the local I2P router's HTTP
proxy can dial, and nothing in the legacy code knew what to do with one (it
blindly concatenated ``'http://'+globalnet_ip``, which is exactly the clearnet
dial-outside-the-proxy that core/net.py documents as a hazard).

This module owns *no* transport either: every dial goes through core/net.py
(``build_url`` / ``proxies_for`` / ``fetch``) and every decryption through
core/crypto.py. What lives here is parsing, typing, deduplication and
persistence, plus a small injectable-fetcher helper so the wiring layer (and
the tests) can poll a peer without opening a socket.

Normalisation rule (the one promise this module makes)
-----------------------------------------------------
``normalize_peer`` runs the entry through ``core.net.build_url`` -- the single
normalisation rule of the toolkit -- and then keeps the URL *as-is* when the
entry already carried a scheme (``https://host.example:8443``), or strips the
``http://`` that ``build_url`` added when it did not (``10.0.0.1``,
``10.0.0.1:8080``, ``alice.b32.i2p``). Consequences, all of them deliberate:

* the accepted address is always something ``build_url`` accepts again, so
  fetching and re-saving a peer is idempotent (``save`` -> ``load`` ->
  ``normalize`` yields the same list, first-seen order kept);
* a malformed port (``host:0``, ``host:abc``), an unterminated IPv6 bracket, a
  userinfo prefix (``user@host``), a non-HTTP scheme (``ftp://host``) and a
  whitespace-only/empty entry are all rejected with ``None`` -- exactly the
  ``build_url`` rules;
* an ``.i2p`` host never keeps a port: ``gateway.i2p:8080`` normalises to
  ``gateway.i2p`` because the router proxy, not us, decides where the
  destination connects;
* ``kind`` is decided on the host returned by ``core.net.split_host_port``
  (``is_i2p_host``): ``'i2p'`` or ``'clearnet'``.

GlobalNet decrypt rule (mirrored from main.py)
----------------------------------------------
``decrypt_globalnet_entry`` is the whole of
``UFONet.downloading_nodes_list``'s decryption path::

    self.decrypt(self.crypto_key, enc_globalnet_ip)   # main.py:3473
    if self.decryptedtext:                            # main.py:3474
        globalnet_ip = self.decryptedtext
    ...
    self.decryptedtext = "" # clean decryptedtext buffer  # main.py:3480

i.e. the plaintext is used **only when it is truthy**, and the buffer is
cleaned afterwards. Here the plaintext is returned instead of buffered on an
instance: the plaintext ``str`` on success, ``None`` otherwise (a MAC mismatch,
an empty repair, a non-utf-8 plaintext, or any exception core.crypto.decrypt
lets escape -- a ``binascii.Error`` on an unpadded-but-invalid payload, for
instance). ``discover_peers`` then applies the same truthiness rule per line:
a stream line's address slot (``fields[3]``) is decrypted and the plaintext
used; a line without the ``#$#`` separator is decrypted as a whole (an operator
may have pasted a bare blob) and, failing that, normalised raw; a slot that
does not decrypt is dropped rather than normalised, because a raw encrypted
blob is not an address.

Error policy
------------
Nothing in this module raises for bad input or a missing file: unreadable
paths yield an empty list (``load_peers_file``) or ``-1`` (``save_peers``),
and ``fetch_peer_roster`` turns every transport failure into a
``(False, detail)`` tuple. Bad *programming* (a wrong argument type) still
surfaces.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

from core.crypto import decrypt as _crypto_decrypt
from core.net import (
    I2P_HTTP_PROXY,
    build_url,
    fetch as _net_fetch,
    is_i2p_host,
    proxies_for,
    split_host_port,
)
from core.settings import Settings
from core.p2p.guard import MAX_BLOB_BYTES, MAX_PEERS

LOG = logging.getLogger("ufonet.p2p.discovery")

# Default persistence for the peers discovery leaves behind: one address per
# line, ready to be re-loaded with load_peers_file(). Backs the future
# --peers-file CLI flag (same default for the wiring layer).
PEERS_FILE = "data/peers.txt"

# Stream separator of data/globalnet.txt: owner#$#comment#$#warp#$#enc_ip.
# Mirrors UFONet.globalnet_msg_sep (core/main.py ~line 155).
GLOBALNET_MSG_SEP = "#$#"
# Address slot of a globalnet stream line (m[3] in downloading_nodes_list).
_GLOBALNET_IP_FIELD = 3

# Peer kinds: I2P destinations are dialled by the router's HTTP proxy, anything
# else is dialled directly (or through an explicit clearnet proxy).
KIND_CLEARNET = "clearnet"
KIND_I2P = "i2p"
# Where a peer came from: the legacy plain node list, the encrypted globalnet
# stream, or an operator-provided entry (CLI / peers.txt).
SOURCE_NODES = "nodes"
SOURCE_GLOBALNET = "globalnet"
SOURCE_MANUAL = "manual"


@dataclass(frozen=True)
class Peer:
    """One community peer: a dialable address, its kind and its origin.

    ``kind`` is ``'i2p'`` for ``.i2p`` destinations (dial through the router
    proxy) and ``'clearnet'`` for anything else; ``source`` is ``'nodes'``,
    ``'globalnet'`` or ``'manual'``. Frozen so a peer can be a dict key and
    cannot be mutated by accident after discovery.
    """

    address: str
    kind: str
    source: str


def normalize_peer(entry: str, source: str = SOURCE_MANUAL) -> Peer | None:
    """Parse one peer entry into a :class:`Peer`, or ``None`` if unusable.

    Accepts the forms the legacy files carry -- bare ``IP``, ``IP:PORT``,
    ``http(s)://host[:port]``, ``host.b32.i2p``, ``gateway.i2p`` -- by
    delegating every decision to ``core.net.build_url``: a port that does not
    parse, an empty/whitespace-only entry, a userinfo prefix or a non-HTTP
    scheme are rejected (``None``), and an ``.i2p`` host loses any port it
    carried. The address keeps the entry's scheme when it had one and is
    scheme-less otherwise (see the module docstring for why).
    """
    if not isinstance(entry, str):
        return None
    text = entry.strip()
    if not text:
        return None
    url = build_url(text)
    if not url:
        return None
    address = url if "://" in text else url.split("://", 1)[1]
    host, _port = split_host_port(address)
    if not host:
        return None
    kind = KIND_I2P if is_i2p_host(host) else KIND_CLEARNET
    return Peer(address=address, kind=kind, source=source)


def decrypt_globalnet_entry(entry: str, key: str) -> str | None:
    """Decrypt one globalnet address slot, or ``None`` when it is not one.

    Mirrors ``UFONet.downloading_nodes_list`` (core/main.py 3473-3480): the
    plaintext is only reported when ``core.crypto.decrypt`` hands back
    something *truthy* -- a MAC mismatch, the ``''`` length-repair result, a
    non-utf-8 plaintext or an escaping ``binascii.Error`` all mean "not for
    me", and non-string input is refused rather than passed down.
    """
    if not isinstance(entry, str):
        return None
    try:
        plaintext = _crypto_decrypt(key, entry)
    except Exception:  # binascii.Error on an unpadded but invalid payload
        return None
    if not plaintext:
        return None
    if isinstance(plaintext, bytes):
        try:
            plaintext = plaintext.decode("utf-8")
        except UnicodeDecodeError:
            return None  # not a textual address we could ever put in a URL
    return plaintext


def _read_lines(path: str) -> list[str]:
    """Lines of *path* (never raises: an unreadable file is an empty list)."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.readlines()
    except OSError as exc:
        LOG.debug("Could not read peer file %s: %s", path, type(exc).__name__)
        return []


def load_peers_file(path: str, source: str = SOURCE_MANUAL) -> list[Peer]:
    """Read a peers file: one entry per line, ``#`` comments skipped.

    Entries are normalised by :func:`normalize_peer` and deduplicated by
    address, first-seen order kept. A missing or unreadable file yields an
    empty list (the caller reports it); junk lines are dropped silently.
    """
    peers: list[Peer] = []
    seen: set[str] = set()
    for raw in _read_lines(path):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        peer = normalize_peer(line, source=source)
        if peer is None or peer.address in seen:
            continue
        seen.add(peer.address)
        peers.append(peer)
        if len(peers) >= MAX_PEERS:
            LOG.warning("%s: peer list capped at %d entries", path, MAX_PEERS)
            break
    return peers


def _globalnet_addresses(path: str, key: str) -> list[str]:
    """Candidate addresses from a globalnet.txt, decrypted where possible.

    A stream line (``owner#$#comment#$#warp#$#enc_ip``) offers its address in
    the encrypted ``m[3]`` slot (decrypt it, use the plaintext); a line
    without the separator is decrypted as a whole (an operator may have pasted
    a bare blob) and, failing that, handed over raw for normalisation. A slot
    that does *not* decrypt is dropped: a raw encrypted blob is not an
    address, and normalising it would invent one. A line carrying the
    separator but fewer than four fields has no address slot at all -- legacy
    ``downloading_nodes_list`` would IndexError on it -- so it is skipped.
    """
    candidates: list[str] = []
    for raw in _read_lines(path):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if GLOBALNET_MSG_SEP in line:
            fields = line.split(GLOBALNET_MSG_SEP)
            if len(fields) <= _GLOBALNET_IP_FIELD:
                LOG.debug("globalnet line without an encrypted ip slot: %r", line)
                continue
            plaintext = decrypt_globalnet_entry(fields[_GLOBALNET_IP_FIELD], key)
            if plaintext:
                candidates.append(plaintext)
            continue
        plaintext = decrypt_globalnet_entry(line, key)
        candidates.append(plaintext if plaintext else line)
    return candidates


def discover_peers(
    nodes_file: str = "",
    globalnet_file: str = "",
    key: str = "",
) -> list[Peer]:
    """Discover peers from the legacy sources, I2P-aware.

    ``nodes.txt`` entries become peers with source ``'nodes'`` and
    ``globalnet.txt`` entries peers with source ``'globalnet'`` (the encrypted
    address slot decrypted first, see :func:`decrypt_globalnet_entry`); nodes
    win ties, so a peer listed in both files keeps the ``'nodes'`` origin.
    Empty arguments fall back to ``Settings()`` (``data/nodes.txt``,
    ``data/globalnet.txt`` and the default ``crypto_key``). Returns the deduped
    list in first-seen order, and never raises.
    """
    settings = Settings()
    if not nodes_file:
        nodes_file = settings.nodes_file
    if not globalnet_file:
        globalnet_file = settings.globalnet_file
    if not key:
        key = settings.crypto_key

    peers: list[Peer] = []
    seen: set[str] = set()

    def _add(peer: Peer | None) -> None:
        if peer is None or peer.address in seen:
            return
        seen.add(peer.address)
        peers.append(peer)

    for peer in load_peers_file(nodes_file, source=SOURCE_NODES):
        _add(peer)
    for address in _globalnet_addresses(globalnet_file, key):
        _add(normalize_peer(address, source=SOURCE_GLOBALNET))
    return peers


def save_peers(path: str, peers: list[Peer]) -> int:
    """Write peers to *path*, one address per line (plain, no comments).

    Returns the number of addresses written, or ``-1`` when the file cannot
    be written (never raises -- a read-only data directory must not take the
    caller down). Round-trips with :func:`load_peers_file`.
    """
    count = 0
    try:
        with open(path, "w", encoding="utf-8") as handle:
            for peer in peers:
                handle.write(peer.address + os.linesep)
                count += 1
    except OSError as exc:
        LOG.debug("Could not write peer file %s: %s", path, type(exc).__name__)
        return -1
    return count


def peer_proxies(
    peer: Peer,
    i2p_http_proxy: str = I2P_HTTP_PROXY,
    clearnet_proxy: str | None = None,
) -> dict | None:
    """Proxy dict for dialling ``peer``, or ``None`` for a direct call.

    An I2P peer always leaves through the router's HTTP proxy (an explicit
    clearnet proxy is ignored, exactly as ``core.net.proxies_for`` insists);
    a clearnet peer uses ``clearnet_proxy`` when one is configured and dials
    directly otherwise. A proxy value that cannot be parsed is "no proxy".
    """
    if peer.kind == KIND_I2P:
        return proxies_for(peer.address, i2p_http_proxy)
    return proxies_for(peer.address, I2P_HTTP_PROXY, explicit_proxy=clearnet_proxy)


def fetch_peer_roster(
    peer: Peer,
    path: str = "/bots",
    i2p_http_proxy: str = I2P_HTTP_PROXY,
    timeout: int = 10,
    fetcher=None,
) -> tuple[bool, str]:
    """GET a text roster from ``peer`` over its proxy: ``(ok, text|detail)``.

    ``path`` is appended to the peer's own address by ``core.net.build_url``,
    the proxy comes from :func:`peer_proxies` (router proxy for I2P peers), and
    the request itself is ``core.net.fetch`` -- overridable through
    ``fetcher`` for tests and for the wiring layer. Any failure (unusable
    address, transport error, a response with no text) becomes
    ``(False, detail)``; this never raises.
    """
    fetch = _net_fetch if fetcher is None else fetcher
    url = build_url(peer.address, path)
    if not url:
        return False, "unusable peer address"
    proxies = peer_proxies(peer, i2p_http_proxy)
    try:
        ok, response = fetch(url, timeout=timeout, proxies=proxies)
    except Exception as exc:  # an injected fetcher may raise anything
        return False, type(exc).__name__
    if not ok or response is None:
        return False, "no response"
    text = getattr(response, "text", None)
    if not isinstance(text, str):
        return False, "response carried no text"
    if len(text) > MAX_BLOB_BYTES:
        return False, "response exceeds %d bytes" % MAX_BLOB_BYTES
    return True, text


__all__ = [
    "PEERS_FILE",
    "GLOBALNET_MSG_SEP",
    "KIND_CLEARNET",
    "KIND_I2P",
    "SOURCE_NODES",
    "SOURCE_GLOBALNET",
    "SOURCE_MANUAL",
    "Peer",
    "normalize_peer",
    "decrypt_globalnet_entry",
    "load_peers_file",
    "discover_peers",
    "save_peers",
    "peer_proxies",
    "fetch_peer_roster",
]