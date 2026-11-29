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

import argparse
import math

from .settings import Settings, count_lines as _count_lines # single source of truth for paths/counting


_SETTINGS = Settings()
ZOMBIES_FILE = _SETTINGS.zombies_file # set source path to retrieve 'zombies'
ALIENS_FILE = _SETTINGS.aliens_file # set source path to retrieve 'aliens'
DROIDS_FILE = _SETTINGS.droids_file # set source path to retrieve 'droids'
UCAVS_FILE = _SETTINGS.ucavs_file # set source path to retrieve 'ucavs'
RPCS_FILE = _SETTINGS.rpcs_file # set source path to retrieve 'rpcs'
DNSS_FILE = _SETTINGS.dnss_file # set source path to retrieve 'dnss'
NTPS_FILE = _SETTINGS.ntps_file # set source path to retrieve 'ntps'
SNMPS_FILE = _SETTINGS.snmps_file # set source path to retrieve 'snmp'
DORKS_FILE = _SETTINGS.dorks_file # set source path to retrieve 'dorks'
NODES_FILE = _SETTINGS.nodes_file # set source path to retrieve 'nodes'
GLOBALNET_FILE = _SETTINGS.globalnet_file # set source path to retrieve 'globalnet'


def count_lines(path: str) -> int:
    """Retrieve the number of lines of a botnet/data source file.

    Delegates to core.settings.count_lines: the old inline helper returned the
    string "broken!" for a missing file, and every banner counter did
    int("broken!") -> ValueError on startup. A missing source means "0 entries".
    """
    return _count_lines(path)


def extract_sengines() -> int:
    sengines = ["Bing", "DuckDuckGo", "Brave", "Mojeek", "Yahoo", "Startpage", "Ecosia"]
    sengines = len(sengines)
    return sengines


def extract_tools() -> int:
    tools = ["CYPTER", "NETWORK", "XRAY", "WARPER", "INSPECTOR", "ABDUCTOR", "AI.BOTNET", "AI.GUI", "AI.STATS", "AI.EVASIVE", "BLACKHOLE", "AI.LINKS", "AI.STREAMS", "AI.BROWSER", "AI.GLOBALNET", "AI.GAMES"]
    tools = len(tools)
    return tools


def extra_tools() -> str:
    etools =  '\n     _> ABDUCTOR                     * Defensive Shield Detector'
    etools += '\n     _> AI.BOTNET                    * Intelligent Attack System'
    etools += '\n     _> AI.BROWSER                   * Private Sandbox Browser'
    etools += '\n     _> AI.EVASIVE                   * Automatic Evasion System'
    etools += '\n     _> AI.GAMES                     * Fun & Games Center'
    etools += '\n     _> AI.GEO                       * Geomapping System'
    etools += '\n     _> AI.GLOBAL_NET                * Global UFONET Network'
    etools += '\n     _> AI.LIBRARY                   * Public (data.Links) Library'
    etools += '\n     _> AI.STATS                     * Live Stats Reporter'
    etools += '\n     _> AI.STREAMING                 * Video (data.Streams) Player'
    etools += '\n     _> AI.WEB                       * Graphical User Web-Interface'
    etools += '\n     _> BLACKHOLE                    * Warper (p2p.Botnet) Generator'
    etools += '\n     _> CRYPTER                      * Telegram (crypto.Community) System'
    etools += '\n     _> INSPECTOR                    * Objective Scanning Crawler'
    etools += '\n     _> AI.NETWORK                   * Network (MACs, IPs) Reporter'
    etools += '\n     _> XRAY                         * Ultra-Fast Ports Scanner'
    return etools


def extract_weapons() -> int:
    weapons = ["FRAGGLE", "TACHYON", "MONLIST", "SMURF", "SNIPER",
               "MEMCACHED", "CHARGEN", "CLDAP", "SSDP", "QOTD", "TFTP", "WSDISCO", "COAP", "MSSQL", "ARMS", "PLEX", "NETBIOS", "RIPV1",
               "SPRAY", "MIDDLEBOX", "DBSTRESS",
               "LOIC", "LORIS", "SLOWREAD", "GOLDENEYE", "RAPIDRESET",
               "UFOSYN", "XMAS", "NUKE", "UFOACK", "UFORST", "FINFLOOD", "DROPER", "OVERLAP", "PINGER", "UFOUDP",
               "SACKPANIC", "GETBULK", "RUDY", "PIPELINE"]
    weapons = len(weapons)
    return weapons


