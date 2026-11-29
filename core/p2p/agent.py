#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""

###################################################################
# Auto-redeployable payloads: signed manifests over the P2P swarm
#
# The third decentralization piece. Peers do not download payloads
# (attack modules, tools) from a server any more: they publish a
# *signed manifest* describing the payload files, and the files
# themselves are distributed over the torrent swarm (see
# core.p2p.torrent for the i2psnark plumbing) plus plain HTTP mirrors.
# Any node can therefore re-deploy a payload set without knowing a
# single central host in advance.
#
# The model:
#
#   1. a peer builds a manifest of its payload dir (build_manifest),
#      signing it with a shared passphrase (sign_manifest) and
#      publishes the manifest file (write_manifest) wherever peers can
#      reach it;
#   2. a fetching node loads the manifest (load_manifest) and FIRST
#      verifies the signature (verify_manifest) with the SAME shared
#      passphrase - nothing is downloaded, unpacked or written before
#      the manifest is authenticated;
#   3. only the entries that are missing locally or whose sha256 no
#      longer matches (deploy_plan) are fetched, one by one
#      (redeploy);
#   4. EVERY fetched blob is re-hashed and compared against the
#      manifest sha256 BEFORE it touches the disk: bytes that do not
#      verify are dropped, never written.
#
# Manifests are verified BEFORE any file is written: an unverified or
# tampered manifest stops the whole redeploy, and a single bad payload
# is only skipped (it lands in the 'failed' list), so a poisoned swarm
# entry cannot replace a working local file.
#
# Signing reuses the existing UFONet crypto scheme (core.crypto):
# the manifest is canonicalised to
# ``json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()``
# and authenticated as HMAC-SHA1, hex encoded, exactly like a UFONet
# encrypted blob is. The MAC key is ``derive_keys(key)[1]`` (the
# sha256(key || 'mac') half of the key pair; [0] is the cipher key and
# is deliberately NOT used here).
###################################################################

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from .. import net
from ..crypto import derive_keys, hmac_sha1
from .guard import (MAX_MANIFEST_ENTRIES, MAX_PAYLOAD_BYTES,
                    safe_shared_name, url_is_allowed)

LOG = logging.getLogger("ufonet.p2p.agent")

# Manifest file published by the swarm peers, loaded by the fetchers.
MANIFEST_NAME = "payload-manifest.json"

# Default payload deploy dir (relative to the UFONet root).
PAYLOAD_DIR = "payloads/"

# Manifest format version emitted by build_manifest().
MANIFEST_VERSION = 1

# Payload URLs are peer-supplied: http(s) on public hosts only, unless the
# operator explicitly allows private/loopback targets (a LAN mirror).
ALLOW_PRIVATE_PAYLOAD_URLS = False
MAX_MANIFEST_ENTRY_LEN = 1024

# Bytes are hashed/verified in chunks so a 100MB tool does not land in RAM twice.
_CHUNK = 1024 * 64


# ---------------------------------------------------------------- #
# manifest data model
# ---------------------------------------------------------------- #
@dataclass(frozen=True)
class ManifestEntry:
    """One payload file of a manifest.

    ``name`` is the file name (relative, top level only - subdirectories
    are never part of a manifest), ``size`` its size in bytes, ``sha256``
    its hex digest and ``url`` where the swarm serves it. ``url`` is kept
    as a plain opaque string: either an http(s) URL of a mirror or a
    ``magnet:`` link to be handed to core.p2p.torrent, so this module
    never needs to interpret it.
    """

    name: str
    size: int
    sha256: str
    url: str


# ---------------------------------------------------------------- #
# hashing helpers
# ---------------------------------------------------------------- #
def hash_file(path: str) -> str:
    """Return the sha256 hex digest of ``path`` ('' when unreadable).

    Never raises: a missing or unreadable file simply has no hash, which
    makes it show up as "missing" in the deploy plan instead of blowing
    up the redeploy loop.
    """
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(_CHUNK), b""):
                digest.update(chunk)
    except OSError as exc:
        LOG.debug("Could not hash %s: %s", path, type(exc).__name__)
        return ""
    return digest.hexdigest()


