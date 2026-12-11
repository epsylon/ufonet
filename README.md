  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-warroom-0.png "UFONet War Room")

----------

 + Website:   https://ufonet.03c8.net

----------

#### Description:

  UFONet - is a free software, P2P and cryptographic -disruptive toolkit- that allows to perform DoS and DDoS attacks; 
on the Layer 7 (APP/HTTP) through the exploitation of Open Redirect vectors on third-party websites to act as a botnet 
and on the Layer3 (Network) abusing the protocol.

  See these links for more info:

   - FAQ:
     https://ufonet.03c8.net/FAQ.html

   - CWE-601:Open Redirect: 
     https://cwe.mitre.org/data/definitions/601.html

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-schema.png "UFONet Schema")

   - DBSTRESS: 
     https://en.wikipedia.org/wiki/Stress_testing_(software)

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
     https://en.wikipedia.org/wiki/R-U-Dead-Yet

   - PIPELINE: 
     https://en.wikipedia.org/wiki/HTTP_pipelining

   - TELNETIAC: 
     https://en.wikipedia.org/wiki/Telnet

   - ULTRAUDP: 
     https://en.wikipedia.org/wiki/UDP_flood_attack

   - DUKENUKE: 
     https://en.wikipedia.org/wiki/Sockstress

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

  UFONet runs on many platforms. The setup installs its dependencies into an
  isolated virtualenv ('venv/'), so it never touches your system packages:

       python3 setup.py

  Then run it with:

       venv/bin/python3 ufonet

  or activate the environment first:

       source venv/bin/activate
       ./ufonet

  For a manual installation:

       sudo apt-get install -y --no-install-recommends python3-venv python3-dev libpython3.12-dev gcc libcurl4-openssl-dev libssl-dev
       python3 -m venv venv
       venv/bin/python3 -m pip install --upgrade pip
       venv/bin/python3 -m pip install maxminddb requests urllib3 whois scapy pycryptodomex dnspython certifi pycurl

  If any lib is missing at runtime, UFONet will try to auto-install it using pip.

  To run the test suite at any time:

       python3 ufonet --test-ufonet

----------

####  Sharing your botnet:

  Several UFONet 'motherships' can share their validated 'zombies' with each other,
  peer-to-peer, with no central server. Each exchange is signed (HMAC) with a shared
  key, so a 'mothership' only ingests 'zombies' from peers that hold the same key.

  Run it from the CLI:

       ./ufonet --community --community-peers "https://node1/community,https://node2/community"

  or use the SWARM tab in the Web GUI.

  The shared key is read from the 'UFONET_COMMUNITY_KEY' environment variable, or from
  'core/json/community.key' (auto-generated on first use). Share that key only with the
  'motherships' you trust.

----------

####  License:

  UFONet is released under the GPLv3. You can find the full license text
in the [LICENSE](./docs/LICENSE) file.

----------

####  Screenshots (current version!):

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-federation-0.png "UFONet CLI - FEDERATION1")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-federation-1.png "UFONet CLI - FEDERATION2")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-federation-mothership.png "UFONet Federation - MOTHERSHIP")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-federation-swarm.png "UFONet Federation - SWARM")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-federation-botnet.png "UFONet Federation - BOTNET")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-federation-explore.png "UFONet Federation - EXPLORE")

  ![UFONet](https://ufonet.03c8.net/ufonet/ufonet-federation-attack.png "UFONet Federation - ATTACK")

