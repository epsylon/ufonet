#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA 02110-1301  USA
"""

from __future__ import annotations

"""Mutable per-run state of a UFONet attack round.

Extracted from the ~90 counter/list attributes that used to live inline in
`UFONet.__init__` (core/main.py, lines ~92-155). Static paths and defaults
already live in `core.settings.Settings` (frozen dataclass); `self.herd`,
`self.sem` and `self.ctx` are owned by other modules and are NOT here.

Usage (wiring):

    self.state = RunState()              # create
    for name, value in self.state.snapshot().items():
        setattr(self, name, value)       # expose same-named attributes

Every field name is kept byte-identical to the historical `self.<name>`
attribute, so core/herd.py, core/zombie.py and the rest of core/ keep
reading/writing `self.ufonet.<name>` / `self.ufo.<name>` unchanged.

IMPORTANT: no mutable class-level defaults. Every instance gets its own
lists (see `_FACTORIES` below); `reset()` re-creates them so two instances
never alias the same list object.
"""

# (name, default) pairs. A callable default is a factory called per instance
# (used for the mutable lists). Ordered for readable `snapshot()` output.
_DEFAULTS = (
    # --- run flags / global message ---------------------------------------
    ("exit_msg", "Donate BTC (Bitcoin) to keep UFONet (https://ufonet.03c8.net) strong!"),
    ("head", False),
    ("payload", False),
    ("external", False),
    ("attack_mode", False),
    ("connection_failed", False),
    # --- [Botnet] attack counters (per category) --------------------------
    ("total_aliens", 0),
    ("aliens_hit", 0),
    ("aliens_fail", 0),
    ("total_droids", 0),
    ("droids_hit", 0),
    ("droids_fail", 0),
    ("total_ucavs", 0),
    ("ucavs_hit", 0),
    ("ucavs_fail", 0),
    ("total_rpcs", 0),
    ("rpcs_hit", 0),
    ("rpcs_fail", 0),
    ("total_possible_zombies", 0),
    # --- [DBSTRESS] + [Zombies] scan counters -----------------------------
    ("db_flash", 0),
    ("total_zombies_failed_connection", 0),
    ("nat_error_flag", "OFF"),
    ("trans_zombies", 0),
    ("scanned_zombies", 0),
    ("num_is_up", 0),
    ("num_is_down", 0),
    # --- [Weapons] counters (one per attack module) ------------------------
    ("total_loic", 0),
    ("total_loris", 0),
    ("total_syn", 0),
    ("total_spray", 0),
    ("total_smurf", 0),
    ("total_fraggle", 0),
    ("total_xmas", 0),
    ("total_ufoack", 0),
    ("total_uforst", 0),
    ("total_droper", 0),
    ("total_overlap", 0),
    ("total_pinger", 0),
    ("total_ufoudp", 0),
    ("total_nuke", 0),
    ("total_tachyon", 0),
    ("total_monlist", 0),
    ("total_sniper", 0),
    # --- [Zombies] loadcheck (timing/size sampling) ------------------------
    ("loadcheck_counter", 0),
    ("loadcheck_prev_size", None),
    ("loadcheck_prev_load", None),
    ("loadcheck_first_size", None),
    ("loadcheck_first_load", None),
    ("loadcheck_size_list", list),
    ("loadcheck_load_list", list),
    ("loadcheck_size_median", None),
    ("loadcheck_size_max", None),
    ("loadcheck_size_min", None),
    ("loadcheck_load_median", None),
    ("loadcheck_load_max", None),
    ("loadcheck_load_min", None),
    # --- threading flow locks ---------------------------------------------
    ("extra_zombies_lock", False),
    ("ac_control", list),
    # --- [Zombies] purge bookkeeping (runtime discard list) -----------------
    ("discardzombies", list),
    ("num_discard_zombies", 0),
)


class RunState(object):
    """Mutable per-run state of one UFONet round (see module docstring)."""

    def __init__(self) -> None:
        self._apply_defaults()

    # --- internals ---------------------------------------------------------
    def _apply_defaults(self) -> None:
        """(Re)initialize every field from `_DEFAULTS`.

        Mutable defaults are produced by their factory, so no list is ever
        shared between two instances (nor with a previous run via reset()).
        """
        for _name, _default in _DEFAULTS:
            if callable(_default):
                setattr(self, _name, _default())
            else:
                setattr(self, _name, _default)

    # --- API ---------------------------------------------------------------
    def add_discarded(self, zombie: object) -> None:
        """Record a purged [Zombie].

        Mirrors the two lines used by core/zombie.py (and core/main.py):

            self.ufo.discardzombies.append(zombie)
            self.ufo.num_discard_zombies = self.ufo.num_discard_zombies + 1
        """
        self.discardzombies.append(zombie)
        self.num_discard_zombies = self.num_discard_zombies + 1

    def snapshot(self) -> dict:
        """Flat dict {field name: value} of the current state (debug/wiring).

        List fields are returned as copies so that inspecting the snapshot
        can never mutate the live state by accident.
        """
        out = {}
        for _name, _default in _DEFAULTS:
            value = getattr(self, _name)
            if isinstance(value, list):
                value = list(value)
            out[_name] = value
        return out

    def reset(self) -> None:
        """Restore every field to its initial value (fresh lists)."""
        self._apply_defaults()


def field_names() -> list[str]:
    """The ordered list of RunState field names (handy for wiring/tests)."""
    return [name for name, _ in _DEFAULTS]


__all__ = ["RunState", "field_names"]