#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA.
"""
import json, re, time, html as _htmlmod, random, base64, urllib.request, urllib.parse, urllib.error
from core._cwe import profile as _cwe_profile, regex_for as _cwe_regex, enabled as _cwe_enabled

UA = 'Mozilla/5.0 (X11; Linux x86_64; rv:135.0) Gecko/20100101 Firefox/135.0'
DORKS_FILE = 'botnet/dorks.txt'
DORKS_EXTRA_FILE = 'botnet/dorks-extra.txt'
_PARAM_RE = re.compile(r'([A-Za-z_][\w.-]*)=')
_ENGINES = ('google', 'ddg', 'bing', 'brave', 'startpage', 'searx', 'mojeek', 'yahoo',
            # asian / regional search engines
            'baidu', 'sogou', 'so360', 'naver', 'daum', 'yahoo_jp', 'goo_jp',
            'yandex', 'seznam', 'mailru', 'qwant')
ASIAN_ENGINES = ('baidu', 'sogou', 'so360', 'naver', 'daum', 'yahoo_jp', 'goo_jp', 'yandex', 'seznam', 'mailru')
ENGINE_DELAY = 2          # seconds between search-engine queries (be polite)
MAX_ENGINE_QUERIES = 4    # dork queries per engine per domain (keeps a cycle sane)
MAX_DORK_QUERIES = 6      # param batches used to build the dork queries
ARCHIVE_TIMEOUT = 22     # seconds per archive request (they stall from datacenters)
MAX_ARCHIVE_HOSTS = 6     # hosts per archive sweep (apex + subdomains)
SOURCE_FAIL_LIMIT = 2     # consecutive failures before a source is skipped
FAIL_TTL = 900            # a dead source stays skipped for 15 minutes
QUERY_BATCH = 6            # dork params combined per 'inurl:' query
SEARX_INSTANCES = ('https://searx.be', 'https://search.bus-hit.me', 'https://searxng.site', 'https://priv.au')
_SOURCE_FAILS = {}   # source -> (fail_count, first_failure_ts)

def _source_ok(name):
    st = _SOURCE_FAILS.get(name)
    if not st:
        return True
    n, ts = st
    if n < SOURCE_FAIL_LIMIT:
        return True
    return (time.time() - ts) > FAIL_TTL

def _source_fail(name):
    n, ts = _SOURCE_FAILS.get(name, (0, time.time()))
    _SOURCE_FAILS[name] = (n + 1, time.time() if n == 0 else ts)

def _source_good(name):
    _SOURCE_FAILS.pop(name, None)

CHALLENGE_HANDOFF = True      # when an engine serves an anti-bot page, open the user's
                             # own browser so the challenge can be solved by the human,
                             # then continue from the harvested candidates (no bypass code)
HANDOFF_FILE = '/tmp/ufonet-challenge.txt'
ENGINE_UAS = (
  'Mozilla/5.0 (X11; Linux x86_64; rv:135.0) Gecko/20100101 Firefox/135.0',
  'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:134.0) Gecko/20100101 Firefox/134.0',
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0 Safari/537.36',
  'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0 Safari/537.36'
)
_CC_API = 'https://index.commoncrawl.org'
_CC_FALLBACK = 'https://index.commoncrawl.org/CC-MAIN-2026-47-index'

# ---------------------------------------------------------------- dorking ----
# Curated open-redirect (CWE-601) parameter names. 'botnet/dorks.txt' (and the
# optional 'botnet/dorks-extra.txt') are always merged on top of this list, so
# the more patterns are on disk the wider the net becomes.
BASE_DORKS = [
    # generic redirects
    'url', 'uri', 'link', 'href', 'src', 'to', 'toUrl', 'go', 'goto', 'goback',
    'redirect', 'redirect_uri', 'redirect_url', 'redirectUri', 'redirectUrl',
    'redirect_to', 'redirectto', 'redirects_to', 'redir', 'redir_url', 'redirUrl',
    'redirect_path', 'redirect_path_64', 'redirect_url_encoded', 'ReturnUrl', 'return',
    'return_url', 'returnurl', 'returnUrl', 'returnTo', 'return_to', 'returl', 'ret',
    'return_path', 'next', 'next_url', 'nextUrl', 'continue', 'continueUrl', 'dest',
    'dest_url', 'destination', 'desturl', 'target', 'target_url', 'targetUrl', 'out',
    'out_url', 'outbound', 'outboundUrl', 'forward', 'forward_url', 'fw', 'location',
    'loc', 'locurl', 'open', 'view', 'page_url', 'pageurl', 'u', 'r', 'l', 'q', 's',
    'image_url', 'imageUrl', 'img', 'img_url', 'image', 'file', 'file_url', 'download',
    'download_url', 'feed', 'domain', 'host', 'site', 'path', 'callback', 'jsonp',
    'cb', 'login_url', 'loginUrl', 'logout', 'checkout_url', 'checkoutUrl', 'nextpage',
    'window', 'navigation', 'nav', 'referer', 'referrer', 'ref', 'ref_url', 'refererUrl',
    'derefer', 'derefer_url', 'exit', 'exit_url', 'exiturl', 'away', 'jump', 'jump_url',
    'val', 'validate', 'validator', 'load', 'load_url', 'fetch', 'fetch_url', 'resource',
    'request', 'request_url', 'url_redirect', 'urlredirect', 'returnToUrl', 'Rurl', 'ru',
    'service_url', 'serviceUrl', 'success_url', 'successUrl', 'fail_url', 'failUrl',
    'cancel_url', 'cancelUrl', 'return_to_url', 'back', 'backurl', 'b', 'bbRelayState',
    'Request', 'SAMLRequest', 'RelayState', 'SAMLRedirect', 'csrf_token', 'state',
    'idp', 'idp_url', 'proxy', 'proxy_url', 'curl', 'cgi', 'cgi_url', 'html', 'data',
    'data_url', 'linkurl', 'linkto', 'asset', 'asset_url', 'media', 'media_url',
    'thumbnail', 'thumb', 'icon', 'iconurl', 'logo', 'banner', 'preview', 'preview_url',
]

# "value looks like a url" -> also catch params whose name we do not know
_VALUE_RE = re.compile(
    r'[?&][A-Za-z0-9_.\-\[\]%~]{1,64}=(?=(?:https?(?::|%3[aA]))|(?:%2[fF]%2[fF])|(?:\\{0,2}/{1,2})[A-Za-z0-9\-])', re.I)
_BAD_RE = re.compile(r'[<>"\\\s]|%0[adAD]|%2[012]|%3[cCeE]|%5[cC]')


def load_params(path=DORKS_FILE):
    """Dork patterns = base set + every dork file found (deduplicated, lower-cased)."""
    params = set(p.lower() for p in BASE_DORKS)
    for fn in (path, DORKS_EXTRA_FILE):
        try:
            with open(fn, encoding='utf-8') as f:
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


def dork_stats():
    return len(load_params())


def _server_regex(params):
    """Regex handed to the CDX/CommonCrawl 'filter' parameters."""
    name = ''
    if params:
        name = '[?&](' + '|'.join(re.escape(p) for p in sorted(params, key=len, reverse=True)) + ')='
    value = r'[?&][^=&]+=(https?(:|%3[aA])|%2[fF]%2[fF]|//)'
    alts = '|'.join(a for a in (name, value) if a)
    return '.*(' + alts + ').*'


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    return urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', 'replace')


def _clean(domain):
    if '://' in domain:
        domain = urllib.parse.urlparse(domain).netloc or domain
    domain = domain.strip().lower().split('/')[0]
    return domain.split(':')[0]


# ------------------------------------------------------- subdomain hunting ---
def _otx_pdns(domain, log=None):
    out = set()
    try:
        u = ('https://otx.alienvault.com/api/v1/indicators/domain/'
             + urllib.parse.quote(domain) + '/passive_dns')
        data = json.loads(_get(u, 25))
        for e in data.get('passive_dns', []):
            h = (e.get('hostname') or '').strip().lower()
            if h.endswith('.' + domain) and '://' not in h:
                out.add(h)
    except Exception:
        pass
    return out


def _hackertarget(domain, log=None):
    out = set()
    try:
        txt = _get('https://api.hackertarget.com/hostsearch/?q=' + urllib.parse.quote(domain), 25)
        for line in txt.splitlines():
            h = line.split(',')[0].strip().lower()
            if h.endswith('.' + domain) and re.match(r'^[a-z0-9.-]+$', h):
                out.add(h)
    except Exception:
        pass
    return out


def _crtsh(domain, log=None):
    out = set()
    try:
        txt = _get('https://crt.sh/?q=%25.' + urllib.parse.quote(domain) + '&output=json', 30)
        for e in json.loads(txt):
            for part in str(e.get('name_value', '')).split('\n'):
                h = part.strip().lower().lstrip('*.')
                if h.endswith('.' + domain) and re.match(r'^[a-z0-9.-]+$', h):
                    out.add(h)
    except Exception:
        pass
    return out


def subdomains(domain, log=None):
    """Passive-DNS / CT expansion: far more archived urls live under subdomains."""
    dom = _clean(domain)
    found = set()
    for name, fn in (('otx-pdns', _otx_pdns), ('hackertarget', _hackertarget), ('crt.sh', _crtsh)):
        try:
            got = fn(dom, log)
        except Exception:
            got = set()
        if log and got:
            log('[Info] [AI] [DORK] ' + name + ' -> ' + str(len(got)) + ' subdomain(s) of ' + dom)
        found |= got
    return sorted(found)


# ------------------------------------------------------------- url sources ---
def _wayback(domain, limit, params, rx=None):
    u = ('https://web.archive.org/cdx/search/cdx?url=' + urllib.parse.quote(domain)
         + '&matchType=domain&fl=original&collapse=urlkey&output=text&limit=' + str(limit))
    rx = rx or _server_regex(params)
    if rx:
        u += '&filter=original:' + urllib.parse.quote(rx)
    try:
        return [l.strip() for l in _get(u, 60).splitlines() if l.strip()]
    except Exception:
        return []


def _cc_indexes(n=5):
    try:
        cols = json.loads(_get(_CC_API + '/collinfo.json', 20))
        return [c['cdx-api'] for c in cols[:n]]
    except Exception:
        return [_CC_FALLBACK]


def _commoncrawl(domain, limit, params, rx=None):
    rx = rx or _server_regex(params)
    out = []
    for idx in _cc_indexes(3):
        u = (idx + '?url=' + urllib.parse.quote(domain)
             + '&matchType=domain&fl=url&output=json&limit=' + str(limit))
        if rx:
            u += '&filter=url:' + urllib.parse.quote(rx)
        try:
            for line in _get(u, 60).splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line).get('url', ''))
                except Exception:
                    pass
        except Exception:
            continue
        if len(out) >= limit:
            break
    return [x for x in out if x]


def _arquivopt(domain, limit, params, rx=None):
    """Arquivo.pt (European web archive) CDX - a solid Wayback alternative."""
    u = ('https://arquivo.pt/wayback/cdx?url=' + urllib.parse.quote(domain)
         + '/*&output=json&limit=' + str(limit) + '&collapse=urlkey')
    rx = rx or _server_regex(params)
    if rx:
        u += '&filter=original:' + urllib.parse.quote(rx)
    out = []
    try:
        for line in _get(u, 60).splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                out.append(rec.get('original') or rec.get('url') or '')
            except Exception:
                pass
    except Exception:
        pass
    if not out:  # second Arquivo.pt axis: 'versionHistory' full-text index
        try:
            data = json.loads(_get('https://arquivo.pt/textsearch?versionHistory='
                                   + urllib.parse.quote(domain) + '&maxItems=' + str(limit), 45))
            for item in (data.get('response_items', []) or []):
                for v in (item.get('versions', []) or []):
                    u2 = v.get('originalURL') or v.get('urlToArchive') or ''
                    if u2:
                        out.append(u2)
        except Exception:
            pass
    return [x for x in out if x]


def _memento(domain, limit, params, rx=None):
    """Memento TimeTravel aggregator -> captures across many web archives."""
    out = []
    for scheme in ('https://', 'http://'):
        try:
            data = json.loads(_get('http://timetravel.mementoweb.org/api/json/' + scheme + domain, 30))
        except Exception:
            continue
        for m in (data.get('mementos', {}).get('list', []) or []):
            uri = m.get('uri')
            if isinstance(uri, list):
                uri = uri[0] if uri else ''
            if uri:
                out.append(uri)
        break
    return out[:limit]


def _archiveit(domain, limit, params, rx=None):
    """Archive-It timemap (Internet Archive partner collections)."""
    out = []
    try:
        txt = _get('https://wayback.archive-it.org/all/timemap/link/' + urllib.parse.quote(domain), 45)
        for m in re.finditer(r'[<>]\s*(https?://[^\s>]+?)\s*;', txt):
            out.append(m.group(1))
    except Exception:
        pass
    return out[:limit]


def _otx(domain, limit, params, rx=None):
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


def _urlscan(domain, limit, params, rx=None):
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



# --------------------------------------------------- search-engine dorking ---
def load_dork_lines(path=DORKS_FILE):
    """Raw dork patterns from disk (e.g. 'proxy.php?url=', 'check.cgi?url=')."""
    out = []
    for fn in (path, DORKS_EXTRA_FILE):
        try:
            with open(fn, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        out.append(line)
        except Exception:
            pass
    return out


def build_dork_queries(domain, params, max_queries=MAX_DORK_QUERIES, paths=None):
    """Search-engine dorks: 'site:<domain> inurl:<param>=' (+ path dorks from disk)."""
    dom = _clean(domain)
    if not dom:
        return []
    ps = sorted(params, key=len, reverse=True)
    queries = []
    # param-name dorks, batched to keep queries short
    for i in range(0, min(len(ps), max_queries * QUERY_BATCH), QUERY_BATCH):
        chunk = ps[i:i + QUERY_BATCH]
        queries.append('site:' + dom + ' inurl:' + (' OR inurl:'.join(chunk)))
    # path dorks straight from botnet/dorks.txt
    for line in load_dork_lines():
        if '?' not in line:
            continue
        path = line.split('?', 1)[0]
        if path and ('/' in path or path.endswith(('.php', '.cgi', '.asp', '.aspx', '.jsp'))):
            queries.append('site:' + dom + ' inurl:' + path)
    # path dorks from the CWE profile (uploads, .git/HEAD, xmlrpc.php, ...)
    for path in (paths or []):
        path = path.strip()
        if path:
            queries.append('site:' + dom + ' inurl:' + path)
    # classic catch-alls
    queries.append('site:' + dom + ' inurl:http')
    queries.append('site:' + dom + ' inurl:redirect')
    seen = []
    for q in queries:
        if q not in seen:
            seen.append(q)
    return seen[:max_queries * 2]


def _engine_get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': random.choice(ENGINE_UAS),
                                               'Accept-Language': 'en-US,en;q=0.9',
                                               'Accept': 'text/html,application/xhtml+xml'})
    return urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', 'replace')


_CHALLENGE_MARKS = ('captcha', 'anubis', 'unusual traffic', 'not a robot',
                    'are you a robot', 'enable javascript', 'rate limit', 'too many requests',
                    '\u9a8c\u8bc1\u7801', '\u5b89\u5168\u9a8c\u8bc1', '\u6ed1\u5757', 'access denied',
                    'are you human', 'verify you are')
# per-engine result anchors: real result links live inside these containers
_ENGINE_ANCHORS = {
    'bing': r'<li class="b_algo".*?<h2[^>]*>\s*<a[^>]+href="([^"]+)"',
    'ddg': r'href="(//duckduckgo\.com/l/\?uddg=[^"]+)"'
           r'|class="result-link"[^>]+href="([^"]+)"'
           r'|href="([^"]+)"[^>]+class="result-link"'
           r'|result__a"[^>]+href="([^"]+)"',
    'brave': r'<div class="snippet[^"]*".*?<a[^>]+href="(https?://[^"]+)"',
    'startpage': r'class="w-gl__result-title[^"]*"[^>]+href="([^"]+)"',
    'mojeek': r'<a class="ob"[^>]+href="([^"]+)"',
    'yahoo': r'<h3[^>]*class="[^"]*title[^"]*"[^>]*>\s*<a[^>]+href="([^"]+)"',
    'searx': r'<article class="result[^"]*".*?<a[^>]+href="([^"]+)"',
    'google': r'<a[^>]+href="(/url\?q=|)(https?://[^"]+)"|href="/url\?q=(https?[^&"]+)',
    # ---- asian / regional ----
    'baidu': r'<h3[^>]*class="[^"]*t[^"]*"[^>]*>\s*<a[^>]+href="([^"]+)"|"url":"(https?://[^"]+)"',
    'sogou': r'<h3[^>]*class="[^"]*vr-title[^"]*"[^>]*>\s*<a[^>]+href="([^"]+)"',
    'so360': r'<h3[^>]*class="[^"]*res-title[^"]*"[^>]*>\s*<a[^>]+href="([^"]+)"',
    'naver': r'<a[^>]+class="[^"]*link[^"]*"[^>]+href="(https?://[^"]+)"|"url":"(https?://[^"]+)"',
    'daum': r'<a[^>]+class="[^"]*link[^"]*"[^>]+href="(https?://[^"]+)"',
    'yahoo_jp': r'<h3[^>]*class="[^"]*title[^"]*"[^>]*>\s*<a[^>]+href="([^"]+)"',
    'goo_jp': r'<a[^>]+class="[^"]*title[^"]*"[^>]+href="([^"]+)"',
    'yandex': r'<a[^>]+class="[^"]*OrganicTitle[^"]*"[^>]+href="([^"]+)"',
    'seznam': r'<a[^>]+data-dot="[^"]*title[^"]*"[^>]+href="([^"]+)"',
    'mailru': r'<a[^>]+class="[^"]*result[^"]*"[^>]+href="([^"]+)"',
    'qwant': r'href="(https?://[^"]+)"[^>]*class="[^"]*result--title',
}


def _unwrap(url):
    """Follow the engines' own link wrappers to the real target url."""
    try:
        if 'bing.com/ck/a' in url:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            u = (qs.get('u') or [''])[0]
            if u.startswith('a1'):
                u = u[2:]
            pad = '=' * (-len(u) % 4)
            return base64.urlsafe_b64decode(u + pad).decode('utf-8', 'replace')
        if 'duckduckgo.com/l/' in url and 'uddg=' in url:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            return (qs.get('uddg') or [''])[0]
        if '/RU=' in url and ('r.search.yahoo' in url or 'yahoo.com' in url):
            m = re.search(r'/RU=([^/]+)/', url)
            if m:
                return urllib.parse.unquote(m.group(1))
        if 'baidu.com/link?url=' in url:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            return (qs.get('url') or [url])[0]
        if 'sogou.com/link?url=' in url or 'so.com/link?url=' in url:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            return (qs.get('url') or [url])[0]
    except Exception:
        return url
    return url


