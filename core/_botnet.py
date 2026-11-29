#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import ipaddress, os

PLACEHOLDER_NETS = [
    ipaddress.ip_network("203.0.113.0/24"),
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
]

def is_placeholder(entry):
    s = entry.strip()
    if not s:
        return True
    if s.startswith('<TBD:') and s.endswith('>'):
        return True
    if s.startswith(('http://', 'https://')):
        from urllib.parse import urlparse
        host = urlparse(s).hostname or ''
    else:
        host = s.split(':', 1)[0].split('/', 1)[0]
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    for net in PLACEHOLDER_NETS:
        if ip in net:
            return True
    return False

def load_botnet_file(path):
    if not os.path.exists(path):
        return [], False, False
    with open(path, encoding='utf-8', errors='replace') as f:
        entries = [l.strip() for l in f.readlines() if l.strip()]
    if not entries:
        return [], True, False
    all_placeholder = all(is_placeholder(e) for e in entries)
    return entries, False, all_placeholder

GUIDANCE = {
    "open-redirect": "Find real 'zombies' via dorking: ./ufonet -s 'page.php?url='  (or --auto-search / --sd botnet/dorks.txt)",
    "dns":           "Use any public open DNS resolver (1.1.1.1, 8.8.8.8) or a known recursive server in your scope.",
    "ntp":           "Use pool.ntp.org, time.cloudflare.com, time.google.com, or a misconfigured NTPv2 server in your scope.",
    "snmp":          "Scan UDP/161 in your authorized scope (community='public'). Dorking will NOT find these.",
    "memcached":     "Scan UDP/11211 in your authorized scope (e.g. masscan/zmap). Dorking will NOT find these.",
    "cldap":         "Scan UDP/389 in your authorized scope (Active Directory hosts replying to anonymous searchRequest). Dorking will NOT find these.",
    "ssdp":          "Scan UDP/1900 in your authorized scope (UPnP-exposed routers). Dorking will NOT find these.",
    "chargen":       "Extremely rare today. Scan UDP/19 in your authorized scope. Dorking will NOT find these.",
    "qotd":          "Extremely rare today. Scan UDP/17 in your scope. Dorking will NOT find these.",
    "tftp":          "Scan UDP/69 in your authorized scope. Dorking will NOT find these.",
    "wsdisco":       "Scan UDP/3702 in your scope (printers, IP cameras). Dorking will NOT find these.",
    "coap":          "Scan UDP/5683 in your scope (IoT). Dorking will NOT find these.",
    "mssql":         "Scan UDP/1434 in your scope (SQL Server browser). Dorking will NOT find these.",
    "arms":          "Scan UDP/3283 in your scope (Apple Remote Desktop). Dorking will NOT find these.",
    "plex":          "Scan UDP/32414 in your scope (Plex GDM). Dorking will NOT find these.",
    "netbios":       "Scan UDP/137 in your scope. Dorking will NOT find these.",
    "ripv1":         "Scan UDP/520 in your scope (legacy router). Dorking will NOT find these.",
    "middlebox":     "Identify censorship middleboxes via probing (CN/IR/RU/etc.). See the Geneva paper. Dorking will NOT find these.",
    "reflector":     "Populate with real reflectors from your authorized scope. Dorking does NOT usually find these protocols.",
}

def warn_placeholders(label, file_path, kind="reflector"):
    """Say a roster is unusable AND how to fill it.

    The kind is the key into GUIDANCE; without that the operator only learns
    that something was skipped, not that e.g. a UDP/161 reflector has to be
    scanned and cannot be dorked for. The roster's own '<TBD:...>' marker is
    echoed when there is one, because that is what the file itself asks for.
    """
    name = os.path.basename(file_path)
    print("[Info] [AI] [" + label + "] No real entries in botnet/" + name + " -> [Skipping]")
    hint = guidance_for(name, kind)
    if hint:
        print("[Info] [AI] [" + label + "] To fill botnet/" + name + ": " + hint)


