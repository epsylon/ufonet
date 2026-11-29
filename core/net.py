#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA

Shared HTTP plumbing for the whole toolkit: target-URL normalisation,
I2P-aware proxy selection, one connection-reusing session per worker thread
and a `fetch` wrapper that turns every transport failure into a `(False, None)`
return value instead of an exception.

The semantics are ported from the sibling i2cncit project (`validation.py`,
`botcomms.py`, `i2p.py`) so both codebases agree on what a target is:

* A target entry is `host[:port]`, `[v6addr][:port]`, `scheme://host[:port]`
  or any of those with a `/path`: `split_host_port` always returns the bare
  host (scheme, userinfo, path and query removed) plus the port as *text*,
  `None` when no port was given and `(None, None)` for junk. i2cncit defaults
  a missing port to 80; UFONet keeps `None` (an unspecified port) and lets
  `build_url` emit a plain scheme://host URL, which already means the port
  a browser or a proxy would use by default.
* An `.i2p` destination carries no port: it is resolved by the router's HTTP
  proxy, so `build_url` drops one when a roster entry has it. A port on an
  `.i2p` name would otherwise cause a clearnet dial outside the router proxy
  (see SECURITY.md, "known limitations"). What is *not* needed from i2cncit
  here is its port allowlist and its private/metadata dial checks: UFONet
  dials exactly what the operator points at, by design.
* Clearnet entries are normalised without any further policy, so no opinion
  about "dialable" addresses lives in this module.

