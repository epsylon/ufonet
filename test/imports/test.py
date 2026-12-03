#!/usr/bin/env python3
"""All UFONet modules must import without error.

Modules that depend on an optional third-party package (scapy, pycurl,
pycryptodomex, requests/urllib3, maxminddb) are reported as SKIP when that
package is absent, so a missing optional dependency is never mistaken for a
source-level regression.
"""
import sys, importlib, importlib.util, traceback
sys.path.insert(0, "test")
from _lib.deps import have

MODULES = [
    "core.main", "core.options", "core.webgui", "core.zombie", "core.herd",
    "core.doll", "core.ajaxmap", "core.randomip", "core.update", "core._ensure",
    "core.tools.abductor", "core.tools.inspector", "core.tools.ufoscan",
    "core.tools.crypter",
    "core.mods.loic", "core.mods.loris", "core.mods.ufosyn", "core.mods.spray",
    "core.mods.smurf", "core.mods.xmas", "core.mods.nuke", "core.mods.tachyon",
    "core.mods.monlist", "core.mods.sniper", "core.mods.ufoack", "core.mods.uforst",
    "core.mods.droper", "core.mods.overlap", "core.mods.pinger", "core.mods.ufoudp",
    "core.mods.fraggle",
    "core.mods.memcached", "core.mods.chargen", "core.mods.cldap",
    "core.mods.ssdp", "core.mods.qotd", "core.mods.tftp", "core.mods.wsdisco",
    "core.mods.coap", "core.mods.mssql", "core.mods.arms", "core.mods.plex",
    "core.mods.netbios", "core.mods.ripv1", "core.mods.middlebox",
    "core.mods.finflood", "core.mods.sackpanic", "core.mods.getbulk",
    "core.mods.rapidreset", "core.mods.slowread", "core.mods.goldeneye",
    "core.mods.rudy", "core.mods.pipeline",
    "core.mods._http_attack", "core.mods.httpflood", "core.mods.slowloris",
    "core.mods.rudy_slow", "core.mods.http2_rapid",
    "core.mods._attack_common", "core.mods.telnetiac", "core.mods.udpflood",
    "core.mods.tcpconnect",
]

# Optional package required at import time by each dependency-gated module.
SCAPY_MODS = {
    "core.tools.ufoscan",
    "core.mods.ufosyn", "core.mods.spray", "core.mods.smurf", "core.mods.xmas",
    "core.mods.tachyon", "core.mods.monlist", "core.mods.sniper",
    "core.mods.ufoack", "core.mods.uforst", "core.mods.droper",
    "core.mods.overlap", "core.mods.pinger", "core.mods.ufoudp",
    "core.mods.fraggle", "core.mods.memcached", "core.mods.chargen",
    "core.mods.cldap", "core.mods.ssdp", "core.mods.qotd", "core.mods.tftp",
    "core.mods.wsdisco", "core.mods.coap", "core.mods.mssql", "core.mods.arms",
    "core.mods.plex", "core.mods.netbios", "core.mods.ripv1",
    "core.mods.middlebox", "core.mods.finflood", "core.mods.sackpanic",
    "core.mods.getbulk",
}

DEPENDENCIES = {}
for _name in SCAPY_MODS:
    DEPENDENCIES[_name] = ("scapy",)
DEPENDENCIES.update({
    "core.mods.loic": ("requests", "urllib3"),
    "core.mods.goldeneye": ("requests", "urllib3"),
})

ok = []
skipped = []
fail = []
for name in MODULES:
    try:
        importlib.import_module(name)
        ok.append(name)
    except SystemExit as e:
        # core._ensure aborts the import when an optional package is missing.
        missing = [dep for dep in DEPENDENCIES.get(name, ()) if not have(dep)]
        if missing:
            skipped.append((name, ",".join(missing)))
        else:
            fail.append((name, "SystemExit", str(e)))
    except Exception as e:
        missing = [dep for dep in DEPENDENCIES.get(name, ()) if not have(dep)]
        if missing:
            skipped.append((name, ",".join(missing)))
        else:
            fail.append((name, type(e).__name__, str(e)))
            traceback.print_exc()

if importlib.util.find_spec("core.mods.rustdo") is not None:
    fail.append(("core.mods.rustdo", "BridgeStillPresent", "obsolete bridge module is importable"))

print(f"imported_ok={len(ok)} / {len(MODULES)} (skipped={len(skipped)} optional-dependency)")
for n, dep in skipped:
    print(f"  SKIP {n}: missing optional package {dep}")
for n, ty, msg in fail:
    print(f"  FAIL {n}: {ty}: {msg}")

sys.exit(0 if not fail else 1)
