  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-gui.png "UFONet Welcome")

----------

 + Website:   https://ufonet.03c8.net

----------

#### Description:

  UFONet - is a free software, P2P and cryptographic -disruptive toolkit- that allows to perform DoS and DDoS attacks; 
on the Layer 7 (APP/HTTP) through the exploitation of Open Redirect vectors on third-party websites to act as a botnet 
and on the Layer3 (Network) abusing the protocol.

  It also works as an encrypted DarkNET to publish and receive content by creating a global client/server network based 
on a direct-connect P2P architecture.

  See these links for more info:

   - FAQ:
     https://ufonet.03c8.net/FAQ.html

   - CWE-601:Open Redirect: 
     https://cwe.mitre.org/data/definitions/601.html

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-schema.png "UFONet Schema")

   - LOIC: 
     https://en.wikipedia.org/wiki/Low_Orbit_Ion_Cannon

   - LORIS: 
     https://en.wikipedia.org/wiki/Slowloris_(software)

   - UFOSYN: 
     https://en.wikipedia.org/wiki/SYN_flood

   - FRAGGLE: 
     https://en.wikipedia.org/wiki/Fraggle_attack

   - UFORST: 
     https://en.wikipedia.org/wiki/TCP_reset_attack

   - SPRAY: 
     https://en.wikipedia.org/wiki/Denial-of-service_attack#Reflected_attack

   - SMURF: 
     https://en.wikipedia.org/wiki/Smurf_attack

   - XMAS: 
     https://en.wikipedia.org/wiki/Christmas_tree_packet

   - DROPER: 
     https://en.wikipedia.org/wiki/IP_fragmentation_attack

   - SNIPER: 
     https://en.wikipedia.org/wiki/Simple_Network_Management_Protocol

   - TACHYON: 
     https://en.wikipedia.org/wiki/DNS_amplification_attack

   - PINGER: 
     https://en.wikipedia.org/wiki/Ping_flood

   - MONLIST: 
     https://en.wikipedia.org/wiki/NTP_server_misuse_and_abuse

   - UFOACK: 
     https://en.wikipedia.org/wiki/Denial-of-service_attack

   - OVERLAP: 
     https://en.wikipedia.org/wiki/IP_fragmentation_attack#Overlapping_fragment_attack

   - UFOUDP: 
     https://en.wikipedia.org/wiki/UDP_flood_attack

   - SACKPANIC: 
     https://en.wikipedia.org/wiki/Denial-of-service_attack#TCP_SACK_panic_(CVE-2019-11477)

   - GETBULK: 
     https://en.wikipedia.org/wiki/Simple_Network_Management_Protocol#GetBulk

   - RUDY: 
     https://en.wikipedia.org/wiki/Slowloris_(computer_security)#RUD.Y

   - PIPELINE: 
     https://en.wikipedia.org/wiki/HTTP_pipelining

   - NUKE: 
     https://en.wikipedia.org/wiki/Sockstress

   - MEMCACHED:
     https://en.wikipedia.org/wiki/Memcached

   - CHARGEN:
     https://en.wikipedia.org/wiki/Character_Generator_Protocol

   - CLDAP:
     https://en.wikipedia.org/wiki/Lightweight_Directory_Access_Protocol

   - SSDP:
     https://en.wikipedia.org/wiki/Simple_Service_Discovery_Protocol

   - QOTD:
     https://en.wikipedia.org/wiki/QOTD

   - TFTP:
     https://en.wikipedia.org/wiki/Trivial_File_Transfer_Protocol

   - WSDISCO:
     https://en.wikipedia.org/wiki/WS-Discovery

   - COAP:
     https://en.wikipedia.org/wiki/Constrained_Application_Protocol

   - MSSQL:
     https://en.wikipedia.org/wiki/Microsoft_SQL_Server

   - ARMS:
     https://en.wikipedia.org/wiki/Apple_Remote_Desktop

   - PLEX:
     https://en.wikipedia.org/wiki/Plex_(software)

   - NETBIOS:
     https://en.wikipedia.org/wiki/NetBIOS

   - RIPV1:
     https://en.wikipedia.org/wiki/Routing_Information_Protocol

   - MIDDLEBOX:
     https://en.wikipedia.org/wiki/Network_middlebox

   - RAPIDRESET:
     https://en.wikipedia.org/wiki/HTTP/2

   - SLOWREAD:
     https://en.wikipedia.org/wiki/Slowloris_(software)

   - GOLDENEYE:
     https://en.wikipedia.org/wiki/Denial-of-service_attack#Application-layer_attacks

   - FINFLOOD:
     https://en.wikipedia.org/wiki/Transmission_Control_Protocol#Connection_termination

#### Installing:

  UFONet runs on many platforms:

  You can try to automatically get all required libraries using (as root):

       python3 setup.py

  For manual installation, run:

       sudo apt-get install -y --no-install-recommends libpython3.12-dev python3-pycurl python3-maxminddb python3-whois python3-requests
       python3 -m pip install --upgrade pip --no-warn-script-location --root-user-action=ignore --break-system-packages
       python3 -m pip install pycurl --upgrade --root-user-action=ignore --break-system-packages
       python3 -m pip install requests urllib3 whois scapy pycryptodomex duckduckgo-search dnspython certifi --ignore-installed --root-user-action=ignore --break-system-packages

  If any lib is missing at runtime, UFONet 2.0 will try to auto-install it using pip.

  To run the test suite at any time:

       python3 ufonet --test-ufonet