# ---------------------------------------------------------------- #
# manifest building / signing / verification
# ---------------------------------------------------------------- #
def build_manifest(payload_dir: str, base_url: str = "") -> dict:
    """Build a manifest dict from the *top level* files of ``payload_dir``.

    Shape::

        {'version': 1,
         'generated': '<iso utc time>',
         'entries':   [{'name': ..., 'size': ..., 'sha256': ...,
                        'url': base_url + name}, ...]}

    Subdirectories are skipped (a manifest only ever describes files),
    and an empty/missing dir yields ``entries: []``. ``base_url`` is
    prefixed to the file name to produce each entry's ``url``.
    """
    entries = []
    try:
        names = os.listdir(payload_dir)
    except OSError as exc:
        LOG.debug("Could not list %s: %s", payload_dir, type(exc).__name__)
        names = []
    for name in sorted(names):
        path = os.path.join(payload_dir, name)
        if os.path.isdir(path):
            continue  # only top-level files are redeployable payloads
        if not os.path.isfile(path):
            continue
        digest = hash_file(path)
        if not digest:
            continue  # unreadable file: not publishable
        try:
            size = os.path.getsize(path)
        except OSError as exc:
            LOG.debug("Could not size %s: %s", path, type(exc).__name__)
            continue
        url = base_url + name if base_url else name
        entries.append(
            asdict(ManifestEntry(name=name, size=size, sha256=digest, url=url))
        )
    return {
        "version": MANIFEST_VERSION,
        "generated": datetime.now(timezone.utc).isoformat(),
        "entries": entries,
    }


def sign_manifest(manifest: dict, key: str) -> str:
    """Return the hex HMAC-SHA1 signature of ``manifest`` under ``key``.

    The canonical form is
    ``json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()``
    so that whitespace/key order never change the signature, and the MAC
    key is ``derive_keys(key)[1]`` (the 'mac' half of the UFONet key
    pair), matching how core.crypto authenticates encrypted blobs.
    """
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    mac_key = derive_keys(key)[1]
    return hmac_sha1(mac_key, canonical).hex()


def verify_manifest(manifest: dict, key: str, signature: str) -> bool:
    """Constant-time check that ``signature`` matches ``manifest``.

    Returns False (never raises) for a missing/extra keys, a non-dict
    manifest or a missing signature, so a malformed manifest file is
    simply refused instead of crashing the caller.
    """
    if not isinstance(manifest, dict) or not isinstance(signature, str):
        return False
    try:
        expected = sign_manifest(manifest, key)
    except (TypeError, ValueError) as exc:
        LOG.debug("Unsignable manifest: %s", type(exc).__name__)
        return False
    return hmac.compare_digest(expected, signature)


# ---------------------------------------------------------------- #
# manifest persistence
# ---------------------------------------------------------------- #
def write_manifest(manifest: dict, key: str, dest_dir: str) -> str:
    """Write ``dest_dir/MANIFEST_NAME`` and return its full path.

    The file holds ``{'manifest': ..., 'signature': ...}`` as JSON, so
    the manifest body and its MAC always travel together.
    """
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, MANIFEST_NAME)
    body = {"manifest": manifest, "signature": sign_manifest(manifest, key)}
    tmp = dest + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(body, handle)
    os.replace(tmp, dest)
    return dest


def load_manifest(path: str) -> tuple[dict, str]:
    """Parse a manifest file into ``(manifest, signature)``.

    Any problem (missing file, bad JSON, a body that is not the
    ``{'manifest': ..., 'signature': ...}`` shape, or a signature that
    is not a string) yields ``({}, '')`` - the caller then fails closed
    on verify_manifest().
    """
    try:
        with open(path, "r", encoding="utf-8") as handle:
            body = json.load(handle)
    except (OSError, ValueError) as exc:
        LOG.debug("Could not load manifest %s: %s", path, type(exc).__name__)
        return {}, ""
    if not isinstance(body, dict):
        return {}, ""
    manifest = body.get("manifest")
    signature = body.get("signature")
    if not isinstance(manifest, dict) or not isinstance(signature, str):
        return {}, ""
    return manifest, signature


