#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import argparse, math
from .settings import Settings, count_lines

_SETTINGS = Settings()

DESCRIPTION = '\n{(D)enial(OFF)ensive(S)ervice[ToolKit]}-{by_(io=psy+/03c8.net)}'
MOTTO = '  w3ap0n1z1ng l33t/h4ckt1v1sts/cr4ck3rs/sK1ds...\n    4 pWn1ng c0rrupt$/g0vs/evilC0rps...\n              8======D  $1nce: 2013 <-'
VERSION = '\nVersion: 2.1 ' + "▼ " + '[W4R] W4Rr00M ' + "▼" + '\n'

TOOLS = ["CYPTER", "NETWORK", "XRAY", "INSPECTOR", "ABDUCTOR", "AI.BOTNET", "AI.GUI", "AI.STATS", "AI.EVASIVE"]
WEAPONS = ["FRAGGLE", "TACHYON", "MONLIST", "SMURF", "SNIPER",
           "MEMCACHED", "CHARGEN", "CLDAP", "SSDP", "QOTD", "TFTP", "WSDISCO", "COAP", "MSSQL", "ARMS", "PLEX", "NETBIOS", "RIPV1",
           "SPRAY", "MIDDLEBOX", "SACKPANIC", "GETBULK", "DBSTRESS",
           "LOIC", "LORIS", "SLOWREAD", "GOLDENEYE", "RAPIDRESET",
           "UFOSYN", "XMAS", "NUKE", "UFOACK", "UFORST", "FINFLOOD", "DROPER", "OVERLAP", "PINGER", "UFOUDP", "RUDY", "PIPELINE",
           "HTTPFLOOD", "SLOWHEADERS", "SLOWBODY", "HTTP2BURST",
           "TELNETIAC", "UDPFLOOD", "TCPCONNECT"]

def extract_tools():
    return len(TOOLS)

def extra_tools():
    etools =  '\n     _> ABDUCTOR                     * Defensive Shield Detector'
    etools += '\n     _> AI.BOTNET                    * Intelligent Attack System'
    etools += '\n     _> AI.EVASIVE                   * Automatic Evasion System'
    etools += '\n     _> AI.GEO                       * Geomapping System'
    etools += '\n     _> AI.STATS                     * Live Stats Reporter'
    etools += '\n     _> AI.WEB                       * Graphical User Web-Interface'
    etools += '\n     _> CRYPTER                      * AES256+HMAC Message Crypter'
    etools += '\n     _> INSPECTOR                    * Objective Scanning Crawler'
    etools += '\n     _> AI.NETWORK                   * Network (MACs, IPs) Reporter'
    etools += '\n     _> XRAY                         * Ultra-Fast Ports Scanner'
    return etools

def extract_weapons():
    return len(WEAPONS)

def extra_weapons():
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
    eweapons += '\n     _> SACKPANIC                    * [DDoS] TCP SACK Panic'
    eweapons += '\n     _> GETBULK                      * [DDoS] SNMP GetBulk Amplificator'
    eweapons += '\n     _> DBSTRESS                     * [DDoS] HTTP-DB Stresser'
    eweapons += '\n     _> LOIC                         * [ DoS] HTTP-FAST Requester'
    eweapons += '\n     _> LORIS                        * [ DoS] HTTP-SLOW Requester'
    eweapons += '\n     _> SLOWREAD                     * [ DoS] HTTP Slow Read (MOLASSES)'
    eweapons += '\n     _> GOLDENEYE                    * [ DoS] HTTP Keep-Alive Layer-7 (METEOR)'
    eweapons += '\n     _> RAPIDRESET                   * [ DoS] HTTP/2 Rapid Reset (FLASHBANG)'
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
    eweapons += '\n     _> RUDY                         * [ DoS] HTTP Slow POST (R-U-Dead-Yet)'
    eweapons += '\n     _> PIPELINE                     * [ DoS] HTTP Request Pipelining'
    eweapons += '\n     _> HTTPFLOOD                    * [ DoS] Native HTTP Request Flood'
    eweapons += '\n     _> SLOWHEADERS                  * [ DoS] Native Partial-Header Exhaustion'
    eweapons += '\n     _> SLOWBODY                     * [ DoS] Native Slow-POST Body Drip'
    eweapons += '\n     _> HTTP2BURST                   * [ DoS] Native HTTP/2 Rapid Reset Bursts'
    eweapons += '\n     _> TELNETIAC                   * [ DoS] Native Telnet IAC Negotiation Flood'
    eweapons += '\n     _> UDPFLOOD                    * [ DoS] Native UDP Datagram Flood'
    eweapons += '\n     _> TCPCONNECT                  * [ DoS] Native TCP Connection Exhaustion'
    return eweapons

