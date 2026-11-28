#!/usr/bin/env python3
"""Engine sweep: core/herd.py, core/zombie.py and core/crypto.py must have no
bare `except:` left, must still import, and core.crypto.decrypt must still
reproduce its documented behaviour table -- the regression pin for the
(binascii.Error, TypeError, ValueError) tuple that replaced the bare except in
decrypt().

The reference decrypt below is a transcription of the original code with the
bare `except:` kept, so any behaviour drift introduced by the sweep shows up as
a difference instead of silently passing.

Run from the ufonet root:  PYTHONPATH=. python3 test/engine_sweep/test.py
"""
import ast
import base64
import binascii
import hmac
import os
import sys
from hashlib import sha1, sha256

from Cryptodome.Cipher import AES

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

err = []

FILES = [
    ("core/herd.py", "core.herd"),
    ("core/zombie.py", "core.zombie"),
    ("core/crypto.py", "core.crypto"),
]

# ------------------------------------------------------------------ #
# 1. static: each file parses, imports, and has no bare except handler
# ------------------------------------------------------------------ #
for rel, _modname in FILES:
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        err.append(f"{rel}: missing file")
        continue
    try:
        with open(path, "r", encoding="utf-8") as fd:
            src = fd.read()
    except OSError as exc:
        err.append(f"{rel}: unreadable ({exc})")
        continue
    try:
        tree = ast.parse(src, filename=rel)
    except SyntaxError as exc:
        err.append(f"{rel}: does not parse: {exc}")
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            err.append(f"{rel}:{node.lineno}: bare except still present")
    # a commented-out 'except:' still trips the textual sweep, so flag those too
    for lineno, line in enumerate(src.splitlines(), 1):
        if line.strip().startswith("#") and "except:" in line:
            err.append(f"{rel}:{lineno}: commented-out bare except left behind")

# ------------------------------------------------------------------ #
# 2. each module still imports
# ------------------------------------------------------------------ #
for rel, modname in FILES:
    try:
        __import__(modname, fromlist=["*"])
    except Exception as exc:
        err.append(f"{modname}: import failed {type(exc).__name__}: {exc}")

# ------------------------------------------------------------------ #
# 3. crypto.py decrypt() behaviour table
# ------------------------------------------------------------------ #
PASSPHRASE = "U-NATi0n!"


def ref_derive_keys(key):
    k = key.encode("utf-8")
    h = sha256(); h.update(k); h.update(b"cipher"); ck = h.digest()
    h = sha256(); h.update(k); h.update(b"mac");    mk = h.digest()
    return (ck, mk)


def ref_decrypt(key, text):
    """Core/main.py UFONet.decrypt transcribed with the bare except intact."""
    mode = AES.MODE_CFB
    try:
        iv_ciphertext_mac = base64.b64decode(text)
    except:
        try:
            padding = len(text) % 4
            if padding == 1:
                return ''
            elif padding == 2:
                text += b'=='
            elif padding == 3:
                text += b'='
            iv_ciphertext_mac = base64.b64decode(text)
        except TypeError:
            return None
    iv = iv_ciphertext_mac[:16]
    ciphertext = iv_ciphertext_mac[16:-20]
    mac = iv_ciphertext_mac[-20:]
    (cipher_key, mac_key) = ref_derive_keys(key)
    expected_mac = hmac.new(mac_key, iv + ciphertext, sha1).digest()
    if mac != expected_mac:
        return None
    aes = AES.new(cipher_key, mode, iv)
    plaintext = aes.decrypt(ciphertext)
    try:
        return plaintext.decode('utf-8')
    except:
        return plaintext  # not valid utf-8: raw bytes, as in the original


def ref_encrypt(key, plaintext_bytes, iv=bytes(16)):
    (cipher_key, mac_key) = ref_derive_keys(key)
    ciphertext = AES.new(cipher_key, AES.MODE_CFB, iv).encrypt(plaintext_bytes)
    return base64.b64encode(iv + ciphertext + hmac.new(mac_key, iv + ciphertext, sha1).digest()).decode("utf-8")


def run(fn, *args):
    """Normalize a call into ('value', x) or ('raise', ExcName)."""
    try:
        return ("value", fn(*args))
    except Exception as exc:
        return ("raise", type(exc).__name__)


try:
    from core.crypto import BLOCK_SIZE, KEY_SIZE, MAC_SIZE, decrypt, derive_keys, encrypt, hmac_sha1
except Exception as exc:
    err.append(f"core.crypto import failed: {type(exc).__name__}: {exc}")
