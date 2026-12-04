#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51 Franklin
Street, Fifth Floor, Boston, MA  02110-1301  USA.
"""
import re, os

CWE_FILE = 'botnet/cwes.txt'

# ---------------------------------------------------------------- profiles ---
# Each profile drives the dorking + archive filters for one weakness class.
#   params : query parameter names that typically carry attacker-controlled input
#   paths  : url path fragments typical of the class (used for 'inurl:' dorks)
#   file   : botnet list where harvested vectors are stored
#   verify : 'open-redirect' vectors are verified live; others are stored as
#            candidates (dorked, not probed) for manual validation
BUILTIN_CWES = {
    '601': dict(name='URL Redirection (Open Redirect)', verify='open-redirect',
                file='botnet/zombies.txt',
                params=['url', 'uri', 'redirect', 'redirect_uri', 'redirect_url', 'redir',
                        'return', 'return_url', 'returnurl', 'next', 'dest', 'destination',
                        'goto', 'go', 'out', 'outbound', 'target', 'continue', 'callback',
                        'login_url', 'checkout_url', 'image_url', 'proxy', 'relaystate',
                        'post_logout_redirect_uri'],
                paths=['redirect.php', 'redirect.cgi', 'login', 'logout', 'sso', 'saml',
                       'oauth', 'proxy.php', 'link.php', 'out.php']),
    '918': dict(name='Server-Side Request Forgery (SSRF)', verify='none',
                file='botnet/cwe-918.txt',
                params=['url', 'uri', 'path', 'dest', 'callback', 'webhook', 'fetch',
                        'load', 'proxy', 'link', 'domain', 'host', 'next', 'data', 'feed',
                        'to', 'out', 'request', 'resource', 'site', 'image', 'img', 'file'],
                paths=['webhook', 'proxy', 'fetch', 'preview', 'thumbnail', 'import',
                       'screenshot', 'render']),
    '79': dict(name='Cross-Site Scripting (XSS)', verify='none',
               file='botnet/cwe-79.txt',
               params=['q', 's', 'search', 'query', 'keyword', 'id', 'lang', 'locale',
                       'name', 'message', 'error', 'text', 'title', 'comment', 'user',
                       'email', 'callback', 'jsonp', 'preview'],
               paths=['search.php', 'search', 'results.php', 'error.php', 'comment',
                      'forum', 'guestbook']),
    '89': dict(name='SQL Injection', verify='none',
               file='botnet/cwe-89.txt',
               params=['id', 'cat', 'category', 'productid', 'product_id', 'item', 'page',
                       'news', 'article', 'user', 'uid', 'pid', 'show', 'view', 'detail',
                       'newsid', 'forumid', 'thread'],
               paths=['view.php', 'detail.php', 'product.php', 'article.php', 'news.php',
                      'show.php', 'page.php', 'index.php']),
    '22': dict(name='Path Traversal / Local File Inclusion', verify='none',
               file='botnet/cwe-22.txt',
               params=['file', 'path', 'page', 'folder', 'doc', 'download', 'include',
                       'template', 'dir', 'content', 'read', 'view', 'site'],
               paths=['download.php', 'include.php', 'template', 'readfile', 'getfile']),
    '434': dict(name='Arbitrary File Upload', verify='none',
                file='botnet/cwe-434.txt',
                params=[], paths=['upload.php', 'upload', 'fileupload', 'uploader',
                                  'doUpload', 'attach.php']),
    '200': dict(name='Information Exposure', verify='none',
                file='botnet/cwe-200.txt',
                params=[], paths=['.git/HEAD', '.git/config', '.env', 'config.php.bak',
                                  'wp-config.php', 'debug.log', 'error.log', 'backup.sql',
                                  'phpinfo.php', '.svn/entries', '.htpasswd']),
    '611': dict(name='XML External Entity (XXE)', verify='none',
                file='botnet/cwe-611.txt',
                params=[], paths=['xmlrpc.php', 'soap', 'wsdl', 'xml', 'import.xml']),
    '1321': dict(name='Prototype Pollution (JS)', verify='none',
                 file='botnet/cwe-1321.txt',
                 params=['__proto__', 'constructor', 'prototype'],
                 paths=[]),
}

ALL_CWES = sorted(BUILTIN_CWES.keys())


def _split_csv(value):
    return [x.strip() for x in str(value).replace(',', ' ').split() if x.strip()]


def load_extras(path=CWE_FILE):
    """botnet/cwes.txt can add params/paths per CWE and disable profiles.
    Formats:  '918 = url,uri,webhook' | '918 += proxy,fetch' | '#off 79'"""
    extra, paths, off = {}, {}, set()
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                if line.startswith('#'):
                    if line.lower().startswith('#off'):
                        for c in _split_csv(line[4:]):
                            off.add(c)
                    continue
                m = re.match(r'^(\d+)\s*(\+?=)\s*(.+)$', line)
                if not m:
                    continue
                cwe, op, rest = m.group(1), m.group(2), m.group(3)
                items = _split_csv(rest)
                bucket = paths if any('/' in i or i.startswith('.') for i in items) else extra
                if op == '+=':
                    bucket.setdefault(cwe, [])
                    bucket[cwe] = bucket[cwe] + items
                else:
                    bucket[cwe] = items
    except Exception:
        pass
    return extra, paths, off


def profile(cwe, extras=None):
    """Merged profile for one CWE id (built-ins + botnet/cwes.txt overrides)."""
    cwe = str(cwe).strip()
    ex_params, ex_paths, _off = extras if extras else load_extras()
    base = dict(BUILTIN_CWES.get(cwe) or dict(name='CWE-' + cwe, verify='none',
                                              file='botnet/cwe-' + cwe + '.txt',
                                              params=[], paths=[]))
    if cwe in ex_params:
        base['params'] = ex_params[cwe]
    if cwe in ex_paths:
        base['paths'] = ex_paths[cwe]
    base['id'] = cwe
    base['params'] = [p for p in base.get('params', []) if p]
    base['paths'] = [p for p in base.get('paths', []) if p]
    return base


def enabled(selection=None, path=CWE_FILE):
    """Which CWE profiles are active (default: all, minus those disabled on disk)."""
    _p, _pa, off = load_extras(path)
    if selection:
        return [str(c).strip() for c in str(selection).replace(',', ' ').split() if str(c).strip()]
    return [c for c in ALL_CWES if c not in off]


def regex_for(cwe, path=CWE_FILE):
    """Archive/CDX 'filter' regex for a profile: param names, url values and paths."""
    p = profile(cwe, load_extras(path))
    alts = []
    if p['params']:
        alts.append('[?&](' + '|'.join(re.escape(x) for x in sorted(p['params'], key=len, reverse=True)) + ')=')
    if p['paths']:
        alts.append('(' + '|'.join(re.escape(x) for x in sorted(p['paths'], key=len, reverse=True)) + ')')
    alts.append(r'[?&][^=&]+=(https?(:|%3[aA])|%2[fF]%2[fF]|//)')  # url-valued param (SSRF/XSS style)
    return '.*(' + '|'.join(alts) + ').*'


def summary(path=CWE_FILE):
    ex = load_extras(path)
    return [(c, profile(c, ex)['name'], len(profile(c, ex)['params']), len(profile(c, ex)['paths']),
             c in ex[2]) for c in ALL_CWES]