# what each roster wants on every line, so a hint can name it
PLACEHOLDER_MARKERS = {
    "zombies.txt": "an open-redirect vector (page.php?url=...) found by dorking",
    "aliens.txt": "a POST-accepting open redirect",
    "droids.txt": "a validator-style open redirect (validator?uri=...)",
    "rpcs.txt": "a site exposing xmlrpc.php with pingback.ping",
    "ucavs.txt": "a url-checker service (an external reachability prober)",
    "humans.txt": "a candidate open redirect to test and promote",
    "dorks.txt": "a dork per line: 'page.php?url='",
    "dns.txt": "an open DNS resolver (1.1.1.1, 8.8.8.8, or one in your scope)",
    "ntp.txt": "an NTP server answering monlist/readvar (pool.ntp.org, or one in your scope)",
    "snmp.txt": "a UDP/161 reflector with community 'public'",
    "memcached.txt": "a UDP/11211 reflector answering 'stats'",
    "cldap.txt": "a UDP/389 CLDAP reflector (Active Directory)",
    "ssdp.txt": "a UDP/1900 UPnP reflector (router, camera)",
    "chargen.txt": "a UDP/19 chargen reflector (rare today)",
    "qotd.txt": "a UDP/17 quote-of-the-day reflector (rare today)",
    "tftp.txt": "a UDP/69 TFTP reflector",
    "wsdisco.txt": "a UDP/3702 WS-Discovery reflector (printer, camera)",
    "coap.txt": "a UDP/5683 CoAP reflector (IoT)",
    "mssql.txt": "a UDP/1434 SQL Server browser reflector",
    "arms.txt": "a UDP/3283 Apple Remote Desktop reflector",
    "plex.txt": "a UDP/32414 Plex GDM reflector",
    "netbios.txt": "a UDP/137 NetBIOS name service reflector",
    "ripv1.txt": "a UDP/520 RIP v1 reflector (legacy router)",
    "middlebox.txt": "a TCP/80 middlebox endpoint you can probe",
}


def guidance_for(name, kind):
    """The actionable text for one roster: its GUIDANCE entry plus its marker."""
    parts = []
    marker = PLACEHOLDER_MARKERS.get(os.path.basename(name))
    if marker:
        parts.append("each line is " + marker)
    text = GUIDANCE.get(kind)
    if text:
        parts.append(text)
    if kind == "open-redirect" and not text:
        parts.append("start with: ./ufonet -s 'page.php?url='  (or --auto-search)")
    return " -- ".join(parts)


def roster_for(label, path, kind="reflector", quiet=False):
    """Load one roster and tell the operator how to fill it when it is unusable.

    Returns ``(entries, usable)``. A missing file, an empty file and a roster
    that is nothing but '<TBD:...>' placeholders are all reported with the same
    actionable hint, instead of the three different behaviours they had before
    (``open()`` crashing on a missing file, a silent skip for an empty one, and
    a skip with no hint for the placeholder case).
    """
    name = os.path.basename(path)
    if not os.path.exists(path):
        if not quiet:
            print("[Info] [AI] [" + label + "] botnet/" + name + " is missing -> [Skipping]")
            hint = guidance_for(name, kind)
            if hint:
                print("[Info] [AI] [" + label + "] To fill botnet/" + name + ": " + hint)
        return [], False
    entries, empty, all_placeholder = load_botnet_file(path)
    if empty:
        if not quiet:
            print("[Info] [AI] [" + label + "] botnet/" + name + " is empty -> [Skipping]")
            hint = guidance_for(name, kind)
            if hint:
                print("[Info] [AI] [" + label + "] To fill botnet/" + name + ": " + hint)
        return [], False
    if all_placeholder:
        warn_placeholders(label, path, kind=kind)
        return [], False
    real = [e for e in entries if not is_placeholder(e)]
    if not real:
        warn_placeholders(label, path, kind=kind)
        return [], False
    return real, True
