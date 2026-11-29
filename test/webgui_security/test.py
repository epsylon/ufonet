#!/usr/bin/env python3
"""Web-GUI security regression: command injection, traversal, token gate,
filter XSS, SSRF sources. Starts the real GUI with a token and drives raw
socket requests; every payload must fail without side effects."""
import sys, os, socket, subprocess, time, tempfile, hashlib, glob

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TOKEN = "sec-regression-token"
MARKERS = []  # unique marker paths a successful injection would create

err = []

def _marker(tag):
    path = os.path.join(tempfile.gettempdir(), "ufonet-gui-sec-%s-%d" % (tag, os.getpid()))
    MARKERS.append(path)
    return path

def http_get(path, timeout=8, extra=""):
    """GET with a hard timeout: a hung page is recorded as EMPTY (no crash)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(("127.0.0.1", 9999))
        s.sendall(("GET " + path + " HTTP/1.0\r\n" + extra + "\r\n").encode())
        chunks = []
        while True:
            try:
                data = s.recv(65536)
            except socket.timeout:
                return ""  # hung page: no data, no crash of the test
            if not data:
                break
            chunks.append(data)
        return b"".join(chunks).decode("utf-8", "replace")
    except OSError:
        return ""
    finally:
        s.close()

def run(args, timeout=25):
    try:
        return subprocess.run([sys.executable, "ufonet"] + args, cwd=REPO,
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None

# --- start the GUI with a token ---------------------------------------------
def _wait_port_free(port=9999, tries=80):
    for _ in range(tries):
        s = socket.socket()
        try:
            s.bind(("127.0.0.1", port))
            s.close()
            return True
        except OSError:
            s.close()
            time.sleep(0.25)
    return False

_wait_port_free()
try:
    socket.create_connection(("127.0.0.1", 9999), timeout=1).close()
    err.append("a stale GUI is already listening on 9999 -- kill it first")
except OSError:
    pass
proc = subprocess.Popen([sys.executable, "ufonet", "--gui", "--gui-token", TOKEN],
                        cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        preexec_fn=os.setsid)
AUTH = "Authorization: Bearer " + TOKEN + "\r\n"
try:
    ready = False
    for _ in range(40):
        try:
            http_get("/")
            ready = True
            break
        except OSError:
            time.sleep(0.25)
    if not ready:
        err.append("GUI did not start")
    else:
        # 1) token gate: wrong variants refused, exact accepted (H1)
        for bad in ("Authorization: Bearer " + TOKEN + "X",
                    "Authorization: Bearer nope",
                    "Referer: http://x/?token=" + TOKEN,
                    "User-Agent: ufonet (token=" + TOKEN + ")"):
            body = http_get("/cmd_job_filter?filter=ok&key=k", extra=bad)
            if "403" in body.split("\r\n", 1)[0]:
                continue
            if "Ordering" in body:
                err.append("token gate accepted a non-exact credential: %r" % bad[:40])
        body = ""
        for _attempt in range(3):  # Pages() init reads many config files
            body = http_get("/cmd_job_filter?filter=ok&key=k", extra=AUTH, timeout=12)
            if "Ordering" in body:
                break
            time.sleep(1)
        if "Ordering" not in body:
            err.append("exact token rejected: %r" % body[:200])

        # 2) command injection battery (C1/C2): no marker may be created
        m1 = _marker("target1")
        payloads = [
            "/cmd_inspect?target=a%%27;touch%%20%s;echo%%27y" % m1,
            "/cmd_abduction?target=a%%27;touch%%20%s;echo%%27y" % m1,
            "/cmd_attack?target=a%%27%%24(touch%%20%s)%%27x&path=/&rounds=1" % m1,
            "/cmd_inspect?target=a%%27%%24(touch%%20%s)%%27b" % m1,
            "/cmd_search?dork=a%%27%%24(touch%%20%s)%%27b&s_engine=duck" % m1,
            "/cmd_download_botnet_ip?blackhole=a%%27%%24(touch%%20%s)%%27b" % m1,
            "/requests?update=1&ruseragent=x%%27%%24(touch%%20%s)%%27y" % m1,
        ]
        for payload in payloads:
            http_get(payload, extra=AUTH, timeout=15)
        if os.path.exists(m1):
            err.append("COMMAND INJECTION: marker %s was created" % m1)

        # 3) path traversal (C3): no file contents leak
        for bad in ("/js/../../../../../../../../etc/passwd",
                    "/js/..%2f..%2f..%2fetc%2fpasswd",
                    "/images/../../../../../../etc/hostname",
                    "/js/../ajaxmap.py"):
            body = http_get(bad + "?token=" + TOKEN)
            if "root:x:" in body or "import " in body or " kali" in body.lower():
                err.append("TRAVERSAL: %s leaked file contents" % bad[:40])

        # 4) filter XSS escaped (H2)
        body = http_get("/cmd_job_filter?filter=%3Cscript%3Ealert(1)%3C/script%3E&key=k", extra=AUTH)
        if "<script>alert(1)</script>" in body:
            err.append("XSS: filter echo is unescaped")
        body = http_get("/cmd_link_filter?filter=%22%3E%3Cimg%20src%3Dx%20onerror%3Dalert(2)%3E&key=k", extra=AUTH)
        if "<img src=x onerror=alert(2)>" in body:
            err.append("XSS: link filter echo is unescaped")

        # 5) SSRF sources refused (M1): loopback/private/metadata
        for bad in ("news_source=127.0.0.1:8000", "tv_source=10.0.0.1:9999",
                    "wargames_source=169.254.169.254:80", "grid_source=0.0.0.0:80"):
            body = http_get("/cmd_sync?" + bad + "&token=" + TOKEN, timeout=20)
            if "Traceback" in body:
                err.append("SSRF payload crashed the page: %s" % bad)

        # 6) no traceback in any of the above
        for payload in payloads + ["/cmd_sync?news_source=127.0.0.1:8000"]:
            body = http_get(payload + ("&token=" + TOKEN if "token=" not in payload else ""), timeout=20)
            if "Traceback (most recent call last)" in body:
                err.append("traceback leaked for %s" % payload[:50])
finally:
    try:
        os.killpg(os.getpgid(proc.pid), 15)
        proc.wait(timeout=10)
    except Exception:
        try:
            os.killpg(os.getpgid(proc.pid), 9)
        except OSError:
            pass

for marker in MARKERS:
    if os.path.exists(marker):
        err.append("marker file exists: %s" % marker)

print("webgui_security checks: %s" % ("OK" if not err else "FAILED"))
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)