"""Web-GUI authentication for UFONet: drag-and-drop captcha, proof-of-work,
user passwords and optional TOTP two-factor.

The UFONet web interface can execute commands from a request
(``Pages.get`` -> ``res["run"]`` -> ``subprocess.Popen(..., shell=True)``), so
over I2P/Tor an unauthenticated GUI is an open attack console. The token gate
(``--gui-token``) protects API-style use; this module protects *interactive*
use with something a human can actually do:

1. **Proof-of-work first**: a flooder pays CPU per attempt, a browser pays it
   once. The challenge is a random hex string and the answer a nonce whose
   sha256 digest has ``difficulty`` leading zero bits.
2. **Drag-and-drop captcha**: the login page shows draggable pieces; exactly
   one is the piece the server issued for that challenge, and only the correct
   drop is accepted. No OCR to break, no external service.
3. **Password** (``--gui-users``): PBKDF2-HMAC-SHA256, 200k iterations, a
   per-user random salt, stored in a JSON file created with mode 0600.
4. **TOTP second factor** (optional per user, RFC 6238, stdlib only): the
   secret is shown once at enrollment for any authenticator app.

A successful login mints a server-side session (random 256-bit id, HttpOnly
cookie, 30-minute TTL, bounded store, per-address session cap).

Everything degrades safely: with no users file and no token the GUI behaves
exactly as before (open, with the startup warning), and the bearer-token path
keeps working for scripted use.

Python 3 standard library only -- no new dependencies, by design.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import struct
import time
from dataclasses import dataclass

LOG = logging.getLogger("ufonet.webguiauth")

# --- tunables ---------------------------------------------------------------
PBKDF2_ITERATIONS = 200_000
POW_DIFFICULTY = 16          # leading zero bits; ~65k sha256s in a browser
POW_TTL = 120.0              # seconds a challenge stays valid
CAPTCHA_TTL = 120.0
SESSION_TTL = 30 * 60.0
MAX_SESSIONS = 64
MAX_SESSIONS_PER_IP = 4
MAX_USERS = 16
SESSION_COOKIE = "ufo_session"
CHALLENGE_COOKIE = "ufo_challenge"


# --- small helpers ----------------------------------------------------------
def _b32secret(num_bytes: int = 20) -> str:
    """A base32 TOTP secret (the format authenticator apps expect)."""
    import base64

    return base64.b32encode(secrets.token_bytes(num_bytes)).decode("ascii").rstrip("=")


def _hash_password(password: str, salt: bytes, iterations: int = PBKDF2_ITERATIONS) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def _b32decode(secret: str) -> bytes:
    import base64

    pad = "=" * ((8 - len(secret) % 8) % 8)
    return base64.b32decode(secret.upper() + pad)


# --- proof of work ----------------------------------------------------------
class ProofOfWork:
    """Hashcash-style challenge: sha256(challenge + ':' + nonce) leading zeros."""

    def __init__(self, difficulty: int = POW_DIFFICULTY, ttl: float = POW_TTL) -> None:
        self.difficulty = difficulty
        self.ttl = ttl
        self._issued: dict[str, tuple[float, int]] = {}
        self._lock_free = True  # the GUI serves one thread per connection

    def issue(self) -> tuple[str, int]:
        challenge = secrets.token_hex(16)
        self._issued[challenge] = (time.monotonic(), self.difficulty)
        self._expire()
        return challenge, self.difficulty

    def verify(self, challenge: str, nonce: str) -> bool:
        entry = self._issued.pop(challenge, None)  # single use
        if entry is None:
            return False
        issued_at, difficulty = entry
        if time.monotonic() - issued_at > self.ttl:
            return False
        if not nonce or len(nonce) > 64 or not nonce.isalnum():
            return False
        digest = hashlib.sha256(("%s:%s" % (challenge, nonce)).encode("ascii")).digest()
        return _leading_zero_bits(digest) >= difficulty

    def _expire(self) -> None:
        now = time.monotonic()
        for key in [k for k, (ts, _) in self._issued.items() if now - ts > self.ttl]:
            self._issued.pop(key, None)


def _leading_zero_bits(digest: bytes) -> int:
    bits = 0
    for byte in digest:
        if byte == 0:
            bits += 8
            continue
        bits += 8 - byte.bit_length()
        break
    return bits


# --- drag-and-drop captcha --------------------------------------------------
@dataclass(frozen=True)
class CaptchaChallenge:
    challenge: str
    pieces: tuple[str, ...]
    expected: str


class DragCaptcha:
    """Issue a draggable set where exactly one piece is the answer.

    The pieces are opaque tokens rendered as draggable boxes; the answer is
    the one the server issued. Only a correct drop (the posted piece id) is
    accepted, and every challenge is single-use.
    """

    def __init__(self, pieces: int = 4, ttl: float = CAPTCHA_TTL) -> None:
        self.pieces = pieces
        self.ttl = ttl
        self._issued: dict[str, tuple[float, str]] = {}

    def _expire(self) -> None:
        now = time.monotonic()
        for key in [k for k, (ts, _) in self._issued.items() if now - ts > self.ttl]:
            self._issued.pop(key, None)

    def issue(self) -> CaptchaChallenge:
        tokens = [secrets.token_hex(4) for _ in range(self.pieces)]
        expected = secrets.choice(tokens)
        challenge = secrets.token_hex(8)
        self._issued[challenge] = (time.monotonic(), expected)
        self._expire()
        return CaptchaChallenge(challenge=challenge, pieces=tuple(tokens), expected=expected)

    def verify(self, challenge: str, answer: str) -> bool:
        entry = self._issued.pop(challenge, None)  # single use
        if entry is None:
            return False
        issued_at, expected = entry
        if time.monotonic() - issued_at > self.ttl:
            return False
        return bool(answer) and hmac.compare_digest(answer, expected)


# --- password store ---------------------------------------------------------
class PasswordStore:
    """PBKDF2-HMAC-SHA256 user file (JSON, created 0600, never logged)."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._users: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                self._users = {str(k): v for k, v in data.items() if isinstance(v, dict)}
        except (OSError, ValueError):
            self._users = {}

    def _save(self) -> bool:
        try:
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self._users, handle, indent=2)
            return True
        except OSError as exc:
            LOG.warning("Could not write the users file (%s)", type(exc).__name__)
            return False

    def names(self) -> list[str]:
        return sorted(self._users)

    def add_user(self, name: str, password: str, totp_secret: str = "") -> bool:
        if not name or not password or len(self._users) >= MAX_USERS:
            return False
        salt = secrets.token_bytes(16)
        record = {
            "salt": salt.hex(),
            "hash": _hash_password(password, salt).hex(),
            "iterations": PBKDF2_ITERATIONS,
            "created": int(time.time()),
        }
        if totp_secret:
            record["totp"] = totp_secret
        self._users[name] = record
        return self._save()

    def remove_user(self, name: str) -> bool:
        if name not in self._users:
            return False
        del self._users[name]
        return self._save()

    def verify(self, name: str, password: str) -> bool:
        record = self._users.get(name)
        if not isinstance(record, dict) or not password:
            return False
        try:
            salt = bytes.fromhex(record.get("salt", ""))
            expected = bytes.fromhex(record.get("hash", ""))
            iterations = int(record.get("iterations", PBKDF2_ITERATIONS))
        except (TypeError, ValueError):
            return False
        if not salt or not expected:
            return False
        candidate = _hash_password(password, salt, iterations)
        return hmac.compare_digest(candidate, expected)

    def totp_secret(self, name: str) -> str:
        record = self._users.get(name)
        secret = record.get("totp", "") if isinstance(record, dict) else ""
        return secret if isinstance(secret, str) else ""

    def has_totp(self, name: str) -> bool:
        return bool(self.totp_secret(name))