def extra_weapons() -> str:
    eweapons  = '\n     _> FRAGGLE                      * [DDoS] UDP Amplificator'
    eweapons += '\n     _> TACHYON                      * [DDoS] DNS Amplificator'
    eweapons += '\n     _> MONLIST                      * [DDoS] NTP Amplificator'
    eweapons += '\n     _> SMURF                        * [DDoS] ICMP Amplificator'
    eweapons += '\n     _> SNIPER                       * [DDoS] SNMP Amplificator'
    eweapons += '\n     _> MEMCACHED                    * [DDoS] Memcached Amplificator (CRUSHER)'
    eweapons += '\n     _> CHARGEN                      * [DDoS] CharGen Amplificator (BLITZ)'
    eweapons += '\n     _> CLDAP                        * [DDoS] CLDAP Amplificator (SHADOW)'
    eweapons += '\n     _> SSDP                         * [DDoS] SSDP/UPnP Amplificator (PHANTOM)'
    eweapons += '\n     _> QOTD                         * [DDoS] QOTD Amplificator (ECHO)'
    eweapons += '\n     _> TFTP                         * [DDoS] TFTP Amplificator (RELAY)'
    eweapons += '\n     _> WSDISCO                      * [DDoS] WS-Discovery Amplificator (BEACON)'
    eweapons += '\n     _> COAP                         * [DDoS] CoAP/IoT Amplificator (PULSAR)'
    eweapons += '\n     _> MSSQL                        * [DDoS] MSSQL Resolution Amplificator (QUERY)'
    eweapons += '\n     _> ARMS                         * [DDoS] Apple Remote Desktop Amplificator (BITE)'
    eweapons += '\n     _> PLEX                         * [DDoS] Plex Media Amplificator (STREAM)'
    eweapons += '\n     _> NETBIOS                      * [DDoS] NetBIOS Amplificator (RELIC)'
    eweapons += '\n     _> RIPV1                        * [DDoS] RIPv1 Amplificator (LEGACY)'
    eweapons += '\n     _> SPRAY                        * [DDoS] TCP SYN Reflector'
    eweapons += '\n     _> MIDDLEBOX                    * [DDoS] TCP-Middlebox Amplificator (CENSORSHIP)'
    eweapons += '\n     _> DBSTRESS                     * [DDoS] HTTP-DB Stresser'
    eweapons += '\n     _> LOIC                         * [ DoS] HTTP-FAST Requester'
    eweapons += '\n     _> LORIS                        * [ DoS] HTTP-SLOW Requester'
    eweapons += '\n     _> SLOWREAD                     * [ DoS] HTTP Slow Read (MOLASSES)'
    eweapons += '\n     _> GOLDENEYE                    * [ DoS] HTTP Keep-Alive Layer-7 (METEOR)'
    eweapons += '\n     _> RAPIDRESET                   * [ DoS] HTTP/2 Rapid Reset (FLASHBANG, CVE-2023-44487)'
    eweapons += '\n     _> UFOSYN                       * [ DoS] TCP-SYN Flooder'
    eweapons += '\n     _> XMAS                         * [ DoS] TCP-XMAS Flooder'
    eweapons += '\n     _> NUKE                         * [ DoS] TCP-STARVATION Flooder'
    eweapons += '\n     _> UFOACK                       * [ DoS] TCP-ACK Flooder'
    eweapons += '\n     _> UFORST                       * [ DoS] TCP-RST Flooder'
    eweapons += '\n     _> FINFLOOD                     * [ DoS] TCP-FIN Flooder (TRACTOR)'
    eweapons += '\n     _> DROPER                       * [ DoS] IP-FRAGMENTATION Flooder'
    eweapons += '\n     _> OVERLAP                      * [ DoS] IP-OVERLAP Flooder'
    eweapons += '\n     _> PINGER                       * [ DoS] ICMP Flooder'
    eweapons += '\n     _> UFOUDP                       * [ DoS] UDP Flooder'
    eweapons += '\n     _> SACKPANIC                    * [DDoS] TCP SACK Panic (CVE-2019-11477)'
    eweapons += '\n     _> GETBULK                      * [DDoS] SNMP GetBulk Amplificator'
    eweapons += '\n     _> RUDY                         * [ DoS] HTTP Slow POST Body (R.U.D.Y.)'
    eweapons += '\n     _> PIPELINE                     * [ DoS] HTTP Request Pipelining Flood'
    return eweapons