else:
    if (KEY_SIZE, BLOCK_SIZE, MAC_SIZE) != (32, 16, 20):
        err.append(f"crypto constants changed: {(KEY_SIZE, BLOCK_SIZE, MAC_SIZE)!r}")

    # ---- 3a. round trip ------------------------------------------------
    for sample in ("hello ufo", "", "x", "1.2.3.4", "\u00f1\u00e1\u00e9\u00ed\u00f3\u00fa", "A" * 69,
                   "tab\tand\nnewline"):
        blob = encrypt(PASSPHRASE, sample)
        if not isinstance(blob, str):
            err.append(f"encrypt did not return str for {sample[:12]!r}")
        elif decrypt(PASSPHRASE, blob) != sample:
            err.append(f"roundtrip mismatch for {sample[:12]!r}")

    # ---- 3b. documented table rows -------------------------------------
    blob = encrypt(PASSPHRASE, "hello ufo")
    if decrypt(PASSPHRASE, b"AAAAA") != "":
        err.append("len(text)%4==1 payload did not return '' (bytes)")
    if decrypt(PASSPHRASE, "AAAAA") != "":
        err.append("len(text)%4==1 payload did not return '' (str)")
    if decrypt(PASSPHRASE, "aaaaaa") is not None:
        err.append("str payload needing b'==' padding did not return None")
    if decrypt(PASSPHRASE, b"aaaaaa") is not None:
        err.append("len(text)%4==2 bytes payload did not return None")
    if decrypt(PASSPHRASE, b"aaaaaaa") is not None:
        err.append("len(text)%4==3 bytes payload did not return None")
    if decrypt(PASSPHRASE, b"!!!!") is not None:
        err.append("junk payload b'!!!!' did not return None")
    if decrypt(PASSPHRASE, b"") is not None:
        err.append("empty payload did not return None")
    # valid blob -> str ; non-utf8 plaintext -> raw bytes
    if decrypt(PASSPHRASE, blob) != "hello ufo":
        err.append("valid blob did not decrypt to its plaintext")
    nonutf8 = ref_encrypt(PASSPHRASE, b"\xff\xfe\x80binary")
    if decrypt(PASSPHRASE, nonutf8) != b"\xff\xfe\x80binary":
        err.append(f"non-utf8 plaintext returned {decrypt(PASSPHRASE, nonutf8)!r} (expected raw bytes)")
    # tampered MAC / wrong key -> None
    raw = bytearray(base64.b64decode(blob))
    raw[16] ^= 0xFF
    if decrypt(PASSPHRASE, base64.b64encode(bytes(raw)).decode()) is not None:
        err.append("tampered ciphertext byte did not return None")
    if decrypt("U-NATi0n", blob) is not None:
        err.append("decrypt accepted a blob made with a different key")
    # unpadded but still undecodable -> binascii.Error still propagates
    try:
        decrypt(PASSPHRASE, b"ab=d")
        err.append("unpadded undecodable payload b'ab=d' did not raise, as in the original")
    except binascii.Error:
        pass

    # ---- 3c. agreement with the original (bare except) transcription ----
    corpus = [encrypt(PASSPHRASE, s) for s in ("hello ufo", "\u00f1", "A" * 69, "")]
    corpus += [b.encode() for b in corpus]
    corpus += [b"abcde", "abcde", b"aaaaaa", "aaaaaa", b"aaaaaaa", "aaaaaaa", b"!!!!", b"", "",
               b"ab=cd", "ab=cd", b"ab=d", "ab=d", b"ABCD", "ABCD", b"AAAA", b"aaaa", b"ab==",
               b"AAAAA", "AAAAA", "\u00f1", b"AAAAAAA", 12345, None]
    corpus.append(nonutf8)
    for item in corpus:
        mine, ref = run(decrypt, PASSPHRASE, item), run(ref_decrypt, PASSPHRASE, item)
        if mine != ref:
            err.append(f"decrypt != original for {item!r}: {mine!r} vs {ref!r}")

    # ---- 3d. helpers untouched by the sweep ----------------------------
    if derive_keys(PASSPHRASE) != ref_derive_keys(PASSPHRASE):
        err.append("derive_keys differs from the reference derivation")
    if hmac_sha1(b"k", b"m") != hmac.new(b"k", b"m", sha1).digest():
        err.append("hmac_sha1 differs from the stdlib hmac")
    if decrypt(PASSPHRASE, encrypt(PASSPHRASE, "B" * 120)) != "B" * 69:
        err.append("encrypt no longer caps the plaintext at 69 bytes")

print(f"engine_sweep: {'OK' if not err else 'FAILED'} (files={len(FILES)})")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)