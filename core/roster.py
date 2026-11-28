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
from typing import Iterable

from ._botnet import is_placeholder # re-export: single source of truth for placeholder detection
from .settings import Settings

LOG = logging.getLogger('ufonet.roster')

__all__ = [
    "read_entries", "is_placeholder", "load_category", "load_all",
    "merge_entries", "write_entries", "merge_category_file",
]

def read_entries(path: str) -> list[str]:
    """Read a bot list file: strip whitespace/newlines, drop blank and '#'
    comment lines, dedupe preserving first-seen order. Missing/unreadable
    file -> [] (never raises)."""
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
    except OSError as e:
        LOG.debug("roster: cannot read %s: %s", path, e)
        return []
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
        roster[category] = load_category(path, drop_placeholders=drop_placeholders)
    return roster

def merge_entries(existing: Iterable[str], incoming: Iterable[str]) -> list[str]:
    """Union of two entry lists: existing order first, then new incoming
    entries; deduped; blank and '#' lines skipped; sides stripped."""
    merged = []
    seen = set()
    for raw in list(existing) + list(incoming):
        entry = str(raw).strip()
        if not entry or entry.startswith('#'):
            continue
        if entry in seen:
            continue
        seen.add(entry)
        merged.append(entry)
    return merged

def write_entries(path: str, entries: Iterable[str]) -> int:
    """Write entries one per line (trailing newline). Returns the count
    written, or -1 on OSError (never raises)."""
    count = 0
    try:
        with open(path, 'w', encoding='utf-8') as f:
            for entry in entries:
                f.write(str(entry) + '\n')
                count += 1
    except OSError as e:
        LOG.debug("roster: cannot write %s: %s", path, e)
        return -1
    return count

def merge_category_file(path: str, incoming: Iterable[str], dry_run: bool = True) -> tuple[int, list[str]]:
    """Merge incoming entries into a bot list file.
    dry_run=True  -> (num_new, new_entries) without touching the file.
    dry_run=False -> same tuple, after rewriting the merged list."""
    existing = read_entries(path)
    merged = merge_entries(existing, incoming)
    known = set(existing)
    new_entries = [entry for entry in merged if entry not in known]
    num_new = len(new_entries)
    if not dry_run:
        write_entries(path, merged)
    return num_new, new_entries