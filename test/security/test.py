#!/usr/bin/env python3
import os, sys, io, base64, shlex, tarfile, tempfile, shutil, contextlib, urllib.parse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT)
err = []
checks = []


def check(name, cond):
    checks.append(name)
    if not cond:
        err.append(name)


try:
    from core.webgui import ClientThread
    ct = ClientThread.__new__(ClientThread)
    ct.srv_host = "127.0.0.1"
    def _req(*h):
        return ("GET /x HTTP/1.1\r\n" + "\r\n".join(h) + "\r\n\r\n").encode()
    check("csrf-legit-rejected", ct._origin_ok(_req("Host: 127.0.0.1:9999", "Sec-Fetch-Site: none")))
    check("csrf-crosssite-accepted", not ct._origin_ok(_req("Host: 127.0.0.1:9999", "Sec-Fetch-Site: cross-site")))
    check("csrf-rebinding-accepted", not ct._origin_ok(_req("Host: evil.example")))
    check("csrf-crossorigin-accepted", not ct._origin_ok(_req("Host: 127.0.0.1:9999", "Origin: http://evil.com")))
    check("csrf-lf-crosssite", not ct._origin_ok(b"GET /x HTTP/1.1\nHost: 127.0.0.1:9999\nSec-Fetch-Site: cross-site\n\n"))
except Exception as e:
    err.append("csrf-exc:%s" % e)

try:
    from core.ajaxmap import _js
    payload = "x');fetch('/cmd_inspect?target=x');//"
    out = _js(payload)
    check("js-not-quoted", out[0] == '"' and out[-1] == '"')
    check("js-breakout", "');" not in out or out.count('"') == 2)
    check("js-script-close", "</script>" not in _js("a</script>b"))
    check("js-lt-escaped", "<" not in _js("x<script>y"))
except Exception as e:
    err.append("js-exc:%s" % e)

try:
    from core.ajaxmap import extract_maps
    lab = tempfile.mkdtemp()
    try:
        os.chdir(lab)
        with tarfile.open("m.tar.gz", "w:gz") as t:
            for n in ("maps/city.mmdb", "maps/asn.mmdb"):
                i = tarfile.TarInfo(n); i.size = 1; t.addfile(i, io.BytesIO(b"x"))
            for n in ("core/evil.py", "../escape", "/tmp/abs_evil"):
                i = tarfile.TarInfo(n); i.size = 1; t.addfile(i, io.BytesIO(b"x"))
            li = tarfile.TarInfo("maps/link"); li.type = tarfile.SYMTYPE; li.linkname = "/etc/passwd"
            t.addfile(li)
        extract_maps("m.tar.gz")
        check("tar-legit-missing", os.path.exists("maps/city.mmdb"))
        check("tar-code-overwrite", not os.path.exists("core/evil.py"))
        check("tar-traversal", not os.path.exists(os.path.join("..", "escape")))
        check("tar-symlink", not os.path.lexists("maps/link"))
    finally:
        os.chdir(ROOT)
        shutil.rmtree(lab, ignore_errors=True)
except Exception as e:
    os.chdir(ROOT)
    err.append("tar-exc:%s" % e)

try:
    from core.tools.crypter import Cipher
    key = base64.b64encode("U-NATi0n!".encode())
    enc = Cipher(key, "secret message").encrypt()
    raw = bytearray(base64.b64decode(enc))
    raw[len(raw) // 2] ^= 0x01
    tampered = base64.b64encode(bytes(raw)).decode("utf-8")
    check("crypter-tamper-accepted", Cipher(key, tampered).decrypt() is None)
except Exception as e:
    err.append("crypter-exc:%s" % e)

try:
    from core.webgui import Pages
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        pages = Pages()
    payload = "'$(id)'"
    q = urllib.parse.quote(payload)
    res = pages.get(("GET /cmd_inspect?target=" + q + " HTTP/1.1\r\nHost: 127.0.0.1:9999\r\n\r\n").encode())
    run = res.get("run", "")
    check("cmd-ctype-plain", res.get("ctype") == "text/plain")
    check("inject-not-quoted", shlex.quote(payload) in run)
    check("inject-raw-present", "ufonet -i '$(id)'" not in run)
    hn = ""
    if os.path.exists("/etc/hostname"):
        hn = open("/etc/hostname").read().strip()
    res2 = pages.get(b"GET /js/../../../../../../../../etc/hostname HTTP/1.1\r\nHost: 127.0.0.1:9999\r\n\r\n")
    check("traversal-served", not (hn and hn in res2.get("html", "")))
except Exception as e:
    err.append("pages-exc:%s" % e)

try:
    from core.main import UFONet
    saved = {k: os.environ.get(k) for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy")}
    UFONet.__new__(UFONet).proxy_transport("http://localhost:8118")
    check("proxy-http-env", os.environ.get("HTTP_PROXY") == "http://localhost:8118")
    check("proxy-https-env", os.environ.get("HTTPS_PROXY") == "http://localhost:8118")
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
except Exception as e:
    err.append("proxy-exc:%s" % e)

try:
    from core.tools.crypter import Cipher as _C, derive_keys as _dk, hmac_sha1 as _hm
    from Cryptodome.Cipher import AES as _AES
    _k = base64.b64encode(b"pw")
    _long = "Z" * 300
    _rt = _C(_k, _C(_k, _long).encrypt().decode()).decrypt().decode()
    check("crypter-truncates", _rt == _long)
    _ck, _mk = _dk(base64.b64decode(_k))
    _iv = os.urandom(16)
    _ct = _AES.new(_ck, _AES.MODE_CFB, _iv).encrypt(b"legacy")
    _legacy = base64.b64encode(_iv + _ct + _hm(_mk, _iv + _ct)).decode()
    check("crypter-legacy-broken", _C(_k, _legacy).decrypt() == b"legacy")
except Exception as e:
    err.append("crypter2-exc:%s" % e)

try:
    from core.mods.nuke import _valid_ipv4
    check("nuke-ip-reject", _valid_ipv4("1.2.3.4") and not _valid_ipv4("evil.com; rm -rf /") and not _valid_ipv4("$(id)"))
except Exception as e:
    err.append("nuke-exc:%s" % e)

print("security checks passed: %d, failed: %d" % (len(checks) - len(err), len(err)))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
