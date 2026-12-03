#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shared helpers for UFONet's native HTTP attack modules.

The attack implementations in this package are direct Python ports.  They do
not require, locate, or execute an external security framework.

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

This file is part of UFONet and is distributed under the GNU General Public
License version 3 or later.
"""
from __future__ import annotations

import http.client
import random
import socket
import ssl
import threading
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

# Shared primitives live in _attack_common so the HTTP and the network-level
# native modules use exactly the same bounds, worker accounting, stats and
# socket registry.  They are re-exported here because the HTTP modules and
# their tests import them from this module.
from core.mods._attack_common import (  # noqa: F401
    MAX_CONCURRENCY,
    MAX_DURATION,
    SHUTDOWN_GRACE,
    AttackError,
    AttackStats,
    SocketRegistry,
    bounded_float,
    bounded_int,
    close_socket,
    effective_concurrency,
    format_rate,
    is_blocked_address,
    load_user_agents,
    parse_host_port,
    resolve_addresses,
    run_bounded_workers,
    wait_or_stop,
)

MAX_TARGET_LENGTH = 2048
MAX_PATH_LENGTH = 2048
MAX_HEADER_VALUE = 1024
MAX_RESPONSE_BODY = 65536
DEFAULT_CONNECT_TIMEOUT = 10.0


@dataclass(frozen=True)
class HttpTarget:
    """A validated HTTP(S) target."""

    scheme: str
    host: str
    port: int
    path: str
    authority: str

    @property
    def use_ssl(self) -> bool:
        return self.scheme == "https"


@dataclass(frozen=True)
class ResolvedTarget:
    """A target and the addresses resolved once before an attack starts."""

    target: HttpTarget
    addresses: Tuple[Tuple[int, int, int, int], ...]


def _has_control_characters(value: str) -> bool:
    return any(ord(char) < 32 or ord(char) == 127 for char in value)


def parse_target(target: str, default_scheme: str = "http") -> HttpTarget:
    """Parse an HTTP(S) URL or host into a validated target.

    Userinfo and fragments are rejected.  The request path and query are
    retained, while raw whitespace/control characters are forbidden so a
    target cannot inject additional HTTP request lines or headers.
    """
    raw = str(target or "").strip()
    if not raw:
        raise AttackError("target is empty")
    if len(raw) > MAX_TARGET_LENGTH:
        raise AttackError(
            "target is too long (maximum %d characters)" % MAX_TARGET_LENGTH
        )
    if _has_control_characters(raw):
        raise AttackError("target contains control characters")

    candidate = raw if "://" in raw else default_scheme + "://" + raw
    try:
        parsed = urlsplit(candidate)
        port = parsed.port
    except ValueError as exc:
        raise AttackError("invalid target port: %s" % exc) from exc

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
        raise AttackError(
            "target path is too long (maximum %d characters)" % MAX_PATH_LENGTH
        )
    if not path.startswith("/"):
        path = "/" + path
    if _has_control_characters(path) or any(char.isspace() for char in path):
        raise AttackError("target path contains whitespace or control characters")

    default_port = 443 if scheme == "https" else 80
    authority_host = "[%s]" % host if ":" in host else host
    authority = authority_host
    if selected_port != default_port:
        authority += ":%d" % selected_port
    return HttpTarget(
        scheme=scheme,
        host=host,
        port=selected_port,
        path=path,
        authority=authority,
    )


def _is_blocked_ip(address: str) -> bool:
    return is_blocked_address(address)


def resolve_target(
    target: HttpTarget,
    allow_private: bool = False,
) -> ResolvedTarget:
    """Resolve once, reject private/special addresses, and retain the result.

    Connecting to the returned numeric address avoids a second DNS lookup
    after validation (DNS-rebinding/TOCTOU protection).  Private and special
    ranges require an explicit ``allow_private`` opt-in for lab use.
    """
    try:
        records = socket.getaddrinfo(
            target.host,
            target.port,
            type=socket.SOCK_STREAM,
            proto=socket.IPPROTO_TCP,
        )
    except socket.gaierror as exc:
        raise AttackError("could not resolve target: %s" % exc) from exc

    addresses: List[Tuple[int, int, int, int]] = []
    for family, socktype, proto, _canonname, sockaddr in records:
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue
        if socktype != socket.SOCK_STREAM or proto != socket.IPPROTO_TCP:
            continue
        address = sockaddr[0]
        if not allow_private and _is_blocked_ip(address):
            raise AttackError(
                "target resolves to a private, loopback, link-local, or otherwise "
                "special address (%s); use the explicit private-target opt-in "
                "for authorized lab testing" % address
            )
        record = (family, socktype, proto, address)
        if record not in addresses:
            addresses.append(record)
    if not addresses:
        raise AttackError("target did not resolve to a usable TCP address")
    return ResolvedTarget(target=target, addresses=tuple(addresses))


def make_tls_context(
    strict: bool = True,
    alpn_protocols: Optional[Sequence[str]] = None,
) -> ssl.SSLContext:
    """Build a TLS context; certificate verification is enabled by default."""
    context = ssl.create_default_context()
    if not strict:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    if alpn_protocols:
        context.set_alpn_protocols(list(alpn_protocols))
    return context


def connect_resolved(
    resolved: ResolvedTarget,
    timeout: float = DEFAULT_CONNECT_TIMEOUT,
    tls_context: Optional[ssl.SSLContext] = None,
) -> socket.socket:
    """Open one connection to a previously resolved and validated address."""
    family, socktype, proto, address = random.choice(resolved.addresses)
    sock = socket.socket(family, socktype, proto)
    try:
        sock.settimeout(timeout)
        sock.connect((address, resolved.target.port))
        if tls_context is not None:
            wrapped = tls_context.wrap_socket(
                sock,
                server_hostname=resolved.target.host,
            )
            sock = wrapped
        return sock
    except Exception:
        try:
            sock.close()
        except OSError:
            pass
        raise


class PinnedHTTPConnection(http.client.HTTPConnection):
    """HTTPConnection that connects to a previously resolved numeric address."""

    def __init__(
        self,
        target: HttpTarget,
        address: str,
        timeout: float,
    ) -> None:
        super().__init__(target.host, target.port, timeout=timeout)
        self._pinned_address = address

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._pinned_address, self.port),
            self.timeout,
            source_address=self.source_address,
        )
        if self._tunnel_host:
            self._tunnel()


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPSConnection with DNS pinning and the original TLS server name."""

    def __init__(
        self,
        target: HttpTarget,
        address: str,
        timeout: float,
        context: ssl.SSLContext,
    ) -> None:
        super().__init__(
            target.host,
            target.port,
            timeout=timeout,
            context=context,
        )
        self._pinned_address = address

    def connect(self) -> None:
        raw = socket.create_connection(
            (self._pinned_address, self.port),
            self.timeout,
            source_address=self.source_address,
        )
        try:
            self.sock = self._context.wrap_socket(
                raw,
                server_hostname=self.host,
            )
        except Exception:
            raw.close()
            raise


def make_http_connection(
    resolved: ResolvedTarget,
    timeout: float,
    tls_context: Optional[ssl.SSLContext] = None,
) -> http.client.HTTPConnection:
    """Create an HTTP(S) connection pinned to one resolved address."""
    _family, _socktype, _proto, address = random.choice(resolved.addresses)
    if resolved.target.use_ssl:
        if tls_context is None:
            raise AttackError("a TLS context is required for an HTTPS target")
        return PinnedHTTPSConnection(
            resolved.target,
            address,
            timeout,
            tls_context,
        )
    return PinnedHTTPConnection(resolved.target, address, timeout)