def _challenge(html):
    low = html[:4000].lower()
    return any(m in low for m in _CHALLENGE_MARKS)


def _engine_urls(name, q):
    qq = urllib.parse.quote(q)
    if name == 'google':
        return ['https://www.google.com/search?q=' + qq + '&num=100&filter=0&pws=0&hl=en',
                'https://www.google.com/search?q=' + qq + '&gbv=1']
    if name == 'ddg':
        return ['https://lite.duckduckgo.com/lite/?q=' + qq,
                'https://html.duckduckgo.com/html/?q=' + qq]
    if name == 'bing':
        return ['https://www.bing.com/search?q=' + qq + '&count=50&setlang=en']
    if name == 'brave':
        return ['https://search.brave.com/search?q=' + qq + '&source=web']
    if name == 'startpage':
        return ['https://www.startpage.com/sp/search?query=' + qq + '&cat=web',
                'https://www.startpage.com/do/search?query=' + qq]
    if name == 'searx':
        return [i + '/search?q=' + qq + '&language=en-US' for i in SEARX_INSTANCES]
    if name == 'mojeek':
        return ['https://www.mojeek.com/search?q=' + qq]
    if name == 'yahoo':
        return ['https://search.yahoo.com/search?p=' + qq + '&n=50']
    # ---- asian / regional ----
    if name == 'baidu':
        return ['https://www.baidu.com/s?wd=' + qq + '&rn=50',
                'https://m.baidu.com/s?word=' + qq]
    if name == 'sogou':
        return ['https://www.sogou.com/web?query=' + qq,
                'https://wap.sogou.com/web/searchList.jsp?keyword=' + qq]
    if name == 'so360':
        return ['https://www.so.com/s?q=' + qq,
                'https://m.so.com/s?q=' + qq]
    if name == 'naver':
        return ['https://search.naver.com/search.naver?query=' + qq,
                'https://m.search.naver.com/search.naver?query=' + qq]
    if name == 'daum':
        return ['https://search.daum.net/search?q=' + qq]
    if name == 'yahoo_jp':
        return ['https://search.yahoo.co.jp/search?p=' + qq + '&ei=UTF-8']
    if name == 'goo_jp':
        return ['https://search.goo.ne.jp/web.jsp?MT=' + qq]
    if name == 'yandex':
        return ['https://yandex.com/search/?text=' + qq]
    if name == 'seznam':
        return ['https://search.seznam.cz/?q=' + qq]
    if name == 'mailru':
        return ['https://go.mail.ru/search?q=' + qq]
    if name == 'qwant':
        return ['https://www.qwant.com/?q=' + qq + '&t=web']
    return []


