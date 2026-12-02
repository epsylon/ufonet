#!/usr/bin/env python3 
# -*- coding: utf-8 -*-"
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import sys, time, random, logging
from urllib.parse import urlparse as urlparse
logging.getLogger("scapy.runtime").setLevel(logging.ERROR) # silence scapy route/IPv6 warnings
try:
    from scapy.all import *
except ImportError:
    from core._ensure import ensure
    if ensure('scapy.all', 'scapy') is None:
        print("\nError importing: scapy lib.\n")
        sys.exit(2)
    from scapy.all import *
conf.verb = 0 # silence scapy packet-emission output ('Begin emission', dots, 'Finished sending')

# UFONet port scanner (UFOSCAN) class
def randInt():
    x = random.randint(1,65535) # TCP ports
    return x
 
def scan(ip, ports):
    sport = randInt()
    ans, unans = sr(IP(dst=ip)/TCP(sport=sport, dport=[int(p) for p in ports], seq=randInt(), window=randInt(), flags='S'), timeout=2, verbose=0)
    openp = []
    closed = 0
    for sent, rcv in ans:
        if rcv.haslayer(TCP):
            flags = rcv.getlayer(TCP).flags
            if flags == 0x12: # SYN-ACK -> open
                port = int(sent.getlayer(TCP).dport)
                openp.append(port)
                send(IP(dst=ip)/TCP(sport=sport, dport=port, flags='R'), verbose=0) # tear down the half-open connection
            elif flags == 0x14: # RST-ACK -> closed (host is alive)
                closed = closed + 1
    return openp, closed

class UFOSCAN(object):
    def scanning(self, target, portX, portY):
        print("[Info] [AI] [UFOSCAN] Emitting X-Ray into range: [ "+str(portX)+"-"+str(portY)+" ]\n")
        print("="*74, "\n")
        if target.startswith('http://'):
            target = target.replace('http://','')
        elif target.startswith('https://'):
            target = target.replace('https://','')
        else:
            print("[Error] [AI] [UFOSCAN] Target url not valid ("+target+")! -> It should starts with 'http(s)://'\n")
            return
        try:
            ip = socket.gethostbyname(target)
        except Exception:
            try:
                import dns.resolver
                r = dns.resolver.Resolver()
                from core._dns_pool import random_resolvers; r.nameservers = random_resolvers(2)
                url = urlparse(target)
                a = r.resolve(url.netloc, "A") # A record
                for rd in a:
                    ip = str(rd)
            except Exception:
                ip = target
        if ip == "127.0.0.1" or ip == "localhost":
            print("[Info] [AI] [UFOSCAN] Sending message '1/0 %====D 2 Ur ;-0' to 'localhost' -> [OK!]\n")
            return
        start_time = time.time()
        try:
            ports = list(range(int(portX), int(portY+1)))
        except Exception:
            portX = 1
            portY = 1024 # 1024
            print("[Info] [AI] [UFOSCAN] Not any range of ports selected. Using by default: [ 1-1024 ]\n")
            ports = list(range(int(portX), int(portY+1)))
        openp = []
        closed = 0
        print("[Info] [AI] [UFOSCAN] Scanning %s  (TCP SYN)\n" % ip)
        print("-"*54)
        total = len(ports)
        chunk = 256
        scanned = 0
        for i in range(0, total, chunk):
            batch = ports[i:i+chunk]
            try:
                found, nclosed = scan(ip, batch)
            except Exception:
                found, nclosed = [], 0
            for port in sorted(found):
                openp.append(port)
                print("[Info] [AI] [UFOSCAN]  [+] OPEN  ->  " + str(port) + "/tcp")
            closed = closed + nclosed
            scanned = scanned + len(batch)
            print("[Info] [AI] [UFOSCAN] Scanned %d/%d ports  (open: %d)  [%ss]" % (scanned, total, len(openp), round(time.time()-start_time, 1)))
        openp.sort()
        duration = round(time.time()-start_time, 2)
        responded = len(openp) + closed # any TCP reply (SYN-ACK or RST) means the host is alive
        print("\n" + "="*54)
        if openp:
            print("[Info] [AI] [UFOSCAN] %d/%d OPEN port(s) on %s  ->  %s/tcp" % (len(openp), len(ports), ip, ",".join(str(o) for o in openp)))
        elif responded:
            print("[Info] [AI] [UFOSCAN] Host %s is UP but no OPEN ports in range (%d scanned)" % (ip, len(ports)))
        else:
            print("[Info] [AI] [UFOSCAN] No TCP reply from %s (%d ports: filtered or host down)" % (ip, len(ports)))
        print("[Info] [AI] [UFOSCAN] Scan completed in %ss" % duration)
        print("="*54 + "\n")