This module owns no peer or torrent logic: it is transport plumbing only.
"""

from __future__ import annotations

import ipaddress
import re
import threading

import requests
from requests.adapters import HTTPAdapter

# The local I2P router: its HTTP proxy dials .i2p destinations for us and its
# console (I2P_ROUTER_URL) manages the tunnels.
I2P_HTTP_PROXY = "http://127.0.0.1:4444"
I2P_ROUTER_URL = "http://127.0.0.1:7657"

# I2P destinations are resolved by the router's HTTP proxy, never by us.
I2P_SUFFIXES: tuple[str, ...] = (".i2p", ".b32.i2p")

_ADAPTER_KWARGS: dict[str, int] = {"pool_connections": 8, "pool_maxsize": 8}

# A host this module is willing to build a URL or a proxy entry from: DNS
# names, IPv4 literals and .i2p destinations. IPv6 literals are bracketed by
# the callers before this check (mirrors i2cncit.validation.HOST_RE).
_HOST_RE = re.compile(r"^[A-Za-z0-9._\-]{1,253}$")


def _host_ok(host: str) -> bool:
    if not host or len(host) > 253:
        return False
    return _HOST_RE.match(host) is not None


def is_i2p_host(host: str) -> bool:
    """True for ``foo.i2p`` / ``foo.b32.i2p`` style destinations.

    Case-insensitive and tolerant of a trailing root dot, exactly like
    ``i2cncit.validation.is_i2p_host``.
    """
    lowered = (host or "").strip().lower().rstrip(".")
    return lowered.endswith(I2P_SUFFIXES)


def _port(port_text: str) -> str | None:
    """``'8080'`` -> ``'8080'``; junk or out-of-range -> ``None``.

    A missing/broken port is reported as ``None`` (parse failure). ASCII
    digits only: a Unicode-digit port can never be dialled.
    """
    if not port_text.isascii() or not port_text.isdigit():
        return None
    port = int(port_text)
    if not 1 <= port <= 65535:
        return None
    return str(port)


def split_host_port(entry: str) -> tuple[str | None, str | None]:
    """Split a target entry into ``(host, port_as_text)``.

    Accepts ``host[:port]``, ``[v6addr][:port]``, a bare IPv6 literal, and any
    of those prefixed by a ``scheme://`` and followed by ``/path?query#frag``;
    userinfo (``user@``) is dropped. Missing port -> ``None``; a malformed
    entry -> ``(None, None)``.

    Ported from ``i2cncit.validation.split_host_port``: same bracket and
    bare-IPv6 handling, same port validation, same failure returns. Two
    deliberate departures, both narrower:

    * the port comes back as *text* (``None`` when absent) instead of
      defaulting to ``80``, since UFONet rebuilds URLs rather than dialling
      them directly;
    * an empty host is a failure, i.e. ``(None, None)``, instead of ``('', …)``.
    """
    if not isinstance(entry, str):
        return None, None
    text = entry.strip()
    if not text:
        return None, None
    if "://" in text:  # drop a scheme prefix, whatever the scheme is
        text = text.split("://", 1)[1]
    for sep in ("/", "?", "#"):  # drop path / query / fragment
        idx = text.find(sep)
        if idx >= 0:
            text = text[:idx]
    if "@" in text:  # drop userinfo
        text = text.rsplit("@", 1)[1]
    if text.startswith("["):
        end = text.find("]")
        if end < 0:
            return None, None  # unterminated bracket
        host = text[1:end]
        rest = text[end + 1 :]
        if not host:
            return None, None
        if not rest:
            return host, None
        if rest.startswith(":"):
            port = _port(rest[1:])
            if port is None:
                return None, None  # a port that does not parse is fatal
            return host, port
        return None, None  # junk after the closing bracket
    if text.count(":") > 1:  # bare IPv6 literal, no port
        try:
            ipaddress.IPv6Address(text)
        except ValueError:
            return None, None
        return text, None
    host, sep, port_text = text.partition(":")
    if not host:
        return None, None
    if not sep:
        return host, None
    port = _port(port_text)
    if port is None:
        return None, None  # a port that does not parse is fatal
    return host, port


def target_host_port(target: str, default: int = 80) -> tuple[str | None, int]:
    """Strip a scheme, path and userinfo and return ``(host, port)``.

    Every weapon's ``attacking()`` used to open by hand with

        if target.startswith('http://'): ...; port = 80
        elif target.startswith('https://'): ...; port = 443

    which sets the port *only* inside those branches. A bare ``host:port`` --
    the natural form for ``-a`` and the one ``-m`` feeds the weapons -- left
    ``port``/``sport`` unbound, and the weapon died with ``UnboundLocalError``
    before building a single packet. ``host:port`` also never worked, because
    the host was handed straight to ``gethostbyname()``.

    ``default`` is the port a target without one and without a scheme gets;
    ``https://`` means 443. Returns ``(None, default)`` for junk.
    """
    scheme = ""
    if isinstance(target, str) and "://" in target:
        scheme = target.split("://", 1)[0].lower()
    host, port_text = split_host_port(target)
    if host is None:
        return None, default
    if port_text is None:
        port = 443 if scheme == "https" else default
    else:
        try:
            port = int(port_text)
        except ValueError:
            port = default
    return host, port


def is_i2p_entry(entry: str) -> bool:
    """True when a full entry (scheme, userinfo, path, port) targets ``.i2p``.

    Port is deliberately *not* a disqualifier: ``gateway.i2p:8080`` is an I2P
    entry whose port ``build_url`` will drop.
    """
    host, _port = split_host_port(entry)
    return bool(host) and is_i2p_host(host)


def build_url(entry: str, path: str = "") -> str | None:
    """Normalise ``entry`` into an absolute http(s) URL, or ``None`` if impossible.

    * a scheme is added when missing (``http``) and kept when present; any
      other scheme (``ftp://`` …) is refused;
    * the host keeps its brackets for IPv6 literals, and gains them when a
      bare literal was given (``2001:db8::1`` -> ``http://[2001:db8::1]``);
    * an ``.i2p`` host never carries a port: any port in the entry is dropped,
      because the router proxy decides where the destination connects;
    * ``path``, when given, is the endpoint and is appended to whatever path
      the entry already carries, with exactly one slash at the seam
      (``http://h/app/`` + ``index.php`` -> ``http://h/app/index.php``);
      it also replaces the entry's query and fragment;
    * an entry with no ``path`` keeps its own path/query/fragment verbatim;
    * ``user@host`` userinfo and empty/unparseable hosts are refused: a
      userinfo prefix is a classic destination-confusion attack, and a host
      outside ``[A-Za-z0-9._-]`` (or an over-long one) is not something a
      socket could ever be pointed at;

    No port allowlist and no dialability policy are applied: that is the
    caller's business, not the transport's.
    """
    if not isinstance(entry, str):
        return None
    text = entry.strip()
    if not text:
        return None
    lowered = text.lower()
    if lowered.startswith("http://"):
        scheme = "http"
        text = text[len("http://") :]
    elif lowered.startswith("https://"):
        scheme = "https"
        text = text[len("https://") :]
    elif "://" in text:
        return None  # some other scheme is not a target we can dial
    else:
        scheme = "http"
    if not text:
        return None

    cut = len(text)
    for sep in ("/", "?", "#"):
        idx = text.find(sep)
        if idx >= 0 and idx < cut:
            cut = idx
    netloc, tail = text[:cut], text[cut:]

    if "@" in netloc:
        return None  # userinfo in a target is confusion, not a host
    host, port = split_host_port(netloc)
    if not host:
        return None
    if ":" in host:
        # split_host_port only hands back a colon-bearing host after
        # validating it as an IPv6 literal: give it its brackets back.
        host = "[" + host + "]"
    elif not _host_ok(host):
        return None  # not something a socket could ever be pointed at
    if is_i2p_host(host):
        # I2P names carry no port: the proxy decides where it connects, and a
        # port would cause a clearnet dial outside the router proxy.
        port = None

    url = f"{scheme}://{host}"
    if port:
        url = f"{url}:{port}"

    if not path or not str(path).strip():
        return url + tail
    endpoint = str(path).strip()
    if not endpoint.startswith("/"):
        endpoint = "/" + endpoint
    entry_path = tail.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    return url + entry_path + endpoint


def _normalize_proxy(proxy: object) -> str | None:
    """Return ``proxy`` with a scheme, or ``None`` when it cannot be parsed.

    ``127.0.0.1:8118`` gets ``http://`` prepended; anything that already
    carries a scheme is kept as-is (including ``socks5://`` …); anything that
    does not parse as ``[scheme://]host[:port]`` is rejected.
    """
    if not isinstance(proxy, str):
        return None
    text = proxy.strip()
    if not text:
        return None
    lowered = text.lower()
    if lowered.startswith("http://"):
        candidate, rest = text, text[len("http://") :]
    elif lowered.startswith("https://"):
        candidate, rest = text, text[len("https://") :]
    elif "://" in lowered:  # an explicit non-HTTP scheme: keep it verbatim
        candidate, rest = text, text.split("://", 1)[1]
    else:  # bare host[:port] means an HTTP proxy
        candidate, rest = "http://" + text, text
    netloc = rest.split("/", 1)[0]
    if not netloc.strip():
        return None
    host, _port = split_host_port(netloc)
    if not host or not _host_ok(host):
        return None
    return candidate


def proxies_for(
    entry: str,
    i2p_http_proxy: str = I2P_HTTP_PROXY,
    explicit_proxy: str | None = None,
) -> dict | None:
    """Pick the proxy dict for a target entry, or ``None`` for a direct call.

    I2P routing wins over an explicit proxy: an ``.i2p`` destination must
    leave through the router proxy, never through a clearnet proxy. A proxy
    value that cannot be parsed is treated as "no proxy configured" (``None``)
    rather than handed to ``requests`` as garbage.
    """
    if is_i2p_entry(entry):
        value = _normalize_proxy(i2p_http_proxy)
        if value is None:
            return None
        return {"http": value, "https": value}
    if isinstance(explicit_proxy, str) and explicit_proxy.strip():
        value = _normalize_proxy(explicit_proxy)
        if value is None:
            return None
        return {"http": value, "https": value}
    return None


class SessionPool:
    """One connection-reusing ``requests.Session`` per calling thread.

    Ported from ``i2cncit.botcomms`` (its ``_local``/``_session`` pair):
    every thread lazily builds its own session with an ``HTTPAdapter`` sized
    for pool reuse, so repeated polls of the same bot keep their TCP
    connections instead of paying a new handshake each time. The pool is
    process-local: no module-level sessions are shared across processes.
    """

    def __init__(self) -> None:
        self._local = threading.local()
        self._lock = threading.Lock()
        self._sessions: list[requests.Session] = []
        self._shutdown = False

    def _new_session(self) -> requests.Session:
        session = requests.Session()
        session.mount("http://", HTTPAdapter(**_ADAPTER_KWARGS))
        session.mount("https://", HTTPAdapter(**_ADAPTER_KWARGS))
        return session

    def session(self) -> requests.Session:
        """This thread's session, created on first use."""
        session = getattr(self._local, "session", None)
        if session is None or self._shutdown:
            # After close(), a later ask starts a fresh pool rather than
            # reusing a closed session.
            session = self._new_session()
            self._local.session = session
            with self._lock:
                if self._shutdown:
                    self._shutdown = False
                self._sessions.append(session)
        return session

    def close(self) -> None:
        """Shut every session this pool created. Never raises."""
        with self._lock:
            sessions = self._sessions
            self._sessions = []
            self._shutdown = True
        for session in sessions:
            try:
                session.close()
            except Exception:  # closing must not take the caller down
                pass


# Process-wide default pool used by fetch() when no session is supplied.
_pool = SessionPool()


def close_default_pool() -> None:
    """Shut the default pool. Used by tests and clean shutdown."""
    _pool.close()


def fetch(
    url: str,
    *,
    timeout: float = 10,
    proxies: dict | None = None,
    headers: dict | None = None,
    session: requests.Session | None = None,
) -> tuple[bool, requests.Response | None]:
    """GET ``url`` and report what happened, never raising.

    Returns ``(True, response)`` whenever the request completed - any status
    code, the caller decides what counts as a good answer - and
    ``(False, None)`` when the transport failed (refused, timed out,
    unusable proxy …). Only ``requests.RequestException`` is caught; anything
    else is a bug and must surface.
    """
    sess = _pool.session() if session is None else session
    try:
        response = sess.get(url, timeout=timeout, proxies=proxies, headers=headers)
    except requests.RequestException:
        return False, None
    return True, response


__all__ = [
    "I2P_HTTP_PROXY",
    "I2P_ROUTER_URL",
    "I2P_SUFFIXES",
    "SessionPool",
    "build_url",
    "close_default_pool",
    "fetch",
    "is_i2p_entry",
    "is_i2p_host",
    "proxies_for",
    "split_host_port",
]