# ---------------------------------------------------------------- #
# local state / planning
# ---------------------------------------------------------------- #
def verify_local_payloads(payload_dir: str, manifest: dict) -> tuple[dict[str, str], dict[str, str]]:
    """Return ``(local_hashes, missing)`` for the manifest's entries.

    ``local_hashes`` maps name -> sha256 hex of the file that exists
    locally (only for entries whose file is present), ``missing`` maps
    name -> the manifest sha256 for the entries that have no local
    file. Mismatching content still appears in ``local_hashes`` with its
    (different) local digest: the *plan* is what decides what needs
    (re)fetching, the caller decides how to report it.
    """
    local_hashes = {}
    missing = {}
    for entry in _entries(manifest):
        path = os.path.join(payload_dir, entry.name)
        if os.path.isfile(path):
            local_hashes[entry.name] = hash_file(path)
        else:
            missing[entry.name] = entry.sha256
    return local_hashes, missing


def deploy_plan(payload_dir: str, manifest: dict, force: bool = False) -> list[ManifestEntry]:
    """Entries that are missing locally or whose local sha256 differs.

    With ``force=True`` every entry is planned (``--force-redeploy``): the
    local hashes are ignored, for recovering a poisoned local payload set.
    Malformed entries are ignored, and the result is sorted by name so a
    redeploy is deterministic.
    """
    plan = []
    for entry in _entries(manifest):
        path = os.path.join(payload_dir, entry.name)
        if force or not os.path.isfile(path) or hash_file(path) != entry.sha256:
            plan.append(entry)
    plan.sort(key=lambda entry: entry.name)
    return plan


# ---------------------------------------------------------------- #
# redeploy
# ---------------------------------------------------------------- #
def redeploy(payload_dir: str, manifest: dict, key: str, fetcher=None, signature: str = "", force: bool = False) -> dict:
    """Fetch and install every manifest entry the node is missing.

    The manifest signature is verified FIRST: on failure nothing is even
    planned and ``{'ok': False, 'reason': 'bad signature', ...}`` comes
    back. Otherwise each planned entry is fetched through ``fetcher``
    (default ``core.net.fetch``: an ``(ok, response)`` pair where a 200
    answer carries the bytes in ``response.content``), its sha256 is
    recomputed and compared against the manifest, and only verified
    bytes are written - atomically (``.tmp`` then rename). Never raises
    and never writes unverified bytes; a fetch error or a hash mismatch
    only lands the name in the ``failed`` list.

    The signature comes either from the ``signature`` argument (the
    ``load_manifest`` shape, which hands back ``(manifest, signature)``)
    or, when the caller passes the manifest file's whole body, from the
    manifest's own ``'signature'`` key; either way the Mac is verified
    over the manifest WITH that key excluded, so a signature stashed
    inside the dict does not change what gets signed.
    """
    if fetcher is None:
        fetcher = net.fetch
    result = {"ok": True, "reason": "", "fetched": 0, "verified": 0, "failed": []}
    try:
        if not signature and isinstance(manifest, dict):
            # caller passed the manifest file's whole body: the Mac is in it
            embedded = manifest.get("signature", "")
            signature = embedded if isinstance(embedded, str) else ""
        if not verify_manifest(_unsigned(manifest), key, signature or ""):
            return {
                "ok": False,
                "reason": "bad signature",
                "fetched": 0,
                "verified": 0,
            }
        result["failed"] = _redeploy_entries(
            payload_dir, deploy_plan(payload_dir, manifest, force=force), fetcher, result
        )
    except Exception as exc:  # a redeploy must never take the caller down
        LOG.debug("Redeploy aborted: %s: %s", type(exc).__name__, exc)
        result["ok"] = False
        result["reason"] = type(exc).__name__
    return result


# ---------------------------------------------------------------- #
# internals
# ---------------------------------------------------------------- #
def _unsigned(manifest: dict) -> dict:
    """``manifest`` without its ``'signature'`` key (what was signed)."""
    if not isinstance(manifest, dict) or "signature" not in manifest:
        return manifest
    return {k: v for k, v in manifest.items() if k != "signature"}


