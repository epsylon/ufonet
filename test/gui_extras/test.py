#!/usr/bin/env python3
"""Arsenal consistency: the shell (config.py WEAPONS) and the deck's weapons panel
(deck.js WEAPONS) expose exactly the same set of attack types, and the deck generates
an <input> per weapon. Keeps the GUI in sync with the CLI arsenal.
"""
import sys, re

err = []

# shell/core arsenal: config.py WEAPONS (canonical, UPPERCASE)
with open("core/config.py", encoding="utf-8") as f:
    cfg = f.read()
mc = re.search(r"WEAPONS\s*=\s*\[(.*?)\]", cfg, re.S)
cli = set(w.lower() for w in re.findall(r'"([A-Z0-9]+)"', mc.group(1))) if mc else set()
if not cli:
    err.append("WEAPONS list not found in config.py")

# GUI arsenal: deck.js WEAPONS (lowercase) + one <input id="<weapon>"> per entry
with open("core/gui/static/deck.js", encoding="utf-8") as f:
    js = f.read()
mj = re.search(r"var WEAPONS\s*=\s*\[(.*?)\]", js, re.S)
gui = set(re.findall(r'"([a-z0-9]+)"', mj.group(1))) if mj else set()
if not gui:
    err.append("WEAPONS array not found in deck.js")

for w in sorted(cli - gui):
    err.append("weapon in CLI (config.py) but missing in GUI (deck.js): " + w)
for w in sorted(gui - cli):
    err.append("weapon in GUI (deck.js) but missing in CLI (config.py): " + w)

if 'id="\'+w+\'"' not in js:
    err.append("deck.js does not generate an <input id=\"<weapon>\"> per weapon")

print("shell WEAPONS: %d | gui WEAPONS: %d | identical set: %s" % (len(cli), len(gui), cli == gui))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
