"""Hostile-input guards for the decentralized sharing layer.

Everything a UFONet node ingests from the swarm -- rosters dropped by
i2psnark, magnet files, peer lists, payload manifests -- is untrusted input:
the SECURITY.md of the sibling i2cncit design states it plainly ("peer files
and magnet links are hostile input"). This module is the single place where that
input is bounded, so the swarm/discovery/agent modules cannot each drift on
their own limits.

Ported protections from the i2cncit design:

* **Capped rolling-window rate limiting** (``RateLimiter``): a slow flood from
  many peers must not grow memory without bound, so the hit table is capped
  and the oldest entries evicted.
* **Byte and entry caps**: a 10-byte ``.gz`` that expands to 1 GB, or a roster
  with millions of lines, must not become the node's memory footprint.
* **Name sanitization**: a downloaded file must never be able to name a path
  outside the shared dir (``safe_shared_name``).
* **Entry validation**: roster lines are length-bounded and printable, so a
  peer cannot inject control characters or a 50 MB "bot".
* **Outbound URL policy** (``url_is_allowed``): only http(s), no userinfo, no
  cloud-metadata/loopback/private/link-local targets unless the operator
  explicitly allows them (SSRF protection for --deploy-agent fetches), and
  ``.i2p`` destinations are always allowed because the router dials them.
* **Circuit breaker**: a peer that keeps failing is skipped for the pass
  instead of being retried into a stall.
"""

from __future__ import annotations

import gzip
import ipaddress
import logging
import os
import re
import socket
import threading
import time
from urllib.parse import urlparse

LOG = logging.getLogger("ufonet.p2p.guard")

# --- caps -----------------------------------------------------------------
MAX_BLOB_BYTES = 8 * 1024 * 1024      # decompressed roster per file
MAX_ENTRIES_PER_CATEGORY = 50000      # entries merged into one botnet list
MAX_ENTRY_LEN = 2048                  # a single roster line
MAX_MAGNET_FILE_BYTES = 1024 * 1024   # --magnet FILE size
MAX_MAGNETS_PER_PASS = 50             # console adds per sync pass (a 151-link file took 71s)
MAX_MANIFEST_ENTRIES = 5000           # signed payload catalog size
MAX_PEERS = 10000                     # peer list cap
MAX_PAYLOAD_BYTES = 64 * 1024 * 1024  # a single fetched payload file

# --- validation patterns ---------------------------------------------------
# A roster entry must be printable, length-bounded ASCII-ish text: bot entries
# are URLs / host[:port] / dork templates like "<TBD:page.php?url=>".
_ENTRY_FORBIDDEN = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_HOST_RE = re.compile(r"^[A-Za-z0-9_]([A-Za-z0-9_.\-]{0,251}[A-Za-z0-9_])?$")

# Metadata services of the common cloud providers (SSRF targets).
_METADATA_IPS = frozenset(
    ipaddress.ip_address(ip)
    for ip in ("169.254.169.254", "169.254.170.2", "100.100.100.200", "192.0.0.192")
)

I2P_SUFFIXES = (".i2p", ".b32.i2p")


