#!/usr/bin/env python3
"""Quality sweep for the tools/webgui files: no bare `except:` left, every module
imports cleanly, and the duplicated crypto scheme in webgui/crypter really
delegates to core.crypto (byte-compatible with core.main.UFONet.decrypt)."""
import ast
import base64
import importlib
import inspect
import os
import sys

err = []

# every file this sweep is allowed to touch (besides this test itself)
TOUCHED = [
    "core/tools/abductor.py",
    "core/tools/blackhole.py",
    "core/tools/crypter.py",
    "core/tools/grider.py",
    "core/tools/inspector.py",
    "core/tools/ufoscan.py",
    "core/webgui.py",
    "core/doll.py",
    "core/ajaxmap.py",
]

MODULES = [
    "core.tools.abductor",
    "core.tools.blackhole",
    "core.tools.crypter",
    "core.tools.grider",
    "core.tools.inspector",
    "core.tools.ufoscan",
    "core.webgui",
    "core.doll",
    "core.ajaxmap",
]

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if root not in sys.path:
    sys.path.insert(0, root)

def _decrypt_via_main(app, key, blob):
    app.decryptedtext = ""
    app.decrypt(key, blob)
    return app.decryptedtext

def _decrypt_via_pages(stub, key, blob):
    stub.decryptedtext = ""
    Pages.decrypt.__get__(stub)(key, blob)
    return stub.decryptedtext

# ---------------------------------------------------------------- #
# 1. parse + assert no bare `except:` (ast, so comments don't fool it)
# ---------------------------------------------------------------- #
for path in TOUCHED:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            src = f.read()
    except OSError as e:
        err.append(f"{path}: cannot read ({e})")
        continue
    try:
        tree = ast.parse(src, filename=path)
    except SyntaxError as e:
        err.append(f"{path}: SyntaxError ({e})")
        continue
    bare = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and n.type is None]
    if bare:
        err.append(f"{path}: {len(bare)} bare except handler(s) at line(s) {bare}")
        continue
    try:
        importlib.import_module(path[:-3].replace("/", "."))
        print(f"OK   {path} (parsed, no bare except, imported)")
    except Exception as e:
        err.append(f"{path}: import failed ({type(e).__name__}: {e})")

# ---------------------------------------------------------------- #
# 2. the inline crypto blocks are gone: webgui.Pages delegates
# ---------------------------------------------------------------- #
try:
    from core.webgui import Pages

    for name in ("hmac_sha1", "derive_keys", "decrypt"):
        fn = getattr(Pages, name, None)
        if fn is None:
            err.append(f"webgui.Pages.{name} missing")
            continue
        body = inspect.getsource(fn)
        # the inline scheme (sha256() twice per derive_keys, hmac.new(), AES.new())
        # must be gone from all three: they now only shell out to core.crypto
        for gone in ("sha256(", "hmac.new(", "AES.new("):
            if gone in body:
                err.append(f"webgui.Pages.{name} still contains an inline crypto call ({gone})")
        if "core.crypto" not in body:
            err.append(f"webgui.Pages.{name} does not reference core.crypto")
        else:
            print(f"OK   webgui.Pages.{name} delegates to core.crypto")
    for gone in ("sha256(", "hmac.new(", "AES.new("):
        if gone in inspect.getsource(Pages.decrypt):
            err.append(f"webgui.Pages.decrypt still contains an inline crypto call ({gone})")

    # Cipher delegates too, and its raw-bytes key convention is untouched
    from core.tools.crypter import Cipher, derive_keys as crypter_derive_keys
    from core.crypto import derive_keys as core_derive_keys

    for name in ("encrypt", "decrypt"):
        fn = getattr(Cipher, name, None)
        if fn is None:
            err.append(f"crypter.Cipher.{name} missing")
        elif "core.crypto" not in inspect.getsource(fn):
            err.append(f"crypter.Cipher.{name} does not delegate to core.crypto")
        else:
            print(f"OK   crypter.Cipher.{name} delegates to core.crypto")

    passphrase = "U-NATi0n!"
    raw_key = base64.b64encode(passphrase.encode("utf-8"))
    if crypter_derive_keys(base64.b64decode(raw_key)) != core_derive_keys(passphrase):
        err.append("crypter.derive_keys(raw bytes) != core.crypto.derive_keys(passphrase)")
    else:
        print("OK   crypter.derive_keys keeps the raw-bytes convention (byte-compatible)")
    if not isinstance(Cipher(raw_key, "x").encrypt(), bytes):
        err.append("crypter.Cipher.encrypt no longer returns bytes")
    else:
        print("OK   crypter.Cipher.encrypt still returns bytes")

    # 3. one blob, three decrypt paths (crypter <-> webgui <-> main)
    from core.main import UFONet
    app = UFONet()
    stub = object.__new__(Pages)
    for target in ["1.2.3.4", "203.0.113.55", "8.8.8.8"]:
        blob = Cipher(raw_key, target).encrypt().decode("utf-8")
        for label, got in (("main", _decrypt_via_main(app, passphrase, blob)),
                           ("webgui", _decrypt_via_pages(stub, passphrase, blob))):
            if got != target:
                err.append(f"cross-path decrypt mismatch ({label}) for {target!r}: {got!r}")
    print("OK   cross-path decrypt (crypter -> webgui/main) on 3 blobs")
except Exception as e:
    err.append(f"crypto delegation checks failed ({type(e).__name__}: {e})")

print(f"tools_sweep: {'OK' if not err else 'FAILED'} ({len(TOUCHED)} files, {len(MODULES)} modules)")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)