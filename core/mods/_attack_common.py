#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import ipaddress, socket, threading, time
from pathlib import Path
from urllib.parse import urlsplit
try:
    import resource
except ImportError:
    resource = None

MAX_DURATION = 3600
MAX_CONCURRENCY = 512
DEFAULT_CONCURRENCY = 32
DEFAULT_CONNECT_TIMEOUT = 10.0
SHUTDOWN_GRACE = 5.0

class AttackError(ValueError):
    pass

def bounded_int(value, name, minimum, maximum):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise AttackError("%s must be an integer" % name)
    if parsed < minimum or parsed > maximum:
        raise AttackError("%s must be between %d and %d" % (name, minimum, maximum))
    return parsed

def bounded_float(value, name, minimum, maximum):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise AttackError("%s must be a number" % name)
    if parsed < minimum or parsed > maximum:
        raise AttackError("%s must be between %s and %s" % (name, minimum, maximum))
    return parsed

def effective_concurrency(requested, per_worker=1):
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

def load_user_agents():
    fallback = ["Mozilla/5.0 (X11; Linux x86_64; rv:135.0) Gecko/20100101 Firefox/135.0"]
    agents_file = Path(__file__).resolve().parents[2] / "core" / "txt" / "user-agents.txt"
    try:
        with agents_file.open("r", encoding="utf-8", errors="replace") as handle:
            agents = [line.strip() for line in handle if line.strip()]
        return agents or fallback
    except OSError:
        return fallback

def close_socket(sock):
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

def wait_or_stop(stop_event, seconds):
    if seconds <= 0:
        return not stop_event.is_set()
    return not stop_event.wait(seconds)

class SocketRegistry:
    def __init__(self):
        self._lock = threading.Lock()
        self._sockets = set()
    def register(self, sock):
        with self._lock:
            self._sockets.add(sock)
    def unregister(self, sock):
        if sock is None:
            return
        with self._lock:
            self._sockets.discard(sock)
    def close_all(self):
        with self._lock:
            sockets = list(self._sockets)
            self._sockets.clear()
        for sock in sockets:
            close_socket(sock)

class AttackStats:
    def __init__(self):
        self._lock = threading.Lock()
        self._values = {}
    def increment(self, name, amount=1):
        with self._lock:
            self._values[name] = self._values.get(name, 0) + amount
    def reserve(self, name, limit):
        with self._lock:
            current = self._values.get(name, 0)
            if current >= limit:
                return False
            self._values[name] = current + 1
            return True
    def get(self, name):
        with self._lock:
            return self._values.get(name, 0)
    def snapshot(self):
        with self._lock:
            return dict(self._values)

def run_bounded_workers(worker, workers, duration, stats=None, name="UFONet-Attack", socket_registry=None):
    worker_count = effective_concurrency(workers)
    run_seconds = bounded_float(duration, "duration", 0.1, MAX_DURATION)
    attack_stats = stats or AttackStats()
    stop_event = threading.Event()
    started = time.monotonic()
    threads = []
    for worker_id in range(worker_count):
        thread = threading.Thread(target=worker, args=(worker_id, stop_event, attack_stats), name="%s-%d" % (name, worker_id), daemon=True)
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

def format_rate(count, elapsed):
    if elapsed <= 0:
        return 0.0
    return float(count) / elapsed

def is_blocked_address(address):
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return True
    return not parsed.is_global

def resolve_addresses(host, port, allow_private=False, socktype=socket.SOCK_STREAM):
    try:
        records = socket.getaddrinfo(host, port, type=socktype)
    except socket.gaierror as exc:
        raise AttackError("could not resolve target: %s" % exc)
    addresses = []
    for family, _socktype, _proto, _canonname, sockaddr in records:
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue
        address = sockaddr[0]
        if not allow_private and is_blocked_address(address):
            raise AttackError("target resolves to a private, loopback, link-local, or otherwise special address (%s); use the explicit private-target opt-in for authorized lab testing" % address)
        record = (family, address)
        if record not in addresses:
            addresses.append(record)
    if not addresses:
        raise AttackError("target did not resolve to a usable address")
    return addresses

def parse_host_port(target, default_port=80):
    raw = str(target or "").strip()
    if not raw:
        raise AttackError("target is empty")
    if any(ord(char) < 32 or ord(char) == 127 for char in raw):
        raise AttackError("target contains control characters")
    candidate = raw if "://" in raw else "//" + raw
    parsed = urlsplit(candidate)
    host = parsed.hostname
    try:
        port = parsed.port
    except ValueError as exc:
        raise AttackError("invalid target port: %s" % exc)
    if not host:
        raise AttackError("target does not contain a hostname")
    if port is None:
        port = default_port
    if not 1 <= int(port) <= 65535:
        raise AttackError("target port must be between 1 and 65535")
    return host, int(port)