def _engine_links(name, html):
    links = []
    pat = _ENGINE_ANCHORS.get(name)
    if pat:
        for m in re.finditer(pat, html, re.S | re.I):
            for g in m.groups():
                if g:
                    links.append(_htmlmod.unescape(g))
                    break
    out = []
    for u in links:
        u = _unwrap(u)
        if u.startswith('/url?') or u.startswith('iurl') or '/l/?uddg=' in u:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse('//x/' + u.lstrip('/') if u.startswith('/url?') else 'https:' + u if u.startswith('//') else u).query)
            u = (qs.get('q') or qs.get('uddg') or qs.get('RU') or [u])[0]
        if u.startswith('//'):
            u = 'https:' + u
        if u.startswith('http://') or u.startswith('https://'):
            out.append(u)
    if not out:
        out = _links_from(html)
    return out


def _links_from(html):
    """Generic fallback: any outbound url found in the page."""
    out = []
    for m in re.finditer(r'href\s*=\s*"([^"]+)"', html, re.I):
        u = _htmlmod.unescape(m.group(1))
        if u.startswith('/url?') or u.startswith('iurl'):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse('//x/' + u.lstrip('/')).query)
            u = (qs.get('q') or qs.get('uddg') or qs.get('url') or [u])[0]
        if u.startswith('//'):
            u = 'https:' + u
        if u.startswith('http://') or u.startswith('https://'):
            out.append(u)
    return out


