#!/usr/bin/env python3
"""crypto: derive_keys / hmac_sha1 / encrypt / decrypt.

Everything below is checked against inline reference implementations written
here (stdlib hmac/hashlib + Cryptodome), never against core.crypto itself:

  * ref_derive_keys()  : sha256(key||'cipher') / sha256(key||'mac')
  * ref_hmac_sha1()    : hmac.new(key, msg, sha1).digest()
  * ref_decrypt()      : line-by-line transcription of core/main.py's
                         UFONet.decrypt() with the 'self.decryptedtext'
                         buffer replaced by a returned value, i.e. exactly the
                         same control flow (base64 padding repair, MAC check,
                         AES-CFB decrypt, utf-8 decode fallback to bytes).
  * ref_encrypt()      : the same scheme with a fixed IV, used to build
                         GOLDEN vectors that do not depend on core.crypto.

core/main.py::UFONet.decrypt (lines ~545-576) is equivalent to ref_decrypt():
    try: iv_ciphertext_mac = base64.b64decode(text)
    except:
        try:
            padding = len(text) % 4
            if padding == 1: return ''
            elif padding == 2: text += b'=='
            elif padding == 3: text += b'='
            iv_ciphertext_mac = base64.b64decode(text)
        except TypeError: return None
    iv/ciphertext/mac = split(BLOCK_SIZE=16, MAC_SIZE=20)
    if mac != hmac_sha1(mac_key, iv+ciphertext): return None
    plaintext = AES.new(cipher_key, AES.MODE_CFB, iv).decrypt(ciphertext)
    try: return plaintext.decode('utf-8')
    except: return plaintext  # original leaves bytes in self.decryptedtext
Only difference: the method returns None implicitly and stores the plaintext
in self.decryptedtext; core.crypto.decrypt returns it instead.

Run from the ufonet root:  PYTHONPATH=. python3 test/crypto/test.py
"""
import sys, base64, hmac, binascii
from hashlib import sha1, sha256
from Cryptodome.Cipher import AES
from core.crypto import KEY_SIZE, BLOCK_SIZE, MAC_SIZE, decrypt, encrypt, derive_keys, hmac_sha1

PASSPHRASE = "U-NATi0n!"
REF_BLOCK_SIZE = 16   # must match core/main.py's local BLOCK_SIZE
REF_MAC_SIZE = 20     # must match core/main.py's local MAC_SIZE

err = []

# ------------------------------------------------------------------ #
# references
# ------------------------------------------------------------------ #
def ref_hmac_sha1(key, msg):
    return hmac.new(key, msg, sha1).digest()

def ref_derive_keys(key):
    kb = key.encode("utf-8")
    h = sha256(); h.update(kb); h.update(b"cipher"); cipher_key = h.digest()
    h = sha256(); h.update(kb); h.update(b"mac");    mac_key = h.digest()
    return (cipher_key, mac_key)

def ref_decrypt(key, text):
    """core/main.py UFONet.decrypt, transcribed (no self.* state)."""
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
    iv = iv_ciphertext_mac[:REF_BLOCK_SIZE]
    ciphertext = iv_ciphertext_mac[REF_BLOCK_SIZE:-REF_MAC_SIZE]
    mac = iv_ciphertext_mac[-REF_MAC_SIZE:]
    (cipher_key, mac_key) = ref_derive_keys(key)
    expected_mac = ref_hmac_sha1(mac_key, iv + ciphertext)
    if mac != expected_mac:
        return None
    aes = AES.new(cipher_key, mode, iv)
    plaintext = aes.decrypt(ciphertext)
    try:
        return plaintext.decode('utf-8')
    except:
        return plaintext # raw bytes, as left in self.decryptedtext

