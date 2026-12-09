#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import http.client, random, socket, ssl
from urllib.parse import urlsplit
from core.mods._attack_common import (
    AttackError, AttackStats, SocketRegistry,
    MAX_DURATION, MAX_CONCURRENCY, DEFAULT_CONCURRENCY, DEFAULT_CONNECT_TIMEOUT, SHUTDOWN_GRACE,
    bounded_int, bounded_float, effective_concurrency, close_socket, wait_or_stop,
    run_bounded_workers, format_rate, load_user_agents, is_blocked_address,
)

MAX_TARGET_LENGTH = 2048
MAX_PATH_LENGTH = 2048
MAX_RESPONSE_BODY = 65536

class HttpTarget:
    def __init__(self, scheme, host, port, path, authority):
        self.scheme = scheme
        self.host = host
        self.port = port
        self.path = path
        self.authority = authority
    @property
    def use_ssl(self):
        return self.scheme == "https"

class ResolvedTarget:
    def __init__(self, target, addresses):
        self.target = target
        self.addresses = addresses

def _has_control_characters(value):
    return any(ord(char) < 32 or ord(char) == 127 for char in value)

def parse_target(target, default_scheme="http"):
    raw = str(target or "").strip()
    if not raw:
        raise AttackError("target is empty")
    if len(raw) > MAX_TARGET_LENGTH:
        raise AttackError("target is too long (maximum %d characters)" % MAX_TARGET_LENGTH)
    if _has_control_characters(raw):
        raise AttackError("target contains control characters")
    candidate = raw if "://" in raw else default_scheme + "://" + raw
    try:
        parsed = urlsplit(candidate)
        port = parsed.port
    except ValueError as exc:
        raise AttackError("invalid target port: %s" % exc)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise AttackError("target scheme must be http or https")
    if not parsed.hostname:
        raise AttackError("target does not contain a hostname")
    if parsed.username is not None or parsed.password is not None:
        raise AttackError("target userinfo is not supported")
    if parsed.fragment:
        raise AttackError("target fragments are not supported")
    host = parsed.hostname
    selected_port = port or (443 if scheme == "https" else 80)
    if not 1 <= selected_port <= 65535:
        raise AttackError("target port must be between 1 and 65535")
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    if len(path) > MAX_PATH_LENGTH:
        raise AttackError("target path is too long (maximum %d characters)" % MAX_PATH_LENGTH)
    if not path.startswith("/"):
        path = "/" + path
    if _has_control_characters(path) or any(char.isspace() for char in path):
        raise AttackError("target path contains whitespace or control characters")
    default_port = 443 if scheme == "https" else 80
    authority_host = "[%s]" % host if ":" in host else host
    authority = authority_host
    if selected_port != default_port:
        authority += ":%d" % selected_port
    return HttpTarget(scheme, host, selected_port, path, authority)

def resolve_target(target, allow_private=False):
    try:
        records = socket.getaddrinfo(target.host, target.port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise AttackError("could not resolve target: %s" % exc)
    addresses = []
    for family, socktype, proto, _canonname, sockaddr in records:
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue
        if socktype != socket.SOCK_STREAM or proto != socket.IPPROTO_TCP:
            continue
        address = sockaddr[0]
        if not allow_private and is_blocked_address(address):
            raise AttackError("target resolves to a private, loopback, link-local, or otherwise special address (%s); use the explicit private-target opt-in for authorized lab testing" % address)
        record = (family, socktype, proto, address)
        if record not in addresses:
            addresses.append(record)
    if not addresses:
        raise AttackError("target did not resolve to a usable TCP address")
    return ResolvedTarget(target, tuple(addresses))

def make_tls_context(strict=True, alpn_protocols=None):
    context = ssl.create_default_context()
    if not strict:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    if alpn_protocols:
        context.set_alpn_protocols(list(alpn_protocols))
    return context

def connect_resolved(resolved, timeout=DEFAULT_CONNECT_TIMEOUT, tls_context=None):
    family, socktype, proto, address = random.choice(resolved.addresses)
    sock = socket.socket(family, socktype, proto)
    try:
        sock.settimeout(timeout)
        sock.connect((address, resolved.target.port))
        if tls_context is not None:
            sock = tls_context.wrap_socket(sock, server_hostname=resolved.target.host)
        return sock
    except Exception:
        try:
            sock.close()
        except OSError:
            pass
        raise

class PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, target, address, timeout):
        super().__init__(target.host, target.port, timeout=timeout)
        self._pinned_address = address
    def connect(self):
        self.sock = socket.create_connection((self._pinned_address, self.port), self.timeout, source_address=self.source_address)
        if self._tunnel_host:
            self._tunnel()

class PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, target, address, timeout, context):
        super().__init__(target.host, target.port, timeout=timeout, context=context)
        self._pinned_address = address
    def connect(self):
        raw = socket.create_connection((self._pinned_address, self.port), self.timeout, source_address=self.source_address)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise

def make_http_connection(resolved, timeout, tls_context=None):
    family, socktype, proto, address = random.choice(resolved.addresses)
    if resolved.target.use_ssl:
        if tls_context is None:
            raise AttackError("a TLS context is required for an HTTPS target")
        return PinnedHTTPSConnection(resolved.target, address, timeout, tls_context)
    return PinnedHTTPConnection(resolved.target, address, timeout)