# --- TOTP (RFC 6238, stdlib) -------------------------------------------------
class TOTP:
    """Time-based one-time codes; any authenticator app can enroll the secret."""

    def __init__(self, digits: int = 6, step: int = 30, window: int = 1) -> None:
        self.digits = digits
        self.step = step
        self.window = window

    def code(self, secret: str, at: float | None = None) -> str:
        counter = int((time.time() if at is None else at) // self.step)
        return self._hotp(secret, counter)

    def verify(self, secret: str, code: str, at: float | None = None) -> bool:
        if not secret or not code:
            return False
        code = code.strip().replace(" ", "")
        if not code.isdigit():
            return False
        now = time.time() if at is None else at
        for offset in range(-self.window, self.window + 1):
            if hmac.compare_digest(self._hotp(secret, int(now // self.step) + offset), code):
                return True
        return False

    def _hotp(self, secret: str, counter: int) -> str:
        try:
            key = _b32decode(secret)
        except Exception:
            return ""
        digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        truncated = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
        return str(truncated % (10 ** self.digits)).zfill(self.digits)


# --- sessions ----------------------------------------------------------------
class SessionStore:
    """Server-side sessions: random id -> record; bounded and expiring."""

    def __init__(self, ttl: float = SESSION_TTL, max_sessions: int = MAX_SESSIONS,
                 max_per_ip: int = MAX_SESSIONS_PER_IP) -> None:
        self.ttl = ttl
        self.max_sessions = max_sessions
        self.max_per_ip = max_per_ip
        self._sessions: dict[str, dict] = {}

    def _expire(self) -> None:
        now = time.monotonic()
        for key in [k for k, v in self._sessions.items() if now - v["created"] > self.ttl]:
            self._sessions.pop(key, None)

    def create(self, ip: str, user: str) -> str:
        self._expire()
        per_ip = sum(1 for v in self._sessions.values() if v["ip"] == ip)
        if per_ip >= self.max_per_ip or len(self._sessions) >= self.max_sessions:
            return ""
        sid = secrets.token_hex(32)
        self._sessions[sid] = {"ip": ip, "user": user, "created": time.monotonic()}
        return sid

    def valid(self, sid: str, ip: str) -> str | None:
        record = self._sessions.get(sid)
        if not record:
            return None
        if time.monotonic() - record["created"] > self.ttl or record["ip"] != ip:
            self._sessions.pop(sid, None)
            return None
        return record["user"]

    def drop(self, sid: str) -> None:
        self._sessions.pop(sid, None)


# --- the gate ----------------------------------------------------------------
LOGIN_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>UFONet :: login</title>
<style>
 :root{--bg:#0a0e0a;--panel:#0c120c;--fg:#8ef58e;--dim:#4f7f4f;--line:#1d3b1d;--accent:#39ff14;--err:#ff6b6b}
 *{box-sizing:border-box}
 body{background:var(--bg);color:var(--fg);font:14px/1.55 ui-monospace,Menlo,Consolas,monospace;margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px}
 .box{border:1px solid var(--line);border-radius:10px;background:var(--panel);padding:26px 28px;width:min(430px,94vw);box-shadow:0 18px 60px rgba(0,0,0,.6)}
 h1{font-size:18px;margin:0 0 2px;letter-spacing:.5px;font-weight:700}
 h1 .ufo{color:var(--accent)}
 .sub{color:var(--dim);font-size:12px;margin:0 0 16px}
 label{display:block;color:var(--dim);font-size:11px;margin:12px 0 4px;text-transform:uppercase;letter-spacing:.6px}
 input[type=text],input[type=password]{width:100%;background:#050805;color:var(--fg);border:1px solid var(--line);border-radius:6px;font:14px monospace;padding:9px 10px}
 input:focus{outline:none;border-color:var(--accent)}
 button{width:100%;margin-top:18px;background:var(--accent);color:#031003;border:0;border-radius:6px;font:700 14px monospace;padding:11px;cursor:pointer;letter-spacing:.5px}
 .piece{display:inline-block;border:1px solid var(--line);border-radius:6px;padding:10px 14px;margin:4px 6px 4px 0;cursor:grab;user-select:none;font-size:20px;background:#081008}
 .piece.glow{border-color:var(--accent);color:var(--accent);box-shadow:0 0 10px rgba(57,255,20,.55)}
 #drop{border:2px dashed var(--line);border-radius:8px;padding:20px;margin:10px 0;text-align:center;color:var(--dim)}
 #drop.ok{border-color:var(--accent);color:var(--accent)}
 #pow{font-size:12px;color:var(--dim);margin-top:12px}
 .err{color:var(--err);border:1px solid var(--err);border-radius:6px;padding:8px 10px;margin:0 0 14px;font-size:13px}
 .chk{display:flex;align-items:center;gap:8px;margin-top:12px}
 .chk input{width:auto}
 .chk label{margin:0;text-transform:none;letter-spacing:0;color:var(--fg)}
 .secret{word-break:break-all;color:var(--accent);border:1px solid var(--line);border-radius:6px;padding:10px;margin:10px 0;font-size:13px}
 a{color:var(--accent)}
</style></head><body>
<div class="box">
 <h1><span class="ufo">UFO</span>Net web interface</h1>
 <p class="sub">sign in to the control panel</p>
 @@error@@
 <form method="post" action="/" onsubmit="return finalize()">
  <input type="hidden" name="challenge" value="@@challenge@@">
  <input type="hidden" name="pow" value="@@pow_challenge@@">
  <input type="hidden" name="pow_bits" value="@@pow_bits@@">
  <input type="hidden" name="captcha" id="captcha" value="">
  <input type="hidden" name="pow_nonce" id="pow_nonce" value="">
  <label>drag the glowing piece into the box</label>
  <div id="pieces">@@pieces@@</div>
  <div id="drop">drop here</div>
  <!--LOGIN_FIELDS-->
  <label>user</label><input type="text" name="user" autocomplete="username">
  <label>password</label><input type="password" name="pass" autocomplete="current-password">
  <label>2FA code (if enabled)</label><input type="text" name="totp" inputmode="numeric" autocomplete="one-time-code">
  <button type="submit" id="go">sign in</button>
  <!--/LOGIN_FIELDS-->
  <div id="pow">proof-of-work @@pow_bits@@ bits: <span id="powstate">waiting for drop</span></div>
 </form>
</div>
<script>
var EXPECT = "@@expected@@";
function drag(ev) { ev.dataTransfer.setData("text", ev.target.id); }
function allow(ev) { ev.preventDefault(); }
function drop(ev) {
  ev.preventDefault();
  var id = ev.dataTransfer.getData("text");
  if (id !== EXPECT) { document.getElementById("drop").textContent = "wrong piece"; return; }
  document.getElementById("captcha").value = id;
  var box = document.getElementById("drop");
  box.textContent = "captcha solved"; box.classList.add("ok");
  mine();
}
function mine() {
  var challenge = document.getElementsByName("pow")[0].value;
  var bits = parseInt(document.getElementsByName("pow_bits")[0].value, 10);
  var nonce = 0, t0 = Date.now();
  function lzb(hex) {  // leading zero bits, same rule the server verifies with
    var bits = 0;
    for (var i = 0; i < hex.length / 2; i++) {
      var b = parseInt(hex.substr(i * 2, 2), 16);
      if (b === 0) { bits += 8; continue; }
      return bits + (8 - b.toString(2).length);
    }
    return bits;
  }
  (function step() {
    for (var i = 0; i < 2000; i++) {
      var h = SHA256_HEX(challenge + ":" + nonce);
      if (lzb(h) >= bits) {
        document.getElementById("pow_nonce").value = String(nonce);
        document.getElementById("powstate").textContent =
          "proof-of-work solved in " + ((Date.now() - t0) / 1000).toFixed(1) + "s";
        return;
      }
      nonce++;
    }
    document.getElementById("powstate").textContent = "mining... nonce " + nonce;
    setTimeout(step, 0);
  })();
}
function SHA256_HEX(msg) {
  var K = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
           0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
           0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
           0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
           0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
           0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
           0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
           0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  var H = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  function r(x, n) { return (x >>> n) | (x << (32 - n)); }
  var bytes = [];
  for (var i = 0; i < msg.length; i++) bytes.push(msg.charCodeAt(i) & 0xff);
  var bits = bytes.length * 8;
  bytes.push(0x80);
  while (bytes.length % 64 !== 56) bytes.push(0);
  var hi = Math.floor(bits / 0x100000000), lo = bits >>> 0;
  for (var i = 3; i >= 0; i--) bytes.push((hi >>> (i * 8)) & 0xff);
  for (var i = 3; i >= 0; i--) bytes.push((lo >>> (i * 8)) & 0xff);
  var w = new Array(64), v = new Array(64);
  for (var b = 0; b < bytes.length; b += 64) {
    for (var i = 0; i < 16; i++)
      w[i] = (bytes[b+4*i]<<24)|(bytes[b+4*i+1]<<16)|(bytes[b+4*i+2]<<8)|bytes[b+4*i+3];
    for (var i = 16; i < 64; i++) {
      var s0 = r(w[i-15],7) ^ r(w[i-15],18) ^ (w[i-15] >>> 3);
      var s1 = r(w[i-2],17) ^ r(w[i-2],19) ^ (w[i-2] >>> 10);
      w[i] = (w[i-16] + s0 + w[i-7] + s1) | 0;
    }
    var a=H[0],bb=H[1],c=H[2],d=H[3],e=H[4],f=H[5],g=H[6],h=H[7];
    for (var i = 0; i < 64; i++) {
      var S1 = r(e,6) ^ r(e,11) ^ r(e,25);
      var ch = (e & f) ^ (~e & g);
      var t1 = (h + S1 + ch + K[i] + w[i]) | 0;
      var S0 = r(a,2) ^ r(a,13) ^ r(a,22);
      var maj = (a & bb) ^ (a & c) ^ (bb & c);
      var t2 = (S0 + maj) | 0;
      h=g; g=f; f=e; e=(d + t1)|0; d=c; c=bb; bb=a; a=(t1 + t2)|0;
    }
    H[0]=(H[0]+a)|0; H[1]=(H[1]+bb)|0; H[2]=(H[2]+c)|0; H[3]=(H[3]+d)|0;
    H[4]=(H[4]+e)|0; H[5]=(H[5]+f)|0; H[6]=(H[6]+g)|0; H[7]=(H[7]+h)|0;
  }
  var out = "";
  for (var i = 0; i < 8; i++)
    for (var j = 28; j >= 0; j -= 4)
      out += ((H[i] >>> j) & 0xf).toString(16);
  return out;
}
</script>
<script>
function finalize() {
  if (!document.getElementById("captcha").value) {
    document.getElementById("drop").textContent = "drag the glowing piece first"; return false;
  }
  if (!document.getElementById("pow_nonce").value) {
    document.getElementById("powstate").textContent = "still mining -- wait a moment"; return false;
  }
  return true;
}
window.addEventListener("DOMContentLoaded", function() {
  document.querySelectorAll(".piece").forEach(function(p) {
    if (p.id === EXPECT) p.classList.add("glow");
    p.addEventListener("dragstart", drag);
  });
  document.getElementById("drop").addEventListener("dragover", allow);
  document.getElementById("drop").addEventListener("drop", drop);
});
</script>
</body></html>
"""


# The first-run setup page reuses the login page's CSS + proof-of-work/captcha
# JS verbatim (derived by substitution) so there is exactly one copy to audit.
_LOGIN_FIELDS = """  <label>user</label><input type="text" name="user" autocomplete="username">
  <label>password</label><input type="password" name="pass" autocomplete="current-password">
  <label>2FA code (if enabled)</label><input type="text" name="totp" inputmode="numeric" autocomplete="one-time-code">
  <button type="submit" id="go">sign in</button>"""

_SETUP_FIELDS = """  <input type="hidden" name="setup" value="1">
  <label>new username</label><input type="text" name="new_user" autocomplete="username">
  <label>password (min 8 chars)</label><input type="password" name="new_pass" autocomplete="new-password">
  <label>confirm password</label><input type="password" name="new_pass2" autocomplete="new-password">
  <div class="chk"><input type="checkbox" name="enable_totp" id="enable_totp" value="1"><label for="enable_totp">enable 2FA (TOTP)</label></div>
  <button type="submit" id="go">create account</button>"""

SETUP_TEMPLATE = (
    LOGIN_TEMPLATE
    .replace("UFONet :: login", "UFONet :: first-run setup")
    .replace('<h1><span class="ufo">UFO</span>Net web interface</h1>',
             '<h1><span class="ufo">UFO</span>Net first-run setup</h1>')
    .replace("sign in to the control panel",
             "no account exists yet -- create the admin account for this panel")
    .replace(_LOGIN_FIELDS, _SETUP_FIELDS)
)

# Shown once after a user enables TOTP at setup: the secret to enroll, then login.
_TOTP_DONE_TEMPLATE = (
    (LOGIN_TEMPLATE.split("<body>", 1)[0] + "<body>")
    .replace("UFONet :: login", "UFONet :: 2FA enrolled")
    + """
<div class="box">
 <h1><span class="ufo">UFO</span>Net 2FA enrolled</h1>
 <p class="sub">add this secret to your authenticator app, then sign in</p>
 <div class="secret">@@secret@@</div>
 <p class="sub">otpauth://totp/UFONet:@@user@@?secret=@@secret@@&amp;issuer=UFONet</p>
 <a href="/">continue to sign in &rarr;</a>
</div>
</body></html>"""
)


class GuiAuth:
    """Gate for the raw-socket GUI: PoW + captcha + password (+ optional TOTP).

    ``handle(req, ip)`` returns ``None`` when the request may proceed to the
    page handler, or a ready-to-send HTTP response string when it must not
    (login page, 403, 429). A valid session cookie, a correct bearer token
    (``--gui-token``), or a completed login all pass the gate.
    """

    def __init__(self, users_file: str = "", token: str = "", pow_difficulty: int = POW_DIFFICULTY,
                 no_auth: bool = False, allow_setup: bool = True) -> None:
        self.token = token or ""
        self.no_auth = bool(no_auth)
        self.allow_setup = bool(allow_setup)
        self.pow = ProofOfWork(difficulty=pow_difficulty)
        self.captcha = DragCaptcha()
        self.sessions = SessionStore()
        self.users = PasswordStore(users_file) if users_file else None
        self.totp = TOTP()

    # -- policy --------------------------------------------------------------
    @property
    def password_mode(self) -> bool:
        return bool(self.users and self.users.names())

    @property
    def setup_mode(self) -> bool:
        """First run: a users store exists but is empty, setup is allowed, and
        no other gate (token / --gui-no-auth) was chosen. This turns the old
        silent-open default into a forced 'create the first admin' page."""
        return bool(self.users is not None and not self.users.names()
                    and self.allow_setup and not self.no_auth and not self.token)

    # -- request handling ----------------------------------------------------
    def _cookies(self, req: bytes) -> dict:
        out = {}
        try:
            text = req.decode("latin-1", "replace")
        except Exception:
            return out
        for line in text.split("\r\n"):
            if line.lower().startswith("cookie:"):
                for part in line[7:].split(";"):
                    if "=" in part:
                        key, _, value = part.strip().partition("=")
                        out[key.strip()] = value.strip()
        return out

    def _token_ok(self, req: bytes) -> bool:
        """A configured token via ``Authorization: Bearer`` or ``?token=``,
        compared exactly and in constant time (not a substring over the raw
        request, which 'Bearer tokX' / 'Referer: ...token=tok' would satisfy)."""
        if not self.token:
            return False
        try:
            probe = req.decode("latin-1", "replace") if isinstance(req, bytes) else req
        except Exception:
            return False
        for line in probe.split("\r\n"):
            if line.lower().startswith("authorization:"):
                value = line.split(":", 1)[1].strip()
                if value[:7].lower() == "bearer ":
                    value = value[7:].strip()
                if value and hmac.compare_digest(value, self.token):
                    return True
        value = self._query(req).get("token", "")
        if value:
            from urllib.parse import unquote
            try:
                value = unquote(value)
            except Exception:
                pass
            if hmac.compare_digest(value, self.token):
                return True
        return False

    def _body(self, req: bytes) -> dict:
        """Form-urlencoded POST body. The login/setup forms POST, so the
        password never lands in the URL or the access log."""
        try:
            text = req.decode("latin-1", "replace") if isinstance(req, bytes) else req
        except Exception:
            return {}
        idx = text.find("\r\n\r\n")
        if idx < 0:
            return {}
        out = {}
        for pair in text[idx + 4:].split("&"):
            if "=" in pair:
                key, _, value = pair.partition("=")
                out[key.strip()] = value.strip()
        return out

    def _params(self, req: bytes) -> dict:
        """Submitted fields: POST body wins, query merged in so ``?token=`` and
        scripted GET callers keep working."""
        params = self._query(req)
        params.update(self._body(req))
        return params

    def _query(self, req: bytes) -> dict:
        try:
            text = req.decode("latin-1", "replace")
        except Exception:
            return {}
        first = text.split(" ", 2)
        if len(first) < 2 or "?" not in first[1]:
            return {}
        query = first[1].split("?", 1)[1]
        params = {}
        for pair in query.split("&"):
            if "=" in pair:
                key, _, value = pair.partition("=")
                params[key] = value
        return params

    def handle(self, req: bytes, ip: str):
        """None -> proceed; str -> send this response and close."""
        cookies = self._cookies(req)
        sid = cookies.get(SESSION_COOKIE, "")
        if sid and self.sessions.valid(sid, ip):
            return None
        if self.no_auth:
            # explicit --gui-no-auth: the legacy open console (with the warning)
            return None
        if self._token_ok(req):
            return None
        if self.password_mode:
            params = self._params(req)
            if "user" in params:
                return self._login_response(req, ip, params)
            return self._login_page()
        if self.setup_mode:
            params = self._params(req)
            if "new_user" in params:
                return self._setup_response(req, ip, params)
            return self._setup_page()
        if self.token:
            # a token was required but not presented: never reach a page that
            # can set res["run"] (a shell command)
            return self._deny_token()
        return None

    def _login_response(self, req: bytes, ip: str, params: dict) -> str:
        from urllib.parse import unquote_plus

        def get(key: str) -> str:
            return unquote_plus(params.get(key, "")).strip()

        if not self.captcha.verify(get("challenge"), get("captcha")):
            return self._login_page(error="captcha failed")
        if not self.pow.verify(get("pow"), get("pow_nonce")):
            return self._login_page(error="proof-of-work failed")
        user = get("user")
        if not self.users.verify(user, get("pass")):
            LOG.warning("Failed GUI login for %r from %s", user, ip)
            return self._login_page(error="bad user or password")
        if self.users.has_totp(user) and not self.totp.verify(self.users.totp_secret(user), get("totp")):
            return self._login_page(error="2FA code failed")
        sid = self.sessions.create(ip, user)
        if not sid:
            return self._login_page(error="too many sessions from your address")
        LOG.info("GUI login: %s from %s", user, ip)
        return (
            "HTTP/1.0 302 Found\r\n"
            "Set-Cookie: %s=%s; HttpOnly; Path=/; SameSite=Strict\r\n"
            "Location: /\r\nContent-Type: text/plain\r\n\r\n[AI] Signed in.\n"
            % (SESSION_COOKIE, sid)
        )

    def _render(self, template: str, error: str = "") -> str:
        captcha = self.captcha.issue()
        pow_challenge, bits = self.pow.issue()
        html = template
        html = html.replace("@@pieces@@", "".join(
            '<div class="piece" id="%s" draggable="true">%s</div>' % (p, chr(0x25C6 + i))
            for i, p in enumerate(captcha.pieces)
        ))
        html = html.replace("@@challenge@@", captcha.challenge)
        html = html.replace("@@pow_challenge@@", pow_challenge)
        html = html.replace("@@pow_bits@@", str(bits))
        html = html.replace("@@expected@@", captcha.expected)
        html = html.replace("@@error@@", ('<div class="err">%s</div>' % error) if error else "")
        return "HTTP/1.0 200 OK\r\nContent-Type: text/html\r\n\r\n" + html

    def _login_page(self, error: str = "") -> str:
        return self._render(LOGIN_TEMPLATE, error)

    def _setup_page(self, error: str = "") -> str:
        return self._render(SETUP_TEMPLATE, error)

    def _deny_token(self) -> str:
        return ("HTTP/1.0 403 Forbidden\r\nContent-Type: text/plain\r\n\r\n"
                "[AI] This UFONet web interface requires a valid --gui-token.\n")

    def _setup_response(self, req: bytes, ip: str, params: dict) -> str:
        """First-run submit: captcha + PoW, then create the first admin account."""
        import re as _re
        from urllib.parse import unquote_plus

        def get(key: str) -> str:
            return unquote_plus(params.get(key, "")).strip()

        if not self.captcha.verify(get("challenge"), get("captcha")):
            return self._setup_page(error="captcha failed")
        if not self.pow.verify(get("pow"), get("pow_nonce")):
            return self._setup_page(error="proof-of-work failed")
        user = get("new_user")
        pw = get("new_pass")
        pw2 = get("new_pass2")
        if not _re.match(r"^[A-Za-z0-9_.\-]{1,64}$", user):
            return self._setup_page(error="username: 1-64 of letters, digits, . _ -")
        if len(pw) < 8:
            return self._setup_page(error="password must be at least 8 characters")
        if pw != pw2:
            return self._setup_page(error="passwords do not match")
        totp_secret = new_totp_secret() if get("enable_totp") in ("1", "on", "true") else ""
        if not self.users.add_user(user, pw, totp_secret):
            return self._setup_page(error="could not create the account (users file not writable?)")
        LOG.info("GUI first-run account created: %r from %s", user, ip)
        if totp_secret:
            # show the secret to enroll; the first login then proves the code
            html = (_TOTP_DONE_TEMPLATE
                    .replace("@@secret@@", totp_secret)
                    .replace("@@user@@", user))
            return "HTTP/1.0 200 OK\r\nContent-Type: text/html\r\n\r\n" + html
        # no 2FA: sign the new admin straight in
        sid = self.sessions.create(ip, user)
        if not sid:
            return self._login_page(error="account created -- now sign in")
        return (
            "HTTP/1.0 302 Found\r\n"
            "Set-Cookie: %s=%s; HttpOnly; Path=/; SameSite=Strict\r\n"
            "Location: /\r\nContent-Type: text/plain\r\n\r\n[AI] Admin created. Signed in.\n"
            % (SESSION_COOKIE, sid)
        )


def new_totp_secret() -> str:
    """Enrollment helper: a base32 secret for any authenticator app."""
    return _b32secret()


__all__ = [
    "PBKDF2_ITERATIONS",
    "POW_DIFFICULTY",
    "ProofOfWork",
    "DragCaptcha",
    "PasswordStore",
    "TOTP",
    "SessionStore",
    "GuiAuth",
    "new_totp_secret",
]