#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import sys, os, time, subprocess, venv

if sys.version_info[0] != 3:
    sys.exit("Sorry, UFONet requires Python >= 3")

libs = ("maxminddb", "requests", "urllib3", "whois", "scapy", "pycryptodomex", "dnspython", "certifi", "pycurl")

ROOT = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(ROOT, "venv")

def speech():
    print("[MASTER] Connecting UFONET [AI] system, remotely...\n")
    time.sleep(2)
    print("\n[AI] Hello Master!... ;-)\n")
    print("\n[AI] Launching self-deployment protocols...\n")
    time.sleep(1)
    print(r"      _______")
    print(r"    |.-----.|")
    print(r"    ||x . x||")
    print(r"    ||_.-._||")
    print(r"    `--)-(--`")
    print(r"   __[=== o]___")
    print(r"  |:::::::::::|")

def apt_build_deps():
    # system build deps so pip can build pycurl/scapy inside the venv (Debian/Ubuntu/Kali)
    pydev = "libpython{}.{}-dev".format(sys.version_info[0], sys.version_info[1])
    apt = ["sudo", "apt-get", "install", "-y", "--no-install-recommends",
           "python3-venv", "python3-dev", pydev, "gcc",
           "libcurl4-openssl-dev", "libssl-dev"]
    try:
        subprocess.run(apt, check=False)
    except FileNotFoundError:
        print("[AI] apt-get not found: skipping system build deps.")
        print("     If pip fails to build pycurl/scapy, install a C compiler plus the")
        print("     libcurl and OpenSSL development headers for your distribution.\n")

def make_venv():
    if not os.path.isdir(VENV_DIR):
        print("[AI] Creating isolated environment at: " + VENV_DIR + "\n")
        venv.EnvBuilder(with_pip=True).create(VENV_DIR)
    return os.path.join(VENV_DIR, "bin", "python3")

def install(py):
    subprocess.run([py, "-m", "pip", "install", "--upgrade", "pip"], check=False)
    for lib in libs:
        subprocess.run([py, "-m", "pip", "install", lib], check=False)

if __name__ == '__main__':
    speech()
    apt_build_deps()
    py = make_venv()
    install(py)
    print("\n[UFONET] Setup complete. Dependencies live in the local 'venv/'.")
    print("[UFONET] Run it with:\n")
    print("    " + os.path.join(VENV_DIR, "bin", "python3") + " ufonet\n")
    print("  or activate the environment first:\n")
    print("    source " + os.path.join(VENV_DIR, "bin", "activate") + "   &&   ./ufonet\n")
