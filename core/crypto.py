#!/usr/bin/env python3 
# -*- coding: utf-8 -*-"
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""

from __future__ import annotations

###################################################################
# Standalone crypto helpers for UFONet
#   - hmac_sha1(), derive_keys(), decrypt() are a verbatim extraction of the
#     inline methods living on the god class core/main.py (UFONet.hmac_sha1,
#     UFONet.derive_keys, UFONet.decrypt) so that both stay byte-compatible.
#   - encrypt() is the inverse of decrypt(), ported from
#     core/tools/crypter.py's Cipher.encrypt() (also from AnonTwi).
###################################################################

KEY_SIZE = 32     # [bytes] derived cipher/mac key size (sha256 output)
BLOCK_SIZE = 16   # [bytes] AES-CFB IV size
MAC_SIZE = 20     # [bytes] HMAC-SHA1 MAC size

import base64
import binascii
import hmac
from os import urandom
from hashlib import sha1, sha256
from Cryptodome.Cipher import AES

# ---------------------------------------------------------------- #
# hmac-sha1 helper (same as UFONet.hmac_sha1 / crypter.hmac_sha1)
# ---------------------------------------------------------------- #
def hmac_sha1(key: bytes, msg: bytes) -> bytes:
    return hmac.new(key, msg, sha1).digest()

# ---------------------------------------------------------------- #
# key derivation: sha256(key || 'cipher') / sha256(key || 'mac')
# accepts the passphrase as a str, exactly like UFONet.derive_keys
# ---------------------------------------------------------------- #
def derive_keys(key: str) -> tuple[bytes, bytes]:
    key = key.encode('utf-8')
    h = sha256()
    h.update(key)
    h.update('cipher'.encode('utf-8'))
    cipher_key = h.digest()
    h = sha256()
    h.update(key)
    h.update('mac'.encode('utf-8'))
    mac_key = h.digest()
    return (cipher_key, mac_key)

# ---------------------------------------------------------------- #
# encrypt(key, text) -> str
#   base64( iv || ciphertext || hmac-sha1-mac ) with a random 16 byte IV,
#   AES-256-CFB, keys from derive_keys(key).
#   Ported verbatim from crypter.Cipher.encrypt(): text is utf-8 encoded
#   and truncated to 69 bytes (105 - BLOCK_SIZE - MAC_SIZE) as the tool
#   always did. The tool returns bytes, this helper returns str.
# ---------------------------------------------------------------- #
def encrypt(key: str, text: str) -> str:
    text = text.encode("utf-8")
    if BLOCK_SIZE + len(text) + MAC_SIZE > 105:
        text = text[:105 - BLOCK_SIZE - MAC_SIZE]
    (cipher_key, mac_key) = derive_keys(key)
    mode = AES.MODE_CFB
    iv = urandom(BLOCK_SIZE)
    aes = AES.new(cipher_key, mode, iv)
    ciphertext = aes.encrypt(text)
    mac = hmac_sha1(mac_key, iv + ciphertext)
    return base64.b64encode(iv + ciphertext + mac).decode("utf-8")

# ---------------------------------------------------------------- #
# decrypt(key, text) -> str | bytes | None | ''
#   Verbatim port of UFONet.decrypt (core/main.py) minus the
#   'self.decryptedtext' buffer: instead of storing the plaintext in the
#   instance, the plaintext is returned to the caller.
#
#   Behaviour table (mirrors the original code exactly, quirks included):
#
#   text (base64 payload)          returns
#   ---------------------------    --------------------------------------------
#   valid blob + correct MAC       str  (plaintext decoded as utf-8)
#   valid blob + correct MAC but   bytes (raw plaintext; the original leaves
#   plaintext not utf-8 decodable         the bytes in self.decryptedtext)
#   MAC mismatch (tampered iv,    None
#   ciphertext, mac or blob that
#   decodes to garbage/short data --
#   the MAC check runs before AES.new,
#   so a short blob never gets that far)
#   b64decode fails and            ''   (len(text) % 4 == 1)
#   len(text) % 4 == 1
#   inner repair raises TypeError   None  (e.g. str payload needing b'=='
#                                        padding, or a non bytes/str text)
#   unpadded payload that is       raises binascii.Error as in the original
#   still undecodable after the    (padding == 0 with an invalid length)
#   padding repair
#
#   A MAC-mismatch or an error above returns ''/None (or raises) rather
#   than half-decrypted data, so callers can distinguish "not for me"
#   from valid plaintext.
# ---------------------------------------------------------------- #
def decrypt(key: str, text: str) -> str | bytes | None:
    mode = AES.MODE_CFB
    try:
        iv_ciphertext_mac = base64.b64decode(text)
    except (binascii.Error, TypeError, ValueError): # was: bare except | b64decode raises binascii.Error (a ValueError) on bad padding/length and TypeError/ValueError on non bytes/str input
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
    iv = iv_ciphertext_mac[:BLOCK_SIZE]
    ciphertext = iv_ciphertext_mac[BLOCK_SIZE:-MAC_SIZE]
    mac = iv_ciphertext_mac[-MAC_SIZE:]
    (cipher_key, mac_key) = derive_keys(key)
    expected_mac = hmac_sha1(mac_key, iv + ciphertext)
    if mac != expected_mac:
        return None
    aes = AES.new(cipher_key, mode, iv)
    plaintext = aes.decrypt(ciphertext)
    try:
        return plaintext.decode('utf-8')
    except UnicodeDecodeError:
        return plaintext # not valid utf-8: hand back the raw bytes