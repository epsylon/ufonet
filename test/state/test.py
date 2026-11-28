#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RunState: per-run mutable state extracted from UFONet.__init__.

Checks that mutable state is never shared between instances, that the
purge bookkeeping helper works, that reset() restores initial values and
that snapshot() exposes every RunState field.
"""
import sys, os

err = []

from core.state import RunState, field_names

# the field list chosen for RunState (mirrors UFONet.__init__ assignments,
# minus the static paths/defaults in core/settings.py and minus herd/sem/ctx)
FIELDS = [
    # run flags / global message
    "exit_msg", "head", "payload", "external", "attack_mode", "connection_failed",
    # per-category counters
    "total_aliens", "aliens_hit", "aliens_fail",
    "total_droids", "droids_hit", "droids_fail",
    "total_ucavs", "ucavs_hit", "ucavs_fail",
    "total_rpcs", "rpcs_hit", "rpcs_fail",
    "total_possible_zombies",
    # misc counters
    "db_flash", "total_zombies_failed_connection", "nat_error_flag",
    "trans_zombies", "scanned_zombies", "num_is_up", "num_is_down",
    # per-weapon counters
    "total_loic", "total_loris", "total_syn", "total_spray", "total_smurf",
    "total_fraggle", "total_xmas", "total_ufoack", "total_uforst",
    "total_droper", "total_overlap", "total_pinger", "total_ufoudp",
    "total_nuke", "total_tachyon", "total_monlist", "total_sniper",
    # loadcheck
    "loadcheck_counter", "loadcheck_prev_size", "loadcheck_prev_load",
    "loadcheck_first_size", "loadcheck_first_load",
    "loadcheck_size_list", "loadcheck_load_list",
    "loadcheck_size_median", "loadcheck_size_max", "loadcheck_size_min",
    "loadcheck_load_median", "loadcheck_load_max", "loadcheck_load_min",
    # flags/locks
    "extra_zombies_lock", "ac_control",
    # discard bookkeeping
    "discardzombies", "num_discard_zombies",
]

INT_ZERO = [
    "total_aliens", "aliens_hit", "aliens_fail", "total_droids", "droids_hit",
    "droids_fail", "total_ucavs", "ucavs_hit", "ucavs_fail", "total_rpcs",
    "rpcs_hit", "rpcs_fail", "total_possible_zombies", "db_flash",
    "total_zombies_failed_connection", "trans_zombies", "scanned_zombies",
    "num_is_up", "num_is_down", "total_loic", "total_loris", "total_syn",
    "total_spray", "total_smurf", "total_fraggle", "total_xmas",
    "total_ufoack", "total_uforst", "total_droper", "total_overlap",
    "total_pinger", "total_ufoudp", "total_nuke", "total_tachyon",
    "total_monlist", "total_sniper", "loadcheck_counter",
    "num_discard_zombies",
]
LOADCHECK_NULL = [
    "loadcheck_prev_size", "loadcheck_prev_load", "loadcheck_first_size",
    "loadcheck_first_load", "loadcheck_size_median", "loadcheck_size_max",
    "loadcheck_size_min", "loadcheck_load_median", "loadcheck_load_max",
    "loadcheck_load_min",
]
LISTS = [
    "loadcheck_size_list", "loadcheck_load_list",
    "ac_control", "discardzombies",
]
FLAGS = [
    "head", "payload", "external", "attack_mode",
    "connection_failed", "extra_zombies_lock",
]

# 1. two instances must not share any mutable state
a = RunState()
b = RunState()
a.ac_control.append("x")
a.loadcheck_size_list.append(1024)
a.discardzombies.append("z")
if b.ac_control != []:
    err.append(f"ac_control leaked between instances: {b.ac_control!r}")
if b.loadcheck_size_list != []:
    err.append(f"loadcheck_size_list leaked between instances: {b.loadcheck_size_list!r}")
if b.discardzombies != []:
    err.append(f"discardzombies leaked between instances: {b.discardzombies!r}")
if b.snapshot()["loadcheck_size_list"] != []:
    err.append(f"snapshot()['loadcheck_size_list'] not [] on fresh instance: {b.snapshot()['loadcheck_size_list']!r}")
if a.snapshot()["ac_control"] is a.ac_control:
    err.append("snapshot() aliases the live ac_control list (got the same object)")

# 2. add_discarded() appends and increments (repeatedly)
c = RunState()
c.add_discarded("z")
if c.discardzombies != ["z"]:
    err.append(f"add_discarded('z') -> discardzombies = {c.discardzombies!r}, expected ['z']")
if c.num_discard_zombies != 1:
    err.append(f"add_discarded('z') -> num_discard_zombies = {c.num_discard_zombies}, expected 1")
c.add_discarded("y")
if c.discardzombies != ["z", "y"]:
    err.append(f"second add_discarded -> discardzombies = {c.discardzombies!r}, expected ['z','y']")
if c.num_discard_zombies != 2:
    err.append(f"second add_discarded -> num_discard_zombies = {c.num_discard_zombies}, expected 2")

# 3. reset() restores initial values (counters, lists, flags, strings)
d = RunState()
d.add_discarded("z")
d.ac_control.append("ac")
d.loadcheck_size_list.append(1)
d.loadcheck_load_list.append(1)
d.total_ucavs = 2
d.ucavs_hit = 1
d.ucavs_fail = 3
d.total_syn = 1
d.total_zombies_failed_connection = 9
d.trans_zombies = 9
d.scanned_zombies = 5
d.db_flash = 7
d.num_is_up = 5
d.num_is_down = 2
d.nat_error_flag = "ON"
d.extra_zombies_lock = True
d.attack_mode = True
d.head = True
d.payload = True
d.external = True
d.connection_failed = True
d.loadcheck_counter = 4
d.loadcheck_prev_size = 1
d.loadcheck_prev_load = 1
d.loadcheck_first_size = 1
d.loadcheck_first_load = 1
d.loadcheck_size_median = 1
d.loadcheck_size_max = 1
d.loadcheck_size_min = 1
d.loadcheck_load_median = 1
d.loadcheck_load_max = 1
d.loadcheck_load_min = 1
d.exit_msg = "mutated!"
d.reset()
for name in LISTS:
    if getattr(d, name) != []:
        err.append(f"reset() did not empty {name}: {getattr(d, name)!r}")
if d.num_discard_zombies != 0:
    err.append(f"reset() left num_discard_zombies = {d.num_discard_zombies}")
if d.nat_error_flag != "OFF":
    err.append(f"reset() left nat_error_flag = {d.nat_error_flag!r}")
if d.extra_zombies_lock is not False:
    err.append(f"reset() left extra_zombies_lock = {d.extra_zombies_lock!r}")
if d.attack_mode is not False or d.head is not False or d.payload is not False:
    err.append("reset() left a run flag True")
if d.loadcheck_counter != 0:
    err.append(f"reset() left loadcheck_counter = {d.loadcheck_counter!r}")
if d.exit_msg != "Donate BTC (Bitcoin) to keep UFONet (https://ufonet.03c8.net) strong!":
    err.append(f"reset() left exit_msg = {d.exit_msg!r}")
if d.snapshot()["loadcheck_size_list"] != []:
    err.append("snapshot() after reset() is not pristine")
# lists recreated (not the same object) so old aliases cannot be mutated
d2 = RunState()
old_list = d2.ac_control
d2.ac_control.append("leak?")
d2.reset()
if d2.ac_control is old_list:
    err.append("reset() re-used the same list object")

# 4. snapshot() covers every RunState field (same keys, every name exists)
snap = RunState().snapshot()
if not isinstance(snap, dict):
    err.append(f"snapshot() returned {type(snap).__name__}, expected dict")
expected_names = sorted(FIELDS)
if sorted(snap) != expected_names:
    missing = sorted(set(expected_names) - set(snap))
    extra = sorted(set(snap) - set(expected_names))
    err.append(f"snapshot() keys mismatch (missing={missing}, extra={extra})")
if field_names() != FIELDS:
    err.append("field_names() does not match the expected field list")
s4 = RunState()
for name in FIELDS:
    if not hasattr(s4, name):
        err.append(f"RunState is missing attribute {name!r}")
    elif name not in snap:
        err.append(f"snapshot() missing key {name!r}")

# 5. default values are exactly as specified
s5 = RunState()
for name in INT_ZERO:
    v = getattr(s5, name)
    if v != 0 or not isinstance(v, int) or isinstance(v, bool):
        err.append(f"{name} = {v!r}, expected int 0")
for name in LOADCHECK_NULL:
    if getattr(s5, name) is not None:
        err.append(f"{name} = {getattr(s5, name)!r}, expected None")
for name in LISTS:
    v = getattr(s5, name)
    if not isinstance(v, list) or v != []:
        err.append(f"{name} = {v!r}, expected []")
for name in FLAGS:
    if getattr(s5, name) is not False:
        err.append(f"{name} = {getattr(s5, name)!r}, expected False")
if s5.nat_error_flag != "OFF":
    err.append(f"nat_error_flag = {s5.nat_error_flag!r}, expected 'OFF'")
if len(FIELDS) != len(set(FIELDS)):
    err.append("FIELDS contains a duplicated name")
if len(snap) != len(FIELDS):
    err.append(f"snapshot() has {len(snap)} keys, expected {len(FIELDS)}")

print(f"runstate fields checked: {len(FIELDS)}")
print(f"snapshot() keys: {len(snap)}")
print(f"defaults verified: int0={len(INT_ZERO)} none={len(LOADCHECK_NULL)} "
      f"lists={len(LISTS)} flags={len(FLAGS)}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)