def electronic_botnet(zombies: int, aliens: int, droids: int, ucavs: int, rpcs: int, dnss: int, ntps: int, snmps: int) -> str:
    ebotnet = '\n     _> ZOMBIES       [ '+ format(int(zombies), '08d')+ ' ]   * HTTP GET (simple)'
    ebotnet += '\n     _> DROIDS        [ '+ format(int(droids), '08d')+ ' ]   * HTTP GET (complex)'
    ebotnet += '\n     _> UCAVs         [ '+ format(int(ucavs), '08d')+ ' ]   * WebAbuse (multiple)'
    ebotnet += '\n     _> ALIENS        [ '+ format(int(aliens), '08d')+ ' ]   * HTTP POST'
    ebotnet += '\n     _> X-RPCs        [ '+ format(int(rpcs), '08d')+ ' ]   * XML-RPC'
    ebotnet += '\n     _> DNSs          [ '+ format(int(dnss), '08d')+ ' ]   * DNS'
    ebotnet += '\n     _> NTPs          [ '+ format(int(ntps), '08d')+ ' ]   * NTP'
    ebotnet += '\n     _> SNMPs         [ '+ format(int(snmps), '08d')+ ' ]   * SNMP'
    return ebotnet


def extract_d_energy() -> float: # Dark Energy Density = (Fluctuations)*(Baryon)*(Event horizont sphere)/(Age of the Universe)
    d_density = 0.8288*0.05
    d_sphere = d_density * 4 * math.pi * 16 **2
    d_energy = d_sphere/13.64**2
    return d_energy


def extract_y_energy(total_botnet: str, dorks: int, sengines: int, tools: int, weapons: int, nodes: int, globalnet: int) -> float: # Y-Energy = (Momento Entropy)*(Energy of Invariability lost)
    y_entropy = int(total_botnet)+int(dorks)+int(sengines)+int(tools)+int(weapons)+int(nodes)+int(globalnet)
    y_energy = y_entropy * 0.49
    return y_energy


def extract_x_energy(y_energy: float, d_energy: float) -> float: # X-Energy = (Y-Energy)*(Dark Energy Density)
    x_energy = y_energy / d_energy
    return x_energy


def formula_x_energy(y_energy: float) -> str: # X-Energy Final Formula
    formula = 'X'+"ₑ"+''+"\N{SUBSCRIPT EIGHT}"' = '+"Ψ"+'/'+"Ω"+''+"ʌ"+' = ('+"Σ"+''+"ₑ"+')/('+"σ"+''+"\N{SUBSCRIPT EIGHT}"+'*'+"Ω"+'b*A'+"ₑ"+''+"ₕ"+'/t'+"\N{SUPERSCRIPT TWO}"+')\n                                   '+ str(y_energy) + '*0.49/0.8288*0.05*4'+"Π"+'16'+"\N{SUPERSCRIPT TWO}"+'/13.64'+"\N{SUPERSCRIPT TWO}"+''
    return formula