def _entries(manifest: dict) -> list[ManifestEntry]:
    """Manifest entries as dataclasses; malformed ones are skipped."""
    if not isinstance(manifest, dict):
        return []
    raw = manifest.get("entries")
    if not isinstance(raw, list):
        return []
    entries = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            entry = ManifestEntry(
                name=str(item.get("name", "")),
                size=int(item.get("size", 0)),
                sha256=str(item.get("sha256", "")),
                url=str(item.get("url", "")),
            )
        except (TypeError, ValueError):
            continue
        if not entry.name or not entry.sha256:
            continue
        if safe_shared_name(entry.name) != entry.name:
            # a payload name must be a bare file name: '../x' or 'a/b' would
            # write outside the payload dir
            LOG.warning("Ignoring manifest entry with unsafe name: %r", entry.name)
            continue
        if len(entry.url) > MAX_MANIFEST_ENTRY_LEN:
            LOG.warning("Ignoring manifest entry with oversized url: %r", entry.name)
            continue
        entries.append(entry)
        if len(entries) >= MAX_MANIFEST_ENTRIES:
            LOG.warning("Manifest carries more than %d entries -> refusing the rest",
                        MAX_MANIFEST_ENTRIES)
            break
    return entries


def _fetch_bytes(fetcher, url: str) -> bytes | None:
    """Payload bytes from ``fetcher``, or None when there are none.

    The default fetcher is core.net.fetch, i.e. an ``(ok, response)``
    pair where a completed request with status 200 and a ``.content``
    attribute carries the payload; a transport failure, a non-200
    status or an empty body counts as "no bytes".
    """
    allowed, reason = url_is_allowed(url, allow_private=ALLOW_PRIVATE_PAYLOAD_URLS)
    if not allowed:
        LOG.warning("Refusing to fetch payload from %s: %s", url, reason)
        return None
    outcome = fetcher(url)
    if not isinstance(outcome, tuple) or len(outcome) != 2:
        return None
    ok, response = outcome
    if not ok or response is None:
        return None
    if getattr(response, "status_code", None) != 200:
        return None
    content = getattr(response, "content", None)
    if not content or not isinstance(content, (bytes, bytearray)):
        return None
    if len(content) > MAX_PAYLOAD_BYTES:
        LOG.warning("Payload from %s exceeds %d bytes -> refusing",
                    url, MAX_PAYLOAD_BYTES)
        return None
    return bytes(content)


def _redeploy_entries(payload_dir: str, plan: list[ManifestEntry], fetcher, result: dict) -> list[str]:
    """Fetch/verify/write ``plan``; fill ``result`` and return failures."""
    failed = []
    try:
        os.makedirs(payload_dir, exist_ok=True)
    except OSError as exc:
        LOG.debug("Could not create %s: %s", payload_dir, type(exc).__name__)
        return [entry.name for entry in plan]
    for entry in plan:
        try:
            content = _fetch_bytes(fetcher, entry.url)
        except Exception as exc:
            # a broken fetcher is one failed payload, not a dead redeploy
            LOG.debug("Fetch of %s failed: %s", entry.name, type(exc).__name__)
            failed.append(entry.name)
            continue
        result["fetched"] += 1 if content else 0
        if not content:
            failed.append(entry.name)
            continue
        if hashlib.sha256(content).hexdigest() != entry.sha256:
            LOG.debug("Hash mismatch for %s: refusing to write it", entry.name)
            failed.append(entry.name)
            continue
        if not _write_atomic(os.path.join(payload_dir, entry.name), content):
            failed.append(entry.name)
            continue
        result["verified"] += 1
    return failed


def _write_atomic(path: str, content: bytes) -> bool:
    """Write ``content`` to ``path`` via a temp file + rename (or False)."""
    try:
        fd, tmp = tempfile.mkstemp(
            prefix=os.path.basename(path) + ".", suffix=".tmp", dir=os.path.dirname(path)
        )
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
            os.replace(tmp, path)
        except Exception:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        return True
    except OSError as exc:
        LOG.debug("Could not write %s: %s", path, type(exc).__name__)
        return False


__all__ = [
    "MANIFEST_NAME",
    "MANIFEST_VERSION",
    "PAYLOAD_DIR",
    "ManifestEntry",
    "build_manifest",
    "deploy_plan",
    "hash_file",
    "load_manifest",
    "redeploy",
    "sign_manifest",
    "verify_local_payloads",
    "verify_manifest",
    "write_manifest",
]