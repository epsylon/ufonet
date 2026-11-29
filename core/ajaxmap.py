#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
This file is part of the UFONet project, https://ufonet.03c8.net

Copyright (c) 2013/2026 | psy <epsylon@riseup.net>

You should have received a copy of the GNU General Public License along
with UFONet; if not, write to the Free Software Foundation, Inc., 51
Franklin St, Fifth Floor, Boston, MA  02110-1301  USA
"""
import socket, ssl, threading, re, os, time, base64, traceback, importlib
import webbrowser, subprocess, json, sys, shlex
import urllib.request, urllib.error
import http.client
from urllib.parse import urlparse as urlparse
from .main import UFONet
try:
    import pygeoip
except ImportError:
    # pygeoip is the *legacy* backend: last release 2014, and MaxMind killed the
    # GeoLite .dat databases it reads in 2019. It is optional now (see
    # _open_legacy); the supported path is the MMDB backend below.
    pygeoip = None

# map data delivery
MAPS_DIR = "maps"
MAP_FETCH_TIMEOUT = 60 # seconds for the map archive download

# MMDB (MaxMind GeoIP2 / GeoLite2) -- the supported backend.
MMDB_CITY_NAMES = ("GeoIP2-City.mmdb", "GeoLite2-City.mmdb")
MMDB_ASN_NAMES = ("GeoIP2-ASN.mmdb", "GeoLite2-ASN.mmdb")
# legacy .dat files, only readable by the abandoned pygeoip
LEGACY_CITY_FILE = "GeoLiteCity.dat"
LEGACY_ASN_FILE = "GeoIPASNum.dat"

# MMDB readers, in preference order: geoip2 (MaxMind's own client) first, then
# maxminddb -- the same C-backed reader without geoip2's HTTP client deps.
_MMDB_READERS = (
    ("geoip2.database", "Reader"),
    ("maxminddb", "open_database"),
)

# exception tuple reused by the (many) network handlers in this module
_NET_ERRORS = (OSError, socket.error, ssl.SSLError, urllib.error.URLError,
               http.client.HTTPException, UnicodeDecodeError)


def _field(record, *path):
    """Read one dotted path out of an MMDB record.

    ``geoip2`` hands back model objects (attribute access) and ``maxminddb``
    hands back plain dicts for the very same database; both carry the same
    field names, so one accessor serves both.
    """
    for key in path:
        if record is None:
            return None
        if isinstance(record, dict):
            record = record.get(key)
        else:
            record = getattr(record, key, None)
    return record


class AjaxMap(object):
    def __init__(self):
        self.geo_db_mirror1 = 'https://turina.space/bordercheck/maps.tar.gz'  # Turina Server
        # sha256 of the map archive (R7: pinned so a compromised mirror cannot
        # swap the payload; update deliberately together with the mirror)
        self.geo_db_mirror1_sha256 = 'e6f295ee4eb5785c2a5b5a586214d00de62ae980d59bcaf3273fa1e286b64dc9'  # verified against the mirror 2026-11-29
        self._geoip=None
        self._geoasn=None
        self._geoipstatus='nomap'
        self._err=''
        self.zombies = []
        # MMDB backend state (lazily opened on the first get_status() call)
        self._backend = None # 'mmdb' | 'legacy' | None (unknown yet)
        self._city_reader = None
        self._asn_reader = None
        self._reader_factory = None
        self._reader_hint_shown = False
        self._load_zombie_lists()

    # -- botnet rosters -------------------------------------------------------
    def _load_zombie_lists(self):
        """Every botnet entry the map can pin, from all categories.

        The argv of the *host* process decides whether an options namespace can
        be built at all (an empty/unactionable argv used to leave
        ``ufonet.options`` as ``False`` and silently pin nothing); fall back to
        a no-op invocation so the map still works when it is constructed from
        another tool's process.
        """
        try:
            ufonet = UFONet()
        except Exception:
            return
        for _args in (None, ["--web"]):
            try:
                if ufonet.create_options(_args):
                    break
            except (Exception, SystemExit):
                continue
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

    def _verify_map_archive(self, path):
        """sha256 of the downloaded map archive, or False when it cannot be read."""
        import hashlib
        try:
            digest = hashlib.sha256()
            with open(path, 'rb') as handle:
                for chunk in iter(lambda: handle.read(65536), b''):
                    digest.update(chunk)
        except OSError as exc:
            print("[Error] [AI] Cannot read the map archive (%s)\n" % type(exc).__name__)
            return False
        actual = digest.hexdigest()
        if actual != self.geo_db_mirror1_sha256:
            print("[Error] [AI] Map archive digest mismatch\n")
            print("  expected: " + self.geo_db_mirror1_sha256)
            print("  found   : " + actual + "\n")
            return False
        return True

    def _safe_untar(self, path):
        """Extract a tar archive WITHOUT tar: every member must be a regular
        file whose resolved path stays inside the working directory (a hostile
        archive with '../' members cannot write outside). Returns the count."""
        import tarfile
        root = os.path.realpath(os.getcwd())
        extracted = 0
        try:
            with tarfile.open(path, 'r:gz') as archive:
                for member in archive.getmembers():
                    if not (member.isfile() or member.isdir()):
                        print("[Error] [AI] Refusing a non-regular tar member: " + str(member.name) + "\n")
                        return 0
                    target = os.path.realpath(os.path.join(root, member.name))
                    if target != root and not target.startswith(root + os.sep):
                        print("[Error] [AI] Refusing a tar member outside the repo: " + str(member.name) + "\n")
                        return 0
                    if member.isdir() or member.name.endswith('/') or os.path.isdir(target):
                        continue  # directory-style member: nothing to write
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    source = archive.extractfile(member)
                    if source is None:
                        continue
                    with open(target, 'wb') as out:
                        while True:
                            chunk = source.read(65536)
                            if not chunk:
                                break
                            out.write(chunk)
                    extracted += 1
        except (tarfile.TarError, OSError) as exc:
            print("[Error] [AI] Cannot extract the map archive (%s)\n" % type(exc).__name__)
            return 0
        print("\n[Info] [AI] [Control] Extracted " + str(extracted) + " verified map file(s) -> [OK!]\n")
        return extracted

    def get_err(self):
        return self._err

    # -- map databases -------------------------------------------------------
    @staticmethod
    def _find_map(directory, names):
        """First existing file of *names* inside *directory* (else None)."""
        for name in names:
            candidate = os.path.join(directory, name)
            if os.path.exists(candidate):
                return candidate
        return None

    def _has_any_map_file(self):
        return (self._find_map(MAPS_DIR, MMDB_CITY_NAMES) is not None or
                os.path.exists(os.path.join(MAPS_DIR, LEGACY_CITY_FILE)) is True)

    def _resolve_reader(self):
        """Pick an MMDB reader lib (returns False when neither is installed)."""
        if self._reader_factory is not None:
            return True
        for module_name, attribute in _MMDB_READERS:
            try:
                module = importlib.import_module(module_name)
            except ImportError:
                continue
            factory = getattr(module, attribute, None)
            if factory is None:
                continue
            self._reader_factory = factory
            return True
        if not self._reader_hint_shown:
            self._reader_hint_shown = True
            print("\n[Error] [AI] MMDB maps found but no MMDB reader installed.")
            print("[Info] [AI] Install one of: python3 -m pip install geoip2 (or maxminddb)")
            print("[Info] [AI] ...or from your distro: sudo apt-get install python3-maxminddb\n")
            self._err = "ufomsg('<font color='red'>[Error] [AI]</font> No MMDB reader (geoip2/maxminddb) -> [Discarding!]')"
        return False

    def _open_mmdb(self):
        """Open maps/*.mmdb; returns True on success."""
        city = self._find_map(MAPS_DIR, MMDB_CITY_NAMES)
        asn = self._find_map(MAPS_DIR, MMDB_ASN_NAMES)
        if city is None:
            return False
        if not self._resolve_reader():
            return False
        try:
            self._city_reader = self._reader_factory(city)
            self._asn_reader = self._reader_factory(asn) if asn is not None else None
        except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
            self._err = ("ufomsg('<font color='red'>[Error] [AI]</font> MMDB open failed ("
                         + type(exc).__name__ + ") -> [Discarding!]')")
            return False
        return True

    def _open_legacy(self):
        """Open the legacy .dat databases with pygeoip (deprecated backend)."""
        if pygeoip is None:
            if not self._reader_hint_shown:
                self._reader_hint_shown = True
                print("\n[Info] [AI] Legacy .dat maps found; pygeoip is not installed.")
                print("[Info] [AI] pygeoip is abandoned (2014): drop a GeoLite2/GeoIP2 .mmdb in '"+MAPS_DIR+"/' instead.\n")
            return False
        try:
            self._geoip = pygeoip.GeoIP(os.path.join(MAPS_DIR, LEGACY_CITY_FILE))
            self._geoasn = pygeoip.GeoIP(os.path.join(MAPS_DIR, LEGACY_ASN_FILE))
        except (OSError, ValueError, TypeError):
            return False
        return True

    def _open_maps(self):
        """Pick the map backend once: MMDB first, legacy .dat second."""
        if self._backend is not None:
            return self._backend
        if self._open_mmdb():
            self._backend = 'mmdb'
        elif self._open_legacy():
            self._backend = 'legacy'
        else:
            self._backend = None
            return None
        self._geoipstatus = 'ok'
        return self._backend

    # check for geoip data status
    # basic lock file mechanism to avoid multiple downloads
    def get_status(self):
        if os.path.exists('maps.downloading'):
            if not os.path.exists('maps.downloadmsg'):
                f=open("maps.downloadmsg","wb")
                f.write("".encode('utf-8'))
                f.close()
                print("[Info] [AI] [Control] GeoIP data download started! -> [OK!]\n")
            self._geoipstatus='downloading'
        elif os.path.isdir(MAPS_DIR):
            if self._open_maps() is None:
                # a maps/ directory without a usable database: keep reporting
                # 'nomap' so the GUI asks for a (re)download instead of
                # silently pinning nothing
                self._geoipstatus = 'nomap'
            if os.path.exists("maps.downloadmsg") :
                os.remove("maps.downloadmsg")
        return self._geoipstatus

    def retrieve(self,url,name):
        try:
            handle = urllib.request.urlopen(url, timeout=MAP_FETCH_TIMEOUT)
            CHUNK = 16384
            with open(name,'wb') as fp:
                while True:
                    chunk = handle.read(CHUNK)
                    if not chunk:
                        break
                    fp.write(chunk)
        except _NET_ERRORS:
            traceback.print_exc()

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
        try: # mirror 1
            print("\n[Info] [AI] Fetching maps from 'Turina Server':", self.geo_db_mirror1 + "\n")
            self.retrieve(self.geo_db_mirror1, 'maps.tar.gz')
        except Exception:  # was: bare except
            print(("[Error] [AI] Something wrong fetching maps from remote servers! -> [Aborting!]"), "\n")
            traceback.print_exc()
            return False # (a failed retrieval used to abort the process here)
        if not os.path.exists('maps.tar.gz'):
            print("[Error] [AI] Map archive was not downloaded -> [Aborting!]\n")
            return False
        if not self._verify_map_archive('maps.tar.gz'):
            # R7: the tarball used to be extracted with no verification at all
            # (unsigned fetch + 'tar zxfv' = arbitrary path writes from a
            # hostile or compromised mirror). A digest mismatch refuses it.
            print("[Error] [AI] Map archive failed its digest check -> [Aborting!]\n")
            try:
                os.remove('maps.tar.gz')
            except OSError:
                pass
            return False
        # extract with a traversal guard: no member may escape the repo dir
        if not self._safe_untar('maps.tar.gz'):
            try:
                os.remove('maps.tar.gz')
            except OSError:
                pass
            return False
        print("\n[Info] [AI] [Control] GeoIP maps and databases -> [OK!]\n")
        # reopen whatever the archive provided: MMDB (GeoIP2/GeoLite2) is used
        # when present, the legacy .dat pair otherwise
        self._backend = None
        self._city_reader = None
        self._asn_reader = None
        if self._open_maps() is None:
            print("[Warning] [AI] Extracted archive carries no map database I can read.")
            print("[Info] [AI] Put a GeoLite2/GeoIP2 .mmdb pair in '"+MAPS_DIR+"/' (pygeoip's .dat is abandoned).\n")
            try:
                os.remove('maps.tar.gz')
            except OSError:
                pass
            try:
                os.remove('maps.downloading')
            except OSError:
                pass
            return False
        try:
            os.remove('maps.tar.gz')
            os.remove('maps.downloading')
        except OSError:
            pass
        return True

    # fetches geoip data for specified zombie
    def geo_ip(self, zombie):
        # check for status, downloading is done by ajax() method
        if self.get_status() != 'ok':
            if self._geoipstatus =='downloading':
                print("\n[Info] [AI] [Control] GeoIP maps and databases -> [Downloading!]\n")
                self._err= "ufomsg('[Info] [AI] Downloading maps... -> [Waiting!]')"
            elif not self._has_any_map_file():
                print("\n[Info] [AI] GeoIP maps and databases -> [Starting!]\n")
                self._err= "ufomsg('[Info] [AI] Map download starting')\n$('#ufomsg').load('/js/ajax.js?fetchgeoip=')"
            else:
                print("\n[Error] [AI] GeoIP maps and databases: FAILED! -> [Discarding!]\n")
                self._err= "ufomsg('<font color='red'>[Info] [AI]</font> Maps: unknown error -> [Discarding!]')"
            return None
        if re.match(r'^127\.\d{1,3}\.\d{1,3}\.\d{1,3}$', zombie) or re.match(r'^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$', zombie) or re.match(r'^192.168\.\d{1,3}\.\d{1,3}$', zombie) or re.match(r'^172.(1[6-9]|2[0-9]|3[0-1]).[0-9]{1,3}.[0-9]{1,3}$', zombie) or zombie == 'localhost' or zombie.startswith('localhost:'):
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
        except _NET_ERRORS:
            try:
                import dns.resolver
                r = dns.resolver.Resolver()
                from core._dns_pool import random_resolvers; r.nameservers = random_resolvers(2)
                a = r.resolve(url.netloc, "A") # A record
                for rd in a:
                    ip = str(rd)
            except Exception:  # was: bare except
                self._err= "ufomsg('<font color='yellow'>[Error] [AI]</font> GeoIP: hostbyname failed for "+str(url.netloc)+"...')"
                return None
        if ip:
            if re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$",ip):
                geo_zombie['ip'] = ip
                if self._backend == 'mmdb':
                    return self._geo_ip_mmdb(geo_zombie, ip)
                return self._geo_ip_legacy(geo_zombie, ip)
        else:
            geo_zombie = None
        return geo_zombie

    def _geo_ip_mmdb(self, geo_zombie, ip):
        """Fill the skeleton from the MMDB databases (GeoIP2/GeoLite2)."""
        try:
            record = self._city_reader.get(ip)
        except Exception:
            self._err= "ufomsg('<font color='yellow'>[Error] [AI] </font> GeoIP: lookup failed for "+ip+", page reload required...')"
            return None
        if record:
            try:
                city = _field(record, 'city', 'names', 'en')
                if city:
                    geo_zombie['city'] = city
                country = _field(record, 'country', 'names', 'en')
                if country:
                    geo_zombie['country'] = country
                country_code = _field(record, 'country', 'iso_code')
                if country_code:
                    geo_zombie['country_code'] = str(country_code).lower()
                longitude = _field(record, 'location', 'longitude')
                if longitude is not None:
                    geo_zombie['longitude'] = str(float(longitude))
                latitude = _field(record, 'location', 'latitude')
                if latitude is not None:
                    geo_zombie['latitude'] = str(float(latitude))
            except (ValueError, IndexError, KeyError, AttributeError, TypeError):
                pass
        if self._asn_reader is not None:
            try:
                asn = _field(self._asn_reader.get(ip), 'autonomous_system_organization')
                if asn is not None:
                    geo_zombie['asn'] = asn
            except Exception:
                geo_zombie['asn'] = 'No ASN provided'
        try:
            geo_zombie['host_name'] = socket.gethostbyaddr(ip)[0]
        except _NET_ERRORS:
            geo_zombie['host_name'] = 'No hostname'
        return geo_zombie

    def _geo_ip_legacy(self, geo_zombie, ip):
        """Fill the skeleton with pygeoip's .dat databases (deprecated)."""
        try:
            record = self._geoip.record_by_addr(ip)
        except Exception:
            self._err= "ufomsg('<font color='yellow'>[Error] [AI] </font> GeoIP: lookup failed for "+ip+", page reload required...')"
            return None
        try:
            asn = self._geoasn.org_by_addr(ip)
            if asn is not None:
                geo_zombie['asn'] = asn
        except Exception:
            geo_zombie['asn'] = 'No ASN provided'
        try:
            geo_zombie['host_name'] = socket.gethostbyaddr(ip)[0]
        except _NET_ERRORS:
            geo_zombie['host_name'] = 'No hostname'
        try:
            longitude = str(float(record['longitude']))
            geo_zombie['longitude'] = longitude
            latitude = str(float(record['latitude']))
            geo_zombie['latitude'] = latitude
        except (ValueError, IndexError, KeyError, AttributeError, TypeError):
            pass
        try:
            geo_zombie['country'] = record["country_name"]
            geo_zombie['country_code'] = record["country_code"].lower()
            if record['city'] is not None:
                geo_zombie['city'] = record["city"]
        except (ValueError, IndexError, KeyError, AttributeError, TypeError):
            pass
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
            return self.zombies[0]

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
                return "<script>zdone=true\nufomsg('[Info] [AI] [Control] All zombies deployed! -> [OK!]')</script>"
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