def build_parser() -> argparse.ArgumentParser:
    """Create the UFONet argument parser (CLI definition + botnet counts)."""
    parser = argparse.ArgumentParser(
        prog='./ufonet',
        description='\n{(D)enial(OFF)ensive(S)ervice[ToolKit]}-{by_(io=psy+/03c8.net)}')
    parser.motto = '  w3ap0n1z1ng l33t/h4ckt1v1sts/cr4ck3rs/sK1ds...\n    4 pWn1ng c0rrupt$/g0vs/evilC0rps...\n              8======D  $1nce: 2013 <-'
    parser.version = '\nVersion: 2.0 '+"▼ "+'[R3D] R3DST4R! '+"▼"+'\n'
    parser.zombies_file = ZOMBIES_FILE
    parser.aliens_file = ALIENS_FILE
    parser.droids_file = DROIDS_FILE
    parser.ucavs_file = UCAVS_FILE
    parser.rpcs_file = RPCS_FILE
    parser.dnss_file = DNSS_FILE
    parser.ntps_file = NTPS_FILE
    parser.snmps_file = SNMPS_FILE
    parser.dorks_file = DORKS_FILE
    parser.nodes_file = NODES_FILE
    parser.globalnet_file = GLOBALNET_FILE
    parser.sengines = extract_sengines()
    parser.zombies = int(count_lines(parser.zombies_file))
    parser.aliens = int(count_lines(parser.aliens_file))
    parser.droids = int(count_lines(parser.droids_file))
    parser.ucavs = int(count_lines(parser.ucavs_file))
    parser.rpcs = int(count_lines(parser.rpcs_file))
    parser.dnss = int(count_lines(parser.dnss_file))
    parser.ntps = int(count_lines(parser.ntps_file))
    parser.snmps = int(count_lines(parser.snmps_file))
    parser.dorks = int(count_lines(parser.dorks_file))
    parser.nodes = int(count_lines(parser.nodes_file))
    parser.globalnet = int(count_lines(parser.globalnet_file))
    parser.tools = extract_tools()
    parser.etools = extra_tools()
    parser.weapons = extract_weapons()
    parser.ebotnet = electronic_botnet(parser.zombies, parser.aliens, parser.droids, parser.ucavs, parser.rpcs, parser.dnss, parser.ntps, parser.snmps)
    parser.eweapons = extra_weapons()
    parser.total_botnet = str(parser.zombies+parser.aliens+parser.droids+parser.ucavs+parser.rpcs+parser.dnss+parser.ntps+parser.snmps)
    parser.d_energy = extract_d_energy()
    parser.y_energy = extract_y_energy(parser.total_botnet, parser.dorks, parser.sengines, parser.tools, parser.weapons, parser.nodes, parser.globalnet)
    parser.x_energy = extract_x_energy(parser.y_energy, parser.d_energy)
    parser.formula = formula_x_energy(parser.y_energy)
    parser.add_argument("--version", action="version", version=parser.version)
    parser.add_argument("-v", "--verbose", action="store_true", dest="verbose", help="active verbose on requests")
    parser.add_argument("--examples", action="store_true", dest="examples", help="print some examples")
    parser.add_argument("--timeline", action="store_true", dest="timeline", help="show program's code timeline")
    parser.add_argument("--update", action="store_true", dest="update", help="check for latest stable version")
    parser.add_argument("--test-ufonet", action="store_true", dest="testufonet", help="run the UFONet test suite")
    parser.add_argument("--check-tor", action="store_true", dest="checktor", help="check to see if Tor is used properly")
    parser.add_argument("--force-ssl", action="store_true", dest="forcessl", help="force usage of SSL/HTTPS requests")
    parser.add_argument("--force-yes", action="store_true", dest="forceyes", help="set 'YES' to all questions")
    parser.add_argument("--gui", action="store_true", dest="web", help="start GUI (UFONet Web Interface)")
    group9 = parser.add_argument_group("*Tools*")
    group9.add_argument("--crypter", action="store_true", dest="cryptomsg", help="Crypt/Decrypt messages using AES256+HMAC-SHA1")
    group9.add_argument("--network", action="store_true", dest="shownet", help="Show info about your network (MAC, IPs)")
    group9.add_argument("--xray", dest="xray", help="Fast port scanner (ex: --xray 'http(s)://target.com')")
    group9.add_argument("--xray-ps", dest="xrayps", help="Set range of ports to scan (ex: --xray-ps '1-1024')")
    group1 = parser.add_argument_group("*Configure Request(s)*")
    group1.add_argument("--proxy", dest="proxy", help="Use proxy server (ex: --proxy 'http://127.0.0.1:8118')")
    group1.add_argument("--user-agent", dest="agent", help="Use another HTTP User-Agent header (default: SPOOFED)")
    group1.add_argument("--referer", dest="referer", help="Use another HTTP Referer header (default: SPOOFED)")
    group1.add_argument("--host", dest="host", help="Use another HTTP Host header (default: NONE)")
    group1.add_argument("--xforw", action="store_true", dest="xforw", help="Set your HTTP X-Forwarded-For with random IP values")
    group1.add_argument("--xclient", action="store_true", dest="xclient", help="Set your HTTP X-Client-IP with random IP values")
    group1.add_argument("--timeout", dest="timeout", type=int, help="Select your timeout (default: 5)")
    group1.add_argument("--retries", dest="retries", type=int, help="Retries when the connection timeouts (default: 0)")
    group1.add_argument("--threads", dest="threads", type=int, help="Max number of concurrent HTTP requests (default: 5)")
    group1.add_argument("--delay", dest="delay", type=int, help="Delay between each HTTP request (default: 0)")
    group2 = parser.add_argument_group("*Search for 'Zombies'*")
    group2.add_argument("--auto-search", action="store_true", dest="autosearch", help="Search automatically for 'zombies' (may take time!)")
    group2.add_argument("-s", dest="search", help="Search from a 'dork' (ex: -s 'proxy.php?url=')")
    group2.add_argument("--sd", dest="dorks", help="Search from 'dorks' file (ex: --sd 'botnet/dorks.txt')")
    group2.add_argument("--sn", dest="num_results", help="Set max number of results for engine (default: 10)")
    group2.add_argument("--se", dest="engine", help="Search engine for 'dorking' (default: DuckDuckGo)")
    group2.add_argument("--sa", action="store_true", dest="allengines", help="Search massively using all engines (may take time!)")
    group2.add_argument("--sax", dest="ex_engine", help="Exclude engines when mass searching (ex: 'Bing')")
    group2.add_argument("--sl", action="store_true", dest="list_engines", help="List available search engines")
    group3 = parser.add_argument_group("*Test Botnet*")
    group3.add_argument("--test-offline", action="store_true", dest="testoffline", help="Fast check to discard offline bots")
    group3.add_argument("--test-all", action="store_true", dest="testall", help="Update ALL botnet status (may take time!)")
    group3.add_argument("-t", dest="test", help="Update 'zombies' status (ex: -t 'botnet/zombies.txt')")
    group3.add_argument("--test-rpc", action="store_true", dest="testrpc", help="Update 'reflectors' status (ex: --test-rpc)")
    group3.add_argument("--attack-me", action="store_true", dest="attackme", help="Order 'zombies' to attack you (NAT required!)")
    group4 = parser.add_argument_group("*Community*")
    group4.add_argument("--deploy", action="store_true", dest="deploy", help="Deploy data to share in '/var/www/ufonet/'")
    group4.add_argument("--grider", action="store_true", dest="grider", help="Create a 'grider' to share 'stats/wargames/messages'")
    group4.add_argument("--blackhole", action="store_true", dest="blackhole", help="Generate a 'blackhole' to share 'zombies'")
    group4.add_argument("--download-nodes", action="store_true", dest="download_nodes", help="Download 'zombies' from Radar")
    group4.add_argument("--up-to", dest="upip", help="Upload 'zombies' to IP (ex: --up-to '<IP>')")
    group4.add_argument("--down-from", dest="dip", help="Download 'zombies' from IP (ex: --down-from '<IP>')")
    group5 = parser.add_argument_group("*Research Target*")
    group5.add_argument("-i", dest="inspect", help="Search biggest file (ex: -i 'http(s)://target.com')")
    group5.add_argument("-x", dest="abduction", help="Examine webserver configuration (+CVE, +WAF detection)")
    group6 = parser.add_argument_group("*Configure Attack(s)*")
    group6.add_argument("-a", dest="target", help="[DDoS] attack a target (ex: -a 'http(s)://target.com')")
    group6.add_argument("-f", dest="target_list", help="[DDoS] attack a list of targets (ex: -f 'targets.txt')")
    group6.add_argument("-b", dest="place", help="Set place to attack (ex: -b '/path/big.jpg')")
    group6.add_argument("-r", dest="rounds", help="Set number of rounds (ex: -r '1000') (default: 1)")
    group6.add_argument("-m", dest="mod_target", metavar="TARGET", help="Mod-only, concat (ex: -m 'host' --ssdp 50 --loic 50)")
    group7 = parser.add_argument_group("*Extra Configuration(s)*")
    group7.add_argument("--no-droids", action="store_true", dest="disabledroids", help="Disable 'DROIDS' redirectors")
    group7.add_argument("--no-ucavs", action="store_true", dest="disableucavs", help="Disable 'UCAVS' checkers")
    group7.add_argument("--no-aliens", action="store_true", dest="disablealiens", help="Disable 'ALIENS' web abuse")
    group7.add_argument("--no-rpcs", action="store_true", dest="disablerpcs", help="Disable 'XML-RPCs' reflectors")
    group7.add_argument("--no-head", action="store_true", dest="disablehead", help="Disable 'Is target up?' starting check")
    group7.add_argument("--no-scan", action="store_true", dest="disablescanner", help="Disable 'Scan shields' round check")
    group7.add_argument("--no-purge", action="store_true", dest="disablepurge", help="Disable 'Zombies purge' round check")
    group7.add_argument("--expire", dest="expire", help="Set expire time for 'Zombies purge' (default: 30)")
    group8 = parser.add_argument_group("*Extra Attack(s)*")
    group8.add_argument("--fraggle", dest="fraggle", help="[DDoS] 'UDP amplification' (ex: --fraggle 101)", metavar="N")
    group8.add_argument("--tachyon", dest="tachyon", help="[DDoS] 'DNS amplification' (ex: --tachyon 101)", metavar="N")
    group8.add_argument("--monlist", dest="monlist", help="[DDoS] 'NTP amplification' (ex: --monlist 101)", metavar="N")
    group8.add_argument("--smurf", dest="smurf", help="[DDoS] 'ICMP amplification' (ex: --smurf 101)", metavar="N")
    group8.add_argument("--sniper", dest="sniper", help="[DDoS] 'SNMP amplification' (ex: --sniper 101)", metavar="N")
    group8.add_argument("--memcached", dest="memcached", help="[DDoS] 'Memcached amplification' (ex: --memcached 101)", metavar="N")
    group8.add_argument("--chargen", dest="chargen", help="[DDoS] 'CharGen amplification' (ex: --chargen 101)", metavar="N")
    group8.add_argument("--cldap", dest="cldap", help="[DDoS] 'CLDAP amplification' (ex: --cldap 101)", metavar="N")
    group8.add_argument("--ssdp", dest="ssdp", help="[DDoS] 'SSDP/UPnP amplification' (ex: --ssdp 101)", metavar="N")
    group8.add_argument("--qotd", dest="qotd", help="[DDoS] 'QOTD amplification' (ex: --qotd 101)", metavar="N")
    group8.add_argument("--tftp", dest="tftp", help="[DDoS] 'TFTP amplification' (ex: --tftp 101)", metavar="N")
    group8.add_argument("--wsdisco", dest="wsdisco", help="[DDoS] 'WS-Discovery amplification' (ex: --wsdisco 101)", metavar="N")
    group8.add_argument("--coap", dest="coap", help="[DDoS] 'CoAP amplification' (ex: --coap 101)", metavar="N")
    group8.add_argument("--mssql", dest="mssql", help="[DDoS] 'MS-SQL Resolution amplification' (ex: --mssql 101)", metavar="N")
    group8.add_argument("--arms", dest="arms", help="[DDoS] 'ARMS amplification' (ex: --arms 101)", metavar="N")
    group8.add_argument("--plex", dest="plex", help="[DDoS] 'Plex amplification' (ex: --plex 101)", metavar="N")
    group8.add_argument("--netbios", dest="netbios", help="[DDoS] 'NetBIOS amplification' (ex: --netbios 101)", metavar="N")
    group8.add_argument("--ripv1", dest="ripv1", help="[DDoS] 'RIPv1 amplification' (ex: --ripv1 101)", metavar="N")
    group8.add_argument("--spray", dest="spray", help="[DDoS] 'TCP-SYN reflection' (ex: --spray 101)", metavar="N")
    group8.add_argument("--middlebox", dest="middlebox", help="[DDoS] 'TCP Middlebox amplification' (ex: --middlebox 101)", metavar="N")
    group8.add_argument("--db", dest="dbstress", help="[DDoS] 'HTTP-DB flood' (ex: --db 'search.php?q=')", metavar="Q")
    group8.add_argument("--loic", dest="loic", help="[ DoS] 'HTTP-FAST flood' (ex: --loic 101)", metavar="N")
    group8.add_argument("--loris", dest="loris", help="[ DoS] 'HTTP-SLOW flood' (ex: --loris 101)", metavar="N")
    group8.add_argument("--slowread", dest="slowread", help="[ DoS] 'HTTP-SLOW read' (ex: --slowread 101)", metavar="N")
    group8.add_argument("--goldeneye", dest="goldeneye", help="[ DoS] 'HTTP cache-bust flood' (ex: --goldeneye 101)", metavar="N")
    group8.add_argument("--rapidreset", dest="rapidreset", help="[ DoS] 'HTTP/2 Rapid Reset' CVE-2023-44487 (ex: --rapidreset 101)", metavar="N")
    group8.add_argument("--ufosyn", dest="ufosyn", help="[ DoS] 'TCP-SYN flood' (ex: --ufosyn 101)", metavar="N")
    group8.add_argument("--xmas", dest="xmas", help="[ DoS] 'TCP-XMAS flood' (ex: --xmas 101)", metavar="N")
    group8.add_argument("--nuke", dest="nuke", help="[ DoS] 'TCP-STARVATION flood' (ex: --nuke 101)", metavar="N")
    group8.add_argument("--ufoack", dest="ufoack", help="[ DoS] 'TCP-ACK flood' (ex: --ufoack 101)", metavar="N")
    group8.add_argument("--uforst", dest="uforst", help="[ DoS] 'TCP-RST flood' (ex: --uforst 101)", metavar="N")
    group8.add_argument("--finflood", dest="finflood", help="[ DoS] 'TCP-FIN flood' (ex: --finflood 101)", metavar="N")
    group8.add_argument("--droper", dest="droper", help="[ DoS] 'IP-FRAGMENTATION flood' (ex: --droper 101)", metavar="N")
    group8.add_argument("--overlap", dest="overlap", help="[ DoS] 'IP-OVERLAP flood' (ex: --overlap 101)", metavar="N")
    group8.add_argument("--pinger", dest="pinger", help="[ DoS] 'ICMP flood' (ex: --pinger 101)", metavar="N")
    group8.add_argument("--ufoudp", dest="ufoudp", help="[ DoS] 'UDP flood' (ex: --ufoudp 101)", metavar="N")
    group8.add_argument("--sackpanic", dest="sackpanic", help="[DDoS] 'TCP SACK panic' CVE-2019-11477 (ex: --sackpanic 101)", metavar="N")
    group8.add_argument("--getbulk", dest="getbulk", help="[DDoS] 'SNMP GetBulk amplification' (ex: --getbulk 101)", metavar="N")
    group8.add_argument("--rudy", dest="rudy", help="[ DoS] 'HTTP slow POST body' (ex: --rudy 101)", metavar="N")
    group8.add_argument("--pipeline", dest="pipeline", help="[ DoS] 'HTTP request pipelining flood' (ex: --pipeline 101)", metavar="N")
    group10 = parser.add_argument_group("*Decentralized (p2p)*")
    group10.add_argument("--magnet", dest="magnets", action="append", metavar="FILE", help="Load magnet link(s) file into the swarm sync (one per line; repeatable)")
    group10.add_argument("--p2p-dir", dest="p2p_dir", metavar="DIR", help="Folder where shared rosters land (default: 'shared_bots/')")
    group10.add_argument("--p2p-sync", action="store_true", dest="p2p_sync", help="Merge rosters found in the p2p folder into the local botnet lists")
    group10.add_argument("--share-torrent", action="store_true", dest="share_torrent", help="Publish local rosters as gzip blobs into the p2p folder")
    group10.add_argument("--i2p-router", dest="i2p_router", metavar="URL", help="I2P router console base URL (default: 'http://127.0.0.1:7657')")
    group10.add_argument("--i2p-proxy", dest="i2p_proxy", metavar="URL", help="HTTP proxy used to dial .i2p hosts (default: 'http://127.0.0.1:4444')")
    group10.add_argument("--i2p-router-auth", dest="i2p_router_auth", metavar="S", help="Basic credential for a protected router console")
    group10.add_argument("--discover-peers", action="store_true", dest="discover_peers", help="Discover community peers (nodes + globalnet, I2P-aware) and save them")
    group10.add_argument("--peers-file", dest="peers_file", metavar="FILE", help="Where discovered peers are saved (default: 'data/peers.txt')")
    group10.add_argument("--deploy-agent", dest="deploy_agent", nargs="?", const="payloads/", metavar="DIR", help="Run the signed payload auto-redeploy pass (DIR defaults to 'payloads/')")
    group10.add_argument("--manifest", dest="manifest", metavar="FILE", help="Signed payload manifest file (for --deploy-agent)")
    group10.add_argument("--manifest-key", dest="manifest_key", metavar="KEY", help="Shared passphrase for manifest signature verification")
    group10.add_argument("--force-redeploy", action="store_true", dest="force_redeploy", help="Re-fetch every manifest entry, ignoring local hashes")
    group10.add_argument("--browser-url", dest="browser_url", metavar="URL", help="camofox-browser server for --engine camofox (default: 'http://127.0.0.1:9377')")
    group10.add_argument("--browser-key", dest="browser_key", metavar="KEY", help="camofox-browser access key (CAMOFOX_ACCESS_KEY)")
    group10.add_argument("--google-redirect", action="store_true", dest="google_redirect", help="Un-wrap google.com/url?q= redirect result links")
    group10.add_argument("--rps", dest="rps", metavar="N", help="Pace the zombie army at N requests/second (token bucket)")
    group10.add_argument("--gui-token", dest="guitoken", metavar="TOKEN", help="Require this token to use the web GUI (Bearer header or ?token=); also reads $UFONET_GUI_TOKEN")
    group10.add_argument("--gui-users", dest="guiusers", metavar="FILE", help="Password file for the web GUI login (captcha + proof-of-work + password, optional 2FA); also reads $UFONET_GUI_USERS")
    group10.add_argument("--gui-add-user", dest="guiadduser", metavar="NAME", help="Enroll a web GUI user (password + optional TOTP) and exit")
    group10.add_argument("--gui-host", dest="guihost", metavar="ADDRESS", help="Bind the web GUI to this address (default 127.0.0.1 -- local only; use 0.0.0.0 to expose on every interface)")
    group10.add_argument("--gui-no-auth", action="store_true", dest="guinoauth", help="Run the web GUI with NO login/first-run setup (open console -- not recommended)")
    return parser


