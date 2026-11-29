#!/usr/bin/env python3
"""core/_ensure: ensure() falls back to importlib.import_module + pip_install when missing."""
import sys, os

err = []

from core._ensure import ensure, pip_install, PIP_FLAGS

# F13: no unattended installs over distro packages by default
if "--break-system-packages" in PIP_FLAGS:
    err.append("PIP_FLAGS must NOT include --break-system-packages")
if os.environ.get("UFONET_ALLOW_AUTOINSTALL") == "1":
    err.append("test must run with UFONET_ALLOW_AUTOINSTALL unset")
m = ensure("definitely_not_a_real_module_xyz")
if m is not None:
    err.append("ensure() must NOT install without UFONET_ALLOW_AUTOINSTALL=1")

m = ensure("os")
if m is None or not hasattr(m, "path"):
    err.append("ensure('os') should return the os module (already installed)")

m = ensure("sys")
if m is None:
    err.append("ensure('sys') should return the sys module")

import importlib
m = ensure("Crypto.Cipher", "pycryptodome")
if m is None:
    err.append("ensure('Crypto.Cipher') should succeed (already installed via setup.py)")

print(f"ensure('os'): {ensure('os') is not None}")
print(f"PIP_FLAGS: {PIP_FLAGS}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
