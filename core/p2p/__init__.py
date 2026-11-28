#!/usr/bin/env python3
# -*- coding: utf-8 -*-"
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
from __future__ import annotations

"""Decentralized sharing layer for UFONet (peer-to-peer, torrents + I2P).

This package replaces the old "blackhole" bot-sharing mechanism, which shipped
zombie/botnet rosters as hardcoded gzip blobs from a single server over plain
HTTP. Nothing about that was decentralized: one IP address was the single point
of failure and of trust, and the addresses in it could be taken down or spoofed.

Instead, peers exchange bot rosters as **magnet torrents** through the I2P
router's bundled i2psnark web console, over the I2P overlay network. There is no
central server to point at and no roster host to seize; anyone running a router
can seed and anyone can fetch.

Modules here stay deliberately small and independently importable:

- :mod:`core.p2p.torrent` -- an i2psnark console client (CSRF nonce handling,
  console Authorization, readiness probes) plus magnet-link file parsing.

This ``__init__`` is docstring-only on purpose. Sibling modules will be added by
different authors over time, and re-exporting them here would create import-cycle
risk (and a needless import cost for callers that only want one of them). Import
the submodule you need directly, e.g.::

    from core.p2p.torrent import I2PRouter
"""