def parse_args(user_args: list[str] | None = None) -> argparse.Namespace | bool:
    """Parse argv; print the banner (and return False) when nothing actionable given."""
    parser = build_parser()
    options = parser.parse_args(user_args)
    if (not options.test and not options.testrpc and not options.target and not options.target_list and not options.checktor and not options.testufonet and not options.mod_target and not options.list_engines and not options.search and not options.dorks and not options.inspect and not options.abduction and not options.update and not options.download_nodes and not options.web and not options.attackme and not options.upip and not options.dip and not options.blackhole and not options.grider and not options.cryptomsg and not options.shownet and not options.xray and not options.timeline and not options.examples and not options.autosearch and not options.testoffline and not options.testall and not options.deploy and not options.magnets and not options.p2p_sync and not options.share_torrent and not options.discover_peers and not options.deploy_agent and not options.guiadduser):
        print('='*75, "\n")
        print("888     888 8888888888 .d88888b.  888b    888          888    ")
        print("888     888 888        d88P" "Y888b  8888b   888          888    ")
        print("888     888 888       888     888 88888b  888          888    ")
        print("888     888 8888888   888     888 888Y88b 888  .d88b.  888888 ")
        print("888     888 888       888     888 888 Y88b888 d8P  Y8b 888    ")
        print("888     888 888       888     888 888  Y88888 88888888 888    ")
        print("Y88b. .d88P 888       Y88b. .d88P 888   Y8888 Y8b.     Y88b.  ")
        print(" 'Y88888P'  888        'Y88888P'  888    Y888  'Y8888   'Y8888")
        print(parser.description, "\n")
        print(parser.motto, "\n")
        print('='*75)
        parser.version = parser.version.replace("\n","")
        print('\n  '+"▼ "+parser.version+'\n')
        print("-"*75+"\n")
        print(' -> _BOTNET [DDoS]:   [', format(int(parser.total_botnet), '08d'),'] '+"▼"+' Bots (Available)'+ parser.ebotnet)
        print('\n -> _DORKS:           [', format(int(parser.dorks), '08d'), '] '+"▼"+' Open Redirect (CWE-601) patterns')
        print('     _> ENGINES       [', format(int(parser.sengines), '08d'), ']   * Dorking providers (Working)')
        print('\n -> _PEERS:           [', format(int(parser.globalnet)+int(parser.nodes), '08d'), '] '+"▼"+' Blackholes (Community)')
        print('     _> WARPS         [', format(int(parser.nodes), '08d'), ']   * Static W.A.R.P.S')
        print('     _> NODES         [', format(int(parser.globalnet), '08d'), ']   * Dynamic Radar Detector')
        print('\n -> _TOOLS:           [', format(int(parser.tools), '08d'),'] '+"▼"+' Extra Tools (Misc)'+parser.etools)
        print('\n -> _WEAPONS:         [', format(int(parser.weapons), '08d'),'] '+"▼"+' Extra Attacks (DDoS & DoS)'+ parser.eweapons)
        print('\n -> _X-ENERGY [X'+"ₑ"+''+"\N{SUBSCRIPT EIGHT}"+']:  [', format(int(parser.x_energy), '08d'),'] '+"▼"+' '+parser.formula+'\n')
        print("-"*75+"\n")
        print(" -> _HELP:            ./ufonet --help (or ./ufonet -h)")
        print(' -> _EXAMPLES:        ./ufonet --examples')
        print("\n -> _WEB_INTERFACE:   ./ufonet --gui\n")
        print('='*75, "\n")
        return False
    return options
