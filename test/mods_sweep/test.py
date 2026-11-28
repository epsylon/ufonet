#!/usr/bin/env python3
"""core/mods exception sweep: no bare `except:` left, and every mod still imports."""
import sys
import ast
import glob
import importlib
import os

err = []

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

files = sorted(glob.glob(os.path.join(ROOT, "core", "mods", "*.py")))
files = [f for f in files if os.path.basename(f) != "__init__.py"]

bare = 0
for path in files:
    name = os.path.splitext(os.path.basename(path))[0]
    src = open(path, encoding="utf-8", errors="replace").read()
    try:
        tree = ast.parse(src, filename=path)
    except SyntaxError as e:
        err.append("%s: SyntaxError %s" % (name, e))
        print("FAIL: %s: SyntaxError %s" % (name, e))
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            bare += 1
            err.append("%s: bare except: at line %d" % (name, node.lineno))
            print("FAIL: %s: bare except: at line %d" % (name, node.lineno))
    try:
        importlib.import_module("core.mods." + name)
    except Exception as e:
        err.append("%s: import error %s: %s" % (name, type(e).__name__, e))
        print("FAIL: %s: import error %s: %s" % (name, type(e).__name__, e))
        continue
    print("OK: core.mods.%s (no bare except)" % name)

if not err and bare == 0:
    print("mods_sweep: %d files clean (no bare `except:`, all importable)" % len(files))
else:
    print("mods_sweep sweep FAILED")

for e in err:
    print("FAIL: %s" % e)
sys.exit(0 if not err else 1)