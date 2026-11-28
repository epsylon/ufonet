#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
from __future__ import annotations

from dataclasses import dataclass

# botnet categories that are counted/loaded by the core (see core/options.py)
BOTNET_CATEGORIES: tuple[str, ...] = ("zombies", "aliens", "droids", "ucavs", "rpcs", "dnss", "ntps", "snmps")

def count_lines(path: str) -> int:
    """Return the number of lines of *path* (as an int).

    Replaces the old inline `len(f.readlines())` counting helpers
    (see core/options.py `extract_*()`).

    BUG FIX: those helpers returned the *string* "broken!" when the file
    was missing or unreadable. Callers then did `int("broken!")` (or used
    the value as a number) and crashed with a ValueError/TypeError. A
    missing source is not a fatal condition: it simply means "no entries",
    so this returns the integer 0 instead.

    Never raises: returns 0 when the path does not exist, cannot be read,
    is not a string or cannot be decoded.
    """
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return sum(1 for _ in f)
    except (OSError, UnicodeError, TypeError, ValueError): # missing/unreadable file, bad path type
        return 0

@dataclass(frozen=True)
class Settings:
    """Static configuration of UFONet: paths and runtime defaults.

    Extracted from the hardcoded assignments in `UFONet.__init__`
    (core/main.py, lines ~76-175). Paths are relative to the project
    root, so existing CLI invocations keep working unchanged.
    """

    # --- [Botnet] source paths ----------------------------------------------
    zombies_file: str = 'botnet/zombies.txt' # set source path to retrieve [Zombies]
    aliens_file: str = 'botnet/aliens.txt' # set source path to retrieve [Aliens]
    droids_file: str = 'botnet/droids.txt' # set source path to retrieve [Droids]
    ucavs_file: str = 'botnet/ucavs.txt' # set source path to retrieve 'ucavs'
    rpcs_file: str = 'botnet/rpcs.txt' # set source path to retrieve 'rpcs'
    dnss_file: str = 'botnet/dns.txt' # set source path to retrieve [DNSs]
    ntps_file: str = 'botnet/ntp.txt' # set source path to retrieve [NTPs]
    snmps_file: str = 'botnet/snmp.txt' # set source path to retrieve [SNMPs]
    humans_file: str = 'botnet/humans.txt' # set source path to retrieve 'humans'
    dorks_file: str = 'botnet/dorks.txt' # set source path to retrieve [Dorks]

    # --- [Blackhole] + misc data source paths -------------------------------
    nodes_file: str = "data/nodes.txt" # set source path to retrieve [Blackhole] [Community] [Nodes]
    globalnet_file: str = "data/globalnet.txt" # set source path to retrieve [Blackhole] [Globalnet]
    links_file: str = "data/links.txt" # set source path to retrieve [Blackhole] [Links]
    streams_file: str = "data/streams.txt" # set source path to retrieve [Blackhole] [Streams]
    news_file: str = "data/news.txt" # set source path to retrieve [Blackhole] [News]
    tv_file: str = "data/tv.txt" # set source path to retrieve [Blackhole] [TV]
    missions_file: str = "data/missions.txt" # set source path to retrieve [Blackhole] [Missions]
    board_file: str = "data/board.txt" # set source path to retrieve [Blackhole] [Board]
    grid_file: str = "data/grid.txt" # set source path to retrieve [Blackhole] [Grid]
    wargames_file: str = "data/wargames.txt" # set source path to retrieve [Blackhole] [Wargames]

    # --- [Mothership] source paths ------------------------------------------
    agents_file: str = 'core/txt/user-agents.txt' # set source path to retrieve user-agents
    motherships_file: str = 'core/txt/motherships.txt' # set source path to retrieve mothership names
    misc_file: str = 'core/txt/misc.txt' # set source path to retrieve [Miscellania] cites
    mothership_stats_file: str = 'core/json/stats.json' # set source for mothership stats
    timeline_file: str = 'docs/VERSION' # set source for code releases
    examples_file: str = 'docs/examples.txt' # set source path to retrieve [Examples]
    mothershipname: str = 'core/txt/shipname.txt' # static mothership name/id file
    mothership_model_file: str = 'core/txt/model.txt' # set source for mothership model

    # --- runtime defaults ---------------------------------------------------
    default_mothership_name: str = 'l4m3r-lulz/0\n' # default mothership name
    warping_path: str = '/var/www/ufonet' # set source for warping path
    warping_folder_permissions: int = 0o644 # set permission for warping folder
    port: str = '8080' # default injection port
    crypto_key: str = 'U-NATi0n!' # default cryptkey
    blackhole: str = '46.163.118.220' # default download/upload zombies [Blackhole] [Server]
    GIT_REPOSITORY: str = 'https://code.03c8.net/epsylon/ufonet' # oficial code source [OK! 22/12/2018]
    GIT_REPOSITORY2: str = 'https://github.com/epsylon/ufonet' # mirror source [since: 04/06/2018]
    github_zombies: str = 'https://raw.githubusercontent.com/epsylon/ufonet/master/botnet/' # default [RAW] download/upload zombies [Blackhole] [GitHub] [DIY]
    external_check_service1: str = 'https://www.isitdownrightnow.com/check.php?domain='
    check_tor_url: str = 'https://check.torproject.org/'
    check_ip_service1: str = 'https://api.ipify.org'
    check_ip_service2: str = 'https://icanhazip.com'
    check_ip_service3: str = 'https://ifconfig.me/ip'
    expire_timing: int = 30 # default expiring time per round
    referer: str = '' # black magic (default HTTP 'Referer' header)

    @property
    def BOTNET_FILES(self) -> dict[str, str]:
        """dict of botnet category -> source path (the 8 attackable categories)."""
        return {
            "zombies": self.zombies_file,
            "aliens": self.aliens_file,
            "droids": self.droids_file,
            "ucavs": self.ucavs_file,
            "rpcs": self.rpcs_file,
            "dnss": self.dnss_file,
            "ntps": self.ntps_file,
            "snmps": self.snmps_file,
        }

__all__ = ["Settings", "BOTNET_CATEGORIES", "count_lines"]