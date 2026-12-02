#!/usr/bin/env python3
"""The GUI serves the War Room deck and the pages it links to; removed legacy pages are gone.

Renders pages in-process via Pages().get() (no server/port). The deck (/) must
answer 200; the swept-out legacy/wormhole pages must 404.
"""
import sys, contextlib, io

err = []

REACHABLE = ["/", "/gui"]
REMOVED = ["/stats", "/blackholes", "/requests", "/attack", "/board", "/grid", "/links",
           "/wargames", "/globalnet", "/radar", "/games", "/ranking", "/inspect", "/help", "/shop",
           "/author", "/faq", "/news", "/missions", "/tv", "/streams"]
KEEP_CMDS = ["cmd_attack", "cmd_army_check", "cmd_abduction", "cmd_inspect", "cmd_harvest", "cmd_xray", "cmd_stop"]

reachable, removed = {}, {}
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    from core.webgui import Pages

    def code(p):
        try:
            return Pages().get(("GET %s HTTP/1.0\r\nHost: x\r\n\r\n" % p).encode()).get("code")
        except Exception as e:
            return "CRASH:" + type(e).__name__

    for p in REACHABLE:
        reachable[p] = code(p)
    for p in REMOVED:
        removed[p] = code(p)
    deck = Pages().get(b"GET / HTTP/1.0\r\nHost: x\r\n\r\n").get("html", "")

with open("core/webgui.py", encoding="utf-8") as f:
    src = f.read()

for p, c in reachable.items():
    if c != "200 OK":
        err.append("reachable page %s should be 200, got %s" % (p, c))
for p, c in removed.items():
    if c != "404 Error":
        err.append("removed page %s should 404, got %s" % (p, c))

# the deck must render its views and have no unfilled tokens
for v in ["v-botnet", "v-attack", "v-explore"]:
    if ('id="%s"' % v) not in deck:
        err.append("deck missing view " + v)
if "{{" in deck:
    err.append("deck has unfilled template tokens")

# the commands the deck + linked pages rely on must still be handled
for c in KEEP_CMDS:
    if ('if page == "/%s":' % c) not in src:
        err.append("kept command handler missing: " + c)

print("reachable 200: %d/%d" % (sum(1 for c in reachable.values() if c == "200 OK"), len(REACHABLE)))
print("removed 404:   %d/%d" % (sum(1 for c in removed.values() if c == "404 Error"), len(REMOVED)))
print("deck views + kept cmd handlers checked")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