def ref_encrypt(key, plaintext_bytes, iv):
    """Same scheme with a fixed IV (golden vectors); plaintext is raw bytes."""
    (cipher_key, mac_key) = ref_derive_keys(key)
    aes = AES.new(cipher_key, AES.MODE_CFB, iv)
    ciphertext = aes.encrypt(plaintext_bytes)
    mac = ref_hmac_sha1(mac_key, iv + ciphertext)
    return base64.b64encode(iv + ciphertext + mac)

def run(fn, key, blob):
    """Normalize a call into ('value', x) or ('raise', ExcName)."""
    try:
        return ("value", fn(key, blob))
    except Exception as e:
        return ("raise", type(e).__name__)

# ------------------------------------------------------------------ #
# 0. module constants
# ------------------------------------------------------------------ #
if (KEY_SIZE, BLOCK_SIZE, MAC_SIZE) != (32, REF_BLOCK_SIZE, REF_MAC_SIZE):
    err.append(f"constants: got {(KEY_SIZE, BLOCK_SIZE, MAC_SIZE)!r}")

# ------------------------------------------------------------------ #
# 1. derive_keys: deterministic, distinct keys, matches reference
# ------------------------------------------------------------------ #
ck1, mk1 = derive_keys(PASSPHRASE)
ck2, mk2 = derive_keys(PASSPHRASE)
if (ck1, mk1) != (ck2, mk2):
    err.append("derive_keys is not deterministic")
if ck1 == mk1:
    err.append("derive_keys returned identical cipher/mac keys")
if len(ck1) != 32 or len(mk1) != 32:
    err.append(f"derive_keys key sizes: {len(ck1)}/{len(mk1)} (expected 32/32)")
if (ck1, mk1) != ref_derive_keys(PASSPHRASE):
    err.append("derive_keys differs from reference sha256(key||'cipher'/'mac')")
# the passphrase is utf-8 encoded (NOT base64-decoded) before hashing
if ck1.hex()[:16] != sha256(PASSPHRASE.encode("utf-8") + b"cipher").hexdigest()[:16]:
    err.append("derive_keys does not hash utf-8(key)||'cipher'")

# ------------------------------------------------------------------ #
# 2. hmac_sha1
# ------------------------------------------------------------------ #
if hmac_sha1(b'k', b'm') != ref_hmac_sha1(b'k', b'm'):
    err.append("hmac_sha1(b'k', b'm') differs from reference")
if hmac_sha1(b'k', b'm') != bytes.fromhex("772b71c8a2997e768be01d9711e4a4f34a24ef33"):
    err.append("hmac_sha1(b'k', b'm') != computed reference digest")
# RFC 2202 HMAC-SHA1 test case 1 (key=0x0b*20, data="Hi There")
rfc2202 = hmac_sha1(b"\x0b" * 20, b"Hi There")
if rfc2202.hex() != "b617318655057264e28bc0b6fb378c8ef146be00":
    err.append(f"RFC 2202 test case 1 failed: {rfc2202.hex()}")

# ------------------------------------------------------------------ #
# 3. round trip: decrypt(key, encrypt(key, text)) == text
# ------------------------------------------------------------------ #
for sample in ["hello ufo", "", "x", "1.2.3.4", "\u00f1\u00e1\u00e9\u00ed\u00f3\u00fa", "A" * 69, "tab\tand\nnewline"]:
    blob = encrypt(PASSPHRASE, sample)
    if not isinstance(blob, str):
        err.append(f"encrypt did not return str for {sample[:12]!r} (got {type(blob).__name__})")
        continue
    out = decrypt(PASSPHRASE, blob)
    if out != sample:
        err.append(f"roundtrip mismatch for {sample[:12]!r}: {out!r}")
    # decrypt must agree with the main.py transcription on its own cryptogram
    if run(decrypt, PASSPHRASE, blob) != run(ref_decrypt, PASSPHRASE, blob):
        err.append(f"decrypt != ref_decrypt for roundtrip blob of {sample[:12]!r}")

