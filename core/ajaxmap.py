#!/usr/bin/env python3 
# -*- coding: utf-8 -*-"
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import socket, threading, re, os, time, base64, traceback, random
import webbrowser, subprocess, json, sys, shlex
import urllib.request, urllib.error
from urllib.parse import urlparse as urlparse
from .main import UFONet
from core._ensure import ensure

# geoip backend: '.mmdb' read with maxminddb
MMDB_CITY, MMDB_ASN = 'maps/city.mmdb', 'maps/asn.mmdb'
STALE_LOCK_SECS = 900 # a 'downloading' lock older than this with extracted dbs is a leftover

def geo_db_paths():
    if os.path.exists(MMDB_CITY) and os.path.exists(MMDB_ASN):
        return MMDB_CITY, MMDB_ASN
    return None, None

# sentinel stored when the geoip reader cannot be built; keeps the GUI alive
# (a missing maxminddb only disables the map markers, it must not exit)
UNAVAILABLE = object()

def load_reader(path):
    m = ensure('maxminddb')
    if m is None:
        print("\n[Warning] [AI] GeoIP maps found but 'maxminddb' cannot be imported -> map plots disabled.\n")
        print(" To install it try: $ 'sudo apt-get install python3-maxminddb'\n")
        print(" (or run UFONet with the bundled venv: ./venv/bin/python3 ./ufonet --gui)\n")
        return UNAVAILABLE
    try:
        return MMDBReader(m.open_database(path))
    except Exception as e:
        print("\n[Warning] [AI] Cannot open GeoIP database '" + str(path) + "': " + str(e) + " -> map plots disabled.\n")
        return UNAVAILABLE

def _usable(reader):
    return reader is not None and reader is not UNAVAILABLE

class MMDBReader(object):
    # reads a maxminddb City/ASN db -> record_by_addr(ip) / org_by_addr(ip)
    def __init__(self, db):
        self._db = db
    def record_by_addr(self, ip):
        rec = self._db.get(ip)
        if not rec:
            return None
        loc = rec.get('location', {})
        country = rec.get('country', {})
        city = rec.get('city', {})
        return {'latitude': loc.get('latitude'), 'longitude': loc.get('longitude'),
                'country_name': (country.get('names') or {}).get('en'),
                'country_code': country.get('iso_code'),
                'city': (city.get('names') or {}).get('en')}
    def org_by_addr(self, ip):
        rec = self._db.get(ip)
        if not rec:
            return None
        num = rec.get('autonomous_system_number')
        org = rec.get('autonomous_system_organization') or ''
        return ('AS' + str(num) + ' ' + org).strip() if num is not None else (org or None)

