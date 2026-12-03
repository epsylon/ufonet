#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shared primitives for UFONet's native attack modules.

The attack implementations built on top of this module are direct Python
ports.  They do not require, locate, or execute an external security
framework, and every one of them shares the same safety envelope:

  * bounded durations (1 - 3600 seconds),
  * bounded worker counts (1 - 512, clamped to the descriptor budget),
  * single-resolution targets (no DNS rebinding between check and connect),
  * private / loopback / link-local / cloud-metadata addresses rejected
    unless the operator explicitly opts in for authorized lab testing,
  * sockets registered so cancellation can always interrupt blocked I/O.

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

This file is part of UFONet and is distributed under the GNU General Public
License version 3 or later.
"""
from __future__ import annotations

import ipaddress
import socket
import threading
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

try:
    import resource
except ImportError:  # pragma: no cover - Windows compatibility
    resource = None

MAX_DURATION = 3600
MAX_CONCURRENCY = 512
DEFAULT_CONCURRENCY = 32
DEFAULT_CONNECT_TIMEOUT = 10.0
SHUTDOWN_GRACE = 5.0


class AttackError(ValueError):
    """Raised when an attack target or configuration is invalid."""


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


def wait_or_stop(stop_event: threading.Event, seconds: float) -> bool:
    """Wait for a duration, returning False as soon as cancellation is set."""
    if seconds <= 0:
        return not stop_event.is_set()
    return not stop_event.wait(seconds)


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

    def reserve(self, name: str, limit: int) -> bool:
        """Increment a counter only while it stays below ``limit``.

        Used by the count-based legacy weapons so concurrent workers never
        send more requests than the operator asked for.
        """
        with self._lock:
            current = self._values.get(name, 0)
            if current >= limit:
                return False
            self._values[name] = current + 1
            return True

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
    name: str = "UFONet-Attack",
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
    """Return a safe operation rate for reports."""
    if elapsed <= 0:
        return 0.0
    return float(count) / elapsed


def is_blocked_address(address: str) -> bool:
    """Return True when an address is private, loopback, link-local or special."""
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return True
    return not parsed.is_global


def resolve_addresses(
    host: str,
    port: int,
    allow_private: bool = False,
    socktype: int = socket.SOCK_STREAM,
) -> List[Tuple[int, str]]:
    """Resolve a host once and return the usable numeric addresses.

    The numeric addresses are returned so callers connect to the address they
    validated (no second DNS lookup, no DNS-rebinding window).  Private and
    special ranges require an explicit ``allow_private`` opt-in.
    """
    try:
        records = socket.getaddrinfo(
            host,
            port,
            type=socktype,
        )
    except socket.gaierror as exc:
        raise AttackError("could not resolve target: %s" % exc) from exc

    addresses: List[Tuple[int, str]] = []
    for family, _socktype, _proto, _canonname, sockaddr in records:
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue
        address = sockaddr[0]
        if not allow_private and is_blocked_address(address):
            raise AttackError(
                "target resolves to a private, loopback, link-local, or otherwise "
                "special address (%s); use the explicit private-target opt-in "
                "for authorized lab testing" % address
            )
        record = (family, address)
        if record not in addresses:
            addresses.append(record)
    if not addresses:
        raise AttackError("target did not resolve to a usable address")
    return addresses


def parse_host_port(target: str, default_port: int = 80) -> Tuple[str, int]:
    """Split a target into a hostname and a port.

    Accepts ``host``, ``host:port``, ``http://host[:port][/path]`` and
    ``https://host[:port][/path]``.  Bracketed IPv6 literals are supported.
    """
    raw = str(target or "").strip()
    if not raw:
        raise AttackError("target is empty")
    if any(ord(char) < 32 or ord(char) == 127 for char in raw):
        raise AttackError("target contains control characters")

    candidate = raw
    if "://" not in candidate:
        candidate = "//" + candidate

    parsed = urlsplit(candidate)
    host = parsed.hostname
    port = None
    try:
        port = parsed.port
    except ValueError as exc:
        raise AttackError("invalid target port: %s" % exc) from exc
    if not host:
        raise AttackError("target does not contain a hostname")
    if port is None:
        port = default_port
    if not 1 <= int(port) <= 65535:
        raise AttackError("target port must be between 1 and 65535")
    return host, int(port)
