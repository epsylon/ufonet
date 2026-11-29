#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Swarm roster sharing over I2P torrents: the [Blackhole] successor.

This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA

What this module replaces
-------------------------
The old bot sharing (``core/tools/blackhole.py``, a.k.a. the [AI] threads)
moved rosters around as **gzip blobs over plain HTTP** against a *hardcoded*
IP: ``Settings.blackhole`` -> ``46.163.118.220`` (see also
``github_zombies``). Nothing about that was decentralized:

* one IP was the single point of failure *and* the single point of trust, so
  taking it down (or spoofing it) took the whole community feed with it;
* every upload went out in the clear, so the act of sharing identified both
  the operator and the roster;
* the blobs landed in a magic folder (``/tmp/blackhole``) and were merged with
  ``shutil.move`` gymnastics into ``/var/www/ufonet/*.txt.gz``, which meant the
  whole flow only worked if the operator already ran a writable web root;
* the "AI" thread swallowed every failure in bare ``except:`` blocks, so a
  blackholed blackhole looked exactly like a quiet one.

The redesign shares the very same rosters as **magnet torrents over I2P**: the
operator's router (i2psnark, driven by :mod:`core.p2p.torrent`) downloads
peers' folders into a local ``shared_bots/`` directory, and this module turns
those downloaded files into usable rosters. There is no server to point at, no
roster host to seize, and no HTTP upload that identifies the seeder.

Data format
-----------
A peer publishes one file per category, named exactly like the legacy blobs so
that anything still expecting the old names keeps working::

    community_zombies.txt.gz     (one address per line, UTF-8, LF)
    community_aliens.txt.gz
    ...                          (8 attackable categories, see CATEGORIES)

The payload is a *plain gzip text file*, one roster entry per line, blank lines
and ``#`` comments ignored on read. Peers that prefer not to gzip may drop the
same roster as a plain ``zombies.txt`` / ``dns.txt`` next to it; both spellings
map onto the same category via :data:`CATEGORY_ALIASES`.

Public API
----------
- :data:`SHARED_DIR` -- default landing folder for torrent downloads.
- :class:`RosterSnapshot` -- one parsed file, immutable.
- :func:`publish_snapshot` -- write one category blob for our own roster.
- :func:`scan_shared` -- read the landing folder into ``{category: entries}``.
- :func:`merge_into_army` -- merge that into the local botnet files
  (dry-run by default, so a stray call can never rewrite the army).
- :func:`sync_magnets` -- add peers' magnets to the local router.
- :func:`share_report` -- one-line status for the ``/check`` view.

Every helper here is offline and side-effect-light: nothing dials the network
(that is :mod:`core.p2p.torrent`'s job) and nothing writes to ``botnet/`` unless
``merge_into_army(dry_run=False)`` is called explicitly.
"""

from __future__ import annotations

import gzip
import logging
import os
import time
from dataclasses import dataclass
from typing import Iterable

from core.p2p.torrent import I2PRouter, MagnetResult, parse_magnet_file
from core.p2p.guard import (MAX_BLOB_BYTES, MAX_ENTRIES_PER_CATEGORY,
                            MAX_MAGNET_FILE_BYTES, MAX_MAGNETS_PER_PASS,
                            cap_entries, safe_gunzip_text, safe_shared_name,
                            valid_entry)

LOG = logging.getLogger("ufonet.p2p.swarm")

# --- naming ---------------------------------------------------------------
# Default folder the router's i2psnark drops peer downloads into. Kept as a
# constant (not a Settings field) because it is a *local* convention, not a
# policy: operators point --p2p-dir at whatever i2psnark is configured for.
SHARED_DIR = "shared_bots/"

# Blob naming kept 1:1 with the old blackhole feed ("community_zombies.txt.gz",
# "community_aliens.txt.gz", ...) so existing consumers keep working after the
# HTTP transport under them disappears.
LEGACY_BLOB_PREFIX = "community_"
LEGACY_BLOB_SUFFIX = ".txt.gz"

# The 8 attackable categories, in the order core/settings.py lists them.
CATEGORIES: tuple[str, ...] = ("zombies", "aliens", "droids", "ucavs", "rpcs", "dnss", "ntps", "snmps")

# File name -> category key. Covers the legacy blackhole blob names, the plain
# names Settings points at (botnet/dns.txt, botnet/ntp.txt, botnet/snmp.txt) and
# the plural spellings peers naturally use, so a folder dropped by any peer
# seeds the same army.
CATEGORY_ALIASES: dict[str, str] = {
    # --- legacy blackhole blobs (community_<category>.txt.gz) ---------------
    "community_zombies.txt.gz": "zombies",
    "community_aliens.txt.gz": "aliens",
    "community_droids.txt.gz": "droids",
    "community_ucavs.txt.gz": "ucavs",
    "community_rpcs.txt.gz": "rpcs",
    "community_dnss.txt.gz": "dnss",
    "community_ntps.txt.gz": "ntps",
    "community_snmps.txt.gz": "snmps",
    # --- plain rosters, Settings spelling -----------------------------------
    "zombies.txt": "zombies",
    "aliens.txt": "aliens",
    "droids.txt": "droids",
    "ucavs.txt": "ucavs",
    "rpcs.txt": "rpcs",
    "dns.txt": "dnss",
    "ntp.txt": "ntps",
    "snmp.txt": "snmps",
    # --- plain rosters, plural (category-key) spelling ----------------------
    "dnss.txt": "dnss",
    "ntps.txt": "ntps",
    "snmps.txt": "snmps",
}

# Lines that are never roster entries (a peer's notes, a partial file, an empty
# placeholder i2psnark leaves behind while a download is still running).
_COMMENT_PREFIXES: tuple[str, ...] = ("#", ";")

__all__ = [
    "SHARED_DIR",
    "LEGACY_BLOB_PREFIX",
    "LEGACY_BLOB_SUFFIX",
    "CATEGORIES",
    "CATEGORY_ALIASES",
    "RosterSnapshot",
    "publish_snapshot",
    "scan_shared",
    "merge_into_army",
    "sync_magnets",
    "share_report",
]


@dataclass(frozen=True)
class RosterSnapshot:
    """One shared roster file, already parsed and sanitised.

    ``entries`` is a **tuple**, not a list: a snapshot is a value object. It is
    frozen (hashable, so it can sit in a set or be used as a dict key), it can
    be handed to another thread without a lock, and nobody can accidentally
    mutate a roster that is about to be written out. The list-shaped friend of
    this class is what :func:`scan_shared` returns -- ``dict[str, list[str]]``
    -- because ``core.roster`` reads and writes lists and callers concatenate
    them.
    """

    category: str
    entries: tuple[str, ...]
    source: str
    created: float


# --- helpers ---------------------------------------------------------------


def _clean_entries(entries: Iterable[str] | None) -> list[str]:
    """Strip, drop blanks/comments and de-duplicate, preserving first-seen order.

    Accepts any iterable of strings (a list, a tuple, a generator, the lines of
    a file) and never raises on junk: non-strings are skipped.
    """
    cleaned: list[str] = []
    seen: set[str] = set()
    for entry in entries or ():
        if not isinstance(entry, str):
            continue
        line = entry.strip()
        if not line or line.startswith(_COMMENT_PREFIXES):
            continue
        if not valid_entry(line):
            LOG.debug("Skipping unsanitary roster line (%d chars)", len(line))
            continue
        if line in seen:
            continue
        seen.add(line)
        cleaned.append(line)
    return cleaned


def _read_entries(path: str, limit: int = MAX_ENTRIES_PER_CATEGORY) -> list[str]:
    """Read one shared file (plain ``.txt`` or legacy ``community_*.txt.gz``).

    Both branches are byte-capped AND entry-capped WHILE READING: a peer's
    ``community_*.txt.gz`` that expands past ``MAX_BLOB_BYTES`` (decompression
    bomb) or a plain ``.txt`` over that cap is REFUSED with a ValueError, and
    reading stops at *limit* entries -- otherwise 8 files of 8-byte lines
    materialise half a gigabyte before the category cap ever runs.
    """
    if path.endswith(LEGACY_BLOB_SUFFIX):
        text, reason = safe_gunzip_text(path, max_bytes=MAX_BLOB_BYTES)
        if text is None:
            raise ValueError(reason or "unusable blob")
        out: list[str] = []
        for line in text.splitlines():
            out.append(line)
            if len(out) >= limit:
                LOG.warning("%s: stopped reading at the %d-entry cap",
                            path, limit)
                break
        return _clean_entries(out)
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_BLOB_BYTES + 1)
    except OSError as exc:
        raise ValueError("unreadable file (%s)" % type(exc).__name__) from exc
    if len(raw) > MAX_BLOB_BYTES:
        raise ValueError("file exceeds %d bytes" % MAX_BLOB_BYTES)
    lines = raw.decode("utf-8", "replace").splitlines(limit)
    if len(lines) >= limit:
        LOG.warning("%s: stopped reading at the %d-entry cap", path, limit)
    return _clean_entries(lines)


def _shared_files(shared_dir: str) -> list[str]:
    """Top-level candidate file names in *shared_dir* (sub-folders are ignored).

    i2psnark downloads into a folder per torrent, but a peer's folder is also
    free to drop loose files at the top level; only that top level is scanned so
    a half-finished sub-directory can never be mistaken for a roster.
    """
    try:
        names = os.listdir(shared_dir or "")
    except OSError as exc:
        LOG.debug("No shared folder %r (%s)", shared_dir, type(exc).__name__)
        return []
    found: list[str] = []
    for name in sorted(names):
        if safe_shared_name(name) is None:
            LOG.debug("Skipping unsafe shared name: %r", name)
            continue
        path = os.path.join(shared_dir, name)
        try:
            if os.path.islink(path):
                # a symlinked roster (or a link to /etc/passwd) is peer input
                # we did not ask for: never read it, never re-seed it
                LOG.warning("Skipping symlinked shared file: %s", name)
                continue
            if not os.path.isfile(path):
                continue
        except OSError:  # unreadable entry / broken symlink
            continue
        if not (name.endswith(".txt") or name.endswith(LEGACY_BLOB_SUFFIX)):
            continue
        found.append(name)
    return found


def _scan_snapshots(shared_dir: str) -> dict[str, list[RosterSnapshot]]:
    """Parse *shared_dir* into ``{category: [RosterSnapshot, ...]}``.

    Unknown names, garbage files and empty/comment-only rosters are skipped with
    a debug line, never with a traceback: a folder full of peer debris is the
    normal case, not an error.
    """
    snapshots: dict[str, list[RosterSnapshot]] = {}
    budget: dict[str, int] = {}
    for name in _shared_files(shared_dir):
        category = CATEGORY_ALIASES.get(name)
        if category is None:
            LOG.debug("Skipping %s: not a known roster name", name)
            continue
        path = os.path.join(shared_dir, name)
        try:
            left = budget.get(category, MAX_ENTRIES_PER_CATEGORY)
            entries = tuple(_read_entries(path, limit=left))
            budget[category] = max(0, left - len(entries))
        except (OSError, EOFError, gzip.BadGzipFile, UnicodeError) as exc:
            # A truncated .gz from an interrupted download lands here.
            LOG.debug("Skipping %s: %s", name, type(exc).__name__)
            continue
        except ValueError as exc:
            # A cap fired: bomb, oversized file, non-gzip junk. Say so out
            # loud -- the operator chose to trust this folder.
            LOG.warning("Refusing %s: %s", name, exc)
            continue
        if not entries:
            LOG.debug("Skipping %s: no usable entries", name)
            continue
        try:
            created = os.path.getmtime(path)
        except OSError:
            created = 0.0
        snapshots.setdefault(category, []).append(
            RosterSnapshot(category=category, entries=entries, source=name, created=created)
        )
    return snapshots


# --- public API ------------------------------------------------------------


def publish_snapshot(shared_dir: str, category: str, entries: Iterable[str],
                     source: str = "local") -> str:
    """Write our own roster category out as a shareable legacy-named blob.

    The blob lands at ``<shared_dir>/community_<category>.txt.gz`` -- the
    legacy blackhole spelling on purpose, so anything still expecting those
    names (an old consumer, a peer on the previous release) keeps working, and
    only the transport underneath changes from HTTP to torrents.

    Entries are written one per line. Blank lines, ``#``/``;`` comments and
    duplicates are dropped, so the blob is safe to re-publish in a loop.

    Returns the path written, or ``''`` when there was nothing to publish
    (unknown category, no usable entries, unwritable folder). This function
    never raises: a peer that cannot publish should not be able to crash an
    attack run.
    """
    category = (category or "").strip().lower()
    if category not in CATEGORIES:
        LOG.warning("Not publishing: %r is not a roster category", category)
        return ""

    cleaned = _clean_entries(entries)
    if not cleaned:
        LOG.warning("Not publishing %s: no usable entries", category)
        return ""
    cleaned, dropped = cap_entries(cleaned)
    if dropped:
        LOG.warning("Publishing %s: %d entries over the %d cap were dropped",
                    category, dropped, MAX_ENTRIES_PER_CATEGORY)

    target_dir = shared_dir or SHARED_DIR
    path = os.path.join(target_dir, LEGACY_BLOB_PREFIX + category + LEGACY_BLOB_SUFFIX)
    try:
        if not os.path.isdir(target_dir):
            os.makedirs(target_dir, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for entry in cleaned:
                handle.write(entry + "\n")
    except (OSError, UnicodeError) as exc:
        LOG.warning("Could not publish %s snapshot to %s (%s)",
                    category, path, type(exc).__name__)
        return ""

    LOG.info("Published %s %s snapshot: %s (%d entries) -> %s",
             source, category, LEGACY_BLOB_PREFIX + category + LEGACY_BLOB_SUFFIX,
             len(cleaned), path)
    return path


def scan_shared(shared_dir: str) -> dict[str, list[str]]:
    """Read the torrent landing folder into ``{category: [entries, ...]}``.

    Merges every file that maps to the same category (a legacy
    ``community_zombies.txt.gz`` plus a peer's plain ``zombies.txt``), dropping
    duplicates across files while keeping first-seen order. Only non-empty
    categories are returned, so ``if scan_shared(d):`` means "there is
    something to merge".
    """
    merged: dict[str, list[str]] = {}
    for category, snapshots in _scan_snapshots(shared_dir).items():
        entries: list[str] = []
        seen: set[str] = set()
        for snapshot in snapshots:
            for entry in snapshot.entries:
                if entry in seen:
                    continue
                seen.add(entry)
                entries.append(entry)
        if not entries:
            continue
        entries, dropped = cap_entries(entries)
        if dropped:
            LOG.warning("%s: %d entries over the %d cap were not merged",
                        category, dropped, MAX_ENTRIES_PER_CATEGORY)
        merged[category] = entries
    return merged


def merge_into_army(paths: dict[str, str], incoming: dict[str, list[str]], dry_run: bool = True) -> dict[str, int]:
    """Merge shared rosters into the local botnet files.

    *paths* is a ``{category: botnet file}`` mapping (``Settings.BOTNET_FILES``)
    and *incoming* is what :func:`scan_shared` returned. Categories with no
    local path, and categories with nothing incoming, are ignored.

    Returns ``{category: number of NEW entries}`` for every category touched.
    With ``dry_run=True`` (the default) nothing is written at all -- not even a
    touch -- so callers can show "12 new zombies" before asking for permission;
    with ``dry_run=False`` the merged list is written back through
    ``core.roster.write_entries``.

    Local order is preserved: entries already in the file keep their place and
    new ones are appended, which is the merge order the old blackhole AI used.
    """
    # Imported at call time, not at module import time: core.roster is the
    # newer sibling being written in parallel, and a late import here keeps
    # core.p2p.swarm importable (for scan/publish) even if roster is not there
    # yet, with no import cycle in either direction.
    from core.roster import append_entries, read_entries

    counts: dict[str, int] = {}
    for category, entries in (incoming or {}).items():
        target = (paths or {}).get(category)
        if not target or not entries:
            continue
        try:
            existing = read_entries(target) if os.path.exists(target) else []
        except OSError as exc:
            # "cannot read" is not "empty": refuse rather than rewrite what
            # the file may hold (see core.roster.read_entries)
            LOG.warning("Refusing to merge into unreadable %s (%s)", target, exc)
            continue

        known = set(existing)
        new = [entry for entry in entries
               if isinstance(entry, str) and entry.strip() not in known]
        counts[category] = len(new)
        LOG.debug("merge_into_army(%s): %d existing + %d incoming -> %d new",
                  category, len(existing), len(entries), len(new))

        if dry_run or not new:
            continue  # 0 new is a valid report ("already up to date")
        # append mode: the operator's comments, blank lines and duplicates in
        # botnet/*.txt survive a peer merge, exactly like the legacy blackhole
        written, _ = append_entries(target, new)
        if written:
            LOG.info("Merged %s: %d new entries appended to %s",
                     category, written, target)
        else:
            LOG.warning("Could not write %s to %s", category, target)
            counts.pop(category, None)  # a failed write is not "0 new"
    return counts


def sync_magnets(router: I2PRouter | None, magnet_file: str) -> list[MagnetResult]:
    """Add every magnet in *magnet_file* that the router does not have yet.

    Backs the ``--magnet FILE`` flag: the file holds one magnet link per line
    (blank lines and ``#`` comments skipped, duplicates dropped by
    :func:`core.p2p.torrent.parse_magnet_file`), and links already reported by
    ``router.added()`` are skipped so a repeated sync is a no-op instead of a
    full re-announce.

    Returns one :class:`~core.p2p.torrent.MagnetResult` per magnet actually
    handed to the router, so the caller can report ok/failed per link. A missing
    or unreadable magnet file yields ``[]``. ``I2PRouter.add_magnet`` never
    raises by contract, so nothing is caught here: the fallible step is parsing
    the file, and that one is guarded. Never raises.
    """
    results: list[MagnetResult] = []
    if router is None or not hasattr(router, "add_magnet"):
        LOG.debug("sync_magnets: no usable router, nothing to add")
        return results

    try:
        if os.path.getsize(magnet_file) > MAX_MAGNET_FILE_BYTES:
            LOG.warning("Magnet file %s exceeds %d bytes -> refusing",
                        magnet_file, MAX_MAGNET_FILE_BYTES)
            return results
        magnets = parse_magnet_file(magnet_file) or []
        already = router.added() if hasattr(router, "added") else set()
    except OSError as exc:
        LOG.debug("Could not read magnets from %s (%s)",
                  magnet_file, type(exc).__name__)
        return results
    except Exception as exc:  # a router object should never get us here
        LOG.warning("Could not read magnets from %s (%s)",
                    magnet_file, type(exc).__name__)
        return results

    added = 0
    for magnet in magnets:
        if not magnet or magnet in already:
            continue
        if added >= MAX_MAGNETS_PER_PASS:
            LOG.warning("Magnet pass stopped at the %d-add budget (%d links in %s)",
                        MAX_MAGNETS_PER_PASS, len(magnets), magnet_file)
            break
        result = router.add_magnet(magnet)
        if result is None:
            continue
        results.append(result)
        if getattr(result, "ok", False):
            added += 1
    if not results:
        LOG.debug("sync_magnets: no new magnets in %s", magnet_file)
    return results


def share_report(shared_dir: str) -> dict:
    """Small status dict for the ``/check`` line.

    ``snapshots`` is how many recognisable roster files the folder holds,
    ``categories`` the category keys they mapped to, and ``magnets_added_hint``
    is True when the folder yielded nothing at all -- i.e. the swarm has no
    rosters yet and the operator probably still needs ``--magnet FILE``.
    """
    snapshots = _scan_snapshots(shared_dir)
    files = [snapshot for category in snapshots.values() for snapshot in category]
    return {
        "snapshots": len(files),
        "categories": sorted(snapshots),
        "magnets_added_hint": not snapshots,
    }