#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import ipaddress, random, socket, threading, time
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

def random_public_ip():
    try:
        from core.randomip import RandomIP
        return RandomIP()._generateip('')
    except Exception:
        return ".".join(str(random.randint(1, 254)) for _ in range(4))

class AttackConfig:
    def __init__(self, proxy=None, user_agent=None, referer=None, host=None,
                 xforw=False, xclient=False, timeout=None, retries=0,
                 threads=None, delay=0, rps=None, allow_private=False, workers=None):
        self.proxy = str(proxy).strip() if proxy else None
        self.user_agent = str(user_agent).strip() if user_agent else None
        self.referer = str(referer).strip() if referer else None
        self.host = str(host).strip() if host else None
        self.xforw = bool(xforw)
        self.xclient = bool(xclient)
        try:
            self.timeout = float(timeout) if timeout else None
        except (TypeError, ValueError):
            self.timeout = None
        try:
            self.retries = max(0, int(retries or 0))
        except (TypeError, ValueError):
            self.retries = 0
        try:
            self.threads = max(1, int(threads)) if threads else None
        except (TypeError, ValueError):
            self.threads = None
        try:
            self.delay = max(0.0, float(delay or 0))
        except (TypeError, ValueError):
            self.delay = 0.0
        try:
            self.rps = float(rps) if rps else None
        except (TypeError, ValueError):
            self.rps = None
        self.allow_private = bool(allow_private)
        try:
            self.workers = max(1, int(workers)) if workers else None
        except (TypeError, ValueError):
            self.workers = None

    @classmethod
    def from_options(cls, options):
        return cls(
            proxy=getattr(options, "proxy", None),
            user_agent=getattr(options, "agent", None),
            referer=getattr(options, "referer", None),
            host=getattr(options, "host", None),
            xforw=getattr(options, "xforw", False),
            xclient=getattr(options, "xclient", False),
            timeout=getattr(options, "timeout", None),
            retries=getattr(options, "retries", None),
            threads=getattr(options, "threads", None),
            delay=getattr(options, "delay", None),
            rps=getattr(options, "rps", None),
            allow_private=getattr(options, "allowprivate", False),
            workers=getattr(options, "networkers", None),
        )

    def proxies(self):
        if not self.proxy:
            return None
        return {"http": self.proxy, "https": self.proxy}

    def headers(self, extra=None):
        headers = dict(extra or {})
        if self.user_agent:
            headers["User-Agent"] = self.user_agent
        if self.referer:
            headers["Referer"] = self.referer
        if self.host:
            headers["Host"] = self.host
        if self.xforw:
            headers.setdefault("X-Forwarded-For", random_public_ip())
        if self.xclient:
            headers.setdefault("X-Client-IP", random_public_ip())
        return headers

    def connect_timeout(self, default=DEFAULT_CONNECT_TIMEOUT):
        if self.timeout and self.timeout > 0:
            return self.timeout
        return default

    def worker_count(self, default=DEFAULT_CONCURRENCY):
        return effective_concurrency(self.workers or self.threads or default)

    def pace(self, default=0.0):
        wait = 0.0
        if self.delay > 0:
            wait = max(wait, self.delay)
        if self.rps and self.rps > 0:
            wait = max(wait, 1.0 / self.rps)
        if wait <= 0:
            wait = default
        if wait > 0:
            time.sleep(wait)

def resolve_target_ip(target, allow_private=True):
    host = str(target or "").strip()
    if not host:
        raise AttackError("target is empty")
    try:
        ip = socket.gethostbyname(host)
    except Exception:
        ip = None
    if ip is None:
        try:
            import dns.resolver
            from core._dns_pool import random_resolvers
            resolver = dns.resolver.Resolver()
            resolver.nameservers = random_resolvers(2)
            netloc = urlsplit(host if "://" in host else "//" + host).netloc or host
            for record in resolver.resolve(netloc, "A"):
                ip = str(record)
                break
        except Exception:
            ip = host
    if not allow_private:
        try:
            parsed = ipaddress.ip_address(ip)
        except ValueError:
            parsed = None
        if parsed is not None and not parsed.is_global:
            raise AttackError("target resolves to a private, loopback, link-local, or otherwise special address (%s); use --allow-private for authorized lab testing" % ip)
    return ip
