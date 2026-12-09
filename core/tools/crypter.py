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
###################################################################

KEY_SIZE = 32
BLOCK_SIZE = 16
MAC_SIZE = 20
SALT_SIZE = 16
PBKDF2_ITERS = 200000
MAGIC = b'UFO1'

import base64
import hmac
from os import urandom
from hashlib import sha1, sha256, pbkdf2_hmac
from Cryptodome.Cipher import AES

def hmac_sha1(key, msg):
    return hmac.new(key, msg, sha1).digest()

def derive_keys(key):
    h = sha256()
    h.update(key)
    h.update('cipher'.encode('utf-8'))
    cipher_key = h.digest()
    h = sha256()
    h.update(key)
    h.update('mac'.encode('utf-8'))
    mac_key = h.digest()
    return (cipher_key, mac_key)

def derive_keys_kdf(key, salt):
    master = pbkdf2_hmac('sha256', key, salt, PBKDF2_ITERS, dklen=64)
    return (master[:32], master[32:])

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
        salt = urandom(SALT_SIZE)
        (cipher_key, mac_key) = derive_keys_kdf(self.key, salt)
        iv = urandom(BLOCK_SIZE)
        aes = AES.new(cipher_key, self.mode, iv)
        ciphertext = aes.encrypt(self.text)
        mac = hmac_sha1(mac_key, salt + iv + ciphertext)
        return base64.b64encode(MAGIC + salt + iv + ciphertext + mac)

    def decrypt(self):
        try:
            blob = base64.b64decode(self.text)
        except Exception:
            try:
                padding = len(self.text) % 4
                if padding == 1:
                    return ''
                elif padding == 2:
                    self.text += b'=='
                elif padding == 3:
                    self.text += b'='
                blob = base64.b64decode(self.text)
            except TypeError:
                return None
        if blob.startswith(MAGIC):
            body = blob[len(MAGIC):]
            salt = body[:SALT_SIZE]
            rest = body[SALT_SIZE:]
            iv = rest[:BLOCK_SIZE]
            ciphertext = rest[BLOCK_SIZE:-MAC_SIZE]
            mac = rest[-MAC_SIZE:]
            (cipher_key, mac_key) = derive_keys_kdf(self.key, salt)
            expected_mac = hmac_sha1(mac_key, salt + iv + ciphertext)
        else:
            iv = blob[:BLOCK_SIZE]
            ciphertext = blob[BLOCK_SIZE:-MAC_SIZE]
            mac = blob[-MAC_SIZE:]
            (cipher_key, mac_key) = derive_keys(self.key)
            expected_mac = hmac_sha1(mac_key, iv + ciphertext)
        if not hmac.compare_digest(mac, expected_mac):
            return None
        aes = AES.new(cipher_key, self.mode, iv)
        return aes.decrypt(ciphertext)

if __name__ == "__main__":
    print("\nUFONet Crypter (AES256-CFB + HMAC-SHA1, PBKDF2 key)\n")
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
