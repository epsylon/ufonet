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
           "ripv1", "middlebox", "sackpanic", "getbulk", "rudy", "pipeline",
           "httpflood", "slowheaders", "slowbody", "http2burst",
           "telnetiac", "udpflood", "tcpconnect"]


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

# Native duration-bounded HTTP modules must reach the CLI with their
# mechanism-specific flag names and must not require root.
r4 = attack_run({"httpflood": "60", "slowheaders": "120",
                 "slowbody": "120", "http2burst": "60"})
for _flag in ("--http-flood", "--slow-headers", "--slow-body", "--http2-burst"):
    must((_flag + " '") in r4, "cmd_attack: missing %s in built command" % _flag)
must("sudo " not in r4, "cmd_attack: native HTTP modules must NOT require root")
must("--http-flood '60'" in r4, "cmd_attack: --http-flood value not forwarded")
must("--http2-burst '60'" in r4, "cmd_attack: --http2-burst value not forwarded")
print("[OK] attack: native HTTP modules mapped to their CLI flags (non-root)")

# The native network modules must reach the CLI with their own flag names
# and must not require root either.
r5 = attack_run({"telnetiac": "60", "udpflood": "60", "tcpconnect": "60"})
for _flag in ("--telnet-iac", "--udp-flood", "--tcp-connect"):
    must((_flag + " '") in r5, "cmd_attack: missing %s in built command" % _flag)
must("sudo " not in r5, "cmd_attack: native network modules must NOT require root")
must("--telnet-iac '60'" in r5, "cmd_attack: --telnet-iac value not forwarded")
must("--udp-flood '60'" in r5, "cmd_attack: --udp-flood value not forwarded")
must("--tcp-connect '60'" in r5, "cmd_attack: --tcp-connect value not forwarded")
print("[OK] attack: native network modules mapped to their CLI flags (non-root)")

# The target parameter must be shell-quoted as well.  The GUI strips ';' and
# '/' from incoming values and then turns spaces back into slashes, so the
# expected token is the sanitized payload; an unquoted target would lose its
# quote characters when the generated command is parsed by the shell.
evil_target = "http://x'$(id)'"
sanitized = evil_target.replace(";", " ").replace("/", " ").replace(" ", "/")
benign = attack_run({"httpflood": "5"}, target="http://127.0.0.1/")
inj2 = attack_run({"httpflood": "5"}, target=evil_target)
_benign_tokens = _shlex.split(benign)
_inj_tokens = _shlex.split(inj2)
must(len(_benign_tokens) == len(_inj_tokens),
     "cmd_attack: target metacharacters changed the parsed command (possible injection)")
must(sanitized in _inj_tokens,
     "cmd_attack: target must survive as one fully quoted shell token (got %r)"
     % [t for t in _inj_tokens if "http" in t])
print("[OK] injection: cmd_attack target is shlex-quoted")

for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