def electronic_botnet(zombies, droids, ucavs, aliens, rpcs, dnss, ntps, snmps):
    ebotnet = '\n     _> ZOMBIES       [ '+ format(int(zombies), '08d')+ ' ]   * HTTP GET (simple)'
    ebotnet += '\n     _> DROIDS        [ '+ format(int(droids), '08d')+ ' ]   * HTTP GET (complex)'
    ebotnet += '\n     _> UCAVs         [ '+ format(int(ucavs), '08d')+ ' ]   * WebAbuse (multiple)'
    ebotnet += '\n     _> ALIENS        [ '+ format(int(aliens), '08d')+ ' ]   * HTTP POST'
    ebotnet += '\n     _> X-RPCs        [ '+ format(int(rpcs), '08d')+ ' ]   * XML-RPC'
    ebotnet += '\n     _> DNSs          [ '+ format(int(dnss), '08d')+ ' ]   * DNS'
    ebotnet += '\n     _> NTPs          [ '+ format(int(ntps), '08d')+ ' ]   * NTP'
    ebotnet += '\n     _> SNMPs         [ '+ format(int(snmps), '08d')+ ' ]   * SNMP'
    return ebotnet

def extract_d_energy(): # Dark Energy Density = (Fluctuations)*(Baryon)*(Event horizont sphere)/(Age of the Universe)
    d_density = 0.8288*0.05
    d_sphere = d_density * 4 * math.pi * 16 **2
    d_energy = d_sphere/13.64**2
    return d_energy

def extract_y_energy(total_botnet, dorks, tools, weapons): # Y-Energy = (Momento Entropy)*(Energy of Invariability lost)
    y_entropy = int(total_botnet)+int(dorks)+int(tools)+int(weapons)
    y_energy = y_entropy * 0.49
    return y_energy

def extract_x_energy(y_energy, d_energy): # X-Energy = (Y-Energy)*(Dark Energy Density)
    return y_energy / d_energy

def formula_x_energy(y_energy): # X-Energy Final Formula
    formula = 'X'+"ₑ"+''+"\N{SUBSCRIPT EIGHT}"' = '+"Ψ"+'/'+"Ω"+''+"ʌ"+' = ('+"Σ"+''+"ₑ"+')/('+"σ"+''+"\N{SUBSCRIPT EIGHT}"+'*'+"Ω"+'b*A'+"ₑ"+''+"ₕ"+'/t'+"\N{SUPERSCRIPT TWO}"+')\n                                   '+ str(y_energy) + '*0.49/0.8288*0.05*4'+"Π"+'16'+"\N{SUPERSCRIPT TWO}"+'/13.64'+"\N{SUPERSCRIPT TWO}"+''
    return formula

