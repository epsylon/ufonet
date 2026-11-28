#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""core.p2p.swarm: torrent roster sharing, fully offline.

No sockets are opened and no router is contacted: a FakeRouter records the
magnets handed to it and answers from a script, so the publish/scan/merge/sync
logic can be exercised deterministically against a tempfile folder.
"""
import gzip
import hashlib
import importlib.util
import os
import shutil
import sys
import tempfile
import types

err = []

from core.p2p.swarm import (
    CATEGORIES,
    CATEGORY_ALIASES,
    LEGACY_BLOB_SUFFIX,
    SHARED_DIR,
    RosterSnapshot,
    merge_into_army,
    publish_snapshot,
    scan_shared,
    share_report,
    sync_magnets,
)
from core.p2p.torrent import MagnetResult, parse_magnet_file

MAGNETS = [
    "magnet:?xt=urn:btih:" + "a" * 40,
    "magnet:?xt=urn:btih:" + "b" * 40,
    "magnet:?xt=urn:btih:" + "c" * 40,
]

# ---------------------------------------------------------------------------
# core.roster is a sibling module written in parallel. When it is not on disk
# yet, install a tiny local stand-in (test-only: swarm.py never gets one) so the
# merge plumbing can still be exercised; when it exists, the real one is used.
# ---------------------------------------------------------------------------
try:
    importlib.import_module("core.roster")
    ROSTER = "core.roster (real module)"
except ImportError:
    def _clean_lines(lines):
        return [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]

    stub = types.ModuleType("core.roster")

    def _read_entries(path):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                return _clean_lines(fh.readlines())
        except OSError:
            return []

    def _write_entries(path, entries):
        with open(path, "w", encoding="utf-8") as fh:
            for entry in entries:
                fh.write(entry + "\n")

    def _merge_entries(existing, incoming):
        merged = list(existing)
        seen = set(existing)
        for entry in incoming:
            if entry not in seen:
                seen.add(entry)
                merged.append(entry)
        return merged

    stub.read_entries = _read_entries
    stub.write_entries = _write_entries
    stub.merge_entries = _merge_entries
    sys.modules["core.roster"] = stub
    ROSTER = "core.roster (local test stub)"

from core.roster import read_entries


class FakeRouter:
    """Records add_magnet calls; already-added magnets answer from .added()."""

    def __init__(self, added=(), silent=()):
        self._added = set(added)
        self._silent = set(silent)
        self.calls = []

    def added(self):
        return set(self._added)

    def add_magnet(self, magnet):
        self.calls.append(magnet)
        if magnet in self._silent:
            return None            # "empty result" the caller must skip
        self._added.add(magnet)
        return MagnetResult(True, "added")


def digest(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


tmp = tempfile.mkdtemp()
shared = os.path.join(tmp, SHARED_DIR.rstrip("/"))
try:
    # -- 1. publish_snapshot writes a gzip blob, scan_shared reads it back ----
    blob = publish_snapshot(shared, "zombies", [
        "http://z1.example.com/x",     # an entry
        "",                            # blank line -> dropped
        "   ",                         # whitespace only -> dropped
        "# a peer's note",             # comment -> dropped
        "http://z1.example.com/x",     # duplicate -> dropped
        "http://z2.example.com/y",
        "http://b32.example.i2p/z",    # .i2p entries ride along unchanged
    ])
    expected_blob = os.path.join(shared, "community_zombies.txt.gz")
    if blob != expected_blob:
        err.append(f"publish_snapshot returned {blob!r}, expected {expected_blob!r}")
    if not os.path.isfile(blob):
        err.append(f"publish_snapshot did not create {expected_blob}")
    else:
        with open(blob, "rb") as fh:
            magic = fh.read(2)
        if magic != b"\x1f\x8b":
            err.append(f"{os.path.basename(blob)} is not a gzip file (magic {magic!r})")
        with gzip.open(blob, "rt", encoding="utf-8") as fh:
            text = fh.read()
        if text != "http://z1.example.com/x\nhttp://z2.example.com/y\nhttp://b32.example.i2p/z\n":
            err.append(f"blob payload is not one-entry-per-line: {text!r}")
        if text.splitlines() != [l.strip() for l in text.splitlines()]:
            err.append("blob lines carry surrounding whitespace")

    scanned = scan_shared(shared)
    if scanned != {"zombies": ["http://z1.example.com/x", "http://z2.example.com/y",
                               "http://b32.example.i2p/z"]}:
        err.append(f"scan_shared after publish -> {scanned!r}")

    # a plain (non-gzip) peer file adds to the same category, de-duplicated
    with open(os.path.join(shared, "zombies.txt"), "w") as fh:
        fh.write("# plain roster\n\nhttp://z1.example.com/x\nhttp://z3.example.com/z\n")
    scanned = scan_shared(shared)
    if scanned.get("zombies") != ["http://z1.example.com/x", "http://z2.example.com/y",
                                  "http://b32.example.i2p/z", "http://z3.example.com/z"]:
        err.append(f"scan_shared did not merge/dedupe across files -> {scanned.get('zombies')!r}")
    os.remove(os.path.join(shared, "zombies.txt"))

    # every legacy blob name maps onto its category key
    for category in CATEGORIES:
        publish_snapshot(shared, category, ["1.2.3.4:80"])
    keys = scan_shared(shared)
    if sorted(keys) != sorted(CATEGORIES):
        err.append(f"scan_shared categories after publishing all 8: {sorted(keys)!r}")
    if keys.get("dnss") != ["1.2.3.4:80"] or keys.get("ntps") != ["1.2.3.4:80"]:
        err.append(f"plural categories mapped wrong: {keys!r}")

    # -- 2. junk names and empty files are ignored ---------------------------
    for category in CATEGORIES:
        os.remove(os.path.join(shared, "community_%s%s" % (category, LEGACY_BLOB_SUFFIX)))
    junk = os.path.join(tmp, "junk")
    os.makedirs(junk, exist_ok=True)
    with open(os.path.join(junk, "README"), "w") as fh:        # no extension
        fh.write("not a roster\n")
    with open(os.path.join(junk, "notes.txt"), "w") as fh:     # unknown name
        fh.write("1.2.3.4:80\n")
    with open(os.path.join(junk, "zombies.txt.part"), "w") as fh:   # partial download
        fh.write("1.2.3.4:80\n")
    with open(os.path.join(junk, "community_unknown.txt.gz"), "w") as fh:  # unknown category
        fh.write("this is not even gzip\n")
    with gzip.open(os.path.join(junk, "community_aliens.txt.gz"), "wt") as fh:
        fh.write("# only comments here\n\n   \n")               # comment-only
    with open(os.path.join(junk, "droids.txt"), "w") as fh:     # comment-only, plain
        fh.write("# nothing to see\n")
    with open(os.path.join(junk, "ucavs.txt"), "w") as fh:      # whitespace only
        fh.write("\n \n")
    os.makedirs(os.path.join(junk, "peer_subfolder"), exist_ok=True)
    with open(os.path.join(junk, "peer_subfolder", "snmps.txt"), "w") as fh:
        fh.write("1.2.3.4:161\n")                               # not top-level
    if scan_shared(junk) != {}:
        err.append(f"scan_shared returned junk: {scan_shared(junk)!r}")
    if scan_shared(os.path.join(tmp, "no_such_dir")) != {}:
        err.append("scan_shared on a missing folder must return {}")
    report = share_report(junk)
    if report != {"snapshots": 0, "categories": [], "magnets_added_hint": True}:
        err.append(f"share_report on an empty folder -> {report!r}")
    publish_snapshot(junk, "snmps", ["1.2.3.4:161", "5.6.7.8:161"], source="test")
    report = share_report(junk)
    if report["snapshots"] != 1 or report["categories"] != ["snmps"]:
        err.append(f"share_report does not count the snapshot: {report!r}")
    if report["magnets_added_hint"] is not False:
        err.append("share_report hint must clear once a roster is present")

    # -- 3. merge_into_army: dry run touches nothing, write appends ---------
    army = os.path.join(tmp, "botnet")
    os.makedirs(army, exist_ok=True)
    zombies_path = os.path.join(army, "zombies.txt")
    with open(zombies_path, "w") as fh:
        fh.write("http://old.example.com/1\nhttp://old.example.com/2\n")
    before = digest(zombies_path)
    paths = {"zombies": zombies_path, "aliens": os.path.join(army, "aliens.txt")}

    counts = merge_into_army(paths, {"zombies": ["http://new.example.com/1",
                                                "http://new.example.com/2",
                                                "http://old.example.com/1"]})
    if counts.get("zombies") != 2:
        err.append(f"dry_run counts -> {counts!r}, expected {{'zombies': 2}} (one entry already known)")
    if digest(zombies_path) != before:
        err.append("dry_run=True rewrote the botnet file")
    if set(counts) != {"zombies"}:
        err.append(f"dry_run touched other categories: {sorted(counts)!r}")

    # a category with no local path (not in BOTNET_FILES) is ignored, not invented
    counts = merge_into_army({"zombies": zombies_path}, {"aliens": ["1.2.3.4"]})
    if counts != {}:
        err.append(f"category without a local path should be ignored, got {counts!r}")

    counts = merge_into_army(paths, {"zombies": ["http://new.example.com/1",
                                                "http://new.example.com/2"]},
                             dry_run=False)
    if counts.get("zombies") != 2:
        err.append(f"merge_into_army(dry_run=False) counts -> {counts!r}")
    if digest(zombies_path) == before:
        err.append("merge_into_army(dry_run=False) did not write the file")
    written = read_entries(zombies_path)
    old = ["http://old.example.com/1", "http://old.example.com/2"]
    new = ["http://new.example.com/1", "http://new.example.com/2"]
    if sorted(written) != sorted(old + new):
        err.append(f"merged file lost entries: {written!r}")
    if [e for e in written if e in old] != old:
        err.append(f"merged file did not keep the existing entries in order: {written!r}")
    if len(written) != len(old) + len(new):
        err.append(f"merged file has duplicates: {written!r}")

    # merging into a missing local file starts from an empty army
    aliens_path = paths["aliens"]
    counts = merge_into_army(paths, {"aliens": ["http://alien.example.com/1"]},
                             dry_run=False)
    if counts.get("aliens") != 1:
        err.append(f"merge into a missing file -> {counts!r}")
    if read_entries(aliens_path) != ["http://alien.example.com/1"]:
        err.append(f"merge into a missing file wrote {read_entries(aliens_path)!r}")

    # a second merge with nothing new reports 0 and does not duplicate
    counts = merge_into_army(paths, {"zombies": ["http://new.example.com/1",
                                                "http://new.example.com/2"]},
                             dry_run=False)
    if counts.get("zombies") != 0:
        err.append(f"idempotent merge counts -> {counts!r}, expected 0")
    if len(read_entries(zombies_path)) != len(old) + len(new):
        err.append("idempotent merge duplicated entries")

    # -- 4. sync_magnets only adds what the router lacks --------------------
    magnet_file = os.path.join(tmp, "magnets.txt")
    with open(magnet_file, "w") as fh:
        fh.write("# UFONet shared rosters\n\n")
        fh.write(MAGNETS[0] + "\n")     # already on the router
        fh.write("   \n")
        fh.write(MAGNETS[1] + "\n")
        fh.write(MAGNETS[1] + "\n")     # duplicate
        fh.write(MAGNETS[2] + "\n")
        fh.write("#trailing comment\n")
    router = FakeRouter(added=[MAGNETS[0]])
    results = sync_magnets(router, magnet_file)
    if [r.ok for r in results] != [True, True]:
        err.append(f"sync_magnets results -> {results!r}")
    if router.calls != [MAGNETS[1], MAGNETS[2]]:
        err.append(f"sync_magnets called the router with {router.calls!r}")
    if len(results) != 2:
        err.append(f"sync_magnets returned {len(results)} results, expected 2")
    if not all(isinstance(r, MagnetResult) for r in results):
        err.append("sync_magnets must return MagnetResult objects")

    # a router that answers nothing for one magnet yields no result for it
    router = FakeRouter(added=[MAGNETS[0]], silent=[MAGNETS[1]])
    results = sync_magnets(router, magnet_file)
    if router.calls != [MAGNETS[1], MAGNETS[2]]:
        err.append(f"silent router got {router.calls!r}")
    if len(results) != 1 or results[0].detail != "added":
        err.append(f"empty router results were not skipped: {results!r}")

    # an already-complete router means an empty sync (no re-announce)
    router = FakeRouter(added=MAGNETS)
    if sync_magnets(router, magnet_file) != []:
        err.append("sync_magnets should skip magnets already in router.added()")
    if router.calls != []:
        err.append(f"sync_magnets re-announced known magnets: {router.calls!r}")
    if sync_magnets(router, os.path.join(tmp, "missing_magnets.txt")) != []:
        err.append("sync_magnets on a missing file must return []")
    if sync_magnets(None, magnet_file) != []:
        err.append("sync_magnets(None, ...) must return []")

    # -- 5. bad input: nothing raises, nothing is written -------------------
    if publish_snapshot(shared, "blackholes", ["1.2.3.4"]) != "":
        err.append("publish_snapshot accepted an unknown category")
    if publish_snapshot(shared, "zombies", []) != "":
        err.append("publish_snapshot accepted an empty roster")
    if publish_snapshot(shared, "zombies", ["", "   ", "# only a note"]) != "":
        err.append("publish_snapshot accepted a roster with no usable entries")
    if publish_snapshot(shared, "zombies", [None, 42, ["not", "a", "string"]]) != "":
        err.append("publish_snapshot accepted a non-string roster")
    if os.path.isdir(shared) and os.listdir(shared):
        err.append(f"rejected publish_snapshot calls created files: {os.listdir(shared)!r}")
    if publish_snapshot(None, "zombies", ["1.2.3.4"]) == "":
        err.append("publish_snapshot(None, ...) should fall back to SHARED_DIR")
    fallback = os.path.join(SHARED_DIR, "community_zombies.txt.gz")
    if not os.path.isfile(fallback):
        err.append(f"publish_snapshot(None, ...) did not write {fallback}")
    else:
        os.remove(fallback)
        if os.path.isdir(SHARED_DIR) and not os.listdir(SHARED_DIR):
            os.rmdir(SHARED_DIR)

    # a category with stray case/spacing is normalised, not rejected
    normalised = os.path.join(tmp, "normalised")
    if publish_snapshot(normalised, "Zombies ", ["1.2.3.4"]) != \
            os.path.join(normalised, "community_zombies.txt.gz"):
        err.append("publish_snapshot should accept a category with stray case/spacing")

    # aliases cover the legacy blob names, the Settings names and the plurals
    if CATEGORY_ALIASES.get("community_zombies.txt.gz") != "zombies":
        err.append("legacy blob alias community_zombies.txt.gz missing")
    for legacy, category in [("dns.txt", "dnss"), ("ntp.txt", "ntps"), ("snmp.txt", "snmps"),
                             ("dnss.txt", "dnss"), ("ntps.txt", "ntps"), ("snmps.txt", "snmps")]:
        if CATEGORY_ALIASES.get(legacy) != category:
            err.append(f"CATEGORY_ALIASES[{legacy!r}] != {category!r}")
    if len(set(CATEGORY_ALIASES.values())) != len(CATEGORIES):
        err.append("CATEGORY_ALIASES does not cover all 8 categories")

    # a snapshot is a frozen value object with tuple entries
    snap = RosterSnapshot(category="zombies", entries=("a", "b"), source="x.txt", created=1.0)
    if not isinstance(snap.entries, tuple):
        err.append("RosterSnapshot.entries should be a tuple")
    try:
        snap.entries = ("c",)
        err.append("RosterSnapshot should be frozen")
    except Exception:
        pass
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    # never leave a stray shared_bots/ behind when publish_snapshot is handed
    # no folder at all (only the file this test itself created is removed)
    fallback = os.path.join(SHARED_DIR, "community_zombies.txt.gz")
    try:
        if os.path.isfile(fallback):
            os.remove(fallback)
        if os.path.isdir(SHARED_DIR) and not os.listdir(SHARED_DIR):
            os.rmdir(SHARED_DIR)
    except OSError:
        pass

print(f"shared dir constant: {SHARED_DIR}")
print(f"roster backend used: {ROSTER}")
print(f"categories: {len(CATEGORIES)} / aliases: {len(CATEGORY_ALIASES)} / "
      f"magnets added: {len(MAGNETS) - 1} of {len(MAGNETS)}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)