#!/usr/bin/env python3
"""GUI -> CLI command building: the deck's ATTACK and EXPLORE(harvest) forms assemble a correct 'ufonet' invocation (inspect res["run"] without executing it)."""
import sys, contextlib, io

err = []

with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    from core.webgui import Pages

WEAPONS = ["dbstress", "loic", "loris", "slowread", "goldeneye", "rapidreset", "finflood",
           "ufosyn", "xmas", "nuke", "ufoack", "uforst", "droper", "overlap", "pinger", "ufoudp",
           "spray", "smurf", "fraggle", "tachyon", "monlist", "sniper", "memcached", "chargen",
           "cldap", "ssdp", "qotd", "tftp", "wsdisco", "coap", "mssql", "arms", "plex", "netbios",
           "ripv1", "middlebox", "sackpanic", "getbulk", "rudy", "pipeline"]


def _run(path_and_query):
    req = ("GET " + path_and_query + " HTTP/1.0\r\nHost: x\r\n\r\n").encode()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return Pages().get(req).get("run", "")


def attack_run(setvals, mod_only="off", path="index.php", rounds="10", target="http://127.0.0.1/"):
    vals = {w: "" for w in WEAPONS}
    vals.update(setvals)
    qs = "mod_only=" + mod_only + "&" + "&".join(w + "=" + vals[w] for w in WEAPONS)
    return _run("/cmd_attack?path=" + path + "&rounds=" + rounds + "&target=" + target + "&" + qs)


def harvest_run(domain=""):
    return _run("/cmd_harvest?domain=" + domain)


def xray_run(target="", ports=""):
    import urllib.parse
    q = "xray=" + urllib.parse.quote(target, "")
    if ports:
        q += "&ports=" + urllib.parse.quote(ports, "")
    return _run("/cmd_xray?" + q)


def must(cond, msg):
    if not cond:
        err.append(msg)


r = attack_run({"sackpanic": "10", "getbulk": "10", "rudy": "10", "pipeline": "10"})
for w in ("sackpanic", "getbulk", "rudy", "pipeline"):
    must(("--" + w + " '10'") in r, "cmd_attack: missing --%s in built command" % w)
must("-a http://127.0.0.1/" in r, "cmd_attack: target not placed with -a")
must("-b index.php" in r, "cmd_attack: path not placed with -b")
must("-r 10" in r, "cmd_attack: rounds not placed with -r")
must("sudo " in r, "cmd_attack: sackpanic/getbulk (reflection-amp) must require root (sudo)")
print("[OK] attack: SACKPANIC/GETBULK/RUDY/PIPELINE present; sudo=%s" % ("sudo " in r))

r2 = attack_run({"rudy": "10", "pipeline": "10"})
must("--rudy '10'" in r2 and "--pipeline '10'" in r2, "cmd_attack: rudy/pipeline missing")
must("sudo " not in r2, "cmd_attack: rudy/pipeline (HTTP-layer) must NOT require root")
print("[OK] attack: RUDY+PIPELINE alone -> non-root (no sudo)")

r3 = attack_run({"sackpanic": "10"})
must("sudo " in r3 and "--sackpanic '10'" in r3, "cmd_attack: sackpanic alone must be root")
print("[OK] attack: SACKPANIC alone -> root (sudo)")

d = harvest_run(domain="site.com")
must("--harvest site.com" in d, "cmd_harvest: missing --harvest domain")
must("End of harvest." in d, "cmd_harvest: missing done-sentinel the deck poller waits on")
print("[OK] harvest: --harvest domain + done-sentinel")

d = xray_run(target="http://127.0.0.1/", ports="1-1024")
must("--xray http://127.0.0.1/" in d, "cmd_xray: missing --xray target (URL must survive intact)")
must("--xray-ps 1-1024" in d, "cmd_xray: missing --xray-ps range")
must("End of xray." in d, "cmd_xray: missing done-sentinel the deck poller waits on")
d2 = xray_run(target="http://127.0.0.1/")
must("--xray http://127.0.0.1/" in d2 and "--xray-ps" not in d2, "cmd_xray: --xray-ps must be absent with no ports")
print("[OK] xray: --xray target (+optional --xray-ps) + done-sentinel")

import shlex as _shlex
inj = harvest_run(domain="evil.com|id")
must(_shlex.quote("evil.com|id") in inj, "cmd_harvest: shell metachars must be shlex-quoted (no injection)")
print("[OK] injection: GUI params are shlex-quoted")

for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