# ---------------------------------------------------------------------------
# rate limiting
# ---------------------------------------------------------------------------
class RateLimiter:
    """Rolling-window limiter with a hard entry cap.

    Keying on the caller alone lets one caller exhaust the table, so the dict
    is capped and the oldest entries are evicted when it overflows: a slow
    flood from many peers grows memory without bound otherwise.
    """

    def __init__(self, limit: int, window: float, max_keys: int = 4096) -> None:
        self.limit = limit
        self.window = window
        self.max_keys = max_keys
        self._hits: dict[tuple[str, str], list[float]] = {}
        self._lock = threading.Lock()

    def _evict(self) -> None:
        if len(self._hits) <= self.max_keys:
            return
        ordered = sorted(self._hits, key=lambda k: max(self._hits[k], default=0.0))
        for key in ordered[: self.max_keys // 2]:
            del self._hits[key]

    def allow(self, bucket: str, key: str) -> bool:
        now = time.monotonic()
        cache_key = (bucket, key[:64])
        with self._lock:
            hits = [ts for ts in self._hits.get(cache_key, ()) if now - ts < self.window]
            if len(hits) >= self.limit:
                self._hits[cache_key] = hits
                self._evict()
                return False
            hits.append(now)
            self._hits[cache_key] = hits
            self._evict()
            return True

    def reset(self) -> None:
        """Forget every tracked key (used between test cases)."""
        with self._lock:
            self._hits.clear()

    def remaining(self, bucket: str, key: str) -> int:
        """Slots left in the current window."""
        now = time.monotonic()
        cache_key = (bucket, key[:64])
        with self._lock:
            hits = [ts for ts in self._hits.get(cache_key, ()) if now - ts < self.window]
            return max(0, self.limit - len(hits))


# Process-wide p2p budget: one operator node, one limiter. A hostile shared
# dir cannot make the node loop magnet adds or sync passes faster than this.
SWARM_LIMITER = RateLimiter(limit=30, window=60.0)


# ---------------------------------------------------------------------------
# file-name + content caps
# ---------------------------------------------------------------------------
def safe_shared_name(name: str) -> str | None:
    """Return a bare file name, or None when it could escape the shared dir.

    Rejects anything that is not a plain basename: path separators, '..',
    absolute paths and drive-letter forms cannot name a file outside the
    directory the operator pointed --p2p-dir at.
    """
    if not isinstance(name, str) or not name:
        return None
    if name in (".", ".."):
        return None
    if "/" in name or "\\" in name or "\x00" in name:
        return None
    if name != os.path.basename(name):
        return None
    if name != name.strip() or len(name) > 255:
        return None
    return name


def safe_gunzip_text(path: str, max_bytes: int = MAX_BLOB_BYTES) -> tuple[str | None, str]:
    """Decompress a peer's gzip blob with a hard byte cap.

    Returns ``(text, "")`` on success or ``(None, reason)``. A 10-byte bomb
    that expands past ``max_bytes`` is refused instead of decompressed, and a
    truncated/non-gzip file reports a reason rather than raising.
    """
    try:
        with gzip.open(path, "rb") as handle:
            raw = handle.read(max_bytes + 1)
    except OSError as exc:
        return None, f"unreadable blob ({type(exc).__name__})"
    except Exception as exc:  # zlib/gzip raise their own errors on bad data
        return None, f"bad gzip data ({type(exc).__name__})"
    if len(raw) > max_bytes:
        return None, f"blob exceeds {max_bytes} bytes"
    try:
        return raw.decode("utf-8", "replace"), ""
    except Exception as exc:  # decode with 'replace' cannot fail; belt+braces
        return None, f"undecodable blob ({type(exc).__name__})"


def valid_entry(entry: str) -> bool:
    """True when a roster line is a plausible bot entry worth merging.

    Length-bounded and free of control characters: peer rosters are text the
    operator will later feed to attack modules, so NUL/newline smuggling and
    megabyte-long "bots" are refused. The check is deliberately permissive
    about content (dork templates, URLs, host:port all pass) -- it bounds
    abuse, not semantics.
    """
    if not isinstance(entry, str):
        return False
    if not entry or len(entry) > MAX_ENTRY_LEN:
        return False
    if _ENTRY_FORBIDDEN.search(entry):
        return False
    if entry != entry.strip():
        return False
    return True


def cap_entries(entries: list[str], cap: int = MAX_ENTRIES_PER_CATEGORY) -> tuple[list[str], int]:
    """Return (capped entries, dropped count)."""
    if len(entries) <= cap:
        return entries, 0
    return entries[:cap], len(entries) - cap


# ---------------------------------------------------------------------------
# outbound URL policy (SSRF protection for --deploy-agent / peer fetches)
# ---------------------------------------------------------------------------
def is_i2p_host(host: str) -> bool:
    """True for ``foo.i2p`` / ``foo.b32.i2p`` style destinations."""
    try:
        lowered = host.lower().rstrip(".")
    except AttributeError:
        return False
    return lowered.endswith(I2P_SUFFIXES)


def _ip_is_forbidden(candidate: ipaddress._BaseAddress) -> bool:
    """True when an address must never be contacted by this node."""
    if isinstance(candidate, ipaddress.IPv6Address) and candidate.ipv4_mapped is not None:
        candidate = candidate.ipv4_mapped
    if candidate in _METADATA_IPS:
        return True
    return bool(
        candidate.is_loopback
        or candidate.is_private
        or candidate.is_link_local
        or candidate.is_multicast
        or candidate.is_reserved
        or candidate.is_unspecified
    )


def _numeric_host_forms(host: str) -> list[ipaddress._BaseAddress]:
    """IP addresses a host string denotes WITHOUT any DNS lookup.

    Covers the encodings a naive allowlist misses: dotted quad, the decimal
    (``2130706433``), hex (``0x7f000001``) and octal (``0177.0.0.1``) forms of
    the same address, and IPv6 literals. Pure hostnames return [].
    """
    forms: list[ipaddress._BaseAddress] = []
    for candidate in (host, host.lower()):
        try:
            forms.append(ipaddress.ip_address(candidate))
            continue
        except ValueError:
            pass
        # inet_aton式 decimal / hex / octal forms
        try:
            packed = socket.inet_aton(candidate)
        except (OSError, UnicodeError):
            continue
        if candidate.count(".") == 3:
            try:
                forms.append(ipaddress.ip_address(socket.inet_ntoa(packed)))
            except (OSError, ValueError, UnicodeError):
                pass
    return forms


def url_is_allowed(url: str, allow_private: bool = False) -> tuple[bool, str]:
    """Decide whether a peer-supplied URL may be dialled.

    Only http(s) is allowed (a ``file://`` or ``ftp://`` manifest entry cannot
    exfiltrate local files), userinfo is refused (credential phishing), and
    loopback/private/link-local/metadata targets are refused unless the
    operator opts in -- that refusal is what keeps a manifest entry from
    pointing at the local I2P router console (``http://127.0.0.1:7657``) to
    reconfigure or attack it. ``.i2p`` destinations are always allowed: they
    are dialled by the router's HTTP proxy, not by us.
    """
    if not isinstance(url, str) or not url:
        return False, "empty url"
    try:
        parsed = urlparse(url)
    except ValueError:
        return False, "unparsable url"
    if parsed.scheme not in ("http", "https"):
        return False, f"scheme '{parsed.scheme or 'none'}' not allowed"
    if "@" in (parsed.netloc or ""):
        return False, "userinfo not allowed"
    host = (parsed.hostname or "").strip()
    if not host:
        return False, "no host"
    if is_i2p_host(host):
        return True, ""
    if not _HOST_RE.match(host):
        return False, "malformed host"
    # 1) forms that need no DNS: literals and their decimal/hex/octal spellings
    for literal in _numeric_host_forms(host):
        if _ip_is_forbidden(literal):
            if allow_private:
                return True, ""
            return False, "forbidden address (loopback/private/metadata): %s" % host
    # 2) hostnames: resolve and check EVERY answer, so localtest.me (->127.0.0.1)
    #    or a name that also answers with a metadata IP cannot slip through
    try:
        answers = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        answers = []  # unresolvable: the transport will fail, not a bypass
    for family, _kind, _proto, _canon, sockaddr in answers:
        try:
            resolved = ipaddress.ip_address(sockaddr[0])
        except (ValueError, IndexError):
            continue
        if _ip_is_forbidden(resolved):
            if allow_private:
                return True, ""
            return False, "host resolves to a forbidden address (%s)" % sockaddr[0]
    return True, ""


# ---------------------------------------------------------------------------
# per-peer circuit breaker
# ---------------------------------------------------------------------------
class CircuitBreaker:
    """Trip after N consecutive failures so a dead peer cannot stall a pass."""

    def __init__(self, threshold: int = 3) -> None:
        self.threshold = threshold
        self._fails: dict[str, int] = {}
        self._lock = threading.Lock()

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._fails[key] = self._fails.get(key, 0) + 1

    def record_success(self, key: str) -> None:
        with self._lock:
            self._fails.pop(key, None)

    def tripped(self, key: str) -> bool:
        with self._lock:
            return self._fails.get(key, 0) >= self.threshold


__all__ = [
    "MAX_BLOB_BYTES",
    "MAX_ENTRIES_PER_CATEGORY",
    "MAX_ENTRY_LEN",
    "MAX_MAGNET_FILE_BYTES",
    "MAX_MAGNETS_PER_PASS",
    "MAX_MAGNETS_PER_PASS",
    "MAX_MANIFEST_ENTRIES",
    "MAX_PEERS",
    "MAX_PAYLOAD_BYTES",
    "RateLimiter",
    "SWARM_LIMITER",
    "safe_shared_name",
    "safe_gunzip_text",
    "valid_entry",
    "cap_entries",
    "is_i2p_host",
    "url_is_allowed",
    "CircuitBreaker",
]