# truncation quirk ported from crypter.Cipher.encrypt: text capped at 69 bytes
long_plain = "B" * 120
long_out = decrypt(PASSPHRASE, encrypt(PASSPHRASE, long_plain))
if long_out != "B" * 69:
    err.append(f"encrypt did not cap plaintext at 69 bytes like crypter.Cipher.encrypt (got {long_out!r})")

# ------------------------------------------------------------------ #
# 4. tamper -> MAC mismatch
# ------------------------------------------------------------------ #
def flip_b64(s, idx):
    c = s[idx]
    alt = "B" if c != "B" else "C"
    return s[:idx] + alt + s[idx + 1:]

blob = encrypt(PASSPHRASE, "hello ufo")
for idx in (2, 30, 45, 56):   # IV / ciphertext / MAC regions (60 chars for a 45 byte blob)
    out = decrypt(PASSPHRASE, flip_b64(blob, idx))
    if out not in (None, ""):
        err.append(f"tampered base64 char at {idx} decrypted to {out!r} (expected None/'')")
    if run(decrypt, PASSPHRASE, flip_b64(blob, idx)) != run(ref_decrypt, PASSPHRASE, flip_b64(blob, idx)):
        err.append(f"tampered blob at {idx}: decrypt != ref_decrypt")

raw = bytearray(base64.b64decode(blob))
raw[16] ^= 0xFF  # flip a ciphertext byte, keep a valid base64 framing
out = decrypt(PASSPHRASE, base64.b64encode(bytes(raw)).decode())
if out not in (None, ""):
    err.append(f"tampered ciphertext byte decrypted to {out!r} (expected None/'')")

# wrong passphrase
if decrypt("U-NATi0n", blob) is not None:
    err.append("decrypt accepted a blob made with a different key")
# truncated/mac-less blob
if decrypt(PASSPHRASE, base64.b64encode(base64.b64decode(blob)[:-20]).decode()) is not None:
    err.append("decrypt accepted a MAC-less blob")

# ------------------------------------------------------------------ #
# 5. quirk branches of the padding repair (must mirror main.py)
# ------------------------------------------------------------------ #
if decrypt(PASSPHRASE, b"abcde") != '':
    err.append("len(text)%%4==1 payload did not return '' (bytes)")
if decrypt(PASSPHRASE, "abcde") != '':
    err.append("len(text)%%4==1 payload did not return '' (str)")
# unpadded bytes payload repairs to a 4 byte blob -> MAC mismatch first -> None
# (the MAC check runs before AES.new, so a short blob never reaches the IV check)
if decrypt(PASSPHRASE, b"aaaaaa") is not None:
    err.append("len(text)%%4==2 payload b'aaaaaa' did not return None")
if decrypt(PASSPHRASE, b"aaaaaaa") is not None:
    err.append("len(text)%%4==3 payload b'aaaaaaa' did not return None")
# str payload that would need b'==' padding: str += b'==' raises TypeError -> None
if decrypt(PASSPHRASE, "aaaaaa") is not None:
    err.append("str payload needing b'==' padding did not return None")
# non-alphabet junk decodes to b'' -> MAC mismatch -> None
if decrypt(PASSPHRASE, b"!!!!") is not None:
    err.append("junk payload b'!!!!' did not return None")
# padding == 0 but still undecodable -> binascii.Error propagates, as in main.py
try:
    decrypt(PASSPHRASE, b"ab=d")
    err.append("unpadded undecodable payload b'ab=d' did not raise, as in main.py")
except binascii.Error:
    pass
if decrypt(PASSPHRASE, b"") is not None:
    err.append("empty payload did not return None (MAC mismatch)")

# ------------------------------------------------------------------ #
# 6. equivalence with the inline main.py decrypt over a mixed corpus
# ------------------------------------------------------------------ #
corpus = [encrypt(PASSPHRASE, s) for s in ("hello ufo", "\u00f1", "A" * 69, "")]
corpus += [b.encode() for b in corpus]
corpus += [b"abcde", "abcde", b"aaaaaa", "aaaaaa", b"aaaaaaa", "aaaaaaa", b"!!!!", b"", "",
           b"ab=cd", "ab=cd", b"ab=d", "ab=d", b"ABCD", "ABCD", b"AAAA", b"aaaa", b"ab=="]