class AjaxMap(object):
    def __init__(self):
        self.geo_db_mirror1 = 'https://turina.space/bordercheck/maps.tar.gz'  # Turina Server
        self.geo_db_mirror2 = 'https://github.com/epsylon/ufonet/releases/latest/download/maps.tar.gz'  # GitHub Release (fallback)
        self._geoip=None
        self._geoasn=None
        self._geoipstatus='nomap'
        self._err=''
        self.zombies = []
        ufonet = UFONet()
        ufonet.create_options()
        try:
            _z = ufonet.extract_zombies() or []
            self.zombies.extend(_z)
        except Exception:
            pass
        for _fn in (ufonet.extract_aliens, ufonet.extract_droids, ufonet.extract_ucavs,
                    ufonet.extract_rpcs, ufonet.extract_ntps, ufonet.extract_dnss,
                    ufonet.extract_snmps):
            try:
                _v = _fn() or []
                self.zombies.extend(_v)
            except Exception:
                pass
        for _fpath in ('botnet/memcached.txt', 'botnet/chargen.txt', 'botnet/cldap.txt',
                       'botnet/ssdp.txt', 'botnet/qotd.txt', 'botnet/tftp.txt',
                       'botnet/wsdisco.txt', 'botnet/coap.txt', 'botnet/mssql.txt',
                       'botnet/arms.txt', 'botnet/plex.txt', 'botnet/netbios.txt',
                       'botnet/ripv1.txt', 'botnet/middlebox.txt'):
            try:
                from core._botnet import load_botnet_file
                _entries, _empty, _all_ph = load_botnet_file(_fpath)
                if _entries and not _empty and not _all_ph:
                    self.zombies.extend(_entries)
            except Exception:
                pass
        try:
            from core._botnet import is_placeholder as _is_ph
            self.zombies = [z for z in self.zombies if z and not _is_ph(z)]
        except Exception:
            pass

    def get_err(self):
        return self._err

    # check for geoip data status
    # basic lock file mechanism to avoid multiple downloads
    def get_status(self):
        if os.path.exists('maps.downloading') and STALE_LOCK_SECS and            time.time() - os.path.getmtime('maps.downloading') > STALE_LOCK_SECS and            geo_db_paths()[0] is not None:
            # a previous run died mid-setup: the databases are already extracted
            for _lk in ('maps.downloading', 'maps.downloadmsg'):
                try:
                    if os.path.exists(_lk): os.remove(_lk)
                except OSError: pass
            print("\n[Info] [AI] [Control] Stale GeoIP download lock cleared -> [OK!]\n")
        if os.path.exists('maps.downloading'):
            if not os.path.exists('maps.downloadmsg'):
                f=open("maps.downloadmsg","wb")
                f.write("".encode('utf-8'))
                f.close()
                print("[Info] [AI] [Control] GeoIP data download started! -> [OK!]\n")
            self._geoipstatus='downloading'
        elif os.path.isdir('maps'):
            city_db, asn_db = geo_db_paths()
            if city_db is None:
                return self._geoipstatus
            if self._geoip == None :
                self._geoip = load_reader(city_db)
            if self._geoasn == None :
                self._geoasn = load_reader(asn_db)
            if os.path.exists("maps.downloadmsg") :
                os.remove("maps.downloadmsg")
            self._geoipstatus='ok' if (_usable(self._geoip) and _usable(self._geoasn)) else 'nodb'
        return self._geoipstatus

    def retrieve(self,url,name):
        try:
            try:
                with open('core/txt/user-agents.txt') as _uf:
                    _agents = [a.strip() for a in _uf if a.strip()]
                ua = random.choice(_agents) if _agents else 'Mozilla/5.0'
            except Exception:
                ua = 'Mozilla/5.0'
            req = urllib.request.Request(url, headers={'User-Agent': ua})
            handle = urllib.request.urlopen(req)
            CHUNK = 16384
            with open(name,'wb') as fp:
                while True:
                    chunk = handle.read(CHUNK)
                    if not chunk:
                        break
                    fp.write(chunk)
            return True
        except Exception:
            traceback.print_exc()
            return False

    def download_maps(self):
        # generate geolocation values on a map
        if self.get_status() != 'nomap':
            return self._geoipstatus == 'ok'
        if os.path.exists("maps.downloadmsg"):
            os.remove("maps.downloadmsg")
        f=open("maps.downloading",'w')
        f.write("download started<script>$'('#ufomsg').load('/js/ajax.js?fetchmap=')")
        f.close()
        self._geoipstatus="downloading"
        fetched = False
        for _name, _url in (("Turina Server", self.geo_db_mirror1), ("GitHub Release", self.geo_db_mirror2)):
            print("\n[Info] [AI] Fetching maps from '"+_name+"':", _url + "\n")
            if self.retrieve(_url, 'maps.tar.gz') and os.path.exists('maps.tar.gz') and os.path.getsize('maps.tar.gz') > 1000000:
                fetched = True
                break
            print("[Warning] [AI] Mirror '"+_name+"' not available -> [Trying next!]\n")
        if not fetched:
            print(("[Error] [AI] Something wrong fetching maps from remote servers! -> [Aborting!]"), "\n")
            return False #sys.exit(2)
        subprocess.call(shlex.split('tar zxfv maps.tar.gz'))
        print("\n[Info] [AI] [Control] GeoIP maps and databases -> [OK!]\n")
        # set geoip data sources
        city_db, asn_db = geo_db_paths()
        if city_db is None:
            print("\n[Error] [AI] No GeoIP database found after extract! -> [Aborting!]\n")
            return False
        self._geoip = load_reader(city_db)
        self._geoasn = load_reader(asn_db)
        self._geoipstatus='ok' if (_usable(self._geoip) and _usable(self._geoasn)) else 'nodb'
        os.remove('maps.tar.gz')
        os.remove('maps.downloading')
        return True

    # fetches geoip data for specified zombie
    def geo_ip(self, zombie):
        # check for status, downloading is done by ajax() method
        if self.get_status() != 'ok':
            if self._geoipstatus =='downloading':
                print("\n[Info] [AI] [Control] GeoIP maps and databases -> [Downloading!]\n")
                self._err= "ufomsg('[Info] [AI] Downloading maps... -> [Waiting!]')"
            elif geo_db_paths()[0] is None:
                print("\n[Info] [AI] GeoIP maps and databases -> [Starting!]\n")
                self._err= "ufomsg('[Info] [AI] Map download starting')\n$('#ufomsg').load('/js/ajax.js?fetchgeoip=')"
            else:
                print("\n[Error] [AI] GeoIP maps and databases: FAILED! -> [Discarding!]\n")
                self._err= "ufomsg('<font color='red'>[Info] [AI]</font> Maps: unknown error -> [Discarding!]')"
            return None
        if re.match(r'^127\.\d{1,3}\.\d{1,3}\.\d{1,3}$', zombie) or re.match(r'^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$', zombie) or re.match(r'^192.168\.\d{1,3}\.\d{1,3}$', zombie) or re.match(r'^172.(1[6-9]|2[0-9]|3[0-1]).[0-9]{1,3}.[0-9]{1,3}$', zombie) or re.match('localhost', zombie):
            self._err= "ufomsg('<font color='red'>[Info] [AI] [Control]</font> Maps: invalid ip data -> [Discarding!]')"
            return None
        # create geoip data skeleton
        geo_zombie={}
        geo_zombie['qq']=zombie
        url = urlparse(zombie)
        geo_zombie['city'] = '-'
        geo_zombie['country'] = '-'
        geo_zombie['country_code'] = '-'
        geo_zombie['longitude'] = '-'
        geo_zombie['latitude'] = '-'
        geo_zombie['ip'] = '-'
        geo_zombie['host_name'] = '-'
        geo_zombie['asn'] = '-'
        geo_zombie['latitude'] = '-'
        # retrieve and allocate geoip data
        try:
            ip = socket.gethostbyname(url.netloc)
        except Exception:

            try:
                import dns.resolver
                r = dns.resolver.Resolver()
                from core._dns_pool import random_resolvers; r.nameservers = random_resolvers(2)
                a = r.resolve(url.netloc, "A") # A record
                for rd in a:
                    ip = str(rd)
            except Exception:

                self._err= "ufomsg('<font color='yellow'>[Error] [AI]</font> GeoIP: hostbyname failed for "+str(url.netloc)+"...')"
                return None
        if ip:
            if re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$",ip):
                geo_zombie['ip'] = ip
                try:
                    record = self._geoip.record_by_addr(ip) if _usable(self._geoip) else None
                except Exception:

                    self._err= "ufomsg('<font color='yellow'>[Error] [AI] </font> GeoIP: lookup failed for "+ip+", page reload required...')"
                    return None
                try:
                    asn = self._geoasn.org_by_addr(ip) if _usable(self._geoasn) else None
                    if asn is not None:
                        geo_zombie['asn'] = asn
                except Exception:

                    geo_zombie['asn'] = 'No ASN provided'
                try:
                    geo_zombie['host_name'] = socket.gethostbyaddr(ip)[0]
                except Exception:

                    geo_zombie['host_name'] = 'No hostname'
                try:
                    longitude = str(float(record['longitude']))
                    geo_zombie['longitude'] = longitude
                    latitude = str(float(record['latitude']))
                    geo_zombie['latitude'] = latitude
                except Exception:

                    pass
                try:
                    geo_zombie['country'] = record["country_name"]
                    geo_zombie['country_code'] = record["country_code"].lower()
                    if record['city'] is not None:
                        geo_zombie['city'] = record["city"]
                except Exception:

                    pass
        else:
            geo_zombie = None
        return geo_zombie

    # generates javascript for adding a new zombie with geoip data
    def get_js(self,z):
        ret = ""
        gz = self.geo_ip(z)
        if gz is not None and gz['latitude']!= '-':
            ret = "Zombies.add('"+str(z)+"',Array(new L.LatLng("+str(gz['latitude'])+","+str(gz['longitude'])+"),'"+str(gz['city'])+"','"+str(gz['country'])+"','"+str(gz['country_code'])+"','"+str(gz['asn'])+"','"+str(gz['ip'])+"','"+str(gz['host_name'])+"'))\n"
        else:
            ret += "dead_zombies.push('"+z+"')\n"
        ret += "last_zombie = '"+z+"'\n"
        return ret

    # fetches next zombie from list (using all types of zombies)
    def get_next_zombie(self,name):
        if name in self.zombies:
            for z in self.zombies:
                if name == None:
                    return z
                if z == name:
                    name = None
            return None
        else:
            return self.zombies[0] if self.zombies else None # empty swarm -> nothing to plot

    # ajax controller
    def ajax(self,pGet={}):
        if 'fetchgeoip' in list(pGet.keys()):
            if self.get_status() == "nomap":
                self.download_maps()
                return "[Info] [AI] [Control] Geoip data download! -> [OK!]<br/>"
        if 'stats' in list(pGet.keys()):
            stat='<script>$(".ufo_stat_div").show()</script>'
            if os.path.exists('/tmp/ufonet.html'):
                for x in open(r'/tmp/ufonet.html').readlines():
                    stat = stat + x
            else:
                stat="<i>[Info] [AI] [Control] Generating statistics... -> [Waiting!]</i>"
            return stat+"</div>"
        if self.get_status() != "ok":
            dljs=""
            if self.get_status() == "nomap":
                dljs+="$('#ufomsg').load('/js/ajax.js?fetchgeoip=')\n"
            if 'doll' in list(pGet.keys()):
                dljs+="$('#ufomsg').load('/js/ajax.js?fetchdoll="+pGet['doll']+"')\n"
                dljs+="doll=new Doll('"+pGet["doll"]+"')\n"
            return "[Info] [AI] GeoIP data download in progress...<br><i>See console for errors</i>+<script>"+dljs+"</script>"
        if 'zombie' in list(pGet.keys()):
            zn=base64.b64decode(pGet['zombie']).decode('utf-8')
            nzn=self.get_next_zombie(zn)
            if nzn is not None:
                zombie=self.get_js(nzn)
                return """ <script>
                """+str(zombie)+"""
                ufomsg('[Info] [AI] [Control] Adding zombie: """+str(nzn)+"""...')
                </script>"""
            else:
                return "<script>zdone=true\nufomsg('[Info] [AI] [Control] All zombies deployed! -> [OK!]')\n </script>\n"
        if 'fetchdoll' in list(pGet.keys()):
            tn=pGet['fetchdoll']
            target = self.geo_ip(tn)
            if target is None:
                return "doll waiting for geoip data !"
            try:
                _lat = float(target['latitude'])
                _lon = float(target['longitude'])
            except (ValueError, TypeError):
                _lat = 0.0
                _lon = 0.0
            return """ doll up !<script>
doll.setData(Array(new L.LatLng("""+str(_lat)+","+str(_lon)+"),'"+target['city']+"','"+target['country']+"','"+target['country_code']+"','"+target['asn']+"','"+target['ip']+"','"+target['host_name']+"'))\nufomsg('[Info] Adding target: """+tn+"""...')\ndoll.show() </script>"""
        if 'doll' in list(pGet.keys()):
            tn=pGet['doll']
            return """<script>
doll=new Doll('"""+tn+"""')\n</script>"""
        return "\n"
