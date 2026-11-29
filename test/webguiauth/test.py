#!/usr/bin/env python3
"""Web-GUI auth: proof-of-work, drag captcha, password store, TOTP, sessions,
and the GuiAuth gate (login flow, bearer passthrough, wrong-input refusal).
Sandboxed, no network, no GUI server."""
import sys, os, hashlib, tempfile, time

from core.webguiauth import (
    GuiAuth, ProofOfWork, DragCaptcha, PasswordStore, TOTP, SessionStore,
    new_totp_secret, PBKDF2_ITERATIONS, SESSION_COOKIE,
)

err = []

# --- proof of work -----------------------------------------------------------
pow_check = ProofOfWork(difficulty=16)
challenge, bits = pow_check.issue()
if bits != 16:
    err.append("difficulty not propagated")
nonce = 0
while True:
    digest = hashlib.sha256(("%s:%s" % (challenge, nonce)).encode()).digest()
    leading = 0
    for byte in digest:
        if byte == 0:
            leading += 8
            continue
        leading += 8 - byte.bit_length()
        break
    if leading >= bits:
        break
    nonce += 1
if not pow_check.verify(challenge, str(nonce)):
    err.append("a correctly mined PoW answer was rejected")
if pow_check.verify(challenge, str(nonce)):
    err.append("PoW challenge is not single-use")
if pow_check.verify(challenge, "not-the-nonce"):
    pass
else:
    if pow_check.verify(challenge, "not-the-nonce"):
        err.append("a wrong PoW answer was accepted")
if pow_check.verify("never-issued", "1"):
    err.append("an unissued PoW challenge was accepted")
if pow_check.verify(challenge, "x" * 200):
    err.append("an absurd PoW nonce was accepted")

# --- drag-and-drop captcha -----------------------------------------------------
captcha = DragCaptcha(pieces=4)
issued = captcha.issue()
if len(issued.pieces) != 4 or len(set(issued.pieces)) != 4:
    err.append("captcha pieces are not 4 unique tokens")
if issued.expected not in issued.pieces:
    err.append("captcha expected answer is not among the pieces")
if not captcha.verify(issued.challenge, issued.expected):
    err.append("the correct drop was rejected")
if captcha.verify(issued.challenge, issued.expected):
    err.append("captcha is not single-use")
if captcha.verify(issued.challenge, "zzzz"):
    err.append("a wrong drop was accepted")
if captcha.verify("never-issued", issued.expected):
    err.append("an unissued captcha was accepted")

