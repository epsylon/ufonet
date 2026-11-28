#!/usr/bin/env python3
"""Settings module: count_lines() + frozen Settings defaults/BOTNET_FILES."""
import sys, os, tempfile, dataclasses

err = []

from core.settings import Settings, BOTNET_CATEGORIES, count_lines

HERE = os.path.dirname(os.path.abspath(__file__))

# 1. count_lines() on an existing file returns a positive int
n = count_lines(os.path.abspath(__file__))
if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
    err.append(f"count_lines(this test) returned {n!r} (expected positive int)")

# count_lines() must agree with the old len(f.readlines()) semantics
with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
    f.write("a\nb\nc")
    three = f.name
with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
    f.write("")
    zero = f.name
if count_lines(three) != 3:
    err.append(f"count_lines(3-line file) = {count_lines(three)}, expected 3")
if count_lines(zero) != 0:
    err.append(f"count_lines(empty file) = {count_lines(zero)}, expected 0")

# 2. count_lines() on a missing/unreadable path returns 0 and does not raise
for bad in ("no/such/file/here.txt", "/nonexistent/dir/x.txt", "", None, 42):
    try:
        v = count_lines(bad)
    except Exception as e:
        err.append(f"count_lines({bad!r}) raised {type(e).__name__}: {e}")
    else:
        if v != 0:
            err.append(f"count_lines({bad!r}) = {v!r}, expected 0")
os.unlink(three); os.unlink(zero)

# 3. Settings() instantiates with no arguments + BOTNET_FILES integrity
try:
    s = Settings()
except Exception as e:
    err.append(f"Settings() raised {type(e).__name__}: {e}")
    s = None

if s is not None:
    bf = s.BOTNET_FILES
    if not isinstance(bf, dict):
        err.append(f"BOTNET_FILES is {type(bf).__name__}, expected dict")
    if sorted(bf) != sorted(["zombies", "aliens", "droids", "ucavs",
                              "rpcs", "dnss", "ntps", "snmps"]):
        err.append(f"BOTNET_FILES keys wrong: {sorted(bf)}")
    for cat in BOTNET_CATEGORIES:
        expected = "botnet/" + {"zombies": "zombies", "aliens": "aliens",
                                "droids": "droids", "ucavs": "ucavs",
                                "rpcs": "rpcs", "dnss": "dns",
                                "ntps": "ntp", "snmps": "snmp"}[cat] + ".txt"
        if bf.get(cat) != expected:
            err.append(f"BOTNET_FILES[{cat!r}] = {bf.get(cat)!r}, expected {expected!r}")
    for cat, path in bf.items():
        attr = cat + "_file"
        if not hasattr(s, attr):
            err.append(f"Settings lacks attribute {attr} for category {cat}")
        elif getattr(s, attr) != path:
            err.append(f"BOTNET_FILES[{cat}]={path!r} != Settings.{attr}={getattr(s, attr)!r}")

    # frozen => immutable
    try:
        s.zombies_file = "other.txt"
        err.append("Settings is not frozen: attribute assignment was allowed")
    except dataclasses.FrozenInstanceError:
        pass
    except Exception as e:
        err.append(f"Settings assignment raised {type(e).__name__} instead of FrozenInstanceError")

    # 4. every path attribute is a str
    PATH_ATTRS = [
        "zombies_file", "aliens_file", "droids_file", "ucavs_file", "rpcs_file",
        "dnss_file", "ntps_file", "snmps_file", "humans_file", "dorks_file",
        "nodes_file", "globalnet_file", "links_file", "streams_file",
        "news_file", "tv_file", "missions_file", "board_file", "grid_file",
        "wargames_file", "agents_file", "motherships_file", "misc_file",
        "mothership_stats_file", "timeline_file", "examples_file",
        "mothershipname", "mothership_model_file",
        "default_mothership_name", "warping_path", "port", "crypto_key",
        "blackhole", "GIT_REPOSITORY", "GIT_REPOSITORY2", "github_zombies",
        "external_check_service1", "check_tor_url", "check_ip_service1",
        "check_ip_service2", "check_ip_service3", "referer",
    ]
    for attr in PATH_ATTRS:
        v = getattr(s, attr, None)
        if not isinstance(v, str):
            err.append(f"Settings.{attr} = {v!r} (expected str)")
    if not isinstance(s.warping_folder_permissions, int):
        err.append(f"warping_folder_permissions = {s.warping_folder_permissions!r} (expected int)")
    if s.warping_folder_permissions != 0o644:
        err.append(f"warping_folder_permissions = {s.warping_folder_permissions:#o}, expected 0o644")

    # defaults must match the values extracted from UFONet.__init__
    EXPECTED = {
        "zombies_file": "botnet/zombies.txt", "aliens_file": "botnet/aliens.txt",
        "droids_file": "botnet/droids.txt", "ucavs_file": "botnet/ucavs.txt",
        "rpcs_file": "botnet/rpcs.txt", "dnss_file": "botnet/dns.txt",
        "ntps_file": "botnet/ntp.txt", "snmps_file": "botnet/snmp.txt",
        "humans_file": "botnet/humans.txt", "dorks_file": "botnet/dorks.txt",
        "nodes_file": "data/nodes.txt", "globalnet_file": "data/globalnet.txt",
        "links_file": "data/links.txt", "streams_file": "data/streams.txt",
        "news_file": "data/news.txt", "tv_file": "data/tv.txt",
        "missions_file": "data/missions.txt", "board_file": "data/board.txt",
        "grid_file": "data/grid.txt", "wargames_file": "data/wargames.txt",
        "agents_file": "core/txt/user-agents.txt",
        "motherships_file": "core/txt/motherships.txt",
        "misc_file": "core/txt/misc.txt",
        "mothership_stats_file": "core/json/stats.json",
        "timeline_file": "docs/VERSION", "examples_file": "docs/examples.txt",
        "mothershipname": "core/txt/shipname.txt",
        "mothership_model_file": "core/txt/model.txt",
        "default_mothership_name": "l4m3r-lulz/0\n",
        "warping_path": "/var/www/ufonet", "port": "8080",
        "crypto_key": "U-NATi0n!", "blackhole": "46.163.118.220",
        "GIT_REPOSITORY": "https://code.03c8.net/epsylon/ufonet",
        "GIT_REPOSITORY2": "https://github.com/epsylon/ufonet",
        "github_zombies": "https://raw.githubusercontent.com/epsylon/ufonet/master/botnet/",
        "external_check_service1": "https://www.isitdownrightnow.com/check.php?domain=",
        "check_tor_url": "https://check.torproject.org/",
        "check_ip_service1": "https://api.ipify.org",
        "check_ip_service2": "https://icanhazip.com",
        "check_ip_service3": "https://ifconfig.me/ip",
        "referer": "",
    }
    for attr, expected in EXPECTED.items():
        got = getattr(s, attr)
        if got != expected:
            err.append(f"Settings.{attr} = {got!r}, expected {expected!r}")
    if s.expire_timing != 30:
        err.append(f"expire_timing = {s.expire_timing!r}, expected 30")

print(f"count_lines(test.py) = {n}")
print(f"settings attributes checked: {len(EXPECTED)}")
print(f"botnet categories: {len(BOTNET_CATEGORIES)} -> BOTNET_FILES entries: {len(s.BOTNET_FILES) if s is not None else 'n/a'}")
for e in err:
    print("FAIL:", e)
sys.exit(0 if not err else 1)