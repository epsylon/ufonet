#!/usr/bin/env python3
# -*- coding: utf-8 -*-"
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
###################################################################
# Code extracted from project: AnonTwi (anontwi.03c8.net)
#   - the AES-256-CFB + HMAC-SHA1 scheme now lives in core/crypto.py
#     (shared with core/main.py and core/webgui.py); this module keeps the
#     tool's own API (Cipher, generate_key) on top of it.
###################################################################

import base64
from os import urandom
from Cryptodome.Cipher import AES

try:
    from ..crypto import KEY_SIZE, BLOCK_SIZE, MAC_SIZE
    from ..crypto import hmac_sha1 as _crypto_hmac_sha1, derive_keys as _crypto_derive_keys, encrypt as _crypto_encrypt, decrypt as _crypto_decrypt
except ImportError: # run as a plain script (python3 core/tools/crypter.py)
    from core.crypto import KEY_SIZE, BLOCK_SIZE, MAC_SIZE
    from core.crypto import hmac_sha1 as _crypto_hmac_sha1, derive_keys as _crypto_derive_keys, encrypt as _crypto_encrypt, decrypt as _crypto_decrypt

def _passphrase(key):
    # core.crypto derives from the passphrase as str while this module keeps the
    # raw-bytes key convention (keys arrive base64-decoded): hand core.crypto the
    # str those bytes were built from so both schemes derive identical keys.
    if isinstance(key, (bytes, bytearray)):
        key = bytes(key).decode("utf-8")
    return key

def hmac_sha1(key, msg):
    return _crypto_hmac_sha1(key, msg) # [extracted to core/crypto.py]

def derive_keys(key):
    return _crypto_derive_keys(_passphrase(key)) # [extracted to core/crypto.py]

def generate_key():
    return base64.b64encode(urandom(KEY_SIZE))

class Cipher(object):
    def __init__(self, key="", text=""):
        self.block_size = 16
        self.mac_size = 20
        self.key = self.set_key(key)
        self.text = self.set_text(text)
        self.mode = AES.MODE_CFB

    def set_key(self, key):
        try:
            key = base64.b64decode(key)
        except TypeError:
            raise ValueError
        self.key = key
        return self.key

    def set_text(self, text):
        self.text = text.encode("utf-8")
        return self.text

    def encrypt(self):
        if BLOCK_SIZE + len(self.text) + MAC_SIZE > 105:
            self.text = self.text[:105 - BLOCK_SIZE - MAC_SIZE]
        # core.crypto.encrypt() returns the blob as str, the tool returns bytes
        return _crypto_encrypt(_passphrase(self.key), self.text.decode("utf-8")).encode("utf-8")

    def decrypt(self):
        # core.crypto.decrypt() hands back the plaintext as str (valid utf-8) or
        # as bytes (not utf-8 decodable); the tool always returned bytes
        _out = _crypto_decrypt(_passphrase(self.key), self.text)
        if isinstance(_out, str):
            if _out == '':
                return '' # malformed-length payload (as before)
            return _out.encode("utf-8")
        return _out # bytes: non-utf8 plaintext | None: MAC mismatch

if __name__ == "__main__":
    print("\nUFONet Crypter (AES256+HMAC-SHA1) -> (140 plain text chars = 69 encrypted chars)\n")
    text = str(input("-> Enter TEXT: "))
    input_key = str(input("\n-> Enter KEY: "))
    key = base64.b64encode(input_key.encode('utf-8'))
    c = Cipher(key, text)
    msg = c.encrypt()
    msg = msg.decode('utf-8')
    c.set_text(msg)
    print("\n" + "  " + '-'*44)
    print('\n-> Ciphertext: [', msg, ']')
    print('\n-> Length:', len(msg))
    print("\n" + "  " + '-'*44)
    print('\n-> Key (share it using SNEAKNET!):', input_key)
    print('\n-> Decryption PoC:', c.decrypt().decode('utf-8'), "\n")