def build_parser():
    s = _SETTINGS
    parser = argparse.ArgumentParser(prog='./ufonet', description=DESCRIPTION)
    parser.motto = MOTTO
    parser.version = VERSION
    parser.zombies = count_lines(s.zombies_file)
    parser.aliens = count_lines(s.aliens_file)
    parser.droids = count_lines(s.droids_file)
    parser.ucavs = count_lines(s.ucavs_file)
    parser.rpcs = count_lines(s.rpcs_file)
    parser.dnss = count_lines(s.dnss_file)
    parser.ntps = count_lines(s.ntps_file)
    parser.snmps = count_lines(s.snmps_file)
    parser.dorks = count_lines(s.dorks_file)
    parser.tools = extract_tools()
    parser.etools = extra_tools()
    parser.weapons = extract_weapons()
    parser.eweapons = extra_weapons()
    parser.total_botnet = str(parser.zombies + parser.aliens + parser.droids + parser.ucavs + parser.rpcs + parser.dnss + parser.ntps + parser.snmps)
    parser.ebotnet = electronic_botnet(parser.zombies, parser.droids, parser.ucavs, parser.aliens, parser.rpcs, parser.dnss, parser.ntps, parser.snmps)
    parser.d_energy = extract_d_energy()
    parser.y_energy = extract_y_energy(parser.total_botnet, parser.dorks, parser.tools, parser.weapons)
    parser.x_energy = extract_x_energy(parser.y_energy, parser.d_energy)
    parser.formula = formula_x_energy(parser.y_energy)
    parser.add_argument("--version", action="version", version=parser.version)
    parser.add_argument("-v", "--verbose", action="store_true", dest="verbose", help="active verbose on requests")
    parser.add_argument("--examples", action="store_true", dest="examples", help="print some examples")
    parser.add_argument("--ai-agent", action="store_true", dest="ai_agent", help="print AI-agent context")
    parser.add_argument("--timeline", action="store_true", dest="timeline", help="show program's code timeline")
    parser.add_argument("--update", action="store_true", dest="update", help="check for latest stable version")
    parser.add_argument("--test-ufonet", action="store_true", dest="testufonet", help="run the UFONet test suite")
    parser.add_argument("--check-tor", action="store_true", dest="checktor", help="check to see if Tor is used properly")
    parser.add_argument("--force-ssl", action="store_true", dest="forcessl", help="force usage of SSL/HTTPS requests")
    parser.add_argument("--force-yes", action="store_true", dest="forceyes", help="set 'YES' to all questions")
    parser.add_argument("--gui", action="store_true", dest="web", help="start GUI (UFONet Web Interface)")
    parser.add_argument("--gui-host", dest="gui_host", help="bind the GUI (default: 127.0.0.1)")
    group9 = parser.add_argument_group("*Tools*")
    group9.add_argument("--crypter", action="store_true", dest="cryptomsg", help="Crypt/Decrypt messages using AES256+HMAC-SHA1")
    group9.add_argument("--network", action="store_true", dest="shownet", help="Show info about your network (MAC, IPs)")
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
    group1.add_argument("--rps", dest="rps", type=float, help="Max requests per second to deploy on a round (default: NONE)")
    group2 = parser.add_argument_group("*Recruit 'Zombies'*")
    group2.add_argument("--harvest", dest="harvest", help="Harvest 'zombies' from web archives (ex: --harvest 'site.com')")
    group2.add_argument("--harvest-loop", action="store_true", dest="harvestloop", help="Keep harvesting FOREVER (watchlist + interval)")
    group2.add_argument("--harvest-interval", dest="harvestinterval", type=int, default=600, help="Seconds between harvest rounds (default: 600)")
    group2.add_argument("--harvest-watchlist", dest="harvestwatch", default="botnet/harvest.txt", help="Domains to harvest constantly (default: botnet/harvest.txt)")
    group2.add_argument("--dorks", dest="dorks", help="Extra dorks file to merge with botnet/dorks.txt")
    group2.add_argument("--dork-engines", dest="dorkengines", help="Search engines used for dorking (comma list; 'none' disables)" )
    group2.add_argument("--harvest-cwes", dest="harvestcwes", help="Weakness classes to dork (ex: '601,918'; default: all in botnet/cwes.txt)")
    group3 = parser.add_argument_group("*Test Botnet*")
    group3.add_argument("--test-offline", action="store_true", dest="testoffline", help="Fast check to discard offline bots")
    group3.add_argument("--test-all", action="store_true", dest="testall", help="Update ALL botnet status (may take time!)")
    group3.add_argument("-t", dest="test", help="Update 'zombies' status (ex: -t 'botnet/zombies.txt')")
    group3.add_argument("--test-rpc", action="store_true", dest="testrpc", help="Update 'reflectors' status (ex: --test-rpc)")
    group3.add_argument("--attack-me", action="store_true", dest="attackme", help="Order 'zombies' to attack you (NAT required!)")
    group5 = parser.add_argument_group("*Research Target*")
    group5.add_argument("-i", dest="inspect", help="Search biggest file (ex: -i 'http(s)://target.com[:port]')")
    group5.add_argument("-x", dest="abduction", help="Examine webserver configuration (+CVE, +WAF detection)")
    group5.add_argument("--xray", dest="xray", help="Fast port scanner (ex: --xray 'http(s)://target.com[:port]')")
    group5.add_argument("--xray-ps", dest="xrayps", help="Set range of ports to scan (ex: --xray-ps '1-1024')")
    group6 = parser.add_argument_group("*Configure Attack(s)*")
    group6.add_argument("-a", dest="target", help="[DDoS] attack a target (ex: -a 'http(s)://target.com[:port]')")
    group6.add_argument("-f", dest="target_list", help="[DDoS] attack a list of targets (ex: -f 'targets.txt')")
    group6.add_argument("-b", dest="place", help="Set place to attack (ex: -b '/path/big.jpg')")
    group6.add_argument("-r", dest="rounds", help="Set number of rounds (ex: -r '1000') (default: 1)")
    group6.add_argument("-m", dest="mod_target", metavar="TARGET", help="Mod-only, concat (ex: -m 'host' --ssdp 50 --loic 50)")
    group7 = parser.add_argument_group("*Extra Configuration(s)*")
    group7.add_argument("--no-droids", action="store_true", dest="disabledroids", help="Disable 'DROIDS' redirectors")
    group7.add_argument("--no-ucavs", action="store_true", dest="disableucavs", help="Disable 'UCAVS' checkers")
    group7.add_argument("--no-aliens", action="store_true", dest="disablealiens", help="Disable 'ALIENS' web abuse")
    group7.add_argument("--no-rpcs", action="store_true", dest="disablerpcs", help="Disable 'XML-RPCs' reflectors")
    group7.add_argument("--no-scan", action="store_true", dest="disablescanner", help="Disable 'Scan shields' round check")
    group7.add_argument("--no-purge", action="store_true", dest="disablepurge", help="Disable 'Zombies purge' round check")
    group7.add_argument("--expire", dest="expire", help="Set expire time for 'Zombies purge' (default: 30)")
    group7.add_argument("--http-workers", dest="http_workers", type=int, default=32,
                        help="Native HTTP attack workers (1-512, default: 32)")
    group7.add_argument("--http-timeout", dest="http_timeout", type=float, default=10.0,
                        help="Native HTTP connect/request timeout in seconds (default: 10)")
    group7.add_argument("--http-method", dest="http_method", choices=("GET", "POST"), default="GET",
                        help="HTTP flood method (default: GET)")
    group7.add_argument("--http-no-keepalive", action="store_false", dest="http_keepalive",
                        help="Disable HTTP/1.1 connection reuse in the native flood")
    group7.add_argument("--http-no-random-params", action="store_false", dest="http_random_params",
                        help="Disable cache-busting query parameters in the native flood")
    group7.add_argument("--insecure-tls", action="store_true", dest="insecure_tls",
                        help="Disable TLS certificate/hostname verification in native attacks")
    group7.add_argument("--allow-private", action="store_true", dest="allow_private",
                        help="Allow native attacks against private/loopback targets (lab use only)")
    group7.add_argument("--slow-headers-interval", dest="slow_headers_interval", type=float, default=15.0,
                        help="Seconds between partial Slowloris headers (default: 15)")
    group7.add_argument("--slow-body-length", dest="slow_body_length", type=int, default=100000,
                        help="Declared slow-POST Content-Length (default: 100000)")
    group7.add_argument("--slow-body-interval", dest="slow_body_interval", type=float, default=1.0,
                        help="Seconds between slow-POST body bytes (default: 1)")
    group7.add_argument("--http2-burst-size", dest="http2_burst_size", type=int, default=50,
                        help="HTTP/2 streams per rapid-reset burst (default: 50)")
    group7.add_argument("--http2-burst-delay", dest="http2_burst_delay", type=int, default=0,
                        help="Milliseconds between HTTP/2 bursts (default: 0)")
    group7.add_argument("--net-workers", dest="net_workers", type=int, default=32,
                        help="Native network attack workers (1-512, default: 32)")
    group7.add_argument("--net-timeout", dest="net_timeout", type=float, default=10.0,
                        help="Native network attack connect timeout in seconds (default: 10)")
    group7.add_argument("--udp-payload-size", dest="udp_payload_size", type=int, default=512,
                        help="Native UDP flood payload size in bytes (default: 512)")
    group7.add_argument("--telnet-iac-mode", dest="telnet_iac_mode",
                        choices=("storm", "sb", "nop", "combined"), default="combined",
                        help="Telnet IAC flood mode (default: combined)")
    group7.add_argument("--telnet-port", dest="telnet_port", type=int, default=23,
                        help="Telnet IAC flood target port (default: 23)")
    group7.add_argument("--tcp-connect-hold", dest="tcp_connect_hold", type=float, default=30.0,
                        help="Seconds each exhausted TCP connection is held open (default: 30)")
    group7.add_argument("--tcp-connect-conns", dest="tcp_connect_conns", type=int, default=4,
                        help="Connections held open per TCP exhaustion worker (1-64, default: 4)")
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
    group8.add_argument("--sackpanic", dest="sackpanic", help="[DDoS] 'TCP SACK panic' (ex: --sackpanic 101)", metavar="N")
    group8.add_argument("--getbulk", dest="getbulk", help="[DDoS] 'SNMP GetBulk amplification' (ex: --getbulk 101)", metavar="N")
    group8.add_argument("--db", dest="dbstress", help="[DDoS] 'HTTP-DB flood' (ex: --db 'search.php?q=')", metavar="Q")
    group8.add_argument("--loic", dest="loic", help="[ DoS] 'HTTP-FAST flood' (ex: --loic 101)", metavar="N")
    group8.add_argument("--loris", dest="loris", help="[ DoS] 'HTTP-SLOW flood' (ex: --loris 101)", metavar="N")
    group8.add_argument("--slowread", dest="slowread", help="[ DoS] 'HTTP-SLOW read' (ex: --slowread 101)", metavar="N")
    group8.add_argument("--goldeneye", dest="goldeneye", help="[ DoS] 'HTTP cache-bust flood' (ex: --goldeneye 101)", metavar="N")
    group8.add_argument("--rapidreset", dest="rapidreset", help="[ DoS] 'HTTP/2 Rapid Reset' (ex: --rapidreset 101)", metavar="N")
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
    group8.add_argument("--rudy", dest="rudy", help="[ DoS] 'HTTP slow POST body' (ex: --rudy 101)", metavar="N")
    group8.add_argument("--pipeline", dest="pipeline", help="[ DoS] 'HTTP request pipelining flood' (ex: --pipeline 101)", metavar="N")
    group8.add_argument("--http-flood", dest="http_flood", type=int,
                        help="[ DoS] Native HTTP request flood (duration seconds)", metavar="SEC")
    group8.add_argument("--slow-headers", dest="slow_headers", type=int,
                        help="[ DoS] Native partial-header connection exhaustion (duration seconds)", metavar="SEC")
    group8.add_argument("--slow-body", dest="slow_body", type=int,
                        help="[ DoS] Native slow-POST body drip (duration seconds)", metavar="SEC")
    group8.add_argument("--http2-burst", dest="http2_burst", type=int,
                        help="[ DoS] Native HTTP/2 rapid-reset bursts (duration seconds)", metavar="SEC")
    group8.add_argument("--telnet-iac", dest="telnet_iac", type=int,
                        help="[ DoS] Native Telnet IAC negotiation flood (duration seconds)", metavar="SEC")
    group8.add_argument("--udp-flood", dest="udp_flood", type=int,
                        help="[ DoS] Native UDP datagram flood (duration seconds)", metavar="SEC")
    group8.add_argument("--tcp-connect", dest="tcp_connect", type=int,
                        help="[ DoS] Native TCP connection exhaustion (duration seconds)", metavar="SEC")
    return parser

