#!/usr/bin/env python3
import contextlib, io, json, os, shutil, socket, sys, tempfile, threading, urllib.request

err = []
KEY = 'test-community-key'
os.environ['UFONET_COMMUNITY_KEY'] = KEY

tmp = tempfile.mkdtemp(prefix='ufonet-community-')
SERVER_Z = os.path.join(tmp, 'server-zombies.txt')
CLIENT_Z = os.path.join(tmp, 'client-zombies.txt')
SERVER_URL = 'https://server-node.example.org/redir?url='
CLIENT_URL = 'https://client-node.example.org/redir?url='
with open(SERVER_Z, 'w') as f:
    f.write(SERVER_URL + '\n')
with open(CLIENT_Z, 'w') as f:
    f.write(CLIENT_URL + '\n')

def read_lines(path):
    with open(path) as f:
        return [l.strip() for l in f if l.strip()]

def post_bytes(envelope):
    raw = json.dumps(envelope).encode()
    return (b"POST /community HTTP/1.0\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\n"
            b"Content-Length: " + str(len(raw)).encode() + b"\r\n\r\n" + raw)

with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    from core import _community
    from core.webgui import ClientThread, Pages
    from core.main import UFONet

    pages = Pages()
    pages.zombies_file = SERVER_Z

    res = pages.community(b"GET /community HTTP/1.0\r\nHost: 127.0.0.1\r\n\r\n")
    if res.get('code') != '200 OK' or res.get('ctype') != 'application/json':
        err.append('GET /community should answer 200 JSON, got %s' % res.get('code'))
    else:
        payload = _community.verify(KEY.encode(), json.loads(res['html']))
        if payload is None or SERVER_URL not in payload.get('zombies', []):
            err.append('GET /community envelope does not verify or misses server zombies')

    good = json.loads(_community.envelope(KEY.encode(), 'test-ship', [CLIENT_URL]))
    res = pages.community(post_bytes(good))
    if res.get('code') != '200 OK' or json.loads(res['html']).get('added') != 1:
        err.append('POST /community valid envelope should ingest 1, got %s' % res.get('code'))
    if CLIENT_URL not in read_lines(SERVER_Z):
        err.append('POST /community did not persist the incoming zombie')

    bad = json.loads(json.dumps(good))
    bad['sig'] = '0' * 64
    res = pages.community(post_bytes(bad))
    if res.get('code') != '400 Bad Request':
        err.append('POST /community tampered signature should 400, got %s' % res.get('code'))

    tcpsock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    tcpsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    tcpsock.bind(('127.0.0.1', 0))
    tcpsock.listen(4)
    port = tcpsock.getsockname()[1]
    stop = threading.Event()

    def serve():
        while not stop.is_set():
            try:
                clientsock, (ip, c_port) = tcpsock.accept()
            except OSError:
                break
            t = ClientThread(ip, c_port, clientsock, '127.0.0.1')
            t.pages.zombies_file = SERVER_Z
            t.start()

    srv = threading.Thread(target=serve, daemon=True)
    srv.start()

    app = UFONet()
    app.create_options(['--community', '--community-peers', 'http://127.0.0.1:%d/community' % port,
                        '--community-key', KEY, '--community-max', '50', '--force-yes'])
    app.zombies_file = CLIENT_Z
    app.user_agent = 'UFONet-community-test'

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        app.community_sync()
    out = buf.getvalue()

    if 'Pushed ->' not in out:
        err.append('community_sync did not push: %s' % out)
    if 'Pulled' not in out or 'new merged' not in out:
        err.append('community_sync did not pull/merge: %s' % out)
    if CLIENT_URL not in read_lines(SERVER_Z):
        err.append('server did not ingest the pushed zombie')
    if SERVER_URL not in read_lines(CLIENT_Z):
        err.append('client did not merge the pulled zombie')

    big = ['https://big%d.example.org/?url=x' % i for i in range(300)]
    rq = urllib.request.Request('http://127.0.0.1:%d/community' % port,
                                data=_community.envelope(KEY.encode(), 'test-ship', big),
                                headers={'Content-Type': 'application/json', 'User-Agent': app.user_agent})
    rsp = urllib.request.urlopen(rq, timeout=15)
    body = json.loads(rsp.read().decode())
    if rsp.getcode() != 200 or body.get('status') != 'ok' or body.get('received') != 300 or body.get('added') != 100:
        err.append('large POST (multi-chunk body) unexpected: %s %s' % (rsp.getcode(), body))
    got_big = [l for l in read_lines(SERVER_Z) if l.startswith('https://big')]
    if len(got_big) != 100:
        err.append('large POST ingested %d zombies, expected 100 (cap)' % len(got_big))

    stop.set()
    tcpsock.close()
    srv.join(timeout=5)

shutil.rmtree(tmp, ignore_errors=True)

print('community exchange: get/post/e2e/large-post checked')
for e in err:
    print('FAIL:', e)
sys.exit(0 if not err else 1)