def _challenge_handoff(name, url, log=None):
    """Anti-bot page detected -> let the *user* solve it in their own browser.

    We do not defeat the challenge (no captcha/JS solving): the page is simply
    opened for the human, the engine is then skipped for this run and the
    archives carry the harvest. Use an official API key instead for unattended runs.
    """
    try:
        with open(HANDOFF_FILE, 'a') as f:
            f.write(name + '\t' + url + '\n')
    except Exception:
        pass
    try:
        import webbrowser
        webbrowser.open(url)
    except Exception:
        pass
    if log:
        log('[Info] [AI] [DORK] ' + name + ' -> anti-bot page; opened in YOUR browser (solve it there, then re-run)')


def _search(name, queries, limit, log=None):
    """Run one search engine over the dork queries, return candidate urls."""
    got = []
    blocked = False
    for q in queries[:MAX_ENGINE_QUERIES]:
        found = 0
        for u in _engine_urls(name, q):
            try:
                html = _engine_get(u)
                _source_good(name)
            except Exception:
                _source_fail(name)
                continue
            if _challenge(html):
                blocked = True
                if CHALLENGE_HANDOFF:
                    _challenge_handoff(name, u, log)
                elif log:
                    log('[Info] [AI] [DORK] ' + name + ' -> blocked (anti-bot page)')
                break
            links = _engine_links(name, html)
            if links:
                got += links
                found += len(links)
                if log:
                    log('[Info] [AI] [DORK] ' + name + ' -> ' + q[:52] + '... [' + str(len(links)) + ']')
                break
            time.sleep(ENGINE_DELAY)
        time.sleep(ENGINE_DELAY)
        if limit and len(got) >= limit:
            break
    if not got and blocked and log:
        log('[Info] [AI] [DORK] ' + name + ' -> no usable results (engine is bot-protected)')
    # drop the engine's own domains from the results
    junk = ('google.', 'bing.com', 'duckduckgo', 'brave.com', 'startpage', 'mojeek',
            'yahoo.com', 'searx', 'w3.org', 'gstatic', 'microsoft.com', 'msn.com',
            'yimg.com', 'r.search', 'lite.duckduckgo',
            # asian / regional engines: never keep their own domains
            'baidu.com', 'sogou', 'so.com', '360.cn', '360safe', 'naver.com', 'daum.net',
            'yahoo.co.jp', 'goo.ne.jp', 'yandex.', 'seznam.cz', 'mail.ru', 'qwant.com', 'yimg.jp', 'softlayer',
            'w3.org', 'schema.org')
    return [u for u in got if not any(j in u for j in junk)][:limit]