def parse_args(user_args=None):
    parser = build_parser()
    options = parser.parse_args(user_args)
    base_action_selected = any(
        getattr(options, name, None)
        for name in (
            "test", "testrpc", "target", "target_list", "checktor", "testufonet",
            "mod_target", "inspect", "abduction", "update", "web", "attackme",
            "cryptomsg", "shownet", "xray", "timeline", "examples", "testoffline",
            "testall", "ai_agent", "harvest", "harvestloop",
        )
    )
    extra_attack_dests = (
        "fraggle", "tachyon", "monlist", "smurf", "sniper", "memcached",
        "chargen", "cldap", "ssdp", "qotd", "tftp", "wsdisco", "coap", "mssql",
        "arms", "plex", "netbios", "ripv1", "spray", "middlebox", "sackpanic",
        "getbulk", "dbstress", "loic", "loris", "slowread", "goldeneye",
        "rapidreset", "ufosyn", "xmas", "nuke", "ufoack", "uforst", "finflood",
        "droper", "overlap", "pinger", "ufoudp", "rudy", "pipeline",
        "http_flood", "slow_headers", "slow_body", "http2_burst",
        "telnet_iac", "udp_flood", "tcp_connect",
    )
    extra_attack_selected = any(
        getattr(options, name, None) is not None for name in extra_attack_dests
    )
    if not base_action_selected and not extra_attack_selected:
        print('='*75, "\n")
        print("888     888 8888888888 .d88888b.  888b    888          888    ")
        print("888     888 888        d88P" "Y888b  8888b   888          888    ")
        print("888     888 888       888     888 88888b  888          888    ")
        print("888     888 8888888   888     888 888Y88b 888  .d88b.  888888 ")
        print("888     888 888       888     888 888 Y88b888 d8P  Y8b 888    ")
        print("888     888 888       888     888 888  Y88888 88888888 888    ")
        print("Y88b. .d88P 888       Y88b. .d88P 888   Y8888 Y8b.     Y88b.  ")
        print(" 'Y88888P'  888        'Y88888P'  888    Y888  'Y8888   'Y8888")
        print(DESCRIPTION, "\n")
        print(MOTTO, "\n")
        print('='*75)
        print('\n  '+"▼ "+parser.version.replace("\n","")+'\n')
        print("-"*75+"\n")
        print(' -> _BOTNET [DDoS]:   [', format(int(parser.total_botnet), '08d'),'] '+"▼"+' Bots (Available)'+ parser.ebotnet)
        print('\n -> _DORKS:           [', format(int(parser.dorks), '08d'), '] '+"▼"+' Open Redirect (CWE-601) patterns')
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
