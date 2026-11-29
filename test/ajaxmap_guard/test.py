#!/usr/bin/env python3
"""Map-archive hardening (R7): sha256 verification + traversal-safe extraction.
No network, no trust in the archive: the hostile tar is built in a temp dir."""
import sys, os, io, tarfile, hashlib, tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from core.ajaxmap import AjaxMap

err = []
_ORIG_CWD = os.getcwd()

def _instance(sha):
    m = object.__new__(AjaxMap)
    m.geo_db_mirror1_sha256 = sha
    return m

# --- a traversal member is refused, and nothing is written outside ------------
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    with tarfile.open('evil.tar.gz', 'w:gz') as archive:
        data = b'pwned'
        info = tarfile.TarInfo('../evil.txt')
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    if _instance("x" * 64)._safe_untar('evil.tar.gz') != 0:
        err.append("a '../' tar member was extracted")
    for path in (os.path.join(tmp, 'evil.txt'), '/tmp/evil.txt',
                 os.path.join(os.path.dirname(tmp), 'evil.txt')):
        if os.path.exists(path):
            err.append("a file escaped the repo directory: " + path)

# --- an absolute-path member is refused too -----------------------------------
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    with tarfile.open('abs.tar.gz', 'w:gz') as archive:
        data = b'pwned'
        info = tarfile.TarInfo('/tmp/evil_abs.txt')
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    if _instance("x" * 64)._safe_untar('abs.tar.gz') != 0:
        err.append("an absolute tar member was extracted")
    if os.path.exists('/tmp/evil_abs.txt'):
        err.append("an absolute path was written")

# --- a well-formed archive extracts, and the directory entries pass -----------
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    os.makedirs('maps', exist_ok=True)
    with tarfile.open('good.tar.gz', 'w:gz') as archive:
        for name, payload in (('maps/', b''), ('maps/GeoLiteCity.dat', b'db'),
                              ('maps/GeoIPASNum.dat', b'asn')):
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload) if payload else None)
    count = _instance("x" * 64)._safe_untar('good.tar.gz')
    if count != 2:
        err.append("well-formed archive extracted %r files" % count)
    if not os.path.exists(os.path.join(tmp, 'maps', 'GeoLiteCity.dat')):
        err.append("the extracted dat file is missing")

# --- digest verification -------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    with open('a.bin', 'wb') as handle:
        handle.write(b'archive bytes')
    digest = hashlib.sha256(b'archive bytes').hexdigest()
    if not _instance(digest)._verify_map_archive('a.bin'):
        err.append("the correct digest was refused")
    if _instance("0" * 64)._verify_map_archive('a.bin'):
        err.append("a wrong digest was accepted")
    if _instance("x" * 64)._verify_map_archive('missing.bin'):
        err.append("a missing archive passed the digest check")

# --- the pinned digest is a real sha256 (typo guard) ---------------------------
with open(os.path.join(_ORIG_CWD, 'core', 'ajaxmap.py'), 'r',
          encoding='utf-8') as handle:
    source = handle.read()
import re as _re
m = _re.search(r"geo_db_mirror1_sha256 = '([0-9a-f]{64})'", source)
if not m:
    err.append("the pinned map digest is missing or malformed")

os.chdir(_ORIG_CWD)
print("ajaxmap_guard checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)