def _engine_factory(name):
    def _fn(domain, limit, params, rx=None, paths=None):
        try:
            return _search(name, build_dork_queries(domain, params, paths=paths), limit)
        except Exception:
            return []
    return _fn


_ARCHIVES = ('wayback', 'commoncrawl', 'otx', 'urlscan', 'arquivo.pt', 'memento', 'archive-it')
_SOURCES = {'wayback': _wayback, 'commoncrawl': _commoncrawl, 'otx': _otx, 'urlscan': _urlscan,
            'arquivo.pt': _arquivopt, 'memento': _memento, 'archive-it': _archiveit}
for _e in _ENGINES:
    _SOURCES[_e] = _engine_factory(_e)


# --------------------------------------------------------------- ranking -----
def _score(vec, host, names):
    """Prefer known param names, https and short vectors."""
    s = 0
    m = re.search(r'[?&]([A-Za-z0-9_.\-\[\]%]+)=', vec)
    if m:
        pm = re.sub(r'%([0-9a-fA-F]{2})', lambda x: chr(int(x.group(1), 16)), m.group(1)).lower()
        if pm in names:
            s += 10
    if vec.startswith('https://'):
        s += 2
    if vec.count('?') == 1:
        s += 1
    if len(vec) < 120:
        s += 1
    return s




