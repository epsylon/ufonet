"""Headless anti-detection browser client for the dorking system.

Talks to a `camofox-browser <https://github.com/jo-inc/camofox-browser>`_
server (a REST wrapper around Camoufox, a Firefox fork with C++-level
fingerprint spoofing). Plain HTTP dorking gets blocked or served bot-shaped
results; the browser engine renders the page like a real user, which is what
makes Google/Bing/Cloudflare-protected searches usable again.

The server is OPTIONAL: every dorking path that used plain requests keeps
working, and this client degrades to "engine unavailable" (never a crash) when
no server answers on the port.

Usage::

    git clone https://github.com/jo-inc/camofox-browser && cd camofox-browser
    npm install && npm start        # -> http://localhost:9377

Then:  ./ufonet -s 'proxy.php?url=' --engine camofox

Only ``requests`` is used (already a dependency), with bounded timeouts.
"""

from __future__ import annotations

import logging
from urllib.parse import urlparse

import requests

LOG = logging.getLogger("ufonet.browser")

DEFAULT_BROWSER_URL = "http://127.0.0.1:9377"
SEARCH_MACROS = {
    "google": "@google_search",
    "bing": "@bing_search",
    "duck": "@duckduckgo_search",
    "brave": "@brave_search",
}
CAMOFOX_MACROS = ("@google_search", "@bing_search", "@duckduckgo_search",
                  "@brave_search", "@yahoo_search", "@yandex_search")


class BrowserError(Exception):
    """The browser server could not be reached or answered unusably."""


class Camofox:
    """Minimal client for the camofox-browser REST API."""

    def __init__(self, base_url: str = DEFAULT_BROWSER_URL, access_key: str = "",
                 timeout: float = 60.0, session: requests.Session | None = None) -> None:
        self.base_url = (base_url or DEFAULT_BROWSER_URL).rstrip("/")
        self.access_key = access_key or ""
        self.timeout = timeout
        self._session = session or requests.Session()
        self._tabs: list[str] = []

    # -- plumbing ------------------------------------------------------------
    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.access_key:
            headers["Authorization"] = "Bearer " + self.access_key
        return headers

    def _post(self, path: str, payload: dict) -> dict:
        try:
            response = self._session.post(
                self.base_url + path, json=payload, timeout=self.timeout,
                headers=self._headers())
        except requests.RequestException as exc:
            raise BrowserError(type(exc).__name__ + " on " + path) from exc
        if response.status_code >= 300:
            raise BrowserError("HTTP %d on %s" % (response.status_code, path))
        try:
            return response.json()
        except ValueError as exc:
            raise BrowserError("non-JSON reply on %s" % path) from exc

    def _get(self, path: str) -> dict:
        try:
            response = self._session.get(
                self.base_url + path, timeout=self.timeout, headers=self._headers())
        except requests.RequestException as exc:
            raise BrowserError(type(exc).__name__ + " on " + path) from exc
        if response.status_code >= 300:
            raise BrowserError("HTTP %d on %s" % (response.status_code, path))
        try:
            return response.json()
        except ValueError as exc:
            raise BrowserError("non-JSON reply on %s" % path) from exc

    # -- health ----------------------------------------------------------------
    def healthy(self) -> bool:
        try:
            return self._get("/health").get("status") in ("ok", True)
        except (BrowserError, requests.RequestException):
            return False

    # -- tabs ------------------------------------------------------------------
    def create_tab(self, url: str = "about:blank", user: str = "ufonet") -> str:
        data = self._post("/tabs", {"userId": user, "sessionKey": "dork", "url": url})
        tab_id = data.get("tabId") or data.get("id") or data.get("tab", {}).get("id")
        if not tab_id:
            raise BrowserError("the browser server did not return a tab id")
        self._tabs.append(str(tab_id))
        return str(tab_id)

    def navigate(self, tab_id: str, url: str = "", macro: str = "",
                 query: str = "") -> dict:
        payload: dict[str, str] = {"userId": "ufonet"}
        if macro:
            payload["macro"] = macro
            if query:
                payload["query"] = query
        elif url:
            payload["url"] = url
        else:
            raise BrowserError("navigate needs a url or a macro+query")
        return self._post("/tabs/%s/navigate" % tab_id, payload)

    def links(self, tab_id: str) -> list[str]:
        data = self._get("/tabs/%s/links?userId=ufonet" % tab_id)
        raw = data.get("links", data if isinstance(data, list) else [])
        out: list[str] = []
        for item in raw or []:
            href = item.get("href") if isinstance(item, dict) else item
            if isinstance(href, str) and href.startswith(("http://", "https://")):
                out.append(href)
        return out

    def close_tab(self, tab_id: str) -> None:
        try:
            self._session.delete(self.base_url + "/tabs/" + str(tab_id),
                                 timeout=self.timeout, headers=self._headers())
        except requests.RequestException:
            pass
        if str(tab_id) in self._tabs:
            self._tabs.remove(str(tab_id))

    def close_all(self) -> None:
        for tab_id in list(self._tabs):
            self.close_tab(tab_id)

    # -- dorking ---------------------------------------------------------------
    def search_links(self, query: str, engine: str = "google", limit: int = 30) -> list[str]:
        """Run a search macro and return the result links."""
        macro = SEARCH_MACROS.get((engine or "google").lower(), "@google_search")
        tab_id = self.create_tab()
        try:
            self.navigate(tab_id, macro=macro, query=query)
            return self.links(tab_id)[:limit]
        finally:
            self.close_tab(tab_id)

    def page_links(self, url: str, limit: int = 30) -> list[str]:
        """Open a URL and return its links (one tab, closed afterwards)."""
        tab_id = self.create_tab(url=url)
        try:
            return self.links(tab_id)[:limit]
        finally:
            self.close_tab(tab_id)


def google_redirect_target(url: str) -> str | None:
    """Un-wrap a ``google.com/url?q=<real>`` redirect link.

    Google serves many result links through this redirector, so the zombie URL
    a dorking run should test is the ``q`` value, not the redirect itself.
    Returns None when the URL is not a Google redirect.
    """
    try:
        parsed = urlparse(url)
    except ValueError:
        return None
    host = (parsed.hostname or "").lower()
    if not host.endswith("google.com") and not host.endswith("google.co.uk"):
        return None
    if not parsed.path.startswith("/url"):
        return None
    from urllib.parse import parse_qs
    targets = parse_qs(parsed.query).get("q", [])
    if not targets or not targets[0].startswith(("http://", "https://")):
        return None
    return targets[0]


__all__ = [
    "Camofox",
    "BrowserError",
    "DEFAULT_BROWSER_URL",
    "SEARCH_MACROS",
    "google_redirect_target",
]