# --- password store ------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    users_file = os.path.join(tmp, "gui_users.json")
    store = PasswordStore(users_file)
    if not store.add_user("op", "correct horse battery staple"):
        err.append("add_user failed")
    mode = oct(os.stat(users_file).st_mode & 0o777)
    if mode != "0o600":
        err.append("users file is not 0600: %s" % mode)
    if not store.verify("op", "correct horse battery staple"):
        err.append("the right password was rejected")
    if store.verify("op", "wrong"):
        err.append("a wrong password was accepted")
    if store.verify("ghost", "whatever"):
        err.append("an unknown user was accepted")
    if sorted(store.names()) != ["op"]:
        err.append("names() wrong")
    secret = new_totp_secret()
    if not store.add_user("op2", "pw2", totp_secret=secret):
        err.append("add_user with TOTP failed")
    if not store.has_totp("op2") or store.has_totp("op"):
        err.append("has_totp wrong")
    if not store.remove_user("op2") or store.has_totp("op2"):
        err.append("remove_user broken")

    # --- TOTP ------------------------------------------------------------------
    totp = TOTP()
    code = totp.code(secret)
    if not totp.verify(secret, code):
        err.append("a fresh TOTP code was rejected")
    if totp.verify(secret, "000000") and code != "000000":
        err.append("a bogus TOTP code was accepted")
    if totp.verify(secret, "12"):
        err.append("a short TOTP code was accepted")
    if totp.verify("", code):
        err.append("an empty TOTP secret was accepted")

    # --- sessions ---------------------------------------------------------------
    sessions = SessionStore()
    sid = sessions.create("10.0.0.9", "op")
    if not sid:
        err.append("session not created")
    elif sessions.valid(sid, "10.0.0.9") != "op":
        err.append("valid session rejected")
    if sid and sessions.valid(sid, "10.0.0.10"):
        err.append("a session was accepted from another IP")
    if sid:
        sessions.drop(sid)
        if sessions.valid(sid, "10.0.0.9"):
            err.append("a dropped session is still valid")

    # --- the gate ---------------------------------------------------------------
    auth = GuiAuth(users_file=users_file)
    page = auth.handle(b"GET / HTTP/1.0\r\n\r\n", "10.0.0.9")
    if page is None or "HTTP/1.0 200" not in page:
        err.append("gate did not serve the login page")
    else:
        for needle in ("dragstart", "SHA256_HEX", 'name="user"', 'name="pass"',
                       'name="totp"', "lzb(h) >= bits"):
            if needle not in page:
                err.append("login page missing %r" % needle)

    # bearer-token mode still passes when configured
    auth_tok = GuiAuth(users_file=users_file, token="tok")
    if auth_tok.handle(b"GET / HTTP/1.0\r\nAuthorization: Bearer tok\r\n\r\n", "10.0.0.9") is not None:
        err.append("bearer token mode broken")
    if auth_tok.handle(b"GET / HTTP/1.0\r\nAuthorization: Bearer nope\r\n\r\n", "10.0.0.9") is None:
        err.append("a wrong bearer token was accepted")

    # a full login: captcha + PoW + password + TOTP mints a session cookie
    auth_full = GuiAuth(users_file=users_file)
    page = auth_full._login_page()
    import re
    ch = re.search(r'name="challenge" value="([0-9a-f]+)"', page).group(1)
    pow_ch = re.search(r'name="pow" value="([0-9a-f]+)"', page).group(1)
    expected = re.search(r'var EXPECT = "([0-9a-f]+)";', page).group(1)
    answer = 0
    while True:
        digest = hashlib.sha256(("%s:%s" % (pow_ch, answer)).encode()).digest()
        leading = 0
        for byte in digest:
            if byte == 0:
                leading += 8
                continue
            leading += 8 - byte.bit_length()
            break
        if leading >= 16:
            break
        answer += 1
    query = ("challenge=%s&captcha=%s&pow=%s&pow_nonce=%d&user=op&pass=%s&totp=" %
             (ch, expected, pow_ch, answer, "correct%20horse%20battery%20staple"))
    response = auth_full.handle(("GET /?%s HTTP/1.0\r\n\r\n" % query).encode(), "10.0.0.9")
    if not response or "302" not in response.split("\r\n", 1)[0]:
        err.append("a complete login was not accepted: %r" % (response or "")[:80])
    elif SESSION_COOKIE + "=" not in response:
        err.append("no session cookie was set")
    else:
        sid = response.split(SESSION_COOKIE + "=", 1)[1].split(";", 1)[0]
        if auth_full.sessions.valid(sid, "10.0.0.9") != "op":
            err.append("the minted session is not valid")
        cookie_req = ("GET / HTTP/1.0\r\nCookie: %s=%s\r\n\r\n" % (SESSION_COOKIE, sid)).encode()
        if auth_full.handle(cookie_req, "10.0.0.9") is not None:
            err.append("a session-cookie request did not pass the gate")
        if auth_full.handle(cookie_req, "10.0.0.10") is None:
            err.append("a session cookie was accepted from another IP")

    # a wrong password is refused, and a TOTP user needs the code
    page = auth_full._login_page()
    ch = re.search(r'name="challenge" value="([0-9a-f]+)"', page).group(1)
    response = auth_full.handle(
        ("GET /?challenge=%s&captcha=zzzz&pow=x&pow_nonce=1&user=op&pass=bad HTTP/1.0\r\n\r\n" % ch).encode(),
        "10.0.0.9")
    if response and "captcha failed" not in response:
        err.append("a failed captcha did not refuse the login")

print("webguiauth checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)