----------

#### Decentralized sharing (I2P + magnet torrents):

  UFONet can share its 'zombies' rosters without the old hardcoded blackhole server: publish your lists
  as gzip blobs (same legacy names) into a folder, seed that folder as a magnet torrent on your own I2P
  router (i2psnark) and hand the magnet link to your peers. No host to point at, no HTTP upload that
  identifies the seeder.

  Peers do the mirror image: --magnet loads their magnet links into i2psnark, downloads land in the p2p
  folder, and --p2p-sync merges them into botnet/*.txt after a dry-run count and a confirmation, so
  nothing is ever written by surprise. .i2p peers are dialled through the router's HTTP proxy (an .i2p
  address's port is dropped, because the proxy decides where it connects), while clearnet works as before.

  --discover-peers rebuilds the community peer list from data/nodes.txt + data/globalnet.txt (same key
  scheme as before, I2P-aware), and --deploy-agent re-fetches signed payload catalogs: the HMAC-SHA1
  signature is verified before any download and every file's sha256 before any write. All of it is opt-in
  - with none of these flags UFONet behaves exactly as before (same banner, same legacy flags).

  | flag | default | what it does |
  |---|---|---|
  | `--magnet FILE` | - | Load magnet link(s) file into the swarm sync (repeatable) |
  | `--p2p-dir DIR` | `shared_bots/` | Folder where shared rosters land (i2psnark's download dir) |
  | `--p2p-sync` | off | Merge rosters found in the p2p folder into the local botnet lists |
  | `--share-torrent` | off | Publish local rosters as gzip blobs into the p2p folder |
  | `--i2p-router URL` | `http://127.0.0.1:7657` | I2P router console base URL |
  | `--i2p-proxy URL` | `http://127.0.0.1:4444` | HTTP proxy used to dial .i2p hosts |
  | `--i2p-router-auth S` | - | Basic credential for a protected router console |
  | `--discover-peers` | off | Discover community peers (nodes + globalnet, I2P-aware) and save them |
  | `--peers-file FILE` | `data/peers.txt` | Where discovered peers are saved |
  | `--deploy-agent [DIR]` | `payloads/` | Signed payload auto-redeploy pass (verified before any write) |
  | `--manifest FILE` | `<DIR>/payload-manifest.json` | Signed payload manifest file (for `--deploy-agent`) |
  | `--manifest-key KEY` | built-in crypto key | Shared passphrase for manifest signature verification |
  | `--force-redeploy` | off | Re-fetch every manifest entry, ignoring local hashes |

  Full operator guide (threat/trust model, router setup, the sharing loop, .i2p notes, troubleshooting and
  the legacy-vs-p2p mapping): docs/P2P.md

----------

####  License:

  UFONet is released under the GPLv3. You can find the full license text
in the [LICENSE](./docs/LICENSE) file.

----------

####  Screenshots (current version!):

  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-tools-1.png "UFONet Tools 1")

  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-tools-2.png "UFONet Tools 2")
  
  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-gui-shell.png "UFONet GUI Shell")   
      
  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-available-engines.png "UFONet Engines")
  
  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-gui-init.png "UFONet GUI Init")
  
  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-gui-help.png "UFONet GUI Help")
  
  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-gui-board.png "UFONet GUI Board")
  
  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-gui-botnet.png "UFONet GUI Botnet")
               
  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-gui-stats.png "UFONet GUI Stats")

  ![UFONet](https://ufonet.03c8.net/ufonet/r3dst4r/ufonet-gui-attack.png "UFONet GUI Attack")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-kraken-board_small.png "UFONet GUI Board")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-kraken-wargames_small.png "UFONet GUI Wargames")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-gui3_small.png "UFONet GeoMap /deploying/")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-gui4_small.png "UFONet GeoMap /attacking/")


#### GeoIP maps (MMDB):

The GUI map reads **GeoLite2/GeoIP2 .mmdb** databases (MaxMind switched to that
format in 2019, and `pygeoip` -- which read the old GeoLite `.dat` files -- has
been abandoned since 2014, so it is no longer installed or imported at startup).

- UFONet still fetches the archive from the mirror pinned in
  `core/ajaxmap.py` and verifies its **sha256** before extracting it. The digest
  is pinned *with* the URL: if you point `geo_db_mirror1` at an archive of `.mmdb`
  files, change `geo_db_mirror1_sha256` to the digest published with that archive --
  a mismatch aborts the download rather than trusting a swapped payload.
- You can also drop your own databases into `maps/` and skip the download:
  `maps/GeoIP2-City.mmdb` (or `GeoLite2-City.mmdb`, and the matching ASN file) are
  auto-detected. MMDB is preferred; a legacy `GeoLiteCity.dat` pair is still read
  when `pygeoip` happens to be installed.
- The reader is a distro package (`python3-maxminddb`) or `python3 -m pip install
  geoip2` / `maxminddb`; nothing is auto-installed at import time any more.
