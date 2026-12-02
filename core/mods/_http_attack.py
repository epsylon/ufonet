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
import ipaddress
import os
import random
import socket
try:
    import resource
except ImportError:  # pragma: no cover - Windows compatibility
    resource = None
import ssl
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit, urlunsplit

MAX_DURATION = 3600
MAX_CONCURRENCY = 512
DEFAULT_CONCURRENCY = 32
MAX_TARGET_LENGTH = 2048
MAX_PATH_LENGTH = 2048
MAX_HEADER_VALUE = 1024
MAX_RESPONSE_BODY = 65536
DEFAULT_CONNECT_TIMEOUT = 10.0
SHUTDOWN_GRACE = 5.0


class AttackError(ValueError):
    """Raised when an attack target or configuration is invalid."""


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


def bounded_int(value: object, name: str, minimum: int, maximum: int) -> int:
    """Parse an integer and reject values outside an explicit safe range."""
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise AttackError("%s must be an integer" % name) from exc
    if parsed < minimum or parsed > maximum:
        raise AttackError(
            "%s must be between %d and %d" % (name, minimum, maximum)
        )
    return parsed


def bounded_float(value: object, name: str, minimum: float, maximum: float) -> float:
    """Parse a float and reject values outside an explicit safe range."""
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise AttackError("%s must be a number" % name) from exc
    if parsed < minimum or parsed > maximum:
        raise AttackError(
            "%s must be between %s and %s" % (name, minimum, maximum)
        )
    return parsed


def effective_concurrency(requested: int, per_worker: int = 1) -> int:
    """Clamp worker count to the process's current descriptor budget."""
    worker_count = bounded_int(requested, "concurrency", 1, MAX_CONCURRENCY)
    if resource is None:
        return worker_count
    try:
        soft_limit, _hard_limit = resource.getrlimit(resource.RLIMIT_NOFILE)
    except (OSError, ValueError):
        return worker_count
    if soft_limit in (-1, getattr(resource, "RLIM_INFINITY", -1)):
        return worker_count
    available = max(1, int(soft_limit) - 32)
    return max(1, min(worker_count, available // max(1, per_worker)))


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
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return True
    return not parsed.is_global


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


def load_user_agents() -> List[str]:
    """Load the shared User-Agent list independently of the current directory."""
    fallback = [
        "Mozilla/5.0 (X11; Linux x86_64; rv:135.0) "
        "Gecko/20100101 Firefox/135.0"
    ]
    agents_file = Path(__file__).resolve().parents[2] / "core" / "txt" / "user-agents.txt"
    try:
        with agents_file.open("r", encoding="utf-8", errors="replace") as handle:
            agents = [line.strip() for line in handle if line.strip()]
        return agents or fallback
    except OSError:
        return fallback


def wait_or_stop(stop_event: threading.Event, seconds: float) -> bool:
    """Wait for a duration, returning False as soon as cancellation is set."""
    if seconds <= 0:
        return not stop_event.is_set()
    return not stop_event.wait(seconds)


def close_socket(sock: Optional[socket.socket]) -> None:
    """Close a socket without masking the operation that was being performed."""
    if sock is None:
        return
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        sock.close()
    except OSError:
        pass


class SocketRegistry:
    """Track live sockets so cancellation can interrupt blocked I/O."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sockets = set()

    def register(self, sock: socket.socket) -> None:
        with self._lock:
            self._sockets.add(sock)

    def unregister(self, sock: Optional[socket.socket]) -> None:
        if sock is None:
            return
        with self._lock:
            self._sockets.discard(sock)

    def close_all(self) -> None:
        with self._lock:
            sockets = list(self._sockets)
            self._sockets.clear()
        for sock in sockets:
            close_socket(sock)


class AttackStats:
    """Thread-safe counters shared by an attack's workers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._values: Dict[str, int] = {}

    def increment(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self._values[name] = self._values.get(name, 0) + amount

    def get(self, name: str) -> int:
        with self._lock:
            return self._values.get(name, 0)

    def snapshot(self) -> Dict[str, int]:
        with self._lock:
            return dict(self._values)


def run_bounded_workers(
    worker: Callable[[int, threading.Event, AttackStats], None],
    workers: int,
    duration: float,
    stats: Optional[AttackStats] = None,
    name: str = "UFONet-HTTP",
    socket_registry: Optional[SocketRegistry] = None,
) -> Tuple[AttackStats, float]:
    """Run worker threads until the duration expires, then stop them cleanly."""
    worker_count = effective_concurrency(workers)
    run_seconds = bounded_float(duration, "duration", 0.1, MAX_DURATION)
    attack_stats = stats or AttackStats()
    stop_event = threading.Event()
    started = time.monotonic()
    threads: List[threading.Thread] = []

    for worker_id in range(worker_count):
        thread = threading.Thread(
            target=worker,
            args=(worker_id, stop_event, attack_stats),
            name="%s-%d" % (name, worker_id),
            daemon=True,
        )
        thread.start()
        threads.append(thread)

    stop_event.wait(run_seconds)
    stop_event.set()
    if socket_registry is not None:
        socket_registry.close_all()

    deadline = time.monotonic() + SHUTDOWN_GRACE
    for thread in threads:
        remaining = max(0.0, deadline - time.monotonic())
        thread.join(timeout=remaining)

    elapsed = time.monotonic() - started
    return attack_stats, elapsed


def format_rate(count: int, elapsed: float) -> float:
    """Return a safe request/reset rate for reports."""
    if elapsed <= 0:
        return 0.0
    return float(count) / elapsed
