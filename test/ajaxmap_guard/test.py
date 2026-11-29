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

# --- the MMDB reader names + the pygeoip fallback are wired --------------------
for _needle in ("_MMDB_READERS", "geoip2.database", "maxminddb",
                "MMDB_CITY_NAMES", "MMDB_ASN_NAMES", "LEGACY_CITY_FILE"):
    if _needle not in source:
        err.append("ajaxmap.py lost the MMDB plumbing: " + _needle)
if "sys.exit" in source:
    # a missing geoip lib must not kill the importing process any more
    err.append("ajaxmap.py still sys.exit()s at import time")

# --- __init__ initializes the map state (it used to be dead code after a
#     'return' inside _safe_untar, so get_status() hit AttributeError) ---------
import inspect as _inspect
if _inspect.isgeneratorfunction(AjaxMap.__init__):
    err.append("__init__ is a generator")
_src = _inspect.getsource(AjaxMap.__init__)
for _attr in ("_geoip", "_geoasn", "_geoipstatus", "_err", "zombies",
              "_backend", "_city_reader", "_asn_reader", "_reader_factory"):
    if _attr not in _src:
        err.append("__init__ no longer initializes " + _attr)

# --- backend selection: MMDB first, legacy .dat second ------------------------
import core.ajaxmap as _ajaxmap_mod

def _fresh(status_dir, files=()):
    m = object.__new__(AjaxMap)
    m.geo_db_mirror1 = status_dir
    m.geo_db_mirror1_sha256 = "z" * 64
    m._geoip = None; m._geoasn = None; m._geoipstatus = 'nomap'; m._err = ''
    m.zombies = []
    m._backend = None; m._city_reader = None; m._asn_reader = None
    m._reader_factory = None; m._reader_hint_shown = False
    return m

with tempfile.TemporaryDirectory() as tmp:
    os.chdir(tmp)
    os.makedirs('maps', exist_ok=True)
    m = _fresh(tmp)
    # no map file at all -> 'nomap', and every except-tuple name resolves
    if m.get_status() != 'nomap':
        err.append("an empty maps/ directory did not report 'nomap'")
    # MMDB files present, with a fake reader that serves both backends
    for n in ('GeoIP2-City.mmdb', 'GeoIP2-ASN.mmdb'):
        open(os.path.join('maps', n), 'wb').write(b'MMDB')
    import types as _types
    class _City:
        def get(self, ip):
            return {'city': {'names': {'en': 'London'}},
                    'country': {'iso_code': 'GB', 'names': {'en': 'UK'}},
                    'location': {'latitude': 51.5, 'longitude': -0.12}}
    class _Asn:
        def get(self, ip):
            return {'autonomous_system_organization': 'Fake ASN Ltd'}
    _fake = _types.ModuleType('_fake_mmdb_reader')
    _fake.open_database = lambda path: _Asn() if 'ASN' in path else _City()
    sys.modules['_fake_mmdb_reader'] = _fake
    _old = _ajaxmap_mod._MMDB_READERS
    _ajaxmap_mod._MMDB_READERS = (('_fake_mmdb_reader', 'open_database'),)
    try:
        m = _fresh(tmp)
        if m.get_status() != 'ok' or m._backend != 'mmdb':
            err.append("MMDB databases were not picked up (%r, %r)"
                       % (m._geoipstatus, m._backend))
        gz = m.geo_ip('http://127.0.0.1/')
        if gz is None or gz['city'] != 'London' or gz['country_code'] != 'gb':
            err.append("the MMDB lookup returned %r" % (gz,))
        if gz is not None and gz['asn'] != 'Fake ASN Ltd':
            err.append("the ASN lookup returned %r" % (gz['asn'],))
    finally:
        _ajaxmap_mod._MMDB_READERS = _old
        sys.modules.pop('_fake_mmdb_reader', None)
    # legacy .dat still recognized (when pygeoip is importable)
    try:
        os.remove('maps/GeoIP2-City.mmdb'); os.remove('maps/GeoIP2-ASN.mmdb')
    except OSError:
        pass
    for n in ('GeoLiteCity.dat', 'GeoIPASNum.dat'):
        open(os.path.join('maps', n), 'wb').write(b'LEGACY')
    m = _fresh(tmp)
    if _ajaxmap_mod.pygeoip is None:
        # without the lib the .dat pair stays unusable -> 'nomap', never a crash
        if m.get_status() != 'nomap':
            err.append("a legacy .dat pair without pygeoip did not report 'nomap'")
    else:
        # a garbage .dat is refused (OSError), not trusted
        if m.get_status() != 'nomap':
            err.append("an unreadable .dat did not report 'nomap'")

# --- every exception tuple in the module resolves (the ssl/socket NameErrors) -
import ast as _ast
import builtins as _builtins
_tree = _ast.parse(open(os.path.join(_ORIG_CWD, 'core', 'ajaxmap.py')).read())
_names = set(_ajaxmap_mod.__dict__) | set(dir(_builtins))
for _node in _ast.walk(_tree):
    if not isinstance(_node, _ast.ExceptHandler):
        continue
    if isinstance(_node.type, _ast.Tuple):
        for _el in _node.type.elts:
            if isinstance(_el, _ast.Name) and _el.id not in _names:
                err.append("except tuple references an undefined name: " + _el.id)

os.chdir(_ORIG_CWD)
print("ajaxmap_guard checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)