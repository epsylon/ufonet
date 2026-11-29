#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
from __future__ import annotations

import logging
import os
from typing import Iterable

from ._botnet import is_placeholder # re-export: single source of truth for placeholder detection
from .settings import Settings

LOG = logging.getLogger('ufonet.roster')

__all__ = [
    "read_entries", "is_placeholder", "load_category", "load_all",
    "merge_entries", "write_entries", "merge_category_file", "append_entries",
]

def read_entries(path: str) -> list[str]:
    """Read a bot list file: strip whitespace/newlines, drop blank and '#'
    comment lines, dedupe preserving first-seen order.

    A MISSING file yields [] (the normal "no roster yet" case). Any other
    failure (permissions, a directory, a stale handle, a NUL in the path)
    PROPAGATES: treating "cannot read" as "empty" would let a later merge
    rewrite an unreadable roster from the incoming entries alone and destroy
    it. Same catch-tuple as core.settings.count_lines.
    """
    entries = []
    seen = set()
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                entry = line.strip()
                if not entry or entry.startswith('#'):
                    continue
                if entry in seen:
                    continue
                seen.add(entry)
                entries.append(entry)
    except FileNotFoundError:
        return []
    except (OSError, UnicodeError, TypeError, ValueError) as e:
        LOG.debug("roster: cannot read %s: %s", path, e)
        raise
    return entries

def load_category(path: str, drop_placeholders: bool = False) -> list[str]:
    """Read one bot list; when drop_placeholders, filter out placeholder
    entries (TEST-NET IPs, <TBD:...> dork templates, blank strings)."""
    entries = read_entries(path)
    if drop_placeholders:
        entries = [entry for entry in entries if not is_placeholder(entry)]
    return entries

def load_all(settings: Settings | None = None, drop_placeholders: bool = False) -> dict[str, list[str]]:
    """Load every BOTNET_FILES category -> {category: [entries]}.
    Missing/unreadable files become []. Never raises."""
    if settings is None:
        settings = Settings()
    roster = {}
    for category, path in settings.BOTNET_FILES.items():
        try:
            roster[category] = load_category(path, drop_placeholders=drop_placeholders)
        except OSError as e:
            LOG.warning("roster: cannot load %s (%s) -> treating as empty", category, e)
            roster[category] = []
    return roster

def merge_entries(existing: Iterable[str], incoming: Iterable[str]) -> list[str]:
    """Union of two entry lists: existing order first, then new incoming
    entries; deduped; blank and '#' lines skipped; sides stripped."""
    merged = []
    seen = set()
    for raw in list(existing) + list(incoming):
        if not isinstance(raw, str):
            continue  # a peer's junk must not become the string "None" in a list
        entry = raw.strip()
        if not entry or entry.startswith('#'):
            continue
        if entry in seen:
            continue
        seen.add(entry)
        merged.append(entry)
    return merged

def write_entries(path: str, entries: Iterable[str]) -> int:
    """Write entries one per line (trailing newline). Returns the count
    written, or -1 on OSError (never raises).

    ATOMIC on purpose: the legacy merge path appended with open(path, 'a'),
    and the first rewrite funnelled through open(path, 'w') truncated the
    file at open() -- a crash mid-write (Ctrl-C, ENOSPC, kill) left a partial
    roster and destroyed every entry not yet re-written. Writing to a temp
    file in the same directory and os.replace()ing it makes the swap
    all-or-nothing, the same pattern core/herd.py uses for its HTML report.
    """
    count = 0
    tmp = "%s.tmp.%d" % (path, os.getpid())
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            for entry in entries:
                f.write(entry + os.linesep)
                count += 1
        os.replace(tmp, path)
    except OSError as e:
        LOG.warning("roster: cannot write %s: %s", path, e)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return -1
    return count

def append_entries(path: str, incoming: Iterable[str]) -> tuple[int, list[str]]:
    """Append only the entries the file does not have yet; return (num_new, new).

    The legacy merge semantic: open(path, 'a') and append the unknown entries,
    leaving every other byte (comments, blank lines, the operator's duplicates)
    untouched. Use this for the download/dork/p2p merge paths; write_entries
    stays for the two intentional whole-file rewrite modes (--attack-me,
    -t/--test-all). Returns (0, []) when the file cannot be read or appended.
    """
    try:
        existing = read_entries(path)
    except OSError as exc:
        LOG.warning("roster: refusing to append to unreadable %s (%s)", path, exc)
        return 0, []
    known = set(existing)
    new = [e for e in incoming if isinstance(e, str) and e.strip()
           and e.strip() not in known and not e.strip().startswith('#')]
    if not new:
        return 0, []
    try:
        with open(path, 'a', encoding='utf-8') as f:
            for entry in new:
                f.write(entry.strip() + os.linesep)
    except OSError as exc:
        LOG.warning("roster: cannot append to %s (%s)", path, exc)
        return 0, []
    return len(new), new


def merge_category_file(path: str, incoming: Iterable[str], dry_run: bool = True) -> tuple[int, list[str]]:
    """Merge incoming entries into a bot list file.
    dry_run=True  -> (num_new, new_entries) without touching the file.
    dry_run=False -> same tuple, after rewriting the merged list."""
    try:
        existing = read_entries(path)
    except OSError as e:
        # "cannot read" is not "empty": refuse to rewrite a file we cannot
        # read, instead of destroying whatever it holds.
        LOG.warning("roster: refusing to merge into unreadable %s (%s)", path, e)
        return 0, []
    merged = merge_entries(existing, incoming)
    known = set(existing)
    new_entries = [entry for entry in merged if entry not in known]
    num_new = len(new_entries)
    if not dry_run:
        if write_entries(path, merged) < 0:
            LOG.warning("roster: merged entries for %s were NOT written", path)
            return 0, []
    return num_new, new_entries