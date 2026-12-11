#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import json, re, urllib.request, urllib.parse, urllib.error

UA = 'Mozilla/5.0 (X11; Linux x86_64; rv:135.0) Gecko/20100101 Firefox/135.0'
DORKS_FILE = 'botnet/dorks.txt'
_CC_FALLBACK = 'https://index.commoncrawl.org/CC-MAIN-2026-47-index'
_PARAM_RE = re.compile(r'([A-Za-z_][\w.-]*)=')

def load_params(path=DORKS_FILE):
    params = set()
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                for name in _PARAM_RE.findall(line):
                    if 2 <= len(name) <= 40:
                        params.add(name.lower())
    except Exception:
        pass
    return params

def _server_regex(params):
    name = ''
    if params:
        name = '[?&](' + '|'.join(re.escape(p) for p in sorted(params, key=len, reverse=True)) + ')='
    value = r'[?&][^=&]+=(https?(:|%3[aA])|%2[fF]%2[fF]|//)'
    alts = '|'.join(a for a in (name, value) if a)
    return '.*(' + alts + ').*'

def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    return urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', 'replace')

def _wayback(domain, limit, params):
    u = ('https://web.archive.org/cdx/search/cdx?url=' + urllib.parse.quote(domain + '/*')
         + '&fl=original&collapse=urlkey&output=text&limit=' + str(limit))
    rx = _server_regex(params)
    if rx:
        u += '&filter=original:' + urllib.parse.quote(rx)
    try:
        return [l.strip() for l in _get(u, 45).splitlines() if l.strip()]
    except Exception:
        return []

def _cc_index():
    try:
        return json.loads(_get('https://index.commoncrawl.org/collinfo.json', 20))[0]['cdx-api']
    except Exception:
        return _CC_FALLBACK

def _commoncrawl(domain, limit, params):
    u = (_cc_index() + '?url=' + urllib.parse.quote(domain + '/*')
         + '&fl=url&output=json&limit=' + str(limit))
    rx = _server_regex(params)
    if rx:
        u += '&filter=url:' + urllib.parse.quote(rx)
    out = []
    try:
        for line in _get(u, 45).splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line).get('url', ''))
            except Exception:
                pass
    except Exception:
        pass
    return [x for x in out if x]

def _otx(domain, limit, params):
    out = []
    try:
        u = ('https://otx.alienvault.com/api/v1/indicators/domain/'
             + urllib.parse.quote(domain) + '/url_list?limit=500&page=1')
        data = json.loads(_get(u, 30))
        for e in data.get('url_list', []):
            if e.get('url'):
                out.append(e['url'])
    except Exception:
        pass
    return out[:limit]

def _urlscan(domain, limit, params):
    out = []
    try:
        u = 'https://urlscan.io/api/v1/search/?q=' + urllib.parse.quote('domain:' + domain) + '&size=100'
        data = json.loads(_get(u, 30))
        for r in data.get('results', []):
            pu = (r.get('page') or {}).get('url') or (r.get('task') or {}).get('url')
            if pu:
                out.append(pu)
    except Exception:
        pass
    return out[:limit]

_SOURCES = {'wayback': _wayback, 'commoncrawl': _commoncrawl, 'otx': _otx, 'urlscan': _urlscan}

_ALIEN_HINTS = ('search', 'contact', 'login', 'signin', 'signup', 'register', 'subscribe',
                'comment', 'reply', 'feedback', 'guestbook', 'vote', 'poll', 'trackback',
                'pingback', 'xmlrpc', 'donate', 'share', 'submit', 'form', 'mail',
                'message', 'newsletter', 'join', 'apply', 'order', 'checkout', 'support',
                'ticket', 'report', 'upload', 'import', 'feed', 'rpc', 'soap')

