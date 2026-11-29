#!/usr/bin/env python3
"""First-run setup page, 2FA enrollment, --gui-no-auth open mode, a token gate
without users, and the POST-body request reader. Sandboxed: no network beyond a
fake socket, no GUI server, no root."""
import sys, os, re, hashlib, tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from core.webguiauth import GuiAuth, SESSION_COOKIE, PasswordStore

err = []


def mine(challenge, bits=16):
    n = 0
    while True:
        d = hashlib.sha256(("%s:%s" % (challenge, n)).encode()).digest()
        lead = 0
        for byte in d:
            if byte == 0:
                lead += 8
                continue
            lead += 8 - byte.bit_length()
            break
        if lead >= bits:
            return n
        n += 1


def fields(page):
    ch = re.search(r'name="challenge" value="([0-9a-f]+)"', page).group(1)
    powc = re.search(r'name="pow" value="([0-9a-f]+)"', page).group(1)
    exp = re.search(r'var EXPECT = "([0-9a-f]+)";', page).group(1)
    return ch, powc, exp


def post(body):
    return ("POST / HTTP/1.0\r\nContent-Type: application/x-www-form-urlencoded\r\n"
            "Content-Length: %d\r\n\r\n%s" % (len(body), body)).encode()


with tempfile.TemporaryDirectory() as tmp:
    users = os.path.join(tmp, "gui_users.json")

    # --- 1) first run: no users -> setup_mode, setup page served -------------
    auth = GuiAuth(users_file=users)
    if not auth.setup_mode or auth.password_mode:
        err.append("a fresh users file should be setup_mode, not password_mode")
    page = auth.handle(b"GET / HTTP/1.0\r\n\r\n", "10.0.0.5")
    if page is None or "first-run setup" not in page or "new_user" not in page:
        err.append("the setup page was not served on first run")

    # --- 2) setup submit (POST body) creates the admin and auto-logs-in ------
    ch, powc, exp = fields(page)
    body = ("setup=1&challenge=%s&captcha=%s&pow=%s&pow_nonce=%d"
            "&new_user=admin&new_pass=sup3rsecret&new_pass2=sup3rsecret&enable_totp=" %
            (ch, exp, powc, mine(powc)))
    resp = auth.handle(post(body), "10.0.0.5")
    if not resp or "302" not in resp.split("\r\n", 1)[0]:
        err.append("setup submit did not sign the new admin in: %r" % (resp or "")[:80])
    elif SESSION_COOKIE + "=" not in resp:
        err.append("setup did not mint a session cookie")
    else:
        sid = resp.split(SESSION_COOKIE + "=", 1)[1].split(";", 1)[0]
        if auth.sessions.valid(sid, "10.0.0.5") != "admin":
            err.append("the auto-login session is not valid")
    # the user now exists on disk; a fresh gate over the same file is password_mode
    auth2 = GuiAuth(users_file=users)
    if auth2.setup_mode or not auth2.password_mode:
        err.append("after setup the gate should be password_mode, not setup_mode")
    if not PasswordStore(users).verify("admin", "sup3rsecret"):
        err.append("the created admin password does not verify")

    # --- 2b) setup with 2FA shows the enrollment secret and requires a login -
    a2b = GuiAuth(users_file=os.path.join(tmp, "u2b.json"))
    p = a2b.handle(b"GET / HTTP/1.0\r\n\r\n", "10.0.0.11")
    ch, powc, exp = fields(p)
    body = ("challenge=%s&captcha=%s&pow=%s&pow_nonce=%d"
            "&new_user=op&new_pass=longenough1&new_pass2=longenough1&enable_totp=1" %
            (ch, exp, powc, mine(powc)))
    r = a2b.handle(post(body), "10.0.0.11")
    if not r or "2FA enrolled" not in r or "secret" not in r.lower():
        err.append("2FA setup did not show the enrollment secret")
    if not a2b.users.has_totp("op"):
        err.append("2FA setup did not store a TOTP secret")
    if "Set-Cookie" in r:
        err.append("2FA setup auto-logged-in instead of requiring the first code")

    # --- 3) a short password is refused and no user is created --------------
    a3 = GuiAuth(users_file=os.path.join(tmp, "u3.json"))
    p = a3.handle(b"GET / HTTP/1.0\r\n\r\n", "10.0.0.6")
    ch, powc, exp = fields(p)
    body = ("challenge=%s&captcha=%s&pow=%s&pow_nonce=%d"
            "&new_user=x&new_pass=short&new_pass2=short" % (ch, exp, powc, mine(powc)))
    r = a3.handle(post(body), "10.0.0.6")
    if not r or "at least 8" not in r:
        err.append("a short password was not refused")
    if a3.password_mode:
        err.append("a refused setup still created a user")

    # --- 4) --gui-no-auth: fully open (handle passes every request) ---------
    a4 = GuiAuth(users_file=os.path.join(tmp, "u4.json"), no_auth=True)
    if a4.setup_mode:
        err.append("--gui-no-auth must disable setup_mode")
    if a4.handle(b"GET /cmd_list_army HTTP/1.0\r\n\r\n", "10.0.0.7") is not None:
        err.append("--gui-no-auth did not pass the request through")

    # --- 5) token but no users: 403 for unauth, pass for Bearer, no setup ----
    a5 = GuiAuth(users_file=os.path.join(tmp, "u5.json"), token="tok123")
    if a5.setup_mode:
        err.append("a token gate must not trigger first-run setup")
    d = a5.handle(b"GET / HTTP/1.0\r\n\r\n", "10.0.0.8")
    if not d or "403" not in d.split("\r\n", 1)[0]:
        err.append("token gate without users did not 403 an unauthenticated request")
    if a5.handle(b"GET / HTTP/1.0\r\nAuthorization: Bearer tok123\r\n\r\n", "10.0.0.8") is not None:
        err.append("token gate rejected a correct Bearer token")

    # --- 6) ClientThread._read_request assembles a chunked POST body --------
    from core.webgui import ClientThread

    class ChunkSocket:
        def __init__(self, chunks):
            self.chunks = list(chunks)
        def recv(self, n):
            return self.chunks.pop(0) if self.chunks else b""
        def send(self, p):
            pass
        def close(self):
            pass

    body = "a=1&b=two&c=three"
    raw = ("POST / HTTP/1.0\r\nContent-Length: %d\r\n\r\n%s" % (len(body), body)).encode()
    cut = raw.index(b"\r\n\r\n") + 6  # headers + 2 body bytes in the first chunk
    ct = ClientThread.__new__(ClientThread)  # skip __init__ (which builds Pages())
    ct.socket = ChunkSocket([raw[:cut], raw[cut:]])
    got = ct._read_request()
    if not got.endswith(body.encode()):
        err.append("_read_request did not assemble the full POST body: %r" % got[-24:])

print("gui_firstrun checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)
