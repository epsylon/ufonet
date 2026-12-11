#!/usr/bin/env python3
"""Harvester logic: load_params() reads dorks, harvest() keeps redirect vectors by
param NAME or by URL-looking VALUE, truncates them at 'param=', drops junk and deduplicates.

We monkey-patch the source fetchers with canned URLs, so no network is touched.
"""
import sys, os
import core._harvest as H

err = []

params = load = H.load_params()
if not params:
    err.append("load_params() returned no params from botnet/dorks.txt")
if not H._server_regex(params):
    err.append("_server_regex() returned nothing for a non-empty param set")
if not H._server_regex(set()):
    err.append("_server_regex() must still match URL-valued params with no names")

params = {"url", "redirect_uri", "next"}
CANNED = [
    "https://example.com/proxy.php?url=https://evil.com",      # name + url value
    "https://example.com/go?redirect_uri=x&foo=1",             # name only (value not a url)
    "https://example.com/b?next=/home",                        # name only (relative value)
    "https://example.com/redir.php?r=https://evil.com",        # value only: r not listed
    "https://example.com/x?dest=//evil.com",                   # value only: protocol-relative
    "https://example.com/o?u=http%3a%2f%2fevil.com",           # value only: url-encoded
    "https://example.com/page.php?id=5",                       # no redirect name/value -> drop
    "https://example.com/n?foo=bar",                           # no redirect name/value -> drop
    "https://example.com/a?url=1 2",                           # whitespace -> junk, drop
    "ftp://example.com/x?url=1",                               # not http -> drop
    "https://example.com/proxy.php?url=https://other.com",     # dup vector
]
EXPECTED = {
    "https://example.com/proxy.php?url=",
    "https://example.com/go?redirect_uri=",
    "https://example.com/b?next=",
    "https://example.com/redir.php?r=",
    "https://example.com/x?dest=",
    "https://example.com/o?u=",
}

H._SOURCES = {"canned": lambda d, l, p: list(CANNED)}
vectors = H.harvest("example.com", params=params, sources=["canned"])
got = set(vectors)

if got != EXPECTED:
    err.append("filtering mismatch:\n  missing=%s\n  extra=%s" % (EXPECTED - got, got - EXPECTED))
if len(vectors) != len(set(vectors)):
    err.append("harvest() returned duplicate vectors")

ALIEN_CANNED = [
    "https://example.com/search.php?q=cars",
    "https://example.com/contact.php",
    "https://example.com/index.html",
    "https://example.com/news?id=5",
    "https://example.com/search.php?q=<script>",
]
EXPECTED_ALIENS = {
    "https://example.com/search.php?q=cars;$POST;q",
    "https://example.com/contact.php;$POST;url",
    "https://example.com/news?id=5;$POST;id",
}

H._SOURCES = {"canned": lambda d, l, p: list(ALIEN_CANNED)}
H._probe_post = lambda u, timeout=5: True
aliens = H.harvest_aliens("example.com", params={"q", "id"}, sources=["canned"])
if set(aliens) != EXPECTED_ALIENS:
    err.append("alien filtering mismatch:\n  missing=%s\n  extra=%s" % (EXPECTED_ALIENS - set(aliens), set(aliens) - EXPECTED_ALIENS))

H._probe_post = lambda u, timeout=5: 'search' in u
aliens = H.harvest_aliens("example.com", params={"q", "id"}, sources=["canned"])
if set(aliens) != {"https://example.com/search.php?q=cars;$POST;q", "https://example.com/news?id=5;$POST;id"}:
    err.append("alien probe mismatch (unconfirmed query candidates must survive): %s" % aliens)

H._probe_post = lambda u, timeout=5: False
aliens = H.harvest_aliens("example.com", params={"q", "id"}, sources=["canned"])
if set(aliens) != {"https://example.com/search.php?q=cars;$POST;q", "https://example.com/news?id=5;$POST;id"}:
    err.append("alien probe rejected query-less path hints: %s" % aliens)

print("params=%d vectors=%d aliens=%d" % (len(load), len(vectors), len(EXPECTED_ALIENS)))
for e in err:
    print("FAIL:", e)

sys.exit(0 if not err else 1)