def _aggregate(domain, limit, params, sources, log):
    raw = []
    for s in (sources or ['wayback', 'commoncrawl', 'otx', 'urlscan']):
        got = _SOURCES[s](domain, limit, params)
        if log:
            log('[Info] [AI] [HARVEST] ' + s + ' -> ' + str(len(got)) + ' url(s)')
        raw += got
    return raw

def _junk(url):
    return bool(re.search(r'[<>"\\\s]|%0[adAD]|%2[012]|%3[cCeE]|%5[cC]', url))

def _alien_candidate(url):
    parsed = urllib.parse.urlparse(url)
    if parsed.query:
        return True
    path = parsed.path.lower()
    return any(hint in path for hint in _ALIEN_HINTS)

def _alien_field(url):
    query = urllib.parse.urlparse(url).query
    for pair in query.split('&'):
        if not pair:
            continue
        name = re.sub(r'[^A-Za-z0-9_.\[\]-]', '', pair.split('=', 1)[0])
        if 1 <= len(name) <= 40:
            return name
    return 'url'

def _probe_post(url, timeout=5):
    req = urllib.request.Request(url, method='OPTIONS', headers={'User-Agent': UA})
    try:
        rsp = urllib.request.urlopen(req, timeout=timeout)
        headers = dict(rsp.headers)
        code = rsp.getcode()
    except urllib.error.HTTPError as exc:
        headers = dict(exc.headers)
        code = exc.code
    except Exception:
        return False
    methods = (headers.get('Allow') or headers.get('Access-Control-Allow-Methods') or '').upper()
    if 'POST' in methods:
        return True
    return code in (200, 204) and bool(urllib.parse.urlparse(url).query)

def harvest(domain, params=None, limit=2000, sources=None, log=None):
    """Aggregate archived/known URLs for <domain> (Wayback + Common Crawl + OTX + URLScan),
    keep those whose query carries a redirect param (by name or URL-looking value), return
    injection-ready vectors."""
    if params is None:
        params = load_params()
    if '://' in domain:
        domain = urllib.parse.urlparse(domain).netloc or domain
    domain = domain.strip().lower().split('/')[0]
    raw = _aggregate(domain, limit, params, sources, log)
    name_pat = re.compile(r'[?&](' + '|'.join(re.escape(p) for p in sorted(params, key=len, reverse=True)) + r')=', re.I) if params else None
    value_pat = re.compile(r'[?&][A-Za-z0-9_.\-\[\]%]+=(?=https?(?::|%3[aA])|%2[fF]%2[fF]|//)', re.I)
    seen = set()
    vectors = []
    for u in raw:
        if '=' not in u or 'http' not in u:
            continue
        if _junk(u):
            continue
        m = value_pat.search(u) or (name_pat.search(u) if name_pat else None)
        if not m:
            continue
        vec = u[:m.end()]
        if vec not in seen:
            seen.add(vec)
            vectors.append(vec)
    return vectors

def harvest_aliens(domain, params=None, limit=2000, sources=None, log=None, probe=True, probe_limit=40, probe_workers=8):
    if params is None:
        params = load_params()
    if '://' in domain:
        domain = urllib.parse.urlparse(domain).netloc or domain
    domain = domain.strip().lower().split('/')[0]
    raw = _aggregate(domain, limit, params, sources, log)
    seen = set()
    candidates = []
    for u in raw:
        if 'http' not in u or _junk(u) or not _alien_candidate(u):
            continue
        if u not in seen:
            seen.add(u)
            candidates.append(u)
    if probe and candidates:
        from concurrent.futures import ThreadPoolExecutor
        head = candidates[:probe_limit]
        with ThreadPoolExecutor(max_workers=probe_workers) as pool:
            verdicts = list(pool.map(_probe_post, head))
        kept = [u for u, ok in zip(head, verdicts) if ok or urllib.parse.urlparse(u).query]
        kept += candidates[probe_limit:]
    else:
        kept = candidates
    return [u + ';$POST;' + _alien_field(u) for u in kept]
