#!/usr/bin/env python3
"""Placeholder helpers: detect TEST-NET, load_botnet_file flags, warn_placeholders per kind."""
import sys, os, tempfile

err = []

from core._botnet import (is_placeholder, load_botnet_file, warn_placeholders,
                          roster_for, guidance_for, GUIDANCE, PLACEHOLDER_NETS,
                          PLACEHOLDER_MARKERS)


if not (str(PLACEHOLDER_NETS[0]) == "203.0.113.0/24"):
    err.append("PLACEHOLDER_NETS missing TEST-NET-3")

cases = [
    ("203.0.113.5", True),
    ("192.0.2.1", True),
    ("198.51.100.99", True),
    ("8.8.8.8", False),
    ("https://example.com/", False),
    ("https://203.0.113.1/path", True),
    ("203.0.113.1:11211", True),
    ("", True),
]
for entry, expected in cases:
    got = is_placeholder(entry)
    if got != expected:
        err.append(f"is_placeholder({entry!r}) = {got}, expected {expected}")

with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
    f.write("")
    empty_path = f.name
entries, empty, all_ph = load_botnet_file(empty_path)
if not empty or entries:
    err.append(f"empty file: empty={empty}, entries={entries}")

with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
    f.write("203.0.113.10\n203.0.113.11\n")
    ph_path = f.name
entries, empty, all_ph = load_botnet_file(ph_path)
if empty or not all_ph or len(entries) != 2:
    err.append(f"all-placeholders: empty={empty}, all_ph={all_ph}, entries={entries}")

with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
    f.write("8.8.8.8\n203.0.113.99\n")
    mix_path = f.name
entries, empty, all_ph = load_botnet_file(mix_path)
if empty or all_ph or len(entries) != 2:
    err.append(f"mixed: empty={empty}, all_ph={all_ph}, entries={entries}")

for kind in ["open-redirect", "dns", "ntp", "snmp", "memcached", "cldap",
             "ssdp", "qotd", "tftp", "wsdisco", "coap", "mssql",
             "arms", "plex", "netbios", "ripv1", "middlebox", "chargen", "reflector"]:
    if kind not in GUIDANCE:
        err.append(f"missing GUIDANCE for kind: {kind}")

os.unlink(empty_path); os.unlink(ph_path); os.unlink(mix_path)

# --- roster_for(): one guarded loader for every roster -------------------------
_ORIG = os.getcwd()
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    os.makedirs("botnet", exist_ok=True)
    base = os.path.join(tmp, "botnet")

    def _fill(name, lines):
        path = os.path.join(base, name)
        with open(path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return path

    # missing file: reported, not a crash
    entries, usable = roster_for("T", os.path.join(base, "nope.txt"), kind="snmp")
    if usable or entries:
        err.append("a missing roster was reported as usable")

    # empty file: reported, not a crash
    _fill("empty.txt", [""])
    entries, usable = roster_for("T", os.path.join(base, "empty.txt"), kind="tftp")
    if usable or entries:
        err.append("an empty roster was reported as usable")

    # placeholders only: reported and unusable
    _fill("snmp.txt", ["<TBD:scan-udp-161-public>"])
    entries, usable = roster_for("T", os.path.join(base, "snmp.txt"), kind="snmp")
    if usable or entries:
        err.append("a placeholder-only roster was reported as usable")

    # a real entry alongside placeholders: the real ones come back
    _fill("ntp.txt", ["<TBD:scan-udp-123-monlist>", "45.132.106.10"])
    entries, usable = roster_for("T", os.path.join(base, "ntp.txt"), kind="ntp")
    if not usable or entries != ["45.132.106.10"]:
        err.append("a mixed roster did not yield its real entries: %r" % (entries,))

    # the guidance names what each line is and how to get it
    if "UDP/161 reflector" not in guidance_for("snmp.txt", "snmp"):
        err.append("snmp guidance does not name what a line is")
    if "dorking" not in guidance_for("zombies.txt", "open-redirect"):
        err.append("open-redirect guidance does not mention dorking")
    if "Scan UDP/161" not in guidance_for("snmp.txt", "snmp"):
        err.append("snmp guidance does not say how to collect it")

    # every marker file has a guidance entry to pair with it
    for name in PLACEHOLDER_MARKERS:
        if os.path.basename(name) not in PLACEHOLDER_MARKERS:
            err.append("marker name not normalised: " + name)

    # every roster the tools load has a marker (except the dork work file):
    # this one is about the SHIPPED botnet/ directory, not the tmp one
    import glob
    _ROOT = os.path.dirname(os.path.dirname(_ORIG))
    for path in sorted(glob.glob(os.path.join(_ROOT, "botnet", "*.txt"))):
        name = os.path.basename(path)
        if name not in PLACEHOLDER_MARKERS and name != "humans.txt":
            err.append("no PLACEHOLDER_MARKERS entry for " + name)

    # every kind a weapon passes is a GUIDANCE key (unused keys would be dead)
    import re
    used = set()
    for mod in sorted(glob.glob(os.path.join(_ROOT, "core", "mods", "*.py"))):
        for m in re.finditer(r'warn_placeholders\([^)]*kind="(\w+)"', open(mod).read()):
            used.add(m.group(1))
        for m in re.finditer(r'roster_for\([^)]*kind="(\w+)"', open(mod).read()):
            used.add(m.group(1))
    unknown = used - set(GUIDANCE)
    if unknown:
        err.append("weapons use kinds with no GUIDANCE: %s" % sorted(unknown))
    if not used <= set(GUIDANCE):
        err.append("inconsistent kind coverage")

os.chdir(_ORIG)

print(f"placeholder cases: {len(cases) - len(err)} / {len(cases)}")
print(f"GUIDANCE entries: {len(GUIDANCE)}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