corpus.append(ref_encrypt(PASSPHRASE, b"\xff\xfe\x80binary", bytes(16)).decode("utf-8"))  # non-utf8 plaintext
for blob in corpus:
    mine, ref = run(decrypt, PASSPHRASE, blob), run(ref_decrypt, PASSPHRASE, blob)
    if mine != ref:
        err.append(f"decrypt != ref_decrypt for {blob!r}: {mine!r} vs {ref!r}")

# ------------------------------------------------------------------ #
# 7. golden vectors (fixed IV, built with the reference encrypt only)
# ------------------------------------------------------------------ #
GOLDEN_B64 = "AAAAAAAAAAAAAAAAAAAAAFLYZj1tIyCIRx4EehQzpf3Jp4YOHgcQBLuNGSoE"        # 'hello ufo', key 'U-NATi0n!', iv=0
GOLDEN_B64_NONUTF8 = "AAAAAAAAAAAAAAAAAAAAAMWKMzEAjX4hId8ydMppreWz42d7vv4RpGrvCjOP" # b'\xff\xfe\x80binary'
if decrypt(PASSPHRASE, GOLDEN_B64) != "hello ufo":
    err.append("golden vector did not decrypt to 'hello ufo'")
if ref_decrypt(PASSPHRASE, GOLDEN_B64) != "hello ufo":
    err.append("reference decrypt did not decrypt its own golden vector")
if ref_encrypt(PASSPHRASE, b"hello ufo", bytes(16)).decode("utf-8") != GOLDEN_B64:
    err.append("golden vector is not reproducible with the reference scheme")
out = decrypt(PASSPHRASE, GOLDEN_B64_NONUTF8)
if out != b"\xff\xfe\x80binary":
    err.append(f"non-utf8 golden vector returned {out!r} (expected raw bytes)")

# ------------------------------------------------------------------ #
# 8. same scheme as core/tools/crypter.py Cipher.encrypt
# ------------------------------------------------------------------ #
try:
    from core.tools.crypter import Cipher
    # crypter key convention: base64(passphrase) -> b64decode -> raw passphrase bytes
    key_b64 = base64.b64encode(PASSPHRASE.encode("utf-8"))
    blob = Cipher(key_b64, "1.2.3.4").encrypt()              # bytes
    raw = base64.b64decode(blob)
    iv, ciphertext, mac = raw[:REF_BLOCK_SIZE], raw[REF_BLOCK_SIZE:-REF_MAC_SIZE], raw[-REF_MAC_SIZE:]
    if len(iv) != REF_BLOCK_SIZE or len(mac) != REF_MAC_SIZE:
        err.append("crypter.Cipher.encrypt layout is not iv(16)||ciphertext||mac(20)")
    if len(raw) != REF_BLOCK_SIZE + len("1.2.3.4") + REF_MAC_SIZE or len(ciphertext) != len("1.2.3.4"):
        err.append(f"unexpected crypter lengths: raw={len(raw)} ct={len(ciphertext)}")
    if mac != ref_hmac_sha1(ref_derive_keys(PASSPHRASE)[1], iv + ciphertext):
        err.append("crypter.Cipher.encrypt MAC does not match this key-derivation scheme")
    # a crypter.Cipher.encrypt() blob must be readable by core.crypto.decrypt
    # on the plain passphrase (crypter b64-decodes the key, derive_keys hashes the same bytes)
    if decrypt(PASSPHRASE, blob.decode("utf-8")) != "1.2.3.4":
        err.append("decrypt could not read a crypter.Cipher.encrypt() blob (same format expected)")
except Exception as e:
    err.append(f"crypter cross-check raised {type(e).__name__}: {e}")

print(f"crypto checks: {'OK' if not err else 'FAILED'}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)