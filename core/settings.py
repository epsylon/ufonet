#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
from dataclasses import dataclass

def count_lines(path):
    try:
        with open(path) as f:
            return sum(1 for _ in f)
    except Exception:
        return 0

@dataclass(frozen=True)
class Settings:
    # botnet rosters
    zombies_file: str = "botnet/zombies.txt"
    aliens_file: str = "botnet/aliens.txt"
    droids_file: str = "botnet/droids.txt"
    ucavs_file: str = "botnet/ucavs.txt"
    rpcs_file: str = "botnet/rpcs.txt"
    dnss_file: str = "botnet/dns.txt"
    ntps_file: str = "botnet/ntp.txt"
    snmps_file: str = "botnet/snmp.txt"
    dorks_file: str = "botnet/dorks.txt"
    wafs_file: str = "botnet/wafs.txt"
    # core assets
    agents_file: str = "core/txt/user-agents.txt"
    motherships_file: str = "core/txt/motherships.txt"
    mothershipname: str = "core/txt/shipname.txt"
    mothership_model_file: str = "core/txt/model.txt"
    misc_file: str = "core/txt/misc.txt"
    mothership_stats_file: str = "core/json/stats.json"
    timeline_file: str = "docs/VERSION"
    examples_file: str = "docs/examples.txt"
    # runtime defaults
    referer: str = ""
    port: str = "8080"
    expire_timing: int = 30
    default_mothership_name: str = "l4m3r-lulz/0\n"
    # remote sources / check services
    GIT_REPOSITORY: str = "https://code.03c8.net/epsylon/ufonet"
    GIT_REPOSITORY2: str = "https://github.com/epsylon/ufonet"
    external_check_service1: str = "https://www.isitdownrightnow.com/check.php?domain="
    check_tor_url: str = "https://check.torproject.org/"
    check_ip_service1: str = "https://api.ipify.org"
    check_ip_service2: str = "https://icanhazip.com"
    check_ip_service3: str = "https://ifconfig.me/ip"

    @property
    def botnet_files(self):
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