def harvest_cwe(domain, cwe, params=None, limit=2000, sources=None, log=None,
                expand_subdomains=True, per_host=6, search=True, engines=None):
    """Harvest vectors for one weakness class (CWE-601, 918, 79, 89, 22, 434, ...).
    Same dorking + archive machinery, filters taken from the CWE profile."""
    prof = _cwe_profile(cwe)
    rx = _cwe_regex(cwe)
    params = params if params is not None else set(prof['params'])
    dom = _clean(domain)
    if not dom:
        return []
    if log:
        log('[Info] [AI] [CWE-' + str(cwe) + '] ' + prof['name'] + ' -> dorking ' + dom
            + ' [' + str(len(prof['params'])) + ' param(s), ' + str(len(prof['paths'])) + ' path(s)]')
    hosts = [dom]
    if expand_subdomains:
        try:
            hosts += subdomains(dom, log)
        except Exception:
            pass
    hosts = hosts[:MAX_ARCHIVE_HOSTS]
    per_host_limit = max(50, limit // max(1, len(hosts)))
    raw = []
    eng = engines or (list(_ENGINES) if search else [])
    for e in eng:
        try:
            got = _SOURCES[e](dom, per_host_limit, params, rx=rx, paths=prof['paths'])
        except Exception:
            got = []
        if log:
            log('[Info] [AI] [HARVEST] ' + dom + ' / dork:' + e + ' -> ' + str(len(got)) + ' url(s)')
        raw += got
    arch = (list(_ARCHIVES)
            if not isinstance(sources, (list, tuple)) else list(sources))
    for h in hosts:
        for s_ in arch:
            if not _source_ok(s_):
                continue
            try:
                got = _SOURCES[s_](h, per_host_limit, params, rx=rx)
                _source_good(s_)
            except Exception:
                _source_fail(s_)
                got = []
            if log and got:
                log('[Info] [AI] [HARVEST] ' + h + ' / ' + s_ + ' -> ' + str(len(got)) + ' url(s)')
            raw += got
    names = set(params) | set(x.lower() for x in prof['params'])
    seen, scored = set(), []
    for u in raw:
        if 'http' not in u:
            continue
        if _BAD_RE.search(u):
            continue
        hit = None
        if prof['params']:
            m = re.search(r'[?&](' + '|'.join(re.escape(x) for x in sorted(prof['params'], key=len, reverse=True)) + r')=', u, re.I)
            if m:
                hit = u[:m.end()]
        if hit is None:
            m = _VALUE_RE.search(u)
            if m:
                hit = u[:m.end()]
        if hit is None and prof['paths']:
            for pth in prof['paths']:
                i = u.lower().find(pth.lower())
                if i >= 0:
                    hit = u[:i + len(pth)]
                    break
        if hit is None or hit in seen:
            continue
        seen.add(hit)
        try:
            host = urllib.parse.urlparse(hit).netloc or dom
        except Exception:
            host = dom
        scored.append((_score(hit, host, names), host, hit))
    scored.sort(key=lambda t: -t[0])
    per_host_count, vectors = {}, []
    for _s, host, vec in scored:
        if per_host_count.get(host, 0) >= per_host:
            continue
        per_host_count[host] = per_host_count.get(host, 0) + 1
        vectors.append(vec)
    if log:
        log('[Info] [AI] [CWE-' + str(cwe) + '] ' + prof['name'] + ' -> ' + str(len(vectors)) + ' vector(s)')
    return vectors
def harvest(domain, params=None, limit=2000, sources=None, log=None,
            expand_subdomains=True, per_host=6, search=True, engines=None):
    if params is None:
        params = load_params()
    dom = _clean(domain)
    if not dom:
        return []
    hosts = [dom]
    if expand_subdomains:
        try:
            hosts += subdomains(dom, log)
        except Exception:
            pass
    hosts = hosts[:MAX_ARCHIVE_HOSTS]
    per_host_limit = max(50, limit // max(1, len(hosts)))
    raw = []
    eng = engines or (list(_ENGINES) if search else [])
    arch = (list(_ARCHIVES)
            if isinstance(sources, (list, tuple)) else list(_ARCHIVES))
    # search-engine dorks run once per domain (not per subdomain)
    for e in eng:
        try:
            got = _SOURCES[e](dom, per_host_limit, params)
        except Exception:
            got = []
        if log:
            log('[Info] [AI] [HARVEST] ' + dom + ' / dork:' + e + ' -> ' + str(len(got)) + ' url(s)')
        raw += got
    for h in hosts:
        for s in arch:
            if not _source_ok(s):
                continue
            try:
                got = _SOURCES[s](h, per_host_limit, params)
                _source_good(s)
            except Exception:
                _source_fail(s)
                got = []
            if log and got:
                log('[Info] [AI] [HARVEST] ' + h + ' / ' + s + ' -> ' + str(len(got)) + ' url(s)')
            raw += got
    name_pat = re.compile(r'[?&](' + '|'.join(re.escape(p) for p in sorted(params, key=len, reverse=True)) + r')=', re.I) if params else None
    seen = set()
    scored = []
    for u in raw:
        if '=' not in u or 'http' not in u:
            continue
        if _BAD_RE.search(u):
            continue
        m = _VALUE_RE.search(u) or (name_pat.search(u) if name_pat else None)
        if not m:
            continue
        vec = u[:m.end()]
        if vec in seen:
            continue
        seen.add(vec)
        try:
            host = urllib.parse.urlparse(vec).netloc or dom
        except Exception:
            host = dom
        scored.append((_score(vec, host, params), host, vec))
    scored.sort(key=lambda t: -t[0])
    per_host_count = {}
    vectors = []
    for _s, host, vec in scored:
        if per_host_count.get(host, 0) >= per_host:
            continue
        per_host_count[host] = per_host_count.get(host, 0) + 1
        vectors.append(vec)
    return vectors