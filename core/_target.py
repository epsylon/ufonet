#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
from urllib.parse import urlparse

def target_host_port(target):
    # host and port from a target; port from host:port, else from the scheme
    t = str(target).strip()
    if '://' not in t:
        t = 'http://' + t
    u = urlparse(t)
    host = u.hostname or t
    try:
        port = u.port
    except ValueError:
        port = None
    if port is None:
        port = 443 if u.scheme == 'https' else 80
    return host, port
